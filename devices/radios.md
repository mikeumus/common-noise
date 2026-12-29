# Radios

These radios and wireless cards can add to the noise map. None of them can supply the random counts, except the Flipper Zero, which has its own hardware generator. The program supports Meshtastic, MeshCore, the Flipper Zero, and Wi-Fi cards on Linux and macOS today. The Flipper and macOS Wi-Fi have run on real hardware. Meshtastic, MeshCore and Linux Wi-Fi have been tested only with stand-ins. Every other row needs someone to write the support, even where the label is "Noise only". "No" beside "Not confirmed" means we haven't found a way to read it, not that there isn't one.

| Device | Label | Random counts | Radio noise | What it needs |
|---|---|---|---|---|
| **Meshtastic radios** (Heltec, RAK, LilyGO, Seeed and others) | Should work | No, noise only | Yes, in dBm. LoRa bands, set by region | USB or network, and firmware 2.7.25 or newer ([see below](#good-to-know)) [1][2] |
| **MeshCore radios**, companion firmware | Should work | No, noise only | Yes, in dBm. LoRa bands | USB or network, and firmware 1.11 or newer [3][4] |
| **Flipper Zero** | Works now | Yes | Yes, in dBm. Sub-GHz | Our app, open on the Flipper. [Small boards](boards.md) covers it |
| **KiwiSDR** you own | Noise only | No | Yes, in dBm. Up to 30 MHz | A small web request: `/s-meter?` plus a quiet frequency in kHz [5] |
| **Public web receivers** (KiwiSDR) | Noise only | No | The same request is open to anyone | The owner's permission. It's their antenna and place, not yours [5] |
| **tinySA, tinySA Ultra** | Noise only | No | Yes, in dBm, within about 2 dB once calibrated. 100 kHz to 960 MHz; Ultra goes higher | USB serial `scan` command. Keep it in input mode, because output mode sends a signal [6][7] |
| Other handheld spectrum analysers | Unknown | No | Not confirmed | A documented way to read levels, model by model |
| **RTL-SDR dongles** | Noise only | No | Relative. `rtl_power` prints "dbm", but its own source doubts the maths | Fixed gain, and calibration against a known signal [8] |
| **HackRF One** | Noise only | No | Relative dB. 1 MHz to 6 GHz | `hackrf_sweep`, fixed gain and calibration. It can transmit, so use receive tools only [9][10] |
| **Airspy R2** | Noise only | No | Relative. 24 to 1700 MHz | Fixed gain and calibration [11][12] |
| **LimeSDR-USB** | Noise only | No | Relative. 100 kHz to 3.8 GHz | Fixed gain and calibration. It can transmit, so use receive tools only [12][13] |
| **Wi-Fi cards on macOS** | Works now | No | Yes, in dBm. CoreWLAN reports `noiseMeasurement()` in dBm [24] | `--radio wifi`, or `wifi:en0`. Verified on a MacBook Pro (Apple M4 Pro, BCM4388) on channel 149, 80 MHz: −93 dBm. No extra install |
| **Wi-Fi cards on Linux** | Should work | No | Often, in dBm. Wi-Fi bands. Depends on the driver | `iw dev wlan0 survey dump`, read by the program with `--radio wifi` or `--radio wifi:IFACE`. Tested with simulated output only [14][15][16] |
| **OpenWrt routers** | Noise only | No | Yes, in dBm, if the driver gives it | A read of `iwinfo` on the router [17][18] |
| **UniFi access points** | Unknown | No | Not confirmed. We found no official document for a noise field | Ubiquiti documentation, or a reading from a real one |
| **Thread sticks** (OpenThread) | Noise only | No | Strongest level per channel, in dBm. 2.4 GHz | `scan energy`, many times, keeping the quiet results [19][20] |
| **Zigbee sticks** | No | No | A 0 to 255 energy score, not dBm | A documented conversion to dBm for that stick [21][22] |
| **Bluetooth adapters** | No | No | The standard command gives the strength of a connection, not the noise [23] | Nothing we know of |
| **LoRaWAN gateways** (SX1302 with an extra SX1261 radio) | Noise only | No | Signal-level histogram, with a board offset. LoRa bands | Semtech's spectral scan tool. It can't run beside the gateway's packet forwarder [24] |
| Other LoRaWAN gateways | Unknown | No | Not confirmed | A documented noise reading |
| **Ham radios** with computer control | Noise only | No | S-meter: dB relative to S9, or a raw number | Hamlib and calibration. Read levels only, and never key the transmitter [25][26] |
| Scanners and shortwave receivers | No | No | With computer control, the same as ham radios. Without it, no | A model that Hamlib can read, and calibration |
| **FM radio chips and USB sticks** | No | No | A signal score from 0 to 65535, not dBm [27] | Nothing: the scale has no unit |
| **DAB receivers** | No | No | Signal-to-noise ratio in welle.io, not a noise level [28] | Nothing for a DAB-only radio. An RTL-SDR counts as its own row |
| **433 MHz and weather receivers** using `rtl_433` | Noise only | No | An estimated noise level in dB that changes with gain | `-M noise`, fixed gain and calibration [29] |
| Shop-bought weather stations | Unknown | No | We found none that reports noise | A documented noise reading |
| **GPS receivers** (u-blox M10) | No | No | A noise number with no unit, and an interference score | Useful as a warning light, not as a dBm reading [30] |

## Good to know

- **Why radio can't supply the counts.** The test needs nodes that have nothing to do with each other. Radio noise comes partly from shared sources such as lightning, power lines and machinery [31], so neighbouring receivers can hear the same thing and rise and fall together. That would look like a link between nodes when it's only weather or a motor.
- **Why two kinds of radio can't be compared directly.** The number depends on the antenna, the width of the channel, the gain and how the readings are averaged. Meshtastic averages its last 20 readings. MeshCore skips louder ones and never reports below −120 [1][3]. Wi-Fi noise comes from a different band and channel width again. So compare a radio with itself over time.
- **Can a formula turn radio noise into random bits?** No, not in the sense this project means. A hash or extractor cannot create entropy; it only spreads out the uncertainty already there. A Wi-Fi dBm value is one rounded power estimate per minute, taken from a receiver that shares much of its environment with its neighbours. The program keeps radio noise as a possible explanation beside the counts, never as the source of the counts. Random counts still come from the device's hardware generator.
- **Bluetooth can't join the noise map.** The standard Bluetooth interface gives the received signal strength (RSSI) of a connection or scan, not the receiver's noise floor in dBm [23]. On a MacBook Pro checked on 28 December 2026, `system_profiler SPBluetoothDataType -json` printed `device_rssi` for nearby devices and no noise field. So a Bluetooth adapter with no other feature has no noise reading to contribute, and it also can't supply random counts.
- **Wi-Fi support is on Linux and macOS.** On Linux the program reads `iw dev IFACE survey dump` once a minute; on macOS it asks CoreWLAN for `noiseMeasurement()` through the built-in `osascript`. Neither scans or transmits. Not every Linux driver fills in the noise value. Windows exposes signal strength, not noise [21]. Phones' Wi-Fi and Bluetooth are not reachable from a web page [6].
- **Meshtastic needs 2.7.25, not 2.7.18.** Our own pages said 2.7.18 until 26 December 2026. That version has a place for the number but never fills it in. The code that measures it first appears in 2.7.25, a test release, and 2.7.26 is the first beta with it [1][2].
- **A reading of −120 may mean "nothing measured yet".** It's the starting value in Meshtastic and the lowest value in MeshCore [1][3].
- **Reading never needs a transmission.** Every method above listens or asks over a cable or network. Mesh radios, access points and gateways still send their own normal traffic.
- **Some devices can transmit by mistake.** Take care with HackRF, LimeSDR, tinySA output mode and ham radios. Some ham setups key the transmitter through the serial port's DTR or RTS line [26], so opening the port wrongly could send. A Wi-Fi scan can also send probes; a survey dump only reads [14].
- **The Raspberry Pi's own Wi-Fi is a poor choice.** Its driver refuses a survey while you're connected, changes channel to do one, and puts in a dummy number if the measurement fails [16]. This applies to boards that use the `brcmfmac` driver. To see whether a Linux card reports noise at all, run `iw dev IFACE survey dump`; the program also checks this with `--radio wifi:IFACE`.
- **"Relative" means no fixed zero.** Changes over time are real if the gain never moves. The level itself means nothing until you calibrate it.
- **A quiet band may show the receiver's own noise.** The tinySA's faintest visible signal is −102 dBm at 30 MHz with a 30 kHz filter [7]. Below that, you're measuring the device.
- **Legal note, United States.** FCC rules forbid using unlicensed (Part 15) devices to overhear or record private conversations [32]. A noise level contains no conversation. Never save audio or messages. We haven't checked other countries.

## Sources

Checked in December 2026. We read documents and source code. We ran none of these devices.

1. Meshtastic firmware 2.7.25: [noise measurement](https://github.com/meshtastic/firmware/blob/v2.7.25.104df5f/src/mesh/RadioLibInterface.cpp), and [the same file in 2.7.18](https://github.com/meshtastic/firmware/blob/v2.7.18.fb3bf78/src/mesh/RadioLibInterface.cpp), which has none
2. Meshtastic: [the change that added it](https://github.com/meshtastic/firmware/pull/9347), [releases](https://github.com/meshtastic/firmware/releases), [device list](https://meshtastic.org/docs/hardware/devices/)
3. MeshCore: [noise measurement](https://github.com/meshcore-dev/MeshCore/blob/main/src/helpers/radiolib/RadioLibWrappers.cpp)
4. MeshCore: [statistics format](https://github.com/meshcore-dev/MeshCore/blob/main/docs/stats_binary_frames.md), [companion 1.11 release](https://github.com/meshcore-dev/MeshCore/releases/tag/companion-v1.11.0)
5. KiwiSDR: [manual, "Query/control URLs"](http://kiwisdr.com/info/)
6. tinySA: [USB commands](https://tinysa.org/wiki/pmwiki.php?n=Main.USBInterface)
7. tinySA: [specification](https://tinysa.org/wiki/pmwiki.php?n=Main.Specification), [Ultra specification](https://tinysa.org/wiki/pmwiki.php?n=TinySA4.Specification)
8. RTL-SDR: [`rtl_power` source](https://github.com/osmocom/rtl-sdr/blob/master/src/rtl_power.c)
9. HackRF: [tools, including `hackrf_sweep`](https://hackrf.readthedocs.io/en/latest/hackrf_tools.html)
10. HackRF: [HackRF One](https://hackrf.readthedocs.io/en/latest/hackrf_one.html)
11. Airspy: [Airspy R2](https://airspy.com/airspy-r2/)
12. soapy_power: [one power-spectrum tool for many software radios](https://github.com/xmikos/soapy_power)
13. LimeSDR: [LimeSDR-USB](https://wiki.myriadrf.org/LimeSDR-USB)
14. Linux: [survey fields, with noise in dBm](https://github.com/torvalds/linux/blob/master/include/uapi/linux/nl80211.h)
15. Linux drivers that report noise: [ath9k](https://github.com/torvalds/linux/blob/master/drivers/net/wireless/ath/ath9k/calib.c), [mt76](https://github.com/torvalds/linux/blob/master/drivers/net/wireless/mediatek/mt76/mac80211.c)
16. Linux: [brcmfmac driver](https://github.com/torvalds/linux/blob/master/drivers/net/wireless/broadcom/brcm80211/brcmfmac/cfg80211.c), see `brcmf_cfg80211_dump_survey`
17. OpenWrt: [`iwinfo`](https://github.com/openwrt/iwinfo/blob/master/iwinfo_cli.c)
18. OpenWrt: [`iwinfo` over the router's own interface](https://github.com/openwrt/rpcd/blob/master/iwinfo.c)
19. OpenThread: [command line reference, `scan energy`](https://github.com/openthread/openthread/blob/main/src/cli/README.md)
20. OpenThread: [energy scan result, in dBm](https://openthread.io/reference/struct/ot-energy-scan-result)
21. zigpy: [energy scan command](https://github.com/zigpy/zigpy-cli/blob/dev/README.md)
22. zigpy: [energy scan code and its 255 scale](https://github.com/zigpy/zigpy/blob/dev/zigpy/application.py)
23. Bluetooth: [Core Specification 5.4, HCI commands](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/Core-54/out/en/host-controller-interface/host-controller-interface-functional-specification.html), see `HCI_Read_RSSI`
24. Semtech: [spectral scan tool](https://github.com/Lora-net/sx1302_hal/blob/master/util_spectral_scan/readme.md)
25. Hamlib: [signal level definitions](https://github.com/Hamlib/Hamlib/blob/master/include/hamlib/rig.h), see `RIG_LEVEL_STRENGTH`
26. Hamlib: [`rigctl` manual](https://github.com/Hamlib/Hamlib/blob/master/doc/man1/rigctl.1)
27. Linux: [tuner signal scale](https://github.com/torvalds/linux/blob/master/Documentation/userspace-api/media/v4l/vidioc-g-tuner.rst)
28. welle.io: [readme](https://github.com/AlbrechtL/welle.io)
29. rtl_433: [readme](https://github.com/merbanan/rtl_433)
30. u-blox: [M10 interface description](https://content.u-blox.com/sites/default/files/u-blox-M10-SPG-5.10_InterfaceDescription_UBX-21035062.pdf), see UBX-MON-RF
31. ITU: [Recommendation P.372-18, Radio noise](https://www.itu.int/rec/R-REC-P.372). That neighbouring readings move together is our reasoning from it, not a quote
32. United States: [47 CFR 15.9](https://www.ecfr.gov/current/title-47/chapter-I/subchapter-A/part-15/subpart-A/section-15.9)
