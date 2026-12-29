# Computers and everyday devices

This page covers the computers, phones and gadgets people already own. The labels are explained in [Which devices can join?](README.md)

Many chips mix or "condition" their noise before a program can see it. The third column says **raw**, **mixed**, or **Not confirmed** for each one. By our rule, a mixed stream doesn't qualify, even when the noise underneath is real.

"Plug-in radio" means a Meshtastic or MeshCore radio. The program supports both, but has not run with a real one yet. On Linux and macOS, a Wi-Fi card that reports its noise floor in dBm can also log noise with `--radio wifi`; see [Radios](radios.md). The macOS reader has run on one MacBook; the Linux reader has only been tested with simulated output.

| Device | Label | Random counts | Radio noise | What it needs |
|---|---|---|---|---|
| **ARM Linux computer with a working `/dev/hwrng`** | Works now | One clean 16-minute run on one real computer. Raw or mixed: Not confirmed | Plug-in radio, untested | Run `check`. Other models still need their own test |
| **Raspberry Pi 4, 5** | Should work | `/dev/hwrng`, driver `iproc-rng200` [1][2][3]. Raw or mixed: Not confirmed | Plug-in radio | A test on a real one. Read access to `/dev/hwrng` |
| **Raspberry Pi 1, 2, 3, Zero** | Should work | `/dev/hwrng`, driver `bcm2835-rng` [4][5]. Raw or mixed: Not confirmed | Plug-in radio | The same. Python 3.9 or newer |
| **NVIDIA Jetson** | Should work | The chip has a hardware generator [6]. Which driver feeds `/dev/hwrng`, and whether it is mixed: Not confirmed | Plug-in radio | `/dev/hwrng` must be there. Run `check` and send us the driver name |
| **Orange Pi 5 and other RK3588 boards** | Should work | `/dev/hwrng` on recent kernels [7][8]. Probably mixed: the driver uses "seed" and "reseed" steps. Not confirmed | Plug-in radio | A recent kernel, a test, and an answer on mixing |
| **RK3568 boards** | Should work | `/dev/hwrng`. The driver collects ring-oscillator bits directly [7]. Close to raw, and slightly uneven | Plug-in radio | A test. Uneven bits might trip `health` |
| **Orange Pi 3 and other Allwinner H6 boards** | Should work | `/dev/hwrng`, if the kernel turns it on [9]. Raw or mixed: Not confirmed | Plug-in radio | A kernel with the `sun8i-ce` random option |
| **Older Allwinner boards (H3, H5)** | No | The driver authors found this version unreliable and left it off for these chips [9][10] | Plug-in radio, with `--radio-only` | A [separate generator](generators.md) |
| **BeagleBone (AM335x)** | Should work | `/dev/hwrng`, driver `omap_rng` [11][12]. Uses ring oscillators. Any later mixing: Not confirmed | Plug-in radio | A test on a real one |
| **BeaglePlay (AM62)** | No | The generator is reserved for the chip's secure side [13] | Plug-in radio, with `--radio-only` | A firmware route to it. Not confirmed |
| **Linux PC, Intel chip** | Noise only | Mixed. `RDSEED` and `RDRAND` come after the chip's mixer, with no raw instruction [14] | Plug-in radio, with `--radio-only` | A [separate generator](generators.md) for counts |
| **Linux PC, AMD Ryzen or EPYC** | Could work | **Raw noise exists**, in a register called `TRNG_RAW` [15][16]. Linux reads a different, mixed register [17] | Plug-in radio, with `--radio-only` | A small kernel driver, and a fix for uneven bits |
| **PC with a TPM (Linux)** | Noise only | Mixed, by the TPM design [18]. It can still appear as `/dev/hwrng` [19], but the program refuses it | Plug-in radio, with `--radio-only` | Nothing more for noise. For counts, a [separate generator](generators.md) |
| **Windows PC** | No | Windows' own generator is a software mixer [20]. The TPM is mixed too | Wi-Fi gives signal strength, not noise [21] | The program needs a Windows version, then a radio or [separate generator](generators.md) |
| **Mac** | Noise only | Mixed. The Secure Enclave's noise is processed before use [22], then mixed again by macOS [23] | Plug-in radio with `--radio-only`, or Wi-Fi via `--radio wifi` using CoreWLAN `noiseMeasurement()` in dBm [24] | Wi-Fi on and connected, or a plugin radio. A [separate generator](generators.md) for counts. macOS Wi-Fi verified on one MacBook |
| **Router with OpenWrt, MediaTek MT7622** | Should work | `/dev/hwrng`, driver `mtk_rng` [25][26]. Raw or mixed: Not confirmed. The newer MT7986 has one too, but it is off unless the board's settings turn it on | Many Wi-Fi chips report noise in dBm [27][28]. Not read yet | Room for Python 3, and a test |
| **Other home routers** | No | Depends on the chip. We found none listed for the common MT7621. Others: Not confirmed | Same as above, on OpenWrt | Run `check` on OpenWrt. If it finds a generator, tell us |
| **NAS box** | Noise only | Follows its chip: see the Intel and AMD rows. What each maker's system allows: Not confirmed | Plug-in radio, if the system allows it | Python and USB access |
| **Steam Deck** | Noise only | No usable source found. Linux turns off AMD's firmware TPM as a generator [29]. Not confirmed on a real one | Plug-in radio, with `--radio-only` | Run `check` and tell us |
| **PlayStation, Xbox, Switch** | No | No public route to raw noise found. Not confirmed | None found | Nothing we can add |
| **Chromebook** | No | Its Linux area is a virtual machine. Google's virtual machine software passes in the host's `/dev/urandom` [30] | USB radio inside the Linux area: Not confirmed | A [separate generator](generators.md), if USB can be passed through |
| **Android phone or tablet, Termux** | No | Android blocks apps from its hardware generator [31][32] | Network radio, with `--radio-only`: Not confirmed | See the next row |
| **Android phone or tablet, own app** | Could work | Not from the generator. Some phones give apps raw camera sensor data [33], which includes sensor noise | Wi-Fi scans give signal strength. Android says it doesn't share noise [34] | An app, and a tested way to turn sensor noise into fair bits |
| **iPhone or iPad, own app** | Could work | Not from the generator, which is mixed [22][23]. Some models give apps minimally processed camera data [35] | No public noise reading found. Not confirmed | The same as Android |
| **Phone camera, through a web page** | Being tested | Being tested | None | A separate test is under way |
| **Smartwatch** | No | Apple Watch gives apps the system's mixed stream [23]. Wear OS follows Android's rules | None found | Nothing we can add |
| **Smart speaker or TV** | No | Closed systems. Android TV follows Android's rules. Others: Not confirmed | None found | Nothing we can add |
| **E-reader** | No | Closed systems. Some use chips with a generator, but we found no supported way in. Not confirmed | None found | Nothing we can add |
| **Cloud server or virtual machine** | No | Usually comes from the host. QEMU uses the host's `/dev/urandom` by default [36]. ARM virtual machines get the host kernel's mixed stream [37] | None | Use a real computer |

