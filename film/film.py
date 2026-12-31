# SPDX-License-Identifier: MIT
"""Common Noise film: every frame is a pure function of time. blender -b --factory-startup -P film.py -- SCENE [--frames a,b,c | --part i/n] [--scale 50] [--loop]"""
import bpy, bmesh, json, math, os, random, sys
import numpy as np
from mathutils import Vector, Matrix, Euler
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import plan as P
A = sys.argv[sys.argv.index("--") + 1:]; NAME = A[0]; PL = P.plan()[NAME]; CUE = PL["cues"]; FPS = P.FPS; DUR = PL["frames"] / FPS
LOOP = "--loop" in A      # the page's map picture: 8 seconds that end where they began
if LOOP: PL = dict(PL, frames=8 * FPS); DUR = 8.0
opt = lambda k, d=None: A[A.index(k) + 1] if k in A else d
hexc = lambda h, a=1: tuple(((c / 12.92) if c <= .04045 else ((c + .055) / 1.055) ** 2.4) for c in (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))) + (a,)
SKYT, SKYB, PLUM, PLUM2, BONE, COB, HOT, INK = map(hexc, ("#f0654a", "#ffd2ae", "#3a1a44", "#63305f", "#fff3e4", "#2440ff", "#ff3d2e", "#1d0b26"))
FONT = os.path.join(bpy.utils.resource_path("LOCAL"), "datafiles", "fonts", "Inter.woff2")   # ships with Blender; SIL Open Font License
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene; COL = S.collection; rnd = random.Random(7)
ease = lambda x: (lambda u: u * u * (3 - 2 * u))(min(1, max(0, x)))
ramp = lambda t, a, b: ease((t - a) / (b - a))


# ---------------------------------------------------------------- materials (all fade into the horizon with distance)
HAZE = {"city": (45, 190), "map": (60, 230), "join": (45, 190)}.get(NAME, (400, 900))
def mat(name, col, rough=.75, emit=0, alpha=1, metal=0, windows=False, attr=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links
    N.clear(); out = N.new("ShaderNodeOutputMaterial"); b = N.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = col; b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    b.inputs["Emission Color"].default_value = col; b.inputs["Emission Strength"].default_value = emit; b.inputs["Alpha"].default_value = alpha
    if attr:
        a = N.new("ShaderNodeAttribute"); a.attribute_name = attr; L.new(a.outputs["Color"], b.inputs["Base Color"]); L.new(a.outputs["Color"], b.inputs["Emission Color"])
    if windows:
        g = N.new("ShaderNodeNewGeometry"); s = N.new("ShaderNodeSeparateXYZ"); L.new(g.outputs["Position"], s.inputs[0])
        ad = N.new("ShaderNodeMath"); L.new(s.outputs[0], ad.inputs[0]); L.new(s.outputs[1], ad.inputs[1])
        c = N.new("ShaderNodeCombineXYZ"); L.new(ad.outputs[0], c.inputs[0]); L.new(s.outputs[2], c.inputs[1])
        k = N.new("ShaderNodeTexBrick"); L.new(c.outputs[0], k.inputs["Vector"]); k.offset = 0
        for q, v in (("Color1", hexc("#ffc27a")), ("Color2", tuple(x * .55 for x in col[:3]) + (1,)), ("Mortar", col), ("Scale", 1.0), ("Mortar Size", .24), ("Bias", .45), ("Brick Width", .95), ("Row Height", 1.15), ("Mortar Smooth", 0)): k.inputs[q].default_value = v
        n = N.new("ShaderNodeSeparateXYZ"); L.new(g.outputs["Normal"], n.inputs[0]); mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"
        L.new(n.outputs[2], mx.inputs["Factor"]); ci = [i for i in mx.inputs if i.type == "RGBA"]; L.new(k.outputs["Color"], ci[0]); ci[1].default_value = tuple(min(1, x * 1.5) for x in col[:3]) + (1,)
        L.new([o for o in mx.outputs if o.type == "RGBA"][0], b.inputs["Base Color"])
    cam = N.new("ShaderNodeCameraData"); r = N.new("ShaderNodeMapRange"); L.new(cam.outputs["View Distance"], r.inputs[0])
    r.inputs[1].default_value, r.inputs[2].default_value, r.inputs[3].default_value, r.inputs[4].default_value = HAZE[0], HAZE[1], 0, .92
    e = N.new("ShaderNodeEmission"); e.inputs[0].default_value = hexc("#ffc39c"); mix = N.new("ShaderNodeMixShader")
    L.new(r.outputs[0], mix.inputs[0]); L.new(b.outputs[0], mix.inputs[1]); L.new(e.outputs[0], mix.inputs[2])
    L.new((mix if alpha == 1 else b).outputs[0], out.inputs[0])
    if alpha < 1: m.surface_render_method = "BLENDED"
    return m
M = dict(plum=mat("plum", PLUM), plum2=mat("plum2", PLUM2), bone=mat("bone", BONE, .5), cob=mat("cob", COB, .4, .35), link=mat("link", COB, .5, 1.6), pulse=mat("pulse", BONE, .5, 2.2), hot=mat("hot", HOT, .5, .5),
         ink=mat("ink", INK, .35), steel=mat("steel", hexc("#b9a9b4"), .3, 0, 1, .9), text=mat("text", INK, .9), white=mat("white", BONE, .9, .55), wA=mat("wA", PLUM, .8, windows=True), wB=mat("wB", PLUM2, .8, windows=True), wC=mat("wC", hexc("#8c3f5c"), .8, windows=True),
         gold=mat("gold", hexc("#ffb457"), .35, .15), glass=mat("glass", BONE, .6, .3, .28), field=mat("field", COB, .6, .55, .72, attr="Col"))


# ---------------------------------------------------------------- geometry helpers
def obj(name, bm, m, loc=(0, 0, 0), parent=None, smooth=False):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for x in (m if isinstance(m, (list, tuple)) else [m]): me.materials.append(M[x])
    if smooth: me.shade_smooth()
    o = bpy.data.objects.new(name, me); o.location = loc; o.parent = parent; COL.objects.link(o); return o
def box(sx, sy, sz, m, loc=(0, 0, 0), bev=0, parent=None):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    if bev: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bev, segments=4, profile=.5, affect="EDGES")
    return obj("box", bm, m, loc, parent, bool(bev))
