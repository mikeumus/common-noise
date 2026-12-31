#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Turn noisy, related bits into nearly fair bits. See README.md.

The hash. Raw noise is cut into blocks of n bits. One key t of n + m - 1 uniform bits
serves every block. Output bit i of a block x is the parity of (t[i .. i+n-1] AND x),
for i = 0 .. m-1. (Lean: `windowHash` in ShortKey.lean.)

The assumption. No raw bit can be guessed with probability above g, even by someone who
knows all earlier bits, and the device cannot see the key or the published output.

The promise. If 2^m * g^n <= (2d)^2 then k blocks together are within k*d of fair
(Lean: `related_bits_key_reuse` in KeyReuse.lean). That theorem has no health checks in
it. A check that stops the program reveals something about the raw noise, so make_plan
asks for more: STOPS * 2^m * g^n <= (2d)^2, where STOPS counts the ways a run can end.
The argument for that factor is in README.md; it is NOT proved in Lean.

Bit order. The first bit in time is the MOST significant bit of the first byte. The same
holds for the output, and for key files, which are the characters 0 and 1, t[0] first.

Python 3.8+, standard library only, macOS or Linux.
"""
import argparse
import contextlib
import fcntl
import json
import math
import os
import secrets
import sys
from fractions import Fraction
from typing import NamedTuple

MAX_BLOCK_BITS = 1 << 17
EXIT_REFUSED, EXIT_BAD_NOISE = 1, 3     # argparse itself uses 2

try:
    popcount = int.bit_count            # Python 3.10+
except AttributeError:
    def popcount(x):
        return bin(x).count("1")


class Refused(Exception):
    """The program will not do this. Nothing is wrong with the noise."""


class BadNoise(Exception):
    """A health check failed. Says only which check and which block, never where in the
    block: STOPS in make_plan counts exactly these messages."""
    def __init__(self, check, block):
        super().__init__(f"{check} check failed {'before' if check == 'startup' else 'in'} block {block}")
        self.check, self.block = check, block


# ---------------------------------------------------------------- choosing the sizes

def number(text):
    """Read '0.9', '3/4', '1e-12' or '2^-40' exactly. Floats are refused: 0.9 the float
    is not 0.9 the number."""
    if isinstance(text, float):
        raise Refused("give numbers as text, such as '0.9' or '2^-40', so that they stay exact")
    if isinstance(text, str) and text.startswith("2^"):
        return Fraction(2) ** int(text[2:])
    return Fraction(text)


class Plan(NamedTuple):
    g: Fraction             # assumed guessing chance of a raw bit
    target: Fraction        # total error allowed over all blocks
    max_blocks: int         # k
    m: int                  # output bits per block
    alarm: Fraction         # false-alarm chance per decision of a health check
    n: int                  # raw bits per block
    rct_cutoff: int         # this many equal bits in a row is a failure
    apt_window: int
    apt_cutoff: int         # this many bits equal to the window's first is a failure
    startup_bits: int       # tested and thrown away at the start of every run

    @property
    def d(self):
        return self.target / self.max_blocks

    @property
    def key_bits(self):
        return self.n + self.m - 1

    def false_alarm_bound(self):
        """Chance that good noise is ever stopped, over one run using every block."""
        raw = self.startup_bits + self.max_blocks * self.n
        windows = -(-raw // self.apt_window)
        return min(Fraction(1), raw * self.g ** (self.rct_cutoff - 1) + windows * self.alarm)


def stops(max_blocks):
    """Ways a key's life can end: never stopped; a repetition or proportion failure in
    block 1..k; a startup failure after 0..k blocks. (A failure retires the key.)"""
    return 1 + 2 * max_blocks + (max_blocks + 1)


def big_enough(n, m, g, d, leaks):
    """Exactly: leaks * 2^m * g^n <= (2d)^2. Integers only, no rounding."""
    p, q = g.numerator, g.denominator
    return leaks * 2 ** m * p ** n * d.denominator ** 2 <= 4 * d.numerator ** 2 * q ** n


def rct_cutoff(g, alarm):
    """Smallest C with g^(C-1) <= alarm: the chance that a run of C starts at a given bit."""
    c = 2
    while g ** (c - 1) > alarm:
        c += 1
    return c


def apt_cutoff(g, alarm, window):
    """Smallest C such that `C or more bits equal to the first` has chance <= alarm.
    After the first bit, each of the other window-1 bits equals it with chance at most g
    whatever came before, so the count is bounded by a binomial tail, summed exactly.
    None if even a constant window would not be surprising enough."""
    p, q, trials = g.numerator, g.denominator, window - 1
    limit = alarm * q ** trials
    ways, weight, tail, i = 1, p ** trials, 0, trials
    while i >= 0 and tail + ways * weight <= limit:
        tail += ways * weight
        ways = ways * i // (trials - i + 1)
        weight = weight // p * (q - p)
        i -= 1
    return None if i == trials else i + 2    # i is the largest failing count of others


def make_plan(g, target="2^-40", max_blocks=2 ** 20, m=256, alarm="2^-40"):
    g, target, alarm = number(g), number(target), number(alarm)
    if not Fraction(1, 2) <= g < 1:
        raise Refused("g must be at least 1/2 and below 1: one of the two values always has chance 1/2 or more")
    if not 0 < target < 1 or not 0 < alarm < 1:
        raise Refused("the target error and the alarm rate must lie between 0 and 1")
    if max_blocks < 1 or m < 8 or m % 8:
        raise Refused("need at least one block, and output bits per block in multiples of 8")
    d, leaks = target / max_blocks, stops(max_blocks)
    # Search on exact integers. Whole bytes only; rounding n up is the safe direction.
    low, high = 0, 8
    while not big_enough(high, m, g, d, leaks):
        low, high = high, 2 * high
        if high > MAX_BLOCK_BITS:
            raise Refused(f"this needs blocks above {MAX_BLOCK_BITS} bits; the source is too weak for this program")
    while high - low > 8:
        mid = (low + high) // 16 * 8
        low, high = (low, mid) if big_enough(mid, m, g, d, leaks) else (mid, high)
    # SP 800-90B uses a window of 1024 for bits. For g near 1 that window cannot tell
    # good from stuck, so double it until the cutoff is no more than halfway from g to 1.
    window = 1024
    while True:
        cutoff = apt_cutoff(g, alarm, window)
        if cutoff is not None and cutoff - 1 <= window * (1 + g) / 2:
            break
        window *= 2
    rct = rct_cutoff(g, alarm)
    return Plan(g, target, max_blocks, m, alarm, high, rct, window, cutoff,
                window * -(-rct // window))


# ---------------------------------------------------------------- the hash

def hash_plain(t, x, m):
    """The definition, on lists of bits. Slow. Used to check hash_block."""
    n = len(x)
    return [sum(t[i + j] & x[j] for j in range(n)) % 2 for i in range(m)]


def hash_block(t, x, m):
    """The same on integers, first bit = most significant. t has n + m - 1 bits, x has n."""
    out = 0
    for shift in range(m - 1, -1, -1):
        out = out << 1 | popcount(t >> shift & x) & 1
    return out


# ---------------------------------------------------------------- health checks

class HealthChecks:
    """The repetition count and adaptive proportion tests of NIST SP 800-90B, 4.4, fed a
    chunk at a time. Same verdict as testing bit by bit, reported at the chunk's end."""

    def __init__(self, rct, window, apt):
        self.rct, self.window, self.apt = rct, window, apt
        self.tail = self.tail_len = self.pos = self.ones = self.first = 0

    def feed(self, x, nbits):
        """None if nothing was found, else 'repetition' or 'proportion'."""
        joined, length = self.tail << nbits | x, self.tail_len + nbits
        same = ~(joined ^ joined >> 1) & ((1 << (length - 1)) - 1)   # 1 where a bit equals the one before
        have, need = 1, self.rct - 1
        while have < need and same:                                  # keep only `need` in a row
            step = min(have, need - have)
            same &= same >> step
            have += step
        self.tail_len = min(length, self.rct - 1)
        self.tail = joined & ((1 << self.tail_len) - 1)

        too_many, left = False, nbits
        while left:
            take = min(self.window - self.pos, left)
            left -= take
            piece = x >> left & ((1 << take) - 1)
            if self.pos == 0:
                self.first, self.ones = piece >> (take - 1), 0
            self.pos += take
            self.ones += popcount(piece)
            too_many |= (self.ones if self.first else self.pos - self.ones) >= self.apt
            self.pos %= self.window
        return "repetition" if same else "proportion" if too_many else None


