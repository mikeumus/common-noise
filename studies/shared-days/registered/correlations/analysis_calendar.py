"""P57: do our own devices agree more on the world's shared days? Plan: PREREGISTRATION-calendar.md.
  python3 -I analysis_calendar.py --selftest         made-up device files only: planted signal, none, too few seconds
  python3 -I analysis_calendar.py --rehearse         the whole look on made-up values
  python3 -I analysis_calendar.py --calibrate SEED REPS   real calendar, simulated Z
  python3 -I analysis_calendar.py --look FOLDER ...   REFUSED before 2027-05-01 and before 50 usable windows; counts windows before it reads any value"""
import csv, datetime as dt, glob, itertools, json, math, os, sys, tempfile
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); DAY = 86400; FIRST, LAST, N1, N2 = 2.797, 1.977, 50, 100
unix = lambda s: int(dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())


def calendar():
    W = [(unix(r["begin"]), unix(r["end"]), r["occasion"]) for r in csv.DictReader(open(os.path.join(H, "..", "events", "calendar_days.csv")))]
    ctl = [[(a + k * DAY, b + k * DAY) for k in (-14, -7, 7, 14) if not any(a + k * DAY < d and c < b + k * DAY for c, d, _ in W)] for a, b, _ in W]
    return W, ctl


def load(folder, a, b, field):
    """One node's per-second values in [a, b): NaN where missing."""
    x = np.full(b - a, np.nan)
    for f in sorted(glob.glob(os.path.join(folder, "data", "*.jsonl"))):
        d = unix(os.path.basename(f)[:10] + "T00:00:00Z")
        if d + DAY <= a or d >= b: continue
        for l in open(f):
            r = json.loads(l); m = r["minute"]
            if a <= m < b and r.get("clock") == "synced": x[m - a:m - a + 60] = [np.nan if v is None else v for v in r[field]]
    return x


def pair_z(x, y):
    ok = ~(np.isnan(x) | np.isnan(y)); n = int(ok.sum())
    if n < len(x) / 2: return None
    r = np.corrcoef(x[ok], y[ok])[0, 1]
    return math.atanh(r) * math.sqrt(n - 3)


def window(folders, a, b, field="ones"):
    """folders: {path: counts_from}. A window's Z, or None if no pair is usable."""
    X = [load(f, a, b, field) for f, t in folders.items() if t <= a]
    z = [v for v in (pair_z(p, q) for p, q in itertools.combinations(X, 2)) if v is not None]
    return sum(z) / math.sqrt(len(z)) if z else None


def specific(Z, C, rng, reps=10000):
    """Mean of (day minus mean of its controls), against swapping the day with its controls."""
    S = [np.array([z] + c) for z, c in zip(Z, C) if c]; tot = np.zeros(reps); obs = 0.0
    for v in S:
        k = len(v); d = (v - (v.sum() - v) / (k - 1)) / len(S); obs += d[0]; tot += d[rng.integers(0, k, reps)]
    return obs, float((1 + (tot >= obs - 1e-12).sum()) / (reps + 1))


def tests(Z, C, rng, reps=10000):
    """Z: usable days in order; C: each day's usable controls."""
    s = lambda v: float(np.sum(v) / math.sqrt(len(v)))
    Z, C = Z[:N2], C[:N2]; e = s(Z[:N1]) if len(Z) >= N1 else None; D, p = specific(Z, C, rng, reps); flat = [c for v in C for c in v]
    raised = (e is not None and e > FIRST) or s(Z) > LAST
    return dict(n=len(Z), n_controls=len(flat), S_first=e, S=s(Z), raised=raised, raised_early=bool(e is not None and e > FIRST), D=D, p_specific=p, specific=p <= .025, S_controls=s(flat), guard=abs(s(flat)) >= 3)


def reading(r):
    return "no reading" if r["guard"] else "our devices agree more on shared days" if r["raised"] and r["specific"] else "raised, not specific" if r["raised"] else "no excess at this size"


def calibrate(seed, reps):
    W, ctl = calendar(); W, ctl = W[:N2], ctl[:N2]; now = unix("2026-12-27T12:00:00Z")
    k = [sum(a >= now for a, _ in c) for c in ctl]
    for i, m in enumerate((0, .142, .284, .4)):
        rng = np.random.default_rng([seed, i]); out = []
        for _ in range(reps):
            r = tests(rng.normal(m, 1, len(W)), [list(rng.normal(0, 1, j)) for j in k], rng, 1000); out.append((r["raised_early"], r["raised"], r["specific"], r["raised"] and r["specific"], r["guard"]))
        a = np.mean(out, 0); print(json.dumps(dict(seed=seed, reps=reps, mean_z=m, windows=len(W), controls=sum(k), days_without_controls=k.count(0), early=a[0], raised=a[1], specific=a[2], both=a[3], guard=a[4])), flush=True)


