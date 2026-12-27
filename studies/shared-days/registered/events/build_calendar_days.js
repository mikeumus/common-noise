// P57: the world's shared days, 2026-12-31 to 2030-12-31, from fixed dates and calendar rules only. Reads no random data.
//   node build_calendar_days.js > calendar_days.csv
const D = 864e5, iso = t => new Date(t).toISOString().slice(0, 19) + "Z", U = (y, m, d) => Date.UTC(y, m - 1, d);
const cal = (c, t) => Object.fromEntries(new Intl.DateTimeFormat("en-u-ca-" + c, { timeZone: "UTC", month: "numeric", day: "numeric" }).formatToParts(t).map(p => [p.type, p.value]));
const find = (c, m, d, y) => { const o = []; for (let t = U(y, 1, 1); t < U(y + 1, 1, 1); t += D) { const p = cal(c, t); if (p.month === String(m) && p.day === String(d)) o.push(t); } return o; };
const easter = y => { const a = y % 19, b = Math.floor(y / 100), c = y % 100, d = b >> 2, e = b % 4, g = Math.floor((8 * b + 13) / 25), h = (19 * a + b - d - g + 15) % 30, i = c >> 2, k = c % 4, l = (32 + 2 * e + 2 * i - h - k) % 7, m = Math.floor((a + 11 * h + 22 * l) / 451), n = h + l - 7 * m + 114; return U(y, Math.floor(n / 31), n % 31 + 1); };
const orthodox = y => { const d = (19 * (y % 19) + 15) % 30, e = (2 * (y % 4) + 4 * (y % 7) - d + 34) % 7, n = d + e + 114; return U(y, Math.floor(n / 31), n % 31 + 1) + 13 * D; };
// Equinoxes and solstices: Meeus, mean time plus the periodic terms (good to about a minute); only the UTC date is used.
const T0 = [[2451623.80984, 365242.37404, .05169, -.00411, -.00057], [2451716.56767, 365241.62603, .00325, .00888, -.0003], [2451810.21715, 365242.01767, -.11575, .00337, .00078], [2451900.05952, 365242.74049, -.06223, -.00823, .00032]];
const P = [[485, 324.96, 1934.136], [203, 337.23, 32964.467], [199, 342.08, 20.186], [182, 27.85, 445267.112], [156, 73.14, 45036.886], [136, 171.52, 22518.443], [77, 222.54, 65928.934], [74, 296.72, 3034.906], [70, 243.58, 9037.513], [58, 119.81, 33718.147], [52, 297.17, 150.678], [50, 21.02, 2281.226], [45, 247.54, 29929.562], [44, 325.15, 31555.956], [29, 60.93, 4443.417], [18, 155.12, 67555.328], [17, 288.79, 4562.452], [16, 198.04, 62894.029], [14, 199.76, 31436.921], [12, 95.39, 14577.848], [12, 287.11, 31931.756], [12, 320.81, 34777.259], [9, 227.73, 1222.114], [8, 15.45, 16859.074]];
const R = Math.PI / 180, unix = jd => (jd - 2440587.5) * D - 70e3;
const season = (y, k) => { const Y = (y - 2000) / 1000, j = T0[k].reduce((s, c, i) => s + c * Y ** i, 0), T = (j - 2451545) / 36525, W = (35999.373 * T - 2.47) * R, L = 1 + .0334 * Math.cos(W) + .0007 * Math.cos(2 * W); return unix(j + .00001 * P.reduce((s, [a, b, c]) => s + a * Math.cos((b + c * T) * R), 0) / L); };
// New moon: Meeus, main terms (good to a few minutes). Diwali: the day whose 12:00 UTC (Indian sunset) is the last before the new moon that falls 15 Oct to 14 Nov.
const newMoon = k => { const T = k / 1236.85, j = 2451550.09766 + 29.530588861 * k + .00015437 * T * T, M = (2.5534 + 29.1053567 * k) * R, N = (201.5643 + 385.81693528 * k) * R, F = (160.7108 + 390.67050284 * k) * R, E = 1 - .002516 * T; return unix(j - .4072 * Math.sin(N) + .17241 * E * Math.sin(M) + .01608 * Math.sin(2 * N) + .01039 * Math.sin(2 * F) + .00739 * E * Math.sin(N - M) - .00514 * E * Math.sin(N + M) + .00208 * E * E * Math.sin(2 * M)); };
// The software's Chinese calendar can be a day out when the new moon is minutes from midnight in Beijing (2027 and 2030), so the month starts on the Beijing date of the new moon itself.
const moonDay = t => { const k = Math.round((t - newMoon(0)) / (29.530588861 * D)), m = newMoon(k); if (Math.abs(m - t) > 3 * D) throw Error("no new moon near " + iso(t)); return Math.floor((m + D / 3) / D) * D; };
const diwali = y => { for (let k = Math.floor((y - 2000) * 12.3685); ; k++) { const t = newMoon(k); if (t >= U(y, 10, 15) && t < U(y, 11, 15)) return Math.floor((t - D / 2) / D) * D; } };
const rows = []; const add = (name, t, len = D) => rows.push([t, t + len, name]);
for (let y = 2027; y <= 2030; y++) {
  add("New Year", U(y, 1, 1) - D / 2);
  for (const [n, m, d] of [["Valentine's Day", 2, 14], ["International Women's Day", 3, 8], ["Earth Day", 4, 22], ["May Day", 5, 1], ["11 September anniversary", 9, 11], ["International Day of Peace", 9, 21], ["Halloween", 10, 31], ["Christmas Eve", 12, 24], ["Christmas Day", 12, 25],
    ["National day: India", 1, 26], ["National day: Bangladesh", 3, 26], ["National day: Russia", 6, 12], ["National day: United States", 7, 4], ["National day: Pakistan", 8, 14], ["National day: Indonesia", 8, 17], ["National day: Brazil", 9, 7], ["National day: China and Nigeria", 10, 1]]) add(n, U(y, m, d));
  add("Easter", easter(y)); add("Orthodox Easter", orthodox(y)); add("Diwali", diwali(y));
  ["March equinox", "June solstice", "September equinox", "December solstice"].forEach((n, k) => add(n, Math.floor(season(y, k) / D) * D));
  for (const t of find("chinese", 1, 1, y)) add("Lunar New Year", moonDay(t)); for (const t of find("chinese", 8, 15, y)) add("Mid-Autumn Festival", moonDay(t - 14 * D) + 14 * D);
  for (const t of find("islamic-umalqura", 10, 1, y)) add("Eid al-Fitr", t); for (const t of find("islamic-umalqura", 12, 9, y)) add("Day of Arafah", t); for (const t of find("islamic-umalqura", 12, 10, y)) add("Eid al-Adha", t);
}
rows.sort((a, b) => a[0] - b[0]); const out = [];
for (const r of rows) { const p = out[out.length - 1]; if (p && r[0] < p[1]) p[2] += " + " + r[2]; else out.push(r); }   // two occasions on one day make one window
if (process.argv[2]) for (let y = 2027; y <= 2030; y++) console.error(y, "new moon", find("chinese", 1, 1, y).map(t => iso(newMoon(Math.round((t - newMoon(0)) / (29.530588861 * D))))).join(), "| seasons", [0, 1, 2, 3].map(k => iso(season(y, k))).join(" "));
console.log("begin,end,occasion"); out.forEach(r => console.log(iso(r[0]) + "," + iso(r[1]) + "," + r[2]));
