// SPDX-License-Identifier: MIT
// Common Noise phone node (experimental). Counts random bits from the electrical noise in a COVERED camera's picture.
//
// Every UTC second it takes the first 10 fresh frames that arrive, as 5 separate pairs. For each pair:
//   1. Subtract one frame from the other, pixel by pixel. A fixed pattern (hot pixels, dirt, lens shading) is the same in both, so it cancels.
//   2. RAW BIT = is the difference in brightness odd? Read at sites 4 pixels apart, so neighbours don't share colour data.
//      A site stuck at full black or full white in both frames is left out.
//   3. Each of 40 OUTPUT BITS = XOR (parity) of 96 or more raw bits that aren't stuck, from sites at least 25 pixels apart, spread over the picture.
//      Each output bit uses an even number of sites in every row, so a whole-number step in a row's or frame's brightness cancels.
// 5 pairs x 40 bits = 200 bits a second, and the ones are counted.
//
// WHAT THE XOR CAN HIDE. XOR is whitening. If only a few raw bits in a hundred are random, the parity still looks like a perfect coin.
// It looks just as fair when the changes come from something predictable, such as a flickering lamp on a still picture. So a fair-looking
// count says nothing about the source. That's why the checks in judge() run on the raw differences, before any XOR, and a second that
// fails one is null. Nothing else is mixed in: no hash, and no Math.random or crypto random numbers.
//
// WHAT THE CHECKS CAN'T SEE. A phone's own noise reduction runs before we get the picture. If a phone made up grain in software, or a
// browser changed the pixels in a way selfTest() misses, the checks could pass. They catch faults; they don't prove where noise is from.

export const PAIRS = 5, BITS = 40, STEP = 4, SKEW = 17, TILES = 8;
export const LIMITS = {
  sites: 96,      // raw bits in each output bit, at least, not counting sites stuck at black or white
  odd: 0.05,      // share of raw bits that are 1, at least, among sites that aren't stuck. If independent, parity of 96 is then off by at most 0.5 * 0.9^96 = 0.00002
  light: 48,      // brightness (0 to 255) of the brightest of 64 tiles, at most
  oneway: 0.35,   // 0 = changes up and down balance in every tile, 1 = each tile only brightens or only dims. Drift and flicker sit near 1
  side: 0.2,      // correlation of the change at one site with the next site. Smoothed noise is high
  again: 0.2,     // correlation of the change in one pair with the next pair. Flicker on a fixed pattern is high
};
const MEMORY = 20000;                       // fingerprints of recent frames, about 11 minutes: a replayed picture is not new noise
const GENESIS = "0".repeat(64);

// ---------------------------------------------------------------- SHA-256, written out so a line can be saved at once while the page is closing
const K = [], H0 = [];
for (let n = 2; K.length < 64; n++) {
  let prime = true;
  for (let i = 2; i * i <= n; i++) if (n % i === 0) { prime = false; break; }
  if (!prime) continue;
  const frac = x => ((x - Math.floor(x)) * 2 ** 32) | 0;
  if (H0.length < 8) H0.push(frac(Math.sqrt(n)));
  K.push(frac(Math.cbrt(n)));
}
export function sha256(text) {
  const m = new TextEncoder().encode(text), len = ((m.length + 72) >> 6) << 6, b = new Uint8Array(len), v = new DataView(b.buffer);
  b.set(m); b[m.length] = 128; v.setUint32(len - 8, Math.floor(m.length / 2 ** 29)); v.setUint32(len - 4, (m.length << 3) >>> 0);
  const h = H0.slice(), w = new Int32Array(64), r = (x, n) => (x >>> n) | (x << (32 - n));
  for (let o = 0; o < len; o += 64) {
    for (let i = 0; i < 64; i++) {
      if (i < 16) { w[i] = v.getInt32(o + i * 4); continue; }
      const p = w[i - 15], q = w[i - 2];
      w[i] = w[i - 16] + (r(p, 7) ^ r(p, 18) ^ (p >>> 3)) + w[i - 7] + (r(q, 17) ^ r(q, 19) ^ (q >>> 10));
    }
    let [a, c, d, e, f, g, i, j] = h;
    for (let t = 0; t < 64; t++) {
      const x = (j + (r(f, 6) ^ r(f, 11) ^ r(f, 25)) + ((f & g) ^ (~f & i)) + K[t] + w[t]) | 0;
      const y = ((r(a, 2) ^ r(a, 13) ^ r(a, 22)) + ((a & c) ^ (a & d) ^ (c & d))) | 0;
      j = i; i = g; g = f; f = (e + x) | 0; e = d; d = c; c = a; a = (x + y) | 0;
    }
    [a, c, d, e, f, g, i, j].forEach((x, n) => { h[n] = (h[n] + x) | 0; });
  }
  return h.map(x => (x >>> 0).toString(16).padStart(8, "0")).join("");
}

