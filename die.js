// A die that spins on one corner like a top until it's pointed at or pressed. Then it pops up, rolls and lands. Drawn from a formula in a small shader, with no library. The number is picked first, by the browser's own generator, and the tumble ends on it.
{
  const fig = document.querySelector('#die'), can = fig.querySelector('canvas'), gl = can.getContext('webgl', { antialias: false, alpha: false }), still = matchMedia('(prefers-reduced-motion: reduce)');
  const VS = 'attribute vec2 a;void main(){gl_Position=vec4(a,0.,1.);}', FS = `precision highp float;
uniform vec2 S;uniform mat3 M;uniform float Z;
const vec3 L=vec3(-.622,-.415,.664);
float box(vec3 p){vec3 q=abs(p)-.92;return length(max(q,0.))+min(max(q.x,max(q.y,q.z)),0.)-.28;}
vec3 loc(vec3 p){return (p-vec3(0.,0.,Z))*M;}
float map(vec3 p){return box(loc(p));}
vec2 ball(vec3 o,vec3 d){vec3 c=o-vec3(0.,0.,Z);float b=dot(c,d),h=b*b-dot(c,c)+3.61;if(h<0.)return vec2(1.,-1.);h=sqrt(h);return vec2(max(0.,-b-h),-b+h);}
float dot2(vec2 p,vec2 c){return length(p-c);}
float pip(vec3 p){vec3 a=abs(p);vec2 u;float n;
 if(a.z>a.x&&a.z>a.y){u=p.xy;n=p.z>0.?1.:6.;}else if(a.y>a.x){u=p.xz;n=p.y<0.?2.:5.;}else{u=p.yz;n=p.x>0.?3.:4.;}
 float r=9.;vec2 s=vec2(.6,-.6);
 if(n==1.||n==3.||n==5.)r=dot2(u,vec2(0.));
 if(n>1.)r=min(r,min(dot2(u,s.xx),dot2(u,s.yy)));
 if(n>3.)r=min(r,min(dot2(u,s.xy),dot2(u,s.yx)));
 if(n==6.)r=min(r,min(dot2(u,vec2(.6,0.)),dot2(u,vec2(-.6,0.))));
 return smoothstep(.215,.195,r);}
float shade(vec3 p){vec2 b=ball(p,L);if(b.y<0.)return 1.;float t=max(b.x,.02),k=1.;for(int i=0;i<36;i++){float h=map(p+L*t);k=min(k,14.*h/t);t+=clamp(h,.02,.4);if(k<.01||t>b.y)break;}return clamp(k,0.,1.);}
vec3 pic(vec2 f){vec2 u=(f-.5*S)/S.y;
 vec3 o=vec3(2.4,-9.6,5.),w=normalize(vec3(.1,0.,1.55)-o),r=normalize(cross(w,vec3(0.,0.,1.))),v=cross(r,w),d=normalize(w*1.85+r*u.x+v*u.y);
 vec2 b=ball(o,d);float t=b.x;bool hit=false;
 if(b.y>0.)for(int i=0;i<56;i++){float h=map(o+d*t);if(h<.002){hit=true;break;}t+=h;if(t>b.y)break;}
 if(hit){vec3 p=o+d*t,q=loc(p);vec2 e=vec2(.002,0.);vec3 n=M*normalize(vec3(box(q+e.xyy)-box(q-e.xyy),box(q+e.yxy)-box(q-e.yxy),box(q+e.yyx)-box(q-e.yyx)));
  float l=max(0.,dot(n,L)),g=pow(max(0.,dot(reflect(d,n),L)),60.);vec3 c=mix(vec3(.16,.26,1.),vec3(1.,.955,.89),pip(q));
  float a=clamp(p.z*.3+.72,.78,1.);return c*(mix(.72,.86,pip(q))+.42*l+.1*max(0.,n.z))*a+vec3(1.,.86,.8)*(g*.35+.05*max(0.,n.z));}
 if(d.z<-.001){vec3 p=o-d*o.z/d.z;float s=shade(p),a=1.-.35*exp(-3.*max(0.,map(p)));vec3 c=mix(vec3(.9,.56,.38),vec3(1.,.8,.585),s)*a;return mix(c,vec3(.94,.55,.42),smoothstep(14.,46.,length(p)));}
 return vec3(.9,.42,.31);}
void main(){gl_FragColor=vec4(.5*(pic(gl_FragCoord.xy+vec2(.25,-.25))+pic(gl_FragCoord.xy+vec2(-.25,.25))),1.);}`;
  const sh = (t, s) => { const x = gl.createShader(t); gl.shaderSource(x, s); gl.compileShader(x); return x };
  let ok = false, uS, uM, uZ;
  if (gl) {
    const p = gl.createProgram(); gl.attachShader(p, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(p, sh(gl.FRAGMENT_SHADER, FS)); gl.linkProgram(p); ok = gl.getProgramParameter(p, gl.LINK_STATUS);
    if (ok) { gl.useProgram(p); gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW); const a = gl.getAttribLocation(p, 'a'); gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, 2, gl.FLOAT, false, 0, 0);[uS, uM, uZ] = ['S', 'M', 'Z'].map(n => gl.getUniformLocation(p, n)) }
  }
  // turning, with quaternions [x, y, z, w]
  const mul = ([a, b, c, d], [e, f, g, h]) => [d * e + a * h + b * g - c * f, d * f - a * g + b * h + c * e, d * g + a * f - b * e + c * h, d * h - a * e - b * f - c * g], inv = q => [-q[0], -q[1], -q[2], q[3]], unit = q => { const l = Math.hypot(...q); return q.map(x => x / l) };
  const turn = (ax, a) => { const l = Math.hypot(...ax) || 1, s = Math.sin(a / 2) / l; return [ax[0] * s, ax[1] * s, ax[2] * s, Math.cos(a / 2)] };
  const mat = ([x, y, z, w]) => [1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w), 2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w), 2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y)];   // by columns
  const P = Math.PI, up = { 1: [0, 0, 0, 1], 6: turn([1, 0, 0], P), 2: turn([1, 0, 0], -P / 2), 5: turn([1, 0, 0], P / 2), 3: turn([0, 1, 0], -P / 2), 4: turn([0, 1, 0], P / 2) };      // which way up shows each number
  const rand6 = () => { const b = new Uint8Array(1); do crypto.getRandomValues(b); while (b[0] >= 252); return b[0] % 6 + 1 };                  // 252 = 42 x 6, so every face is equally likely
  let q = mul(turn([0, 0, 1], .3), up[1]), lift = 0, roll = null, hold = null, raf = 0, spin = null, seen = false, over = false, last = 0, rest = 0;
  const point = turn([1, -1, 0], Math.acos(1 / Math.sqrt(3))), busy = () => document.documentElement.classList.contains('film-open');      // point: stood on one corner
  const top = s => { const a = s * 1.4, w = .1 + .03 * Math.sin(s * .9); return mul(turn([Math.cos(a), Math.sin(a), 0], w), mul(turn([0, 0, 1], s * 5.2), point)) };      // a quick spin, and a slow lean that goes round
  const twirl = () => { clearTimeout(rest); if (still.matches || roll || hold || spin) return; spin = { t: performance.now(), q }; ask() };
  const settle = () => { clearTimeout(rest); rest = setTimeout(() => { if (over || hold || can.matches(':focus-visible')) settle(); else twirl() }, 4500) };
  const draw = () => {
    raf = 0; if (spin && (busy() || performance.now() - last < 30)) return ask(); last = performance.now();      // about 30 pictures a second is plenty for the spin
    const w = can.clientWidth, h = can.clientHeight, d = Math.min(2, Math.max(1.5, devicePixelRatio || 1)); if (!w) return;
    if (can.width !== Math.round(w * d)) { can.width = Math.round(w * d); can.height = Math.round(h * d) }
    if (roll) {
      const u = Math.min(1, (performance.now() - roll.t) / 1500), e = 1 - (1 - u) ** 3, hop = u < .45 ? 4 * (u / .45) * (1 - u / .45) * 1.05 : u < .75 ? 4 * ((u - .45) / .3) * (1 - (u - .45) / .3) * .5 : 0;
      q = mul(turn(roll.ax, roll.a * (1 - e)), roll.end); lift = hop + roll.from * (1 - u) ** 3;
      if (u === 1) { q = roll.end; lift = 0; can.dataset.face = roll.n; roll = null; settle() }
    } else if (spin) {
      const s = (performance.now() - spin.t) / 1000, u = Math.min(1, s / 1.1), e = u * u * (3 - 2 * u); let b = top(s); if (b.reduce((n, x, i) => n + x * spin.q[i], 0) < 0) b = b.map(x => -x);
      q = u < 1 ? unit(spin.q.map((x, i) => x * (1 - e) + b[i] * e)) : b; lift = .5 * Math.sin(P * u);
    }
    const m = mat(q); gl.viewport(0, 0, can.width, can.height); gl.uniform2f(uS, can.width, can.height); gl.uniformMatrix3fv(uM, false, m); gl.uniform1f(uZ, .92 * (Math.abs(m[2]) + Math.abs(m[5]) + Math.abs(m[8])) + .28 + lift); gl.drawArrays(gl.TRIANGLES, 0, 3);
    if (roll || spin) ask();
  };
  const ask = () => { if (seen || !spin) raf ||= requestAnimationFrame(draw) };
  const go = () => {
    clearTimeout(rest); spin = null;
    const n = rand6(), end = unit(mul(turn([0, 0, 1], .15 + Math.random() * .5), up[n])); let d = unit(mul(q, inv(end))); if (d[3] < 0) d = d.map(x => -x);
    const a = 2 * Math.acos(Math.min(1, d[3])), ax = a > .01 ? d.slice(0, 3) : [Math.random() - .5, 1, .3];
    roll = { n, end, ax, a: a + 4 * P, t: still.matches ? -1e9 : performance.now(), from: lift }; ask();
  };
  if (!ok) can.remove();                       // the picture underneath stays
  else {
    can.hidden = false; can.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); if (!roll && !e.repeat) go() } }; new ResizeObserver(ask).observe(can); can.addEventListener('webglcontextlost', () => can.remove());
    can.onpointerdown = e => { if (e.button || roll) return; spin = null; hold = { x: e.clientX, y: e.clientY, far: 0 }; can.setPointerCapture(e.pointerId) };
    can.onpointermove = e => { if (!hold) return; const dx = e.clientX - hold.x, dy = e.clientY - hold.y; hold.x = e.clientX; hold.y = e.clientY; hold.far += Math.abs(dx) + Math.abs(dy); if (hold.far > 5) { q = unit(mul(turn([0, 0, 1], dx * .012), mul(turn([.97, .24, 0], dy * .012), q))); lift = Math.min(.5, lift + .05); ask() } };
    can.onpointerup = () => { if (hold) { hold = null; go() } }; can.onpointercancel = () => { if (hold) { hold = null; lift = 0; go() } };
    const pic = can.parentNode; pic.addEventListener('pointerenter', e => { if (e.pointerType === 'mouse') { over = true; if (spin) go() } }); pic.addEventListener('pointerleave', () => { over = false });
    still.addEventListener('change', () => { if (still.matches && spin) go(); else twirl() });
    new IntersectionObserver(e => { seen = e.at(-1).isIntersecting; ask() }).observe(can); twirl();
  }
}
