// The three nodes, live. latest.json files live in the public data repo
// (https://github.com/mikeumus/common-noise-data) and refresh about every
// five minutes, so the numbers here move with the recording. The two
// Flipper nodes are stacked together, since they are the same device.
const DATA = "https://raw.githubusercontent.com/mikeumus/common-noise-data/main/";
const NODES = [
  { id: "cn-63f969ed", name: "Jetson Orin", what: "Jetson Orin, hardware random (OP-TEE)", radio: "no radio yet", box: "orin" },
  { id: "cn-7ee14923", name: "Flipper Zero", what: "Flipper Zero, hardware random counts", radio: "Flipper’s own radio, noise floor", box: "flipper" },
  { id: "cn-995f4926", name: "Flipper Zero card", what: "Flipper Zero, counts saved to its SD card", radio: "no radio", box: "flipper" }
];
const orinBox = document.getElementById("orin-card");
const flipperBox = document.getElementById("flipper-cards");
if (orinBox && flipperBox) {
const ago = ms => {
  const m = Math.floor(ms / 60000);
  if (m < 1) return "moments ago";
  if (m < 60) return m + (m === 1 ? " minute ago" : " minutes ago");
  const h = Math.floor(m / 60);
  if (h < 48) return h + (h === 1 ? " hour ago" : " hours ago");
  return Math.floor(h / 24) + " days ago";
};
const cell = (n, d) => `<div class="card"><h3>${n.name}</h3>
<p>${d.what}</p>
<dl><dt>Latest minute</dt><dd>${d.when}</dd>
<dt>Hash chain</dt><dd><code>${d.prev}</code></dd>
<dt>Source</dt><dd>${d.source}</dd>
<dt>Radio</dt><dd>${n.radio}</dd></dl></div>`;

async function load() {
  try {
    const out = await Promise.all(NODES.map(async n => {
      const r = await fetch(DATA + "nodes/" + n.id + "/latest.json");
      if (!r.ok) throw new Error(n.id + ": " + r.status);
      return [n, await r.json()];
    }));
    const now = Date.now();
    const render = ([n, d]) => cell(n, {
      what: n.what,
      when: new Date(d.minute * 1000).toUTCString().replace(" GMT", " UTC") + " — " + ago(now - d.minute * 1000),
      prev: String(d.prev).slice(0, 16) + "…",
      source: d.source
    });
    orinBox.innerHTML = render(out.find(([n]) => n.box === "orin"));
    flipperBox.innerHTML = out.filter(([n]) => n.box === "flipper").map(render).join("");
  } catch (e) {
    const msg = `<p class="key">The live numbers didn’t load just now (${e.message}). They come from the public data repository; the rest of the page doesn’t depend on them.</p>`;
    orinBox.innerHTML = msg;
    flipperBox.innerHTML = msg;
  }
}
load();
setInterval(load, 300000);
}