<!-- Made from https://commonnoise.org/noise-to-bits/ by make_md.py -->

# From noise to fair bits

Real noise is rarely fair. It can lean towards ones, and one bit can hint at the next. Here’s how to turn it into bits that are very nearly fair coin flips.

Prefer to read? Here’s the same thing in words.

## The old trick, and where it breaks

If a coin leans but its flips don’t affect each other, take the flips in pairs. Throw away the pairs that match, and keep the first flip of the rest. One then zero is exactly as likely as zero then one, so what’s left is fair. John von Neumann described this trick in 1951.

Noise with habits breaks it. If one bit affects the next, the two orders may not be equally likely.

## What we do instead
1. Take a block of noise, and a secret key made of random bits.
2. Use the key to pick out about half of the block.
3. Count the ones it picked. Odd gives a one, and even gives a zero.
4. Slide the key along by one and ask again, until you have enough bits.

Every answer blends about half of the block, and that’s what washes out the leaning and the habits.

## How much noise it takes

That depends on one number: the best chance anyone has of guessing the next bit, even if they know every bit before it. If it’s 90%, the program turns 2,608 noisy bits into 256 fair ones.

If that number is right, and the key is random and never reaches the device, even the cleverest test could beat a blind guess by less than one part in a trillion. That covers everything one key is ever used for.

## What’s proved, and what isn’t
- **The main maths is proved.** It’s decades old, and is known as the leftover hash lemma. A computer checked our proof of it, and [you can check it too](https://github.com/mikeumus/common-noise/blob/main/noise-to-bits/proofs/README.md).
- **One extra step is only argued on paper.** It covers stopping early when the noise goes wrong.
- **The program is tested, not proved.** It has only been tried on made-up noise, never on a real device.

## The catch

The program can’t measure the guessing number. You have to know it, from how your device works. Feed it a hidden repeating pattern and the output still looks random, but it isn’t. The [full guide](https://github.com/mikeumus/common-noise/blob/main/noise-to-bits/README.md) lists what its health checks catch and what they miss.

**Don’t use it for passwords, encryption or cryptographic keys** unless an expert has reviewed it. And please don’t run it on Common Noise’s recorded counts: they stay sealed until 1 May 2027.

## Try it

It’s one Python file with nothing to install, for Mac or Linux. You can [read it first](https://github.com/mikeumus/common-noise/blob/main/noise-to-bits/noise_to_bits.py).
1. Download it and see the sizes.

```
mkdir -p ~/noise-to-bits && cd ~/noise-to-bits
curl -fLO https://commonnoise.org/noise-to-bits/noise_to_bits.py
python3 noise_to_bits.py plan --g 0.9
```

2. Make some uneven practice noise. Here, about four in five bits are ones.

```
python3 -c "import random; open('raw.bin','wb').write(bytes(sum((random.random()<.8)<<i for i in range(8)) for _ in range(20000)))"
```

3. Make a key, then turn the noise into fair bits.

```
python3 noise_to_bits.py new-key --g 0.9 --key my.key
python3 noise_to_bits.py run --key my.key --input raw.bin --output fair.bin
```

The practice noise comes from an ordinary computer formula, so what comes out is only for practice too.

The film’s narrator is a computer voice, Kokoro. An AI agent, Claude, helped make the film, the proof and the program.
