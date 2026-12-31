#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Record a covered camera and a microphone together for the guessing test. macOS, needs ffmpeg.   python3 record_both.py OUT.json CAMERA MICROPHONE [SEC]

It keeps the same bits as record_camera.py and record_mic.py. No picture and no sound is ever saved."""
import json, os, subprocess, sys, threading
import record_camera as cam, record_mic as mic


def command(source, sound):
    return ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin"] + source + ["-map", "0:v", "-f", "rawvideo", "-pix_fmt", "nv12", "-fps_mode", "passthrough", "pipe:1",
            "-map", "0:a", "-c:a", "pcm_s32be", "-f", "au", "pipe:%d" % sound]


def mac(camera, microphone):
    return ["-f", "avfoundation", "-video_size", "%dx%d" % (cam.W, cam.H), "-framerate", str(cam.FPS), "-pixel_format", "nv12", "-i", camera.replace(":", "\\:") + ":" + microphone]


def record(source, seconds):
    r, w = os.pipe(); p = subprocess.Popen(command(source, w), stdout=subprocess.PIPE, pass_fds=[w]); os.close(w); out = {}

    def run(name, f, work):
        out[name] = work(f)
        if "refused" in out[name]: p.kill()
        while f.read(1 << 16): pass                          # keep emptying the pipe, or the other device would stall
    jobs = [threading.Thread(target=run, args=a, daemon=True) for a in (
        ("camera", p.stdout, lambda f: cam.collect(f.read, seconds * cam.FPS, skip=mic.SKIP * cam.FPS)), ("microphone", os.fdopen(r, "rb"), lambda f: mic.collect(f.read, seconds)))]
    for j in jobs: j.start()
    while len(out) < 2 and any(j.is_alive() for j in jobs): jobs[0].join(.1); jobs[1].join(.1)
    p.kill(); p.wait(); [j.join(5) for j in jobs]
    return out


def main():
    if len(sys.argv) < 4: sys.exit(__doc__)
    out = record(mac(sys.argv[2], sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 120)
    bad = [k + ": " + v["refused"] for k, v in sorted(out.items()) if "refused" in v]
    if bad or len(out) < 2: print("Stopped, and kept nothing. " + " / ".join(bad or ["a device gave nothing"])); return 1
    with os.fdopen(os.open(sys.argv[1], os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f: json.dump(out, f)
    print("Recorded %d pictures and %d sound bits." % (out["camera"]["pictures"], len(out["microphone"]["bits"]))); return 0


if __name__ == "__main__":
    sys.exit(main())
