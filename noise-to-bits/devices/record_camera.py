#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Record bits from a covered camera for the guessing test. Needs ffmpeg.

  python3 record_camera.py                         list the cameras (macOS)
  python3 record_camera.py OUT.json CAMERA [SEC]   macOS: a camera's name or number. Linux: /dev/video0

Cover the camera first. If light gets in, it stops and keeps nothing. No picture is ever saved: each is used in memory for 192 odd-or-even bits,
then dropped. It never opens the microphone."""
import json, os, re, subprocess, sys
W, H, FPS, ACROSS, DOWN, BRIGHT = 1280, 720, 30, 16, 12, 48
AT = [(H * (2 * r + 1) // (2 * DOWN)) * W + W * (2 * c + 1) // (2 * ACROSS) for r in range(DOWN) for c in range(ACROSS)]


def command(camera):
    mac = sys.platform == "darwin"
    if mac and camera.isdigit(): camera += ":none"
    elif mac: camera = camera.replace(":", "\\:") + ":none"
    size = ["-video_size", "%dx%d" % (W, H), "-framerate", str(FPS)]
    return ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-f", "avfoundation" if mac else "v4l2"] + size + (["-pixel_format", "nv12"] if mac else []) + ["-i", camera, "-f", "rawvideo", "-pix_fmt", "nv12", "-fps_mode", "passthrough", "-"]


def collect(read, frames, skip=30):
    """-> a recording. The first second is dropped, while the camera settles."""
    size, bits, same, last, got, black = W * H * 3 // 2, [], 0, None, 0, 0
    for k in range(frames + skip):
        f = read(size)
        if len(f) < size: break
        y = f[:W * H]
        if k < skip: continue
        # the average of 80 dots at each spot: one noisy dot is not light
        if max(sum(y[i - 40:i + 40]) for i in AT) > BRIGHT * 80: return dict(refused="light is getting in. Cover the camera completely")
        s = [y[i] for i in AT]; got += 1; same += s == last; last = s; black += sum(v in (0, 16) for v in s)
        bits += [v & 1 for v in s]
    if got < 300: return dict(refused="only %d pictures arrived" % got)
    if black > .9 * len(bits): return dict(refused="the picture is pure black: this camera removes its own noise")
    return dict(sites=len(AT), across=ACROSS, pictures=got, pictures_same_as_the_last=same, bits="".join(map(str, bits)))


def main():
    if len(sys.argv) < 3:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-f", "avfoundation", "-list_devices", "true", "-i", ""], capture_output=True, text=True).stderr.split("audio devices")[0]
        print("\n".join(re.findall(r"\[\d+\] .*", r))); return 0
    seconds = int(sys.argv[3]) if len(sys.argv) > 3 else 120
    p = subprocess.Popen(command(sys.argv[2]), stdout=subprocess.PIPE)
    try: r = collect(p.stdout.read, seconds * FPS)
    finally: p.kill(); p.stdout.close(); p.wait()
    if "refused" in r: print("Stopped, and kept nothing: " + r["refused"]); return 1
    with os.fdopen(os.open(sys.argv[1], os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f: json.dump(dict(device="camera", **r), f)
    print("Recorded %d pictures." % r["pictures"]); return 0


if __name__ == "__main__":
    sys.exit(main())
