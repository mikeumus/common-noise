<!-- Made from https://commonnoise.org/radio/ by make_md.py -->

# Got a radio? Log its noise

Your mesh radio, or your computer’s Wi-Fi card, already measures how noisy the airwaves are around it. With a Mac or Linux computer, you can keep that number for a public map of radio noise. You don’t need a Raspberry Pi.

**Nobody has tried this on a real Meshtastic or MeshCore radio, or on a real Linux Wi-Fi card, yet.** Wi-Fi on macOS was verified on one MacBook Pro (Apple M4 Pro, BCM4388), which reported −93 dBm. It passes its tests, including one where the real MeshCore library talks to a simulated radio and one with simulated `iw` output. If you run it, [please tell us what happened](https://github.com/mikeumus/common-noise/issues/new/choose).

## Which radios work

| Radio | Connect by | Firmware | A new reading |
|---|---|---|---|
| **Meshtastic** | USB, or its address on your network | 2.7.25 or newer | Every 15 minutes |
| **MeshCore** | USB, or its address on your network, with the companion firmware | 1.11 or newer | Every minute |
| **Wi-Fi card on Linux** | On the computer that has the card, with `iw` | No change. The driver must report a noise floor in dBm | About every minute |
| **Wi-Fi card on macOS** | On the Mac, with Wi-Fi on and connected | No change. Uses Apple’s CoreWLAN `noiseMeasurement()` | About every minute |
| **Anything else** | Not yet. That includes software-defined radios, LoRaWAN gateways, ham radios and Bluetooth connections. Bluetooth's standard interface gives signal strength, not a noise floor. If yours reports its noise floor in dBm, [tell us about it](https://github.com/mikeumus/common-noise/issues/new/choose). | | |

## What a radio can and can’t add
- **It can add to the noise map.** Each reading is kept with the time and your channel settings.
- **It can’t supply the random numbers.** Nearby radios hear the same storms and machines, so their noise rises and falls together. A hash or equation over that noise cannot add independent randomness. The random counts need a hardware generator in the computer, as in a Raspberry Pi 4 or 5. If yours has one, [do both jobs at once](https://commonnoise.org/#join).

## Do it yourself
1. Download the program. It’s one file, and you can [read it first](https://github.com/mikeumus/common-noise/blob/main/common_noise.py).

```
mkdir -p ~/common-noise && cd ~/common-noise
curl -fLO https://commonnoise.org/common_noise.py
```

2. Install the library for your radio, if it has one. MeshCore’s needs Python 3.10 or newer. Wi-Fi needs no Python package: Linux uses the `iw` command, and macOS uses the built-in CoreWLAN through `osascript`.

   **Meshtastic**

```
python3 -m venv ~/cn && ~/cn/bin/pip install meshtastic
```

   **MeshCore**

```
python3 -m venv ~/cn && ~/cn/bin/pip install meshcore
```

3. Plug the radio in, or be on the computer with the Wi-Fi card, make a random node id, and start.

   **Meshtastic**

```
~/cn/bin/python common_noise.py init
~/cn/bin/python common_noise.py run --radio usb --radio-only
```

   **MeshCore**

```
~/cn/bin/python common_noise.py init
~/cn/bin/python common_noise.py run --radio meshcore:usb --radio-only
```

   **Wi-Fi on Linux or macOS**

```
python3 common_noise.py init
python3 common_noise.py run --radio wifi --radio-only
```

   For a radio on your network, use `--radio tcp:ADDRESS` for Meshtastic or `--radio meshcore-tcp:ADDRESS` for MeshCore. Name one Wi-Fi card with `--radio wifi:IFACE`, such as `--radio wifi:wlan0` on Linux or `--radio wifi:en0` on macOS. It reads the current channel without scanning or transmitting.
4. Open a second terminal and see what it has heard. A first reading can take 16 minutes on Meshtastic, a minute or two on MeshCore, or about a minute on Wi-Fi.

```
cd ~/common-noise
~/cn/bin/python common_noise.py noise
```

Leave it running for as long as you like. Gaps are fine, so a laptop that sleeps is still useful.

## Reading the number

Noise is measured in dBm, and it’s negative. Closer to zero means noisier: −95 is noisier than −110. Compare your own readings over time before comparing them with someone else’s. Antennas, radios and channel settings all change the number, and Meshtastic, MeshCore and Wi-Fi measure it in different ways. Wi-Fi noise is in the Wi-Fi band, not the mesh radio bands, so it would form its own map.

## If it doesn’t work
- **“Permission denied” on Linux:** your user can’t open USB serial ports yet. On most systems, run `sudo usermod -aG dialout "$USER"`, then log out and back in.
- **“No radio found”:** try another cable. Many USB cables only carry power.
- **“Several USB devices”:** name the port, such as `--radio meshcore:/dev/ttyACM0`. For Meshtastic, use `--radio usb:/dev/ttyACM0`.
- **“It gives no noise reading”:** your MeshCore firmware is probably older than 1.11.
- **No Wi-Fi noise reading:** on Linux your driver may not report noise in `iw dev IFACE survey dump`. Check that command, try another interface, or check if `iw` is installed. On macOS, check that Wi-Fi is on and connected, and try `python3 common_noise.py run --radio wifi:en0 --radio-only`. Wi-Fi on Windows is not read yet. Bluetooth adapters cannot provide a noise floor, only signal strength.

## Or hand it to your agent

Paste this into an AI agent that can run commands on the computer beside your radio. It points to [instructions written for agents](https://commonnoise.org/AGENTS.md).

```
Read https://commonnoise.org/AGENTS.md and help me log radio noise for Common Noise with the radio connected to this computer. I only want the radio part. Ask me before you download or install anything, use admin rights, connect to my radio, or send anything anywhere.
```

## What it keeps
- **Kept on your computer:** the noise reading, channel use and uptime where the radio gives them, channel settings such as region, frequency or Wi-Fi channel width, a random node id, and an area if you type one.
- **Thrown away:** messages, positions, names, and anything about other people’s nodes. The library may see some of these. This program doesn’t save them.
- **Nothing is sent.** The program doesn’t transmit by radio or upload anything, and there’s nowhere to send readings yet. The map comes later.
- **Your phone app may miss messages** or fail to connect while the program is using the radio.

Not affiliated with or endorsed by Meshtastic, MeshCore or any Wi-Fi hardware maker. Meshtastic® is a registered trademark of Meshtastic LLC.
