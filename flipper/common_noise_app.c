// SPDX-License-Identifier: MIT
// Common Noise for Flipper Zero: hardware random bits and a radio noise reading, once a second.
//
// It only listens. There is no call in this file that transmits by radio, and none should ever be added.
// The computer keeps the clock and the records. It sends "?" and one letter; the answer is one line:
//   CN1 <letter> <25 random bytes in hex> <noise in tenths of a dBm> <frequency in Hz>\n
// The letter comes back unchanged, so an old answer can't be taken for a new one. The bits are made after the question arrives.
//
// Once a minute the computer also sends "@", the Unix time in milliseconds, and a newline. When nobody is asking, the app counts by
// itself and saves to the SD card, one file per start. It never claims to know the time: it stores its own milliseconds and the times
// it was told, and card.py works out the rest afterwards. FORMAT: 36-byte records, little-endian:
//   'C' 'N' | kind u8 | frequency index u8 | ms since the app started u32 | noise i16 | 25 bytes | xor of the 35 bytes before
//   kind 'H' first record: format version in byte 0 of the 25; 'S' a second of random bits; 'T' a time from the computer, u64 Unix ms
#include <furi.h>
#include <furi_hal_random.h>
#include <furi_hal_usb.h>
#include <furi_hal_usb_cdc.h>
#include <gui/gui.h>
#include <input/input.h>
#include <lib/subghz/devices/cc1101_int/cc1101_int_interconnect.h>
#include <lib/subghz/devices/devices.h>
#include <storage/storage.h>

#define USB_CH  1 // channel 0 stays with the Flipper's own command line, so qFlipper keeps working
#define BYTES   25 // 200 bits
#define SAMPLES 64 // noise samples kept, about the last second
#define TICK    10 // ms
#define BLOCK   60 // records written to the card at a time, about a minute
#define FOLDER  EXT_PATH("apps_data/common_noise")

typedef struct __attribute__((packed)) {
    char magic[2];
    char kind;
    uint8_t freq;
    uint32_t ms;
    int16_t noise;
    uint8_t data[BYTES];
    uint8_t check;
} Rec;
_Static_assert(sizeof(Rec) == 36, "the format is 36 bytes");

// The middle of the US band; Meshtastic's and MeshCore's usual US channels; the European band; and two common gadget bands
static const uint32_t freqs[] = {915000000, 906875000, 910525000, 869525000, 433920000, 315000000};

typedef enum {
    EvInput,
    EvUsb
} EvType;

typedef struct {
    EvType type;
    InputEvent input;
} Ev;

typedef struct {
    FuriMessageQueue* queue;
    FuriMutex* mutex; // guards what the screen shows
    FuriSemaphore* tx;
    const SubGhzDevice* radio;
    uint8_t bits[BYTES];
    uint8_t ones;
    int16_t noise; // tenths of a dBm, 0 = none yet
    size_t freq;
    bool linked;
    int16_t ring[SAMPLES];
    size_t n, at;
    Storage* storage;
    char path[64];
    Rec block[BLOCK];
    size_t held;
    uint32_t start, saved; // tick when the app started; seconds on the card
    bool card, solo; // the last write worked; counting alone since the computer last asked
    uint64_t told; // the last time from the computer, 0 = never
    uint32_t told_ms;
    uint64_t number; // a time being received
    uint8_t digits;
} App;

