# Common Noise on a Flipper Zero

A Flipper Zero has both things a node can use: a hardware random generator and a radio that measures noise. This small app hands both to a computer over USB, once a second. The computer keeps the time and the records.

**It only listens.** Nothing in the app transmits by radio.

> **Tested on one Flipper so far,** with official firmware 1.5.1 and a Mac: 16 minutes with no missed seconds after the first partial minute. Linux and other firmware are untested. [Tell us how yours went.](https://github.com/mikeumus/common-noise/issues/new/choose)

## You need

- A Flipper Zero with an SD card
- A Mac or Linux computer with Python 3.9 or newer, and `git`
- A USB cable that carries data. Some only charge

## Set it up

**1. Download the project.**

```sh
git clone https://github.com/mikeumus/common-noise ~/common-noise-src
```

**2. Put the app on the Flipper.** Connect it and close qFlipper, which would hold the connection. This downloads Flipper's own build tool, builds the app, copies it to the SD card and opens it.

```sh
python3 -m venv ~/cn-flipper
~/cn-flipper/bin/pip install ufbt
cd ~/common-noise-src/flipper && ~/cn-flipper/bin/ufbt launch
```

Next time, open it on the Flipper from **Apps → Tools → Common Noise**.

**3. Start counting.** Leave the app open.

```sh
cd ~/common-noise-src
python3 common_noise.py init              # once: makes a random node id
python3 common_noise.py run --flipper     # Ctrl-C stops it
```

It should say `Flipper connected`. **After 12 minutes**, run `python3 common_noise.py health` in a second terminal, from the same folder. It says `ok` or names a fault.

The left and right buttons change the frequency it listens on. Pick one and stay on it, so your readings can be compared.

## If something goes wrong

| What you see | Try |
|---|---|
| `no answer from a Flipper` | Open the app on the Flipper, and close qFlipper |
| Still no answer | Unplug it, wait five seconds, and plug it back in. Ours needed this twice |
| `ufbt` can't find the Flipper | Close the app and qFlipper, check the cable, then run it again |
| `not allowed to open the Flipper's port` (Linux) | Add yourself to the `dialout` group, then log out and in |
| The app won't open after a firmware update | Run `ufbt update`, then `ufbt launch` again |

The recording waits if the Flipper disconnects and carries on when it returns. The missing seconds are left empty.

## For AI agents

Read [AGENTS.md](../AGENTS.md) first; its questions and rules all apply. Also:

1. Ask before downloading the project, before installing `ufbt` (it downloads Flipper's build tools too), and before `ufbt launch`, which puts an app on the person's Flipper.
2. Ask the person to close qFlipper. Don't force it to close.
3. Never update, change or reset the Flipper's firmware or settings. Never add radio transmission to the app.
4. Success is `Flipper connected`, then after 12 minutes `health --json` with `verdict: ok` and `verify --json` with `problem_count: 0`.
5. If it can't connect, ask the person to replug it and to check that the app is open. You can't see its screen.

## How it talks

The app adds a second USB serial port, which exists only while it is open. The first stays with the Flipper's own command line. The computer sends `?` and one letter, and the app answers with one line:

```
CN1 <the same letter> <25 fresh random bytes in hex> <noise in tenths of a dBm> <frequency in Hz>
```

The bits are made after the question arrives. Noise is `0` when there is no reading.
