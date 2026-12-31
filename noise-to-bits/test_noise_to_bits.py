# SPDX-License-Identifier: MIT
"""Run: python3 -m unittest test_noise_to_bits      (test_mutations.py is separate)"""
import contextlib
import io
import json
import os
import pickle
import random
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction as F
from itertools import product
from math import comb

import noise_to_bits as nb
import simulate

HERE = os.path.dirname(os.path.abspath(nb.__file__))
SMALL = dict(g="1/2", target="2^-10", max_blocks=6, m=16, alarm="2^-20")


def text_of(rng, bits):
    return format(rng.getrandbits(bits), f"0{bits}b")


def as_int(bits):
    return int("".join(map(str, bits)), 2)


class Hash(unittest.TestCase):
    def test_vector_worked_by_hand(self):
        # t = 100110, x = 1101. Windows 1001, 0011, 0110; AND x: 1001, 0001, 0100.
        self.assertEqual(nb.hash_plain([1, 0, 0, 1, 1, 0], [1, 1, 0, 1], 3), [0, 1, 1])
        self.assertEqual(nb.hash_block(0b100110, 0b1101, 3), 0b011)

    def test_agrees_with_definition(self):
        rng = random.Random(1)
        for _ in range(300):
            n, m = rng.randint(1, 90), rng.randint(1, 40)
            t = [rng.getrandbits(1) for _ in range(n + m - 1)]
            x = [rng.getrandbits(1) for _ in range(n)]
            self.assertEqual(nb.hash_block(as_int(t), as_int(x), m), as_int(nb.hash_plain(t, x, m)))

    def test_one_key_in_2_to_the_m_collides(self):
        for n, m in ((2, 2), (3, 2), (4, 3)):
            for x, y in product(range(2 ** n), repeat=2):
                if x < y:
                    same = sum(nb.hash_block(t, x, m) == nb.hash_block(t, y, m) for t in range(2 ** (n + m - 1)))
                    self.assertEqual(same, 2 ** (n - 1))


class Sizes(unittest.TestCase):
    def test_exact_rule_and_no_waste(self):
        for g, target, k in (("1/2", "2^-40", 1), ("3/4", "2^-40", 2 ** 20), ("0.9", "1e-9", 1000), ("0.99", "2^-64", 7)):
            p = nb.make_plan(g, target, k)
            g, d = F(g), nb.number(target) / k
            ways = 3 * k + 2
            self.assertLessEqual(ways * 2 ** p.m * g ** p.n, (2 * d) ** 2)
            self.assertGreater(ways * 2 ** p.m * g ** (p.n - 8), (2 * d) ** 2)
            self.assertEqual((p.n % 8, p.key_bits), (0, p.n + p.m - 1))

    def test_equality_is_allowed_and_one_step_less_is_not(self):
        # 2 * 2^8 * (1/2)^n = (2/16)^2 exactly at n = 15
        self.assertTrue(nb.big_enough(15, 8, F(1, 2), F(1, 16), 2))
        self.assertFalse(nb.big_enough(14, 8, F(1, 2), F(1, 16), 2))

    def test_numbers_are_exact(self):
        self.assertEqual(nb.number("0.9"), F(9, 10))
        self.assertEqual(nb.number("2^-40"), F(1, 2 ** 40))
        self.assertRaises(nb.Refused, nb.number, 0.9)

    def test_refusals(self):
        for bad in (dict(g="0.4"), dict(g="1"), dict(g="1.2"), dict(g="0.9999"), dict(target="0"), dict(target="1"),
                    dict(alarm="0"), dict(max_blocks=0), dict(m=12), dict(m=0), dict(g=0.75)):
            with self.subTest(bad), self.assertRaises(nb.Refused):
                nb.make_plan(**{**SMALL, **bad})


