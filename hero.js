// The moving parts of the hero picture: specks around the antenna, bars on the small screen, and a signal now and then from the far nodes. All of it is decoration, not data.
{
  const box = document.querySelector('.hero'), img = box.querySelector('img'), can = document.createElement('canvas'), g = can.getContext('2d');
  const W = 2000, H = 1416, R = Math.random, still = matchMedia('(prefers-reduced-motion: reduce)');
  const tip = [.6492, .5611], mid = [.6514, .6466], far = [[.0872, .7576], [.637, .7677], [.7035, .7395], [.8299, .7026]], screen = [[.589, .8181], [.6541, .8236], [.6559, .8935], [.59, .8847]];   // from film.py --clean
  can.setAttribute('aria-hidden', 'true'); img.after(can);
  const born = (s, now) => { const a = R() * 6.283, r = R() ** .6; return Object.assign(s, { x: mid[0] * W + Math.cos(a) * r * 285, y: mid[1] * H + Math.sin(a) * r * 285, vx: (R() - .5) * 26, vy: (R() - .5) * 26 - 7, r: 2.6 + R() * 2.6, t: now, life: 1.6 + R() * 3.2 }) };
  const specks = Array.from({ length: 120 }, () => { const s = born({}, 0); s.t = -R() * s.life; return s }), bars = Array.from({ length: 12 }, () => ({ v: 1 + R() * 6, to: 1 + R() * 6 }));
  let now = 0, last = 0, beat = 0, calls = [], next = 1.2, seen = true, off = still.matches, raf = 0;

  const draw = () => {
    const w = box.clientWidth, h = box.clientHeight, d = Math.min(devicePixelRatio || 1, 2), k = Math.max(w / W, h / H), px = parseFloat(getComputedStyle(img).objectPosition) / 100;
    if (can.width !== Math.round(w * d) || can.height !== Math.round(h * d)) { can.width = Math.round(w * d); can.height = Math.round(h * d) }
    g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, can.width, can.height); g.setTransform(d * k, 0, 0, d * k, d * (w - W * k) * px, d * (h - H * k));      // the same crop as object-fit: cover
    const at = (u, v) => { const [a, b, c, e] = screen, m = i => (a[i] * (1 - u) + b[i] * u) * (1 - v) + (e[i] * (1 - u) + c[i] * u) * v; return [m(0) * W, m(1) * H] };
    g.fillStyle = '#fffaf0';
    bars.forEach((b, i) => { for (let j = 0; j < Math.round(b.v); j++) { const u = .035 + i * .079, v = .9 - j * .115; g.beginPath(); for (const q of [at(u, v), at(u + .058, v), at(u + .058, v - .082), at(u, v - .082)]) g.lineTo(...q); g.fill() } });
    for (const c of calls) for (let n = 0; n < 9; n++) {
      const u = c.u - n * .022; if (u < 0 || u > 1) continue;
      const a = far[c.i], x = a[0] + (tip[0] - a[0]) * u, y = a[1] + (tip[1] - a[1]) * u - 4 * (.03 + Math.abs(tip[0] - a[0]) * .22) * u * (1 - u);
      g.globalAlpha = (1 - n / 9) * .9; g.fillStyle = '#2440ff'; g.beginPath(); g.arc(x * W, y * H, 6.5 - n * .5, 0, 7); g.fill();
    }
    g.fillStyle = '#fffaf0';
    for (const s of specks) { const u = (now - s.t) / s.life; if (u < 0 || u > 1) continue; g.globalAlpha = Math.min(1, u * 5, (1 - u) * 4); g.beginPath(); g.arc(s.x + s.vx * u * s.life, s.y + s.vy * u * s.life, s.r, 0, 7); g.fill() }
    g.globalAlpha = 1;
  };
  const step = ms => {
    raf = requestAnimationFrame(step); if (ms - last < 30) return;                      // about 30 pictures a second is plenty
    const dt = Math.min(.1, (ms - last) / 1000); last = ms; now += dt; beat += dt;
    if (beat > .32) { beat = 0; for (const b of bars) if (R() < .6) b.to = 1 + R() * 6.4 }
    for (const b of bars) b.v += (b.to - b.v) * Math.min(1, dt * 7);
    for (const s of specks) if (now - s.t > s.life) born(s, now);
    if (now > next) { calls.push({ i: Math.floor(R() * far.length), u: 0 }); next = now + 1.6 + R() * 2.6 }
    for (const c of calls) c.u += dt * .55; calls = calls.filter(c => c.u < 1.2); draw();
  };
  const go = () => { cancelAnimationFrame(raf); raf = 0; if (!off && seen && !document.hidden) { last = performance.now(); raf = requestAnimationFrame(step) } else draw(); };
  still.addEventListener('change', () => { off = still.matches; go() }); document.addEventListener('visibilitychange', go);
  new IntersectionObserver(e => { seen = e[0].isIntersecting; go() }).observe(box); new ResizeObserver(draw).observe(box); go();
}
