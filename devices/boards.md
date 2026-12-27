# Small boards and maker gadgets

These boards could answer over USB the way the Flipper app does: the computer asks once a second, and the board returns 25 fresh random bytes and, if it has a suitable radio, a noise reading. The labels are defined in [the device guide](README.md). Only the Flipper has an app, and it is the only one we have run on a real device.

| Device | Label | Random counts | Radio noise | What it needs |
|---|---|---|---|---|
| **Flipper Zero** (STM32WB55) | Works now | Yes. The chip has a true random generator fed by an analog circuit [1][2] | Yes. CC1101 radio, dBm: 300-348, 387-464 and 779-928 MHz [3] | [Our app](../flipper/common_noise_app.c) ran on a real one for 16 minutes with no missed seconds. A computer keeps the records over USB |
| **nRF52840 + SX1262 LoRa** (Seeed XIAO nRF52840 kit, RAK4631, LilyGO T-Echo) | Could work | Yes. True random, from thermal noise. Bias correction can be on or off [4] | Yes. SX1262, dBm. The chip covers 150-960 MHz [5]; each board is built for less | New firmware, replacing Meshtastic |
| **ESP32-S3 + SX1262 LoRa** (Seeed XIAO ESP32S3 kit, Heltec V3, LilyGO T-Deck with LoRa) | Could work | Yes, but only with a noise source switched on. Mixed inside the chip [6][7] | Yes. SX1262, dBm, as above | New firmware, with the chip's internal noise source on and Wi-Fi and Bluetooth off |
| **M5Stack Cardputer-Adv** (ESP32-S3) with a LoRa Cap | Could work | As ESP32-S3 | With the Cap: SX1262, 868-923 MHz [8]. Without it: as plain ESP32 | As above |
| **Other nRF52 boards** (nRF52840 dongle or kit, Arduino Nano 33 BLE) | Could work | Yes, as nRF52840 | Yes. Own radio, dBm, 2.4 GHz [9] | New firmware |
| **micro:bit V2** (nRF52833) | Could work | Yes. Same kind of generator [10] | Yes. Own radio, dBm, 2.4 GHz | New firmware. USB serial goes through a second chip [11] |
| **micro:bit V1** (nRF51822) | Could work | Yes. Older version of the generator; it has a driver [12]. "True random" wording: Not confirmed | 2.4 GHz radio. Reading noise in dBm: Not confirmed | New firmware |
| **ESP32-C6** | Could work | As ESP32-S3 | Yes. Its Zigbee/Thread radio measures energy in dBm, 2.4 GHz [13] | New firmware. Which noise source runs beside that radio needs care, see below |
| **ESP32, ESP32-S3, ESP32-C3** without LoRa (dev boards, M5StickC Plus2, Cardputer, Arduino Nano ESP32) | Could work | Yes, only with a noise source on [6] | Partly. Wi-Fi reports a noise floor in dBm with each packet it receives [14] | New firmware. Counts only is the simple version |
| **Raspberry Pi Pico 2 / 2 W** (RP2350) | Could work | Yes. True random generator on a ring oscillator. Raw samples can be read [15] | None on Pico 2. Pico 2 W: Not confirmed | New firmware that reads the generator directly |
| **Raspberry Pi Pico / Pico W** (RP2040) | Could work | Weak. One raw bit from a ring oscillator. Not documented as true random [16] | None on Pico. Pico W: Not confirmed | New firmware, plus careful testing for bias |
| **STM32 boards with a generator** (F405, F407, F429, F7, G4, H5, H7, L4, U5, WB, WL) | Could work | Yes. True random: several ring oscillators combined [2] | WB has a 2.4 GHz radio, WL has LoRa. dBm noise readings: Not confirmed | New firmware |
| **STM32 boards without one** (F103 "Blue Pill", F401 and F411 "Black Pill") | No | None listed for these chips [2][17] | None | A different board |
| **Teensy 4.0 / 4.1** (i.MX RT1062) | Could work | Yes. True random generator [18][19] | None | New firmware. Throw away the first read, see below |
| **Arduino Uno R4** Minima / WiFi (RA4M1) | Could work | Yes. True random generator [20]. Raw or mixed: Not confirmed | Minima: none. WiFi: Not confirmed | A sketch that calls the generator, not `random()` |
| **Arduino Due** (SAM3X) | Could work | Yes. True random generator, one 32-bit value every 84 clock cycles [21] | None | A sketch |
| **SAMD51 boards** (many Adafruit M4 boards) | Could work | Yes. True random generator [22] | None | A sketch |
| **Arduino Uno R3, Nano, Mega** and SAMD21 boards (Zero, MKR, Nano 33 IoT) | No | We found no hardware generator. `random()` is a formula. Datasheet check: Not confirmed | None, or Wi-Fi/LoRa on some models | A different board |

