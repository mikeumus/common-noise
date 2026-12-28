// The three nodes, live. latest.json files live in the public data repo
// (https://github.com/mikeumus/common-noise-data) and refresh about every
// five minutes, so the numbers here move with the recording. The two
// Flipper nodes share one card, switched by tabs, since they are the
// same device.
const DATA = "https://raw.githubusercontent.com/mikeumus/common-noise-data/main/";
const NODES = [
  { id: "cn-63f969ed", name: "Jetson Orin", what: "Jetson Orin, hardware random (OP-TEE)", radio: "no radio yet", box: "orin" },
  { id: "cn-7ee14923", name: "Flipper Zero", what: "Flipper Zero, hardware random counts", radio: "Flipper’s own radio, noise floor", box: "zero" },
  { id: "cn-995f4926", name: "Flipper Zero card", what: "Flipper Zero, counts saved to its SD card", radio: "no radio", box: "card" }
];
const orinBox = document.getElementById("orin-card");
const panels = { zero: document.getElementById("panel-zero"), card: document.getElementById("panel-card") };
if (orinBox && panels.zero && panels.card) {
const ago = ms => {
  const m = Math.floor(ms / 60000);
  if (m < 1) return "moments ago";
  if (m < 60) return m + (m === 1 ? " minute ago" : " minutes ago");
  const h = Math.floor(m / 60);
  if (h < 48) return h + (h === 1 ? " hour ago" : " hours ago");
  return Math.floor(h / 24) + " days ago";
};
const cell = (n, d) => `<h3>${n.name}</h3>
<p>${d.what}</p>
<dl><dt>Latest minute</dt><dd>${d.when}</dd>
<dt>Hash chain</dt><dd><code>${d.prev}</code></dd>
<dt>Source</dt><dd>${d.source}</dd>
<dt>Radio</dt><dd>${n.radio}</dd></dl>`;

async function load() {
  // Each node loads on its own: one node failing (a rate-limit, a bad
  // minute) shouldn't blank the other two cards.
  const results = await Promise.all(NODES.map(async n => {
    try {
      const r = await fetch(DATA + "nodes/" + n.id + "/latest.json");
      if (!r.ok) throw new Error(n.id + ": " + r.status);
      return [n, await r.json(), null];
    } catch (e) { return [n, null, e]; }
  }));
  const now = Date.now();
  const render = ([n, d]) => cell(n, {
    what: n.what,
    when: new Date(d.minute * 1000).toUTCString().replace(" GMT", " UTC") + " — " + ago(now - d.minute * 1000),
    prev: String(d.prev).slice(0, 16) + "…",
    source: d.source
  });
  const fail = n => `<h3>${n.name}</h3><p class="key">The live numbers didn’t load just now. They come from the public data repository; the rest of the page doesn’t depend on them.</p>`;
  for (const [n, d, err] of results) {
    const html = err ? fail(n) : render([n, d]);
    if (n.box === "orin") orinBox.innerHTML = `<div class="card">${html}</div>`;
    else panels[n.box].innerHTML = html;
  }
}
load();
setInterval(load, 300000);

// Tabs: one Flipper card, two nodes inside it.
const tabs = [...document.querySelectorAll(".flipper-tabs .tabs button")];
for (const tab of tabs) {
  tab.addEventListener("click", () => {
    for (const t of tabs) {
      const on = t === tab;
      t.setAttribute("aria-selected", on ? "true" : "false");
      document.getElementById(t.getAttribute("aria-controls")).hidden = !on;
    }
  });
  tab.addEventListener("keydown", e => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    const i = tabs.indexOf(tab);
    const next = tabs[(i + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
    next.focus(); next.click();
  });
}
}