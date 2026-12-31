# SPDX-License-Identifier: MIT
"""Independent brute-force check of TwoSources.lean: two devices taking turns, the second as nasty as it can be."""
from fractions import Fraction as F
from itertools import product
import random
random.seed(17)
def out(t, x, m): return tuple(sum(t[i + j] & x[j] for j in range(len(x))) % 2 for i in range(m))
def edge(w, n, m):          # the best test, one that sees the key, gains half the total absolute difference
    tot = F(0); K = list(product((0, 1), repeat=n + m - 1))
    for t in K:
        o = {}
        for x, p in w.items():
            if p: y = out(t, x, m); o[y] = o.get(y, 0) + p
        tot += sum(abs(o.get(y, 0) - F(1, 2**m)) for y in product((0, 1), repeat=m))
    return tot / len(K) / 2
def source(n, own, first, second):      # first(past), second(past) = chance that the next bit is 1; past holds both devices' bits
    w = {}
    for x in product((0, 1), repeat=n):
        p = F(1)
        for i, b in enumerate(x):
            q = (first if own[i] else second)(x[:i]); p *= q if b else 1 - q
        w[x] = p
    return w
worst = F(0); tries = 0
for trial in range(80):
    n, m = random.choice([(4, 1), (6, 1), (6, 2), (5, 2), (7, 1)]); g = F(random.randint(10, 18), 20); own = [random.random() < .6 for _ in range(n)]
    c, e = {}, {}
    first = lambda p: c.setdefault(p, random.choice([g, 1 - g, F(1, 2)])); nasty = lambda p: e.setdefault(p, F(random.randint(0, 1)))      # a fixed rule that reads everything so far
    a = sum(own); d = edge(source(n, own, first, nasty), n, m); limit = 2**m * g**a
    assert (2 * d)**2 <= limit; worst = max(worst, (2 * d)**2 / limit); tries += 1
print(tries, "pairs of devices, bound never broken; closest:", round(float(worst), 3))
n = 8; own = [i % 2 == 0 for i in range(n)]; w = source(n, own, lambda p: F(1, 2), lambda p: F(p[-1]))
xor = {}
for x, p in w.items(): y = tuple(x[i] ^ x[i + 1] for i in range(0, n, 2)); xor[y] = xor.get(y, 0) + p
print("copycat, comparing: chance of all zeros =", xor[(0,) * 4], "| hashing to 1 bit: edge", float(edge(w, n, 1)), "limit", round((2 / 2**4)**.5 / 2, 3))
assert xor[(0,) * 4] == 1
