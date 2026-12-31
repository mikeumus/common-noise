# SPDX-License-Identifier: MIT
"""Independent brute-force check of Hashing.lean on small made-up sources."""
from fractions import Fraction as F
from itertools import product
import random
random.seed(11); worst = F(0)
def bias(w, n, m):
    # the best possible test gains half the total absolute difference
    X = list(product((0, 1), repeat=n)); rows = X; tot = F(0); N = 0
    for R in product(rows, repeat=m):
        out = {}
        for x in X:
            y = tuple(sum(a & b for a, b in zip(r, x)) % 2 for r in R); out[y] = out.get(y, 0) + w[x]
        tot += sum(abs(out.get(y, 0) - F(1, 2**m)) for y in product((0, 1), repeat=m)); N += 1
    return tot / N / 2
for trial in range(60):
    n, m = random.choice([(2, 1), (3, 1), (4, 1), (5, 1), (3, 2), (4, 2)]); g = F(random.randint(10, 19), 20); c = {}
    def nxt(past): return c.setdefault(past, random.choice([g, 1 - g, F(1, 2)]))
    w = {}
    for x in product((0, 1), repeat=n):
        p = F(1)
        for i, b in enumerate(x): p *= nxt(x[:i]) if b else 1 - nxt(x[:i])
        w[x] = p
    d = bias(w, n, m); q = max(w.values())
    assert sum(w.values()) == 1 and q <= g**n and (2 * d)**2 <= 2**m * q <= 2**m * g**n
    worst = max(worst, (2 * d)**2 / (2**m * q))
print("60 sources, bound never broken; closest it came:", round(float(worst), 3))
