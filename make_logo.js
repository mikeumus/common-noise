// Writes the two still logos, from the same formula as logo.js.   node make_logo.js
//   media/logo.svg  cream dots on a blue tile, for places where it stands alone: profile pictures, home-screen icons, the README
//   media/mark.svg  dots only, for beside the name in the header, where it takes the colour of the text, and the letter gets a little more ink because it's small (on blue it needs more still)
const C = ['.........', '...###...', '..#####..', '.##...##.', '.##......', '.##...##.', '..#####..', '...###...', '.........'], H = (x, y, k) => { const v = Math.sin(x * 127.1 + y * 311.7 + k * 74.7) * 43758.5453; return v - Math.floor(v) };
for (const [file, extra] of [['logo', .25], ['mark', .17]]) {
let o = '';
for (let y = 1; y < 10; y++) for (let x = 1; x < 10; x++) {
  if (Math.min(x, 10 - x) + Math.min(y, 10 - y) < 4) continue;
  const n = v => +v.toFixed(2);
  o += `<circle cx="${n((x - .5) / .09)}" cy="${n((y - .5) / .09)}" r="${n((3.8 + .3 * H(x, y, 3)) * 11 / 9)}" opacity="${n(C[y - 1]?.[x - 1] === '#' ? .4 + H(x, y, 31) * .14 + extra : .25 + H(x, y, 32) * .15)}"/>`;
}
const dots = file === 'logo' ? `viewBox="-12 -12 124 124"><title>Common Noise</title><rect x="-12" y="-12" width="124" height="124" rx="24" fill="#2440ff"/><g fill="#fff3e4">${o}</g>` : `viewBox="0 0 100 100" fill="#1d0b26">${o}`;
require('fs').writeFileSync(`${__dirname}/media/${file}.svg`, `<svg xmlns="http://www.w3.org/2000/svg" ${dots}</svg>\n`);
}
