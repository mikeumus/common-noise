// The noise field: one dot per radio reading. A dot sits at its minute's time,
// and its height is how noisy the radio channel was, in dBm (higher = noisier).
// Louder-than-usual minutes are bigger and warmer. A radar sweep crosses the
// field: dots light up as it approaches, peak as it passes, then fade.
// It is real data, drawn as a picture: nothing here is simulated.
//
// Radio noise only, on purpose. Never draw or average the random counts
// ("ones") here: studies/shared-days promises that we won't look at them early.
(() => {
  const DATA = "https://raw.githubusercontent.com/mikeumus/common-noise-data/main/";
  const NODES = [
    { id: "cn-7ee14923", name: "Flipper Zero" },
    { id: "cn-995f4926", name: "Flipper Zero card" }
  ];
  const WINDOW_MS = 6 * 3600 * 1000;   // show the last six hours
  const LOW = -107, HIGH = -96;        // dBm at the bottom and top of the field
  const SWEEP_S = 26;                  // seconds for the sweep to cross the field
  const canvas = document.getElementById("field-canvas");
  const note = document.getElementById("field-note");
  if (!canvas) return;
  const g = canvas.getContext("2d");
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  const dark = matchMedia("(prefers-color-scheme: dark)");

  // Each lane keeps its own minutes: {t, dbm}
  const lanes = NODES.map(() => []);

  let usual = -103.5;                  // the middle reading of the window, set on load

  async function load() {
    const now = Date.now(), from = now - WINDOW_MS;
    try {
      await Promise.all(NODES.map(async (n, li) => {
        // Ask for the hour files that can cover the window.
        const hours = new Set();
        for (let t = from; t <= now + 3600 * 1000; t += 3600 * 1000) {
          const d = new Date(t);
          hours.add(`${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, "0")}-${String(d.getUTCDate()).padStart(2, "0")}/${String(d.getUTCHours()).padStart(2, "0")}`);
        }
        const files = [...hours].map(h => fetch(DATA + `nodes/${n.id}/${h}.jsonl`).then(r => r.ok ? r.text() : "").catch(() => ""));
        const text = (await Promise.all(files)).join("");
        const got = [];
        for (const line of text.split("\n")) {
          if (!line.trim()) continue;
          try {
            const r = JSON.parse(line);
            const dbm = r.radio && r.radio.noise_dbm;
            if (r.minute * 1000 < from || typeof dbm !== "number") continue;   // no radio reading in this minute
            got.push({ t: r.minute * 1000, dbm });
          } catch (e) { /* a partial line is not fatal */ }
        }
        got.sort((a, b) => a.t - b.t);
        lanes[li] = got.filter(x => x.t >= from);
      }));
      const all = lanes.flat().map(p => p.dbm).sort((a, b) => a - b);
      if (all.length) usual = all[all.length >> 1];
      const total = lanes.reduce((a, l) => a + l.length, 0);
      note.textContent = total
        ? `${total} radio readings in the last six hours · higher = noisier · dashed line = the middle reading, ${String(usual).replace("-", "−")} dBm`
        : "No radio readings in the last six hours yet.";
    } catch (e) {
      note.textContent = "The field couldn’t load just now.";
    }
  }

  // colour by how much louder than usual the minute was: calm ink, then hot
  function tint(stray, alpha) {
    const t = Math.min(1, Math.max(0, stray / 12));
    const [from, to] = dark.matches ? [[255, 238, 221], [255, 150, 90]] : [[29, 11, 38], [217, 43, 31]];
    const [r, gg, b] = from.map((v, i) => Math.round(v + t * (to[i] - v)));
    return `rgba(${r},${gg},${b},${alpha})`;
  }

  // The radar glow: how lit a dot is by the sweep, given how far the sweep
  // is from the dot in pixels. Rises over the last ~150px, peaks at the
  // line, then fades away over ~240px behind it.
  function glow(dx) {
    if (dx > 0) return Math.max(0, 1 - dx / 150);        // ahead of the line: rising
    const d = -dx;
    return Math.max(0, 1 - d / 240) * 0.9;               // behind the line: fading
  }

  function draw(now) {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h) return;
    const d = Math.min(2, devicePixelRatio || 1);
    if (canvas.width !== Math.round(w * d) || canvas.height !== Math.round(h * d)) {
      canvas.width = Math.round(w * d); canvas.height = Math.round(h * d);
    }
    g.setTransform(d, 0, 0, d, 0, 0);
    g.clearRect(0, 0, w, h);

    const padT = 18, padB = 26, plotH = h - padT - padB;
    const yOf = v => padT + plotH * (1 - (Math.min(HIGH, Math.max(LOW, v)) - LOW) / (HIGH - LOW));
    const xOf = t => w * (t - (now - WINDOW_MS)) / WINDOW_MS;

    // the middle reading
    g.strokeStyle = dark.matches ? "rgba(255,238,221,.22)" : "rgba(29,11,38,.22)";
    g.setLineDash([2, 5]); g.lineWidth = 1;
    g.beginPath(); g.moveTo(0, yOf(usual)); g.lineTo(w, yOf(usual)); g.stroke();
    g.setLineDash([]);

    // the sweep position: where the radar line is right now
    const t = now / 1000;
    const sx = still.matches ? -9999 : w * ((t / SWEEP_S) % 1);

    // dots
    lanes.forEach((lane, li) => {
      for (const p of lane) {
        const x = xOf(p.t);
        if (x < -8 || x > w + 8) continue;
        const stray = Math.max(0, p.dbm - usual) * 2.5;   // only louder than usual counts
        const y = yOf(p.dbm);   // never moved: bobbing would look like a signal
        const r = 2.1 + Math.min(3.4, stray * 0.22) + (still.matches ? 0 : Math.sin(t * 1.4 + p.t / 9000 + li * 2.1) * 0.5);
        const gl = glow(x - sx);   // how lit this dot is by the sweep

        // halo: a soft glow that swells as the sweep nears and fades behind it
        if (gl > 0.02) {
          const halo = g.createRadialGradient(x, y, 0, x, y, r * (2.2 + 3.4 * gl));
          const hc = dark.matches ? "255,214,140" : "217,43,31";
          halo.addColorStop(0, `rgba(${hc},${0.34 * gl})`);
          halo.addColorStop(1, `rgba(${hc},0)`);
          g.fillStyle = halo;
          g.beginPath(); g.arc(x, y, r * (2.2 + 3.4 * gl), 0, 7); g.fill();
        }
        // the dot itself: brighter and a little larger when lit
        g.fillStyle = tint(stray, Math.min(1, 0.5 + Math.min(0.45, stray * 0.03) + gl * 0.4));
        g.beginPath(); g.arc(x, y, Math.max(1.2, r * (1 + gl * 0.35)), 0, 7); g.fill();
      }
    });

    // the sweep line itself: a bright edge with a soft trail behind it
    if (!still.matches && sx > -1000) {
      const trail = g.createLinearGradient(sx - 90, 0, sx, 0);
      trail.addColorStop(0, "rgba(0,0,0,0)");
      trail.addColorStop(1, dark.matches ? "rgba(255,214,140,.10)" : "rgba(217,43,31,.07)");
      g.fillStyle = trail; g.fillRect(sx - 90, 0, 90, h);
      g.fillStyle = dark.matches ? "rgba(255,238,221,.55)" : "rgba(29,11,38,.45)";
      g.fillRect(sx - 0.75, 0, 1.5, h);
    }

    // time ticks every hour
    g.fillStyle = dark.matches ? "rgba(255,238,221,.5)" : "rgba(29,11,38,.5)";
    g.font = "11px 'Martian Mono',ui-monospace,monospace";
    const firstHour = Math.ceil((now - WINDOW_MS) / 3600000) * 3600000;
    for (let t2 = firstHour; t2 <= now; t2 += 3600000) {
      const x = xOf(t2);
      if (x < 20 || x > w - 20) continue;
      g.fillRect(x, h - padB + 6, 1, 5);
      g.fillText(new Date(t2).toISOString().slice(11, 16), x - 12, h - 6);
    }
  }

  function frame() { draw(Date.now()); requestAnimationFrame(frame); }

  load();
  setInterval(load, 300000);
  if (still.matches) { draw(Date.now()); setInterval(() => draw(Date.now()), 5000); }
  else requestAnimationFrame(frame);
  dark.addEventListener?.("change", () => draw(Date.now()));
  addEventListener("resize", () => draw(Date.now()));
})();