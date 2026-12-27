# SPDX-License-Identifier: MIT
"""Scene lengths and line starts, derived from the voice files, so a new voice re-times the film."""
import json, os
H = os.path.dirname(os.path.abspath(__file__)); D = json.load(open(H + "/build/voice/durations.json")); FPS = 24
SCENES = [("city", 1.2, ["roof", "mesh"], .9), ("coins", .4, ["coins"], .8), ("globe", .4, ["globe"], .7), ("map", .4, ["map"], .6),
          ("die", .4, ["die"], .9), ("test", .4, ["test1", "test2", "test3", "test4", "why"], .9), ("join", .5, ["join", "end"], 2.6)]
GAP = .55
def plan():
    out, t0 = {}, 0.0
    for name, lead, ks, tail in SCENES:
        t, cues = lead, {}
        for k in ks:
            cues[k] = (round(t, 3), round(t + D[k], 3)); t += D[k] + GAP
        frames = round((t - GAP + tail) * FPS); out[name] = dict(start=t0, frames=frames, cues=cues); t0 += frames / FPS
    return out
if __name__ == "__main__":
    p = plan(); print(json.dumps(p, indent=1)); print("total", sum(v["frames"] for v in p.values()) / FPS, "s")
