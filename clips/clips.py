# Style test clips (Dec 10): 10 s trebuchet firings in each reference channel's style, a combined Lodestone
# style, and the Lenny-style frozen-time build. Uses the v2 machine (world/treb2.py) and real physics (world/trebsim.py).
#   LODESTONE_ENGINE=EEVEE blender -b -P clips/clips.py -- <assets> <out> <clip> <res_pct> <f0> <f1>
# Writes <out>/<clip>_meta.json: per-frame screen positions (stone, tip, box, target, the whole predicted arc),
# event frames (trigger, release, apex, impact) and the throw stats, for the overlay and sound passes.
import os, sys, math, random, json
os.environ["LODESTONE_ASPECT"] = "16x9"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "short")); sys.path.insert(0, os.path.join(HERE, "..", "world")); sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils import Vector, Matrix, Quaternion
from bpy_extras.object_utils import world_to_camera_view
import warwolf2 as S
import treb2 as T2
import trebsim as TS
F, K, PP, SC, W = S.F, S.K, S.PP, S.SC, S.W
FPS = 24; N = 240
SIM = TS.Treb()
_RES = None


def sim():
    """The throw, simulated once and cached on disk (it takes a minute or two)."""
    global _RES
    if _RES is None:
        import pickle
        cache = os.path.join(HERE, "_sim_cache.pkl")
        if os.path.exists(cache): _RES = pickle.load(open(cache, "rb"))
        else: _RES = SIM.run(T=7.5); pickle.dump(_RES, open(cache, "wb"))
    return _RES


# ---------------------------------------------------------------- time
def make_warp(speed_keys, t_start):
    """speed_keys: [(sim_t, speed)] smoothly blended (cosine) -> frame index -> sim seconds. t_start may be negative
    (the machine holds cocked until sim time 0, the moment the pin is pulled)."""
    ks = sorted(speed_keys)
    def sp(t):
        if t <= ks[0][0]: return ks[0][1]
        for (a, va), (b, vb) in zip(ks, ks[1:]):
            if t <= b: u = (t - a) / (b - a); u = 0.5 - 0.5 * math.cos(math.pi * u); return va + (vb - va) * u
        return ks[-1][1]
    out, t = [], t_start
    for i in range(N + 4): out.append(t); t += sp(t) / FPS
    return lambda i: out[max(0, min(i, len(out) - 1))]


def frame_of(warp, ts):
    for i in range(N + 3):
        if warp(i) >= ts: return i + 1
    return N + 1


# ---------------------------------------------------------------- places
def wall_target():
    """A point on the face of the curtain wall that faces the siege camp."""
    cx, cy, a = SC.CRAG
    def P(u, v): return Vector((cx + u * math.cos(a) - v * math.sin(a), cy + u * math.sin(a) + v * math.cos(a)))
    p = P(15, -20); n = (P(15.5, -20.8) - p).normalized()
    z = K.height(p.x, p.y) - 2 + 4.0
    return Vector((p.x, p.y, z)), n


def place_machine(target, toward=(0, 0)):
    rel = sim()["release"]; d = (Vector(toward) - target.to_2d()).normalized(); rng = 100.0
    for _ in range(5):
        p = target.to_2d() + d * rng; zg = K.height(p.x, p.y); rng, _t = TS.range_to(rel, target.z - zg)
    p = target.to_2d() + d * rng
    return Vector((p.x, p.y, K.height(p.x, p.y))), rng


def relight(elev=24, az=None, energy=None):
    for o in bpy.data.objects:
        if o.type == "LIGHT" and o.data.type == "SUN":
            r = o.rotation_euler; r.x = math.radians(90 - elev)
            if az is not None: r.z = math.radians(az)
            if energy is not None: o.data.energy = energy


# ---------------------------------------------------------------- camera rig
class Rig:
    """Camera keyed every frame from keys (sec, pos, aim, lens, roll_deg[, "lin"]). pos/aim are callables
    frame->world Vector (so a key can ride the stone) or tuples in the MACHINE frame. Catmull-Rom through keys."""
    def __init__(self, M):
        self.M = M; cd = bpy.data.cameras.new("cam"); self.cam = bpy.data.objects.new("cam", cd)
        bpy.context.collection.objects.link(self.cam); F.sc.camera = self.cam
        self.cam.rotation_mode = "QUATERNION"; cd.clip_start = 0.1; cd.clip_end = 2000
        F.sc.render.resolution_x, F.sc.render.resolution_y = 1920, 1080

    def res(self, spec, f):
        if callable(spec): return Vector(spec(f))
        return self.M.root.matrix_world @ Vector(spec)

    def key(self, keys, dof=None, fa=1, fb=N):
        cd = self.cam.data; self.cuts = getattr(self, "cuts", set())
        if fb < N: self.cuts.add(fb)
        kf = [(1 + k[0] * FPS,) + tuple(k[1:]) for k in keys]
        if dof: cd.dof.use_dof = True; cd.dof.aperture_fstop = dof
        for f in range(fa, fb + 1):
            i = 0
            for j in range(len(kf) - 1):
                if kf[j][0] <= f: i = j
            a, b = kf[i], kf[i + 1]; u = max(0.0, min(1.0, (f - a[0]) / max(1e-6, b[0] - a[0])))
            ue = u if (len(a) > 5 and a[5] == "lin") else u * u * (3 - 2 * u)
            def cr(idx):
                P = [self.res(kf[max(0, min(len(kf) - 1, j))][idx], f) for j in (i - 1, i, i + 1, i + 2)]
                t = ue; t2, t3 = t * t, t * t * t
                return 0.5 * ((2 * P[1]) + (-P[0] + P[2]) * t + (2 * P[0] - 5 * P[1] + 4 * P[2] - P[3]) * t2 + (-P[0] + 3 * P[1] - 3 * P[2] + P[3]) * t3)
            pos, aim = cr(1), cr(2)
            lens = a[3] + (b[3] - a[3]) * ue; roll = a[4] + (b[4] - a[4]) * ue
            d = (aim - pos).normalized(); q = d.to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), math.radians(roll))
            self.cam.location = pos; self.cam.rotation_quaternion = q; cd.lens = lens
            self.cam.keyframe_insert("location", frame=f); self.cam.keyframe_insert("rotation_quaternion", frame=f)
            cd.keyframe_insert("lens", frame=f)
            if dof: cd.dof.focus_distance = (aim - pos).length; cd.keyframe_insert("dof.focus_distance", frame=f)
        for idb in (self.cam, cd):
            for fc in K._fcurves(idb):
                for kp in fc.keyframe_points: kp.interpolation = "CONSTANT" if int(round(kp.co.x)) in self.cuts else "LINEAR"


