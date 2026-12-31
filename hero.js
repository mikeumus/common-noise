// The moving parts of the hero picture: specks around the antenna and the rooftop nodes, bars on the small screen, and a signal now and then from the far nodes. All of it is decoration, not data.
{
  const box = document.querySelector('.hero'), img = box.querySelector('img'), can = document.createElement('canvas'), g = can.getContext('2d'), play = document.getElementById('hero-play');
  const W = 2000, H = 1416, R = Math.random, still = matchMedia('(prefers-reduced-motion: reduce)');
  const tip = [.6492, .5611], mid = [.6514, .6466], far = [[.0872, .7576], [.637, .7677], [.7035, .7395], [.8299, .7026]], screen = [[.589, .8181], [.6541, .8236], [.6559, .8935], [.59, .8847]];   // from film.py --clean
  const HOVER = 140, aim = { x: 0, y: 0, target: 0, hover: 0, near: 0 }, touch = matchMedia('(hover: none)');
  // The play triangle is made of specks: rows of a triangular grid, pointing right, in page pixels from its centre.
  const GAP = 7.2, SIDE = 12, mark = [];
  for (let c = 0; c < SIDE; c++) for (let j = 0; j < SIDE - c; j++) mark.push([(c - (SIDE - 1) / 3) * GAP * .866, (j - (SIDE - 1 - c) / 2) * GAP]);
  // The play triangle balances on the tip of the antenna, using the same crop as the picture. If words or buttons are in the way, it slides down the antenna until it's clear of them.
  const placePlay = () => {
    if (!play) return;
    const w = box.clientWidth, h = box.clientHeight, k = Math.max(w / W, h / H), br = box.getBoundingClientRect(), half = 44, gap = 6,
      p = (getComputedStyle(img).objectPosition || "50% 50%").split(/\s+/).map(v => parseFloat(v) / 100),
      at = q => [(w - W * k) * (isNaN(p[0]) ? .5 : p[0]) + q[0] * W * k, (h - H * k) * (isNaN(p[1]) ? .5 : p[1]) + q[1] * H * k],
      top = at(tip), cloud = at(mid), rest = 33 + 7 * k,
      busy = [...box.querySelectorAll('nav,h1,.lead,.btns a')].map(e => { const r = document.createRange(); r.selectNodeContents(e); const q = (e.matches('a') ? e : r).getBoundingClientRect(); return [q.left - br.left, q.right - br.left, q.top - br.top, q.bottom - br.top] }),
      hit = (x, y) => busy.some(b => x - half < b[1] + gap && x + half > b[0] - gap && y - half < b[3] + gap && y + half > b[2] - gap);
    let y = top[1] - rest, x = top[0]; const slope = (cloud[0] - top[0]) / (cloud[1] - top[1]);
    while (hit(x, y) && y < h - half) { y += 4; x = top[0] + Math.max(0, y - top[1]) * slope }
    aim.x = Math.max(half, Math.min(w - half, x)); aim.y = Math.max(half, Math.min(h - half, y)); aim.cloud = cloud;
    play.style.left = aim.x + "px"; play.style.top = aim.y + "px";
  };
  can.setAttribute('aria-hidden', 'true'); img.after(can);
  const shades = ['#fffaf0', '#fff4e3', '#ffeed6', '#fffdf9', '#ffe9d3'];      // one warm white, in five close shades
  const homes = [{ x: mid[0], y: mid[1], far: 285, k: 1, n: 120 }, ...far.map(([x, y], i) => { const k = [.36, .3, .32, .44][i]; return { x, y: y + .004, far: 150 * k, k, n: 20 } })];      // the radio, then a small cluster for each rooftop node
  const born = (s, now) => { const o = s.home; const a = R() * 6.283, r = R() ** .6; return Object.assign(s, { x: o.x * W + Math.cos(a) * r * o.far, y: o.y * H + Math.sin(a) * r * o.far, vx: (R() - .5) * 26 * o.k, vy: ((R() - .5) * 26 - 7) * o.k, r: (2.6 + R() * 2.6) * Math.max(o.k, .55), c: shades[Math.floor(R() * shades.length)], t: now, life: 1.6 + R() * 3.2 }) };
  const specks = homes.flatMap(home => Array.from({ length: home.n }, () => { const s = born({ home }, 0); s.t = -R() * s.life; return s })),
    gather = specks.slice(0, mark.length).map((s, i) => Object.assign(s, { to: mark[i], lag: R(), sway: R() * 6.283 })), bars = Array.from({ length: 12 }, () => ({ v: 1 + R() * 6, to: 1 + R() * 6 }));
  let now = 0, last = 0, beat = 0, calls = [], next = 1.2, seen = true, off = still.matches, raf = 0;

  const draw = () => {
    const w = box.clientWidth, h = box.clientHeight, d = Math.min(devicePixelRatio || 1, 2), k = Math.max(w / W, h / H),
      p = (getComputedStyle(img).objectPosition || "50% 50%").split(/\s+/).map(v => parseFloat(v) / 100),
      ox = (w - W * k) * (isNaN(p[0]) ? .5 : p[0]), oy = (h - H * k) * (isNaN(p[1]) ? .5 : p[1]);
    if (can.width !== Math.round(w * d) || can.height !== Math.round(h * d)) { can.width = Math.round(w * d); can.height = Math.round(h * d) }
    g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, can.width, can.height); g.setTransform(d * k, 0, 0, d * k, d * ox, d * oy);      // the same crop as object-fit: cover
    const mapAt = (u, v) => { const [a, b, c, e] = screen, m = i => (a[i] * (1 - u) + b[i] * u) * (1 - v) + (e[i] * (1 - u) + c[i] * u) * v; return [m(0) * W, m(1) * H] };
    g.globalAlpha = 1; g.fillStyle = '#fffaf0';
    bars.forEach((b, i) => { for (let j = 0; j < Math.round(b.v); j++) { const u = .035 + i * .079, v = .9 - j * .115; g.beginPath(); for (const q of [mapAt(u, v), mapAt(u + .058, v), mapAt(u + .058, v - .082), mapAt(u, v - .082)]) g.lineTo(...q); g.fill() } });
    for (const c of calls) for (let n = 0; n < 9; n++) {
      const u = c.u - n * .022; if (u < 0 || u > 1) continue;
      const a = far[c.i], x = a[0] + (tip[0] - a[0]) * u, y = a[1] + (tip[1] - a[1]) * u - 4 * (.03 + Math.abs(tip[0] - a[0]) * .22) * u * (1 - u);
      g.globalAlpha = (1 - n / 9) * .9; g.fillStyle = '#2440ff'; g.beginPath(); g.arc(x * W, y * H, 6.5 - n * .5, 0, 7); g.fill();
    }
    const sx = (aim.x - ox) / k, sy = (aim.y - oy) / k, hv = aim.hover, big = (1 + aim.near * .1) / k;
    const place = s => {      // where a speck is now, how big, how clear, and how far it has joined the triangle
      const u = Math.max(0, Math.min(1, (now - s.t) / s.life)); let x = s.x + s.vx * u * s.life, y = s.y + s.vy * u * s.life, r = s.r, a = Math.min(1, u * 5, (1 - u) * 4), e = 0;
      if (s.to && hv > 0) {      // each speck sets off at its own moment, so the triangle condenses out of the noise
        const q = Math.max(0, Math.min(1, hv * 1.6 - s.lag * .6)), sw = .7 / k; e = q * q * (3 - 2 * q);
        x += (sx + s.to[0] * big + Math.sin(now * 2.1 + s.sway) * sw - x) * e; y += (sy + s.to[1] * big + Math.cos(now * 1.7 + s.sway) * sw - y) * e;
        r += (2.6 * big - r) * e; a += (1 - a) * e;
      }
      return [x, y, r, a, e];
    };
    if (hv > 0) {      // a thin dusk that hugs the gathered specks, so pale specks read on a pale sky
      g.save(); g.globalAlpha = 1; g.fillStyle = 'rgba(29,11,38,' + (.3 * hv).toFixed(3) + ')'; g.shadowColor = 'rgba(29,11,38,' + (.55 * hv).toFixed(3) + ')'; g.shadowBlur = 12 * d; g.beginPath();
      for (const s of gather) { const [x, y, , , e] = place(s); if (e > .6) { const r = 5.6 * big * (e - .6) / .4; g.moveTo(x + r, y); g.arc(x, y, r, 0, 7); } }
      g.fill(); g.restore();
    }
    for (const s of specks) {
      const [x, y, r, a] = place(s);
      if (a <= 0) continue;
      g.globalAlpha = a; g.fillStyle = s.c;
      g.beginPath(); g.arc(x, y, r, 0, 7); g.fill();
    }
    g.globalAlpha = 1;
  };
  const step = ms => {
    raf = requestAnimationFrame(step); if (ms - last < 30) return;                      // about 30 pictures a second is plenty
    const dt = Math.min(.1, (ms - last) / 1000); last = ms; now += dt; beat += dt;
    aim.hover = Math.max(0, Math.min(1, aim.hover + (aim.target ? dt / .75 : -dt / .9)));
    aim.near += ((play?.matches(':hover') ? 1 : 0) - aim.near) * Math.min(1, dt * 10);
    if (beat > .32) { beat = 0; for (const b of bars) if (R() < .6) b.to = 1 + R() * 6.4 }
    for (const b of bars) b.v += (b.to - b.v) * Math.min(1, dt * 7);
    for (const s of specks) if (now - s.t > s.life) born(s, now);
    if (now > next) { calls.push({ i: Math.floor(R() * far.length), u: 0 }); next = now + 1.6 + R() * 2.6 }
    for (const c of calls) c.u += dt * .55; calls = calls.filter(c => c.u < 1.2); draw();
  };
  const go = () => { cancelAnimationFrame(raf); raf = 0; if (!off && seen && !document.hidden) { last = performance.now(); raf = requestAnimationFrame(step) } else draw(); };
  still.addEventListener('change', () => { off = still.matches; go() }); document.addEventListener('visibilitychange', go);
  new IntersectionObserver(e => { seen = e[0].isIntersecting; go() }).observe(box); new ResizeObserver(() => { draw(); placePlay() }).observe(box);
  addEventListener("resize", placePlay); if (document.fonts?.ready) document.fonts.ready.then(placePlay); setTimeout(placePlay, 400);
  // The triangle forms when the pointer is over the main radio's noise cloud or the tip of its antenna, when the button has keyboard focus, and always on a touch screen.
  let over = false;
  const offer = () => {
    aim.target = over || touch.matches || play?.matches(':focus-visible') ? 1 : 0; box.classList.toggle('play-ready', !!aim.target);
    if (off) { aim.hover = aim.target; draw(); }
  };
  play?.addEventListener('focus', offer); play?.addEventListener('blur', offer); touch.addEventListener('change', offer);
  box.addEventListener('pointermove', e => {
    if (e.pointerType === 'touch') return;
    const r = box.getBoundingClientRect(), on = [[aim.x, aim.y], aim.cloud].some(q => q && Math.hypot(e.clientX - r.left - q[0], e.clientY - r.top - q[1]) <= HOVER);
    if (on !== over) { over = on; offer(); }
  }, { passive: true });
  box.addEventListener('pointerleave', () => { over = false; offer(); });
  placePlay(); offer(); go();
}