# ---------------------------------------------------------------- key and converter

class Key:
    """Holds the key and never shows it."""

    def __init__(self, text):
        if not text or set(text) - {"0", "1"}:
            raise Refused("a key must consist only of the characters 0 and 1")
        # Costs 2^(1-bits) of uniformity, far inside the slack in stops().
        if len(set(text)) == 1 and len(text) > 64:
            raise Refused("every bit of this key is the same; that is not a random key")
        self.bits, self._value = len(text), int(text, 2)

    def __repr__(self):
        return f"<key of {self.bits} bits, hidden>"

    def __reduce__(self):
        raise TypeError("a key is not to be pickled")


class Converter:
    """One key, one plan. Call startup() once, then block() for each block."""

    def __init__(self, plan, key, used=0):
        if key.bits != plan.key_bits:
            raise Refused(f"this plan needs a key of {plan.key_bits} bits; this one has {key.bits}")
        self.plan, self._key, self.used = plan, key, used
        self.checks = HealthChecks(plan.rct_cutoff, plan.apt_window, plan.apt_cutoff)
        self.state = "new"

    def startup(self, x):
        """Test plan.startup_bits raw bits. They are never used for output."""
        if self.state != "new":
            raise Refused("startup() runs once, first")
        self._size(x, self.plan.startup_bits)
        if self.checks.feed(x, self.plan.startup_bits):
            self.state = "stopped"
            raise BadNoise("startup", self.used + 1)
        self.state = "running"

    def block(self, x):
        """Hash one block, or raise. No output is made for a block that fails."""
        if self.state != "running":
            raise Refused("run the startup check first" if self.state == "new" else
                          "a health check failed; this converter and its key are finished")
        if self.used >= self.plan.max_blocks:
            raise Refused(f"this key has done its {self.plan.max_blocks} blocks; make a new key")
        self._size(x, self.plan.n)
        self.used += 1
        failed = self.checks.feed(x, self.plan.n)
        if failed:
            self.state = "stopped"
            raise BadNoise(failed, self.used)
        return hash_block(self._key._value, x, self.plan.m)

    @staticmethod
    def _size(x, bits):
        if x < 0 or x >> bits:
            raise Refused(f"expected {bits} raw bits")


