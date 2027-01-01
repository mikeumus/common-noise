# How guessable is this device's noise?

[Noise to random bits](../README.md) needs one number from you: `g`, the best chance anyone has of guessing the device's next raw bit. This test looks for reasons to say a device is *worse* than hoped. It can rule a device out. **It can never prove one safe**, because someone may know a better way to guess.

## The rules, written before each device's first recording

**What is recorded.** A short, separate recording made only for this test. It never uses the network's records or their counts.

| Device | Raw bits |
|---|---|
| Wi-Fi card | Is the noise reading, a whole number of dBm, odd or even? Read twice a second for 30 minutes, listening only |
| Covered camera | Is the brightness odd or even, at 192 spots far apart, in every picture? Two minutes at 30 pictures a second. A computer's camera, or a phone's used as one |
| Microphone input (added 31 December 2026, after the first two results and before any recording) | Is the last digit of a 24-bit sample odd or even? 1,000 samples a second, evenly spaced, for two minutes in a quiet room |

**How it is guessed.** [`guess.py`](guess.py) goes through the bits in order and guesses each one before seeing it. It learns only from earlier bits. It has these guessers:

- the commonest bit so far, for the whole device and for each spot
- what usually followed the last 1 to 12 bits from the same spot
- the same spot 1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 16, 20, 25, 30 or 60 pictures ago
- the spots just before and above it in the same picture, with and without its own last bit
- how the rest of the picture has changed since the last one

**How it is judged.** Take the best guesser's score over the second half of the recording, then add a margin for luck (the Wilson upper limit at 99.9%, shared between all guessers).

- **Over 0.90: not suitable** with our normal settings.
- **0.90 or less: not ruled out.** We would then use at least 0.90, never the lower number we measured.
- **Too few bits** (margin over 0.05): no verdict.
- A camera that isn't covered, or gives pure black, gets no verdict. Nor does a microphone if more than half its samples are exactly zero, which means it is muted or not allowed.

Whatever happens, the result is written here, including "it doesn't work".

## Two devices at once

*Added 31 December 2026, before any recording of this kind.*

[Our proof about mixing](../proofs/README.md#mixing-two-devices) says a bad second device can't weaken a good one. It needs one promise: the good device's next bit is hard to guess, even for someone who has seen the earlier bits of **both**. Testing each device alone can't show a problem with that. This test looks for one.

- **Recording.** [`record_both.py`](record_both.py) runs a covered camera and a microphone together for two minutes, with the same bits as above.
- **Guessing.** Each device is guessed by all the guessers above, plus new ones that also see the other device: its latest bits, how much it just changed, and whether an even or odd number of its bits were ones. We can match the two in time only to about one picture. So the new guessers see the picture (or sound) just before, during and just after. That is more than a real guesser gets.
- **Verdict.** The same limits, for each device, with everything on the other one in view.
- **Mixing.** If at least one device is "not ruled out", its bits and the other's are hashed together in time order, the way the proof says. Only the good device's bits are counted, at 0.90 each. The result is thrown away. We report how many fair bits it would make, and that is a test of the machinery, **not evidence that the bits are good**.
- If neither device survives, nothing is mixed.

## On a phone

*Added 31 December 2026, before any recording on a phone.*

[The phone test page](https://commonnoise.org/noise-to-bits/devices/phone/) records a covered rear camera and the microphone together for two minutes. It uploads nothing. The person saves one file, and `guess.py` judges it by the rules for two devices, with these differences:

- **Microphone.** The last digit of a **16-bit** sample, not a 24-bit one. A phone may rescale the sound before a page gets it, and that arithmetic could make up the finer digits. About 1,000 samples a second. We ask the phone to turn off its clean-up of the sound, and the file says whether it agreed.
- **Camera.** The green value at the same 192 spots, because a page gets colours, not the camera's own brightness.
- **Timing.** A page can be late to see a picture, or miss it. So the guessers see the other device up to 5 pictures before and after, not 1.
- **A pure black camera** gets no verdict, and the microphone is still judged, alone.

## Results

| Date | Device | Best guesser was right | Verdict |
|---|---|---|---|
| 31 December 2026 | Wi-Fi card in one MacBook Pro (Apple M4 Pro), 3,600 readings in 30 minutes | 100% | **Not suitable.** Every reading was the same number, −97 dBm |
| 31 December 2026 | Covered built-in camera in the same MacBook Pro, 3,600 pictures in two minutes | 99.8% | **Not suitable.** Each spot nearly always stayed as it was in the picture before |
| 31 December 2026 | Camera and microphone of the same MacBook Pro together, two minutes: the camera | 99.96% | **Not suitable**, again |
| 31 December 2026 | The same recording: the microphone, 120,000 bits, with the camera in view | 50.3%, or 51.1% with the margin | **Not ruled out.** The room was quiet, but not silent. Seeing the camera didn't help |
| 1 January 2027 | Covered rear camera of one iPhone 12 Pro, through the phone test page, 3,596 pictures in two minutes, with the microphone in view | 60.7%, or 61.1% with the margin | **Not ruled out.** The best guess was each spot's commonest bit, so at least some spots lean towards odd or even |
| 1 January 2027 | The same recording: the phone's microphone, 120,000 bits, with the camera in view | 50.4%, or 51.3% with the margin | **Not ruled out.** Seeing the camera helped no more than luck would |

**The mix.** The microphone and the failed camera were hashed together. Counting only the microphone's bits, at 0.90 each, they filled 52 blocks, enough for 13,312 output bits. Those were thrown away. The machinery worked. That says nothing about how good the bits were.

**The phone.** Neither part was ruled out, so if we used either one we would count each bit at 0.90 or more, never at the lower numbers in the table. That is one recording on one phone, and it doesn't make the phone safe to use:

- A web page gets pictures and sound the phone has already processed. We can't tell real electrical noise from grain the phone adds itself. This test can't see the difference.
- We asked Safari to turn off its clean-up of the sound. It confirmed that for echo. It didn't say either way for noise reduction or automatic volume.
- The mix, counting only the microphone, filled 52 blocks, as the Mac's did. It was thrown away.

**What the microphone result doesn't say.** These are the last digits of samples the Mac may already have processed. We don't know how much comes from the circuit, how much from sound in the room, and how much from the processing. This was one recording on one computer. Don't use it for anything that matters.

The Mac results are from one computer in one place. For Wi-Fi, they say the reading macOS gives is useless as a source of random bits here. They don't say the air is silent: the signal strength, read the same way just afterwards, did change.

For the camera, a likely reason is that the Mac smooths dark pictures before any program sees them. We haven't checked that. Another camera, or one that gives untouched pictures, may do better.

A first try at the camera test stopped and kept nothing. We think the recorder's check for light was too strict, and changed it before this recording. The rules above did not change.

## What it can't see

- **Someone else hearing the same noise.** This matters most for Wi-Fi, because nearby devices share it.
- **A device that makes up its own grain,** as some cameras do. That can look perfect here and still be predictable to someone who knows the recipe.
- **Sound that others can hear.** For a microphone, the test sees only the last digits. It can't say how much of them comes from the room and how much from the circuit. A pass would need a second test for that.
- **Other days.** Heat, updates and settings change a device's noise.
