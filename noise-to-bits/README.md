# Noise to random bits

A small program that takes noisy bits, which may be lopsided and may depend on each other,
and squeezes them into fewer bits that are very nearly fair coin flips.

It needs Python 3.8 or later on macOS or Linux, and nothing else.

**[Watch the two-minute film](https://commonnoise.org/noise-to-bits/)** · Licence: MIT

## Try it

```
python3 noise_to_bits.py plan    --g 0.9                       # show the sizes
python3 noise_to_bits.py new-key --g 0.9 --key my.key          # make a key
python3 noise_to_bits.py run --key my.key --input raw.bin --output fair.bin
```

`g` is the one number you must supply: the best chance anyone has of guessing the next raw
bit, even knowing every earlier bit and anything else that reaches the device. A perfect coin
has g = 1/2. With g = 0.9 the program turns 2,608 raw bits into 256 fair ones.

You can also set `--target` (total error, normally 2^-40), `--max-blocks` (normally 1,048,576)
and `--alarm`. The input is packed bytes. The first bit in time is the top bit of the first
byte, and the output is written the same way. If the device gives one bit per byte, pack it first.

Exit code 0 means done, 1 or 2 means refused, and 3 means the noise looked wrong.

**Which device?** [How guessable is this device's noise?](devices/README.md) has a test for Wi-Fi cards and covered cameras. So far, one Mac's Wi-Fi reading and built-in camera both failed. Its microphone wasn't ruled out, and nor were one iPhone's camera and microphone. That is not the same as being safe.

## How it works

Each output bit answers: "among these chosen raw bits, is the number of ones odd or even?"
A secret random key does the choosing, and is moved along one place for each output bit.

If your `g` is right, the key is uniform and nothing leaks back to the device, then all the
output together is within the target of perfectly fair. No test, however clever, can do better
than that against it, even one that is shown the key afterwards.

This is known mathematics, the *leftover hash lemma* (Impagliazzo, Levin and Luby 1989), not a
discovery. The maths was checked by computer in the Lean proof assistant, and [you can check it yourself](proofs/README.md). **This Python program was not.** It was only tested.

## What the health checks catch, and what they miss

Two standard checks, in the style of NIST SP 800-90B, watch the raw bits. One looks for a long
run of equal bits. The other looks for too many of one value. A startup check runs both on some
bits that are then thrown away.

Below, g was assumed to be 3/4 and the noise was made up. Each kind was run 20 times broken
from the start and 20 times breaking part-way (`simulate.py`).

| Made-up noise | Stopped? | Was the output bad? |
| --- | --- | --- |
| Four kinds that keep the promise: lopsided, sticky, drifting, long memory | No false alarms in 80 runs | No |
| Stuck at one value | Always, about 580 bits after it broke | Yes. Up to 1 affected block got out |
| 97% ones | Always, after about 990 bits | Yes. Up to 1 affected block got out |
| Sticky: repeats 97% of the time | Always, after about 970 bits | Yes. Up to 1 affected block got out |
| Slow drift from 75% to 100% ones | Always, but up to 74 blocks late | The promise was already gone. This drift was stopped before real harm |
| g slightly wrong: 77% ones | **Never** | Slightly weaker: the promise falls from 2^-40 to 2^-23 |
| Alternates 97% of the time | **Never** | **Yes**, badly |
| 0101 0101 … | **Never** | **Yes**, no randomness at all |
| A 7-bit pattern, repeated | **Never** | **Yes**, no randomness at all |
| A signal someone else also receives, plus 3% of its own noise | **Never** | **Yes**, for anyone who has the signal |
| A signal injected by an attacker | **Never** | **Yes**, for the attacker |
| A device that can see the key | **Never** | **Yes** |
| A seeded computer generator posing as noise | **Never** | **Yes**, for anyone who can find the seed |

Why the misses cannot simply be fixed:

- **The checks only see ones and zeros, not where they came from.** A shared signal, an injected
  signal and a seeded generator can look exactly like good noise. No check of the bits can tell.
- **They only know two kinds of trouble.** Patterns pass if they have no long runs and a fair
  mix. More checks would catch these patterns, and others would still get through.
- **They leave room for good noise.** With g = 3/4, steady lopsidedness usually has to reach
  about 84% before anything happens. A value of `g` that is a bit too low goes unnoticed.
- **The output will not warn you.** Hashing makes bad noise look good. In our runs the output of the
  "97% alternating" noise, which is badly broken, had a normal share of ones.

So passing the checks is not evidence that `g` is right.

**False alarms.** Each decision wrongly stops good noise at most once in 2^40. Over a key's whole
life that adds up to at most about 1 in 1,200 for g = 3/4, and 1 in 400 for g = 0.9. `plan` shows it.

**If it stops**, nothing is written for the bad block, but earlier blocks are already out. Do not use
them, because the checks notice late. Look for the cause; do not just retry until it passes.
The key is retired, and you make a new one.

## The limits

- **`g` is assumed, not measured.** The program will never work out `g` from your file, on
  purpose. Such a number would look like proof and would not be: the table shows why. It also keeps
  this tool out of the business of analysing recordings. Take `g` from how the device works, and round it up.
- **The key must be uniform.** By default it comes from the operating system's generator, which you are
  then trusting. `--from-file` takes a file of 0s and 1s, for instance from coin flips.
- **The key must never influence the device, and neither may the published output**, since it
  depends on the key. Keep the key private and let nothing feed back.
- **Stop for outside reasons only.** Decide in advance how much to record. Do not choose by looking at the bits.
- **One key, one block limit.** The program counts blocks in `my.key.record.json` and refuses to go
  past the limit. Do not copy, edit or restore either file: that defeats the count.
- **Only tried on made-up noise**, never on a real device.
- **Not for passwords, encryption or cryptographic keys** without review by an expert.

## One step that is not in Lean

The proved theorem says that `k` blocks are within `k × d` of fair if `2^m × g^n ≤ (2d)²`. It has no
health checks in it. A stop depends on the raw noise, so it gives a little away about blocks already
released. The program allows for that by asking for more: `(3k + 2) × 2^m × g^n ≤ (2d)²`, where
`3k + 2` is the number of ways a key's life can end. That costs about 22 more bits of unpredictability per
block, out of about 396.

The reason, on paper: fix how the run ends, and the usual proof bounds the error of one block for
that ending by `½ √(2^m g^n P)`, where `P` is the chance of that ending. Added over all `L` endings, this is at
most `½ √(L 2^m g^n)`. Swapping blocks for fair ones, last to first, then works as before. "Fair" here means
fair bits up to the same stopping point. The tests check this exactly for small sizes. It has not been
proved in Lean.

## Tests

```
python3 -m unittest test_noise_to_bits     # 31 tests, about a second
python3 -m unittest test_mutations         # breaks the program 29 ways; every break must be noticed
python3 simulate.py                        # the table above, about 20 seconds
```