# ---------------------------------------------------------------- files

SETTINGS = ("g", "target", "max_blocks", "m", "alarm")


def write_private(path, text):
    """Create a new file that only its owner can read. Never overwrites."""
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise Refused(f"{path} already exists; it will not be overwritten")
    with os.fdopen(fd, "w") as f:
        os.fchmod(f.fileno(), 0o600)
        f.write(text)
        f.flush()
        os.fsync(f.fileno())


def record_path(key_path):
    return key_path + ".record.json"


def save_record(key_path, record):
    path = record_path(key_path)
    with contextlib.suppress(FileNotFoundError):
        os.unlink(path + ".new")
    write_private(path + ".new", json.dumps(record, indent=1) + "\n")
    os.replace(path + ".new", path)


def new_key(key_path, plan, text=None):
    """Store a key, made here or given as text, with a record of its settings and use."""
    if text is None:
        text = format(secrets.randbits(plan.key_bits), f"0{plan.key_bits}b")
    Converter(plan, Key(text))                      # checks the length and characters
    if os.path.exists(record_path(key_path)):
        raise Refused(f"{record_path(key_path)} already exists; it will not be overwritten")
    write_private(key_path, text + "\n")
    save_record(key_path, dict({s: str(getattr(plan, s)) for s in SETTINGS},
                               n=plan.n, blocks_used=0, stopped=False))