# ---------------------------------------------------------------- the throw, with impact
def dust_mat():
    """Impact dust as a soft volume (noise-shaped, warm stone colour); density is keyed per puff to thin out."""
    m = bpy.data.materials.new("dust"); m.use_nodes = True; N = m.node_tree.nodes; L = m.node_tree.links
    for n in list(N): N.remove(n)
    out = N.new("ShaderNodeOutputMaterial"); vol = N.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.62, 0.55, 0.45, 1)
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 1.8; nz.inputs["Detail"].default_value = 3
    gr = N.new("ShaderNodeTexGradient"); gr.gradient_type = "SPHERICAL"; tc = N.new("ShaderNodeTexCoord")
    L.new(tc.outputs["Object"], gr.inputs["Vector"]); L.new(tc.outputs["Object"], nz.inputs["Vector"])
    mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; L.new(gr.outputs["Fac"], mul.inputs[0]); L.new(nz.outputs["Fac"], mul.inputs[1])
    d = N.new("ShaderNodeMath"); d.operation = "MULTIPLY"; d.name = "dens"; d.inputs[1].default_value = 3.0; L.new(mul.outputs[0], d.inputs[0])
    L.new(d.outputs[0], vol.inputs["Density"]); L.new(vol.outputs[0], out.inputs["Volume"])
    return m


def quiet_camp():
    """No camp-fire smoke columns in the clips (low-sample volumes showed a checker pattern)."""
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o.data.materials and any(mm and mm.name.startswith("smoke") for mm in o.data.materials): o.hide_render = True
    try:
        e = F.sc.eevee; e.volumetric_tile_size = "2"; e.volumetric_samples = 128
    except Exception as ex: print("vol settings", ex)


def throw(M, warp, target, impact=True, seed=11):
    """Key the machine from the physics; the stone rides the sling, then its true ballistic arc to the wall, then
    the impact: face stones knocked in, debris sprays out on gravity, dust blooms. Returns event frames and path."""
    res = M.res = sim(); rel = res["release"]
    dist = (target.to_2d() - M.root.matrix_world.translation.to_2d()).length
    vx = -rel["vel"][0]; t_imp = rel["t"] + (dist - (-rel["pos"][0])) / vx
    p_imp_m = TS.flight(rel, t_imp); imp_w = T2.to_world(M, p_imp_m)
    print("IMPACT miss (m):", round((imp_w - target).length, 2))
    tt = res["t"]; every = res["every"]; path = []; ev = {}
    for i in range(N):
        f = i + 1; ts = warp(i); k = max(0, min(len(tt) - 1, int(round(ts / every))))
        T2.pose(M, res["theta"][k], res["phi"][k], res["psi"][k])
        for o in (M.pivot, M.hinge, M.sling): o.keyframe_insert("rotation_euler", frame=f)
        if ts < rel["t"]: pz = (res["stx"][k], res["stz"][k])
        elif ts < t_imp or not impact: pz = tuple(TS.flight(rel, ts))
        else: pz = tuple(p_imp_m)
        wp = T2.to_world(M, pz); M.stone.location = wp; M.stone.keyframe_insert("location", frame=f); path.append(wp.copy())
    for o in (M.pivot, M.hinge, M.sling, M.stone):
        for fc in K._fcurves(o):
            for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
    ev["trigger"] = frame_of(warp, 0.0); ev["release"] = frame_of(warp, rel["t"])
    ev["apex"] = frame_of(warp, rel["t"] + rel["vel"][1] / TS.G); ev["impact"] = frame_of(warp, t_imp)
    T2.check_aim(M, target)
    if impact and ev["impact"] <= N:
        rr = random.Random(seed); fi = ev["impact"]
        vin = (T2.to_world(M, TS.flight(rel, t_imp)) - T2.to_world(M, TS.flight(rel, t_imp - 0.05))).normalized()
        M.stone.hide_render = False; M.stone.keyframe_insert("hide_render", frame=fi); M.stone.hide_render = True; M.stone.keyframe_insert("hide_render", frame=fi + 1)
        out = (-vin).normalized()
        for j in range(34):
            big = j < 10; s = rr.uniform(0.35, 0.8) if big else rr.uniform(0.08, 0.3)
            o = F.box(imp_w, (s * 1.4, s, s * 0.8), "cstone", 0.02) if big else F.rock(imp_w, s)
            v = out * rr.uniform(2, 9) + Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(0, 1))) * rr.uniform(3, 10)
            if big: v = vin * rr.uniform(1, 4) + Vector((rr.uniform(-2, 2), rr.uniform(-2, 2), rr.uniform(0, 3)))
            spin = Vector((rr.uniform(-9, 9), rr.uniform(-9, 9), rr.uniform(-9, 9)))
            o.hide_render = True; o.keyframe_insert("hide_render", frame=1); o.hide_render = False; o.keyframe_insert("hide_render", frame=fi)
            for f in range(fi, N + 1):
                u = warp(f - 1) - t_imp; p = imp_w + v * u + Vector((0, 0, -0.5 * 9.81 * u * u))
                gz = K.height(p.x, p.y) + s * 0.5
                if p.z < gz: p.z = gz
                o.location = p; o.rotation_euler = (spin * min(u, 1.2))[:]
                o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_euler", frame=f)
        dm = dust_mat()
        for j in range(14):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1, location=imp_w); o = bpy.context.active_object
            mat = dm.copy(); o.data.materials.append(mat); F.smooth(o)
            dirn = (out + Vector((rr.uniform(-0.8, 0.8), rr.uniform(-0.8, 0.8), rr.uniform(-0.1, 0.9)))).normalized()
            o.hide_render = True; o.keyframe_insert("hide_render", frame=1); o.hide_render = False; o.keyframe_insert("hide_render", frame=fi)
            dn = mat.node_tree.nodes["dens"]; jit = rr.uniform(0, 0.6)
            for f in range(fi, N + 1, 2):
                u = warp(f - 1) - t_imp; g = 1 - math.exp(-u * 2.2)
                o.location = imp_w + dirn * (1.5 + 6 * g) + Vector((0, 0, 2.0 * u)); o.scale = [0.8 + 3.6 * g + jit] * 3
                o.keyframe_insert("location", frame=f); o.keyframe_insert("scale", frame=f)
                dn.inputs[1].default_value = max(0.0, 3.0 * (1 - u / 4.0)); dn.inputs[1].keyframe_insert("default_value", frame=f)
    M.t_imp = t_imp; M.imp_w = imp_w
    return ev, path