def cyl(r, h, m, loc=(0, 0, 0), r2=None, seg=24, parent=None, rot=None):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h); o = obj("cyl", bm, m, loc, parent)
    if rot: o.rotation_euler = rot
    return o
def ball(r, m, loc=(0, 0, 0), parent=None, sub=2):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r); return obj("ball", bm, m, loc, parent, True)
def empty(loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new("e", None); o.location = loc; o.parent = parent; COL.objects.link(o); return o
def text(s, size, m="text", loc=(0, 0, 0), rot=(math.pi / 2, 0, 0), align="CENTER", ext=0, parent=None):
    c = bpy.data.curves.new("t", "FONT"); c.body = s; c.size = size; c.align_x = align; c.align_y = "CENTER"; c.extrude = ext; c.offset = size * .013; c.font = bpy.data.fonts.load(FONT, check_existing=True)
    c.materials.append(M[m]); o = bpy.data.objects.new("t", c); o.location = loc; o.rotation_euler = rot; o.parent = parent; COL.objects.link(o); return o
def line(pts, r, m):
    c = bpy.data.curves.new("l", "CURVE"); c.dimensions = "3D"; c.bevel_depth = r; c.bevel_resolution = 2; s = c.splines.new("POLY"); s.points.add(len(pts) - 1)
    for p, q in zip(s.points, pts): p.co = (*q, 1)
    c.materials.append(M[m]); o = bpy.data.objects.new("l", c); COL.objects.link(o); return o
def show(o, v): o.hide_render = not v


# ---------------------------------------------------------------- world, light, camera
w = bpy.data.worlds.new("w"); S.world = w; w.use_nodes = True; N, L = w.node_tree.nodes, w.node_tree.links; N.clear()
tc = N.new("ShaderNodeTexCoord"); sp = N.new("ShaderNodeSeparateXYZ"); cr = N.new("ShaderNodeValToRGB"); bg = N.new("ShaderNodeBackground"); wo = N.new("ShaderNodeOutputWorld")
L.new(tc.outputs["Window"], sp.inputs[0]); L.new(sp.outputs[1], cr.inputs[0]); L.new(cr.outputs[0], bg.inputs[0]); L.new(bg.outputs[0], wo.inputs[0])
cr.color_ramp.elements[0].position = .3; cr.color_ramp.elements[0].color = SKYB; cr.color_ramp.elements[1].position = 1; cr.color_ramp.elements[1].color = SKYT; bg.inputs[1].default_value = .85
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sun.data.energy = 3.4; sun.data.color = (1, .82, .62); sun.data.angle = .03; sun.rotation_euler = Euler((math.radians(58), 0, math.radians(-52))); COL.objects.link(sun)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); COL.objects.link(cam); S.camera = cam; cam.data.clip_end = 1000
def look(pos, tgt, lens=35):
    cam.location = pos; cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat("-Z", "Y").to_euler(); cam.data.lens = lens