// ---------------------------------------------------------------- records, the same as common_noise.py
export function control(node, second) {     // ones in the first 25 bytes of the hash
  let n = 0;
  for (const c of sha256(`common-noise/control/1|${node}|${second}`).slice(0, 50)) for (let x = parseInt(c, 16); x; x >>= 1) n += x & 1;
  return n;
}
export function dump(x) {                   // json.dumps(x, sort_keys=True, separators=(",", ":")) for the plain values used here
  if (Array.isArray(x)) return "[" + x.map(dump).join(",") + "]";
  if (x && typeof x === "object") return "{" + Object.keys(x).sort().map(k => JSON.stringify(k) + ":" + dump(x[k])).join(",") + "}";
  return JSON.stringify(x);
}

// ---------------------------------------------------------------- camera noise
export class Sampler {
  constructor(w, h) {
    this.w = w; this.h = h;
    this.cols = Math.floor(w / STEP / (2 * BITS)) * 2 * BITS;   // a multiple of 80 gives each bit an even number of sites in a row
    this.rows = Math.floor(h / STEP);
    this.sites = this.cols * this.rows;
    this.seen = new Set();
    this.reset();
  }
  reset() { this.first = null; this.last = null; this.replay = false; this.fresh = 0; this.repeats = 0; this.pairs = 0; this.bits = []; this.light = 0; this.odd = 0; this.changed = 0; this.oneway = 0; this.used = 0; this.live = Infinity; this.sq = 0; this.sideSum = 0; this.again = 0; this.oddBoth = 0; }
  get full() { return this.pairs === PAIRS; }

  frame(rgba) {                             // RGBA bytes of one picture. Only brightness is used; phones store colour more coarsely
    const { w, h } = this, g = new Uint8Array(w * h), tile = new Float64Array(TILES * TILES);
    let a = 0x811c9dc5, b = 0x9747b28c;
    for (let y = 0, i = 0; y < h; y++) {
      const ty = Math.floor(y * TILES / h) * TILES;
      for (let x = 0; x < w; x++, i++) {
        const v = g[i] = (54 * rgba[i * 4] + 183 * rgba[i * 4 + 1] + 19 * rgba[i * 4 + 2] + 128) >> 8;
        a = Math.imul(a ^ v, 16777619); b = Math.imul(b ^ v, 0x5bd1e995); b ^= b >>> 15;
        tile[ty + Math.floor(x * TILES / w)] += v;
      }
    }
    this.light = Math.max(this.light, Math.max(...tile) / (w * h / TILES / TILES));
    const print = (a >>> 0) * 2 ** 21 + (b >>> 11);
    const held = print === this.before;     // the camera sent the same picture twice in a row: skip it
    this.before = print;
    if (this.seen.has(print)) { this.repeats++; if (!held) this.replay = true; return; }   // an older picture came back. Noise never does that
    this.seen.add(print);
    if (this.seen.size > MEMORY) this.seen.delete(this.seen.values().next().value);
    this.fresh++;
    if (this.first) { this.pair(this.first, g); this.first = null; } else this.first = g;   // pairs never share a frame
  }