# ---------------------------------------------------------------- meta (screen anchors) for overlays and sound
def export_meta(M, ev, path, warp, extra=None):
    sc = F.sc; cam = sc.camera; rel = M.res["release"]
    NA = 240  # arc samples, evenly in flight time; post.py culls near-camera points and checks the drawn path never folds
    arc = [T2.to_world(M, TS.flight(rel, rel["t"] + (M.t_imp - rel["t"]) * k / NA)) for k in range(NA + 1)]
    t_ap = rel["t"] + max(0.0, rel["vel"][1] / 9.81)
    named = dict(stone=M.stone, tip=M.sling, pivot=M.pivot, root=M.root, target=M.imp_w, box=M.boxc, top=m2w(M, 0, 0, M.sim.H + 1.5),
                 apex=T2.to_world(M, TS.flight(rel, t_ap)))
    frames = {}
    for f in range(1, N + 1):
        sc.frame_set(f); fr = {}
        for n, o in named.items():
            p = o.matrix_world.translation if hasattr(o, "matrix_world") else o
            v = world_to_camera_view(sc, cam, p); fr[n] = [round(v.x * 1920, 1), round((1 - v.y) * 1080, 1), v.z > 0]
        fr["arc"] = [[round(v.x * 1920, 1), round((1 - v.y) * 1080, 1), round(v.z, 2)] for v in (world_to_camera_view(sc, cam, p) for p in arc)]
        if getattr(M, "pin", None):
            for n, off in (("pin", 0), ("pin_to", 0.6)):
                v = world_to_camera_view(sc, cam, M.pin.matrix_world.translation + M.root.matrix_world.to_3x3() @ Vector((0, -off, 0)))
                fr[n] = [round(v.x * 1920, 1), round((1 - v.y) * 1080, 1), v.z > 0]
        fr["ts"] = round(warp(f - 1), 4); frames[f] = fr
    st = TS.stats(rel); st["carry"] = (M.imp_w.to_2d() - M.root.matrix_world.translation.to_2d()).length
    st["flight"] = M.t_imp - rel["t"]; st["impact_speed"] = float(np.hypot(rel["vel"][0], rel["vel"][1] - 9.81 * st["flight"]))
    meta = dict(fps=FPS, n=N, events=ev, stats=st, frames=frames, t_rel=rel["t"], t_imp=M.t_imp)
    if extra: meta.update(extra)
    json.dump(meta, open(os.path.join(S.OUT, f"{S.SHOT}_meta.json"), "w"))


# ---------------------------------------------------------------- shared set-up
def stage(elev=26, az=None):
    SC.valley(); SC.camp(); K.birds()
    tgt, nrm = wall_target(); at, rng = place_machine(tgt); S.clear(at.to_2d(), 18)
    for o in list(bpy.data.objects):  # nothing of the camp inside the machine's footprint
        if o.type in ("MESH", "EMPTY") and o.parent is None and (o.location.to_2d() - at.to_2d()).length < 30 and o.location.z > -5 and not o.name.startswith(("terrain", "water", "river")):
            o.hide_render = True
            for c in o.children_recursive: c.hide_render = True
    M = T2.build((at.x, at.y, None), (tgt.x, tgt.y, tgt.z), SIM)
    relight(elev, az); quiet_camp()
    print("PLACED", tuple(round(v, 1) for v in at), "range", round(rng, 1))
    return M, tgt


