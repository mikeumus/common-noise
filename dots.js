// The dotted field behind the whole page: an abstract map of made-up areas, each with its own shade and size of dot. It is decoration. It shows no real place, node or measurement.
{
  const STEP = 23, ROW = 20, TILE = 480, CELL = 390, still = matchMedia('(prefers-reduced-motion: reduce)'), root = document.documentElement;
  // section colour: the shades its areas can take, then the colour of a pop. Every one keeps the text over it at 4.5:1 or better.
  const TONES = {
    '#ffe6cf': [['#ffd3ab', '#ffcdb4', '#fbd3c2', '#ffd9a4', '#f3cfc6'], '#fffaf2'], '#fff6ec': [['#ffe8d2', '#ffe4d6', '#ffecc9', '#f7e4df'], '#ffd9ac'],
    '#1d0b26': [['#2d1338', '#371838', '#26164a', '#3a1b2f', '#301a45'], '#6b3a63'], '#2d1438': [['#3a1c47', '#43203f', '#352058', '#472536'], '#6a3c62'],
    '#2440ff': [['#1b35ec', '#1a30da', '#1629c2', '#1e38f2', '#1730d0'], '#3752ff'], '#1b2fc4': [['#1728ac', '#2237d2', '#14249c', '#263cd8'], '#4157ea'] };
  const layer = document.createElement('div'); layer.className = 'dots'; layer.setAttribute('aria-hidden', 'true'); document.body.append(layer);
  const mix = (a, b, s) => { let h = Math.imul(a ^ 0x9e3779b9, 0x85ebca6b) ^ Math.imul(b + 0x7f4a7c15 | 0, 0xc2b2ae35) ^ Math.imul(s + 7, 0x27d4eb2f); h = Math.imul(h ^ h >>> 15, 0x2c1b3c6d); h = Math.imul(h ^ h >>> 12, 0x297a2d39); return ((h ^ h >>> 15) >>> 0) / 4294967296 };
  const ease = (a, b, x) => { x = Math.min(1, Math.max(0, (x - a) / (b - a))); return x * x * (3 - 2 * x) };
  // which area a point is in (nearest seed, with a wavy border), and how far inside it
  const area = (x, y) => {
    const wx = x + 46 * Math.sin(y / 97 + 1.3) + 24 * Math.sin(y / 41 + x / 190), wy = y + 42 * Math.sin(x / 113) + 22 * Math.sin(x / 47 - y / 160), cx = Math.floor(wx / CELL), cy = Math.floor(wy / CELL); let a = 1e9, b = 1e9, id = 0, i0, j0;
    for (let j = cy - 1; j < cy + 2; j++) for (let i = cx - 1; i < cx + 2; i++) { const d = Math.hypot(wx - (i + .12 + .76 * mix(i, j, 1)) * CELL, wy - (j + .12 + .76 * mix(i, j, 2)) * CELL); if (d < a) { b = a; a = d; i0 = i; j0 = j } else if (d < b) b = d }
    return { id: i0 + ',' + j0, i: i0, j: j0, in: ease(6, 78, b - a) };
  };
  const hex = c => '#' + c.match(/\d+/g).slice(0, 3).map(n => (+n).toString(16).padStart(2, '0')).join('');
  const parts = () => [...document.body.children].flatMap(e => e.matches('main:not(.page)') ? [...e.children] : [e]);
  let bands = [], words = [], tiles = new Map(), W = 0, H = 0, wait = 0;
  const measure = () => {
    W = root.clientWidth; const under = hex(getComputedStyle(document.body).backgroundColor); bands = [];
    for (const e of parts()) { if (e === layer || e.matches('.hero,script')) continue; const r = e.getBoundingClientRect(), b = getComputedStyle(e).backgroundColor; if (r.height) bands.push({ y: r.top + scrollY, z: r.bottom + scrollY, tone: TONES[/, 0\)$/.test(b) ? under : hex(b)] }) }
    words = [...document.querySelectorAll('p,li,h1,h2,h3,td,.row span')].filter(e => !e.closest('.hero,.card,.note')).map(e => { const r = e.getBoundingClientRect(); return [r.left + scrollX, r.top + scrollY, r.right + scrollX, r.bottom + scrollY] }).filter(r => r[3] > r[1]);
    H = bands.length ? bands[bands.length - 1].z : 0; layer.style.height = H + 'px';
  };
  // dots shrink a little under words, so that they stay easy to read
  const calm = (x, y) => { let d = 40; for (const r of words) if (y > r[1] - 40 && y < r[3] + 40 && x > r[0] - 40 && x < r[2] + 40) d = Math.min(d, Math.hypot(Math.max(r[0] - x, 0, x - r[2]), Math.max(r[1] - y, 0, y - r[3]))); return .6 + .4 * ease(4, 40, d) };
  const dot = (i, j) => {
    const x = (i + (j & 1) / 2) * STEP, y = j * ROW, a = area(x, y), size = [2.6, 3.7, 4.9, 6.1, 7.2][Math.floor(mix(a.i, a.j, 3) * 5)];
    return { x, y, a, r: 1.1 + (size - 1.1) * a.in * (.9 + .2 * mix(i, j, 4)) * calm(x, y) };
  };
  const paint = n => {
    const c = document.createElement('canvas'), d = Math.min(2, devicePixelRatio || 1), top = n * TILE, h = Math.min(TILE, H - top), g = c.getContext('2d'); c.width = Math.round(W * d); c.height = Math.round(h * d); c.style.cssText = `top:${top}px;width:${W}px;height:${h}px`; g.scale(d, d); g.translate(0, -top);
    const list = []; for (let j = Math.floor((top - 10) / ROW); j * ROW < top + h + 10; j++) for (let i = -1; i * STEP < W + STEP; i++) list.push(dot(i, j));
    for (const b of bands) {
      if (b.z <= top || b.y >= top + h || !b.tone) continue; g.save(); g.beginPath(); g.rect(0, b.y, W, b.z - b.y); g.clip();
      for (const q of list) if (q.y > b.y - 9 && q.y < b.z + 9) { g.fillStyle = b.tone[0][Math.floor(mix(q.a.i, q.a.j, 5) * b.tone[0].length)]; g.beginPath(); g.arc(q.x, q.y, q.r, 0, 7); g.fill() }
      g.restore();
    }
    layer.append(c); tiles.set(n, c);
  };
  const near = () => { wait = 0; const a = Math.max(0, Math.floor((scrollY - 500) / TILE)), z = Math.min(Math.ceil(H / TILE) - 1, Math.floor((scrollY + innerHeight + 500) / TILE)); for (const [n, c] of tiles) if (n < a - 1 || n > z + 1) { c.remove(); tiles.delete(n) } for (let n = a; n <= z; n++) if (!tiles.has(n)) paint(n) };
  const again = () => { measure(); for (const c of tiles.values()) c.remove(); tiles.clear(); near() }, soon = () => { wait ||= requestAnimationFrame(near) };
  let later = 0; const redo = () => { clearTimeout(later); later = setTimeout(again, 60) };
  // pops: a few dots near the pointer, in its own area only, and never the same dot twice within 1.5 seconds
  const used = new Map(); let last = 0;
  const pop = (px, py, many) => {
    const x = px + scrollX, y = py + scrollY, b = bands.find(b => y >= b.y && y < b.z), now = performance.now(); if (!b?.tone) return;
    const here = area(x, y).id, pick = []; for (let j = Math.floor((y - 170) / ROW); j * ROW < y + 170; j++) for (let i = Math.floor((x - 170) / STEP); i * STEP < x + 170; i++) {
      const q = dot(i, j), k = i + ',' + j; if (q.a.id === here && q.r > 1.8 && Math.hypot(q.x - x, q.y - y) < 170 && q.y - 11 > b.y && q.y + 11 < b.z && q.x > 11 && q.x < W - 11 && !(now - used.get(k) < 1500)) pick.push([k, q]) }
    for (let n = 0; n < many && pick.length && layer.querySelectorAll('i').length < 30; n++) {
      const [[k, q]] = pick.splice(Math.floor(Math.random() * pick.length), 1), e = document.createElement('i'), r = q.r; used.set(k, now);
      e.dataset.area = here; e.style.cssText = `left:${q.x - r}px;top:${q.y - r}px;width:${2 * r}px;height:${2 * r}px;background:${b.tone[1]}`; layer.append(e);
      e.animate([{ opacity: 0, transform: 'scale(1)' }, { opacity: 1, transform: 'scale(1.28)', offset: .22 }, { opacity: 0, transform: 'scale(1)' }], { duration: 520 + Math.random() * 160, delay: Math.random() * 70, easing: 'ease-out', fill: 'both' }).onfinish = () => e.remove();
    }
    if (used.size > 400) for (const [k, t] of used) if (now - t > 1500) used.delete(k);
  };
  addEventListener('pointermove', e => { if (e.pointerType === 'touch' || still.matches || e.timeStamp - last < 85) return; last = e.timeStamp; pop(e.clientX, e.clientY, 2) }, { passive: true });
  addEventListener('click', e => { if (e.pointerType === 'touch' && !still.matches) pop(e.clientX, e.clientY, 5) }, { passive: true });
  addEventListener('scroll', soon, { passive: true }); addEventListener('resize', redo); matchMedia('(prefers-color-scheme: dark)').addEventListener('change', redo);
  new MutationObserver(redo).observe(root, { attributes: true, attributeFilter: ['data-theme'] }); const ro = new ResizeObserver(redo); for (const e of parts()) if (e !== layer && !e.matches('script')) ro.observe(e); again();
}