## Good to know

- **`/dev/hwrng` doesn't prove the bits are raw.** It is only a door. Behind it can be a noise circuit, a TPM, or a virtual machine host. The program refuses the last two. It saves the driver name with every record, so other kinds can be compared or left out later.
- **Names to watch for.** `tpm-rng-0` is mixed. `virtio_rng.0` and `smccc_trng` often mean a virtual machine. `ccp-1-rng` is AMD's mixed output.
- **See yours:** `cat /sys/class/misc/hw_random/rng_current`
- **AMD is the surprise.** Its maker documents three separate outputs: raw, conditioned and fully mixed. Raw is the one we want, but a normal program can't reach it. The register's exact address isn't in the AMD papers we read.
- **AMD chips differ.** Linux offers AMD's mixed generator on some older Ryzen and EPYC chips. Its list for several newer chips leaves it out [38].
- **Raw bits are not fair coins.** Good raw noise can lean toward 0 or 1. `health` expects a near-even split, so a raw source needs a simple, published step to even it out.
- **We couldn't settle the Raspberry Pi question.** The 2711 chip manual lists the generator's interrupt but doesn't describe the generator [39]. The Pi 5 uses the same driver as the Pi 4.
- **Signal strength isn't noise.** Phones and Windows report how loud a nearby network is. The noise map needs the quiet level underneath.
- **Wi-Fi noise isn't mesh-radio noise.** It is a different band and channel width, so it would need its own map.
- **Clock on a router.** The program looks for a systemd file to confirm the time. OpenWrt doesn't use systemd, so records will say `unknown`.

## Sources

Linux kernel files were read from the main branch in December 2026.