  pair(p, q) {
    const { w, h, cols, rows } = this, tile = new Float64Array(TILES * TILES), d = new Int16Array(this.sites), out = new Uint8Array(BITS), live = new Uint32Array(BITS);
    let abs = 0, changed = 0;
    for (let y = 0, i = 0; y < h; y++) {
      const ty = Math.floor(y * TILES / h) * TILES;
      for (let x = 0; x < w; x++, i++) {
        const v = q[i] - p[i];
        if (v) { changed++; abs += Math.abs(v); tile[ty + Math.floor(x * TILES / w)] += v; }
      }
    }
    for (let y = 0, s = 0; y < rows; y++) for (let x = 0; x < cols; x++, s++) {
      const i = (y * STEP + 1) * w + x * STEP + 1, v = d[s] = q[i] - p[i], odd = v & 1, o = (x + SKEW * y) % BITS;
      if (v || (q[i] !== 0 && q[i] !== 255)) { live[o]++; this.used++; }   // stuck sites add nothing to the parity
      this.odd += odd; this.sq += v * v; out[o] ^= odd;
      if (x) { this.sideSum += v * d[s - 1]; this.oddBoth += odd & d[s - 1]; }
      if (y) this.sideSum += v * d[s - cols];
    }
    this.live = Math.min(this.live, ...live);
    if (abs) this.oneway = Math.max(this.oneway, tile.reduce((n, x) => n + Math.abs(x), 0) / abs);
    if (this.last) {
      let xy = 0, xx = 0, yy = 0;
      for (let s = 0; s < d.length; s++) { xy += d[s] * this.last[s]; xx += d[s] * d[s]; yy += this.last[s] * this.last[s]; }
      if (xx && yy) this.again = Math.max(this.again, Math.abs(xy) / Math.sqrt(xx * yy));
    }
    this.last = d; this.changed += changed / (w * h); this.pairs++; this.bits.push(...out);
  }

  judge() {                                 // -> {why, bits, raw}. why is null when the second counts
    const n = this.sites * this.pairs, L = LIMITS, round = x => Math.round(x * 1000) / 1000;
    const { cols, rows, pairs } = this, links = pairs * ((cols - 1) * rows + cols * (rows - 1));
    const odd = this.used ? this.odd / this.used : 0, side = this.sq ? Math.abs(this.sideSum / links) / (this.sq / n) : 0;
    const both = n ? this.oddBoth / (pairs * (cols - 1) * rows) : 0, all = n ? this.odd / n : 0, spread = all * (1 - all);
    const raw = { light: round(this.light), repeats: this.repeats, changed: round(pairs ? this.changed / pairs : 0), stuck: round(n ? 1 - this.used / n : 0), odd: round(odd),
      odd_corr: round(spread ? (both - all * all) / spread : 0), oneway: round(this.oneway), side: round(side), again: round(this.again) };
    const why = !this.fresh && !this.repeats ? "no_picture"
      : this.sites / BITS < L.sites ? "small"
      : this.light > L.light ? "light"
      : this.replay ? "repeats"
      : !this.full ? (this.repeats ? "repeats" : "slow")
      : this.live < L.sites ? "stuck"
      : Math.min(odd, 1 - all) < L.odd ? "quiet"
      : this.oneway > L.oneway || this.again > L.again ? "flicker"
      : side > L.side ? "smooth" : null;
    return { why, raw, bits: why ? null : this.bits.slice() };
  }
}