static void draw(Canvas* c, void* ctx) {
    App* a = ctx;
    char s[24];
    furi_mutex_acquire(a->mutex, FuriWaitForever);
    canvas_set_font(c, FontPrimary);
    canvas_draw_str(c, 1, 9, "Common Noise");
    canvas_set_font(c, FontSecondary);
    canvas_draw_str_aligned(c, 127, 9, AlignRight, AlignBottom, a->linked ? "to computer" : a->card ? "to card" : "NOT SAVED");
    canvas_draw_line(c, 0, 11, 127, 11);
    for(int i = 0; i < 200; i++) { // one dot per bit: a one is a full dot, a zero a single pixel
        int x = 1 + (i % 20) * 4, y = 15 + (i / 20) * 4;
        if(a->bits[i / 8] >> (7 - i % 8) & 1)
            canvas_draw_box(c, x, y, 3, 3);
        else
            canvas_draw_dot(c, x + 1, y + 1);
    }
    canvas_set_font(c, FontBigNumbers);
    snprintf(s, sizeof(s), "%u", a->ones);
    canvas_draw_str_aligned(c, 127, 29, AlignRight, AlignBottom, s);
    canvas_set_font(c, FontSecondary);
    canvas_draw_str_aligned(c, 127, 38, AlignRight, AlignBottom, "of 200");
    if(a->noise)
        snprintf(s, sizeof(s), "%d dBm", (a->noise - 5) / 10);
    else
        snprintf(s, sizeof(s), "...");
    canvas_draw_str_aligned(c, 127, 51, AlignRight, AlignBottom, s);
    snprintf(s, sizeof(s), "< %lu.%03lu MHz >", freqs[a->freq] / 1000000, freqs[a->freq] / 1000 % 1000);
    canvas_draw_str(c, 1, 63, s);
    canvas_draw_str_aligned(c, 127, 63, AlignRight, AlignBottom, "hold Back: exit");
    furi_mutex_release(a->mutex);
}

static void on_input(InputEvent* e, void* ctx) {
    Ev ev = {.type = EvInput, .input = *e};
    furi_message_queue_put(((App*)ctx)->queue, &ev, 0);
}

static void on_usb_rx(void* ctx) {
    Ev ev = {.type = EvUsb};
    furi_message_queue_put(((App*)ctx)->queue, &ev, 0);
}

static void on_usb_tx_done(void* ctx) {
    furi_semaphore_release(((App*)ctx)->tx);
}

static void on_usb_state(void* ctx, CdcState state) {
    UNUSED(ctx);
    UNUSED(state);
}

static void on_usb_lines(void* ctx, CdcCtrlLine lines) {
    UNUSED(ctx);
    UNUSED(lines);
}

static void on_usb_config(void* ctx, struct usb_cdc_line_coding* config) {
    UNUSED(ctx);
    UNUSED(config);
}

static const CdcCallbacks usb_callbacks =
    {on_usb_tx_done, on_usb_rx, on_usb_state, on_usb_lines, on_usb_config};

static void listen(App* a) {
    subghz_devices_idle(a->radio);
    subghz_devices_set_frequency(a->radio, freqs[a->freq]);
    subghz_devices_set_rx(a->radio);
    a->n = a->at = 0;
    a->noise = 0;
}

static void sort(int16_t* v, size_t n) {
    for(size_t i = 1; i < n; i++) {
        int16_t x = v[i];
        size_t k = i;
        for(; k && v[k - 1] > x; k--)
            v[k] = v[k - 1];
        v[k] = x;
    }
}

static void fresh(App* a) {
    uint8_t old[64], b[BYTES];
    int16_t v[SAMPLES];
    furi_hal_random_fill_buf(old, sizeof(old)); // throw away anything the chip had waiting
    furi_hal_random_fill_buf(b, BYTES);
    memcpy(v, a->ring, sizeof(v));
    sort(v, a->n);
    furi_mutex_acquire(a->mutex, FuriWaitForever);
    memcpy(a->bits, b, BYTES);
    a->ones = 0;
    for(size_t i = 0; i < BYTES; i++)
        a->ones += __builtin_popcount(b[i]);
    // the middle value, so that a short transmission nearby doesn't count as noise
    a->noise = a->n == SAMPLES ? v[SAMPLES / 2] : 0;
    furi_mutex_release(a->mutex);
}

