#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""What the health checks catch, what they miss, and whether the output was really bad.

Made-up noise only. Run: python3 simulate.py   (under a minute, 4 processes)

Two kinds of evidence, kept apart:
  * full size: does a check stop the program, and how late?
  * "output error": either calculated for the full size from the source's definition, or
    found by listing every key and every noise string at a tiny size (exact fractions).
Error 0 means perfectly fair. Error 1 means someone could tell every time.
"""
import math
import random
import time
from fractions import Fraction as F
from itertools import product
from multiprocessing import Pool
from statistics import median

import noise_to_bits as nb

G = "3/4"
RUNS, BLOCKS = 20, 300


# ---------------------------------------------------------------- made-up noise, full size
# A source is a function nbits -> integer, first bit in time most significant.

def join(bits):
    return int("".join(bits), 2)


def biased(rng, p):
    r = rng.random
    return lambda n: join("1" if r() < p else "0" for _ in range(n))


def chain(rng, repeat):
    """Each bit equals the one before with chance `repeat`. Ones and zeros stay balanced."""
    r, last = rng.random, "0"

    def more(n):
        nonlocal last
        out = []
        for _ in range(n):
            if r() >= repeat:
                last = "1" if last == "0" else "0"
            out.append(last)
        return join(out)
    return more


def drifting(rng, start, end, over, wave=False):
    """Bias moving from start to end in `over` bits, then staying (or going to and fro)."""
    r, t = rng.random, 0

    def more(n):
        nonlocal t
        out = []
        for _ in range(n):
            part = (1 - math.cos(math.pi * t / over)) / 2 if wave else min(1, t / over)
            out.append("1" if r() < start + (end - start) * part else "0")
            t += 1
        return join(out)
    return more


def long_memory(rng, g):
    """Follows the parity of the bits 1, 5 and 16 places back, with chance g."""
    r, past = rng.random, rng.getrandbits(16)

    def more(n):
        nonlocal past
        out = 0
        for _ in range(n):
            bit = (past ^ past >> 4 ^ past >> 15) & 1
            if r() >= g:
                bit ^= 1
            past = (past << 1 | bit) & 0xFFFF
            out = out << 1 | bit
        return out
    return more


def periodic(pattern):
    t = 0

    def more(n):
        nonlocal t
        out = join(pattern[(t + i) % len(pattern)] for i in range(n))
        t += n
        return out
    return more


def shared(rng, own):
    """A perfectly fair signal that an attacker also receives, with the device's own
    noise flipping each bit with chance `own`."""
    flips = biased(rng, own)
    return lambda n: rng.getrandbits(n) ^ flips(n)


def sees_key(rng, conv):
    """Ordinary noise, but the device keeps only blocks whose first output bit is 0."""
    noise = biased(rng, 0.7)

    def more(n):
        while True:
            x = noise(n)
            if n != conv.plan.n or not nb.hash_block(conv._key._value, x, conv.plan.m) >> (conv.plan.m - 1):
                return x
    return more


def switch(before, after, at):
    """`before` for the first `at` bits, then `after`."""
    t = 0

    def more(n):
        nonlocal t
        a = max(0, min(n, at - t))
        t += n
        x = before(a) if a else 0
        return x << (n - a) | after(n - a) if n > a else x
    return more


# name: (group, make(rng, converter), what an all-knowing observer can guess a bit with)
SOURCES = {
    "biased, 70% ones": ("obeys", lambda r, c: biased(r, .70), .70),
    "sticky: repeats 75%": ("obeys", lambda r, c: chain(r, .75), .75),
    "bias drifts between 50% and 75%": ("obeys", lambda r, c: drifting(r, .5, .75, 50000, True), .75),
    "memory of 16 bits": ("obeys", lambda r, c: long_memory(r, .75), .75),
    "stuck at one value": ("breaks", lambda r, c: (lambda n: 0), 1),
    "g a little too low: 77% ones": ("breaks", lambda r, c: biased(r, .77), .77),
    "g far too low: 97% ones": ("breaks", lambda r, c: biased(r, .97), .97),
    "g far too low: repeats 97%": ("breaks", lambda r, c: chain(r, .97), .97),
    "g far too low: alternates 97%": ("breaks", lambda r, c: chain(r, .03), .97),
    "slow drift, 75% to 100% ones": ("breaks", lambda r, c: drifting(r, .75, 1, 200 * 960), 1),
    "alternating 0101...": ("breaks", lambda r, c: periodic("01"), 1),
    "pattern of 7 bits, repeated": ("breaks", lambda r, c: periodic("0010111"), 1),
    "shared signal, 3% own noise": ("breaks", lambda r, c: shared(r, .03), .97),
    "injected signal, no own noise": ("breaks", lambda r, c: shared(r, 0), 1),
    "device sees the key": ("breaks", sees_key, None),
    "seeded generator, 32-bit seed": ("breaks", lambda r, c: random.Random(r.getrandbits(32)).getrandbits, None),
}


def try_source(name):
    """Broken from the start, and breaking at a random moment of a healthy run."""
    group, make, _ = SOURCES[name]
    plan = nb.make_plan(G)
    at_start, caught, first, bits_late, blocks_late, ones, total = 0, 0, 0, [], [], 0, 0
    for run in range(RUNS):
        for late in (False, True) if group == "breaks" else (False,):
            rng = random.Random(f"{name}/{run}/{late}")
            conv = nb.Converter(plan, nb.Key(format(rng.getrandbits(plan.key_bits), f"0{plan.key_bits}b")))
            source, onset = make(rng, conv), 0
            if late:
                onset = plan.startup_bits + rng.randrange(20 * plan.n)
                source = switch(biased(rng, .6), source, onset) if name != "device sees the key" else source
            seen, touched = plan.startup_bits, 0
            try:
                conv.startup(source(plan.startup_bits))
                for _ in range(BLOCKS):
                    x = source(plan.n)
                    seen += plan.n
                    y = conv.block(x)
                    touched += seen > onset
                    if not late:
                        ones, total = ones + nb.popcount(y), total + plan.m
            except nb.BadNoise as stop:
                if late:
                    caught += 1
                    bits_late.append(seen - onset)
                    blocks_late.append(touched)
                else:
                    at_start += stop.check == "startup"
                    first += 1
    z = (2 * ones - total) / math.sqrt(total) if total else None
    return name, at_start, first, caught, bits_late, blocks_late, z


# ---------------------------------------------------------------- how bad, at full size

def promise(plan, g):
    """log2 of the total error the theorem would still promise if the truth were g."""
    return (math.log2(plan.max_blocks) - 1 + (math.log2(nb.stops(plan.max_blocks)) + plan.m
                                              + plan.n * math.log2(g)) / 2)


def at_least(plan, g):
    """An error that one block certainly has, for a source whose bits follow a known guess
    independently with chance g. The strings with at most r wrong guesses are few but
    likely; under any key they reach at most that many of the 2^m outputs."""
    g, best, few, likely = F(str(g)), F(0), 0, F(0)
    for r in range(plan.n + 1):
        few += math.comb(plan.n, r)
        likely += math.comb(plan.n, r) * (1 - g) ** r * g ** (plan.n - r)
        if few >= 2 ** plan.m:
            return best
        best = max(best, likely - F(few, 2 ** plan.m))
    return best


def verdict(name, plan):
    group, _, g = SOURCES[name]
    if name.startswith("device"):
        return "BAD: bit 1 of every block is always 0"
    if name.startswith("seeded"):
        return "BAD: at most 2^32 possible outputs in all"
    if name.startswith("slow"):
        # About 84% ones when stopped. The promise for the worst source of that kind is
        # void, but this one has independent bits, and those have a better bound.
        ones = .84
        one_block = (plan.m + plan.n * math.log2(ones ** 2 + (1 - ones) ** 2)) / 2 - 1
        return f"no promise after the start; really 2^{math.ceil(one_block)} per block when stopped"
    who = ", to anyone who knows the signal" if "signal" in name else ""
    if g == 1:
        return "BAD: no new randomness" + who
    if group == "obeys":
        return f"fine: error at most 2^{math.ceil(promise(plan, g))}"
    floor = at_least(plan, g)
    if floor > F(1, 2):
        return f"BAD: error of one block above {math.floor(float(floor) * 100) / 100}{who}"
    return f"weaker: promise falls to 2^{math.ceil(promise(plan, g))}"


# ---------------------------------------------------------------- how bad, tiny and exact

def tiny_error(source, n, m, k, checks=None):
    """The largest advantage of any test that sees the key and all output, exactly.
    source is (D, f): the next bit is 1 with chance f(past bits, key) / D, or f(past bits, None)
    if f does not look at the key. With `checks` (a function making fresh HealthChecks) the
    program stops at a failing block, the test also sees where and why, and `fair` means
    fair bits released up to the same stopping point."""
    unit, f = source
    chunks = list(product((0, 1), repeat=n))

    def streams(t):
        """(stopping point, block numbers released, chance times unit^(n k)) for each noise string."""
        level = {(): 1}
        for _ in range(n * k):
            new = {}
            for past, p in level.items():
                one = f(past, t)
                if one:
                    new[past + (1,)] = p * one
                if one != unit:
                    new[past + (0,)] = p * (unit - one)
            level = new
        out = []
        for past, p in level.items():
            blocks = tuple(int("".join(map(str, past[i:i + n])), 2) for i in range(0, n * k, n))
            h, end = checks and checks(), (k, None)
            for i, x in enumerate(blocks if checks else ()):
                why = h.feed(x, n)
                if why:
                    end = i, why
                    break
            out.append((end, blocks[:end[0]], p))
        return out

    ignores_key = not getattr(f, "sees_key", False)
    fixed, total, keys = streams(None) if ignores_key else None, F(0), 2 ** (n + m - 1)
    for t in product((0, 1), repeat=n + m - 1):
        table = [int("".join(map(str, nb.hash_plain(t, x, m))), 2) for x in chunks]
        real, weight = {}, {}
        for end, blocks, p in fixed or streams(t):
            y = 0
            for x in blocks:
                y = y << m | table[x]
            real[end, y] = real.get((end, y), 0) + p
            weight[end] = weight.get(end, 0) + p
        for end, w in weight.items():
            size = 2 ** (m * end[0])
            total += F(sum(abs(size * real.get((end, y), 0) - w) for y in range(size)), size)
    return total / 2 / keys / unit ** (n * k)


def coin(ones, unit=100):
    return unit, lambda past, t: ones


def repeats(chance, unit=100):
    return unit, lambda past, t: unit // 2 if not past else chance if past[-1] else unit - chance


def pattern(text):
    return 1, lambda past, t: int(text[len(past) % len(text)])


def cheat(n):
    """Fair bits, except that the last bit that matters makes output bit 0 a zero."""
    def f(past, t):
        i, window = len(past) % n, t[:n]
        if not window[i] or any(window[i + 1:]):
            return 1
        return 2 * (sum(a & b for a, b in zip(window, past[len(past) - i:])) % 2)
    f.sees_key = True
    return 2, f


TINY = [
    ("obeys", "biased, 75% ones", coin(75)),
    ("obeys", "sticky: repeats 75%", repeats(75)),
    ("breaks", "stuck", coin(0)),
    ("breaks", "77% ones", coin(77)),
    ("breaks", "97% ones (the same as shared signal, 3% own noise)", coin(97)),
    ("breaks", "alternates 97%", repeats(3)),
    ("breaks", "alternating 0101 (the same as any injected signal)", pattern("01")),
    ("breaks", "fair bits from a device that sees the key", cheat(8)),
]


def tiny_row(i):
    return float(tiny_error(TINY[i][2], 8, 1, 2))


# ---------------------------------------------------------------- false alarms, speed

def alarms(seed):
    """Runs stopped when every bit is exactly as guessable as allowed, at a loose setting."""
    plan, stopped = nb.make_plan(G, alarm="2^-20", max_blocks=200), 0
    for run in range(100):
        rng = random.Random(f"alarm/{seed}/{run}")
        source, h = biased(rng, .75), nb.HealthChecks(plan.rct_cutoff, plan.apt_window, plan.apt_cutoff)
        stopped += h.feed(source(plan.startup_bits + 200 * plan.n), plan.startup_bits + 200 * plan.n) is not None
    return stopped


def speed(g):
    plan, rng = nb.make_plan(g), random.Random(1)
    conv = nb.Converter(plan, nb.Key(format(rng.getrandbits(plan.key_bits), f"0{plan.key_bits}b")))
    conv.startup(rng.getrandbits(plan.startup_bits))
    blocks = [rng.getrandbits(plan.n) for _ in range(2000)]
    begin = time.perf_counter()
    for x in blocks:
        conv.block(x)
    rate = len(blocks) / (time.perf_counter() - begin)
    return plan, rate * plan.n / 8e3, rate * plan.m / 8e3


def main():
    begin, plan = time.time(), nb.make_plan(G)
    print(nb.describe(plan))
    with Pool(4) as pool:
        rows = pool.map(try_source, SOURCES, chunksize=1)
        tiny = pool.map(tiny_row, range(len(TINY)), chunksize=1)
        stopped = sum(pool.map(alarms, range(4)))
    print(f"\nFULL SIZE, g assumed {G}. {RUNS} runs of up to {BLOCKS} blocks, broken from the start, and {RUNS} more")
    print("that break part-way. Startup: stopped by the startup check. In all: stopped at any time. Later:")
    print("stopped, when it broke part-way. Delay: median raw bits from the break to the end of the failing block.")
    print("Escaped: most blocks released in any run that contain bits from after the break.")
    print("Ones: how far the share of ones in the output is from 1/2, in standard deviations.\n")
    print(f"{'made-up noise':33}{'startup':>9}{'in all':>8}{'later':>7}{'delay':>7}{'escaped':>8}{'ones':>6}  output")
    for name, at_start, first, caught, late, blocks, z in rows:
        ones = "-" if z is None else f"{z:+.1f}"
        if SOURCES[name][0] == "obeys":
            print(f"{name:33}{f'{first} false alarms':>39}{ones:>6}  {verdict(name, plan)}")
        else:
            print(f"{name:33}{f'{at_start}/{RUNS}':>9}{f'{first}/{RUNS}':>8}{f'{caught}/{RUNS}':>7}"
                  f"{int(median(late)) if late else '-':>7}{max(blocks) if blocks else '-':>8}{ones:>6}  {verdict(name, plan)}")
    bound = math.sqrt(2 * .75 ** 8)
    print("\nTINY SIZE, exact: 8 raw bits to 1, two blocks, one key, no health checks.")
    print(f"Promise if g = {G} holds: error at most {bound:.3f}. Worst possible: 0.750.")
    for (group, name, _), e in zip(TINY, tiny):
        print(f"  {group:7}{name:54}{e:.4f}{'  above the promise' if e > bound else ''}")
    loose = nb.make_plan(G, alarm="2^-20", max_blocks=200)
    print(f"\nFALSE ALARMS at a loose setting (2^-20 per decision, 200 blocks), worst allowed noise:"
          f"\n  {stopped} of 400 runs stopped; the bound is {float(loose.false_alarm_bound()):.3f} per run")
    print("\nSPEED, one process, hashing and checks together")
    for g in ("3/4", "0.9", "0.99"):
        p, raw, fair = speed(g)
        print(f"  g {g:5} {p.n:6} bits to {p.m}: {raw:7.0f} kB/s of raw noise in, {fair:6.0f} kB/s of fair bits out")
    print(f"\n{time.time() - begin:.0f} seconds")


if __name__ == "__main__":
    main()
