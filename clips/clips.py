# Style test clips (Dec 10): 10 s trebuchet firings in each reference channel's style, a combined Lodestone
# style, and the Lenny-style frozen-time build. Uses the v2 machine (world/treb2.py) and real physics (world/trebsim.py).
#   LODESTONE_ENGINE=EEVEE blender -b -P clips/clips.py -- <assets> <out> <clip> <res_pct> <f0> <f1>
# Writes <out>/<clip>_meta.json: per-frame screen positions (stone, tip, box, target, the whole predicted arc),
# event frames (trigger, release, apex, impact) and the throw stats, for the overlay and sound passes.
import os, sys, math, random, json
os.environ.setdefault("LODESTONE_ASPECT", "16x9")   # a Short passes 9x16; never overwrite it (that stretched S002 v1)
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
WT_Z = 4.0   # impact height above the outside ground (S002FIRE raises it so the stone can carry on inside)


def wall_target():
    """A point on the face of the curtain wall that faces the siege camp."""
    cx, cy, a = SC.CRAG
    def P(u, v): return Vector((cx + u * math.cos(a) - v * math.sin(a), cy + u * math.sin(a) + v * math.cos(a)))
    p = P(15, -20); n = (P(15.5, -20.8) - p).normalized()
    z = K.height(p.x, p.y) - 2 + WT_Z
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
        self.lk = 1.0
        if os.environ.get("LODESTONE_ASPECT") == "9x16":   # vertical Short: same shots, wider lens so the width still holds the subject
            F.sc.render.resolution_x, F.sc.render.resolution_y = 1080, 1920; self.lk = 0.7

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
            lens = (a[3] + (b[3] - a[3]) * ue) * self.lk; roll = a[4] + (b[4] - a[4]) * ue
            d = (aim - pos).normalized(); q = d.to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), math.radians(roll))
            # keep the quaternion on the same hemisphere as the last key: a sign flip (q and -q are the same turn) makes
            # motion blur sweep the long way round inside one frame (the 'glitched frame' at 7 s, Jackson 2026-12-11)
            if getattr(self, "_q_prev", None) is not None and self._q_prev.dot(q) < 0: q.negate()
            self._q_prev = q.copy()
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


def throw(M, warp, target, impact=True, seed=11, through=0.0):
    """Key the machine from the physics; the stone rides the sling, then its true ballistic arc to the wall, then
    the impact: face stones knocked in, debris sprays out on gravity, dust blooms. Returns event frames and path."""
    res = M.res = sim(); rel = res["release"]
    dist = (target.to_2d() - M.root.matrix_world.translation.to_2d()).length
    vx = -rel["vel"][0]; t_imp = rel["t"] + (dist - (-rel["pos"][0])) / vx
    p_imp_m = TS.flight(rel, t_imp); imp_w = T2.to_world(M, p_imp_m)
    print("IMPACT miss (m):", round((imp_w - target).length, 2))
    vin_h = T2.to_world(M, TS.flight(rel, t_imp)) - T2.to_world(M, TS.flight(rel, t_imp - 0.05)); spd_imp = vin_h.length / 0.05
    vin_h = Vector((vin_h.x, vin_h.y, -0.02)).normalized(); v_thr = 0.7 * spd_imp; t_imp2 = t_imp + (through / v_thr if through else 0.0)
    tt = res["t"]; every = res["every"]; path = []; ev = {}
    for i in range(N):
        f = i + 1; ts = warp(i); k = max(0, min(len(tt) - 1, int(round(ts / every))))
        T2.pose(M, res["theta"][k], res["phi"][k], res["psi"][k])
        for o in (M.pivot, M.hinge, M.sling): o.keyframe_insert("rotation_euler", frame=f)
        if ts < rel["t"]: pz = (res["stx"][k], res["stz"][k])
        elif ts < t_imp or not impact: pz = tuple(TS.flight(rel, ts))
        else: pz = tuple(p_imp_m)
        wp = T2.to_world(M, pz)
        if impact and through and ts >= t_imp:   # through the first wall, slowed, on to the second
            wp = imp_w + vin_h * min(through, v_thr * (ts - t_imp))
        M.stone.location = wp; M.stone.keyframe_insert("location", frame=f); path.append(wp.copy())
    for o in (M.pivot, M.hinge, M.sling, M.stone):
        for fc in K._fcurves(o):
            for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
    ev["trigger"] = frame_of(warp, 0.0); ev["release"] = frame_of(warp, rel["t"])
    ev["apex"] = frame_of(warp, rel["t"] + rel["vel"][1] / TS.G); ev["impact"] = frame_of(warp, t_imp)
    T2.check_aim(M, target)
    if impact and ev["impact"] <= N:
        fi = ev["impact"]; vin = vin_h
        if through:
            ev["impact2"] = fi2 = frame_of(warp, t_imp2); imp2 = imp_w + vin_h * through
            # the inner wall: square to the stone's line, standing on the ground behind the curtain wall
            side_ = Vector((-vin_h.y, vin_h.x, 0)).normalized(); c2 = imp2 + vin_h * 0.8; gz2 = K.height(c2.x, c2.y)
            print("WALL2 imp", tuple(round(c, 1) for c in imp_w), "imp2", tuple(round(c, 1) for c in imp2), "ground2", round(gz2, 1), "ground mid", round(K.height(*(imp_w + vin_h * through * 0.5).to_2d()), 1), "vin", tuple(round(c, 2) for c in vin_h))
            assert imp2.z > gz2 + 1.5, f"second-wall hit {imp2.z:.1f} is not above the inner ground {gz2:.1f}"
            top2 = imp2.z + 3.5
            wall2 = F.box((c2.x, c2.y, (gz2 - 1 + top2) / 2), (1.6, 16.0, top2 - gz2 + 1), "cstone", 0.04); wall2.name = "inner_wall"
            wall2.rotation_euler = (0, 0, math.atan2(vin_h.y, vin_h.x)); K.outline(wall2, 0.03)
            for k in range(-3, 4):   # crenellations
                m_ = F.box((c2.x + side_.x * k * 2.2, c2.y + side_.y * k * 2.2, top2 + 0.55), (1.6, 1.1, 1.1), "cstone", 0.03)
                m_.rotation_euler = wall2.rotation_euler
            M.stone.hide_render = False; M.stone.keyframe_insert("hide_render", frame=fi2); M.stone.hide_render = True; M.stone.keyframe_insert("hide_render", frame=fi2 + 1)
            burst(M, warp, imp_w, vin, fi, t_imp, random.Random(seed), 1.0)
            burst(M, warp, imp2, vin, fi2, t_imp2, random.Random(seed + 7), 1.35)
            M.t_imp2 = t_imp2; M.imp2 = imp2
        else:
            M.stone.hide_render = False; M.stone.keyframe_insert("hide_render", frame=fi); M.stone.hide_render = True; M.stone.keyframe_insert("hide_render", frame=fi + 1)
            burst(M, warp, imp_w, vin, fi, t_imp, random.Random(seed), 1.0)
    M.t_imp = t_imp; M.imp_w = imp_w
    return ev, path


