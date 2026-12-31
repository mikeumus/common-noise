# SPDX-License-Identifier: MIT
"""Independent brute-force check of ShortKey.lean on small made-up sources."""
from fractions import Fraction as F
from itertools import product
import random
random.seed(12); worst = F(0); bits = lambda k: list(product((0, 1), repeat=k))
def H(t, x, m): return tuple(sum(a & b for a, b in zip(t[i:], x)) % 2 for i in range(m))
for n, m in [(1, 1), (2, 2), (3, 2), (4, 3), (5, 2)]:       # exactly one key in 2^m collides
    T = bits(n + m - 1)
    for x in bits(n):
        for y in bits(n):
            if x < y: assert sum(H(t, x, m) == H(t, y, m) for t in T) * 2**m == len(T)
for _ in range(60):
    n, m = random.choice([(3, 1), (4, 2), (5, 2), (6, 2), (6, 3)]); g = F(random.randint(10, 19), 20); w = {(): F(1)}
    for _ in range(n):
        v = {}
        for x, p in w.items():
            c = random.choice([g, 1 - g, F(1, 2)]); v[x + (1,)] = p * c; v[x + (0,)] = p * (1 - c)
        w = v
    T = bits(n + m - 1); tot = F(0)
    for t in T:
        out = dict.fromkeys(bits(m), F(0))
        for x, p in w.items(): out[H(t, x, m)] += p
        tot += sum(abs(p - F(1, 2**m)) for p in out.values())
    d = tot / len(T) / 2; q = max(w.values())
    assert (2 * d)**2 <= 2**m * q <= 2**m * g**n; worst = max(worst, (2 * d)**2 / (2**m * q))
print("collisions exact; 60 sources, bound never broken; closest:", round(float(worst), 3))
