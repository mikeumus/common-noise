// The same seven numbers as the table on the evidence page.
const rows = [['The project’s own', 421, 5.82], ['Earthquakes, then English Wikipedia', 446, -1.71], ['Market events', 529, -.09], ['Online news tone', 562, -.31],
  ['US TV “breaking news”', 554, -.59], ['UK power surges', 585, .01], ['Worldwide Wikipedia surges', 378, -.52]];
document.querySelector('#chart').innerHTML = rows.map(([n, w, v], i) => `<div class="row"><span>${n}<small>${w} windows</small></span><div class="t"><i style="left:${30 + Math.min(0, v) * 10}%;width:${Math.abs(v) * 10}%;background:var(--${i ? 'cob' : 'hot'});border-radius:${v < 0 ? '4px 0 0 4px' : '0 4px 4px 0'}"></i></div><b>${v < 0 ? '−' : '+'}${Math.abs(v).toFixed(2)}</b></div>`).join('');
