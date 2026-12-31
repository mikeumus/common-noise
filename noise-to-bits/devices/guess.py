#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Try to guess a device's raw bits, one after another, from the earlier ones. The rules are in README.md.

  python3 guess.py RECORDING.json

A recording is {"device": name, "sites": n, ...} with "readings" (whole numbers; odd or even is the bit) or "bits" (a string of 0s and 1s, picture by
picture, n to a picture, "across" to a row). High scores rule a device out. Low scores prove nothing. Standard library only, Python 3.8+."""
import json, sys
from math import sqrt
from statistics import NormalDist
LAGS, HISTORY, LIMIT, WIDE = (1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 16, 20, 25, 30, 60), range(1, 13), .90, .05


def guessers(bits, sites, across):
    """name -> function(i) giving what a guesser looks at before bit i: only bits before i. None means it can't guess yet."""
    def past(i, k):                                           # the last k bits of the same spot
        v = 1
        for j in range(1, k + 1):
            if i < j * sites: return None
            v = v << 1 | bits[i - j * sites]
        return v

    def near(i, own):
        c = i % sites; left, up = c % across and bits[i - 1], c >= across and bits[i - across]
        return (c % across > 0, left, c >= across, up) + ((bits[i - sites],) if own and i >= sites else ())

    def moved(i):                                             # did most of this picture, so far, change since the last one?
        n = flips[i]
        return None if i < sites or i % sites < 4 else (n * 8 // (i % sites), bits[i - sites])

    flips, n = [], 0
    for i, b in enumerate(bits):
        if i % sites == 0: n = 0
        flips.append(n); n += i >= sites and b != bits[i - sites]
    out = {"commonest bit": lambda i: 0, "commonest bit at each spot": lambda i: i % sites}
    for k in HISTORY: out["last %d at the spot" % k] = lambda i, k=k: past(i, k)
    for g in LAGS: out["same spot %d back" % g] = lambda i, g=g: None if i < g * sites else bits[i - g * sites]
    if sites > 1: out.update({"spots beside and above": lambda i: near(i, False), "spots beside and above, and its last": lambda i: near(i, True), "change across the picture": moved})
    return out


def upper(right, n, tests):
    """Wilson's upper limit for a share, 99.9% for all the guessers together."""
    z = NormalDist().inv_cdf(1 - .001 / tests); p = right / n
    return min(1.0, (p + z * z / 2 / n + z * sqrt(p * (1 - p) / n + z * z / 4 / n / n)) / (1 + z * z / n))


def judge(bits, sites=1, across=1):
    G, n = guessers(bits, sites, across), len(bits); half, best = n // 2, None
    if n < 100: return dict(verdict="too few bits", bits=n)
    for name, look in G.items():
        seen, right = {}, 0
        for i in range(n):
            c = look(i); t = seen.get(c)
            if t is None: t = seen[c] = [0, 0]
            if i >= half: right += (t[1] > t[0]) == bits[i]   # guess first, then learn
            t[bits[i]] += 1
        if best is None or right > best[1]: best = (name, right)
    m = n - half; p = best[1] / m; u = upper(best[1], m, len(G))
    verdict = "too few bits" if u - p > WIDE else "not suitable" if u > LIMIT else "not ruled out"
    return dict(verdict=verdict, best_guesser=best[0], guessed_right=round(p, 4), with_margin=round(u, 4), bits=n)


def load(path):
    with open(path) as f: r = json.load(f)
    if r.get("refused"): return r, None
    return r, [n & 1 for _, n in r["readings"]] if "readings" in r else [int(c) for c in r["bits"]]


def main():
    r, bits = load(sys.argv[1])
    out = dict(verdict="no verdict: " + r["refused"]) if bits is None else judge(bits, r["sites"], r.get("across", 1))
    if "readings" in r: v = [n for _, n in r["readings"]]; out.update(different_readings=len(set(v)), share_that_repeat_the_last=round(sum(a == b for a, b in zip(v, v[1:])) / (len(v) - 1), 4))
    print(json.dumps(dict(device=r.get("device"), **out), indent=1))


if __name__ == "__main__":
    main()