def m2w(M, x, y, z): return M.root.matrix_world @ Vector((x, y, z))


# ---------------------------------------------------------------- clips
def TEST():
    M, tgt = stage()
    rel = sim()["release"]
    warp = make_warp([(-1, 1.0), (rel["t"] - 0.5, 1.0), (rel["t"] - 0.1, 0.2), (rel["t"] + 0.2, 0.2), (rel["t"] + 0.8, 1.3), (9, 1.3)], -1.0)
    ev, path = throw(M, warp, tgt)
    R = Rig(M)
    stone = lambda f: path[f - 1]
    R.key([(0, (2, -30, 5), (-2, 0, 6), 30, 0), (3.5, (-4, -26, 9), (-1, 0, 9), 30, 0),
           (6, (-30, -40, 25), stone, 35, 0), (8, (-60, -30, 18), stone, 50, 0), (10, (-75, -25, 12), lambda f: M.imp_w, 60, 0)])
    export_meta(M, ev, path, warp)
    print("EVENTS", ev)


def fire_clip(warp_keys, t0, cams, elev=26, az=None, dof=None, impact=True):
    """Shared firing clip: stage, time warp, physics throw, camera (list of (fa, fb, keys) segments = cuts), meta."""
    M, tgt = stage(elev, az); rel = sim()["release"]
    if callable(warp_keys):
        dist = (tgt.to_2d() - M.root.matrix_world.translation.to_2d()).length
        warp_keys = warp_keys(rel["t"] + (dist + rel["pos"][0]) / -rel["vel"][0])
    warp = make_warp(warp_keys, t0)
    ev, path = throw(M, warp, tgt, impact); trigger_pin(M, ev["trigger"]); crew(M)
    R = Rig(M); M.path = path
    os.environ["LODESTONE_BLURPOS"] = "START"  # shutter opens on the frame; with the hold below, no smear across cuts
    for fa, fb, keys in cams(M, path, ev): R.key(keys, dof, fa, fb)
    export_meta(M, ev, path, warp); print("EVENTS", ev)
    return M


def trigger_pin(M, f_trig):
    """The release: an iron pin through a ring at the arm tip, staked to a post; at the trigger it is knocked out
    sideways (it slides, then drops) and the arm is free."""
    q = M.sim.cocked(); P, _ = M.sim.parts(q, M.sim.m); tip = P["tip"]
    post = F.beam(m2w(M, tip[0] + 0.9, 0, 0), m2w(M, tip[0] + 0.9, 0, 1.0), 0.28, 0.28, "wood_dark", "trigger_post"); K.outline(post, 0.02)
    ring = F.cyl(m2w(M, tip[0] + 0.45, 0, tip[1]), 0.16, 0.06, "iron", (0, math.pi / 2, M.yaw)); ring.rotation_euler = (math.pi / 2, 0, M.yaw + math.pi / 2)
    pin = F.cyl(m2w(M, tip[0] + 0.6, 0, tip[1]), 0.05, 0.9, "iron", (math.pi / 2, 0, M.yaw)); pin.rotation_euler = (math.pi / 2, 0, M.yaw)
    home = pin.location.copy(); side = M.root.matrix_world.to_3x3() @ Vector((0, -1, 0))
    for f, off, dz in ((f_trig - 3, 0, 0), (f_trig, 0.55, 0), (f_trig + 3, 0.95, -0.1), (f_trig + 9, 1.2, -0.55 + 0.0)):
        pin.location = home + side * off + Vector((0, 0, dz)); pin.keyframe_insert("location", frame=max(1, f))
    M.pin = pin


def crew(M, n=6, seed=300):
    """Labourers for scale: at the windlass spokes and one at the trigger rope, all facing the machine."""
    yawd = math.degrees(M.yaw)
    spots = [(8.2, -1.6, -90), (8.2, 1.6, -90), (7.6, -2.4, -60), (7.6, 2.4, -120), (5.2, -3.4, -10), (9.0, -0.6, -90)][:n]
    for i, (x, y, fy) in enumerate(spots):
        w = m2w(M, x, y, 0); PP.person2((w.x, w.y, K.height(w.x, w.y)), yawd + fy, "labourer", "pull" if i < 4 else "stand", 1.75, seed=seed + i)


def tg(M, dx, dy, dz):
    """A point near the impact, in the machine's axes (x toward the machine, y across, z up)."""
    return lambda f: M.imp_w + M.root.matrix_world.to_3x3() @ Vector((dx, dy, dz))


def st(M, path, dx=0, dy=0, dz=0, lag=0):
    return lambda f: path[max(0, min(N - 1, f - 1 - lag))] + M.root.matrix_world.to_3x3() @ Vector((dx, dy, dz))


RT = 1.54  # release time of the cached throw (s); warp keys are written around it