@contextlib.contextmanager
def open_key(key_path):
    """Lock a key file against a second run, and yield (plan, key, record)."""
    try:
        f = open(key_path)
    except FileNotFoundError:
        raise Refused(f"no key at {key_path}; make one with new-key")
    with f:
        if os.fstat(f.fileno()).st_mode & 0o077:
            raise Refused(f"other users can read {key_path}; treat it as exposed and make a new key")
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise Refused("another run is using this key")
        try:
            with open(record_path(key_path)) as r:
                record = json.load(r)
        except FileNotFoundError:
            raise Refused("this key's record of use is missing, so its block limit cannot be kept; make a new key")
        plan = make_plan(record["g"], record["target"], int(record["max_blocks"]),
                         int(record["m"]), record["alarm"])
        if plan.n != record["n"]:
            raise Refused("this key was made for a different block size; make a new key")
        if record["stopped"]:
            raise Refused("a health check failed while this key was in use, which retires it; "
                          "fix the source, then make a new key")
        yield plan, Key(f.read().strip()), record


def convert(key_path, source, sink):
    """Read raw bytes from source, write fair bytes to sink. Returns (blocks, bytes unused)."""
    with open_key(key_path) as (plan, key, record):
        if record["blocks_used"] >= plan.max_blocks:
            raise Refused(f"this key has done its {plan.max_blocks} blocks; make a new key")
        conv, begin = Converter(plan, key, record["blocks_used"]), record["blocks_used"]

        def note(used, stopped=False):
            record.update(blocks_used=used, stopped=stopped)
            save_record(key_path, record)

        raw = source.read(plan.startup_bits // 8)
        if len(raw) < plan.startup_bits // 8:
            raise Refused(f"too little input: the startup check alone needs {plan.startup_bits // 8} bytes")
        try:
            conv.startup(int.from_bytes(raw, "big"))
            while True:
                raw = source.read(plan.n // 8)
                if len(raw) < plan.n // 8:
                    break
                # Count blocks before releasing them, 256 at a time, so that a crash can
                # only waste blocks. The exact count is written back at the end.
                if conv.used >= record["blocks_used"]:
                    note(min(conv.used + 256, plan.max_blocks))
                sink.write(conv.block(int.from_bytes(raw, "big")).to_bytes(plan.m // 8, "big"))
        except BadNoise:
            note(conv.used, stopped=True)
            raise
        finally:
            if conv.state == "running":
                note(conv.used)
            sink.flush()
        return conv.used - begin, len(raw)


# ---------------------------------------------------------------- command line

def about(x):
    """A size for people to read, as a power of two rounded up."""
    if x >= 1:
        return "no useful limit"
    if x.numerator == 1 and not x.denominator & (x.denominator - 1):
        return f"2^-{x.denominator.bit_length() - 1}"
    tenths = math.ceil(10 * (math.log2(x.numerator) - math.log2(x.denominator)) + 1e-6)
    return f"2^{tenths / 10:g}"


def describe(plan):
    return "\n".join([
        f"assumed guessing chance g  {plan.g}   (you chose this; it is not measured)",
        f"total error allowed        {about(plan.target)} over {plan.max_blocks} blocks, {about(plan.d)} per block",
        f"raw bits per block         {plan.n}",
        f"fair bits per block        {plan.m}",
        f"key                        {plan.key_bits} bits",
        f"repetition check           stops at {plan.rct_cutoff} equal bits in a row",
        f"proportion check           stops at {plan.apt_cutoff} of {plan.apt_window} bits equal to the first",
        f"startup check              {plan.startup_bits} bits, thrown away",
        f"false alarms               at most {about(plan.alarm)} per decision,",
        f"                           at most {about(plan.false_alarm_bound())} over the key's life in one run",
    ])


BAD_NOISE_HELP = """\
*** STOPPED: THE NOISE LOOKS WRONG: {error} ***
Nothing was written for that block. {done} earlier blocks of this run were already written.
What to do:
  1. Do not use those earlier blocks. The checks notice trouble late, and miss many kinds.
  2. Distrust output from earlier runs too, back to when you last knew the device was well.
  3. Find the cause. Do not just try again until it passes: that hides the fault.
  4. Make a new key. This one is retired and will be refused."""


def main(argv=None):
    p = argparse.ArgumentParser(description="Turn noisy, related bits into nearly fair bits. Read README.md first.")
    sub = p.add_subparsers(dest="command", required=True)
    for name, text in (("plan", "show the sizes and cutoffs for your settings"),
                       ("new-key", "make a key for your settings")):
        s = sub.add_parser(name, help=text)
        s.add_argument("--g", required=True, help="assumed guessing chance of a raw bit, e.g. 0.9")
        s.add_argument("--target", default="2^-40", help="total error allowed (default 2^-40)")
        s.add_argument("--max-blocks", type=int, default=2 ** 20)
        s.add_argument("--out-bits", type=int, default=256, help="fair bits per block (default 256)")
        s.add_argument("--alarm", default="2^-40", help="false-alarm chance per decision (default 2^-40)")
        if name == "new-key":
            s.add_argument("--key", required=True, help="file to create")
            s.add_argument("--from-file", help="use the 0s and 1s in this file instead of the system generator")
    s = sub.add_parser("run", help="convert raw noise")
    s.add_argument("--key", required=True)
    s.add_argument("--input", default="-", help="raw bytes (default: standard input)")
    s.add_argument("--output", default="-", help="new file to create (default: standard output)")
    a = p.parse_args(argv)
    say = lambda text: print(text, file=sys.stderr)
    counter = None
    try:
        if a.command != "run":
            try:
                plan = make_plan(a.g, a.target, a.max_blocks, a.out_bits, a.alarm)
            except (ValueError, ZeroDivisionError):
                raise Refused("could not read a number; write them like 0.9, 3/4 or 2^-40")
            text = None
            if a.command == "new-key":
                if a.from_file:
                    with open(a.from_file) as f:
                        text = "".join(f.read().split())
                new_key(a.key, plan, text)
                say(f"key stored in {a.key}, readable only by you")
            print(describe(plan))
            return 0
        with contextlib.ExitStack() as files:
            source = sys.stdin.buffer if a.input == "-" else files.enter_context(open(a.input, "rb"))
            if a.output == "-":
                sink = sys.stdout.buffer
            else:
                try:
                    sink = files.enter_context(open(a.output, "xb"))
                except FileExistsError:
                    raise Refused(f"{a.output} already exists; it will not be overwritten")
            counter = Counted(sink)
            blocks, spare = convert(a.key, source, counter)
        if not blocks:
            raise Refused("the input passed the startup check but held no whole block, so there is no output")
        say(f"done: {blocks} blocks; {spare} bytes left over at the end were not used")
        return 0
    except BadNoise as error:
        drop_if_empty(a.output, counter)
        say(BAD_NOISE_HELP.format(error=error, done=counter.writes))
        return EXIT_BAD_NOISE
    except (Refused, OSError) as error:
        if counter:
            drop_if_empty(a.output, counter)
        say(f"refused: {error}")
        return EXIT_REFUSED


def drop_if_empty(path, counter):
    if path != "-" and not counter.writes:
        os.unlink(path)


class Counted:
    """A sink that counts blocks written, for the failure message."""

    def __init__(self, sink):
        self.sink, self.writes, self.flush = sink, 0, sink.flush

    def write(self, data):
        self.sink.write(data)
        self.writes += 1


if __name__ == "__main__":
    sys.exit(main())
