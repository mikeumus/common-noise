# The proofs behind noise to fair bits

These files prove the main maths of [the noise-to-bits program](../README.md) in [Lean](https://lean-lang.org), a program that checks every step of a proof. You don't have to trust us, or follow the proofs, to know that they hold. You do need to check that the statements say what you think they say. They are listed below.

None of this maths is new. We wrote it out so that a computer could check it. An AI agent, Claude, helped write the proofs, and Grok wrote part of the first file.

## Check them yourself

[Install Lean](https://lean-lang.org/install/), then run this in this folder. The first run downloads the right Lean version. After that it takes a few seconds.

```sh
lake build                  # checks every proof
lake env lean Audit.lean    # shows what the main ones rest on
```

The second command should list nothing beyond Lean's three standard axioms: `propext`, `Classical.choice` and `Quot.sound`. A gap would show up as `sorryAx`. Nothing else is needed, not even Mathlib.

## What is proved

| In the film | Theorem | In words |
|---|---|---|
| The old pairs trick is fair | `extractor_stream` in [ExtractorStream.lean](LeanExperiments/ExtractorStream.lean) | If the flips are independent and all lean the same way, every output of a given length is equally likely |
| It breaks when flips affect each other | `vonNeumann_fails_on_related_bits` in [Hashing.lean](LeanExperiments/Hashing.lean) | An example with related bits where the trick's output is unfair |
| A secret key fixes that | `related_bits_hash` in [Hashing.lean](LeanExperiments/Hashing.lean) | If no bit can be guessed with chance above `g`, then `n` bits hash to `m` bits within `d` of fair, where `(2d)² ≤ 2^m × g^n` |
| Sliding the key along | `related_bits_short_key` in [ShortKey.lean](LeanExperiments/ShortKey.lean) | The same promise, with a key of only `n + m − 1` bits |
| Using one key again and again | `related_bits_key_reuse` in [KeyReuse.lean](LeanExperiments/KeyReuse.lean) | `k` blocks with one key are together within `k × d` of fair |

"Within `d` of fair" covers every possible test, including one that is shown the key afterwards.

The other files are groundwork: [NoiseRng.lean](LeanExperiments/NoiseRng.lean), [Variance.lean](LeanExperiments/Variance.lean), [ManyEggs.lean](LeanExperiments/ManyEggs.lean) and [Extractor.lean](LeanExperiments/Extractor.lean). They also prove the average and spread of a count of 200 fair bits.

## What is not proved

- **That any real device meets the promise.** The guessing chance `g` is an assumption, and so is a uniform key that never reaches the device.
- **The Python program.** It follows `windowHash`, but it was tested, not proved.
- **Stopping early.** The program stops when its health checks fail, and that gives a little away. It allows for this by using more noise. The reason is [argued on paper](../README.md#one-step-that-is-not-in-lean), not in Lean.
- **Anything about recorded data.** These are statements about ideal bits.

## A second check

Three small Python scripts test the same statements by brute force on tiny made-up sources, without using Lean. Each takes a few seconds.

```sh
python3 check_hashing.py
python3 check_short_key.py
python3 check_key_reuse.py
```

## Sources

- The pairs trick: John von Neumann, 1951.
- The leftover hash lemma: Impagliazzo, Levin and Luby, 1989.
- The short sliding key: Mansour, Nisan and Tiwari, 1990; Krawczyk, 1994.

Licence: MIT.