def burst(M, warp, imp_w, vin, fi, t_imp, rr, k_=1.0):
    """Face stones knocked in, debris sprays out on gravity, dust blooms."""
    if True:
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
                o.location = imp_w + dirn * (1.5 + 6 * g) * k_ + Vector((0, 0, 2.0 * u)); o.scale = [(0.8 + 3.6 * g + jit) * k_] * 3
                o.keyframe_insert("location", frame=f); o.keyframe_insert("scale", frame=f)
                dn.inputs[1].default_value = max(0.0, 3.0 * (1 - u / 4.0)); dn.inputs[1].keyframe_insert("default_value", frame=f)


# ---------------------------------------------------------------- meta (screen anchors) for overlays and sound
def export_meta(M, ev, path, warp, extra=None):
    sc = F.sc; cam = sc.camera; rel = M.res["release"]; RX, RY = sc.render.resolution_x, sc.render.resolution_y
    NA = 240  # arc samples, evenly in flight time; post.py culls near-camera points and checks the drawn path never folds
    arc = [T2.to_world(M, TS.flight(rel, rel["t"] + (M.t_imp - rel["t"]) * k / NA)) for k in range(NA + 1)]
    t_ap = rel["t"] + max(0.0, rel["vel"][1] / 9.81)
    named = dict(stone=M.stone, tip=M.sling, pivot=M.pivot, root=M.root, target=M.imp_w, box=M.boxc, top=m2w(M, 0, 0, M.sim.H + 1.5),
                 apex=T2.to_world(M, TS.flight(rel, t_ap)))
    if getattr(M, "imp2", None) is not None: named["target2"] = M.imp2
    frames = {}
    for f in range(1, N + 1):
        sc.frame_set(f); fr = {}
        for n, o in named.items():
            p = o.matrix_world.translation if hasattr(o, "matrix_world") else o
            v = world_to_camera_view(sc, cam, p); fr[n] = [round(v.x * RX, 1), round((1 - v.y) * RY, 1), v.z > 0]
        fr["arc"] = [[round(v.x * RX, 1), round((1 - v.y) * RY, 1), round(v.z, 2)] for v in (world_to_camera_view(sc, cam, p) for p in arc)]
        if getattr(M, "pin", None):
            for n, off in (("pin", 0), ("pin_to", 0.6)):
                v = world_to_camera_view(sc, cam, M.pin.matrix_world.translation + M.root.matrix_world.to_3x3() @ Vector((0, -off, 0)))
                fr[n] = [round(v.x * RX, 1), round((1 - v.y) * RY, 1), v.z > 0]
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


def fire_clip(warp_keys, t0, cams, elev=26, az=None, dof=None, impact=True, through=0.0, pin_pull=3):
    """Shared firing clip: stage, time warp, physics throw, camera (list of (fa, fb, keys) segments = cuts), meta."""
    M, tgt = stage(elev, az); rel = sim()["release"]
    if callable(warp_keys):
        dist = (tgt.to_2d() - M.root.matrix_world.translation.to_2d()).length
        warp_keys = warp_keys(rel["t"] + (dist + rel["pos"][0]) / -rel["vel"][0])
    warp = make_warp(warp_keys, t0)
    ev, path = throw(M, warp, tgt, impact, through=through); trigger_pin(M, ev["trigger"], pin_pull); crew(M)
    R = Rig(M); M.path = path
    os.environ["LODESTONE_BLURPOS"] = "START"  # shutter opens on the frame; with the hold below, no smear across cuts
    for fa, fb, keys in cams(M, path, ev): R.key(keys, dof, fa, fb)
    export_meta(M, ev, path, warp, extra=dict(fly_king=getattr(M, "fly_king", None))); print("EVENTS", ev)
    return M


def trigger_pin(M, f_trig, pull=3):
    """The release: an iron pin through a ring at the arm tip, staked to a post; at the trigger it is knocked out
    sideways (it slides, then drops) and the arm is free."""
    q = M.sim.cocked(); P, _ = M.sim.parts(q, M.sim.m); tip = P["tip"]
    post = F.beam(m2w(M, tip[0] + 0.9, 0, 0), m2w(M, tip[0] + 0.9, 0, 1.0), 0.28, 0.28, "wood_dark", "trigger_post"); K.outline(post, 0.02)
    ring = F.cyl(m2w(M, tip[0] + 0.45, 0, tip[1]), 0.16, 0.06, "iron", (0, math.pi / 2, M.yaw)); ring.rotation_euler = (math.pi / 2, 0, M.yaw + math.pi / 2)
    pin = F.cyl(m2w(M, tip[0] + 0.6, 0, tip[1]), 0.05, 0.9, "iron", (math.pi / 2, 0, M.yaw)); pin.rotation_euler = (math.pi / 2, 0, M.yaw)
    home = pin.location.copy(); side = M.root.matrix_world.to_3x3() @ Vector((0, -1, 0))
    seq = ((f_trig - 3, 0, 0), (f_trig, 0.55, 0), (f_trig + 3, 0.95, -0.1), (f_trig + 9, 1.2, -0.55 + 0.0))
    if pull > 3:   # S002: a visible pull, a tug then a steady draw, fully out of the ring as the arm lets go
        seq = ((f_trig - pull, 0, 0), (f_trig - int(pull * 0.6), 0.12, 0), (f_trig - int(pull * 0.25), 0.38, 0), (f_trig, 0.62, 0),
               (f_trig + 4, 0.95, -0.1), (f_trig + 10, 1.2, -0.55))
    for f, off, dz in seq:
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


