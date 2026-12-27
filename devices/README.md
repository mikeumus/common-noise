# Which devices can join?

A node needs one thing, and can use a second:

1. **Random counts.** Real electrical or quantum noise inside the device, from a generator that a program can read directly. Software-made streams (`/dev/urandom`, `Math.random`, most "random" functions) don't qualify.
2. **Radio noise.** A noise-floor reading in dBm. Useful, but it can't replace the counts.

Many chips tidy up their noise before any program can see it. We accept those generators, but we record which one was used, so studies can compare or leave out a kind. We don't accept a TPM or a virtual machine's generator. The program refuses both.

Every device gets one of these labels:

| Label | Meaning |
|---|---|
| **Works now** | The program supports it, and we ran it on a real one |
| **Should work** | The program supports it, but nobody has run it on a real one yet |
| **Could work** | The hardware has what's needed, but someone has to write the support |
| **Noise only** | It can give radio noise but not counts |
| **No** | It can't, or it hides the source behind a formula or another system |
| **Unknown** | We found no document that settles it |

Each file here covers one group: [phones](phones.md), [computers and everyday devices](everyday.md), [small boards](boards.md), [random generators and security keys](generators.md), [radios](radios.md).

Every claim links to a source. "Not confirmed" means we couldn't find one. Corrections are welcome.
