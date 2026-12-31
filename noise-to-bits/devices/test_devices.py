"""Made-up sources with known answers.   python3 -m unittest test_devices   (offline)"""
import io, random, struct, unittest
import guess, record_camera as cam, record_mic as mic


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

    def test_the_microphone_recorder(self):
        r, rate = random.Random(6), 48000
        def au(sample, seconds=14, channels=1, rate=rate, kind=5): return io.BytesIO(b".snd" + struct.pack(">5I", 28, 0xFFFFFFFF, kind, rate, channels) + b"\0" * 4 + b"".join(struct.pack(">i", sample(i, c)) for i in range(rate * seconds) for c in range(channels))).read
        out = mic.collect(au(lambda i, c: (i // 48 % 2) << 8 if i % 48 == 0 else 0x7F000000), 12); self.assertEqual(out["bits"], "01" * 6000)      # the right digit of the right samples
        self.assertIn("zero", mic.collect(au(lambda i, c: 0), 12)["refused"]); self.assertIn("no sound", mic.collect(io.BytesIO().read, 12)["refused"])
        self.assertIn("rate", mic.collect(au(lambda i, c: 1, 1, rate=44100 + 50), 12)["refused"]); self.assertIn("early", mic.collect(au(lambda i, c: 256, 5), 12)["refused"])
        self.assertEqual(mic.collect(au(lambda i, c: 0 if c else 3 << 8, 13, 2, 8000), 11)["bits"], "1" * 11000)
        coarse = mic.collect(au(lambda i, c: r.randrange(-9, 9) << 16), 12)      # a 16-bit input dressed up as 24 has nothing in its last digit
        self.assertEqual(guess.judge([int(c) for c in coarse["bits"]])["verdict"], "not suitable")

    def both(self, mic_bits, seed=7):      # a camera that hardly changes, like the real one, with a given microphone
        r = random.Random(seed); c = frames(600, lambda r, t, p: [b ^ (r.random() < .01) for b in p] or [r.getrandbits(1) for _ in range(192)], seed=seed)
        return dict(camera=dict(sites=192, across=16, bits="".join(map(str, c))), microphone=dict(bits="".join(map(str, mic_bits(r, c)))))

    def test_a_good_microphone_beside_a_bad_camera(self):
        out = guess.judge_both(self.both(lambda r, c: [r.getrandbits(1) for _ in range(20000)]))
        self.assertEqual((out["camera"]["verdict"], out["microphone"]["verdict"], out["mix"]["counted_device"]), ("not suitable", "not ruled out", "microphone"))
        self.assertGreater(out["mix"]["blocks"], 3); self.assertEqual(out["mix"]["output_bits"], 256 * out["mix"]["blocks"]); self.assertGreater(out["mix"]["all_bits_per_block"], out["mix"]["counted_bits_per_block"])

    def test_a_microphone_that_copies_the_camera_looks_fine_alone_but_not_together(self):
        r = random.Random(8); c = [r.getrandbits(1) for _ in range(6000 * 48)]      # the copy: is the number of ones in the picture odd or even?
        x = dict(camera=dict(sites=48, across=8, bits="".join(map(str, c))), microphone=dict(bits="".join(str(sum(c[p * 48:p * 48 + 48]) & 1) for p in range(6000))))
        self.assertEqual(guess.judge([int(b) for b in x["microphone"]["bits"]])["verdict"], "not ruled out"); out = guess.judge_both(x)
        self.assertEqual(out["microphone"]["verdict"], "not suitable"); self.assertIn("other device", out["microphone"]["best_guesser"])

    def test_two_bad_devices_are_not_mixed(self): self.assertIn("nothing was mixed", guess.judge_both(self.both(lambda r, c: [0] * 20000))["mix"])

    def test_recording_both_at_once_from_made_up_devices(self):
        import shutil, record_both
        if not shutil.which("ffmpeg"): self.skipTest("needs ffmpeg")
        src = lambda v, a: ["-re", "-f", "lavfi", "-i", "%s:s=1280x720:r=30[out0];%s[out1]" % (v, a)]
        fast = lambda v, a: src(v, a)[1:]      # without -re, as fast as it can
        out = record_both.record(fast("color=c=0x101010", "anoisesrc=r=48000:a=0.001"), 12); self.assertEqual((out["camera"]["pictures"], len(out["microphone"]["bits"])), (360, 12000))
        self.assertIn("light", record_both.record(fast("color=c=white", "anoisesrc=r=48000:a=0.001"), 12)["camera"]["refused"])
        self.assertIn("zero", record_both.record(fast("color=c=0x101010", "anullsrc=r=48000"), 12)["microphone"]["refused"])

    def test_a_phone_recording_is_matched_by_the_sound_it_noted(self):
        r = random.Random(9); P, late = 6000, 4      # the microphone copies the picture from 4 pictures ago, and the pictures come unevenly
        c = [r.getrandbits(1) for _ in range(P * 48)]; heard = sorted(r.sample(range(1, 12000), P - 1)); heard = [0] + heard
        odd = [sum(c[p * 48:p * 48 + 48]) & 1 for p in range(P)]; m, p = [], 0
        for i in range(12000):
            while p + 1 < P and heard[p + 1] <= i: p += 1
            m.append(odd[max(0, p - late)])
        out = guess.judge_both(dict(phone=True, camera=dict(sites=48, across=8, sound_before_each=heard, bits="".join(map(str, c))), microphone=dict(bits="".join(map(str, m)))))
        self.assertEqual(out["microphone"]["verdict"], "not suitable"); self.assertIn("4 pictures before", out["microphone"]["best_guesser"])

    def test_a_black_phone_camera_still_judges_the_microphone(self):
        r = random.Random(3); out = guess.judge_both(dict(camera=dict(refused="pure black"), microphone=dict(bits="".join(str(r.getrandbits(1)) for _ in range(20000)))))
        self.assertIn("no verdict", out["camera"]); self.assertEqual(out["microphone"]["verdict"], "not ruled out"); self.assertIn("nothing was mixed", out["mix"])


if __name__ == "__main__": unittest.main()