def bp_stage():
    """The first Short's 'Living Blueprint' room (Jackson 2026-12-11): parchment drafting grid on the floor that curves
    up into walls all the way round (a bowl, so a full orbit never shows an edge or a horizon), warm studio light."""
    w = bpy.data.worlds.new("bp"); F.sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0.55, 0.45, 0.32, 1); bg.inputs[1].default_value = 0.6
    bpy.ops.mesh.primitive_circle_add(vertices=128, radius=140, fill_type="TRIFAN", location=(0, 0, 0)); fl = bpy.context.active_object
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.subdivide(number_cuts=40)
    bpy.ops.object.mode_set(mode="OBJECT")
    for v in fl.data.vertices:
        r = v.co.to_2d().length
        if r > 34: v.co.z = (r - 34) ** 2 / 26.0
    F.smooth(fl); fl.data.materials.append(F.grid_paper()); fl.name = "bp_room"
    F.area((-8, -10, 18), (math.radians(50), 0, math.radians(-35)), 2600, 12)
    F.area((12, -6, 9), (math.radians(70), 0, math.radians(55)), 700, 8, (0.85, 0.9, 1))
    F.area((0, 12, 16), (math.radians(-60), 0, 0), 900, 10)
    sd = bpy.data.lights.new("key", "SUN"); sd.energy = 1.1; sd.color = (1.0, 0.94, 0.84); sd.angle = math.radians(3)
    so = bpy.data.objects.new("key", sd); bpy.context.collection.objects.link(so); so.rotation_euler = (math.radians(55), 0, math.radians(-40))


def S002BUILD(): BUILDSEQ(bp_stage, whip=True, extra=12)


def polar(th, R, Hh): return (-R * math.cos(math.radians(th)), -R * math.sin(math.radians(th)), Hh)


def lens_for(fov): return 18 / math.tan(math.radians(min(fov, 118)) / 2)  # FOV on the 36 mm long axis, capped (no fisheye)


def BUILDSEQ(stage_fn=None, whip=False, extra=0):
    """Lenny-style frozen-time construction (research/reverse/lenny/RULES.md R1-R7), one unbroken camera move.
    S002 (Jackson 2026-12-11): in the parchment blueprint room, opens on a fast spin (the whip out of the king's
    orbit), and renders `extra` frames of drift past N for the dissolve into the firing section."""
    (stage_fn or dark_stage)()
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
    keys = build_cam_keys(whip, extra)
    R = Rig(M); R.key(keys, dof=2.8)
    cd = R.cam.data
    for f, v in ((1, 2.8), (115, 4.0), (134, 4.0), (150, 2.8), (200, 2.8), (210, 8.0)):
        cd.dof.aperture_fstop = v; cd.dof.keyframe_insert("aperture_fstop", frame=f)
    json.dump(dict(fps=FPS, n=N, extra=extra, lands=lands, stone_land=192, hits=[10, 100, 145, 175, 190], whips=[[64, 78], [112, 134], [184, 198]]),
              open(os.path.join(S.OUT, f"{S.SHOT}_meta.json"), "w"))


