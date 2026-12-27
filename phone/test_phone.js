// SPDX-License-Identifier: MIT
// Tests for the phone page, with made-up camera clips in headless Chromium. It never opens a real camera.
//   PLAYWRIGHT=path/to/playwright-core CHROME=path/to/chrome-headless-shell SCRATCH=dir node test_phone.js [name ...]
// With no names it runs everything, one browser at a time, in about 4 minutes. Clips are made once and take about 1 GB in SCRATCH.
const fs = require("fs"), path = require("path"), http = require("http"), os = require("os"), crypto = require("crypto"), { execFileSync, spawnSync } = require("child_process");
const SCRATCH = process.env.SCRATCH || path.join(os.tmpdir(), "common-noise-phone"), ROOT = path.join(__dirname, "..");
const W = 320, H = 240, N = W * H, sleep = ms => new Promise(r => setTimeout(r, ms));
fs.mkdirSync(SCRATCH, { recursive: true });

// Test pictures only: 1M gaussian values, read from a random place each frame
const pool = Float32Array.from({ length: 1 << 20 }, () => Math.sqrt(-2 * Math.log(1 - Math.random())) * Math.cos(2 * Math.PI * Math.random()));
const at = () => Math.floor(Math.random() * (pool.length - N)), start = at(), fixed = i => pool[start + i];
function blur(o, r) {                       // box blur, three times: close to a gaussian
  let a = Float32Array.from({ length: N }, (_, i) => pool[o + i]), b = new Float32Array(N);
  for (let k = 0; k < 3; k++) for (const [n, m, s, t] of [[H, W, 1, W], [W, H, W, 1]]) {
    for (let j = 0; j < n; j++) for (let i = 0; i < m; i++) { let v = 0; for (let x = -r; x <= r; x++) v += a[j * t + Math.min(m - 1, Math.max(0, i + x)) * s]; b[j * t + i * s] = v / (2 * r + 1); }
    [a, b] = [b, a];
  }
  const sd = Math.sqrt(a.reduce((x, y) => x + y * y, 0) / N);
  return a.map(x => x / sd);
}
const lamp = f => 1 + 0.08 * Math.sin(f * 1.3);
// name: [seconds, what we want, brightness of pixel i in frame f with this frame's noise n(i)]. 16 is black in video
const CLIPS = {
  dark:         [80, "ok",      (i, f, n) => 24 + fixed(i) + 2 * n(i)],
  faint:        [12, "ok",      (i, f, n) => 24 + fixed(i) + 0.3 * n(i)],
  noisy_lamp:   [12, "ok",      (i, f, n) => 24 + fixed(i) + 2 * n(i) + 0.1 * Math.sin(f * 1.3)],
  black:        [4,  "repeats", () => 16],
  static:       [4,  "repeats", i => 26 + 3 * fixed(i)],
  crushed:      [12, "stuck",   (i, f, n) => Math.max(16, 14 + n(i))],
  too_faint:    [12, "quiet|repeats",   (i, f, n) => 24 + 0.12 * n(i)],
  repeated:     [12, "repeats", (i, f, n) => 24 + 2 * n(i), 4],   // each picture sent 4 times
  lamp_pattern: [12, "flicker", (i, f) => 16 + (12 + 3 * fixed(i)) * lamp(f)],
  lamp_bands:   [12, "flicker", (i, f) => 16 + (12 + 3 * fixed(i)) * (1 + 0.1 * Math.sin(f * 1.3 + Math.floor(i / W) / 20))],
  drift:        [12, "flicker", (i, f) => 22 + 3 * fixed(i) + (f % 100) * 0.1],
  smoothed:     [12, "smooth|flicker",  (i, f, n, s) => 26 + 2.5 * s[i]],
  bright:       [12, "light",   (i, f, n) => 120 + 3 * n(i)],
};
function clip(name) {
  const file = path.join(SCRATCH, name + ".y4m"), [secs, , f, hold = 1] = CLIPS[name];
  if (fs.existsSync(file)) return file;
  const out = fs.openSync(file + ".new", "w"), grey = Buffer.alloc(N / 2, 128), y = Buffer.alloc(N);
  fs.writeSync(out, `YUV4MPEG2 W${W} H${H} F30:1 Ip A1:1 C420jpeg\n`);
  for (let k = 0; k < secs * 30; k++) {
    if (k % hold === 0) { const o = at(), n = i => pool[o + i], s = name === "smoothed" ? blur(o, 3) : null; for (let i = 0; i < N; i++) y[i] = Math.max(0, Math.min(255, Math.round(f(i, k, n, s)))); }
    fs.writeSync(out, "FRAME\n"); fs.writeSync(out, y); fs.writeSync(out, grey);
  }
  fs.closeSync(out); fs.renameSync(file + ".new", file);
  return file;
}