A Meshtastic or MeshCore radio with its **normal firmware** gives noise only. It already works that way with `--radio`; see [radios](radios.md). The rows above mean replacing that firmware.

## Good to know

- **Best cheap board for both jobs:** the Seeed XIAO nRF52840 & Wio-SX1262 kit, listed by its maker at $13.49 before tax in December 2026 [23]. Its random source and its LoRa radio are separate chips. Its LoRa radio covers 862-930 MHz.
- **ESP32 numbers are only true random under a condition.** Wi-Fi, Bluetooth or the internal noise source must be on. Otherwise Espressif says to treat the output as pseudo-random [6]. It doesn't warn you: the numbers keep coming and still look random.
- **On an ESP32, use the internal source, not the radio.** With Wi-Fi or Bluetooth on, the randomness is fed by the radio's own converter. That is too close to using radio noise for the counts, which this project rules out. The internal source (`bootloader_random_enable()`) uses reference-voltage noise, but it can't run beside Wi-Fi, Bluetooth or the ADC [6]. A separate LoRa chip avoids the clash.
- **ESP32 output is never raw.** Espressif's code describes a pseudo-random generator in the chip that real noise is stirred into all the time [7]. The project needs to decide if that is direct enough to count.
- **Don't take random numbers from the LoRa chip.** The SX1262 has a random-number register [5], but common driver code reads it with the receiver on [24]. The counts must not come from a radio.
- **Skip the easy random functions.** The Pico's `pico_rand` library passes everything through a software generator [25]. Teensy's and most Arduinos' `random()` is a formula. On the Uno R4, `random()` does use the hardware, but it drops the sign and scales the result [20]. Firmware should read the hardware register.
- **Raw bits can lean.** With correction off, Nordic doesn't guarantee equal ones and zeros [4]. Correction evens them out and is slower. Either is fast enough for 200 bits a second, but every node of one type must use the same setting.
- **Pico 2 can be slow now and then.** A read can take over 100 times the average when a built-in check fails [15]. Firmware should keep a time limit and report a missed second.
- **Pico needs its clock set up normally.** If the processor runs from the same ring oscillator, the bits aren't random. Raspberry Pi says this source isn't good enough for security [16].
- **Teensy 4 may start with stale bits.** NXP says its chip starts up with old bits in the generator, and its older driver returned non-random bits on the first read [19]. Whether Teensy's own library handles this: Not confirmed.
- **A "noise floor" can be a placeholder.** Meshtastic starts from -120 dBm until it has real samples [26]. New firmware should send 0 for "none yet", as the Flipper app does.
- **The computer side needs small changes too.** `--flipper PORT` would talk to any board that gives the same answer, but it would record the board as a Flipper. Each board needs its own name in `source`, or a faulty model can't be found later.
- **Replacing firmware wipes what the board did before.** A Meshtastic node stops being one. Use a spare.

## Sources

Checked on 26 December 2026.

