#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""A dress rehearsal of the shared-days study on made-up records.   python3 rehearsal.py [--seed N] [--worlds nothing,house] [--folder PLACE]      needs numpy, and about 2 GB of disk for a minute

It writes two years of made-up minutes for two devices, in the exact format common_noise.py uses, with the mess real records have: minutes with an
unknown clock, missing seconds, restarts in the middle of a minute, lost hours, one lost day. New Year has the same shape as the real one: the first
device's clock label is unknown until 18:44 UTC. Then the registered analysis runs on them, unchanged. It never reads a real record.

Three made-up worlds: "nothing"; "holidays", where the devices share a signal on listed days only; and "house", where they share one every day."""
import argparse, contextlib, datetime as dt, hashlib, importlib.util, io, json, multiprocessing as mp, os, shutil, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); WORLDS = ("nothing", "holidays", "house"); NODES = ("cn-7ee14923", "cn-63f969ed"); SHARE = .0035      # about Z = 1 a day
s = importlib.util.spec_from_file_location("registered", os.path.join(HERE, "registered", "correlations", "analysis_calendar.py")); ac = importlib.util.module_from_spec(s); s.loader.exec_module(ac)
NEWYEAR = ac.unix("2026-12-31T12:00:00Z"); FIXED = ac.unix("2026-12-31T18:44:00Z"); LOST = 7                       # the eighth listed day is lost


def control(node, t): return bin(int.from_bytes(hashlib.sha256(("common-noise/control/1|%s|%d" % (node, t)).encode()).digest()[:25], "big")).count("1")


def one_day(job):
    """Writes one UTC day of one node, in all three worlds."""
    root, node, day, listed, lost, seed, worlds = job; k = NODES.index(node); start = day * 86400
    shared = np.random.default_rng([1, day] + [seed] * (seed > 0)).normal(0, 1, 86400); r = np.random.default_rng([2, day, k] + [seed] * (seed > 0)); own = r.normal(0, 1, 86400); mess = np.random.default_rng([3, day, k] + [seed] * (seed > 0))
    ctl = [control(node, start + i) for i in range(86400)]; miss = mess.random(86400) < .001; gone = np.zeros(1440, bool); unknown = mess.random(1440) < .002
    if mess.random() < .1: a = mess.integers(0, 1300); gone[a:a + mess.integers(5, 140)] = True
    twice = set(mess.integers(0, 1440, 2).tolist())
    for w in worlds:
        on = np.repeat([w == "house" or (w == "holidays" and any(a <= start + m * 60 < b for a, b in listed)) for m in range(1440)], 60)
        c = np.clip(np.rint(100 + np.sqrt(50) * np.where(on, np.sqrt(SHARE) * shared + np.sqrt(1 - SHARE) * own, own)), 0, 200).astype(int).tolist()
        d = os.path.join(root, w, node, "data"); os.makedirs(d, exist_ok=True); prev, seq = "0" * 64, day * 1440
        with open(os.path.join(d, dt.datetime.fromtimestamp(start, dt.timezone.utc).strftime("%Y-%m-%d") + ".jsonl"), "w") as f:
            for m in range(1440):
                t = start + m * 60
                if gone[m] or (k == 1 and any(a <= t < b and (t - a) >= (b - a) // 3 for a, b in lost)): continue
                o = [None if miss[m * 60 + i] else c[m * 60 + i] for i in range(60)]; cut = int(mess.integers(5, 55)) if m in twice else 0
                known = not unknown[m] and not (k == 0 and t < FIXED)
                parts = [(o[:cut] + [None] * (60 - cut), "unknown"), ([None] * cut + o[cut:], "synced")] if cut else [(o, "synced")]      # a restart leaves two lines for one minute
                for ones, clock in parts:
                    seq += 1; line = json.dumps(dict(v=1, node=node, seq=seq, prev=prev, minute=t, source="made up", app="rehearsal", clock=clock if known else "unknown", ones=ones, control=ctl[m * 60:m * 60 + 60], radio=None), sort_keys=True, separators=(",", ":"))
                    f.write(line + "\n"); prev = hashlib.sha256(line.encode()).hexdigest()


def one_look(job):
    root, world, when = job; F = [os.path.join(root, world, n) for n in NODES]; o = io.StringIO()
    with contextlib.redirect_stdout(o):
        try: ac.look(F, dt.datetime.fromisoformat(when + "T00:00:00+00:00"))
        except SystemExit as e: print(e)
    head, _, rest = o.getvalue().partition("\n"); head = head.partition(" lost: ")[0]; return world, when, head, json.loads(rest) if rest.startswith("{") else rest.strip()


def main():
    a = argparse.ArgumentParser(); a.add_argument("--seed", type=int, default=0); a.add_argument("--worlds", default=",".join(WORLDS)); a.add_argument("--folder"); a = a.parse_args(); seed, worlds = a.seed, a.worlds.split(",")
    root = tempfile.mkdtemp(dir=a.folder); W, ctl = ac.calendar(); W, ctl = W[:51], ctl[:51]; days = set()      # 51 days, one of them lost: exactly enough for the first look
    try:
        first = ac.unix("2026-12-27T12:00:00Z")
        for (a, b, _), c in zip(W, ctl):
            for x, y in [(a, b)] + c:
                if x >= first: days.update(range(x // 86400, (y - 1) // 86400 + 1))
        listed = [w[:2] for w in ac.calendar()[0]]; jobs = [(root, n, d, listed, [W[LOST][:2]], seed, worlds) for d in sorted(days) for n in NODES]
        with mp.Pool(4) as p:
            for _ in p.imap_unordered(one_day, jobs): pass
            for w in worlds:
                for n in NODES: json.dump(dict(node=n), open(os.path.join(root, w, n, "node.json"), "w"))
            print("made", len(days), "days for two devices in", len(worlds), "worlds, seed", seed)
            for a, b, name in (W[0],):
                X = [~np.isnan(ac.load(os.path.join(root, worlds[0], n), a, b, "ones")) for n in NODES]; print(name, "seconds both devices have:", int((X[0] & X[1]).sum()), "of", b - a, "| needed", (b - a) // 2)
            end = dt.datetime.fromtimestamp(W[-1][1] + 15 * 86400, dt.timezone.utc).strftime("%Y-%m-%d")
            for world, when, head, r in p.imap(one_look, [(root, w, t) for w in worlds for t in ("2027-03-01", "2028-01-10", end, "2031-01-20")]):
                show = r if isinstance(r, str) else {k: round(v, 3) if isinstance(v, float) else v for k, v in dict(look=r["look"], reading=r["reading"], days=r["ones"]["n"], controls=r["ones"]["n_controls"], S=r["ones"]["S"], S_controls=r["ones"]["S_controls"], p_specific=r["ones"]["p_specific"], S_public_control=r["control"]["S"]).items()}
                print(world, "|", when, "|", head, "|", show)
    finally: shutil.rmtree(root)


if __name__ == "__main__": main()
