"""Made-up sources with known answers.   python3 -m unittest test_devices   (offline)"""
import random, unittest
import guess, record_camera as cam


def frames(n, f, sites=192, seed=1):
    r, out = random.Random(seed), []
    for t in range(n): out += f(r, t, out[-sites:])
    return out


class T(unittest.TestCase):
    def check(self, bits, verdict, low=None, high=None, sites=192, across=16):
        r = guess.judge(bits, sites, across); self.assertEqual(r["verdict"], verdict, r)
        if low is not None: self.assertTrue(low <= r["guessed_right"] <= high, r)
        return r

    def test_fair_bits_are_not_ruled_out(self): self.check(frames(300, lambda r, t, p: [r.getrandbits(1) for _ in range(192)]), "not ruled out", .48, .53)

    def test_lopsided_bits_score_their_true_chance(self): self.check(frames(300, lambda r, t, p: [+(r.random() < .8) for _ in range(192)]), "not ruled out", .78, .82)

    def test_sticky_spots(self): self.check(frames(300, lambda r, t, p: [b ^ (r.random() < .05) for b in p] or [r.getrandbits(1) for _ in range(192)]), "not suitable", .93, .97)

    def test_the_whole_picture_flipping_together(self):
        def f(r, t, p): x = r.getrandbits(1); return [b ^ x for b in p] or [r.getrandbits(1) for _ in range(192)]
        self.assertEqual(self.check(frames(300, f), "not suitable")["best_guesser"], "change across the picture")

    def test_a_smoothed_picture(self):
        def f(r, t, p):
            v = [r.getrandbits(1)]
            for _ in range(191): v.append(v[-1] ^ (r.random() < .03))
            return v
        self.check(frames(300, f), "not suitable")

    def test_a_repeating_reading_and_a_pattern(self):
        r = random.Random(2); v = []
        while len(v) < 3600: v += [r.getrandbits(1)] * 40
        self.check(v[:3600], "not suitable", sites=1, across=1); self.check([+(i % 7 in (0, 1, 3)) for i in range(3600)], "not suitable", .99, 1, 1, 1)

    def test_too_few(self): r = random.Random(3); self.check([r.getrandbits(1) for _ in range(600)], "too few bits", sites=1, across=1)

    def test_guessers_never_look_ahead(self):
        r = random.Random(4); a = [r.getrandbits(1) for _ in range(5 * 192)]
        for i in (1, 200, 500, 700):
            b = a[:i] + [1 - x for x in a[i:]]
            for (n, f), g in zip(guess.guessers(a, 192, 16).items(), guess.guessers(b, 192, 16).values()): self.assertEqual(f(i), g(i), n)

    def test_the_camera_recorder(self):
        size = cam.W * cam.H * 3 // 2; r = random.Random(5)
        def noisy(n): b = bytearray(b"\x14" * size); [b.__setitem__(i, 18 + r.getrandbits(2)) for i in cam.AT]; return bytes(b)
        out = cam.collect(noisy, 300); self.assertEqual((len(out["bits"]), out["pictures"], out["sites"]), (300 * 192, 300, 192))
        spiky = lambda n: noisy(n)[:5000] + b"\xff" + noisy(n)[5001:]; self.assertEqual(cam.collect(spiky, 300)["pictures"], 300)      # one bright dot is noise
        def leak(n): b = bytearray(noisy(n)); i = cam.AT[100]; b[i - 60:i + 60] = b"\x60" * 120; return bytes(b)
        self.assertIn("light", cam.collect(leak, 300)["refused"]); self.assertIn("light", cam.collect(lambda n: b"\xb0" * size, 300)["refused"]); self.assertIn("black", cam.collect(lambda n: b"\x10" * size, 300)["refused"]); self.assertIn("arrived", cam.collect(lambda n: b"", 300)["refused"])


if __name__ == "__main__": unittest.main()