def build_cam_keys(whip=False, extra=0):
    """The build's camera, frames 1..N+extra, as (t, pos, aim, lens, roll, 'lin') in the machine frame. Shared with
    S002FIRE, whose first frames repeat the last `extra` frames exactly (the blueprint room dissolves into the world)."""
    A, B = Vector((0, 0, 3.5)), Vector((0, 0, 4.6))
    pre = [(polar(-250, 24, 3.4), A, 64, 14), (polar(-175, 25, 2.6), A, 62, 6)] if whip else []
    ctrl = pre + [(polar(-110, 26, 2.2), A, 60, 0), (polar(-95, 20, 2.0), A, 68, -6), (polar(-60, 12, 1.2), A, 85, -18),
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
        if whip: v += 7.0 * math.exp(-(f - 1) / 7.0)   # S002: lands out of a fast spin, decelerating over ~1 s
        else: v *= 0.65 + 0.35 * min(1.0, f / 24)  # starts already moving, settles in over 1 s
        return v * (1 - 0.65 * T2._bez_ease(max(0.0, (f - 200) / 40)))
    acc = [0.0]
    for f in range(2, N + 1): acc.append(acc[-1] + spd(f))
    keys = []
    for f in range(1, N + 1):
        d = acc[f - 1] / acc[-1] * cum[-1]; j = max(0, min(len(cum) - 2, next((q for q in range(len(cum)) if cum[q] >= d), len(cum) - 1) - 1))
        t = (d - cum[j]) / max(1e-6, cum[j + 1] - cum[j]); a_, b_ = dense[j], dense[j + 1]
        keys.append(((f - 1) / FPS, tuple(a_[0].lerp(b_[0], t)), tuple(a_[1].lerp(b_[1], t)), lens_for(a_[2] + (b_[2] - a_[2]) * t), a_[3] + (b_[3] - a_[3]) * t, "lin"))
    if os.environ.get("LODESTONE_ASPECT") == "9x16":   # vertical frame is narrow: fly the same path 25% closer in
        keys = [(k[0], (k[1][0] * 0.75, k[1][1] * 0.75, k[1][2]), k[2], k[3], k[4], k[5]) for k in keys]
    if extra:   # keep drifting the same way, slowing, for the dissolve frames
        v = Vector(keys[-1][1]) - Vector(keys[-2][1])
        for k in range(1, extra + 1):
            p_ = Vector(keys[-1][1]) + v * (1 - k / (extra + 4))
            keys.append(((N + k - 1) / FPS, tuple(p_), keys[-1][2], keys[-1][3], keys[-1][4], "lin"))
    return keys


def S002OPEN():
    """Short S002, first 12.5 s (Jackson 2026-12-11), vertical. Shot A (f1-232) is ONE uncut move:
    a very fast fly-in from over the castle across the valley that stops in front of King Edward (he crosses his
    arms on 'refused a surrender'), then the same path flown backwards, which stops just past the battlements,
    behind the defenders. Shot B (f233-300), a hard cut: low orbit on the king with the Warwolf behind him."""
    PP = S.PP
    M, tgt = stage(elev=22)
    at = M.root.matrix_world.translation.copy()
    cx, cy, a = SC.CRAG
    def P(u, v): return Vector((cx + u * math.cos(a) - v * math.sin(a), cy + u * math.sin(a) + v * math.cos(a), 0))
    dw = (P(22, -14) - P(8, -26)).normalized(); nrm = Vector((-dw.y, dw.x, 0))
    if nrm.dot(Vector((at.x - tgt.x, at.y - tgt.y, 0))) < 0: nrm = -nrm   # outward, toward the camp
    dg = bpy.context.evaluated_depsgraph_get()
    def top_z(p):  # highest surface under p (wall-walk or merlon)
        hit, loc, *_ = F.sc.ray_cast(dg, Vector((p.x, p.y, 100)), Vector((0, 0, -1)))  # below the aerial fog volume
        return loc.z if hit else K.height(p.x, p.y)
    walk = min(top_z(tgt + dw * k) for k in (-0.2, 0.0, 0.2))
    # defenders on the wall-walk between the merlons, facing out at the camp; one waves the white flag
    yaw_out = math.degrees(math.atan2(nrm.x, -nrm.y)); rr = random.Random(21); i = 0
    last_k = -99
    for k in [x * 0.45 for x in range(-20, 21)]:
        p = tgt + dw * k; z = top_z(p); zl = min(z, top_z(p + dw * 0.9), top_z(p - dw * 0.9))
        if z > zl + 0.4 or abs(z - walk) > 3 or k - last_k < 1.7 or i >= 7: continue   # merlon, off the wall, or too close
        pose = "wave_flag" if i == 3 else rr.choice(["watch", "stand", "watch", "hands_hips"])
        PP.person2((p.x, p.y, z), yaw_out + rr.uniform(-15, 15), "defender", pose, rr.uniform(1.66, 1.8), seed=300 + i); i += 1; last_k = k
    print("DEFENDERS", i, "walk z", round(walk, 1), "tgt", tuple(round(v, 1) for v in tgt), "ground@tgt", round(K.height(tgt.x, tgt.y), 1))
    for k in (-0.2, 0, 0.2):
        hit, loc, nn, ix, ob, mx = F.sc.ray_cast(dg, Vector(((tgt + dw * k).x, (tgt + dw * k).y, 100)), Vector((0, 0, -1))); print("RAY", k, hit, tuple(round(v, 1) for v in loc), ob.name if ob else None)
    # the king, 14 m in front of the machine toward the castle, facing the castle; two soldiers behind him
    d = Vector((tgt.x - at.x, tgt.y - at.y, 0)).normalized(); side = Vector((-d.y, d.x, 0))
    kp = at + d * 14; kp.z = K.height(kp.x, kp.y)
    yaw_k = math.degrees(math.atan2(d.x, -d.y))
    king = PP.person2((kp.x, kp.y, kp.z), yaw_k, "king", "stand", 1.88, seed=7, animate_arms=True)
    PP.cross_arms(king, 63, 80)   # 'refused a surrender' (word at 2.69 s = f65)
    for sx in (-1, 1):
        q = kp - d * 2.2 + side * sx * 2.4; PP.person2((q.x, q.y, K.height(q.x, q.y)), yaw_k + sx * 8, "soldier", "stand", 1.78, seed=60 + sx)
    head = kp + Vector((0, 0, 1.66))
    hit, loc, nn, ix, ob, mx = F.sc.ray_cast(dg, Vector((kp.x, kp.y, 100)), Vector((0, 0, -1))); print("KING", tuple(round(v, 1) for v in kp), "ray", tuple(round(v, 1) for v in loc), ob.name if ob else None)
    up = Vector((0, 0, 1))
    C0 = P(-6, 0); C0.z = walk                                   # castle centre, wall-walk height
    face = head + d * 2.6 + Vector((0, 0, -0.05)) + side * 0.25    # stop: medium close-up of the king
    P0 = C0 - nrm * 30; P0.z = walk + 30                           # fly-in start: high behind the castle, over it
    def bez(a, c, b, n=600):  # quadratic Bezier, sampled densely, with cumulative length
        pts = [a * (1 - t) ** 2 + c * 2 * t * (1 - t) + b * t * t for t in (i / n for i in range(n + 1))]
        cum = [0.0]
        for i in range(1, len(pts)): cum.append(cum[-1] + (pts[i] - pts[i - 1]).length)
        return pts, cum
    def clearance(D, upto=0.9):
        pts = D[0]; return min(q.z - K.height(q.x, q.y) for q in pts[:int(len(pts) * upto)])
    # FLY-IN: one straight-ish line (a gentle Bezier) from over the castle to the king. Lift the middle until the whole
    # line clears the ground by 4 m, so it never rides over the terrain's bumps (Jackson 2026-12-11)
    ctrl = P0.lerp(face, 0.5)
    for _ in range(40):
        Din = bez(P0, ctrl, face)
        if clearance(Din) >= 4.0: break
        ctrl = ctrl + up * 2.0
    assert clearance(Din) >= 4.0, "fly-in line hits the ground"
    def at_dist(D, s):
        pts, cum = D; s = max(0.0, min(cum[-1], s))
        j = next((q for q in range(1, len(cum)) if cum[q] >= s), len(cum) - 1)
        t = (s - cum[j - 1]) / max(1e-6, cum[j] - cum[j - 1]); return pts[j - 1].lerp(pts[j], t)
    keys = []
    def k_(f, pos, aim, lens):
        pos = Vector(pos); pos.z = max(pos.z, K.height(pos.x, pos.y) + 1.1)   # never under the ground
        keys.append(((f - 1) / FPS, (lambda _f, v=tuple(pos): v), (lambda _f, v=tuple(aim): v), lens, 0.0, "lin"))   # world coords
    F_IN, F_HOLD, F_END = 44, 92, 244   # +12 frames on the defenders (Jackson 2026-12-11), taken from shot B
    for f in range(1, F_IN + 1):        # flat out on frame 1, brakes hard into the king (ease-out quartic), straight line
        u = (f - 1) / (F_IN - 1); s = 1 - (1 - u) ** 4
        k_(f, at_dist(Din, s * Din[1][-1]), head, 30 + 20 * u)
    for f in range(F_IN + 1, F_HOLD + 1):   # in front of the king: a slow push, never still
        u = (f - F_IN) / (F_HOLD - F_IN); k_(f, face - d * 0.45 * u + side * 0.12 * u, head, 50)
    last = face - d * 0.45 + side * 0.12
    # PULL-OUT + REVEAL + ORBIT, one path: back up the fly-in line to a high point behind the castle (whole castle in
    # frame), then orbit round it, descending, to stop in front of the wall facing the defenders.
    th0 = math.atan2((P0 - C0).y, (P0 - C0).x); r0 = (P0 - C0).to_2d().length
    Fr = tgt + nrm * 6.5; Fr.z = walk + 2.0                          # final: in front of the defenders, just above their eyes
    thF = math.atan2((Fr - C0).y, (Fr - C0).x); rF = (Fr - C0).to_2d().length
    dth = (thF - th0 + math.pi) % (2 * math.pi) - math.pi
    assert abs(math.degrees(dth)) > 100, f"orbit too small {math.degrees(dth):.0f}"
    back = list(reversed(Din[0]))
    # One spiral from the end of the fly-out line: it starts moving straight outward (the angle eases in), sweeps a
    # wide, shallow curve round the castle at RO with the whole castle in frame, and only in its last third closes in
    # and drops to the defenders (Jackson 2026-12-11: no rough turn from fly-out to orbit).
    RO = 64.0; spiral = []
    def ss(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
    for i in range(1, 401):
        u = i / 400; th = th0 + dth * ss(u) ** 1.15
        w = ss((u - 0.64) / 0.36); r = r0 + (RO - r0) * ss(u / 0.4); r = r + (rF - r) * w
        z = P0.z + (walk + 36 - P0.z) * ss(u / 0.4); z = z + (walk + 30 - (walk + 36)) * ss((u - 0.4) / 0.24); z = z + (Fr.z - (walk + 30)) * w
        q = C0 + Vector((math.cos(th) * r, math.sin(th) * r, 0)); q.z = max(z, K.height(q.x, q.y) + 3.0); spiral.append(q)
    spiral[-1] = Fr
    raw = [last] + back + spiral
    # resample at 1 m spacing, then smooth over +-18 m (ends pinned): every corner becomes a wide curve
    rc = [0.0]
    for i in range(1, len(raw)): rc.append(rc[-1] + (raw[i] - raw[i - 1]).length)
    pts = [at_dist((raw, rc), min(rc[-1], m)) for m in range(0, int(rc[-1]) + 1)] + [raw[-1]]
    for _ in range(4):
        L_ = len(pts); hw = [min(18, k, L_ - 1 - k) for k in range(L_)]   # symmetric windows that shrink at the ends: no end pull
        pts = [sum(pts[k - hw[k]:k + hw[k] + 1], Vector()) / (2 * hw[k] + 1) for k in range(L_)]
    for _ in range(3):   # ground clearance as a smooth lift (a hard clamp over the crag edge put kinks in the path)
        k0 = int(rc[len(back)])   # the fly-in line (already checked for 4 m clearance) is left as it is
        need = [0.0 if k < k0 else max(0.0, K.height(q.x, q.y) + 3.5 - q.z) for k, q in enumerate(pts)]
        need = [max(need[max(0, k - 20):k + 21]) for k in range(len(need))]
        need = [sum(need[max(0, k - 20):k + 21]) / len(need[max(0, k - 20):k + 21]) for k in range(len(need))]
        for k, q in enumerate(pts):
            if 0 < k < len(pts) - 1: q.z += need[k]
    cum = [0.0]
    for i in range(1, len(pts)): cum.append(cum[-1] + (pts[i] - pts[i - 1]).length)
    Dout = (pts, cum); d_back = rc[len(back)]; nb_m = int(d_back); nb, nr = nb_m, 0; ns = len(pts) - nb_m
    def aim_at(idx):   # the king while flying back; eases to the castle as the spiral opens; to the defenders at the end
        if idx <= nb: return head
        u = (idx - nb) / ns
        a = head.lerp((C0 + up * 5).lerp(tpos, 0.45), ss(u / 0.3))    # frame the castle and the title above it together
        return a.lerp(Vector((tgt.x, tgt.y, walk + 1.5)), ss((u - 0.66) / 0.34))
    orbit = spiral
    # 3D title: "STIRLING / CASTLE" hangs in the air on the fly-out line over the castle (the camera passes through the
    # gap between the two lines), facing where the camera is when the whole castle is in view. Hidden on the fly-in.
    hi = [q for q in range(len(back)) if back[q].z > walk + 24] or [len(back) - 1]
    kt = min(hi, key=lambda q: (back[q].to_2d() - C0.to_2d()).length)      # on the camera's line, above the tower tops
    tpos = back[kt].copy(); view = spiral[int(ns * 0.3)]
    cu = bpy.data.curves.new("title", "FONT"); cu.body = "STIRLING\nCASTLE"; cu.align_x = "CENTER"; cu.align_y = "CENTER"
    try: cu.font = bpy.data.fonts.load(os.path.join(HERE, "..", "overlay", "fonts", "IMFeENsc28P.ttf"))
    except Exception as e: print("title font", e)
    cu.size = 4.2; cu.space_line = 1.6; cu.extrude = 0.12; cu.bevel_depth = 0.03
    title = bpy.data.objects.new("title3d", cu); bpy.context.collection.objects.link(title)
    vv = (view - tpos); title.location = tpos
    title.rotation_euler = (math.radians(90) - math.atan2(vv.z, vv.to_2d().length) * 0.5, 0, math.atan2(vv.x, -vv.y))
    tm = bpy.data.materials.new("title_mat"); tm.use_nodes = True; nt = tm.node_tree; bs = nt.nodes.get("Principled BSDF")
    if bs:
        bs.inputs["Base Color"].default_value = (1.0, 0.93, 0.78, 1)
        for k_name in ("Emission Color", "Emission"):
            if k_name in bs.inputs: bs.inputs[k_name].default_value = (1.0, 0.9, 0.7, 1)
        if "Emission Strength" in bs.inputs: bs.inputs["Emission Strength"].default_value = 2.5
    cu.materials.append(tm); title_bsdf = bs
    for f, hide in ((1, True), (F_HOLD, True), (F_HOLD + 1, False), (F_END, False), (F_END + 1, True)):
        title.hide_render = hide; title.keyframe_insert("hide_render", frame=f)
    print("TITLE at", tuple(round(v, 1) for v in tpos), "path idx", kt, "of", len(back))
    # speed: launches hard, flies, eases into the final framing but never fully stops (drift to F_END)
    sp = [0.0]
    for f in range(F_HOLD + 1, F_END + 1):
        u = (f - F_HOLD) / (F_END - F_HOLD)
        # launches, flies (a touch faster than before), then slows right down on the defenders for the last ~0.8 s
        ut = 1 - 20 / (F_END - F_HOLD); w_ = max(0.0, min(1.0, (u - 0.58) / (ut - 0.58))); w_ = w_ * w_ * (3 - 2 * w_)
        v = min(1.0, u / 0.09) * (1.0 - 0.94 * w_)
        sp.append(sp[-1] + v)
    for n_, f in enumerate(range(F_HOLD + 1, F_END + 1), 1):
        s = sp[n_] / sp[-1] * cum[-1]; pos = at_dist(Dout, s)
        idx = next((q for q in range(1, len(cum)) if cum[q] >= s), len(cum) - 1)
        lens = 50 - 28 * min(1.0, n_ / 30) if idx <= nb + nr else 22 + 8 * ((idx - nb - nr) / len(orbit)) ** 2
        k_(f, pos, aim_at(idx), lens)
    # smooth the look direction over +-8 frames on the pull-out (no whip-pans as the aim moves from king to castle)
    seg = list(range(F_HOLD, F_END)); P_ = [Vector(keys[i][1](0)) for i in seg]; A_ = [Vector(keys[i][2](0)) for i in seg]
    Dn = [(A_[i] - P_[i]).normalized() for i in range(len(seg))]
    for _ in range(3):
        L_ = len(Dn); Dn = [sum(Dn[i - min(8, i, L_ - 1 - i):i + min(8, i, L_ - 1 - i) + 1], Vector()).normalized() for i in range(L_)]
    for j, i in enumerate(seg):
        t_, _, _, l_, r_, m_ = keys[i]; tg_ = P_[j] + Dn[j] * (A_[j] - P_[j]).length
        keys[i] = (t_, keys[i][1], (lambda _f, v=tuple(tg_): v), l_, r_, m_)
    print("FLY in", round(Din[1][-1]), "out", round(cum[-1]), "orbit deg", round(math.degrees(dth)))
    # CHECKS (stop the render): the camera never comes within 2.5 m of the castle, the defenders or the ground on the
    # fly-out, and its heading and travel direction never jump between frames (no glitched frames, no rough turns)
    from mathutils.bvhtree import BVHTree
    dg2 = bpy.context.evaluated_depsgraph_get(); trees = []
    for o in bpy.data.objects:
        if o.type == "MESH" and not o.hide_render and o.name != "title3d" and (o.matrix_world.translation.to_2d() - C0.to_2d()).length < 70 and not o.name.startswith(("terrain", "aerial", "water", "river")):
            try: trees.append(BVHTree.FromObject(o, dg2))
            except Exception: pass
    cams = [(Vector(k[1](0)), Vector(k[2](0))) for k in keys]
    for n_, (pc, ac) in enumerate(cams[F_HOLD:F_END - 8], F_HOLD + 1):
        for tr_ in trees:
            hit = tr_.find_nearest(pc)
            assert hit[0] is None or hit[3] > 2.5, f"camera within {hit[3]:.1f} m of the castle at frame {n_}"
    for n_ in range(F_HOLD + 1, F_END - 1):
        d0 = (cams[n_][1] - cams[n_][0]).normalized(); d1 = (cams[n_ + 1][1] - cams[n_ + 1][0]).normalized()
        assert d0.angle(d1) < math.radians(4.0), f"camera heading jumps {math.degrees(d0.angle(d1)):.1f} deg at frame {n_ + 1}"
        v0 = cams[n_][0] - cams[n_ - 1][0]; v1 = cams[n_ + 1][0] - cams[n_][0]
        if v0.length > 0.25 and v1.length > 0.25: assert v0.angle(v1) < math.radians(9.0), f"camera path turns {math.degrees(v0.angle(v1)):.1f} deg at frame {n_ + 1}"
    print("CAMERA CHECKS OK")
    prev = None
    for f in range(F_HOLD, F_END + 1):
        cpos = Vector(keys[f - 1][1](0)); vv = cpos - title.location
        yaw = math.atan2(vv.x, -vv.y)
        if prev is not None: yaw = prev + (yaw - prev + math.pi) % (2 * math.pi) - math.pi
        prev = yaw; title.rotation_euler = (math.radians(90) - min(math.radians(30), max(0.0, math.atan2(vv.z, vv.to_2d().length))) * 0.6, 0, yaw)
        title.keyframe_insert("rotation_euler", frame=f)
    if title_bsdf and "Alpha" in title_bsdf.inputs:
        F_FADE = F_HOLD + int((F_END - F_HOLD) * 0.74)
        for f, a_ in ((F_FADE, 1.0), (F_FADE + 14, 0.0)):
            title_bsdf.inputs["Alpha"].default_value = a_; title_bsdf.inputs["Alpha"].keyframe_insert("default_value", frame=f)
        print("TITLE fades", F_FADE, F_FADE + 14)
    os.environ["LODESTONE_BLURPOS"] = "START"   # no motion-blur smear back across the hard cut
    R = Rig(M); R.key(keys, dof=None, fa=1, fb=F_END)
    # Shot B: hard cut, low on the king, orbiting as it rises, the Warwolf looming behind him
    def orb(f):
        u = (f - F_END - 1) / (300 - F_END - 1); ue = u * (2 - u)
        ang = math.radians(38 - 52 * ue); dirv = d * math.cos(ang) + side * math.sin(ang)
        return kp + dirv * (3.6 - 0.5 * ue) + Vector((0, 0, 0.45 + 0.4 * ue))
    def look(f):   # on the king; in the last 12 frames a whip-pan to the left (counter-clockwise from above, the way the
        # build's opening spin turns), accelerating, into the cut to the blueprint room
        p_ = orb(f); a_ = kp + Vector((0, 0, 1.45 + 0.2 * (f - F_END) / (300 - F_END))); w = max(0.0, (f - 288) / 12.0)
        if w <= 0: return a_
        yaw = math.radians(120 * w ** 2.2); v_ = a_ - p_
        return p_ + Matrix.Rotation(yaw, 3, "Z") @ v_
    keysB = [((f - 1) / FPS, (lambda _f, v=tuple(orb(f)): v), (lambda _f, v=tuple(look(f)): v), 24, 0.0, "lin") for f in range(F_END + 1, 301)]
    R.key(keysB, dof=None, fa=F_END + 1, fb=300)
    F.sc.render.resolution_x, F.sc.render.resolution_y = 1080, 1920
    F.sc.render.use_motion_blur = True
    for f, v in ((1, 1.0), (40, 0.8), (46, 0.4), (92, 0.4), (98, 1.0), (144, 0.9), (152, 0.4), (F_END - 1, 0.4), (F_END, 0.0), (F_END + 1, 0.5), (282, 0.5), (300, 1.0)):
        F.sc.render.motion_blur_shutter = v; F.sc.render.keyframe_insert("motion_blur_shutter", frame=f)
    # EEVEE blurs toward the next frame's camera: on the last frame before a hard cut that is the other shot, which
    # smears the two together (the 10 s glitch). No blur on that one frame, held flat up to the cut.
    for fc in K._fcurves(F.sc) if hasattr(K, "_fcurves") else []:
        for kp in fc.keyframe_points:
            if int(round(kp.co.x)) in (F_END - 1, F_END): kp.interpolation = "CONSTANT"
    json.dump(dict(fps=FPS, n=300, cut=F_END + 1, arms=[63, 80], fly_in=[1, F_IN], fly_out=[F_HOLD, F_END]),
              open(os.path.join(S.OUT, f"{S.SHOT}_meta.json"), "w"))


def S002FIRE():
    """Short S002, the firing section (vertical, 21.5 s). Opens on the build's last frames repeated exactly in the
    machine frame (the blueprint room dissolves into the world in post), pushes into the pin, which is pulled slowly
    on 'pull the pin' (Jackson 2026-12-11); ONE hard cut, then one unbroken move: slow-motion side glide, the chase,
    a rise over the curtain wall to watch the stone go through it and into a second wall, then the pull-back."""
    global N, WT_Z
    N = 516; WT_Z = 7.5
    TRIG, PULL, CUT, THROUGH = 62, 24, 70, 7.0
    VS = float(os.environ.get("S002_VS", "1"))   # which side of the stone's line the two-walls view is taken from
    bk = build_cam_keys(True, 12)[-12:]
    def cams(M, path, ev):
        tr, rl, fi, fi2 = ev["trigger"], ev["release"], ev["impact"], ev["impact2"]
        tip = M.sim.parts(M.sim.cocked(), M.sim.m)[0]["tip"]; dist = (M.imp_w.to_2d() - M.root.matrix_world.translation.to_2d()).length
        pin = (tip[0] + 0.6, 0, tip[1])
        k1 = [((k - 1) / FPS, b_[1], b_[2], b_[3], b_[4], "lin") for k, b_ in enumerate(bk, 1)]
        # from the build's end (high, on the +y side) down round the front to a macro on the pin from the +y side, with
        # the trigger post behind the pin (it hid the pin from -y); the pin slides away from camera as it is drawn
        # King Edward and two soldiers where the opening left them (14 m in front of the machine toward the castle),
        # arms folded; he accepts the surrender at the very end (Jackson 2026-12-11)
        at = M.root.matrix_world.translation.copy(); dk = Vector((M.imp_w.x - at.x, M.imp_w.y - at.y, 0)).normalized(); sk = Vector((-dk.y, dk.x, 0))
        kp = at + dk * 14; kp.z = K.height(kp.x, kp.y); yaw_k = math.degrees(math.atan2(dk.x, -dk.y))
        king = PP.person2((kp.x, kp.y, kp.z), yaw_k, "king", "stand", 1.88, seed=7, animate_arms=True)
        PP.cross_arms(king, 1, 2); PP.accept_terms(king, N - 26, N - 16, N - 4)
        for sx in (-1, 1):
            q = kp - dk * 2.2 + sk * sx * 2.4; PP.person2((q.x, q.y, K.height(q.x, q.y)), yaw_k + sx * 8, "soldier", "stand", 1.78, seed=60 + sx)
        head = kp + Vector((0, 0, 1.66)); M.king_head = head
        # END (Jackson 2026-12-11): one clean straight pull-back off the walls, fast then braking to a near-stop with the
        # whole arc in frame; a beat to take it in; then a fast fly back over the camp to the king, ending on him
        R0 = M.root.matrix_world
        def w(p): return R0 @ Vector(p)
        Bp = M.imp_w + R0.to_3x3() @ Vector((4, -12, 30)); Ba = M.imp_w + R0.to_3x3() @ Vector((-THROUGH * 0.6, 0, -1))
        Wp = w((-dist * 0.5, -90, 48)); Wa = w((-dist * 0.5, 0, 16)); Wp2 = w((-dist * 0.5 + 3, -88, 47))
        Kp = head + dk * 3.0 + sk * 0.6 + Vector((0, 0, -0.1)); Ka = head + Vector((0, 0, -0.08))
        FB, FW, FH, FE = 421, 458, 470, N   # 40.0 s, 41.5 s, 42.0 s, 44 s in the Short
        def prof(n_, ramp):   # cumulative, normalised: ramp up over `ramp` of the move, then brake to a crawl
            v = [min(1.0, (i + 0.5) / (n_ * ramp)) * (1 - (i + 0.5) / n_) ** 1.5 + 0.01 for i in range(n_)]
            c = [0.0]
            for x in v: c.append(c[-1] + x)
            return [x / c[-1] for x in c]
        endk = []; pb = prof(FW - FB, 0.08)
        for i, f in enumerate(range(FB, FW + 1)):
            u = pb[i]; endk.append(((f - 1) / FPS, (lambda _f, v=tuple(Bp.lerp(Wp, u)): v), (lambda _f, v=tuple(Ba.lerp(Wa, u)): v), 28 - 8 * u, 0, "lin"))
        for f in range(FW + 1, FH + 1):   # the beat: a slow drift, the whole arc in frame
            u = (f - FW) / (FH - FW); endk.append(((f - 1) / FPS, (lambda _f, v=tuple(Wp.lerp(Wp2, u)): v), (lambda _f, v=tuple(Wa): v), 20, 0, "lin"))
        def eio_(x): return x * x * x * (x * (6 * x - 15) + 10)
        for f in range(FH + 1, FE + 1):   # fly back over the camp to the king: smooth start, fast, gentle landing
            u = eio_((f - FH) / (FE - FH)); a_ = eio_(min(1.0, (f - FH) / ((FE - FH) * 0.55)))
            mid = Wp2.lerp(Kp, u) + Vector((0, 0, 10 * math.sin(math.pi * u) * (1 - u)))
            endk.append(((f - 1) / FPS, (lambda _f, v=tuple(mid): v), (lambda _f, v=tuple(Wa.lerp(Ka, a_)): v), 20 + 20 * u, 0, "lin"))
        M.end_keys = endk; M.fly_king = FH
        PV = os.environ.get("S002_PINVIEW", "side")   # tested oblique and top on stills: the arm or crew hide the pin; side is clearest
        if PV == "oblique":   # front-quarter, the post behind the pin: the draw reads as a slide to the right
            pm = (pin[0], -0.35, pin[2]); k1 += [(22 / FPS, (pin[0] - 4.5, 6.5, 3.4), pm, 40, 0, "lin"),
                   ((tr - PULL - 6) / FPS, (pin[0] - 2.3, 1.5, pin[2] + 0.55), pm, 50, 0, "lin"), ((tr - 2) / FPS, (pin[0] - 2.1, 1.35, pin[2] + 0.5), pm, 52, 0, "lin"),
                   ((CUT - 2) / FPS, (pin[0] - 2.0, 1.3, pin[2] + 0.55), (pin[0] - 0.6, -0.2, pin[2] + 0.3), 48, 0, "lin")]
        elif PV == "top":   # from above and to the side, so the pin's 1 m draw slides ACROSS the frame
            pm = (pin[0] + 0.15, -0.5, pin[2]); k1 += [(22 / FPS, (pin[0] - 3.0, 6.0, 4.6), pm, 40, 0, "lin"),
                   ((tr - PULL - 6) / FPS, (pin[0] + 0.5, 1.9, pin[2] + 2.2), pm, 42, 0, "lin"), ((tr - 2) / FPS, (pin[0] + 0.45, 1.7, pin[2] + 2.0), pm, 44, 0, "lin"),
                   ((CUT - 2) / FPS, (pin[0] + 0.4, 1.6, pin[2] + 2.0), (pin[0] - 0.4, -0.3, pin[2]), 40, 0, "lin")]
        else:
            k1 += [(22 / FPS, (pin[0] - 4.5, 7.5, 3.6), pin, 40, 0, "lin"), ((tr - PULL - 6) / FPS, (pin[0] - 1.6, 2.6, 1.35), pin, 50, 0, "lin"),
               ((tr - 2) / FPS, (pin[0] - 1.3, 2.2, 1.25), pin, 54, 0, "lin"), ((CUT - 2) / FPS, (pin[0] - 1.2, 2.1, 1.3), (pin[0] - 0.6, 0, pin[2] + 0.3), 50, 0, "lin")]
        return [(1, CUT - 1, k1),
                (CUT, N, [((CUT - 1) / FPS, (11, -14, 2.5), (0, 0, 6), 30, 0), (130 / FPS, (5, -15.5, 3.5), (0, 0, 7), 30, 0),
                        ((rl - 10) / FPS, (-2, -15, 5.5), (-3, 0, 10), 30, 0), ((rl + 12) / FPS, st(M, path, 6, -16, 4), st(M, path), 30, 0),
                        ((rl + 36) / FPS, st(M, path, 1, -11, 3), st(M, path), 35, 0), ((fi - 40) / FPS, st(M, path, 2, -12, 3.5), st(M, path), 35, 0),
                        ((fi - 22) / FPS, tg(M, 30, -20, 4), st(M, path), 35, 0), ((fi - 6) / FPS, tg(M, 20, -17, 6.5), tg(M, 0, 0, 0), 32, 0),
                        ((fi + 2) / FPS, tg(M, 4, -6, 22), tg(M, -THROUGH * 0.5, 0, -1), 30, 0),   # bird's-eye over the curtain: both walls
                        ((fi2 + 6) / FPS, tg(M, 2, -7, 24), tg(M, -THROUGH * 0.6, 0, -1), 30, 0),
                        ((fi2 + 26) / FPS, tg(M, 4, -11, 28), tg(M, -THROUGH * 0.6, 0, -1), 28, 0)] + M.end_keys)]
    wk = lambda ti: [(-3, 1.0), (0.0, 1.0), (0.12, 0.24), (RT + 0.05, 0.24), (RT + 0.4, 0.8), (ti - 0.12, 0.8), (ti + 0.02, 0.4),
                     (ti + 0.55, 0.4), (ti + 1.0, 0.85), (30, 0.85)]
    M = fire_clip(wk, -(TRIG - 1) / FPS + 1e-4, cams, 22, dof=5.6, through=THROUGH, pin_pull=PULL)
    T = json.load(open(os.path.join(S.OUT, f"{S.SHOT}_meta.json"))); ev = T["events"]
    print("TWO WALLS", ev.get("impact"), ev.get("impact2"))
    assert ev["trigger"] == TRIG and 190 <= ev["release"] <= 235 and 300 <= ev["impact"] <= 356 and ev["impact2"] - ev["impact"] >= 10, f"S002FIRE timing off {ev}"
    # the first 12 frames must be the build's last 12, exactly (in the machine frame), or the dissolve will swim
    cam = F.sc.camera; rootinv = M.root.matrix_world.inverted()
    for k in (1, 6, 12):
        F.sc.frame_set(k); pc = rootinv @ cam.matrix_world.translation; pb = Vector(bk[k - 1][1])
        assert (pc - pb).length < 0.05, f"fire frame {k} camera {tuple(pc)} != build {tuple(pb)}"
    print("DISSOLVE MATCH OK")


BUILD = dict(S002BUILD=S002BUILD, S002FIRE=S002FIRE, S002OPEN=S002OPEN, TEST=TEST, BUILDSEQ=BUILDSEQ, LODESTONE=LODESTONE, MUSTARD=MUSTARD, ANIMAGRAFFS=ANIMAGRAFFS,
             JAREDOWEN=JAREDOWEN, REALENG=REALENG, PRIMAL=PRIMAL)

if __name__ == "__main__":
    p = bpy.context.preferences.addons["cycles"].preferences
    try:
        p.compute_device_type = "METAL"; p.get_devices()
        for d in p.devices: d.use = True
    except Exception: pass
    F.mats(); random.seed(7); BUILD[S.SHOT]()
    if os.environ.get("LODESTONE_ASPECT") == "9x16":   # some shot builders call F.camera(), which resets 1920x1080: enforce it last
        F.sc.render.resolution_x, F.sc.render.resolution_y = 1080, 1920
    rx, ry = F.sc.render.resolution_x, F.sc.render.resolution_y
    if os.environ.get("LODESTONE_ASPECT") == "9x16": assert rx < ry, f"render is {rx}x{ry} but LODESTONE_ASPECT=9x16"
    print("RESOLUTION", rx, ry)
    if os.environ.get("LODESTONE_CAMDUMP"):
        fr_ = int(os.environ["LODESTONE_CAMDUMP"]); F.sc.frame_set(fr_); cam_ = F.sc.camera
        roots = [o for o in bpy.data.objects if o.name.startswith("root") or o.name == "treb_root"]
        print("CAMDUMP", fr_, "lens", round(cam_.data.lens, 2), "sensor", cam_.data.sensor_width, cam_.data.sensor_fit, "roots", [(o.name, tuple(round(c, 2) for c in o.matrix_world.to_scale())) for o in roots][:3])
        if roots: print("CAMDUMP local", tuple(round(c, 2) for c in roots[0].matrix_world.inverted() @ cam_.matrix_world.translation), "fwd", tuple(round(c, 3) for c in roots[0].matrix_world.inverted().to_3x3() @ (cam_.matrix_world.to_3x3() @ Vector((0, 0, -1)))))
    if os.environ.get("LODESTONE_DRYRUN") == "1": print("DRYRUN_OK", S.SHOT, len(bpy.data.objects)); sys.exit(0)
    if os.environ.get("LODESTONE_STEP"): F.sc.frame_step = max(1, int(os.environ["LODESTONE_STEP"]))
    F.render(samples=int(os.environ.get("LODESTONE_SAMPLES", "16")), anim=(S.F0, S.F1, S.SHOT))
