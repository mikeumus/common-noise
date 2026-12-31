#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Try to guess a device's raw bits, one after another, from the earlier ones. The rules are in README.md.

  python3 guess.py RECORDING.json

A recording is {"device": name, "sites": n, ...} with "readings" (whole numbers; odd or even is the bit) or "bits" (a string of 0s and 1s, picture by
picture, n to a picture, "across" to a row). High scores rule a device out. Low scores prove nothing. Standard library only, Python 3.8+."""
import json, sys
from math import sqrt
from bisect import bisect_right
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


def judge(bits, sites=1, across=1, more=None):
    G, n = {**guessers(bits, sites, across), **(more or {})}, len(bits); half, best = n // 2, None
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


def seeing(bits, sites, when, other, other_sites, reach=1):
    """Guessers that also see the other device. when[i] is the picture bit i belongs to; other[p] is what the other device gave during picture p."""
    facts = []
    for p, x in enumerate(other):
        old = other[p - 1] if p else []
        moved = sum(a != b for a, b in zip(x, old)) if other_sites > 1 and p else 0
        facts.append((sum(x) & 1, tuple(x[-1:]), tuple(x[-4:]), tuple(x[-8:]), moved.bit_length(), sum(x) * 8 // max(1, len(x))))
    names, out = ("odd or even count", "last bit", "last 4 bits", "last 8 bits", "how much it changed", "share of ones"), {}
    for shift in range(-reach, reach + 1):
        word = "just before" if shift == -1 else "just during" if shift == 0 else "just after" if shift == 1 else "%d pictures %s" % (abs(shift), "before" if shift < 0 else "after")
        for k, name in enumerate(names):
            def look(i, shift=shift, k=k):
                p = when[i] + shift
                return (facts[p][k], bits[i - sites] if i >= sites else None) if 0 <= p < len(facts) else None
            out["the other device, %s: %s" % (word, name)] = look
    return out


def judge_both(r):
    """The camera and the microphone of one recording, each with the other in view, then the mix if one survives."""
    mic = [int(c) for c in r["microphone"]["bits"]]
    if "refused" in r["camera"]: return dict(camera="no verdict: " + r["camera"]["refused"], microphone=judge(mic), mix="nothing was mixed: there was only one device")
    cam = [int(c) for c in r["camera"]["bits"]]; n = r["camera"]["sites"]; P = len(cam) // n
    heard = r["camera"].get("sound_before_each")                 # a phone skips pictures, so it notes how much sound came before each one
    at = [max(0, bisect_right(heard, i) - 1) for i in range(len(mic))] if heard else [i * P // len(mic) for i in range(len(mic))]; reach = 5 if heard else 1
    pictures = [cam[p * n:p * n + n] for p in range(P)]; sound = [[] for _ in range(P)]
    for p, b in zip(at, mic): sound[p].append(b)
    out = dict(camera=judge(cam, n, r["camera"]["across"], seeing(cam, n, [i // n for i in range(len(cam))], sound, 1, reach)), microphone=judge(mic, 1, 1, seeing(mic, 1, at, pictures, n, reach)))
    good = [k for k in ("microphone", "camera") if out[k]["verdict"] == "not ruled out"]
    out["mix"] = mix(pictures, sound, good[0]) if good else "nothing was mixed: neither device survived"
    return out


def mix(pictures, sound, good, m=256):
    """Hash both devices together, one picture and its sound at a time. Each block holds enough bits of the good device for total error 2^-40, at 0.90 a bit."""
    import os, secrets
    from fractions import Fraction as F
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    import noise_to_bits as nb
    own, blocks, need = 0 if good == "camera" else 1, 64, 8      # d is 2^-40 shared over at most 64 blocks
    while not nb.big_enough(need, m, F(9, 10), F(1, 2 ** 40 * blocks), 1): need += 8
    made, block, have = [], [], 0
    for pair in zip(pictures, sound):
        block += pair[0] + pair[1]; have += len(pair[own])
        if have >= need: made.append(block); block, have = [], 0
        if len(made) == blocks: break
    if not made: return "the recording is too short to fill one block"
    n = max(map(len, made)); key = secrets.randbits(n + m - 1); num = lambda b: int("".join(map(str, b)).ljust(n, "0"), 2)      # short blocks are filled up with zeros, which costs nothing
    size = sum(len(format(nb.hash_block(key, num(b), m), "0%db" % m)) for b in made)
    return dict(counted_device=good, blocks=len(made), counted_bits_per_block=need, all_bits_per_block=n, output_bits=size, note="thrown away; a test of the machinery, not of quality")


def load(path):
    with open(path) as f: r = json.load(f)
    if r.get("refused"): return r, None
    return r, [n & 1 for _, n in r["readings"]] if "readings" in r else [int(c) for c in r["bits"]]


def main():
    with open(sys.argv[1]) as f: r = json.load(f)
    if "camera" in r and "microphone" in r: return print(json.dumps(judge_both(r), indent=1))
    r, bits = load(sys.argv[1])
    out = dict(verdict="no verdict: " + r["refused"]) if bits is None else judge(bits, r["sites"], r.get("across", 1))
    if "readings" in r: v = [n for _, n in r["readings"]]; out.update(different_readings=len(set(v)), share_that_repeat_the_last=round(sum(a == b for a, b in zip(v, v[1:])) / (len(v) - 1), 4))
    print(json.dumps(dict(device=r.get("device"), **out), indent=1))


if __name__ == "__main__":
    main()