def path(t, keys):
    for a, b in zip(keys, keys[1:]):
        if t <= b[0]:
            u = ease((t - a[0]) / (b[0] - a[0])); f = lambda i: Vector(a[i]).lerp(Vector(b[i]), u); look(f(1), f(2), a[3] + (b[3] - a[3]) * u); return
    look(*keys[-1][1:])


# ---------------------------------------------------------------- shared set: city with mesh nodes
def city(windows=True):
    r = random.Random(11); bms = [bmesh.new() for _ in range(3)]; roofs = {}
    for i in range(-22, 23):
        for j in range(-22, 23):
            if (i % 5 == 3 or j % 6 == 4) and (i, j) != (0, 0): continue
            h = 10 if (i, j) == (0, 0) else r.uniform(2.5, 8.6) * (1.5 if r.random() < .07 and abs(i) + abs(j) > 5 else 1); sx, sy = r.uniform(3.1, 4), r.uniform(3.1, 4); x, y = i * 4.4, j * 4.4
            bm = bms[r.randrange(3)]
            for (a, b, c, d) in [(sx, sy, h, h / 2)] + ([(1, .8, .6, h + .3)] if r.random() < .5 and (i, j) != (0, 0) else []):
                v = bmesh.ops.create_cube(bm, size=1)["verts"]; bmesh.ops.scale(bm, vec=(a, b, c), verts=v); bmesh.ops.translate(bm, vec=(x, y, d), verts=v)
            roofs[(i, j)] = (x, y, h)
    for bm, m in zip(bms, ("wA", "wB", "wC")): obj("city", bm, m)
    box(900, 900, .1, "plum", (0, 0, -.05)); return roofs
def node(loc, k=1.0):
    x, y, z = loc; cyl(.05 * k, 1.6 * k, "steel", (x, y, z + .8 * k), seg=8); box(.5 * k, .34 * k, .7 * k, "bone", (x, y, z + 1.2 * k), .06 * k); cyl(.035 * k, 1.3 * k, "ink", (x, y, z + 2.2 * k), .02 * k, 8); ball(.09 * k, "link", (x, y, z + 2.9 * k))
    return Vector((x, y, z + 2.9 * k))
def network(roofs, count=22, k=1.6):
    r = random.Random(4); hero = Vector((0, 0, 12.2)); cand = [q for q in roofs if 3 < math.hypot(*q) < 17]; r.shuffle(cand); pts = [hero]
    for q in cand:
        p = Vector(roofs[q])
        if len(pts) <= count and all((p.xy - o.xy).length > 13 for o in pts): pts.append(node(p, k))
    links = []
    for i, a in enumerate(pts):
        for j in sorted(range(len(pts)), key=lambda j: (pts[j] - a).length)[1:4]:
            if (j, i) not in [l[0] for l in links] and (i, j) not in [l[0] for l in links]:
                b = pts[j]; n = 24; lift = (b - a).length * .16; arc = [a.lerp(b, s / n) + Vector((0, 0, 4 * lift * (s / n) * (1 - s / n))) for s in range(n + 1)]
                links.append(((i, j), line(arc, .07, "link"), arc, ball(.26, "pulse"), r.random(), min((a - hero).length, (b - hero).length)))
    return links
def play(links, t, t0):
    for (_, o, arc, p, ph, d) in links:
        g = ramp(t, t0 + d * .035, t0 + d * .035 + 1.1); show(o, g > 0); o.data.bevel_factor_end = max(.001, g); show(p, g >= 1)
        u = (t * (.5 if LOOP else .45) + ph) % 1 * (len(arc) - 1); i = int(u); p.location = arc[i].lerp(arc[min(i + 1, len(arc) - 1)], u - i)
