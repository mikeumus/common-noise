# Random generators and security keys

These are things built to make random numbers, and security hardware with a generator inside. Only a few reach Common Noise through Linux without new code, and most of those are no longer made. We haven't tested any of them. The labels are defined in [the device guide](README.md).

"Works through Linux" below means that a driver in the main Linux kernel gives the device to programs as `/dev/hwrng`, which is where our program reads. None of these devices measures radio noise.

| Device | Label | Random counts | Radio noise | What it needs |
|---|---|---|---|---|
| **ChaosKey** | Should work | Yes. Transistor noise. Linux gets the whitened stream; a raw one exists for testing [1][2] | None | Linux 4.1 or newer; the driver is in the kernel [1][3]. No longer made [1] |
| **Araneus Alea I / Alea II** | Should work | Yes. Semiconductor noise. A chip inside combines several samples into each bit, 100 kbit/s [4]. Raw mode: none listed | None | Linux; same driver as ChaosKey [3]. Alea II is discontinued [4] |
| **U2F Zero, Nitrokey FIDO U2F** (older security keys) | Should work | Yes, from a security chip, 32 bytes per request [5][6]. Raw or mixed: Not confirmed | None | Linux with the U2F Zero driver [5][7]. U2F Zero is no longer maintained [8]. Nitrokey's support forum calls its key discontinued [9] |
| **OneRNG** | Could work | Yes. Avalanche diode. Whitening can be switched off [10][11] | None | A small serial-port reader. Its site says it's for sale [10]; the shop page didn't load for us |
| **TrueRNG v3** | Could work | Yes. Avalanche noise, always whitened, over 400 kbit/s [12] | None | A serial-port reader. $69.95, but the seller was "taking a break" in December 2026 [13] |
| **TrueRNGpro** | Could work | Yes. Two noise sources. Raw mode gives measurements, not ready-made bits [14] | None | A serial-port reader. $99, same seller on a break [14] |
| **SwiftRNG** (LE, SwiftRNG, Zn, Pro) | Could work | Yes. Zener diode noise. Raw bytes can be read [15][16] | None | A reader built on the maker's code, for Linux, macOS, FreeBSD or Windows [16]. $199 to $499 [15] |
| **Infinite Noise TRNG** | Could work | Yes. Thermal noise, 300 kbit/s raw. `--raw` skips whitening [17][18] | None | A reader using its driver, for Linux, macOS or Windows. Maker's shop: 30 €, with a 3 to 4 month wait [19] |
| **BitBabbler** Black / White | Could work | Yes. Mixed circuit noise. No processor inside; the raw stream goes to the computer [20] | None | A reader using its `seedd` software. The maker lists AUD$99 and AUD$199, by email order [21]. Page date: Not confirmed |
| **REDOUBLER** (open design) | Could work | Yes. Not whitened. Appears as a USB microphone [22] | None | Build one, then write a sound-input reader |
| **NeuG** firmware (FST-01, Nitrokey Start) | Could work | Yes. Measurement noise in the chip. SHA-256 or lighter CRC-32 output [23] | None | Replace the key's firmware, then a serial-port reader. Still sold: Not confirmed |
| **ID Quantique Quantis, PCIe card** | Could work | Yes. Quantum. Raw mode can be selected [24] | None | A desktop PC, the maker's software and new code. Sold by quote [25] |
| **ID Quantique Quantis, USB** | No | Hidden. The maker says it gives only processed numbers from a formula seeded by the source [24] | None | Nothing would help: there is no raw mode [24] |
| **QsQuantum QRNG USB** | Could work | Maker claims raw quantum bits [26]. Independent test: Not confirmed | None | A serial-port reader. $80.99, seller on a break in December 2026 [26] |
| **Orion** (used by the Global Consciousness Project) | Could work | Yes. Two Zener diodes combined with XOR, about 7,600 bits/s [27] | None | A serial port (RS-232) and a reader. Its maker is gone [27] |
| **PEAR Portable REG, Mindsong MicroREG** (same project) | Could work | Yes, resistor or transistor noise, but masked inside the device [27] | None | A serial port and a reader. Sold today: Not confirmed |
| **Psyleron REG-1** (by former PEAR people) | Could work | USB generator [28]. Raw or masked: Not confirmed | None | A reader; a developer kit existed [28]. Direct online orders had stopped by 2022 [28] |
| **GCP 2.0 "NextGen" generator** | No | Four generators, whitened in stages [29]. We found no way for the host to read it | None | Hosts apply to the project [30]. Local access: Not confirmed |
| **Avalanche-noise circuit** (do it yourself) | Could work | Yes. A transistor or diode run backwards, then turned into bits [31] | None | Build it, plus a board that sends the bits by USB |
| **Geiger counter** | No | Real, but far too slow at background level. See below | None | A strong source, which we don't suggest |
| **YubiKey 5** | No | Hidden. In the certified model, a formula seeded by hardware noise supplies the random numbers [32] | None | No raw mode found |
| **Nitrokey 3** | No | Hidden. Its firmware uses a formula (ChaCha8) seeded by hardware [33] | None | No raw mode found |
| **Other OpenPGP smart cards** | No | An optional command, GET CHALLENGE, returns random bytes [34]. How they are made is up to the card | None | No raw mode in the standard |
| **TPM chip** (in most PCs) | No | Hidden. The standard describes a mixing step between the noise and the output [35] | None | Nothing to add. Linux may still offer it as `/dev/hwrng`, and the program refuses it |
| **Trezor** hardware wallet | No | Can send up to 1,024 bytes, but asks for a button press each time [36] | None | Can't run once a second unattended |
| **Ledger** hardware wallet | No | Has a hardware generator, for apps running on the device [37] | None | A custom app on the wallet. Not a good use of a wallet |

