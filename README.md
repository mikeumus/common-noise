<img src="media/logo.png" alt="Common Noise logo: a hidden letter c in a field of cream dots on blue" width="112">

# Common Noise

Common Noise is an open network of hardware random-number generators sitting beside mesh radios such as Meshtastic and MeshCore nodes. Each node counts random bits once a second, on the same clock, and keeps a record in which later changes show. With a radio attached, the same record also logs how noisy the airwaves are.

**[See the page and the film](https://commonnoise.org/)** · **[Hand it to your AI agent](AGENTS.md)** · **[What we know so far](https://commonnoise.org/evidence/)**

> **This is an early draft.** Two nodes, a Flipper Zero and a small Linux computer, are running in one place, and [their data is public](https://github.com/mikeumus/common-noise-data), also through a [read-only API](https://api.commonnoise.org). A [pooled dataset](https://huggingface.co/datasets/common-noise/common-noise) puts it beside quantum and beacon numbers, space weather and news counts, updated weekly. The program's tests pass on Linux and macOS with simulated input. It has had one clean 16-minute run on an ARM Linux computer's hardware generator, and another on a Flipper Zero. It has never run on a real Raspberry Pi, with a real Meshtastic or MeshCore radio, or on a real Linux Wi-Fi card. Wi-Fi on one MacBook has been read. If you run it, you're testing it. [Tell us what happened.](https://github.com/mikeumus/common-noise/issues/new/choose)

## Join

You need a Raspberry Pi 4 or 5, or another Linux computer that has `/dev/hwrng`. A Meshtastic radio (firmware 2.7.25 or newer) or a MeshCore companion radio (1.11 or newer) on USB or on your network adds noise readings. On Linux or macOS, a Wi-Fi card that reports its noise floor in dBm can add them too. Radios keep their normal firmware.

**Have a radio or Wi-Fi card but no Pi?** Any Mac or Linux computer can log a radio's noise. A Linux or macOS computer with a reporting Wi-Fi card can log Wi-Fi noise. See [Radio only](#radio-only).

**Have a Flipper Zero?** It can supply the random counts and the noise by itself. See [the Flipper guide](flipper/README.md).

**Have something else?** [The device guide](devices/README.md) covers more than 100 phones, computers, boards, generators and radios.

```sh
mkdir -p ~/common-noise && cd ~/common-noise
curl -fLO https://commonnoise.org/common_noise.py

python3 common_noise.py check    # what can this computer do? changes nothing
python3 common_noise.py init     # makes a random node id

# a Pi lets only admins read its generator; this gives your user access until the next reboot
sudo chgrp "$(id -gn)" /dev/hwrng && sudo chmod g+r /dev/hwrng

python3 common_noise.py run      # starts counting; Ctrl-C stops it
```

The program is [one file](common_noise.py) with no dependencies. Read it before you run it. To check your download, compare `sha256sum common_noise.py` with [`SHA256SUMS`](SHA256SUMS).

**With a radio**, install the Meshtastic package first:

```sh
python3 -m venv ~/cn
~/cn/bin/pip install meshtastic
~/cn/bin/python common_noise.py run --radio usb     # or --radio tcp:HOST
```

For MeshCore, install `meshcore` (Python 3.10 or newer) and use `--radio meshcore:usb`, `--radio meshcore:PORT` or `--radio meshcore-tcp:HOST`.

**After 12 minutes**, open a second terminal and run `cd ~/common-noise && python3 common_noise.py health`. It says `ok` or names a fault. It never shows scores, so nobody is tempted to hunt for patterns by eye.

**To keep it running after a reboot**, use [`common-noise.service`](common-noise.service). The steps are at the top of the file.

**No Pi?** After `init`, `run --practice` works on any Mac or Linux computer. Practice data is marked and never counted.

## Radio only

A radio by itself can add to the noise map, but not to the random counts. Those need a hardware generator in the computer. [The radio guide](https://commonnoise.org/radio/) covers setup, supported radios and common problems.

```sh
~/cn/bin/python common_noise.py init
~/cn/bin/python common_noise.py run --radio usb --radio-only             # Meshtastic
~/cn/bin/python common_noise.py run --radio meshcore:usb --radio-only    # MeshCore
~/cn/bin/python common_noise.py run --radio wifi --radio-only            # Linux Wi-Fi card
~/cn/bin/python common_noise.py noise                                    # in a second terminal: what it has heard
```

Wi-Fi needs no Python package. On Linux it uses the `iw` command; on macOS it uses CoreWLAN through the built-in `osascript`. Name one card with `--radio wifi:IFACE`, such as `wifi:wlan0` or `wifi:en0`. It reads the current channel with `iw dev IFACE survey dump` on Linux, or CoreWLAN's `noiseMeasurement()` on macOS; it does not scan or transmit. Not every Wi-Fi driver fills in a noise value. The macOS reader was verified on one MacBook Pro (Apple M4 Pro, BCM4388) at −93 dBm; the Linux reader has been tested with simulated output, not yet on a real Linux card. Bluetooth adapters do not expose a noise floor in dBm through their standard interface, only the signal strength of a connection or scan, so they cannot add to the noise map. Wi-Fi on Windows is not read yet, and a Bluetooth or Wi-Fi device still cannot supply the random counts.

Software-defined radios, LoRaWAN gateways, ham radios and Bluetooth connections aren't supported yet. If yours reports its noise floor in dBm, [tell us](https://github.com/mikeumus/common-noise/issues/new/choose).

## What it does with your data

It stays on your computer, in `~/.common-noise`, about 1 MB a day. `common_noise.py` has no code for uploading. We're building [a public feed](feed/README.md), and sending to it will be your choice, with a separate program. It isn't open yet. The first node's records are posted [on GitHub](https://github.com/mikeumus/common-noise-data) about every five minutes.

| Kept | Thrown away |
|---|---|
| Random counts, once a second | Messages |
| Noise floor, channel use, uptime and channel settings from your own radio | Positions and names |
| A random node id, plus an area if you type one | Anything about other people's nodes |

- **Your phone app may miss messages.** A radio hands each incoming message to one connected app. While `--radio` is on, that may be this program, which discards it. Use a second radio, or run without `--radio`.
- **The radio library sees more than we keep.** It receives whatever your radio passes to a connected app. This program keeps the fields above and drops the rest.
- **`--area` is optional.** It's exported with your data, so keep it as coarse as a country or city.

## What a few small changes could unlock

| | How | Status |
|---|---|---|
| **A map of radio noise** | Log the number the radio already measures | Built. Tried on a Flipper Zero, not yet on a mesh radio |
| **Better places for nodes** | See which rooftops are noisy before you climb | Follows from the map |
| **Dice nobody owns** | Each node seals a random number, then reveals it; the sum is a draw anyone can check | Design only. It needs a rule for nodes that refuse to reveal. Never use public randomness for passwords or keys |
| **A fair test of an old question** | Publish the rules first, then look at the data once | [The rules for the first study](studies/shared-days/README.md) are fixed. Its first day is New Year 2027 |
| **Real noise for classrooms** | Hardware noise next to a control made from a public formula | Follows from the first nodes |
| **Fair bits from uneven noise** | A secret key picks bits; odd or even gives the answer. [Film and guide](https://commonnoise.org/noise-to-bits/) | [Program built](noise-to-bits/README.md), tried only on made-up noise. [Maths proved](noise-to-bits/proofs/README.md) and checked by computer |

## The old question

From 1998 the Global Consciousness Project ran random generators around the world and reported that they shift during big shared events. We re-analysed its public data. In the time windows that project chose, the shift is there. In six other sets of windows, chosen by other rules, it isn't.

We don't know why. [The evidence page](https://commonnoise.org/evidence/) has the method, every number and the limits. New data, with the rules fixed before anyone looks, is how to find out. "Nothing there" would be a real answer. **Joining says nothing about what you believe.**

Others have asked it too. [Similar projects](SIMILAR-PROJECTS.md) lists them, and one may suit you better.

## Radio noise is never the random source

Nearby radios hear the same storms, machines and transmitters, so their noise rises and falls together for ordinary reasons. If that fed the random counts, it would look like a discovery. The counts come only from the computer's hardware generator, and the radio reading is stored beside them as a possible explanation.

## The record

One line of JSON a minute, in a file per UTC day:

| Field | Meaning |
|---|---|
| `v`, `app` | Format version, and the first 12 characters of the program file's SHA-256 |
| `node`, `seq`, `prev` | Node id, line number, and the SHA-256 of the line before |
| `minute` | Unix time of the start of the minute |
| `source` | The generator's driver name, `practice`, or `radio-only` |
| `clock` | `synced` if the computer reported a network-set clock at the start and end of the minute, otherwise `unknown`. Linux is asked through systemd, and a Mac through its kernel. Before 31 December 2026 the program couldn't ask a Mac, so minutes recorded through one always say `unknown` |
| `ones` | 60 counts of ones in 200 bits; `null` marks a missed second. All `null` in a `radio-only` line |
| `control` | 60 counts from a public formula that anyone can recompute |
| `radio` | The latest reading, if a new one arrived: `noise_dbm`, and `channel_pct` and `uptime_s` from Meshtastic. `via` is the radio system (`meshtastic`, `meshcore`, `flipper` or `wifi`) and `setup` is its region and preset, MHz/kHz/spreading factor, or Wi-Fi MHz/width |

- **Fresh bits:** the program throws away up to 2 KB before each count, because the chip and the kernel both keep a queue of older bits.
- **The chain has a limit.** It shows damage and careless edits. It can't stop an owner rewriting the whole file, unless a copy or a timestamp exists somewhere else.
- **Chips are closed designs.** The driver name is stored so that a faulty model can be found and left out.

## Who runs this

[@mikeumus](https://github.com/mikeumus) started Common Noise in December 2026. An AI agent, Claude, wrote most of the code, analysis and film under their direction. Corrections are welcome as [issues](https://github.com/mikeumus/common-noise/issues) or at hello@commonnoise.org.

Code, text and film: [MIT](LICENSE). Data contributed to the network: [CC0](DATA-LICENSE.md). Run the tests with `python3 -m unittest test_common_noise test_feed test_card`. The film's source is in [`film/`](film).

Common Noise is not affiliated with or endorsed by Meshtastic, MeshCore or the Global Consciousness Project. Meshtastic® is a registered trademark of Meshtastic LLC.