def device(z=10, y=-1.1):
    """The hero radio on its roof: case, small screen, antenna."""
    e = empty((0, y, z)); box(2.2, 1.1, .08, "steel", (0, 0, .04), .02, e); box(1.0, .42, 1.5, "bone", (0, 0, .85), .09, e); box(.74, .03, .5, "ink", (0, -.215, 1.18), 0, e)
    cyl(.07, .16, "gold", (.3, 0, 1.67), parent=e); cyl(.055, 1.7, "ink", (.3, 0, 2.5), .04, parent=e); ball(.055, "ink", (.3, 0, 3.36), e)
    for i in range(3): cyl(.045, .03, "plum2", (-.22 + .22 * i, -.22, .62), parent=e, rot=(math.pi / 2, 0, 0))
    px = [box(.034, .012, .034, "pulse", (-.32 + .058 * i, -.236, .98 + .058 * j), 0, e) for i in range(12) for j in range(8)]
    return e, px
def flicker(px, t):
    r = random.Random(int(t * 10)); lv = [r.randrange(1, 8) for _ in range(12)]
    for k, o in enumerate(px): show(o, k % 8 < lv[k // 8] and r.random() < .92)
def hiss(n, c, rad):
    dots = [ball(.022, "white", sub=1) for _ in range(n)]
    def go(t, amt=1.0):
        r = random.Random(int(t * 12) * 31 + 5)
        for i, d in enumerate(dots):
            v = Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1))).normalized() * rad * r.random() ** .5; d.location = Vector(c) + v; show(d, r.random() < .75 * amt)
    return go


# ---------------------------------------------------------------- scenes: each returns frame(t)
def sc_city():
    links = network(city()); _, px = device(); h = hiss(170, (.3, -1.1, 12.7), 1.5); m0 = CUE["mesh"][0]
    keys = [(0, (2.2, -5.6, 12.6), (.1, -1, 11.9), 42), (m0 - .9, (1.2, -7.2, 12.5), (.1, -1, 11.9), 42), (m0 + 3.2, (-22, -44, 31), (0, 4, 8), 32), (DUR, (-32, -40, 36), (2, 4, 6), 32)]
    def f(t): path(t, keys); flicker(px, t); h(t, 1 - ramp(t, m0, m0 + 1.5)); play(links, t, m0 + .6)
    return f