1. [Pi 4 and 5 driver, `iproc-rng200.c`](https://github.com/torvalds/linux/blob/master/drivers/char/hw_random/iproc-rng200.c)
2. [Pi 4 hardware description, `bcm2711.dtsi`](https://github.com/torvalds/linux/blob/master/arch/arm/boot/dts/broadcom/bcm2711.dtsi)
3. [Pi 5 hardware description, `bcm2712.dtsi`](https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/broadcom/bcm2712.dtsi)
4. [Older Pi driver, `bcm2835-rng.c`](https://github.com/torvalds/linux/blob/master/drivers/char/hw_random/bcm2835-rng.c)
5. [Older Pi hardware description, `bcm2835-common.dtsi`](https://github.com/torvalds/linux/blob/master/arch/arm/boot/dts/broadcom/bcm2835-common.dtsi)
6. [NVIDIA Jetson Linux guide, OP-TEE sample applications](https://docs.nvidia.com/jetson/archives/r39.2.1/DeveloperGuide/SD/Security/OpTee/SampleApplications.html)
7. [Rockchip driver, `rockchip-rng.c`](https://github.com/torvalds/linux/blob/master/drivers/char/hw_random/rockchip-rng.c)
8. [RK3588 hardware description, `rk3588-base.dtsi`](https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/rockchip/rk3588-base.dtsi)
9. [Allwinner generator, `sun8i-ce-trng.c`](https://github.com/torvalds/linux/blob/master/drivers/crypto/allwinner/sun8i-ce/sun8i-ce-trng.c)
10. [Allwinner chip list, `sun8i-ce-core.c`](https://github.com/torvalds/linux/blob/master/drivers/crypto/allwinner/sun8i-ce/sun8i-ce-core.c)
11. [TI driver, `omap-rng.c`](https://github.com/torvalds/linux/blob/master/drivers/char/hw_random/omap-rng.c)
12. [BeagleBone chip description, `am33xx-l4.dtsi`](https://github.com/torvalds/linux/blob/master/arch/arm/boot/dts/ti/omap/am33xx-l4.dtsi)
13. [AM62 chip description, `k3-am62-main.dtsi`](https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/ti/k3-am62-main.dtsi)
14. [Intel, Digital Random Number Generator guide](https://cdrdv2-public.intel.com/864722/drng-software-implementation-guide.pdf)
15. [AMD, Random Number Generator white paper](https://www.amd.com/content/dam/amd/en/documents/processor-tech-docs/white-papers/amd-random-number-generator.pdf)
16. [AMD, public-use document for its NIST entropy validation](https://csrc.nist.gov/CSRC/media/projects/cryptographic-module-validation-program/documents/entropy/E27_PublicUse.pdf)
17. [AMD driver in Linux, `ccp-dev.c`](https://github.com/torvalds/linux/blob/master/drivers/crypto/ccp/ccp-dev.c) and [`ccp-dev.h`](https://github.com/torvalds/linux/blob/master/drivers/crypto/ccp/ccp-dev.h)
18. [TPM 2.0 Library, Part 1: Architecture, section 11.4.11 (university copy)](https://www.cs.wm.edu/~smherwig/readings/manuals/tcg/tpm2-part1-architecture.pdf)
19. [TPM in Linux, `tpm-chip.c`](https://github.com/torvalds/linux/blob/master/drivers/char/tpm/tpm-chip.c)
20. [Microsoft, `BCryptGenRandom`](https://learn.microsoft.com/en-us/windows/win32/api/bcrypt/nf-bcrypt-bcryptgenrandom)
21. [Microsoft, `WLAN_BSS_ENTRY`](https://learn.microsoft.com/en-us/windows/win32/api/wlanapi/ns-wlanapi-wlan_bss_entry)
22. [Apple Platform Security, Secure Enclave](https://support.apple.com/guide/security/sec59b0b31ff/web)
23. [Apple Platform Security, random number generation](https://support.apple.com/guide/security/seca0c73a75b/web)
24. [Apple, CoreWLAN `noiseMeasurement()`](https://developer.apple.com/documentation/corewlan/cwinterface/noisemeasurement%28%29)
25. [MediaTek driver, `mtk-rng.c`](https://github.com/torvalds/linux/blob/master/drivers/char/hw_random/mtk-rng.c)
26. OpenWrt kernel settings for [MT7622](https://github.com/openwrt/openwrt/blob/main/target/linux/mediatek/mt7622/config-6.18) and [newer MediaTek chips](https://github.com/openwrt/openwrt/blob/main/target/linux/mediatek/filogic/config-6.18)
27. [Linux Wi-Fi interface, `NL80211_SURVEY_INFO_NOISE`](https://github.com/torvalds/linux/blob/master/include/uapi/linux/nl80211.h)
28. [OpenWrt `iwinfo` source](https://github.com/openwrt/iwinfo/blob/master/iwinfo_nl80211.c)
29. [Linux turns off AMD firmware TPM random numbers, `tpm_crb.c`](https://github.com/torvalds/linux/blob/master/drivers/char/tpm/tpm_crb.c)
30. [crosvm virtual generator](https://crosvm.dev/doc/devices/virtio/struct.VirtioRngModule.html)
31. [Android device permissions, `ueventd.rc`](https://android.googlesource.com/platform/system/core/+/refs/heads/main/rootdir/ueventd.rc)
32. [Android security policy, `domain.te`](https://android.googlesource.com/platform/system/sepolicy/+/refs/heads/main/private/domain.te)
33. [Android camera, RAW capability](https://developer.android.com/reference/android/hardware/camera2/CameraMetadata#REQUEST_AVAILABLE_CAPABILITIES_RAW)
34. [Android Wi-Fi `ScanResult`](https://developer.android.com/reference/android/net/wifi/ScanResult)
35. [Apple, capturing photos in RAW](https://developer.apple.com/documentation/avfoundation/capturing-photos-in-raw-and-apple-proraw-formats)
36. [QEMU, `rng-random.c`](https://github.com/qemu/qemu/blob/master/backends/rng-random.c)
37. [Linux ARM virtual machines, `trng.c`](https://github.com/torvalds/linux/blob/master/arch/arm64/kvm/trng.c)
38. [AMD chip list in Linux, `sp-pci.c`](https://github.com/torvalds/linux/blob/master/drivers/crypto/ccp/sp-pci.c)
39. [Raspberry Pi, BCM2711 peripherals](https://datasheets.raspberrypi.com/bcm2711/bcm2711-peripherals.pdf)
