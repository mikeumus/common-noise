// The logo beside the name, gently alive: each dot's shade drifts a little, at its own slow pace. The still version is media/mark.svg, drawn from the same formula, and stays if this can't run.
{
  const C = ['.........', '...###...', '..#####..', '.##...##.', '.##......', '.##...##.', '..#####..', '...###...', '.........'], H = (x, y, k) => { const v = Math.sin(x * 127.1 + y * 311.7 + k * 74.7) * 43758.5453; return v - Math.floor(v) }, dots = [];
  for (let y = 1; y < 10; y++) for (let x = 1; x < 10; x++) {                            // one ring of dots around the letter
    if (Math.min(x, 10 - x) + Math.min(y, 10 - y) < 4) continue;                         // eight sides
    dots.push({ x: (x - .5) / 9, y: (y - .5) / 9, r: (3.8 + .3 * H(x, y, 3)) * 11 / 900, c: C[y - 1]?.[x - 1] === '#', o: C[y - 1]?.[x - 1] === '#' ? .4 + H(x, y, 31) * .14 : .25 + H(x, y, 32) * .15, p: H(x, y, 41) * 6.283, w: 6.283 / (5 + 6 * H(x, y, 42)) });
  }
  const SMALL = .17;      // small dots blur together, so beside the name the letter needs a little more ink to look like the large logo
  const still = matchMedia('(prefers-reduced-motion: reduce)'), SWING = .045;               // at most 4.5 points of shade either way, over 5 to 11 seconds
  for (const at of document.querySelectorAll('nav:not(.top) b, .top a:first-child, .logo')) {
    const can = document.createElement('canvas'), g = can.getContext('2d'); if (!g) continue;
    can.className = 'mark'; can.style.cssText = 'width:50px;height:50px;flex:none'; can.setAttribute('aria-hidden', 'true'); at.prepend(can); at.classList.add('live'); at.style.cssText = 'display:inline-flex;align-items:center;gap:10px'; let seen = false, timer = 0;
    const draw = () => {
      const s = Math.round(can.clientWidth * Math.min(3, Math.max(2, devicePixelRatio || 1))), t = performance.now() / 1000; if (can.width !== s) can.width = can.height = s; g.clearRect(0, 0, s, s); g.fillStyle = getComputedStyle(at).color;
      for (const d of dots) { g.globalAlpha = d.o + (d.c ? SMALL : 0) + (still.matches ? 0 : SWING * Math.sin(d.p + d.w * t)); g.beginPath(); g.arc(d.x * s, d.y * s, d.r * s, 0, 7); g.fill() }
    };
    const go = () => { clearInterval(timer); draw(); if (seen && !still.matches && !document.hidden) timer = setInterval(draw, 100) };      // ten pictures a second, only while it's on screen
    new IntersectionObserver(e => { seen = e[0].isIntersecting; go() }).observe(can); document.addEventListener('visibilitychange', go); still.addEventListener('change', go); matchMedia('(prefers-color-scheme: dark)').addEventListener('change', go); go();
  }
}