let port, failed = 0;
const check = (ok, what) => { if (!ok) failed++; console.log((ok ? "  pass  " : "  FAIL  ") + what); };
async function browser(name, profile) {
  const { chromium } = require(process.env.PLAYWRIGHT || "playwright-core"), dir = profile || fs.mkdtempSync(path.join(SCRATCH, "profile-"));
  const c = await chromium.launchPersistentContext(dir, { executablePath: process.env.CHROME, headless: true, acceptDownloads: true, viewport: { width: 360, height: 740 },
    args: ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", "--use-file-for-fake-video-capture=" + clip(name)] });
  c.dir = dir; c.errors = []; c.requests = [];
  c.on("request", r => c.requests.push(r.url()));
  c.on("page", p => { p.on("pageerror", e => c.errors.push(e.message)); p.on("console", m => m.type() === "error" && c.errors.push(m.text())); });
  return c;
}
async function open(c) {
  const p = await c.newPage();
  await p.goto(`http://127.0.0.1:${port}/phone/`); await p.waitForSelector("#go:not([disabled])");
  return p;
}
const begin = p => p.click("#go"), why = p => p.evaluate(() => document.body.dataset.why || "");
const lines = p => p.evaluate(() => new Promise(ok => { const r = indexedDB.open("common-noise-phone"); r.onsuccess = () => { const g = r.result.transaction("lines").objectStore("lines").getAll(); g.onsuccess = () => { r.result.close(); ok(g.result.map(x => x.line)); }; }; }));
async function tally(p, secs) { const t = {}; for (let i = 0; i < secs; i++) { await sleep(1000); const w = await why(p); if (w) t[w] = (t[w] || 0) + 1; } return t; }
function verify(file) {
  const d = fs.mkdtempSync(path.join(SCRATCH, "verify-")); fs.mkdirSync(path.join(d, "data")); fs.copyFileSync(file, path.join(d, "data", path.basename(file)));
  const r = spawnSync("python3", ["-B", path.join(ROOT, "common_noise.py"), "verify", "--json"], { env: { ...process.env, COMMON_NOISE_DIR: d }, encoding: "utf8" });
  return { code: r.status, ...JSON.parse(r.stdout || "{}") };
}
async function save(p) { const [d] = await Promise.all([p.waitForEvent("download"), p.click("#export")]); const f = path.join(SCRATCH, d.suggestedFilename()); await d.saveAs(f); return f; }

const TESTS = {
  async math() {
    const m = await import(path.join(__dirname, "node.js"));
    check([0, 1, 55, 56, 63, 64, 119, 120, 500].every(n => m.sha256("é" + "x".repeat(n)) === crypto.createHash("sha256").update("é" + "x".repeat(n)).digest("hex")), "SHA-256 matches Node's");
    const py = execFileSync("python3", ["-B", "-c", "import common_noise as c;print([c.control('cn-0a1b2c3d',1790000000+i) for i in range(200)])"], { cwd: ROOT, encoding: "utf8" });
    check(JSON.stringify(JSON.parse(py)) === JSON.stringify(Array.from({ length: 200 }, (_, i) => m.control("cn-0a1b2c3d", 1790000000 + i))), "control matches common_noise.py for 200 seconds");
    for (const [w, h] of [[640, 480], [320, 240], [480, 480]]) {
      const s = new m.Sampler(w, h), use = {}; let even = true;
      for (let y = 0; y < s.rows; y++) { const row = {}; for (let x = 0; x < s.cols; x++) { const b = (x + m.SKEW * y) % m.BITS; row[b] = (row[b] || 0) + 1; use[b] = (use[b] || 0) + 1; } even &&= Object.values(row).every(v => v % 2 === 0); }
      check(even && new Set(Object.values(use)).size === 1, `${w}x${h}: every bit uses ${use[0]} sites, an even number in each row`);
    }
    const src = fs.readFileSync(path.join(__dirname, "node.js"), "utf8").replace(/\/\/.*$/gm, "");
    check(!/Math\.random/.test(src) && src.match(/getRandomValues/g).length === 1, "no software random numbers except the node id");
  },
  async clips(names = Object.keys(CLIPS)) {
    for (const n of names) {
      const c = await browser(n), p = await open(c); await begin(p);
      const t = await tally(p, 8), most = Object.entries(t).sort((a, b) => b[1] - a[1])[0]?.[0], raw = await p.evaluate(() => Object.fromEntries([...document.querySelectorAll("[id^=raw-]")].map(e => [e.id.slice(4), +e.textContent])));
      await begin(p); await sleep(200);
      const got = (await lines(p)).flatMap(l => JSON.parse(l).ones).filter(x => x !== null).length;
      check(CLIPS[n][1] === "ok" ? most === "ok" && got >= 5 : CLIPS[n][1].split("|").includes(most) && got === 0, `${n}: wanted ${CLIPS[n][1]}, saw ${JSON.stringify(t)}, ${got} counts kept, raw ${JSON.stringify(raw)}`);
      if (c.errors.length) check(false, "page errors: " + c.errors.join(" | "));
      await c.close();
    }
  },
  async chain() {                           // about 75 s: long enough for a minute to end and for the counts to be summed up
    const c = await browser("dark"), p = await open(c); await begin(p); const t = await tally(p, 72);
    const before = (await lines(p)).length;
    check(before >= 1, `a minute was saved while running (${before})`);
    await p.reload(); await p.waitForSelector("#go:not([disabled])");
    const kept = await lines(p), id = JSON.parse(kept[0]).node;
    check(kept.length > before, `reload saved the unfinished minute (${before} -> ${kept.length} lines)`);
    await begin(p); await sleep(5000);
    const other = await open(c); await begin(other); await sleep(500);
    check(/Another tab/.test(await other.textContent("#status")), "a second tab is refused");
    await other.close(); await p.bringToFront();
    await begin(p); await sleep(300);
    const all = await lines(p), recs = all.map(l => JSON.parse(l));
    check(all.length > kept.length && recs.every((r, i) => r.seq === i + 1 && r.node === id && r.prev === (i ? crypto.createHash("sha256").update(all[i - 1]).digest("hex") : "0".repeat(64))), `after a reload the chain goes on with the same node id (${all.length} lines)`);
    const ones = recs.flatMap(r => r.ones).filter(x => x !== null), mean = ones.reduce((a, b) => a + b, 0) / ones.length, v = ones.reduce((a, b) => a + (b - mean) ** 2, 0) / ones.length;
    check(Math.abs(mean - 100) < 4 * Math.sqrt(50 / ones.length) && Math.abs(v - 50) < 4 * 50 * Math.sqrt(2 / ones.length), `${ones.length} counts: mean ${mean.toFixed(2)}, variance ${v.toFixed(1)}`);
    const file = await save(p), r = verify(file);
    check(r.code === 0 && r.problem_count === 0 && r.seconds === ones.length, `exported file passes verify: ${r.minutes} lines, ${r.seconds} seconds, ${r.problem_count} problems, repeated minutes ${r.repeated_minutes || 0}`);
    const same = execFileSync("python3", ["-c", "import json,sys;print(all(json.dumps(json.loads(l),sort_keys=True,separators=(',',':'))==l.rstrip('\\n') for l in open(sys.argv[1])))", file], { encoding: "utf8" }).trim();
    check(same === "True", "Python writes the same bytes for every line");
    const bad = path.join(SCRATCH, "edited.jsonl"); fs.writeFileSync(bad, fs.readFileSync(file, "utf8").replace(/"control":\[(\d+)/, (_, x) => `"control":[${+x + 1}`));
    check(verify(bad).code === 1, "an edited file fails verify");
    await p.click("#delete"); await p.click("#no"); check((await lines(p)).length === all.length, "Keep deletes nothing");
    await p.click("#delete"); await p.click("#yes"); await sleep(300); check((await lines(p)).length === 0 && await p.isDisabled("#export"), "Yes, delete removes everything");
    check(!c.errors.length, "no page errors " + c.errors.join(" | ")); console.log("        states", JSON.stringify(t));
    await c.close();
  },
  async loop() {                            // a clip that starts again is a replay, not new noise
    const c = await browser("faint"), p = await open(c); await begin(p); await sleep(16000);
    check(await why(p) === "repeats", "a looping clip is refused once it starts again: " + await why(p)); await c.close();
  },
  async hidden() {                          // headless pages never hide by themselves, so this fakes the browser's signal
    const c = await browser("dark"), p = await open(c); await begin(p); await sleep(5000);
    const hide = h => p.evaluate(h => { Object.defineProperty(document, "hidden", { value: h, configurable: true }); document.dispatchEvent(new Event("visibilitychange")); }, h);
    await hide(true); await sleep(300); const a = (await lines(p)).length, live = await p.evaluate(() => document.getElementById("cam").srcObject);
    check(a >= 1 && live === null && /Paused/.test(await p.textContent("#status")), "hiding the page saves the minute and lets go of the camera");
    await hide(false); await sleep(9500);   // the clip starts again, and the page may refuse pictures it has already seen for a few seconds
    check(await why(p) === "ok", "it goes on when the page is back"); await c.close();
  },
  async pixels() {                          // a browser that adds its own noise to pixels
    const c = await browser("dark");
    await c.addInitScript(() => { const f = CanvasRenderingContext2D.prototype.getImageData; CanvasRenderingContext2D.prototype.getImageData = function (...a) { const d = f.apply(this, a); d.data[4001] ^= 1; return d; }; });
    const p = await open(c); await begin(p); await sleep(3000);
    check(/changes the pixels/.test(await p.textContent("#status")) && await why(p) === "" && (await lines(p)).length === 0, "a browser that alters pixels is refused"); await c.close();
  },
  async storage() {                         // a real iPhone closed the storage connection before Start was pressed
    const s = new Date().getSeconds(); if (s > 25) await sleep((61 - s) * 1000);   // stay inside one minute, so the number of lines is known
    const c = await browser("dark"), p = await open(c), drop = () => p.evaluate(() => { const P = IDBDatabase.prototype, o = P.transaction; P.transaction = function (...a) { P.transaction = o; this.close(); return o.apply(this, a); }; });
    await drop(); await begin(p); await sleep(300);
    if (await p.textContent("#go") === "Start") await begin(p);
    await sleep(4000); check(await why(p) === "ok", "it starts after the connection was closed: " + await p.textContent("#status"));
    await drop(); await begin(p); await sleep(800);
    check((await lines(p)).length >= 1, "a line is saved although the connection closed while saving"); const n = (await lines(p)).length;
    await begin(p); await sleep(4000); await drop();
    const [d] = await Promise.all([p.waitForEvent("download", { timeout: 5000 }).catch(() => [null]), p.click("#export")]); if (!d) await p.click("#export"); await sleep(500);
    await begin(p); await sleep(800); const f = await save(p), v = verify(f);
    const after = (await lines(p)).length; check(after === n + 1 && v.code === 0 && v.problem_count === 0 && v.minutes === after, `nothing lost, nothing twice, chain intact: ${n} then ${after} lines, ${v.minutes} checked, ${v.problem_count} problems`); await c.close();
  },
  async page() {
    const c = await browser("dark"), p = await open(c); await sleep(1000);
    const loaded = c.requests.length, hosts = [...new Set(c.requests.filter(u => u.startsWith("http")).map(u => new URL(u).hostname))];
    check(hosts.every(h => ["127.0.0.1", "fonts.googleapis.com", "fonts.gstatic.com"].includes(h)), "hosts while loading: " + hosts.join(", "));
    await p.evaluate(() => { const g = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices); navigator.mediaDevices.getUserMedia = o => { window.asked = o; return g(o); }; });
    await begin(p); await sleep(5000);
    const asked = await p.evaluate(() => window.asked); check(asked.audio === false && asked.video.facingMode.ideal === "environment", "asks for the rear camera and no microphone");
    await begin(p); await sleep(300); await save(p); await begin(p);
    await sleep(3500);
    check(c.requests.slice(loaded).every(u => u.startsWith("blob:")), "no network requests after loading " + c.requests.slice(loaded).join(" "));
    check(await p.evaluate(() => fetch("https://example.com/").then(() => false, () => true)), "the page's own policy blocks a request to another host");
    for (const [w, h] of [[360, 740], [1280, 900]]) for (const scheme of ["light", "dark"]) {
      await p.setViewportSize({ width: w, height: h }); await p.emulateMedia({ colorScheme: scheme }); await sleep(300);
      const o = await p.evaluate(() => [document.documentElement.scrollWidth, innerWidth, ...[...document.querySelectorAll("main *")].filter(e => !e.closest(".scroll") && e.getBoundingClientRect().right > innerWidth + 1).map(e => e.tagName + "#" + e.id)]);
      check(o[0] <= o[1] && o.length === 2, `${w} px ${scheme}: nothing sticks out ${o.join(" ")}`);
      await p.evaluate(() => document.querySelector(".node").scrollIntoView({ behavior: "instant" })); await p.screenshot({ path: path.join(SCRATCH, `page-${w}-${scheme}.png`) });
    }
    const names = await p.evaluate(() => [...document.querySelectorAll("button,a")].filter(e => !e.textContent.trim()).length); check(names === 0, "every button and link has a name");
    check(!c.errors.filter(e => !/example\.com/.test(e)).length, "no page errors " + c.errors.join(" | ")); await c.close();
  },
};

(async () => {
  const types = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css" };
  const server = http.createServer((q, r) => { let f = path.join(ROOT, path.normalize(new URL(q.url, "http://x").pathname)); if (f.endsWith("/")) f += "index.html"; fs.readFile(f, (e, b) => { r.writeHead(e ? 404 : 200, { "content-type": types[path.extname(f)] || "application/octet-stream" }); r.end(b); }); });
  await new Promise(ok => server.listen(0, "127.0.0.1", ok)); port = server.address().port;
  const asked = process.argv.slice(2), some = asked.filter(a => CLIPS[a]), tests = asked.length ? asked.filter(a => TESTS[a]) : Object.keys(TESTS);
  for (const a of asked) if (!CLIPS[a] && !TESTS[a]) { console.log("no test called " + a); failed++; }
  if (some.length) await TESTS.clips(some);
  for (const t of tests) { console.log(t); try { await TESTS[t](); } catch (e) { check(false, t + " crashed: " + e.message); } }
  server.close(); console.log(failed ? `${failed} FAILED` : "all passed"); process.exit(failed ? 1 : 0);
})();
