// SPDX-License-Identifier: MIT
// Common Noise for Flipper Zero: hardware random bits and a radio noise reading, once a second.
//
// It only listens. There is no call in this file that transmits by radio, and none should ever be added.
// The computer keeps the clock and the records. It sends "?" and one letter; the answer is one line:
//   CN1 <letter> <25 random bytes in hex> <noise in tenths of a dBm> <frequency in Hz>\n
// The letter comes back unchanged, so an old answer can't be taken for a new one. The bits are made after the question arrives.
#include <furi.h>
#include <furi_hal_random.h>
#include <furi_hal_usb.h>
#include <furi_hal_usb_cdc.h>
#include <gui/gui.h>
#include <input/input.h>
#include <lib/subghz/devices/cc1101_int/cc1101_int_interconnect.h>
#include <lib/subghz/devices/devices.h>

#define USB_CH  1 // channel 0 stays with the Flipper's own command line, so qFlipper keeps working
#define BYTES   25 // 200 bits
#define SAMPLES 64 // noise samples kept, about the last second
#define TICK    10 // ms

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
} App;

static void draw(Canvas* c, void* ctx) {
    App* a = ctx;
    char s[24];
    furi_mutex_acquire(a->mutex, FuriWaitForever);
    canvas_set_font(c, FontPrimary);
    canvas_draw_str(c, 1, 9, "Common Noise");
    canvas_set_font(c, FontSecondary);
    canvas_draw_str_aligned(c, 127, 9, AlignRight, AlignBottom, a->linked ? "recording" : "not linked");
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
    canvas_draw_str_aligned(c, 127, 63, AlignRight, AlignBottom, "listen only");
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
    }
    return answered;
}

int32_t common_noise_app(void* p) {
    UNUSED(p);
    App* a = malloc(sizeof(App)); // zeroed by the system
    a->queue = furi_message_queue_alloc(16, sizeof(Ev));
    a->mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    a->tx = furi_semaphore_alloc(1, 1);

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

    uint32_t shown = 0, asked = 0;
    bool question = false, run = true;
    while(run) {
        Ev ev;
        if(furi_message_queue_get(a->queue, &ev, TICK) == FuriStatusOk) {
            if(ev.type == EvInput) {
                if(ev.input.type == InputTypeShort && ev.input.key == InputKeyBack) run = false;
                int step = ev.input.key == InputKeyRight ? 1 : ev.input.key == InputKeyLeft ? -1 : 0;
                if(ev.input.type == InputTypeShort && step) {
                    furi_mutex_acquire(a->mutex, FuriWaitForever);
                    a->freq = (a->freq + COUNT_OF(freqs) + step) % COUNT_OF(freqs);
                    furi_mutex_release(a->mutex);
                    listen(a);
                    view_port_update(view);
                }
            } else if(serve(a, &question)) {
                shown = asked = furi_get_tick();
                view_port_update(view);
            }
            continue;
        }
        if(usb && serve(a, &question)) { // in case the event for a question was lost
            shown = asked = furi_get_tick();
            view_port_update(view);
        }
        a->ring[a->at] = (int16_t)(subghz_devices_get_rssi(a->radio) * 10);
        a->at = (a->at + 1) % SAMPLES;
        if(a->n < SAMPLES) a->n++;
        if(a->linked && furi_get_tick() - asked > 3000) a->linked = false;
        if(!a->linked && furi_get_tick() - shown >= 1000) { // nobody is asking: show it anyway, but nothing is kept
            fresh(a);
            shown = furi_get_tick();
            view_port_update(view);
        }
    }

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
    furi_semaphore_free(a->tx);
    furi_mutex_free(a->mutex);
    furi_message_queue_free(a->queue);
    free(a);
    return 0;
}
