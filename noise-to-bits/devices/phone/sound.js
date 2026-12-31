// SPDX-License-Identifier: MIT
// Runs beside the sound. Keeps one odd-or-even bit from about 1,000 samples a second, and drops the sound itself.
registerProcessor("odd-or-even", class extends AudioWorkletProcessor {
  constructor() { super(); this.every = Math.floor(sampleRate / 1000); this.at = 0; this.bits = []; this.zero = 0; }
  process(inputs) {
    const x = inputs[0][0];
    if (x) for (const v of x) {
      if (this.at++ % this.every) continue;
      this.bits.push(Math.round(v * 32768) & 1); this.zero += v === 0;       // the last digit of a 16-bit sample
      if (this.bits.length === 20) { this.port.postMessage([this.bits, this.zero]); this.bits = []; this.zero = 0; }
    }
    return true;                                                             // the output is left silent
  }
});
