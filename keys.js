// SPDX-License-Identifier: MIT
// The sum from the noise-to-bits film, drawn live. The key slides along by one each time, and an odd number of picked ones gives a one. The bits are made up in the browser and mean nothing.
{
  const can = document.getElementById('keys'), g = can.getContext('2d'), still = matchMedia('(prefers-reduced-motion: reduce)'), W = 960, H = 540, N = 12, M = 6;
  const INK = '#1d0b26', HOT = '#d92b1f', COB = '#2440ff', BG = '#ffe6cf', X0 = 196, S = 62, YN = 126, YK = 208, YO = 432, STEP = 1.25, START = 1, HOLD = 2.4, LAST = START + M * STEP + HOLD;
  const sm = (t, a, d) => { const x = Math.max(0, Math.min(1, (t - a) / d)); return x * x * (3 - 2 * x) }, coin = () => +(Math.random() < .5);
  const disc = (x, y, r, c) => { g.fillStyle = c; g.beginPath(); g.arc(x, y, Math.max(0, r), 0, 7); g.fill() }, ring = (x, y, r, c, w) => { g.strokeStyle = c; g.lineWidth = w; g.beginPath(); g.arc(x, y, Math.max(0, r), 0, 7); g.stroke() };
  const line = (p, c, w) => { g.strokeStyle = c; g.lineWidth = w; g.lineCap = g.lineJoin = 'round'; g.beginPath(); for (const q of p) g.lineTo(...q); g.stroke() };
  const bit = (b, x, y, r) => { if (b) disc(x, y, r, COB); else { disc(x, y, r - 1, '#fff6ec'); ring(x, y, r - 1.5, INK, 3) } }, word = (s, y) => { g.fillStyle = INK; g.font = '700 28px "Schibsted Grotesk",system-ui,sans-serif'; g.textBaseline = 'middle'; g.fillText(s, 44, y + 1) };
  let noise, key, t = 0, last = 0, raf = 0, seen = false;
  const outs = () => Array.from({ length: M }, (_, q) => noise.reduce((s, b, j) => s + (b & key[q + j]), 0) % 2).reduce((a, b) => a + b);
  const deal = () => { do { noise = Array.from({ length: N }, coin); key = Array.from({ length: N + M - 1 }, coin) } while (outs() < 2 || outs() > 4 || Array.from({ length: M }, (_, i) => key.slice(i, i + N).reduce((a, b) => a + b)).some(n => n < 3)); t = 0 };      // a picture, not data: it deals again until there are three ticks each time and a mix of outputs
  const draw = () => {
    const w = can.clientWidth, h = can.clientHeight, d = Math.min(2, devicePixelRatio || 1), k = Math.max(w / W, h / H); if (!w) return;
    if (can.width !== Math.round(w * d) || can.height !== Math.round(h * d)) { can.width = Math.round(w * d); can.height = Math.round(h * d) }
    g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.fillStyle = BG; g.fillRect(0, 0, can.width, can.height); g.setTransform(d * k, 0, 0, d * k, d * (w - W * k) / 2, d * (h - H * k) / 2);
    word('Noise', YN); word('Key', YK); word('Output', YO);
    const show = Math.min(1, (LAST - t) / .5), i = Math.max(0, Math.min(M - 1, Math.floor((t - START) / STEP))), u = t - START - i * STEP; let off = 0; for (let q = 1; q < M; q++) off += sm(t, START + q * STEP, .35);
    const at = j => X0 + j * S, slot = q => X0 + 26 + q * 122;
    noise.forEach((b, j) => { g.globalAlpha = show * sm(t, j * .04, .3); bit(b, at(j), YN, 19) });
    g.save(); g.beginPath(); g.rect(X0 - 28, YK - 30, S * (N - 1) + 56, 60); g.clip();
    key.forEach((b, j) => { const x = at(j - off); if (x < X0 - S || x > at(N)) return; g.globalAlpha = show * sm(t, .3 + Math.min(j, N) * .03, .3); g.fillStyle = b ? INK : '#1d0b2618'; g.beginPath(); g.roundRect(x - 20, YK - 20, 40, 40, 10); g.fill(); if (b) line([[x - 8, YK + 1], [x - 2, YK + 7], [x + 9, YK - 7]], BG, 5) }); g.restore();
    for (let q = 0; q < M; q++) { g.globalAlpha = show; ring(slot(q), YO, 23, '#1d0b2633', 3) }
    const calm = i ? .38 : 0, on = sm(u, calm, .25) * (i < M - 1 ? 1 - sm(u, STEP - .12, .12) : 1), fan = sm(u, calm + .12, .4);
    if (t > START) noise.forEach((b, j) => { if (!key[i + j]) return; const x = at(j); g.globalAlpha = show * on; ring(x, YN, 26, HOT, 4); line([[x, YN + 28], [x, YK - 23]], HOT, 3.5); if (fan > 0) line([[x, YK + 24], [x + (slot(i) - x) * fan, YK + 24 + (YO - 26 - YK - 24) * fan]], COB, 3) });
    for (let q = 0; q <= i; q++) { const r = q < i ? 1 : sm(u, calm + .5, .22); if (t > START && r > 0) { g.globalAlpha = show; bit(noise.reduce((s, b, j) => s + (b & key[q + j]), 0) % 2, slot(q), YO, 23 * r) } }
    g.globalAlpha = 1;
  };
  const step = ms => { raf = 0; const dt = (ms - last) / 1000; if (dt > .03) { last = ms; if (!document.documentElement.classList.contains('film-open')) { t += Math.min(.1, dt); if (t >= LAST) deal(); draw() } } go() };
  const go = () => { if (seen && !still.matches) raf ||= requestAnimationFrame(step) }, rest = () => { if (still.matches) { t = LAST - 1; draw() } else go() };
  deal(); if (still.matches) t = LAST - 1; draw(); can.hidden = false; document.fonts?.ready.then(draw); new ResizeObserver(draw).observe(can); still.addEventListener('change', rest);
  new IntersectionObserver(e => { seen = e.at(-1).isIntersecting; go() }).observe(can);
}