def fake(folder, node, a, seconds, vals):
    os.makedirs(os.path.join(folder, "data"), exist_ok=True)
    for m in range(0, seconds, 60):
        t = a + m; day = dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%d")
        with open(os.path.join(folder, "data", day + ".jsonl"), "a") as f: f.write(json.dumps(dict(minute=t, clock="synced", node=node, ones=[int(v) for v in vals[m:m + 60]])) + "\n")


def selftest():
    rng = np.random.default_rng(57); a, b, _ = calendar()[0][0]; n = b - a; res = {}
    for name, share, secs in (("planted", .05, n), ("nothing", 0, n), ("too few seconds", .05, n // 3)):
        with tempfile.TemporaryDirectory() as d:
            c = rng.normal(0, 1, n); F = {}
            for i in range(2):
                p = os.path.join(d, str(i)); fake(p, str(i), a, secs, np.rint(100 + math.sqrt(50) * (math.sqrt(share) * c + math.sqrt(1 - share) * rng.normal(0, 1, n)))); F[p] = a
            res[name] = window(F, a, b); 
            if name == "planted": F[p] = a + 1; assert window(F, a, b) is None, "a node that joins after the window opens must not count"
    exp = math.atanh(.05) * math.sqrt(n - 3)
    assert abs(res["planted"] - exp) < 4 and abs(res["nothing"]) < 4 and res["too few seconds"] is None, res
    print(json.dumps(dict(expected_planted=round(exp, 2), **{k: v if v is None else round(v, 2) for k, v in res.items()})))


def rehearse():
    """The whole look on made-up values: load() is replaced, so no device file is read."""
    global load
    real, W = load, calendar()[0]; listed = {a for a, _, _ in W}
    def made(folder, a, b, field):
        g = np.random.default_rng([a, len(field)]); own = np.random.default_rng([a, int(folder[-1]), len(field)]); s = .1 if field == "ones" and a in listed and made.on else 0
        return math.sqrt(s) * g.normal(0, 1, 400) + math.sqrt(1 - s) * own.normal(0, 1, 400)
    with tempfile.TemporaryDirectory() as d:
        F = []
        for i, node in enumerate(("cn-7ee14923", "cn-63f969ed")): F.append(os.path.join(d, "n%d" % i)); os.makedirs(F[i]); json.dump(dict(node=node), open(os.path.join(F[i], "node.json"), "w"))
        load = made; g = globals(); old = g["pair_z"]; g["pair_z"] = lambda x, y: math.atanh(np.corrcoef(x, y)[0, 1]) * math.sqrt(len(x) - 3)
        for made.on, when in ((True, "2028-12-01"), (True, "2031-01-20"), (False, "2031-01-20")):
            look(F, dt.datetime.fromisoformat(when + "T00:00:00+00:00"), need=200)
        load, g["pair_z"] = real, old


def look(folders, today=None, need=None):
    today = today or dt.datetime.now(dt.timezone.utc)
    if today < dt.datetime(2027, 5, 1, tzinfo=dt.timezone.utc): sys.exit("no look before 2027-05-01")
    frm = {r["node"]: unix(r["counts_from"]) for r in csv.DictReader(open(os.path.join(H, "..", "events", "calendar_nodes.csv")))}
    F = {f: frm[json.load(open(os.path.join(f, "node.json")))["node"]] for f in folders}; W, ctl = calendar(); now = today.timestamp()
    def enough(a, b):                                                           # counts seconds present; never compares values
        X = [~np.isnan(load(f, a, b, "ones")) for f, t in F.items() if t <= a]; return any((p & q).sum() >= (need or (b - a) / 2) for p, q in itertools.combinations(X, 2))
    use = [i for i, (a, b, _) in enumerate(W) if b + 14 * DAY < now and enough(a, b)]; final = len(use) >= N2 or now > unix("2031-01-15T00:00:00Z")
    print("usable windows:", len(use), "lost:", [W[i][2] for i in range(len(W)) if W[i][1] + 14 * DAY < now and i not in use])
    if not final and len(use) < N1: sys.exit("not enough windows for a look")
    use = use[:N2] if final else use[:N1]; rng = np.random.default_rng(20261227); out = {}
    for field in ("ones", "control"):
        Z = [window(F, *W[i][:2], field) for i in use]; C = [[z for z in (window(F, a, b, field) for a, b in ctl[i]) if z is not None] for i in use]; out[field] = tests(Z, C, rng); out[field]["Z"] = Z; out[field]["controls"] = C
    r = out["ones"]; r["guard"] = r["guard"] or abs(out["control"]["S"]) >= 3 or out["control"]["guard"]
    print(json.dumps(dict(look="last" if final else "first", reading=reading(r) if final else ("no reading" if r["guard"] else "raised early" if r["raised_early"] else "continue"), **out), indent=1))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--selftest"]: selftest()
    elif a[:1] == ["--rehearse"]: rehearse()
    elif a[:1] == ["--calibrate"]: calibrate(int(a[1]), int(a[2]))
    elif a[:1] == ["--look"] and a[1:]: look(a[1:])
    else: sys.exit(__doc__)
