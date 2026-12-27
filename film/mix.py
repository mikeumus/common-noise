# SPDX-License-Identifier: MIT
"""Sound, captions and the final films. Music and effects are synthesised here, so there is nothing to license."""
import json, math, os, subprocess, sys, wave
import numpy as np, plan
H = plan.H; B = H + "/build"; SR = 48000; P = plan.plan(); T = sum(v["frames"] for v in P.values()) / plan.FPS; N = int(T * SR); L = np.zeros((N, 2)); rng = np.random.default_rng(5)
cues = {k: (P[s]["start"] + a, P[s]["start"] + b) for s in P for k, (a, b) in P[s]["cues"].items()}; st = {s: P[s]["start"] for s in P}
# captions: split long lines at sentence ends, timed by length
ts = lambda t, c: "%02d:%02d:%02d%s%03d" % (t // 3600, t % 3600 // 60, t % 60, c, round(t % 1 * 1000) % 1000); caps = []
for k, text in json.load(open(H + "/narration.json")):
    parts, cur = [], ""
    for s in text.replace("? ", "?|").replace(". ", ".|").split("|"):
        if cur and len(cur) + len(s) > 78: parts.append(cur); cur = s
        else: cur = (cur + " " + s).strip()
    parts.append(cur); a, b = cues[k]; per = (b - a) / sum(map(len, parts))
    for p in parts: caps.append((a, a + per * len(p), p)); a = caps[-1][1]
open(H + "/../media/common-noise.vtt", "w").write("WEBVTT\n\n" + "\n".join(f"{ts(a, '.')} --> {ts(b, '.')}\n{p}\n" for a, b, p in caps))
open(B + "/common-noise.srt", "w").write("\n".join(f"{i}\n{ts(a, ',')} --> {ts(b, ',')}\n{p}\n" for i, (a, b, p) in enumerate(caps, 1)))
if "--captions" in sys.argv: sys.exit("%d captions" % len(caps))
def add(x, t, g=1.0, pan=0.0):
    i = int(t * SR); x = x[: max(0, N - i)]; L[i:i + len(x), 0] += x * g * (1 - max(0, pan)); L[i:i + len(x), 1] += x * g * (1 + min(0, pan))
env = lambda n, a, r: np.minimum(1, np.arange(n) / (a * SR)) * np.minimum(1, (n - np.arange(n)) / (r * SR))
note = lambda m: 440 * 2 ** ((m - 69) / 12)
def pad(m, d):
    t = np.arange(int(d * SR)) / SR; f = note(m); return sum(np.sin(2 * np.pi * f * k * (1 + e) * t + p) / k ** 2.2 for k in (1, 2, 3) for e, p in ((0, 0), (.0017, 1), (-.0015, 2))) * env(len(t), 1.8, 2.2) / 5
def bell(m, d=2.4):
    t = np.arange(int(d * SR)) / SR; f = note(m); return (np.sin(2 * np.pi * f * t) + .35 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-6 * t)) * np.exp(-2.6 * t) * np.minimum(1, t * 400)
chords = [(45, 57, 64, 69, 71), (41, 53, 60, 67, 69), (48, 55, 64, 67, 74), (43, 55, 62, 67, 71)]; bar = 6.0
for i in range(int(T / bar) + 1):
    for j, m in enumerate(chords[i % 4]): add(pad(m, bar + 2.2), i * bar, .055 if j else .085, (j - 2) * .22)
    for q in range(8):
        if rng.random() < .62: add(bell(int(rng.choice(chords[i % 4][2:])) + 12), i * bar + q * .75, .022, rng.uniform(-.7, .7))
def noise(d, lo, hi):
    n = int(d * SR); F = np.fft.rfft(rng.standard_normal(n)); f = np.fft.rfftfreq(n, 1 / SR); F[(f < lo) | (f > hi)] = 0; x = np.fft.irfft(F, n); return x / np.abs(x).max()
add(noise(P["city"]["cues"]["mesh"][0] + 1.5, 700, 6500) * env(int((P["city"]["cues"]["mesh"][0] + 1.5) * SR), .3, 2.5), 0, .05)          # the hiss the radio hears
a = P["coins"]["cues"]["coins"][0]; ticks = [a + 3.4]
while ticks[-1] < P["coins"]["frames"] / 24: ticks.append(ticks[-1] + (1.0 if len(ticks) < 4 else max(.05, .5 * .8 ** (len(ticks) - 4))))
for k, x in enumerate(ticks): add(noise(.05, 2500, 9000) * np.exp(-np.arange(int(.05 * SR)) / 500), st["coins"] + x, .06 if k < 6 else .025, .1)
for k in range(int(P["globe"]["frames"] / 24) + 1): add(bell(81, 1.2), st["globe"] + k, .035)
thud = lambda f: np.sin(2 * np.pi * f * np.arange(int(.35 * SR)) / SR) * np.exp(-np.arange(int(.35 * SR)) / 2600)
for dt, g in ((.55, .5), (1.09, .28), (1.39, .14)): add(thud(75), st["die"] + 1.7 + dt, g)
add(thud(180), st["test"] + P["test"]["cues"]["why"][0] + 3.0, .22); add(bell(69, 3), cues["end"][0] - .1, .08); add(bell(76, 3), cues["end"][0] + .25, .06)
duck = np.ones(N); V = np.zeros(N)
for k, (a, b) in cues.items():
    w = wave.open(f"{B}/voice/{k}.wav"); x = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768; i = int(a * SR); x = x[:N - i]; V[i:i + len(x)] += x; duck[max(0, i - 7000):i + len(x) + 9000] = .5
k = 9600; duck = np.convolve(duck, np.ones(k) / k, "same"); V *= .16 / np.sqrt(np.mean(V[np.abs(V) > .01] ** 2)); mix = L * duck[:, None] + V[:, None]; mix *= np.minimum(1, (N - np.arange(N)) / (1.8 * SR))[:, None]; mix = np.tanh(mix * 1.05)
with wave.open(B + "/mix.wav", "wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(mix, -1, 1) * 32000).astype("<i2").tobytes())
with open(B + "/list.txt", "w") as f:
    for s, v in P.items():
        miss = [i for i in range(v["frames"]) if not os.path.exists(f"{B}/frames/{s}/{i:05d}.jpg")]; assert not miss, (s, len(miss), "frames missing")
        for i in range(v["frames"]): f.write(f"file '{B}/frames/{s}/{i:05d}.jpg'\nduration {1 / plan.FPS:.9f}\n")
base = ["ffmpeg", "-v", "error", "-y", "-r", str(plan.FPS), "-f", "concat", "-safe", "0", "-i", B + "/list.txt", "-i", B + "/mix.wav", "-map", "0:v", "-map", "1:a", "-r", str(plan.FPS), "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-15:TP=-1.5:LRA=9", "-ar", "48000", "-c:a", "aac", "-movflags", "+faststart", "-t", f"{T:.3f}"]
jobs = [subprocess.Popen(base + x) for x in (["-c:v", "libx264", "-crf", "16", "-preset", "medium", "-b:a", "256k", B + "/common-noise-youtube-1080p.mp4"], ["-vf", "scale=1280:-2", "-c:v", "libx264", "-crf", "23", "-preset", "medium", "-maxrate", "2400k", "-bufsize", "4800k", "-b:a", "128k", H + "/../media/common-noise.mp4"])]
assert all(j.wait() == 0 for j in jobs); print("film %.1f s, %d captions" % (T, len(caps)))
