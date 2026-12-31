# SPDX-License-Identifier: MIT
"""Break the program on purpose, one line at a time, and confirm that the tests notice.

Run: python3 -m unittest test_mutations      (4 processes, a few seconds)"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))

MUTATIONS = {   # what is broken: (original text, replacement)
    "repetition cutoff one too low": ("while g ** (c - 1) > alarm", "while g ** c > alarm"),
    "proportion cutoff one too low": ("else i + 2 ", "else i + 1 "),
    "proportion check compares wrongly": (">= self.apt", "> self.apt"),
    "repetition check needs one more": ("have, need = 1, self.rct - 1", "have, need = 1, self.rct"),
    "repetition check forgets the last chunk": ("self.tail = joined & ((1 << self.tail_len) - 1)",
                                                "self.tail = self.tail_len = 0"),
    "proportion window never restarts": ("if self.pos == 0:", "if False:"),
    "startup check ignored": ("if self.checks.feed(x, self.plan.startup_bits):", "if False:"),
    "startup check too short": ("window * -(-rct // window))", "8)"),
    "bad block released": ("        if failed:\n", "        if False:\n"),
    "output bits reversed": ("range(m - 1, -1, -1)", "range(m)"),
    "input bytes reversed": ('conv.block(int.from_bytes(raw, "big"))', 'conv.block(int.from_bytes(raw, "little"))'),
    "output bytes reversed": ('.to_bytes(plan.m // 8, "big")', '.to_bytes(plan.m // 8, "little")'),
    "key read backwards": ("len(text), int(text, 2)", "len(text), int(text[::-1], 2)"),
    "short key accepted": ("if key.bits != plan.key_bits", "if key.bits > plan.key_bits"),
    "long key accepted": ("if key.bits != plan.key_bits", "if key.bits < plan.key_bits"),
    "constant key accepted": ("if len(set(text)) == 1 and len(text) > 64", "if False"),
    "key shown": ("hidden>", "{self._value:b}>"),
    "key readable by others": ("os.fchmod(f.fileno(), 0o600)", "os.fchmod(f.fileno(), 0o644)"),
    "exposed key accepted": ("st_mode & 0o077", "st_mode & 0"),
    "allowance for stops dropped": ("return 1 + 2 * max_blocks + (max_blocks + 1)", "return 1"),
    "size rule loose by a factor of 2": ("<= 4 * d.numerator", "<= 8 * d.numerator"),
    "size rule too strict at equality": ("d.denominator ** 2 <= 4", "d.denominator ** 2 < 4"),
    "one block too many": ("if self.used >= self.plan.max_blocks", "if self.used > self.plan.max_blocks"),
    "blocks used forgotten between runs": ('Converter(plan, key, record["blocks_used"])', "Converter(plan, key, 0)"),
    "crash undercounts": ("note(min(conv.used + 256, plan.max_blocks))", "pass"),
    "failure does not retire the key": ("note(conv.used, stopped=True)", "note(conv.used)"),
    "retired key accepted": ('if record["stopped"]', "if False"),
    "failure exits with 0": ("return EXIT_BAD_NOISE", "return 0"),
    "floats accepted": ("if isinstance(text, float)", "if False"),
}


def run_tests(old=None, new=None):
    with tempfile.TemporaryDirectory() as folder:
        for name in ("noise_to_bits.py", "simulate.py", "test_noise_to_bits.py"):
            shutil.copy(os.path.join(HERE, name), folder)
        path = os.path.join(folder, "noise_to_bits.py")
        with open(path) as f:
            text = f.read()
        if old:
            assert text.count(old) == 1, f"found {text.count(old)} times: {old}"
            with open(path, "w") as f:
                f.write(text.replace(old, new))
        done = subprocess.run([sys.executable, "-m", "unittest", "test_noise_to_bits"], cwd=folder,
                              capture_output=True, text=True, timeout=60)
        return done.returncode, done.stderr


class Mutations(unittest.TestCase):
    def test_unbroken_copy_passes(self):
        code, log = run_tests()
        self.assertEqual(code, 0, log)

    def test_every_break_is_noticed(self):
        with ThreadPoolExecutor(4) as pool:
            results = pool.map(lambda change: run_tests(*change), MUTATIONS.values())
            for name, (code, log) in zip(MUTATIONS, results):
                with self.subTest(name):
                    self.assertNotEqual(code, 0, "no test failed")
                    self.assertIn("Ran 31 tests", log)      # it failed in a test, not on import


if __name__ == "__main__":
    unittest.main()