def LODESTONE():  # COMBINED_RULES.md + Primal Space (Jackson 2026-12-10: keep Lodestone, mix in Primal Space):
    # Primal hero open (castle over the arm), pin macro, golf down-the-line with slow motion at the top, Primal aerial
    # chase beside the stone, the strike at the wall, then the Primal pull-back: machine, whole arc and castle in one frame
    def cams(M, path, ev):
        tr, rl, fi = ev["trigger"], ev["release"], ev["impact"]
        tip = M.sim.parts(M.sim.cocked(), M.sim.m)[0]["tip"]; dist = (M.imp_w.to_2d() - M.root.matrix_world.translation.to_2d()).length
        a, b, c, d, e = tr - 14, tr + 12, rl + 14, fi - 30, fi + 16
        return [(1, a - 1, [(0, (18, -12, 1.3), (-18, 2.5, 7.5), 35, 0), ((a - 2) / FPS, (16.6, -11.0, 1.3), (-18, 2.5, 7.8), 35, 0)]),
                (a, b - 1, [((a - 1) / FPS, (tip[0] + 2.2, -2.6, 0.9), (tip[0] + 0.6, 0, tip[1]), 50, 0), ((b - 2) / FPS, (tip[0] + 1.7, -2.3, 1.1), (tip[0] - 0.3, 0, 1.0), 50, 0)]),
                (b, c - 1, [((b - 1) / FPS, (24, 2.4, 7.0), (-40, 0, 10), 30, 0), ((c - 2) / FPS, (21.5, 2.1, 7.8), (-55, 0, 15), 32, 0)]),
                (c, d - 1, [((c - 1) / FPS, st(M, path, 1, -11, 3), st(M, path), 35, 0, "lin"), ((c + 20) / FPS, st(M, path, 1, -11, 3), st(M, path), 35, 0),
                            ((d - 2) / FPS, st(M, path, 10, -20, 8), st(M, path), 35, 0)]),
                (d, e - 1, [((d - 1) / FPS, tg(M, 30, -20, 4), st(M, path), 35, 0), ((fi - 6) / FPS, tg(M, 23, -16.5, 2.2), tg(M, 0, 0, 0), 35, 0),
                            ((e - 2) / FPS, tg(M, 22, -16, 2.1), tg(M, 0, 0, 0.5), 35, 0)]),
                (e, N, [((e - 1) / FPS, (-dist * 0.5, -70, 22), (-dist * 0.5, 0, 8), 24, 0), (10, (-dist * 0.5, -88, 36), (-dist * 0.5, 0, 9), 24, 0)])]
    wk = lambda ti: [(-3, 1), (RT - 0.4, 1), (RT - 0.12, 0.25), (RT + 0.15, 0.25), (RT + 0.5, 1.6), (12, 1.6)]
    fire_clip(wk, -2.0, cams, 22, dof=5.6)


def MUSTARD():  # Mustard recipe (research/reverse/mustard/RULES.md s10): 5 moving shots, ramp at the throw, see the strike
    def cams(M, path, ev):
        fi, fr = ev["impact"], ev["release"]; a = ev["trigger"] - 14; b = fr - 16; c = fr + 30; d = max(c + 30, fi - 20)
        H = M.sim.H; L2 = M.sim.L2
        tip = M.sim.parts(M.sim.cocked(), M.sim.m)[0]["tip"]
        return [(1, a - 1, [(0, (0, -17, 0.6), (0.5, 0, 4.2), 28, 0), ((a - 2) / FPS, (2.5, -17, 0.6), (1.5, 0, 4.4), 28, 0)]),
                (a, b - 1, [((a - 1) / FPS, (tip[0] + 2.2, -2.6, 0.9), (tip[0] + 0.6, 0, tip[1]), 50, 0), ((b - 2) / FPS, (tip[0] + 1.6, -2.2, 1.2), (tip[0] - 0.5, 0, 1.2), 50, 0)]),
                (b, c - 1, [((b - 1) / FPS, (16, 2.5, 3.5), (0, 0, 7), 35, 0), ((c - 2) / FPS, (14.5, 2.2, 4.0), (-6, 0, 12), 35, 0)]),
                (c, d - 1, [((c - 1) / FPS, st(M, path, 8, -60, -8), st(M, path), 70, 0), ((d - 2) / FPS, st(M, path, 8, -60, -6), st(M, path), 70, 0)]),
                (d, N, [((d - 1) / FPS, tg(M, 34, -22, 2), tg(M, 0, 0, 1), 35, 0), (10, tg(M, 37, -23, 2.2), tg(M, 0, 0, 1), 35, 0)])]
    fire_clip([(-1, 1), (RT - 0.5, 1), (RT - 0.15, 0.6), (RT + 0.2, 0.6), (RT + 0.6, 1.0), (2.6, 1.25), (9, 1.25)], -2.6, cams, 14, dof=4.0)