const SAY = {
  no_picture: "No picture is arriving from the camera.",
  small: "This camera’s picture is too small to use.",
  light: "Too much light is getting in. Cover the camera completely.",
  repeats: "Too dark or too processed: this phone’s camera gives no usable noise. The same picture keeps repeating.",
  slow: "The camera is sending fewer than 10 new pictures a second, so there isn’t enough to count.",
  quiet: "Too dark or too processed: this phone’s camera gives no usable noise. Almost nothing changes between pictures.",
  stuck: "Too dark or too processed: this phone’s camera gives no usable noise. Most of the picture is stuck at pure black or white.",
  flicker: "The light is changing. Cover the camera more tightly and keep the phone still.",
  smooth: "Too processed: this phone smooths the noise away, so there is no usable noise.",
};

if (typeof document !== "undefined") page();

function page() {
  const $ = id => document.getElementById(id), video = $("cam"), dots = $("dots");
  for (let i = 0; i < 200; i++) dots.append(document.createElement("i"));
  let db, node, app = "unknown", prev = GENESIS, seq = 0, kept = 0, empty = 0;      // app: which version of this file wrote the line
  let on = false, stream = null, sampler = null, canvas = null, sec = null, settled = false, minute = null, rec = null, wake = null, unlock = null, turn = 0;

  // ---- storage: one row a line, keyed by line number. add() refuses a number that is taken, so two tabs can't fork the chain
  const done = r => new Promise((ok, no) => { r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error); });
  // Safari can close the connection while the page is in the background, so every task opens a new one, and write() tries again
  async function open() {
    try { db?.close(); } catch {}
    const r = indexedDB.open("common-noise-phone", 1);
    r.onupgradeneeded = () => { r.result.createObjectStore("lines", { keyPath: "seq" }); r.result.createObjectStore("meta"); };
    db = await done(r);
    db.onversionchange = () => db.close();
  }
  const store = (name, mode = "readonly") => db.transaction(name, mode).objectStore(name);
  // A page that is closing may not get to finish a database write, so its last line is also put here, and picked up next time
  const spare = { key: "common-noise-phone-last", put(x) { try { localStorage.setItem(this.key, dump(x)); } catch {} }, get() { try { return JSON.parse(localStorage.getItem(this.key)); } catch { return null; } }, drop() { try { localStorage.removeItem(this.key); } catch {} } };
  async function load(alone) {
    await open();                           // carry on from the last saved line. alone: we hold the lock, so the spare line may be added
    const c = await done(store("lines").openCursor(null, "prev"));
    prev = c ? sha256(c.value.line) : GENESIS; seq = c ? c.value.seq : 0;
    if (alone) {
      const x = spare.get();
      if (x && x.seq === seq + 1 && JSON.parse(x.line).prev === prev) { await done(store("lines", "readwrite").add(x)); prev = sha256(x.line); seq = x.seq; }
      spare.drop();
    }
    const all = await done(store("lines").getAll());
    kept = all.length; empty = all.filter(x => x.empty).length;
    node = await done(store("meta").get("node"));
    tally();
  }
  function save(r, closing) {
    const line = dump(r), none = r.ones.every(x => x === null), x = { seq: r.seq, line, empty: none };
    if (closing) spare.put(x);
    prev = sha256(line); seq = r.seq; kept++; empty += none; tally();
    write(x);
  }
  async function write(x, again) {
    try {
      const t = db.transaction("lines", "readwrite", { durability: "strict" });
      t.objectStore("lines").add(x);
      await new Promise((ok, no) => { t.oncomplete = ok; t.onabort = () => no(t.error || new Error("closed")); });
      if (spare.get()?.seq === x.seq) spare.drop();
    } catch (e) {
      if (!again && !["ConstraintError", "QuotaExceededError"].includes(e.name)) {
        spare.put(x);                       // safe there until the second try works
        try { await open(); return await write(x, true); } catch {}
      }
      rec = null; stop("Couldn’t save the last minute, so recording stopped. The phone may be out of space, or another tab may be recording."); load().catch(() => {});
    }
  }

  // ---- seconds and minutes
  function begin(m) { minute = m; rec = { ones: Array(60).fill(null), why: {}, raws: [] }; }
  function flush(partial) {
    if (!rec) return;
    const r = rec, m = minute; rec = null; minute = null;
    if (partial && r.ones.every(x => x === null)) return;
    const mid = k => { const v = r.raws.map(x => x[k]).sort((a, b) => a - b); return v.length ? v[v.length >> 1] : null; };
    save({ v: 1, node, seq: seq + 1, prev, minute: m, source: "camera:v1", app,
      clock: "unknown",                     // a web page can't ask whether the phone's clock was set from the network
      ones: r.ones, control: Array.from({ length: 60 }, (_, i) => control(node, m + i)), radio: null,
      // extra, about the camera only: the middle value of each raw check this minute, and how many seconds were refused and why
      camera: { size: `${sampler.w}x${sampler.h}`, exposure, refused: r.why, raw: Object.fromEntries(["light", "repeats", "changed", "stuck", "odd", "odd_corr", "oneway", "side", "again"].map(k => [k, mid(k)])) } }, partial);
  }
  function settle() {                       // give this second its count, or leave it null
    if (sec === null || settled) return;
    settled = true;
    const { why, bits, raw } = sampler.judge(), i = sec - minute;
    if (rec.ones[i] === null) {             // if the clock was nudged back, keep the first count
      if (why) rec.why[why] = (rec.why[why] || 0) + 1; else rec.ones[i] = bits.reduce((n, b) => n + b, 0);
      rec.raws.push(raw);
    }
    show(bits, why, raw);
  }
  function roll() {
    const s = Math.floor(Date.now() / 1000);
    if (s === sec) return;
    if (sec !== null && sec >= minute && !partialSecond) settle();
    partialSecond = sec === null;           // we joined this second part-way through: leave it null, but don't call it a fault
    sec = s; settled = false; sampler.reset();
    const m = s - s % 60;
    if (m !== minute) { flush(false); begin(m); }
  }
  let partialSecond = false, exposure = "auto";

  // ---- camera
  function look() {                         // copies the middle of the picture at its own size: scaling would average the noise away
    const w = Math.min(640, video.videoWidth), h = Math.min(480, video.videoHeight);
    if (!w || !h) return;
    if (!sampler || sampler.w !== w || sampler.h !== h) {
      flush(true); sec = null;
      sampler = new Sampler(w, h); canvas = brush(w, h);
    }
    roll();
    if (partialSecond || settled) return;   // enough for this second; rest until the next one
    canvas.drawImage(video, (video.videoWidth - w) >> 1, (video.videoHeight - h) >> 1, w, h, 0, 0, w, h);
    sampler.frame(canvas.getImageData(0, 0, w, h).data);
    if (sampler.full) settle();
  }
  function watch(mine) {
    let last = -1;
    const step = () => {
      if (mine !== turn) return;
      if (video.requestVideoFrameCallback) { look(); video.requestVideoFrameCallback(step); }
      else { if (video.currentTime !== last) { last = video.currentTime; look(); } requestAnimationFrame(step); }
    };
    video.requestVideoFrameCallback ? video.requestVideoFrameCallback(step) : requestAnimationFrame(step);
  }
  async function camera() {
    const mine = ++turn;
    release();
    const s = await navigator.mediaDevices.getUserMedia({ audio: false, video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 }, height: { ideal: 720 }, frameRate: { ideal: 30 }, resizeMode: { ideal: "none" } } });
    if (mine !== turn) { s.getTracks().forEach(t => t.stop()); return; }
    stream = s; sec = null;
    s.getVideoTracks()[0].onended = () => { if (on && mine === turn) stop("The camera was switched off. Press Start to go on."); };
    video.srcObject = s;
    await video.play();
    watch(mine);
    exposure = await brighten(s.getVideoTracks()[0]);
  }
  // Some Android browsers let a page set the sensor's gain. High gain means more noise before the phone processes the picture.
  // Safari doesn't offer it. Nothing depends on it: the checks decide either way. Untested on a real phone.
  async function brighten(track) {
    try {
      const c = track.getCapabilities();
      if (!c.iso?.max || !c.exposureMode?.includes("manual")) return "auto";
      const set = { exposureMode: "manual", iso: c.iso.max };
      if (c.exposureTime?.max) set.exposureTime = Math.max(c.exposureTime.min, Math.min(300, c.exposureTime.max));   // 30 ms, so 30 frames a second still fit
      await track.applyConstraints({ advanced: [set] });
      return track.getSettings().exposureMode === "manual" ? "manual" : "auto";
    } catch { return "auto"; }
  }
  function release() { if (stream) stream.getTracks().forEach(t => { t.onended = null; t.stop(); }); stream = null; video.srcObject = null; }
  async function stayAwake() { try { wake = await navigator.wakeLock.request("screen"); $("awake").hidden = true; } catch { $("awake").hidden = false; } }

  async function start() {
    $("go").disabled = true; say("Asking for the camera.");
    try {
      if (!navigator.mediaDevices?.getUserMedia) throw new Error("This browser can’t open a camera here. The page must be loaded over HTTPS.");
      if (!selfTest()) throw new Error("This browser changes the pixels it gives to web pages, often to stop tracking. That would put computer-made noise in the counts, so this page won’t record. Private browsing can cause it.");
      if (!await hold()) throw new Error("Another tab is already recording. Only one can run at a time.");
      await load(true);
      if (!node) {                          // the only use of a software random generator: the node's name
        node = "cn-" + Array.from(crypto.getRandomValues(new Uint8Array(4)), b => b.toString(16).padStart(2, "0")).join("");
        await done(store("meta", "readwrite").add(node, "node"));
      }
      navigator.storage?.persist?.().catch(() => {});
      await camera();
      on = true; stayAwake(); buttons();
      say("Starting. The first count takes a second or two.");
    } catch (e) {
      const known = { NotAllowedError: "The camera wasn’t allowed. You can change that in the browser’s settings for this page.", NotFoundError: "No camera was found.", NotReadableError: "Another app is using the camera." };
      stop(known[e.name] || (e instanceof DOMException ? "The phone’s storage or camera didn’t answer. Reload the page and press Start again. (" + e.name + ")" : e.message));
    }
    $("go").disabled = false;
  }
  function stop(why) {
    if (on) flush(true);
    on = false; turn++; release(); sec = null; rec = null; minute = null;
    wake?.release().catch(() => {}); wake = null; unlock?.(); unlock = null;
    show(null); say(why || "Stopped."); buttons();
  }
  function hold() {                         // one tab at a time. Without Web Locks, add() in save() still stops a second tab
    if (!navigator.locks) return Promise.resolve(true);
    return new Promise(ok => navigator.locks.request("common-noise-phone", { ifAvailable: true }, l => { if (!l) return ok(false); ok(true); return new Promise(r => { unlock = r; }); }));
  }
  addEventListener("pagehide", () => { if (on) flush(true); });
  document.addEventListener("visibilitychange", async () => {
    if (!on) return;
    if (document.hidden) { flush(true); sec = null; turn++; release(); show(null); say("Paused while the page was hidden."); return; }
    try { stayAwake(); await camera(); } catch { stop("The camera didn’t come back. Press Start to go on."); }
  });
  setInterval(() => { if (on && !document.hidden && sampler && sec !== null) roll(); }, 200);

  // ---- screen
  const say = t => { if ($("status").textContent !== t) $("status").textContent = t; };
  function show(bits, why, raw) {
    [...dots.children].forEach((d, i) => { d.className = bits ? (bits[i] ? "one" : "zero") : ""; });
    const n = bits ? bits.reduce((a, b) => a + b, 0) : null;
    $("count").textContent = n === null ? "No count" : `${n} ones in 200`;
    dots.setAttribute("aria-label", n === null ? "No bits this second" : `This second’s 200 bits: ${n} ones`);
    if (raw) { say(why ? SAY[why] : "Counting. Leave the camera covered."); for (const k in raw) { const e = $("raw-" + k); if (e) e.textContent = raw[k]; } }
    if (raw) $("finger").hidden = !["repeats", "quiet", "stuck"].includes(why);
    document.body.dataset.why = raw ? why || "ok" : "";
  }
  function tally() { $("kept").textContent = kept + (empty ? ` (${empty} without a count)` : ""); $("node").textContent = node || "made when you start"; $("export").disabled = $("delete").disabled = !kept; }
  function buttons() { $("go").textContent = on ? "Stop" : "Start"; }
  const tell = t => { $("told").textContent = t; };

  $("go").onclick = () => on ? stop() : start();
  $("export").onclick = async () => {
    await open();
    const rows = await done(store("lines").getAll());
    const name = `${node}-${new Date(JSON.parse(rows[0].line).minute * 1000).toISOString().slice(0, 10)}.jsonl`;
    const file = new File([rows.map(r => r.line + "\n").join("")], name, { type: "text/plain" });
    if (navigator.canShare?.({ files: [file] })) {
      try { await navigator.share({ files: [file] }); return tell("Handed to the app you chose."); }
      catch (e) { if (e.name === "AbortError") return tell("Export cancelled."); }   // some browsers refuse this file type: download it
    }
    const a = document.createElement("a"); a.href = URL.createObjectURL(file); a.download = name; a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 60000);
    tell(`Saved as ${name}.`);
  };
  $("delete").onclick = () => { $("sure").hidden = false; $("no").focus(); };
  $("no").onclick = () => { $("sure").hidden = true; $("delete").focus(); };
  $("yes").onclick = async () => {
    $("sure").hidden = true;
    if (on) stop();
    if (!await hold()) return tell("Another tab is recording. Stop it first.");
    await open();
    const t = db.transaction(["lines", "meta"], "readwrite");
    spare.drop(); t.objectStore("lines").clear(); t.objectStore("meta").clear();
    await new Promise(ok => { t.oncomplete = t.onabort = ok; });
    unlock?.(); unlock = null;
    await load(); tell("Deleted, including the node id."); $("go").focus();
  };

  (async () => {
    try {
      const own = await fetch(import.meta.url, { cache: "force-cache" });   // this same file, once, while loading
      if (own.ok) app = sha256(await own.text()).slice(0, 12);
    } catch {}
    try { const free = await hold(); await load(free); unlock?.(); unlock = null; $("go").disabled = false; }
    catch { say("This browser won’t let the page save anything, so it can’t record. Private browsing can cause this."); }
  })();
}

function brush(w, h) {
  const c = document.createElement("canvas"); c.width = w; c.height = h;
  const x = c.getContext("2d", { willReadFrequently: true, alpha: false }); x.imageSmoothingEnabled = false;
  return x;
}
// Some browsers add their own noise to pixels that a page reads back, to stop tracking. It would look like camera noise.
// Draw known dark pictures, read them back, and refuse if one value differs.
function selfTest() {
  const w = 320, h = 240, a = brush(w, h), b = brush(w, h);
  for (let round = 1; round <= 3; round++) {
    const im = a.createImageData(w, h);
    for (let i = 0; i < w * h; i++) { const v = (i * 7919 * round >> 3) % 61; im.data[i * 4] = im.data[i * 4 + 1] = im.data[i * 4 + 2] = v; im.data[i * 4 + 3] = 255; }
    a.putImageData(im, 0, 0); b.drawImage(a.canvas, 0, 0);
    const got = b.getImageData(0, 0, w, h).data;
    for (let i = 0; i < got.length; i++) if (got[i] !== im.data[i]) return false;
  }
  return true;
}