static void answer(App* a, char letter) {
    char s[96];
    int n = snprintf(s, sizeof(s), "CN1 %c ", letter);
    for(size_t i = 0; i < BYTES; i++)
        n += snprintf(s + n, sizeof(s) - n, "%02x", a->bits[i]);
    n += snprintf(s + n, sizeof(s) - n, " %d %lu\n", a->noise, freqs[a->freq]);
    for(int i = 0; i < n; i += 60) { // shorter than a full USB packet, so each piece is delivered at once
        furi_semaphore_acquire(a->tx, 50);
        furi_hal_cdc_send(USB_CH, (uint8_t*)s + i, MIN(60, n - i));
    }
}

static void flush(App* a) {
    if(!a->held) return;
    size_t want = a->held * sizeof(Rec), got = 0;
    uint32_t seconds = 0;
    for(size_t i = 0; i < a->held; i++)
        seconds += a->block[i].kind == 'S';
    File* f = storage_file_alloc(a->storage);
    if(storage_file_open(f, a->path, FSAM_WRITE, FSOM_OPEN_APPEND)) got = storage_file_write(f, a->block, want);
    storage_file_close(f);
    storage_file_free(f);
    a->card = got == want; // a failed write is lost and shows on the screen; the reader skips a half-written record
    if(a->card) a->saved += seconds;
    a->held = 0;
}

static void keep(App* a, char kind, uint32_t ms, const uint8_t* data, size_t len) {
    if(a->held == BLOCK) flush(a);
    Rec* r = &a->block[a->held++];
    memset(r, 0, sizeof(Rec));
    r->magic[0] = 'C';
    r->magic[1] = 'N';
    r->kind = kind;
    r->freq = a->freq;
    r->ms = ms;
    r->noise = a->noise;
    memcpy(r->data, data, len);
    for(size_t i = 0; i < sizeof(Rec) - 1; i++)
        r->check ^= ((uint8_t*)r)[i];
}

static void told(App* a, uint64_t unix_ms) {
    a->told = unix_ms;
    a->told_ms = furi_get_tick() - a->start;
    if(!a->solo) return;
    keep(a, 'T', a->told_ms, (uint8_t*)&unix_ms, sizeof(unix_ms)); // the computer is back: this closes the time alone
    flush(a);
    a->solo = false;
}

static void alone(App* a) {
    if(!a->solo) {
        a->solo = true;
        uint8_t version = 1;
        keep(a, 'H', furi_get_tick() - a->start, &version, 1);
        if(a->told) keep(a, 'T', a->told_ms, (uint8_t*)&a->told, sizeof(a->told));
    }
    keep(a, 'S', furi_get_tick() - a->start, a->bits, BYTES);
    if(a->held == BLOCK) flush(a);
}

// The computer's second we are in, by our own clock. Without a time from the computer, just our own seconds.
static uint32_t second(App* a) {
    uint32_t ms = furi_get_tick() - a->start;
    return a->told ? (uint32_t)((a->told + (ms - a->told_ms)) / 1000) : ms / 1000;
}

static bool serve(App* a, bool* question) {
    uint8_t b[CDC_DATA_SZ];
    int32_t got = furi_hal_cdc_receive(USB_CH, b, sizeof(b));
    bool answered = false;
    for(int32_t i = 0; i < got; i++) {
        if(*question && b[i] >= 'a' && b[i] <= 'z') {
            fresh(a);
            answer(a, b[i]);
            a->linked = answered = true;
        }
        *question = b[i] == '?';
        if(b[i] == '@') {
            a->digits = 1;
            a->number = 0;
        } else if(a->digits && b[i] >= '0' && b[i] <= '9' && a->digits < 15) {
            a->number = a->number * 10 + (b[i] - '0');
            a->digits++;
        } else {
            if(b[i] == '\n' && a->digits == 14) told(a, a->number); // 13 digits: any time from 2001 to 2286
            a->digits = 0;
        }
    }
    return answered;
}

