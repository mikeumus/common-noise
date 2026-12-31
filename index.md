<!-- Made from https://commonnoise.org/ by make_md.py -->

# Give your mesh node a second job

Common Noise is an open network of random-number generators sitting beside mesh radios. Joining takes one small program and no new firmware.

**Early draft.** Two nodes, a Flipper Zero and a small Linux computer, are running in one place, and [their data is public](https://github.com/mikeumus/common-noise-data), also through a [read-only API](https://api.commonnoise.org). You can also download it [pooled with quantum and beacon numbers, space weather and news counts](https://huggingface.co/datasets/common-noise/common-noise), updated weekly. The program has had one clean 16-minute run on an ARM Linux computer’s hardware generator, and another on a Flipper Zero. It hasn’t been tried on a Raspberry Pi, with a Meshtastic or MeshCore radio, or on a Linux Wi-Fi card. Wi-Fi on one MacBook has been read. The first people to run it will be testing it, and [hearing what happened](https://github.com/mikeumus/common-noise/issues/new/choose) is a real help.

## Live from the network

Three nodes, recording now. These numbers come straight from the public data repository and refresh every five minutes.

## What a few small changes could unlock

### A public map of radio noise

Your radio already measures the background noise around it. That number is rarely kept. Logged from many rooftops, it would show where shared airwaves are getting crowded, and which spots are quiet enough for the next node.

### Dice that nobody owns

Each node would seal a random number, then reveal it. Added together, they’d make a draw that anyone can check: for a raffle, an audit sample, or who goes first. It still needs a rule for nodes that refuse to reveal, and it must never be used for passwords or keys.

### A fair test of an old question

Do random numbers shift when millions of people share a moment? A new network can fix its rules in public before anyone sees the data. [See what we know so far.](https://commonnoise.org/evidence/)

### Real noise for classrooms

Every minute of hardware noise is stored with a control made from a public formula. Students can see for themselves how often “nothing” looks like something.

[](https://commonnoise.org/noise-to-bits/)

### How uneven noise becomes fair bits

Real noise leans, and it has habits. This two-minute film shows how to get something very close to fair coin flips out of it, and where that can go wrong. There’s a small free program too. [Watch the film or read how it works.](https://commonnoise.org/noise-to-bits/)

## Join with your node

You need a Raspberry Pi 4 or 5, or another Linux machine with a hardware random generator. A Meshtastic or MeshCore radio on USB or your network adds noise readings. On Linux or macOS, a Wi-Fi card can add them too.

**Have a Flipper Zero?** It can supply the random counts and the radio noise by itself. [Follow the Flipper guide](https://github.com/mikeumus/common-noise/blob/main/flipper/README.md). For anything else, [check the device guide](https://github.com/mikeumus/common-noise/blob/main/devices/README.md).

**Have a radio or Wi-Fi card but no Pi?** A Mac or Linux computer with a radio can log its noise, and a Linux or macOS computer can log its Wi-Fi noise, for the map. [Follow the radio-only guide](https://commonnoise.org/radio/). Bluetooth adapters cannot provide a noise floor, only signal strength.

### Do it yourself
1. Download the program. It’s one file, and you can [read it first](https://github.com/mikeumus/common-noise/blob/main/common_noise.py).

```
mkdir -p ~/common-noise && cd ~/common-noise
curl -fLO https://commonnoise.org/common_noise.py
```

2. See what your computer can do, then make a random node id.

```
python3 common_noise.py check
python3 common_noise.py init
```

3. Let your user read the generator, then start counting. The first line needs admin rights and lasts until the next reboot.

```
sudo chgrp "$(id -gn)" /dev/hwrng && sudo chmod g+r /dev/hwrng
python3 common_noise.py run
```

4. Or start with a Meshtastic radio connected. For MeshCore or Wi-Fi on Linux or macOS, see the [radio guide](https://commonnoise.org/radio/).

```
python3 -m venv ~/cn
~/cn/bin/pip install meshtastic
~/cn/bin/python common_noise.py run --radio usb
```

5. After 12 minutes, open a second terminal and check that it’s healthy.

```
cd ~/common-noise
python3 common_noise.py health
```

No Pi? Add `--practice` to `run` on any Mac or Linux computer. Practice data is marked and never counted.

To keep it running after a reboot, use the [service file](https://github.com/mikeumus/common-noise/blob/main/common-noise.service).

### Hand it to your agent

Paste this into an AI agent that can run commands on your Pi. It points to [instructions written for agents](https://commonnoise.org/AGENTS.md).

```
Read https://commonnoise.org/AGENTS.md and help me join Common Noise with this computer. Ask me before you download or install anything, use admin rights, connect to my radio, or send anything anywhere.
```

**The instructions say to ask you before**
- downloading or installing anything, or using admin rights
- connecting to your radio
- recording even a rough location
- sending your data anywhere

**And never to**
- send test packets over the mesh
- read or collect other people’s messages
- go looking for patterns in the counts

SHA-256 of `common_noise.py`: `528028672e5475299575295d08e8332948867fcca0742ffd024bee1f1c1895f6`

## Your messages stay out of it

### Kept on your computer
- Random counts, once a second
- Noise floor, channel use, uptime and channel settings from your own radio
- A random node id, and an area if you type one

### Thrown away
- Messages
- Positions and names
- Anything about other people’s nodes

### Worth knowing
- The program uploads nothing. We’re building [a public feed](https://github.com/mikeumus/common-noise/blob/main/feed/README.md), and sending to it will be your choice. It isn’t open yet
- While the program is connected to your radio, your phone app may miss messages
- Every line is linked to the one before, so damage and careless edits show

## Does noise shift when the world shares a moment?

From 1998, the Global Consciousness Project ran random generators around the world and reported that it does. We re-analysed its public data.

In the time windows that project chose, the shift is there. In six other sets of windows, chosen by other rules, it isn’t. We also saw no sign that it grew with how much attention an event got, or how surprising it was.

We don’t know why. Something about how the windows were chosen is one explanation, but this doesn’t prove it. New data with the rules fixed first is the way to find out, and “nothing there” would be a real answer.

### How far each set of windows sits from chance

Combined score (Stouffer Z). The shaded band, −2 to +2, is where scores usually land when nothing is going on.

## Where it stands
- **Done** The program, its tests, instructions for people and agents, and this public home for the code
- **Done** [Rules for the first study](https://github.com/mikeumus/common-noise/blob/main/studies/shared-days/README.md), published before anyone looks at the counts
- **Next** Two or three real nodes, side by side, to find what breaks
- **After that** A way to contribute your data, if you want to

Not quite what you’re after? See [similar projects](https://github.com/mikeumus/common-noise/blob/main/SIMILAR-PROJECTS.md).

Started by [@mikeumus](https://github.com/mikeumus). An AI agent, Claude, wrote most of the code, analysis and film under their direction. Corrections are welcome [on GitHub](https://github.com/mikeumus/common-noise/issues) or at [hello@commonnoise.org](mailto:hello@commonnoise.org). Code, text and film are [MIT](https://github.com/mikeumus/common-noise/blob/main/LICENSE). Data contributed to the network will be [CC0](https://github.com/mikeumus/common-noise/blob/main/DATA-LICENSE.md).

Not affiliated with or endorsed by Meshtastic, MeshCore or the Global Consciousness Project. Meshtastic® is a registered trademark of Meshtastic LLC.

The random counts come from the computer’s own generator, never from radio noise. Neighbouring radios hear the same storms and machines, so their noise moves together for ordinary reasons.