def ANIMAGRAFFS():  # research/reverse/animagraffs/RULES.md s10: 6 shots, label, pin arrow, tracer, chase, side impact
    def cams(M, path, ev):
        tr, rl, fi = ev["trigger"], ev["release"], ev["impact"]; tipw = lambda f: M.sling.matrix_world.translation
        a, b, c, d, e = 61, tr - 12, tr + 12, rl + 30, fi - 24
        return [(1, a - 1, [(0, (19, 0.6, 1.2), (-20, 0, 7), 28, 0), ((a - 2) / FPS, (13, 0.6, 1.4), (-20, 0, 7), 28, 0)]),
                (a, b - 1, [((a - 1) / FPS, (0, -12, 4), (-2.2, 0, 5.5), 35, 0), ((b - 2) / FPS, (-7.7, -9.2, 4), (-2.2, 0, 5.5), 35, 0)]),
                (b, c - 1, [((b - 1) / FPS, (10.2, -4.2, 1.3), (7.4, 0, 0.5), 35, 0), ((c - 2) / FPS, (9.4, -3.3, 1.1), (7.4, 0, 0.5), 35, 0)]),
                (c, d - 1, [((c - 1) / FPS, (2, -25, 3), (2, 0, 6), 24, 0), ((rl + 4) / FPS, (0, -25, 3), (-2, 0, 11), 24, 0), ((d - 2) / FPS, (-1, -25, 3), (-6, 0, 14), 24, 0)]),
                (d, e - 1, [((d - 1) / FPS, st(M, path, 8, -1, 1.5, 0), st(M, path, -25, 0, -4), 35, 3), ((e - 2) / FPS, st(M, path, 8, -1, 1.5, 0), st(M, path, -25, 0, -4), 35, 1)]),
                (e, N, [((e - 1) / FPS, tg(M, 23, -16.5, 2.4), tg(M, 0, 0, 0), 30, 0), (10, tg(M, 21.5, -15.5, 2), tg(M, 0, 0, 0.5), 30, 0)])]
    wk = lambda ti: [(-6, 1), (-0.3, 1), (0.05, 0.35), (0.35, 1.0), (RT + 0.3, 1.0), (RT + 0.8, 1.5), (ti - 0.3, 1.5), (ti, 0.25), (ti + 0.35, 0.25), (ti + 0.7, 1.0), (12, 1.0)]
    fire_clip(wk, -3.4, cams, 40)


def JAREDOWEN():  # research/reverse/jaredowen/RULES.md s10: 5 shots, high 3/4, side dolly, sling follow, wide arc, wall
    def cams(M, path, ev):
        tr, rl, fi = ev["trigger"], ev["release"], ev["impact"]; tipw = lambda f: M.sling.matrix_world.translation
        a, b, c, d = 49, 85, 133, max(193, fi - 8)
        return [(1, a - 1, [(0, (17, -19, 14), (0, 0, 4), 35, 0), ((a - 2) / FPS, (15, -17, 12.5), (0, 0, 4.5), 35, 0)]),
                (a, b - 1, [((a - 1) / FPS, (4, -14, 5), (-1, 0, 5), 40, 0), ((b - 2) / FPS, (-4, -14, 5), (-2, 0, 6), 40, 0)]),
                (b, c - 1, [((b - 1) / FPS, (7, -6, 3), tipw, 24, 0), ((c - 2) / FPS, (3, -7, 3), st(M, path), 24, 0)]),
                (c, d - 1, [((c - 1) / FPS, (-35, -75, 14), st(M, path), 50, 0), ((d - 2) / FPS, (-52, -75, 14), st(M, path), 50, 0)]),
                (d, N, [((d - 1) / FPS, tg(M, 22, -16, 2), tg(M, 0, 0, 0), 35, 0), (10, tg(M, 21.2, -15.4, 2), tg(M, 0, 0, 0), 35, 0)])]
    wk = lambda ti: [(-3, 1), (RT - 0.2, 1), (RT - 0.05, 0.5), (RT + 0.35, 0.5), (RT + 0.6, 1.0), (12, 1.0)]
    M = fire_clip(wk, -2.0, cams, 55)


def REALENG():  # research/reverse/realengineering/RULES.md s10: 5 shots, ramps on the release, follow cam, static wall
    def cams(M, path, ev):
        tr, rl, fi = ev["trigger"], ev["release"], ev["impact"]; tipw = lambda f: M.sling.matrix_world.translation
        a, b, c, d = 58, rl - 14, rl + 34, fi - 6
        return [(1, a - 1, [(0, (12, -9, 1.2), (-1, 0, 5), 24, 0), ((a - 2) / FPS, (11, -8.2, 1.25), (-1, 0, 5.2), 24, 0)]),
                (a, b - 1, [((a - 1) / FPS, (-1, -16, 5.6), (-1.6, 0, 5.2), 85, 0), ((b - 2) / FPS, (-3, -16, 5.6), (-2.4, 0, 6.0), 85, 0)]),
                (b, c - 1, [((b - 1) / FPS, (4, -25, 2.5), (0, 0, 7.5), 24, 0), ((c - 2) / FPS, (-1, -24, 3.0), (-3, 0, 9.5), 24, 0)]),
                (c, d - 1, [((c - 1) / FPS, st(M, path, 10, -1, 3, 7), st(M, path), 50, 0), ((d - 2) / FPS, st(M, path, 10, -1, 3, 7), st(M, path), 50, 2)]),
                (d, N, [((d - 1) / FPS, tg(M, 17, -18, -1), tg(M, 0, 0, 1), 35, 0), (10, tg(M, 17, -18, -1), tg(M, 0, 0, 1), 35, 0)])]
    wk = lambda ti: [(-6, 0.6), (-2.6, 0.6), (-2.1, 1.0), (RT - 0.25, 1.0), (RT - 0.05, 0.4), (RT + 0.2, 0.4), (RT + 0.8, 1.2), (12, 1.2)]
    fire_clip(wk, -2.8, cams, 22, dof=4.0)