int32_t common_noise_app(void* p) {
    UNUSED(p);
    App* a = malloc(sizeof(App)); // zeroed by the system
    a->queue = furi_message_queue_alloc(16, sizeof(Ev));
    a->mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    a->tx = furi_semaphore_alloc(1, 1);
    a->start = furi_get_tick();
    a->storage = furi_record_open(RECORD_STORAGE);
    a->card = storage_simply_mkdir(a->storage, EXT_PATH("apps_data")) && storage_simply_mkdir(a->storage, FOLDER);
    uint8_t id[6];
    furi_hal_random_fill_buf(id, sizeof(id));
    snprintf(a->path, sizeof(a->path), FOLDER "/%02x%02x%02x%02x%02x%02x.cnl", id[0], id[1], id[2], id[3], id[4], id[5]);

    ViewPort* view = view_port_alloc();
    view_port_draw_callback_set(view, draw, a);
    view_port_input_callback_set(view, on_input, a);
    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, view, GuiLayerFullscreen);

    subghz_devices_init();
    a->radio = subghz_devices_get_by_name(SUBGHZ_DEVICE_CC1101_INT_NAME);
    subghz_devices_begin(a->radio);
    subghz_devices_reset(a->radio);
    subghz_devices_load_preset(a->radio, FuriHalSubGhzPresetOok270Async, NULL);
    listen(a);

    // Add a second USB port beside the command line's. The command line stays on: turning it off and on would remove our port.
    furi_hal_usb_unlock();
    bool usb = furi_hal_usb_set_config(&usb_cdc_dual, NULL);
    if(usb) furi_hal_cdc_set_callbacks(USB_CH, (CdcCallbacks*)&usb_callbacks, a);

    uint32_t asked = furi_get_tick(), last = 0;
    bool question = false, run = true;
    while(run) {
        Ev ev;
        if(furi_message_queue_get(a->queue, &ev, TICK) == FuriStatusOk) {
            if(ev.type == EvInput) {
                if(ev.input.type == InputTypeLong && ev.input.key == InputKeyBack) run = false; // long, so a pocket is less likely to
                int step = ev.input.key == InputKeyRight ? 1 : ev.input.key == InputKeyLeft ? -1 : 0;
                if(ev.input.type == InputTypeShort && step) {
                    furi_mutex_acquire(a->mutex, FuriWaitForever);
                    a->freq = (a->freq + COUNT_OF(freqs) + step) % COUNT_OF(freqs);
                    furi_mutex_release(a->mutex);
                    listen(a);
                    view_port_update(view);
                }
            } else if(serve(a, &question)) {
                asked = furi_get_tick();
                view_port_update(view);
            }
            continue;
        }
        if(usb && serve(a, &question)) { // in case the event for a question was lost
            asked = furi_get_tick();
            view_port_update(view);
        }
        a->ring[a->at] = (int16_t)(subghz_devices_get_rssi(a->radio) * 10);
        a->at = (a->at + 1) % SAMPLES;
        if(a->n < SAMPLES) a->n++;
        if(a->linked && furi_get_tick() - asked > 3000) a->linked = false;
        if(furi_get_tick() - asked > 3000 && second(a) != last) { // nobody is asking: count alone
            last = second(a);
            fresh(a);
            alone(a);
            view_port_update(view);
        }
    }
    flush(a);

    if(usb) {
        furi_hal_cdc_set_callbacks(USB_CH, NULL, NULL);
        furi_hal_usb_unlock();
        furi_hal_usb_set_config(&usb_cdc_single, NULL); // back to normal
    }

    subghz_devices_idle(a->radio);
    subghz_devices_sleep(a->radio);
    subghz_devices_end(a->radio);
    subghz_devices_deinit();

    gui_remove_view_port(gui, view);
    furi_record_close(RECORD_GUI);
    view_port_free(view);
    furi_record_close(RECORD_STORAGE);
    furi_semaphore_free(a->tx);
    furi_mutex_free(a->mutex);
    furi_message_queue_free(a->queue);
    free(a);
    return 0;
}