## Good to know

- **Check which generator Linux is using.** If a computer already has one, plugging in another normally doesn't switch to it. Linux switches by itself only if the new one claims better quality, and these drivers don't claim that [3][5][38]. See the choice in `/sys/class/misc/hw_random/rng_current`; an admin can write a new name there. The program saves this name as `source`.
- **A TPM can pass as a generator.** Linux can offer a TPM's random numbers as `/dev/hwrng` [39], but our program refuses them, because the raw source is hidden. Linux turns this off for the TPM built into AMD processors, except the Pluton kind [40].
- **Don't point the program at a serial port.** `COMMON_NOISE_HWRNG` can name another file, but the record would then carry the wrong `source`. A serial device needs proper support first.
- **An XOR mask can hide a broken generator.** The original project flipped bits in a fixed pattern, so the average is always right [27]. For PEAR units this happened in the hardware, for Mindsong in the firmware, and for Orion in the project's software [27]. By our arithmetic, a dead generator stuck on 0 with an alternating mask gives exactly 100 ones out of 200, every second. The average looks perfect. The only clue is that it never varies.
- **Hashing hides more.** Good whitening makes even a weak source look random. That is right for passwords, but bad for spotting faults.
- **Raw isn't automatically better here.** Neighbouring raw bits from an Infinite Noise are linked [17]. That can change how much the counts spread, even when the average is fair. A raw stream needs its own expected range, or light processing that is written down.
- **Speed is rarely a problem.** We count 200 bits a second. To clear old bits, the program also throws away up to 2 KB each time, so it can read about 17,000 bits a second. It stops clearing after 0.2 seconds on slow devices.
- **A Geiger counter can't keep up.** One maker lists background at 20 to 40 counts a minute [41]. A well-known method uses four counts for each bit [42]. That is about 0.1 to 0.2 bits a second, roughly a thousand times too slow.
- **Wear.** We found no published wear limit for constant reading of any device here. Security keys and wallets aren't built for it, so use a spare. For the chip in U2F Zero: Not confirmed.
- **"Quantum" isn't a label we use.** Diode and transistor generators are often sold as quantum too. What matters here is whether a program can reach the source.
- **Easiest to support next:** OneRNG. It appears as a serial port, has published commands and can turn its whitening off [10][11]. The same reader would be most of the work for TrueRNG.

## Not confirmed

- ComScire generators: the maker's site didn't load for us, so we left them out of the table.
- Whether every Linux system includes the ChaosKey, U2F Zero and TPM drivers. They're in the kernel source, but each system chooses what to build.
- Quantis prices today. The maker sells by quote [25]. We found no current price, so we can't say whether they are priced only for labs.

## Sources

Checked in December 2026.