def sc_coins():
    box(200, 200, .1, "bone", (0, 0, -.05)).data.materials[0] = mat("floor", hexc("#ffd9ba"), .9)
    e = empty((-1.5, .6, .35)); box(8.5, 5.6, .16, "cob", (0, 0, 0), .06, e); box(1.5, 1.5, .16, "steel", (-1, .2, .16), .03, e); box(1.2, 1.0, .12, "ink", (1.2, .9, .14), .02, e)
    for i in range(20):
        for j in range(2): box(.09, .09, .5, "gold", (-3.6 + .27 * i, 2.35 + .27 * j, .3), 0, e)
    for i in range(3): box(1.35, 1.2, 1.05, "steel", (3.75, -1.8 + 1.65 * i, .6), .04, e)
    for i in range(2): box(.75, .55, .24, "steel", (-2.9 + 1.7 * i, -2.65, .18), .03, e)
    rng = np.random.default_rng(20261226); bits = rng.integers(0, 2, (400, 200)); cs = bits.sum(1); coins = []
    for k in range(200):
        bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=28, radius1=.215, radius2=.215, depth=.06)
        for fc in bm.faces: fc.material_index = 0 if fc.normal.z > .5 else 1 if fc.normal.z < -.5 else 2
        coins.append(obj("coin", bm, ["cob", "white", "gold"], (-6.4 + .5 * (k % 20), 3.2, 7.1 - .5 * (k // 20))))
    lab = text("", 1.05, "text", (5.9, 3.2, 6.7), align="LEFT"); text("ones out of 200", .5, "text", (5.9, 3.2, 5.85), align="LEFT")
    lo, W = 80, 2; bars = [box(.3, .5, 1, "cob", (5.98 + .34 * i, 3.2, 0)) for i in range(20)]; box(7, .5, .04, "text", (9.2, 3.2, 1.58))
    for v in (80, 100, 120): text(str(v), .42, "text", (5.98 + .34 * (v - lo) / W - .17, 2.9, 1.25))
    a, b = CUE["coins"]; t1 = a + 3.4; ticks = [t1]
    while ticks[-1] < DUR + 1: ticks.append(ticks[-1] + (1.0 if len(ticks) < 4 else max(.05, .5 * .8 ** (len(ticks) - 4))))
    def f(t):
        n = sum(x <= t for x in ticks); path(t, [(0, (-7, -7, 5.4), (-2, .5, .6), 35), (a + 1.6, (-6, -8.5, 6.4), (-1.6, .6, .8), 35), (t1 + .1, (2.0, -16.2, 6.1), (2.2, 2, 4.1), 30), (DUR, (2.7, -15.6, 5.8), (2.7, 2, 4.0), 30)])
        up = ramp(t, a + 1.4, a + 3.0); cur = bits[n]; prev = bits[n - 1] if n else bits[0]; last = ticks[n - 1] if n else -9; gap = (ticks[n] - last) if n else 1; u = min(1, (t - last) / min(.45, gap * .8))
        for k, o in enumerate(coins):
            z = 7.1 - .5 * (k // 20); s = ease((up * 1.6 - (k % 37) / 62)); o.location = Vector((-2.5, .8, .6)).lerp(Vector((-6.4 + .5 * (k % 20), 3.2, z)), s); show(o, s > .01)
            side = prev[k] + (cur[k] - prev[k]) * ease(u); spin = 0 if u >= 1 or cur[k] == prev[k] else 0; o.rotation_euler = (math.pi / 2 + math.pi * side + spin, 0, 0)
        show(lab, n > 0); lab.data.body = str(int(cs[n])) if n else ""
        hist = np.bincount(np.clip((cs[1:n + 1] - lo) // W, 0, 19), minlength=20) if n else np.zeros(20)
        for o, v in zip(bars, hist): hgt = v * min(.42, 3.6 / max(1, hist.max())); show(o, v > 0); o.scale = (1, 1, max(.01, hgt)); o.location.z = 1.6 + hgt / 2
    return f

def sc_globe():
    g = empty(); ball(3, "plum", parent=g, sub=6); pts = []
    for ln in open("/usr/share/zoneinfo/zone.tab"):
        if ln[0] == "#": continue
        c = ln.split("\t")[1]; k = max(c.rfind("+"), c.rfind("-")); dms = lambda s, d: (1 if s[0] == "+" else -1) * (int(s[1:1 + d]) + int(s[1 + d:3 + d]) / 60)
        la, lo = math.radians(dms(c[:k], 2)), math.radians(dms(c[k:], 3)); pts.append(Vector((math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la))))
    dots = [ball(.04, "white", p * 3.02, g, 2) for p in pts]; rings = [cyl(.055, .012, "link", p * 3.03, parent=g) for p in pts[::3]]
    for o, p in zip(rings, pts[::3]): o.rotation_euler = p.to_track_quat("Z", "Y").to_euler()
    ring = empty(); ring.rotation_euler = (math.radians(16), math.radians(-12), 0); blocks = []; n = 30
    for i in range(n):
        a = math.tau * i / n; q = empty((4.5 * math.cos(a), 4.5 * math.sin(a), 0), ring); q.rotation_euler = (0, 0, a); blocks.append((q, box(.42, .52, .42, "bone" if i % 3 else "gold", (0, 0, 0), .06, q), cyl(.05, .5, "ink", (0, .47, 0), seg=8, parent=q, rot=(math.pi / 2, 0, 0))))
    def f(t):
        look((0, -15.5, 3.0 - .1 * t), (0, 0, .05), 40); g.rotation_euler = (0, 0, math.radians(-105 - 11 * t)); beat = math.exp(-5 * (t % 1))
        for o in dots: o.scale = (1 + .7 * beat,) * 3
        for o in rings: s = 1 + 3.2 * (t % 1); o.scale = (s, s, 1); show(o, t % 1 < .55)
        for i, (q, b, c) in enumerate(blocks):
            s = ramp(t, .5 + i * .17, .9 + i * .17); q.scale = (max(.001, s),) * 3; show(b, s > 0); show(c, s > 0)
        ring.rotation_euler[2] = .12 * t - 2.2
    return f

def sc_map():
    roofs = city(); links = network(roofs); n = 46; step = 2.6; r = random.Random(3)
    xy = np.array([((i - n / 2 + .5) * step, (j - n / 2 + .5) * step) for i in range(n) for j in range(n)]); hills = [(r.uniform(-45, 45), r.uniform(-40, 45), r.uniform(7, 15), r.uniform(4, 9.5), r.uniform(0, 6)) for _ in range(9)]
    bm = bmesh.new(); cube = [(-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5)]; s = step * .8
    for x, y in xy:
        v = [bm.verts.new((x + a * s, y + b * s, 0)) for a, b in cube]; bm.faces.new(v)
    o = obj("field", bm, "field"); me = o.data; me.color_attributes.new("Col", "FLOAT_COLOR", "POINT"); c0, c1, c2 = (np.array(c[:3]) for c in (COB, hexc("#ff8a5c"), HOT))
    def f(t):
        if LOOP: a = math.tau * t / DUR; look((-24 + 2.6 * math.sin(a), -51.5 - 1.2 * math.cos(a), 37 + .9 * math.cos(a)), (1, 3, 8.5), 32); play(links, t + 9, 0); t += 20
        else: path(t, [(0, (-36, -44, 40), (0, 2, 8), 32), (DUR, (-14, -58, 34), (2, 4, 9), 32)]); play(links, t + 9, 0)
        z = np.zeros(len(xy))
        for x, y, w_, h, ph in hills: z += h * (1 + .22 * math.sin((math.tau / 4 if LOOP else 1.7) * t + ph)) * np.exp(-((xy[:, 0] - x) ** 2 + (xy[:, 1] - y) ** 2) / (2 * w_ * w_))
        d = np.hypot(xy[:, 0], xy[:, 1]); grow = np.clip((t * 34 - d) / 16, 0, 1); u = np.clip(z / 11, 0, 1)[:, None]; col = np.where(u < .5, c0 + (c1 - c0) * u * 2, c1 + (c2 - c1) * (u * 2 - 1))
        Z = 14.2 + z * .8 * grow; Z = np.where((grow > .02) & (z > 2.2), Z, -5); co = np.empty((len(xy) * 4, 3)); me.vertices.foreach_get("co", co.ravel()) if False else None
        flat = np.empty(len(xy) * 12); me.vertices.foreach_get("co", flat); flat = flat.reshape(-1, 3); flat[:, 2] = np.repeat(Z, 4); me.vertices.foreach_set("co", flat.ravel())
        me.color_attributes["Col"].data.foreach_set("color", np.hstack([np.repeat(col, 4, 0), np.ones((len(xy) * 4, 1))]).ravel()); me.update()
    return f

def sc_die():
    box(200, 200, .1, "bone", (0, 0, -.05)).data.materials[0] = mat("floor", hexc("#ffd9ba"), .9); d = empty(); box(2.4, 2.4, 2.4, "cob", (0, 0, 0), .28, d)
    face = {1: (0, 0, 1), 6: (0, 0, -1), 2: (0, -1, 0), 5: (0, 1, 0), 3: (1, 0, 0), 4: (-1, 0, 0)}; pip = {1: [(0, 0)], 2: [(-1, -1), (1, 1)], 3: [(-1, -1), (0, 0), (1, 1)], 4: [(-1, -1), (1, 1), (-1, 1), (1, -1)], 5: [(-1, -1), (1, 1), (-1, 1), (1, -1), (0, 0)], 6: [(-1, -1), (1, 1), (-1, 1), (1, -1), (-1, 0), (1, 0)]}
    for v, nrm in face.items():
        nv = Vector(nrm); q = nv.to_track_quat("Z", "Y")
        for a, b in pip[v]: o = cyl(.2, .05, "white", nv * 1.2 + q @ Vector((a * .6, b * .6, 0)), parent=d); o.rotation_euler = q.to_euler()
    r = random.Random(9); src = [(Vector((11 * math.cos(a), 11 * math.sin(a) + 1, r.uniform(1, 8))), r.random()) for a in [math.tau * i / 26 for i in range(26)]]; sp_ = [[ball(.13, r.choice(["cob", "hot", "plum2", "gold", "white"])) for _ in range(9)] for _ in src]
    t1 = 1.7
    def f(t):
        u0 = ease((t - 1.6) / 1.4); look((3.4 - .3 * t, -14.5 + 3.2 * u0, 5.6 - .5 * u0), (0, 0, 3.5 - 1.7 * u0), 36); s = ramp(t, .5, t1); u = max(0, t - t1); T = 1.5; k = min(1, u / T)
        z = 5.2 - 4.0 * min(1, (u / .55) ** 2) if u < .55 else 1.2 + 1.5 * max(0, 1 - ((u - .82) / .27) ** 2) if u < 1.09 else 1.2 + .3 * max(0, 1 - ((u - 1.24) / .15) ** 2) if u < 1.39 else 1.2
        d.scale = (max(.001, s),) * 3; spin = (1 - ease(k)) if u else 1; d.rotation_euler = (spin * 9 + (0 if u else -t * 2 + t1 * 2), spin * 5, .5 + spin * 3); d.location = (0, 0, z + (.35 if 0 < u < T * .8 else 0))
        for (p, ph), ls in zip(src, sp_):
            for i, o in enumerate(ls):
                v = (t * 1.05 + ph * .5 + i * .11); v = v if v < 1.9 else 9; x = (v % 1) if v < 2 else 1; show(o, t < t1 + .15 and x < .97); o.location = p.lerp(Vector((0, 0, 5.2)), x ** 1.6)
    return f

def sc_test():
    box(300, 300, .1, "bone", (0, 0, -.05)).data.materials[0] = mat("floor", hexc("#ffd9ba"), .9); n = 120; tr = [box(.11, .11, 1, "plum2") for _ in range(n)]
    frame = [line([(-1.6, 0, .2), (1.6, 0, .2), (1.6, 0, 4.4), (-1.6, 0, 4.4), (-1.6, 0, .2)], .05, "cob")]
    data = [("The project's own\nwindows", 5.82), ("Earthquakes,\nreading surges", -1.71), ("Market\nevents", -.09), ("News\ntone", -.31), ("TV\nbreaking news", -.59), ("UK power\nsurges", .01), ("Worldwide\nWikipedia", -.52)]
    e = empty((0, 34, 6.2)); box(21, .5, 2 * 1.96, "glass", (0, .4, 0), 0, e); box(21, .08, .05, "text", (0, 0, 0), 0, e); text("expected range if nothing is going on", .6, "text", (10.3, .1, 1.6), align="RIGHT", parent=e); bs = []
    for i, (l, v) in enumerate(data):
        x = -8.7 + 2.9 * i; b = box(1.5, .9, 1, "hot" if i == 0 else "cob", (x, 0, 0), 0, e); L_ = text(l, .53, "text", (x, -.1, -3.75), parent=e); V = text("%+.2f" % v if abs(v) > .005 else "0.01", .95, "text", (x, -.5, (v + .7) if v > 0 else (v - .65)), parent=e); bs.append((b, v, V, L_))
    text("How far from chance: combined score, 421 of their windows and 3,054 others", .68, "text", (.9, 0, 7.75), parent=e)
    k = empty((34, 34, 5.6)); box(6.4, .25, 8, "white", (0, 0, 0), .12, k); text("The rules", .95, "text", (0, -.2, 2.9), parent=k)
    for i, wd in enumerate((4.4, 4.0, 4.6, 3.2)): box(wd, .06, .2, "plum2", ((wd - 4.6) / 2, -.16, 1.6 - .65 * i), 0, k)
    lk = empty((0, -.55, -2.2), k); box(2.1, .8, 1.7, "gold", (0, 0, 0), .16, lk); cyl(.2, .2, "ink", (0, -.36, .1), parent=lk, rot=(math.pi / 2, 0, 0)); sh = line([(.62 * math.cos(a), 0, .75 + .85 * math.sin(a)) for a in np.linspace(0, math.pi, 25)] + [(-.62, 0, 0)], .15, "steel"); sh.parent = lk
    c3, c4, cw = CUE["test3"][0], CUE["test4"][0], CUE["why"][0]; c2 = CUE["test2"][0]
    def f(t):
        path(t, [(0, (-2, -11, 4.2), (0, 0, 2.2), 32), (c2 + 1.5, (2, -12, 4.4), (0, 0, 2.4), 32), (c3 + .1, (0, 10.4, 8.0), (0, 34, 7.75), 34), (cw - .3, (.3, 10.8, 8.0), (.1, 34, 7.75), 34), (cw + 1.5, (31.5, 17, 6.4), (34, 34, 5.3), 34), (DUR, (32.4, 18.2, 6.2), (34, 34, 5.3), 34)])
        r = random.Random(int(t * 8)); 
        for i, o in enumerate(tr): h = max(.1, 2 + r.gauss(0, .55)); o.location = ((i - n / 2) * .2, 0, h / 2 + .1); o.scale = (1, 1, h); show(o, t < c3)
        for o in e.children: show(o, t > c2 + 1.6)
        for o in k.children_recursive: show(o, t > c4)
        frame[0].location.x = 3.6 * math.sin(t * .9 - 1.0); show(frame[0], t < c3)
        for i, (b, v, V, L_) in enumerate(bs):
            g = ramp(t, c3 + .3, c3 + 1.5) if i == 0 else ramp(t, c4 + .1 + .16 * i, c4 + .7 + .16 * i); h = v * g; b.scale.z = max(.02, abs(h)); b.location.z = h / 2; show(b, g > 0); show(V, g > .98); show(L_, g > 0)
        sh.location.z = .55 * (1 - ramp(t, cw + 2.6, cw + 3.0))
    return f

def sc_join():
    links = network(city()); e, px = device(); q = empty((-1.75, -1.1, 10)); box(1.5, 1.05, .5, "hot", (0, 0, .3), .08, q); box(.5, .04, .16, "steel", (-.3, -.53, .3), 0, q); box(.3, .04, .16, "steel", (.35, -.53, .3), 0, q); led = ball(.045, "pulse", (.6, -.54, .42), q)
    line([(-1.0, -1.3, 10.3), (-.8, -1.55, 10.12), (-.55, -1.5, 10.1), (-.35, -1.33, 10.25)], .035, "ink")
    ti = text("Common Noise", 9, "white", (0, 60, 33), ext=.5); c = CUE["end"][0]
    def f(t):
        path(t, [(0, (-.6, -6.8, 12.7), (-.7, -1, 11.1), 40), (c - 1.9, (-1.4, -7.6, 12.4), (-.7, -1, 11.4), 40), (c + .9, (0, -46, 25), (0, 8, 19.5), 34), (DUR, (0, -48, 25.4), (0, 8, 19.7), 34)])
        flicker(px, t); show(led, t % 1 < .5); play(links, t + 8, 0); u = ramp(t, c - .9, c + .7); ti.location.z = 12 + 21 * u; show(ti, u > 0)
    return f


F = globals()["sc_" + NAME](); R = S.render; R.engine = "BLENDER_EEVEE"; S.eevee.taa_render_samples = 24
try: S.eevee.use_raytracing = False
except AttributeError: pass
S.view_settings.view_transform = "Standard"; R.resolution_x, R.resolution_y, R.resolution_percentage = 1920, 1080, int(opt("--scale", 100)); R.image_settings.file_format = "JPEG"; R.image_settings.quality = 94
out = opt("--out", H + "/build/frames/" + NAME); os.makedirs(out, exist_ok=True)
if opt("--frames"): fr = [int(x) for x in opt("--frames").split(",")]
else: i, n_ = map(int, opt("--part", "0/1").split("/")); fr = range(i, PL["frames"], n_)
import time
for k in fr:
    p = "%s/%05d.jpg" % (out, k)
    if os.path.exists(p) and not opt("--frames"): continue
    t0 = time.time(); F(k / FPS)
    if opt("--cam"): c = [float(x) for x in opt("--cam").split(",")]; look(c[:3], c[3:6], c[6])
    if opt("--size"): R.resolution_x, R.resolution_y = map(int, opt("--size").split("x"))
    if "--clean" in A:      # the page's hero: no specks and an empty screen (hero.js draws those), and where things are, as fractions of the picture
        from bpy_extras.object_utils import world_to_camera_view as see
        bpy.context.view_layer.update(); at = lambda v: (lambda q: [round(q.x, 4), round(1 - q.y, 4)])(see(S, cam, Vector(v)))
        for o in COL.objects:
            if o.type == "MESH" and o.data.materials and o.data.materials[0].name.split(".")[0] in ("white", "pulse"): show(o, False)
        tips = [at(o.matrix_world.translation) for o in COL.objects if not o.hide_render and o.type == "MESH" and o.data.materials and o.data.materials[0].name.split(".")[0] == "link"]
        print("PLACES", json.dumps(dict(tip=at((.3, -1.1, 13.36)), hiss=at((.3, -1.1, 12.7)), hiss_r=at((1.8, -1.1, 12.7)), screen=[at((x, -1.336, z)) for x, z in ((-.36, 11.42), (.36, 11.42), (.36, 10.94), (-.36, 10.94))], nodes=[t for t in tips if -.02 < t[0] < 1.02 and 0 < t[1] < 1])))
    R.filepath = p; bpy.ops.render.render(write_still=True); print("FRAME", NAME, k, "%.2fs" % (time.time() - t0), flush=True)