def PRIMAL():  # research/reverse/primalspace/RULES.md s10: 6 shots, ends on one frame with machine, whole arc and castle
    def cams(M, path, ev):
        tr, rl, fi = ev["trigger"], ev["release"], ev["impact"]; tipw = lambda f: M.sling.matrix_world.translation
        tip = M.sim.parts(M.sim.cocked(), M.sim.m)[0]["tip"]; dist = (M.imp_w.to_2d() - M.root.matrix_world.translation.to_2d()).length
        a, b, c, d, e = tr - 6, tr + 22, rl + 18, fi - 30, fi + 10
        return [(1, a - 1, [(0, (18, -12, 1.3), (-18, 2.5, 7.5), 35, 0), ((a - 2) / FPS, (16.8, -11.2, 1.3), (-18, 2.5, 7.8), 35, 0)]),
                (a, b - 1, [((a - 1) / FPS, (tip[0] + 1.5, -4.5, 0.4), (tip[0] - 2, 0, 1.6), 24, 0), ((b - 2) / FPS, (tip[0] + 1.2, -4.0, 0.45), (tip[0] - 3, 0, 3.5), 24, 0)]),
                (b, c - 1, [((b - 1) / FPS, (1, -22, 6), tipw, 50, 0), ((c - 2) / FPS, (-1, -22, 7), st(M, path), 50, 0)]),
                (c, d - 1, [((c - 1) / FPS, st(M, path, 1, -11, 3), st(M, path), 35, 0, "lin"), ((c + 29) / FPS, st(M, path, 1, -11, 3), st(M, path), 35, 0), ((d - 2) / FPS, st(M, path, 12, -22, 10), st(M, path), 35, 0)]),
                (d, e - 1, [((d - 1) / FPS, tg(M, 34, -22, 2), tg(M, 0, 0, 1), 28, 0), ((e - 2) / FPS, tg(M, 33, -21.5, 2), tg(M, 0, 0, 1), 28, 0)]),
                (e, N, [((e - 1) / FPS, (-dist * 0.5, -70, 22), (-dist * 0.5, 0, 8), 24, 0), (10, (-dist * 0.5, -92, 40), (-dist * 0.5, 0, 8), 24, 0)])]
    wk = lambda ti: [(-3, 1), (RT - 0.2, 1), (RT - 0.05, 0.3), (RT + 0.35, 0.3), (RT + 0.65, 1.0), (RT + 1.0, 1.25), (12, 1.25)]
    fire_clip(wk, -2.5, cams, 20)


