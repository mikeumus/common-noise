# SPDX-License-Identifier: MIT
"""Independent brute-force check of KeyReuse.lean on small made-up streams."""
from fractions import Fraction as F
from itertools import product
from math import log2, ceil
import random
random.seed(13); bits = lambda k: list(product((0, 1), repeat=k)); worst = 0
def H(t, x, m): return tuple(sum(a & b for a, b in zip(t[i:], x)) % 2 for i in range(m))
def error(n, m, k, source):
    """The best possible test of the key and all k outputs. source(t, past, x) = P(block x)."""
    T = bits(n + m - 1); tot = F(0)
    for t in T:
        state = {((), ()): F(1)}
        for _ in range(k):
            new = {}
            for (past, out), p in state.items():
                for x in bits(n):
                    key = (past + x, out + H(t, x, m)); new[key] = new.get(key, 0) + p * source(t, past, x)
            state = new
        o = dict.fromkeys(bits(m * k), F(0))
        for (_, out), p in state.items(): o[out] += p
        tot += sum(abs(p - F(1, 2**(m * k))) for p in o.values())
    return float(tot / len(T) / 2)
def stream(g, c):
    def f(t, past, x):
        p = F(1)
        for b in x:
            q = c.setdefault(past, random.choice([g, 1 - g, F(1, 2)])); p *= q if b else 1 - q; past += (b,)
        return p
    return f
for _ in range(40):
    n, m, k = random.choice([(2, 1, 2), (3, 1, 2), (3, 2, 2), (2, 1, 3), (3, 1, 3), (4, 1, 2)])
    g = F(random.randint(10, 19), 20); e = error(n, m, k, stream(g, {}))
    bound = k * (2**m * float(g)**n)**.5 / 2
    assert e <= bound + 1e-12; worst = max(worst, e / bound)
print("40 streams, bound never broken; closest:", round(worst, 3))
# a device that sees the key: uniform over blocks whose first output bit is 0
def cheat(t, past, x):
    ok = [y for y in bits(3) if H(t, y, 1) == (0,)]; return F(x in ok, len(ok))
print("device that sees the key: error", error(3, 1, 2, cheat), "| fair noise:", error(3, 1, 2, lambda t, p, x: F(1, 8)))
for g in (.6, .75, .9):    # a million blocks together within 2^-40: d = 2^-60 each
    n = ceil((256 + 2 * 59) / -log2(g)); print(g, "noisy bits per block", n, "key", n + 255)