1. [ChaosKey, Altus Metrum](https://altusmetrum.org/ChaosKey/)
2. [chaosread manual, Debian](https://manpages.debian.org/bookworm/chaosread/chaosread.1.en.html)
3. [Linux driver: chaoskey.c](https://github.com/torvalds/linux/blob/master/drivers/usb/misc/chaoskey.c)
4. [Alea II, Araneus](https://www.araneus.fi/products/alea2/en/)
5. [Linux driver: hid-u2fzero.c](https://github.com/torvalds/linux/blob/master/drivers/hid/hid-u2fzero.c)
6. [Nitrokey FIDO U2F firmware: custom.c](https://github.com/Nitrokey/nitrokey-fido-u2f-firmware/blob/master/firmware/src/custom.c)
7. [Linux build options for USB input devices](https://github.com/torvalds/linux/blob/master/drivers/hid/Kconfig)
8. [U2F Zero project](https://github.com/conorpp/u2f-zero)
9. [Nitrokey support forum](https://support.nitrokey.com/t/nitrokey-and-u2f-and-webauthn/2334)
10. [OneRNG](https://onerng.info/)
11. [OpenBSD driver for OneRNG, with its commands](https://github.com/openbsd/src/blob/master/sys/dev/usb/uonerng.c) and [OneRNG firmware](https://github.com/OneRNG/firmware/blob/master/cdc_app.c)
12. [TrueRNG v3, ubld.it](https://ubld.it/truerng_v3)
13. [TrueRNG v3 shop page](https://www.tindie.com/products/ubldit/truerng-v3/)
14. [TrueRNGpro shop page](https://www.tindie.com/products/ubldit/truerngpro)
15. [SwiftRNG models, TectroLabs](https://tectrolabs.com/swiftrng/)
16. [SwiftRNG software](https://github.com/tectrolabs/swiftrng) and [its raw reader](https://github.com/tectrolabs/swiftrng/blob/master/linux-and-macOS/swrng/README.md)
17. [Infinite Noise project](https://github.com/leetronics/infnoise)
18. [Infinite Noise driver guide](https://github.com/leetronics/infnoise/blob/master/software/README.md)
19. [Infinite Noise shop page](https://leetronics.de/en/shop/infinite-noise-trng/)
20. [How BitBabbler works](http://bitbabbler.org/how.html)
21. [BitBabbler ordering](http://bitbabbler.org/buy.html)
22. [REDOUBLER](https://github.com/alwynallan/redoubler)
23. [NeuG guide](https://github.com/jj1bdx/neug/blob/master/README) (a copy of the project)
24. [Quantum generator questions, ID Quantique](https://www.idquantique.com/random-number-generation/qrng-frequently-asked-questions)
25. [How to buy, ID Quantique](https://www.idquantique.com/random-number-generation/how-to-buy/)
26. [QsQuantum shop page](https://www.tindie.com/products/frank82158/qsquantum-qrng-usb-true-random-number-generator/)
27. [Global Consciousness Project, generator design](https://web.archive.org/web/2023/https://noosphere.princeton.edu/reg.html) (archived copy)
28. [Psyleron](https://web.archive.org/web/2022/http://www.psyleron.com/) (archived copy)
29. [GCP 2.0 paper, HeartMath Institute](https://www.heartmath.org/assets/uploads/2024/01/global-consciousness-project-2.pdf)
30. [GCP 2.0](https://gcp2.net/)
31. [Avalanche-noise generator, a worked design](http://holdenc.altervista.org/avalanche/)
32. [YubiKey 5 FIPS security policy](https://sec-certs.org/fips/1b0c00bf165404fa/target.txt). It covers the certified model. That GET CHALLENGE uses the same path is our reading
33. [Trussed, the firmware layer in Nitrokey 3](https://github.com/trussed-dev/trussed/blob/main/src/service.rs) and [Nitrokey 3 firmware](https://github.com/Nitrokey/nitrokey-3-firmware)
34. [OpenPGP card standard 3.4.1](https://gnupg.org/ftp/specs/OpenPGP-smart-card-application-3.4.1.pdf)
35. [TPM 2.0 standard, part 1, section 11.4.11](https://trustedcomputinggroup.org/wp-content/uploads/TPM-2.0-1.83-Part-1-Architecture.pdf)
36. [Trezor firmware: get_entropy.py](https://github.com/trezor/trezor-firmware/blob/main/core/src/apps/misc/get_entropy.py)
37. [Ledger cryptography functions](https://developers.ledger.com/docs/device-app/references/cryptography-api)
38. [Linux generator core: core.c](https://github.com/torvalds/linux/blob/master/drivers/char/hw_random/core.c)
39. [Linux TPM code: tpm-chip.c](https://github.com/torvalds/linux/blob/master/drivers/char/tpm/tpm-chip.c)
40. [Linux TPM code: tpm_crb.c](https://github.com/torvalds/linux/blob/master/drivers/char/tpm/tpm_crb.c)
41. [GMC-320 Plus Geiger counter](https://www.gqelectronicsllc.com/comersus/store/comersus_viewItem.asp?idProduct=4579)
42. [HotBits: how it works](https://www.fourmilab.ch/hotbits/how3.html)