def random_source(rng, unit, top):
    """Any dependence on the past, with every guessing chance at most top/unit."""
    chosen = {}
    return unit, lambda past, t: chosen.setdefault(past, rng.choice([top, unit - top, unit // 2]))


class Bound(unittest.TestCase):
    """The promise, checked by listing every key and every noise string."""

    def test_without_checks_as_proved_in_lean(self):
        rng = random.Random(2)
        for _ in range(25):
            n, m, k = rng.choice([(3, 1, 2), (3, 2, 2), (4, 1, 2), (2, 1, 3), (5, 2, 1), (3, 1, 3)])
            top = rng.randint(10, 19)
            e = simulate.tiny_error(random_source(rng, 20, top), n, m, k)
            self.assertLessEqual((2 * e / k) ** 2, 2 ** m * F(top, 20) ** n)

    def test_with_checks_that_stop(self):
        rng, worse = random.Random(3), 0
        for _ in range(25):
            n, m, k = rng.choice([(3, 1, 2), (4, 1, 2), (3, 1, 3), (4, 2, 2)])
            top = rng.randint(10, 19)
            checks = lambda: nb.HealthChecks(4, 5, 5)
            source = random_source(rng, 20, top)
            e = simulate.tiny_error(source, n, m, k, checks)
            self.assertLessEqual((2 * e / k) ** 2, nb.stops(k) * 2 ** m * F(top, 20) ** n)
            worse += e > simulate.tiny_error(source, n, m, k)
        self.assertGreater(worse, 0)    # so a stop really does reveal something: the factor is not idle

    def test_stops_covers_every_ending(self):
        for k in (1, 2, 9):
            endings = {"never"} | {(c, b) for c in ("repetition", "proportion") for b in range(1, k + 1)}
            endings |= {("startup", b) for b in range(k + 1)}
            self.assertEqual(nb.stops(k), len(endings))

    def test_calculator_on_known_answers(self):
        self.assertEqual(simulate.tiny_error(simulate.coin(50), 3, 1, 2),
                         F(1, 8) * F(3, 4))     # fair noise: only the key 000.. on the window is bad
        self.assertEqual(simulate.tiny_error(simulate.coin(0), 3, 2, 2), F(15, 16))
        self.assertEqual(simulate.tiny_error(simulate.cheat(3), 3, 1, 1), F(1, 2))


def slow_verdict(bits, rct, window, apt):
    """The two tests of SP 800-90B, bit by bit. Position of the first failure, or None."""
    run, last, first, same = 0, None, None, 0
    for i, b in enumerate(bits):
        run = run + 1 if b == last else 1
        last = b
        if i % window == 0:
            first, same = b, 0
        same += b == first
        if run >= rct or same >= apt:
            return i
    return None


class Checks(unittest.TestCase):
    def test_same_verdict_as_bit_by_bit(self):
        rng, failures = random.Random(4), 0
        for _ in range(3000):
            rct, window = rng.randint(2, 12), rng.randint(3, 20)
            apt, repeat = rng.randint(2, window), rng.random()
            bits = [0]
            for _ in range(rng.randint(5, 80)):
                bits.append(bits[-1] if rng.random() < repeat else 1 - bits[-1])
            want, h, at, got = slow_verdict(bits, rct, window, apt), nb.HealthChecks(rct, window, apt), 0, None
            while at < len(bits):
                piece = bits[at:at + rng.randint(1, 30)]
                if h.feed(as_int(piece), len(piece)):
                    got = at, at + len(piece)
                    break
                at += len(piece)
            if want is None:
                self.assertIsNone(got)
            else:
                failures += 1
                self.assertTrue(got and got[0] <= want < got[1], (want, got))
        self.assertGreater(failures, 500)

    def test_repetition_cutoff(self):
        for g, alarm in (("1/2", "2^-40"), ("3/4", "2^-20"), ("0.9", "2^-30")):
            c, g, alarm = nb.rct_cutoff(F(g), nb.number(alarm)), F(g), nb.number(alarm)
            self.assertLessEqual(g ** (c - 1), alarm)
            self.assertGreater(g ** (c - 2), alarm)

    def test_proportion_cutoff(self):
        for g, alarm, w in (("1/2", "2^-20", 64), ("3/4", "2^-20", 200), ("0.9", "2^-10", 300)):
            c, g, alarm = nb.apt_cutoff(F(g), nb.number(alarm), w), F(g), nb.number(alarm)
            tail = lambda c: sum(comb(w - 1, i) * g ** i * (1 - g) ** (w - 1 - i) for i in range(c - 1, w))
            self.assertLessEqual(tail(c), alarm)
            self.assertGreater(tail(c - 1), alarm)
        self.assertIsNone(nb.apt_cutoff(F("0.99"), nb.number("2^-40"), 1024))   # so the window must grow

    def test_false_alarm_rate_exactly(self):
        # Every noise string of 10 bits, for related sources that obey g: the chance of
        # any alarm is within the bound that the program states.
        rng, g = random.Random(5), F(3, 4)
        rct, window = 5, 5
        apt = nb.apt_cutoff(g, F(1, 3), window)
        bound = 10 * g ** (rct - 1) + 2 * F(1, 3)
        for _ in range(10):
            unit, f = random_source(rng, 20, 15)
            bad = F(0)
            for bits in product((0, 1), repeat=10):
                if nb.HealthChecks(rct, window, apt).feed(as_int(bits), 10):
                    p = F(1)
                    for i, b in enumerate(bits):
                        one = F(f(bits[:i], None), unit)
                        p *= one if b else 1 - one
                    bad += p
            self.assertLessEqual(bad, bound)

    def test_startup_covers_both_checks(self):
        for g in ("1/2", "0.9", "0.99"):
            p = nb.make_plan(g)
            self.assertGreaterEqual(p.startup_bits, max(1024, p.rct_cutoff, p.apt_window))
            self.assertLess(p.apt_cutoff, p.apt_window)
            for stuck in (0, 2 ** p.startup_bits - 1):
                with self.assertRaises(nb.BadNoise):
                    nb.Converter(p, nb.Key(text_of(random.Random(1), p.key_bits))).startup(stuck)


class Converting(unittest.TestCase):
    def setUp(self):
        self.rng, self.plan = random.Random(6), nb.make_plan(**SMALL)
        self.key = nb.Key(text_of(self.rng, self.plan.key_bits))

    def started(self, used=0):
        c = nb.Converter(self.plan, self.key, used)
        c.startup(self.rng.getrandbits(self.plan.startup_bits))
        return c

    def test_wrong_key_lengths(self):
        for extra in (-1, 1):
            with self.assertRaises(nb.Refused):
                nb.Converter(self.plan, nb.Key(text_of(self.rng, self.plan.key_bits + extra)))

    def test_bad_keys(self):
        for bad in ("", "0102", "0" * 100, "1" * 100):
            self.assertRaises(nb.Refused, nb.Key, bad)

    def test_key_is_never_shown(self):
        key = nb.Key("1011" * 20)
        for shown in (repr(key), str(key), f"{key}", repr(nb.Converter.__init__)):
            self.assertNotIn("1011", shown)
        self.assertRaises(TypeError, pickle.dumps, key)

    def test_block_limit(self):
        c = self.started(used=4)
        c.block(self.rng.getrandbits(self.plan.n))
        c.block(self.rng.getrandbits(self.plan.n))
        self.assertRaises(nb.Refused, c.block, self.rng.getrandbits(self.plan.n))

    def test_startup_first_and_once(self):
        c = nb.Converter(self.plan, self.key)
        self.assertRaises(nb.Refused, c.block, 1)
        c = self.started()
        self.assertRaises(nb.Refused, c.startup, 1)

    def test_stops_and_stays_stopped(self):
        c = self.started()
        with self.assertRaises(nb.BadNoise) as caught:
            for _ in range(6):
                c.block(0)
        self.assertNotIn("position", str(caught.exception))
        self.assertRaises(nb.Refused, c.block, self.rng.getrandbits(self.plan.n))


class CommandLine(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.at = lambda name: os.path.join(folder.name, name)
        self.rng, self.plan = random.Random(7), nb.make_plan(**SMALL)

    def call(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = nb.main(list(args))
        return code, out.getvalue() + err.getvalue()

    def new_key(self, name="k", *more):
        return self.call("new-key", "--g", "1/2", "--target", "2^-10", "--max-blocks", "6", "--out-bits", "16",
                         "--alarm", "2^-20", "--key", self.at(name), *more)

    def noise(self, name, blocks, spoil=None):
        n = self.plan.n
        parts = [self.rng.getrandbits(n).to_bytes(n // 8, "big") for _ in range(blocks)]
        if spoil is not None:
            parts[spoil:] = [bytes(n // 8)] * (blocks - spoil)
        data = self.rng.getrandbits(self.plan.startup_bits).to_bytes(self.plan.startup_bits // 8, "big") + b"".join(parts)
        with open(self.at(name), "wb") as f:
            f.write(data)
        return data

    def run_it(self, noise, out, key="k"):
        return self.call("run", "--key", self.at(key), "--input", self.at(noise), "--output", self.at(out))

    def read(self, name):
        with open(self.at(name), "rb") as f:
            return f.read()

    def record(self):
        return json.loads(self.read("k.record.json"))

    def test_key_files(self):
        code, shown = self.new_key()
        key = self.read("k").decode().strip()
        self.assertEqual((code, len(key)), (0, self.plan.key_bits))
        self.assertEqual(os.stat(self.at("k")).st_mode & 0o777, 0o600)
        self.assertNotIn(key[:24], shown + self.read("k.record.json").decode())
        self.assertEqual(self.new_key()[0], nb.EXIT_REFUSED)              # never overwrites
        self.assertEqual(self.read("k").decode().strip(), key)
        self.new_key("other")
        self.assertNotEqual(self.read("other"), self.read("k"))

    def test_whole_path_against_the_definition(self):
        key = text_of(self.rng, self.plan.key_bits)
        with open(self.at("dice"), "w") as f:
            f.write(key[:20] + "\n" + key[20:] + "\n")
        self.assertEqual(self.new_key("k", "--from-file", self.at("dice"))[0], 0)
        data = self.noise("raw", 3) + b"xy"
        with open(self.at("raw"), "ab") as f:
            f.write(b"xy")
        self.assertEqual(self.run_it("raw", "out")[0], 0)
        # bits by hand: first bit in time = top bit of the first byte
        bits = [byte >> (7 - i) & 1 for byte in data for i in range(8)][self.plan.startup_bits:]
        t, want = [int(c) for c in key], []
        for b in range(3):
            y = nb.hash_plain(t, bits[b * self.plan.n:(b + 1) * self.plan.n], 16)
            want += [sum(bit << (7 - i) for i, bit in enumerate(y[at:at + 8])) for at in (0, 8)]
        self.assertEqual(self.read("out"), bytes(want))
        self.assertEqual((self.record()["blocks_used"], self.record()["stopped"]), (3, False))

    def test_wrong_length_key_is_refused_and_not_stored(self):
        with open(self.at("dice"), "w") as f:
            f.write(text_of(self.rng, self.plan.key_bits - 1))
        self.assertEqual(self.new_key("k", "--from-file", self.at("dice"))[0], nb.EXIT_REFUSED)
        self.assertFalse(os.path.exists(self.at("k")))

    def test_block_limit_holds_across_runs(self):
        self.new_key()
        self.noise("raw", 4)
        self.assertEqual(self.run_it("raw", "a")[0], 0)
        code, shown = self.run_it("raw", "b")
        self.assertEqual((code, len(self.read("a")), len(self.read("b"))), (nb.EXIT_REFUSED, 8, 4))
        self.assertIn("make a new key", shown)
        self.assertEqual(self.run_it("raw", "c")[0], nb.EXIT_REFUSED)
        self.assertFalse(os.path.exists(self.at("c")))

    def test_bad_noise_is_loud_and_retires_the_key(self):
        self.new_key()
        self.noise("raw", 6, spoil=2)
        code, shown = self.run_it("raw", "out")
        self.assertEqual(code, 3)
        self.assertIn("STOPPED", shown)
        self.assertIn("Do not use those earlier blocks", shown)
        self.assertIn(f"{len(self.read('out')) // 2} earlier blocks", shown)
        self.assertLess(len(self.read("out")), 12)
        self.assertTrue(self.record()["stopped"])
        self.noise("good", 1)
        self.assertEqual(self.run_it("good", "again")[0], nb.EXIT_REFUSED)

    def test_bad_startup_leaves_no_file_and_retires_the_key(self):
        self.new_key()
        with open(self.at("raw"), "wb") as f:
            f.write(bytes(5000))
        self.assertEqual(self.run_it("raw", "out")[0], 3)
        self.assertFalse(os.path.exists(self.at("out")))
        self.assertTrue(self.record()["stopped"])

    def test_other_refusals(self):
        self.new_key()
        self.noise("raw", 2)
        self.assertEqual(self.run_it("raw", "out", key="nokey")[0], nb.EXIT_REFUSED)
        self.assertEqual(self.run_it("raw", "raw")[0], nb.EXIT_REFUSED)     # existing output
        with open(self.at("short"), "wb") as f:
            f.write(b"abc")
        self.assertEqual(self.run_it("short", "out")[0], nb.EXIT_REFUSED)
        self.noise("none", 0)
        self.assertEqual(self.run_it("none", "out")[0], nb.EXIT_REFUSED)
        with nb.open_key(self.at("k")):                                     # in use elsewhere
            self.assertIn("another run", self.run_it("raw", "out")[1])
        os.chmod(self.at("k"), 0o640)
        self.assertIn("other users", self.run_it("raw", "out")[1])
        os.chmod(self.at("k"), 0o600)
        os.unlink(self.at("k.record.json"))
        self.assertIn("record of use is missing", self.run_it("raw", "out")[1])
        self.assertFalse(os.path.exists(self.at("out")))

    def test_blocks_are_counted_before_they_are_released(self):
        self.new_key()
        raw, test = io.BytesIO(self.noise("raw", 3)), self

        class Sink:
            released = 0
            def write(self, data):
                self.released += 1          # a power cut here must not undercount
                test.assertGreaterEqual(test.record()["blocks_used"], self.released)
                if self.released == 2:
                    raise KeyboardInterrupt
            def flush(self):
                pass
        with self.assertRaises(KeyboardInterrupt):
            nb.convert(self.at("k"), raw, Sink())
        self.assertEqual(self.record()["blocks_used"], 2)

    def test_as_a_real_program(self):
        self.new_key()
        done = subprocess.run([sys.executable, os.path.join(HERE, "noise_to_bits.py"), "run", "--key", self.at("k")],
                              input=self.noise("raw", 2), capture_output=True)
        self.assertEqual((done.returncode, len(done.stdout)), (0, 4))
        self.new_key("k2")
        done = subprocess.run([sys.executable, os.path.join(HERE, "noise_to_bits.py"), "run", "--key", self.at("k2")],
                              input=bytes(5000), capture_output=True)
        self.assertEqual((done.returncode, done.stdout), (3, b""))


if __name__ == "__main__":
    unittest.main()
