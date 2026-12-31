// SPDX-License-Identifier: MIT
// Records a covered camera and the microphone together, as odd-or-even bits only. Nothing is uploaded: the person saves one file.
const W = 1280, H = 720, ACROSS = 16, DOWN = 12, BRIGHT = 48, SKIP = 2000, WANT = 120000;     // the rules in ../README.md
const $ = id => document.getElementById(id), video = $("cam"), say = t => { $("status").textContent = t; };
let run = null, file = null;

function honest() {                          // some browsers change the pixels they give to pages, to stop tracking. That would be computer-made noise
  const c = document.createElement("canvas"); c.width = c.height = 32;
  const g = c.getContext("2d", { willReadFrequently: true }), a = g.createImageData(32, 32);
  for (let i = 0; i < a.data.length; i++) a.data[i] = i % 4 === 3 ? 255 : i * 7 % 48;
  g.putImageData(a, 0, 0); const b = g.getImageData(0, 0, 32, 32).data;
  return a.data.every((v, i) => v === b[i]);
}

async function start() {
  $("go").disabled = true; $("save").hidden = true; file = null; $("bar").value = 0;
  const r = run = { cam: [], at: [], mic: [], heard: 0, zero: 0, same: 0, black: 0, last: "", stop: [] };
  try {
    if (!navigator.mediaDevices?.getUserMedia || !window.AudioWorkletNode) throw Error("This browser can’t record here. On an iPhone, use Safari.");
    if (!honest()) throw Error("This browser changes the pixels it gives to pages, so the test would mean nothing. Private browsing can cause it.");
    say("Asking for the camera and the microphone.");
    const ctx = new (window.AudioContext || window.webkitAudioContext)(), woke = ctx.resume(); r.stop.push(() => ctx.close());
    const s = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: "environment" }, width: { ideal: W }, height: { ideal: H }, frameRate: { ideal: 30 } }, audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } });
    r.stop.push(() => s.getTracks().forEach(t => { t.onended = null; t.stop(); }));
    if (run !== r) return end(r);
    for (const t of s.getTracks()) t.onended = () => fail(r, "The camera or microphone was switched off.");
    video.srcObject = s; await video.play(); await woke;
    await ctx.audioWorklet.addModule("sound.js");
    const ear = new AudioWorkletNode(ctx, "odd-or-even");
    ear.port.onmessage = e => hear(r, e.data);
    ctx.createMediaStreamSource(new MediaStream(s.getAudioTracks())).connect(ear).connect(ctx.destination);
    r.rate = ctx.sampleRate; const a = s.getAudioTracks()[0].getSettings(), v = s.getVideoTracks()[0].getSettings();
    r.about = { sound: { rate: ctx.sampleRate, echoCancellation: a.echoCancellation, noiseSuppression: a.noiseSuppression, autoGainControl: a.autoGainControl }, picture: { width: v.width, height: v.height, frameRate: v.frameRate } };
    try { const w = await navigator.wakeLock.request("screen"); r.stop.push(() => w.release()); } catch {}
    r.watch = setInterval(() => { const n = r.heard + r.at.length; if (n === r.before) fail(r, "The sound and the picture stopped arriving."); r.before = n; }, 5000); r.stop.push(() => clearInterval(r.watch));
    say("Recording for two minutes. Please don’t touch the phone or talk."); look(r);
  } catch (e) {
    fail(r, { NotAllowedError: "The camera or microphone wasn’t allowed.", NotFoundError: "No camera or microphone was found.", NotReadableError: "Another app is using the camera or microphone." }[e.name] || e.message);
  }
}

function hear(r, [bits, zero]) {
  if (run !== r) return;
  r.heard += bits.length;
  if (r.heard <= SKIP) return;               // the first two seconds, while the input settles
  r.mic.push(...bits); r.zero += zero; $("bar").value = r.mic.length / WANT;
  if (r.mic.length >= WANT) finish(r);
}

function look(r) {
  const again = () => video.requestVideoFrameCallback ? video.requestVideoFrameCallback(step) : requestAnimationFrame(step);
  let brush, w, h, spots, shown = -1;
  const step = () => {
    if (run !== r) return;
    again();
    if (r.heard <= SKIP || !video.videoWidth || (!video.requestVideoFrameCallback && video.currentTime === shown)) return;
    shown = video.currentTime;
    if (w !== video.videoWidth || h !== video.videoHeight) {
      if (w) return fail(r, "The picture changed size. Keep the phone still.");
      w = video.videoWidth; h = video.videoHeight; const c = document.createElement("canvas"); c.width = w; c.height = h; brush = c.getContext("2d", { willReadFrequently: true });
      spots = []; for (let y = 0; y < DOWN; y++) for (let x = 0; x < ACROSS; x++) spots.push(Math.floor(h * (2 * y + 1) / (2 * DOWN)) * w + Math.floor(w * (2 * x + 1) / (2 * ACROSS)));
    }
    brush.drawImage(video, 0, 0); const d = brush.getImageData(0, 0, w, h).data; let all = "";
    for (const i of spots) {
      let sum = 0; for (let j = i - 20; j < i + 20; j++) sum += d[4 * j + 1];       // the average of 40 dots: one noisy dot is not light
      if (sum > BRIGHT * 40) return fail(r, "Light is getting in. Cover the rear cameras completely, then start again.");
      const v = d[4 * i + 1]; r.cam.push(v & 1); r.black += v === 0; all += String.fromCharCode(v);
    }
    r.same += all === r.last; r.last = all; r.at.push(r.mic.length);
  };
  again();
}

const end = r => { if (run === r) run = null; r.stop.splice(0).forEach(f => { try { f(); } catch {} }); video.srcObject = null; $("go").disabled = false; };
function fail(r, why) { if (run !== r) return; end(r); $("bar").value = 0; say("Stopped, and kept nothing. " + why); }

function finish(r) {
  end(r); const n = r.at.length, mic = r.mic.slice(0, WANT);
  if (r.zero > mic.length / 2) return say("Stopped, and kept nothing. Most of the sound was exactly zero, so the microphone was muted.");
  const why = n < 300 ? "only " + n + " pictures arrived" : r.black > .9 * r.cam.length ? "the picture is pure black: this camera removes its own noise" : "";
  const out = { phone: true, ...r.about, microphone: { sites: 1, across: 1, digit: 16, bits: mic.join("") },
    camera: why ? { refused: why } : { sites: ACROSS * DOWN, across: ACROSS, pictures: n, pictures_same_as_the_last: r.same, sound_before_each: r.at, bits: r.cam.join("") } };
  file = new File([JSON.stringify(out)], "phone-noise-test.txt", { type: "text/plain" });
  $("save").hidden = false; say("Done. " + (why ? "No camera result: " + why + ". The microphone is fine. " : "") + "Now save the file and send it to the computer.");
}

$("save").onclick = async () => {
  if (navigator.canShare?.({ files: [file] })) { try { await navigator.share({ files: [file] }); return; } catch (e) { if (e.name === "AbortError") return; } }
  const a = document.createElement("a"); a.href = URL.createObjectURL(file); a.download = file.name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 60000);
};
document.addEventListener("visibilitychange", () => { if (document.hidden && run) fail(run, "The page was hidden. Keep it open and the screen on."); });
$("go").onclick = start; $("go").disabled = false; say("Ready.");