def dark_stage():
    """Lenny build stage (RULES R5): dark warm world, loam ground with light fog, big amber glow disc behind,
    low raking key, two rim lights. No floating embers (Jackson, 2026-12-10). The machine at the origin, throwing toward -x."""
    w = bpy.data.worlds.new("dark"); F.sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0.05, 0.034, 0.024, 1); bg.inputs[1].default_value = 1.0
    bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, 0)); g = bpy.context.active_object
    g.data.materials.append(K.paint("loam", (0.05, 0.035, 0.022), (0.08, 0.055, 0.035), 6.0, 0.95))
    m = bpy.data.materials.new("glow"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs[0].default_value = (1.0, 0.38, 0.08, 1); em.inputs[1].default_value = 1.4
    o = nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(em.outputs[0], o.inputs[0])
    bpy.ops.mesh.primitive_circle_add(vertices=64, radius=20, fill_type="NGON", location=(70, 30, 14), rotation=(math.radians(90), 0, math.radians(110)))
    bpy.context.active_object.data.materials.append(m)
    sd = bpy.data.lights.new("key", "SUN"); sd.energy = 3.5; sd.color = (1.0, 0.92, 0.82); sd.angle = math.radians(2)
    so = bpy.data.objects.new("key", sd); bpy.context.collection.objects.link(so); so.rotation_euler = (math.radians(72), 0, math.radians(-90))
    fd = bpy.data.lights.new("fill", "SUN"); fd.energy = 0.8; fd.color = (0.75, 0.8, 1.0)
    fo = bpy.data.objects.new("fill", fd); bpy.context.collection.objects.link(fo); fo.rotation_euler = (math.radians(60), 0, math.radians(70))
    for az in (135, -135):
        ld = bpy.data.lights.new("rim", "AREA"); ld.energy = 2500; ld.size = 3
        lo = bpy.data.objects.new("rim", ld); bpy.context.collection.objects.link(lo)
        a = math.radians(az); lo.location = (14 * math.cos(a), 14 * math.sin(a), 8)
        lo.rotation_euler = (Vector((0, 0, 4)) - lo.location).to_track_quat("-Z", "Y").to_euler()
    try:
        F.sc.view_settings.view_transform = "AgX"; F.sc.view_settings.look = "AgX - High Contrast"
    except Exception: pass


def polar(th, R, Hh): return (-R * math.cos(math.radians(th)), -R * math.sin(math.radians(th)), Hh)


def lens_for(fov): return 18 / math.tan(math.radians(min(fov, 118)) / 2)  # FOV on the 36 mm long axis, capped (no fisheye)


def BUILDSEQ():
    """Lenny-style frozen-time construction (research/reverse/lenny/RULES.md R1-R7), one unbroken camera move."""
    dark_stage()
    M = T2.build((0, 0, 0), (-150, 0, 0), SIM)
    T2.check_aim(M, Vector((-150, 0, 0)))
    F.sc.render.use_motion_blur = True
    try: F.sc.render.motion_blur_shutter = 0.5
    except Exception: pass
    lands = T2.assemble_lenny(M)
    st = M.stone; home = st.location.copy(); st.hide_render = True; st.keyframe_insert("hide_render", frame=1)
    st.hide_render = False; st.keyframe_insert("hide_render", frame=170)
    for f in range(170, 193):
        u = T2._bez_ease((f - 170) / 22); st.location = home + Vector((0, 0, 10 * (1 - u))); st.keyframe_insert("location", frame=f)
    try:
        for f, v in ((1, 0.5), (110, 0.5), (123, 0.8), (140, 0.5)):
            F.sc.render.motion_blur_shutter = v; F.sc.render.keyframe_insert("motion_blur_shutter", frame=f)
    except Exception as e: print("shutter keys:", e)
    # One continuous path through the Lenny beats, re-timed so the camera always moves: speed swells and eases between
    # about 0.55x and 1.5x of its mean (Jackson 2026-12-10: no near-stops, no violent bursts), and keeps drifting at the end.
    A, B = Vector((0, 0, 3.5)), Vector((0, 0, 4.6))
    ctrl = [(polar(-110, 26, 2.2), A, 60, 0), (polar(-95, 20, 2.0), A, 68, -6), (polar(-60, 12, 1.2), A, 85, -18),
            (polar(-25, 7, 1.0), A, 100, -35), (polar(15, 8, 3.0), A, 100, -20), (polar(40, 9, 3.8), A, 98, 10),
            ((-10, 0.2, 1.7), Vector((0, 0, 1.8)), 105, 30), ((3.0, 0.2, 1.9), Vector((9, 0.5, 2.6)), 100, 5),
            (polar(160, 10, 6.0), B, 80, 0), (polar(190, 7, 2.4), B, 90, 12), (polar(215, 8, 2.6), B, 90, 18),
            (polar(245, 14, 5.0), B, 78, 20), (polar(280, 24, 7.6), B, 50, 0), (polar(292, 25, 7.8), B, 46, 0)]
    P = [Vector(c[0]) for c in ctrl]; G = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    dense = []  # (pos, aim, fov, roll) along a Catmull-Rom curve through the control points
    for i in range(len(P) - 1):
        p0, p1, p2, p3 = G[i], G[i + 1], G[i + 2], G[i + 3]
        for k in range(40):
            t = k / 40; t2, t3 = t * t, t * t * t
            pos = 0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (3 * p1 - p0 - 3 * p2 + p3) * t3)
            e = t * t * (3 - 2 * t); c1, c2 = ctrl[i], ctrl[i + 1]
            dense.append((pos, c1[1].lerp(c2[1], e), c1[2] + (c2[2] - c1[2]) * e, c1[3] + (c2[3] - c1[3]) * e))
    dense.append((P[-1], ctrl[-1][1], ctrl[-1][2], ctrl[-1][3]))
    cum = [0.0]
    for a_, b_ in zip(dense, dense[1:]): cum.append(cum[-1] + (b_[0] - a_[0]).length)
    def spd(f):  # relative speed: gentle swells on the whips, never below ~0.55 until the final drift (~0.3)
        v = 0.85 + 0.3 * math.exp(-((f - 71) / 14) ** 2) + 0.45 * math.exp(-((f - 123) / 16) ** 2) + 0.3 * math.exp(-((f - 191) / 14) ** 2)
        v *= 0.65 + 0.35 * min(1.0, f / 24)  # starts already moving, settles in over 1 s
        return v * (1 - 0.65 * T2._bez_ease(max(0.0, (f - 200) / 40)))
    acc = [0.0]
    for f in range(2, N + 1): acc.append(acc[-1] + spd(f))
    keys = []
    for f in range(1, N + 1):
        d = acc[f - 1] / acc[-1] * cum[-1]; j = max(0, min(len(cum) - 2, next((q for q in range(len(cum)) if cum[q] >= d), len(cum) - 1) - 1))
        t = (d - cum[j]) / max(1e-6, cum[j + 1] - cum[j]); a_, b_ = dense[j], dense[j + 1]
        keys.append(((f - 1) / FPS, tuple(a_[0].lerp(b_[0], t)), tuple(a_[1].lerp(b_[1], t)), lens_for(a_[2] + (b_[2] - a_[2]) * t), a_[3] + (b_[3] - a_[3]) * t, "lin"))
    R = Rig(M); R.key(keys, dof=2.8)
    cd = R.cam.data
    for f, v in ((1, 2.8), (115, 4.0), (134, 4.0), (150, 2.8), (200, 2.8), (210, 8.0)):
        cd.dof.aperture_fstop = v; cd.dof.keyframe_insert("aperture_fstop", frame=f)
    json.dump(dict(fps=FPS, n=N, lands=lands, stone_land=192, hits=[10, 100, 145, 175, 190], whips=[[64, 78], [112, 134], [184, 198]]),
              open(os.path.join(S.OUT, f"{S.SHOT}_meta.json"), "w"))


BUILD = dict(TEST=TEST, BUILDSEQ=BUILDSEQ, LODESTONE=LODESTONE, MUSTARD=MUSTARD, ANIMAGRAFFS=ANIMAGRAFFS,
             JAREDOWEN=JAREDOWEN, REALENG=REALENG, PRIMAL=PRIMAL)

if __name__ == "__main__":
    p = bpy.context.preferences.addons["cycles"].preferences
    try:
        p.compute_device_type = "METAL"; p.get_devices()
        for d in p.devices: d.use = True
    except Exception: pass
    F.mats(); random.seed(7); BUILD[S.SHOT]()
    if os.environ.get("LODESTONE_DRYRUN") == "1": print("DRYRUN_OK", S.SHOT, len(bpy.data.objects)); sys.exit(0)
    if os.environ.get("LODESTONE_STEP"): F.sc.frame_step = max(1, int(os.environ["LODESTONE_STEP"]))
    F.render(samples=int(os.environ.get("LODESTONE_SAMPLES", "16")), anim=(S.F0, S.F1, S.SHOT))
