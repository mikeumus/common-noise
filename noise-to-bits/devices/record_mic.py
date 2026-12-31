#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Record bits from a microphone input for the guessing test. Needs ffmpeg.

  python3 record_mic.py OUT.json MICROPHONE [SEC]   macOS: the microphone's name. Linux: an ALSA name, such as default

It keeps one bit from 1,000 samples a second: whether the last digit of the 24-bit sample is odd or even. That digit is far quieter than any voice.
The sound itself is used in memory, then dropped. It is never saved, and it can't be rebuilt from these bits. It never opens the camera."""
import json, os, struct, subprocess, sys
RATE, SKIP = 1000, 2                                          # bits kept a second; seconds dropped at the start, while the input settles


def command(mic):
    source = ["-f", "avfoundation", "-i", ":" + mic] if sys.platform == "darwin" else ["-f", "alsa", "-i", mic]
    return ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin"] + source + ["-c:a", "pcm_s32be", "-f", "au", "-"]      # .au says the true rate, so nothing is resampled


def collect(read, seconds):
    head = read(24)
    if len(head) < 24 or head[:4] != b".snd": return dict(refused="no sound arrived")
    start, _, kind, rate, channels = struct.unpack(">5I", head[4:24]); read(start - 24)
    if kind != 5 or rate < RATE or rate % RATE: return dict(refused="this input's rate (%d a second) can't be used" % rate)
    every, bits, zero = rate // RATE, [], 0
    for s in range(seconds + SKIP):
        b = read(4 * channels * rate)
        if len(b) < 4 * channels * rate: break
        if s < SKIP: continue
        v = struct.unpack(">%di" % (channels * rate), b)[::channels * every]      # the first channel only
        zero += v.count(0); bits += [x >> 8 & 1 for x in v]                         # 32 bits hold the 24-bit sample, moved up by 8
    if len(bits) < 10 * RATE: return dict(refused="the sound stopped early")
    if zero > len(bits) / 2: return dict(refused="most samples are exactly zero: the microphone is muted, or not allowed for this program")
    return dict(sites=1, across=1, rate=rate, kept_each_second=RATE, bits="".join(map(str, bits)))


def main():
    if len(sys.argv) < 3: sys.exit(__doc__)
    p = subprocess.Popen(command(sys.argv[2]), stdout=subprocess.PIPE)
    try: r = collect(p.stdout.read, int(sys.argv[3]) if len(sys.argv) > 3 else 120)
    finally: p.kill(); p.stdout.close(); p.wait()
    if "refused" in r: print("Stopped, and kept nothing: " + r["refused"]); return 1
    with os.fdopen(os.open(sys.argv[1], os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f: json.dump(dict(device="microphone", **r), f)
    print("Recorded %d bits." % len(r["bits"])); return 0


if __name__ == "__main__":
    sys.exit(main())