1. [ST, STM32WB55 datasheet](https://www.st.com/resource/en/datasheet/stm32wb55cc.pdf), section 3.19, and [Flipper Zero tech specs](https://docs.flipper.net/zero/development/hardware/tech-specs). The firmware reads the generator directly: [furi_hal_random.c](https://github.com/flipperdevices/flipperzero-firmware/blob/dev/targets/f7/furi_hal/furi_hal_random.c)
2. [ST, AN4230](https://www.st.com/resource/en/application_note/an4230-introduction-to-random-number-generation-validation-using-the-nist-statistical-test-suite-for-stm32-mcus-and-mpus-stmicroelectronics.pdf): how the generator works, and which chips have it
3. [TI, CC1101 datasheet](https://www.ti.com/lit/ds/symlink/cc1101.pdf)
4. [Nordic, nRF52840 random generator](https://docs.nordicsemi.com/r/bundle/ps_nrf52840/page/rng.html)
5. [Semtech, SX1261/2 datasheet](https://cdn.sparkfun.com/assets/6/b/5/1/4/SX1262_datasheet.pdf), section 13.5.4 (signal level in dBm) and the register table. Boards: [RAK4631](https://meshtastic.org/docs/hardware/devices/rak-wireless/wisblock/core-module/), [T-Echo](https://meshtastic.org/docs/hardware/devices/lilygo/techo/), [Heltec V3](https://heltec.org/project/wifi-lora-32-v3/), [XIAO ESP32S3 kit](https://wiki.seeedstudio.com/wio_sx1262_with_xiao_esp32s3_kit/), [T-Deck](https://meshtastic.org/docs/hardware/devices/lilygo/tdeck/?t-deck=t-deck)
6. Espressif, random number generation: [ESP32](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/system/random.html), [S3](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/system/random.html), [C3](https://docs.espressif.com/projects/esp-idf/en/stable/esp32c3/api-reference/system/random.html), [C6](https://docs.espressif.com/projects/esp-idf/en/stable/esp32c6/api-reference/system/random.html)
7. [Espressif, hw_random.c](https://github.com/espressif/esp-idf/blob/master/components/esp_hw_support/hw_random.c)
8. M5Stack: [Cardputer-Adv](https://docs.m5stack.com/en/core/Cardputer-Adv), [Cap LoRa868](https://docs.m5stack.com/en/cap/Cap_LoRa868), [Cardputer](https://docs.m5stack.com/en/core/Cardputer), [StickC Plus2](https://docs.m5stack.com/en/core/M5StickC%20PLUS2)
9. [Nordic, nRF52840 radio](https://docs.nordicsemi.com/r/bundle/ps_nrf52840/page/radio.html), and [Nordic's driver](https://github.com/NordicSemiconductor/nrfx/blob/v2.11.0/hal/nrf_radio.h), which gives the unit as dBm
10. [Nordic, nRF52833 random generator](https://docs.nordicsemi.com/r/bundle/ps_nrf52833/page/rng.html)
11. micro:bit hardware: [V2](https://tech.microbit.org/hardware/2-0-revision/), [V1.5](https://tech.microbit.org/hardware/1-5-revision/)
12. [Zephyr, nRF5 random driver](https://github.com/zephyrproject-rtos/zephyr/blob/main/drivers/entropy/entropy_nrf5.c), which lists the nRF51822
13. [Espressif, 802.15.4 radio functions](https://github.com/espressif/esp-idf/blob/master/components/ieee802154/include/esp_ieee802154.h)
14. [Espressif, Wi-Fi packet details](https://github.com/espressif/esp-idf/blob/master/components/esp_wifi/include/local/esp_wifi_types_native.h)
15. [Raspberry Pi, RP2350 datasheet](https://datasheets.raspberrypi.com/rp2350/rp2350-datasheet.pdf), section 12.12
16. [Raspberry Pi, RP2040 datasheet](https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf), section 2.17.5
17. [Zephyr, STM32 chip descriptions](https://github.com/zephyrproject-rtos/zephyr/tree/main/dts/arm/st): no generator listed for F103, F401 or F411
18. [NXP, i.MX RT1060 reference manual](https://www.pjrc.com/teensy/IMXRT1060RM_rev3.pdf), section 7.6, and [PJRC, Teensy 4.0](https://www.pjrc.com/store/teensy40.html)
19. [NXP, random generator example notes](https://mcuxpresso.nxp.com/mcuxsdk/latest/html/examples/driver_examples/trng/random/readme.html)
20. [Renesas, RA4M1 datasheet](https://www.renesas.com/en/document/dst/ra4m1-group-datasheet), and [Arduino's code for the Uno R4](https://github.com/arduino/ArduinoCore-renesas/blob/main/cores/arduino/WMath.cpp)
21. [Microchip, SAM3X datasheet](https://ww1.microchip.com/downloads/en/devicedoc/atmel-11057-32-bit-cortex-m3-microcontroller-sam3x-sam3a_datasheet.pdf), chapter 42
22. [Zephyr, SAMD5x chip description](https://github.com/zephyrproject-rtos/zephyr/blob/main/dts/arm/atmel/samd5x.dtsi)
23. [Seeed, XIAO nRF52840 & Wio-SX1262 kit data sheet](https://files.seeedstudio.com/Bazaar/product_pdf/102010710.pdf)
24. [RadioLib, SX126x driver](https://github.com/jgromes/RadioLib/blob/master/src/modules/SX126x/SX126x.cpp), `randomByte`
25. [Raspberry Pi, pico_rand](https://github.com/raspberrypi/pico-sdk/blob/master/src/rp2_common/pico_rand/include/pico/rand.h)
26. Meshtastic firmware: [RadioLibInterface.h](https://github.com/meshtastic/firmware/blob/master/src/mesh/RadioLibInterface.h)
