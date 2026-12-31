// SPDX-License-Identifier: MIT
// Pictures that play a film. A triangle made of dots gathers over a picture when it's pointed at, and always shows on a touch screen. Pressing it opens the film in a large player.
{
  const NS = 'http://www.w3.org/2000/svg', GAP = 7.2, SIDE = 12, still = matchMedia('(prefers-reduced-motion: reduce)'), root = document.documentElement;
  const make = (tag, at, up) => { const e = document.createElementNS(NS, tag); for (const k in at) e.setAttribute(k, at[k]); up.append(e); return e };
  let box = null, from = null, timer = 0;
  const close = () => { clearTimeout(timer); if (box?.open) box.close() };
  const build = () => {
    box = document.createElement('dialog'); box.className = 'player'; box.setAttribute('aria-label', 'Film');
    const b = document.createElement('button'); b.type = 'button'; b.className = 'player-close'; b.textContent = 'Close film'; b.onclick = close;
    box.append(b); document.body.append(box);
    box.addEventListener('click', e => { if (e.target === box) close() });
    box.addEventListener('close', () => { clearTimeout(timer); const v = box.querySelector('video'); if (v) { v.pause(); v.removeAttribute('src'); v.load(); v.remove() } root.classList.remove('film-open'); from?.focus({ preventScroll: true }) });
  };
  const open = b => {
    if (!box) build();
    const f = b.dataset.film, v = document.createElement('video'), t = document.createElement('track');
    Object.assign(v, { controls: true, playsInline: true, src: f + '.mp4' }); v.setAttribute('aria-label', b.dataset.name);
    Object.assign(t, { kind: 'captions', label: 'English', srclang: 'en', src: f + '.vtt', default: true }); v.append(t); box.prepend(v);
    v.addEventListener('ended', () => { timer = setTimeout(close, 800) }); document.getElementById('vid')?.pause();
    from = b; root.classList.add('film-open'); box.showModal(); v.focus({ preventScroll: true });
    v.play().catch(e => { if (e.name === 'NotAllowedError') { v.muted = true; v.play().catch(() => {}) } });      // called straight from the press, so sound is normally allowed
  };
  for (const b of document.querySelectorAll('button[data-film]')) {
    const s = make('svg', { viewBox: '-50 -50 100 100', 'aria-hidden': 'true' }, b), dusk = make('g', { class: 'dusk' }, s), dots = make('g', { class: 'mark' }, s);
    for (let c = 0; c < SIDE; c++) for (let j = 0; j < SIDE - c; j++) {
      const p = { cx: ((c - (SIDE - 1) / 3) * GAP * .866).toFixed(2), cy: ((j - (SIDE - 1 - c) / 2) * GAP).toFixed(2) }, a = Math.random() * 6.283, r = 30 + Math.random() * 70;
      make('circle', { ...p, r: 5.6 }, dusk); const d = make('circle', { ...p, r: 2.6 }, dots);
      d.style.setProperty('--x', (Math.cos(a) * r).toFixed(1) + 'px'); d.style.setProperty('--y', (Math.sin(a) * r).toFixed(1) + 'px'); d.style.transitionDelay = (Math.random() * .22).toFixed(2) + 's';
    }
    b.onclick = () => open(b); b.hidden = false;
  }
  // the moving map: it only loads and plays while it's on screen
  for (const v of document.querySelectorAll('video.loop')) {
    let seen = false; const set = () => { if (seen && !still.matches && !root.classList.contains('film-open')) v.play().catch(() => {}); else v.pause() };
    v.muted = true; v.addEventListener('playing', () => v.classList.add('on'));
    new IntersectionObserver(e => { seen = e.at(-1).isIntersecting; set() }, { rootMargin: '100px' }).observe(v);
    new MutationObserver(set).observe(root, { attributeFilter: ['class'] }); still.addEventListener('change', () => { if (still.matches) v.classList.remove('on'); set() });
  }
}
