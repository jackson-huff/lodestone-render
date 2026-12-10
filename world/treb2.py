"""Warwolf v2: a detailed counterweight trebuchet built from named parts, driven by real physics (world/trebsim.py).

  T = build(at, target)            -> builds the machine at `at`, yawed so it throws at `target` (checked)
  T.fire(f0, timewarp)              -> keys arm, hinged counterweight, sling and stone from the simulation
  T.assemble(f0, f1, order)         -> Lenny-style build: every part flies in from off-screen into place
  check_aim(T, target)              -> raises if the machine or its throw does not point at the target

Machine frame: x along the machine with the TARGET AT -x, y across, z up. Geometry matches trebsim.Treb.
"""
import math, random
import bpy
from mathutils import Vector, Matrix, Euler
import frames as F
import kit as K
import trebsim as TS

AIM_TOL_DEG = 4.0


class Machine:
    pass


def _wood(dark=False):
    return F.M["wood_dark" if dark else "wood"]


def _obj(o, parent, group, order, T, outline=True):
    o.parent = parent; o.matrix_parent_inverse = parent.matrix_world.inverted() if parent else Matrix()
    T.parts.append(dict(obj=o, group=group, order=order))
    if outline and o.type == "MESH": K.outline(o, 0.02)
    return o


def _beam(T, parent, p0, p1, w, h, group, order, dark=False, name="beam"):
    o = F.beam(p0, p1, w, h, "wood_dark" if dark else "wood", name); return _obj(o, parent, group, order, T)


def _box(T, parent, loc, size, mat, group, order, b=0.03):
    o = F.box(loc, size, mat, b); return _obj(o, parent, group, order, T)


def _cyl(T, parent, loc, r, d, mat, rot, group, order, v=20):
    o = F.cyl(loc, r, d, mat, rot, v); return _obj(o, parent, group, order, T)


def _band(T, parent, loc, w, h, axis_rot, group, order):
    """Iron strap wrapped round a beam (a thin box shell)."""
    o = F.box(loc, (0.06, w + 0.04, h + 0.04), "iron", 0.01); o.rotation_euler = axis_rot
    return _obj(o, parent, group, order, T, outline=False)


def build(at=(0, 0, 0), target=(-150, 60, 0), sim=None, cut=False, seed=3):
    """Build the machine at `at` (z None = terrain height) facing `target` (world xy)."""
    rr = random.Random(seed); T = Machine(); T.parts = []; T.sim = sim or TS.Treb()
    s = T.sim; H, L1, L2, Lh, Ls = s.H, s.L1, s.L2, s.Lh, s.Ls
    z0 = K.height(at[0], at[1]) if at[2] is None else at[2]
    d = Vector((target[0] - at[0], target[1] - at[1]))
    yaw = math.atan2(-d.y, -d.x)  # rotate the machine's -x onto the target direction
    root = F.empty("treb_root", (0, 0, 0)); T.root = root  # built at the origin, moved and turned at the end
    bpy.context.view_layer.update()
    order = 0
    # ---- base: sills, cross sills, pegs
    for y in (-1.6, 1.6):
        _beam(T, root, (-5.2, y, 0.22), (7.2, y, 0.22), 0.44, 0.44, "base", order, True, "sill"); order += 1
    for x in (-4.4, -1.6, 1.6, 4.4, 6.6):
        _beam(T, root, (x, -2.1, 0.56), (x, 2.1, 0.56), 0.36, 0.3, "base", order, True, "cross"); order += 1
    # trough under the frame, toward the target
    for y in (-0.42, 0.42):
        _beam(T, root, (-7.0, y, 0.06), (1.0, y, 0.06), 0.14, 0.12, "trough", order, False, "rail"); order += 1
    _box(T, root, (-3.0, 0, 0.02), (8.0, 0.8, 0.04), "wood_dark", "trough", order); order += 1
    # ---- the two A-frame trestles (front post, rear post, king post), ledgers and braces
    for side, y in ((0, -1.25), (1, 1.25)):
        _beam(T, root, (-3.2, y, 0.7), (-0.15, y, H - 0.2), 0.36, 0.36, "frame", order, False, "post"); order += 1
        _beam(T, root, (3.2, y, 0.7), (0.15, y, H - 0.2), 0.36, 0.36, "frame", order, False, "post"); order += 1
        _beam(T, root, (0, y, 0.7), (0, y, H - 0.3), 0.32, 0.32, "frame", order, False, "kingpost"); order += 1
        for zl, half in ((2.2, 2.25), (4.0, 1.25)):
            _beam(T, root, (-half, y, zl), (half, y, zl), 0.26, 0.26, "frame", order, True, "ledger"); order += 1
        _beam(T, root, (-4.8, y, 0.5), (-1.7, y, 3.4), 0.24, 0.24, "braces", order, True, "brace"); order += 1
        _beam(T, root, (6.4, y, 0.5), (1.7, y, 3.4), 0.24, 0.24, "braces", order, True, "brace"); order += 1
        sy = -1 if y < 0 else 1
        _beam(T, root, (0, sy * 3.5, 0.4), (0, y, 3.6), 0.24, 0.24, "braces", order, True, "sidebrace"); order += 1
        _beam(T, root, (-0.1, sy * 3.5, 0.3), (0.1, sy * 3.5, 0.3), 0.5, 0.4, "braces", order, True, "foot"); order += 1
        # bearing block with an iron cap, and pegs through the joints
        _box(T, root, (0, y, H - 0.05), (0.7, 0.5, 0.5), "wood_dark", "bearings", order); order += 1
        _box(T, root, (0, y, H + 0.24), (0.76, 0.54, 0.1), "iron", "bearings", order); order += 1
        for px, pz in ((-2.5, 2.2), (2.5, 2.2), (-1.3, 4.0), (1.3, 4.0), (0, 2.2), (0, 4.0)):
            _cyl(T, root, (px, y - sy * 0.22, pz), 0.05, 0.12, "wood_dark", (math.pi / 2, 0, 0), "pegs", order, 8); order += 1
    # ---- windlass at the rear: two posts and a drum with spokes, the hauling rope
    for y in (-1.0, 1.0):
        _beam(T, root, (6.6, y, 0.6), (6.6, y, 1.9), 0.26, 0.26, "windlass", order, True, "wpost"); order += 1
    _cyl(T, root, (6.6, 0, 1.75), 0.28, 2.1, "wood", (math.pi / 2, 0, 0), "windlass", order); order += 1
    for k in range(4):
        a = k * math.pi / 4
        for y in (-0.85, 0.85):
            _beam(T, root, (6.6 - 0.95 * math.cos(a), y, 1.75 - 0.95 * math.sin(a)), (6.6 + 0.95 * math.cos(a), y, 1.75 + 0.95 * math.sin(a)), 0.07, 0.07, "windlass", order, False, "spoke"); order += 1
    # ---- axle and the arm (child of the pivot so it can turn)
    pivot = F.empty("treb_pivot", (0, 0, 0)); pivot.parent = root; pivot.location = (0, 0, H); T.pivot = pivot
    bpy.context.view_layer.update()
    _cyl(T, root, (0, 0, H), 0.2, 3.2, "iron", (math.pi / 2, 0, 0), "axle", order); order += 1
    W = lambda x, y, z: Vector((x, y, z))  # arm parts are made in world space at theta = 0, then parented
    def at_arm(v): return Vector(v) + Vector((0, 0, H))
    # tapered arm made of two laminated timbers with iron bands and rope lashings
    for yy in (-0.13, 0.13):
        o = F.beam(at_arm((-L2 - 0.2, yy, 0)), at_arm((L1, yy, 0)), 0.26, 0.58, "wood", "arm")
        o.scale = (1, 1, 1); _obj(o, pivot, "arm", order, T); order += 1
    o = F.beam(at_arm((L1 * 0.55, 0, 0)), at_arm((L1 + 0.3, 0, 0)), 0.3, 0.3, "wood", "armtip"); _obj(o, pivot, "arm", order, T); order += 1
    for x in (-2.2, -1.2, -0.45, 0.45, 1.6, 3.0, 4.4, 5.8, 7.0, 8.2):
        o = F.box(at_arm((x, 0, 0)), (0.09, 0.62, 0.66 if x < 5 else 0.5), "iron", 0.01); o.rotation_euler = root.rotation_euler
        _obj(o, pivot, "bands", order, T, outline=False); order += 1
    for x in (2.3, 6.4):
        for k in range(5):
            o = F.cyl(at_arm((x + k * 0.07, 0, 0)), 0.34, 0.05, "rope", (0, math.pi / 2, 0), 16); o.rotation_euler.rotate(root.rotation_euler)
            _obj(o, pivot, "bands", order, T, outline=False); order += 1
    # release prong at the tip and the counterweight pin at the short end
    o = F.cyl(at_arm((L1 + 0.35, 0, 0.1)), 0.05, 0.5, "iron", (0, math.radians(-60), 0)); o.rotation_euler.rotate(root.rotation_euler); _obj(o, pivot, "pins", order, T, False); order += 1
    _p = F.cyl(at_arm((-L2, 0, 0)), 0.09, 1.3, "iron", (math.pi / 2, 0, 0)); _p.rotation_euler.rotate(root.rotation_euler); _obj(_p, pivot, "pins", order, T, False); order += 1
    # ---- hinged counterweight: hanger straps from the short-end pin, a plank box full of stone
    hinge = F.empty("treb_hinge"); hinge.parent = pivot; hinge.location = (-L2, 0, 0); T.hinge = hinge
    bpy.context.view_layer.update()
    def at_box(v): return Vector(v) + Vector((-L2, 0, H))  # hanger frame (hinge at origin, hanging along -z)
    bt = Lh - 0.9  # box top below the hinge
    for yy in (-0.42, 0.42):
        o = F.beam(at_box((0, yy, 0.15)), at_box((0, yy, -bt - 0.1)), 0.16, 0.12, "wood_dark", "hanger"); _obj(o, hinge, "cw_hanger", order, T); order += 1
    o = F.beam(at_box((-1.35, 0, -bt)), at_box((1.35, 0, -bt)), 0.2, 0.2, "wood_dark", "spreader"); _obj(o, hinge, "cw_hanger", order, T); order += 1
    bw, bh = 1.8, 1.5  # fits between the trestles (posts at y +-1.25) as it swings through
    for cx in (-bw / 2, bw / 2):  # corner posts
        for cy in (-bw / 2, bw / 2):
            o = F.beam(at_box((cx, cy, -bt)), at_box((cx, cy, -bt - bh)), 0.2, 0.2, "wood_dark", "cwpost"); _obj(o, hinge, "cw_box", order, T); order += 1
    for k in range(5):  # planks on the four sides (the near side left off when cut)
        zz = -bt - 0.17 - k * 0.34
        for (p0, p1) in (((-bw / 2, -bw / 2), (bw / 2, -bw / 2)), ((-bw / 2, bw / 2), (bw / 2, bw / 2)), ((-bw / 2, -bw / 2), (-bw / 2, bw / 2)), ((bw / 2, -bw / 2), (bw / 2, bw / 2))):
            if cut and p0[1] == p1[1] == -bw / 2: continue
            o = F.beam(at_box((p0[0], p0[1], zz)), at_box((p1[0], p1[1], zz)), 0.08, 0.32, "wood", "plank"); _obj(o, hinge, "cw_box", order, T); order += 1
    o = F.box(at_box((0, 0, -bt - bh + 0.05)), (bw, bw, 0.12), "wood_dark", 0.02); o.rotation_euler = root.rotation_euler; _obj(o, hinge, "cw_box", order, T); order += 1
    for zz in (-bt - 0.25, -bt - bh + 0.25):  # iron straps round the box
        for (sx, sy) in ((bw + 0.06, 0.07), (0.07, bw + 0.06)):
            o = F.box(at_box((0, 0, zz)), (sx, sy, 0.1), "iron", 0.01); o.rotation_euler = root.rotation_euler; _obj(o, hinge, "cw_box", order, T, False); order += 1
    T.boxc = F.empty("treb_boxc"); T.boxc.parent = hinge; T.boxc.location = (0, 0, -bt - bh / 2)
    for k in range(26):  # the fill: rocks heaped in, earth on top
        o = F.rock(at_box((rr.uniform(-1.05, 1.05), rr.uniform(-1.05, 1.05), -bt - rr.uniform(0.2, 0.5))), rr.uniform(0.22, 0.38))
        _obj(o, hinge, "cw_fill", order, T, False); order += 1
    # ---- sling: an empty at the tip turns to the sling angle; pouch + two ropes hang along its -z
    sl = F.empty("treb_sling"); sl.parent = pivot; sl.location = (L1, 0, 0); T.sling = sl
    bpy.context.view_layer.update()
    def at_sl(v): return Vector(v) + Vector((L1, 0, H))
    for yy in (-0.22, 0.22):
        o = F.beam(at_sl((0, 0, 0)), at_sl((0, yy, -Ls + 0.3)), 0.035, 0.035, "wood", "rope"); o.data.materials.clear(); o.data.materials.append(F.M["rope"])
        _obj(o, sl, "sling", order, T, False); order += 1
    o = F.sphere(at_sl((0, 0, -Ls + 0.05)), 0.45, "rope", (1, 0.75, 0.55)); _obj(o, sl, "sling", order, T, False); order += 1
    T.stone = F.sphere(at_sl((0, 0, -Ls)), 0.36, "rock"); T.stone.name = "treb_stone"
    T.order_max = order
    T.target = Vector((target[0], target[1], target[2] if len(target) > 2 else 0)); T.yaw = yaw
    root.location = (at[0], at[1], z0); root.rotation_euler = (0, 0, yaw)
    q = T.sim.cocked(); pose(T, *q); P, _ = T.sim.parts(q, T.sim.m); T.stone.location = to_world(T, P["stone"])
    bpy.context.view_layer.update()
    return T


def pose(T, theta, phi, psi):
    """Set arm, counterweight and sling to the simulation angles (absolute, see trebsim)."""
    T.pivot.rotation_euler = (0, theta, 0)
    T.hinge.rotation_euler = (0, -phi - theta, 0)
    T.sling.rotation_euler = (0, -psi - theta, 0)


def to_world(T, xz):
    """Machine-frame (x, z) -> world point."""
    return T.root.matrix_world @ Vector((xz[0], 0, xz[1]))


def fire(T, f0, n, warp=None, fps=24, sim=None):
    """Key the throw from the simulation over frames f0..f0+n-1. warp(u)->sim seconds for frame index u (default real time).
    The stone follows the simulated sling, then its true ballistic arc. Returns per-frame stone world positions."""
    res = T.res = getattr(T, "res", None) or T.sim.run(T=7.0)
    rel = res["release"]; tt = res["t"]; every = res["every"]
    warp = warp or (lambda u: u / fps)
    path = []
    for i in range(n):
        ts = warp(i); f = f0 + i; k = min(len(tt) - 1, int(round(ts / every)))
        pose(T, res["theta"][k], res["phi"][k], res["psi"][k])
        for o, p in ((T.pivot, "rotation_euler"), (T.hinge, "rotation_euler"), (T.sling, "rotation_euler")):
            o.keyframe_insert(p, frame=f)
        if rel is None or ts < rel["t"]: pz = (res["stx"][k], res["stz"][k])
        else: pz = tuple(TS.flight(rel, ts))
        wp = to_world(T, pz); T.stone.location = wp; T.stone.keyframe_insert("location", frame=f); path.append(wp.copy())
    for o in (T.pivot, T.hinge, T.sling, T.stone):
        for fc in K._fcurves(o):
            for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
    T.path = path; T.fire_f0 = f0
    check_aim(T)
    return path


def check_aim(T, target=None):
    """Hard check: the machine's throwing axis and the simulated release both point at the target."""
    tgt = Vector(target) if target is not None else T.target
    bpy.context.view_layer.update()
    fwd = (T.root.matrix_world.to_3x3() @ Vector((-1, 0, 0))).to_2d().normalized()
    to_t = (tgt.to_2d() - T.root.matrix_world.translation.to_2d()).normalized()
    ang = math.degrees(fwd.angle(to_t))
    if ang > AIM_TOL_DEG: raise AssertionError(f"TREBUCHET AIM: machine faces {ang:.1f} deg off the target")
    res = getattr(T, "res", None)
    if res and res["release"] is not None:
        v = res["release"]["vel"]; vw = (T.root.matrix_world.to_3x3() @ Vector((v[0], 0, v[1]))).to_2d().normalized()
        a2 = math.degrees(vw.angle(to_t))
        if a2 > AIM_TOL_DEG: raise AssertionError(f"TREBUCHET AIM: the stone leaves {a2:.1f} deg off the target")
        if res["release"]["vel"][1] <= 0: raise AssertionError("TREBUCHET AIM: release is not upward")
    print(f"AIM_OK machine {ang:.2f} deg off target")
    return ang


def assemble(T, f0, f1, cam_path=None, seed=5, spread=14.0):
    """Lenny-style build: parts fly in from off-screen, group by group, each landing with a fast-in, soft-settle ease.
    Nothing waits in mid-air: a part is hidden until its flight starts. Returns (group, landing frame) beats."""
    rr = random.Random(seed)
    groups = ["base", "trough", "frame", "braces", "bearings", "pegs", "axle", "windlass", "arm", "bands", "pins",
              "cw_hanger", "cw_box", "cw_fill", "sling"]
    parts = sorted(T.parts, key=lambda p: (groups.index(p["group"]) if p["group"] in groups else 99, p["order"]))
    n = len(parts); span = f1 - f0; beats = {}
    for i, p in enumerate(parts):
        o = p["obj"]; home_loc = o.location.copy(); home_rot = o.rotation_euler.copy()
        land = int(f0 + 8 + (span - 20) * (i / max(1, n - 1)) ** 0.9)
        fly = rr.randint(7, 12); start = land - fly
        dirn = Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(0.2, 1.0))).normalized()
        if o.parent is not None and o.parent != T.root:  # arm-side parts: offset in their own frame
            dirn = Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(-0.2, 1))).normalized()
        off = dirn * rr.uniform(spread * 0.6, spread)
        spin = Euler((rr.uniform(-2, 2), rr.uniform(-2, 2), rr.uniform(-2, 2)))
        o.hide_render = True; o.keyframe_insert("hide_render", frame=f0); o.keyframe_insert("hide_render", frame=start - 1)
        o.hide_render = False; o.keyframe_insert("hide_render", frame=start)
        o.location = home_loc + off; o.rotation_euler = Euler([home_rot[k] + spin[k] for k in range(3)])
        o.keyframe_insert("location", frame=start); o.keyframe_insert("rotation_euler", frame=start)
        o.location = home_loc + off * 0.04; o.rotation_euler = Euler([home_rot[k] + spin[k] * 0.03 for k in range(3)])
        o.keyframe_insert("location", frame=land - 2); o.keyframe_insert("rotation_euler", frame=land - 2)
        o.location = home_loc; o.rotation_euler = home_rot
        o.keyframe_insert("location", frame=land); o.keyframe_insert("rotation_euler", frame=land)
        for fc in K._fcurves(o):
            for kp in fc.keyframe_points:
                if fc.data_path == "hide_render": kp.interpolation = "CONSTANT"
                else: kp.interpolation = "BEZIER"; kp.easing = "EASE_OUT"
        beats.setdefault(p["group"], []).append(land)
    for o in (T.stone,):
        o.hide_render = True; o.keyframe_insert("hide_render", frame=f0); o.hide_render = False; o.keyframe_insert("hide_render", frame=f1 - 6)
    return {g: (min(v), max(v)) for g, v in beats.items()}


def assemble_curved(T, f0, f1, seed=5, spread=(10, 22), fly=(12, 18), expo=6.0, spin=1.6, groups=None):
    """Frozen-time build: every part arrives on a curved (quadratic bezier) path from outside the machine, rotating,
    with an exponential ease-out (covers ~90 % of the way in the first third of its flight), so parts snap in and
    settle softly. Parts are hidden until their flight starts: nothing hangs waiting. Keyed every frame.
    Returns {group: (first_landing, last_landing)}."""
    rr = random.Random(seed)
    groups = groups or ["base", "trough", "frame", "braces", "bearings", "pegs", "axle", "windlass", "arm", "bands", "pins",
                        "cw_hanger", "cw_box", "cw_fill", "sling"]
    parts = sorted(T.parts, key=lambda p: (groups.index(p["group"]) if p["group"] in groups else 99, p["order"]))
    n = len(parts); beats = {}; T.lands = []
    ease = lambda u: (1 - math.exp(-expo * u)) / (1 - math.exp(-expo))
    for i, p in enumerate(parts):
        o = p["obj"]; home = o.location.copy(); hrot = o.rotation_euler.copy()
        land = int(round(f0 + 14 + (f1 - f0 - 22) * (i / max(1, n - 1)) ** 0.85)); dur = rr.randint(*fly); start = max(f0, land - dur)
        d = Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(-0.3, 1))).normalized()
        P0 = home + d * rr.uniform(*spread)
        side = d.cross(Vector((0, 0, 1))); side = side.normalized() if side.length > 1e-3 else Vector((1, 0, 0))
        P1 = (P0 + home) / 2 + side * rr.uniform(-6, 6) + Vector((0, 0, rr.uniform(1, 5)))  # the curve's pull
        sp = Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(-1, 1))) * spin * math.pi
        o.hide_render = True; o.keyframe_insert("hide_render", frame=f0 - 1)
        o.hide_render = False; o.keyframe_insert("hide_render", frame=start)
        for f in range(start, land + 1):
            u = ease((f - start) / max(1, land - start)); a, b = (1 - u) ** 2, 2 * (1 - u) * u
            o.location = P0 * a + P1 * b + home * u * u
            o.rotation_euler = [hrot[k] + sp[k] * (1 - u) for k in range(3)]
            o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_euler", frame=f)
        for fc in K._fcurves(o):
            for kp in fc.keyframe_points: kp.interpolation = "CONSTANT" if fc.data_path == "hide_render" else "LINEAR"
        beats.setdefault(p["group"], []).append(land); T.lands.append((start, land, p["group"], o.dimensions.length))
    return {g: (min(v), max(v)) for g, v in beats.items()}


LENNY_GROUPS = [  # (our groups, first start, last start, flight frames)  -- research/reverse/lenny/RULES.md R1
    (("base", "trough"), 30, 63, 34), (("frame", "braces", "bearings"), 54, 100, 30), (("axle", "pins"), 84, 120, 28),
    (("arm", "bands"), 100, 130, 38), (("cw_hanger", "cw_box", "cw_fill"), 112, 160, 30), (("windlass",), 130, 160, 26),
    (("sling",), 150, 162, 28), (("pegs",), 150, 172, 19)]


def _bez_ease(u, x1=0.16, y1=1.0, x2=0.3, y2=1.0):
    """CSS-style cubic-bezier ease: solve x(t)=u, return y(t). (0.16,1,0.3,1): ~91 % of the way at 35 % of the time."""
    lo, hi = 0.0, 1.0
    for _ in range(30):
        t = (lo + hi) / 2; x = 3 * (1 - t) ** 2 * t * x1 + 3 * (1 - t) * t * t * x2 + t ** 3
        lo, hi = (t, hi) if x < u else (lo, t)
    t = (lo + hi) / 2; return 3 * (1 - t) ** 2 * t * y1 + 3 * (1 - t) * t * t * y2 + t ** 3


def assemble_lenny(T, seed=5, f_end=240):
    """Frozen-time build after Lenny Motion: every part starts in a slowly tumbling cloud (radius 7-18 m around the
    machine, drifting a few degrees a second, so time is slowed, not stopped), then spirals in (+-70-140 deg about
    the vertical axis, counter-rotating per group, with a small height arc), finishing with a straight slide along
    its joint, tumble settled by 80 % of the flight. Keyed every frame. Returns landings for the sound pass."""
    rr = random.Random(seed); T.lands = []
    centre = Vector((0, 0, 5))
    for gi, (names, s0, s1, fly) in enumerate(LENNY_GROUPS):
        parts = [p for p in T.parts if p["group"] in names]; parts.sort(key=lambda p: p["order"])
        sign = 1 if gi % 2 == 0 else -1
        for i, p in enumerate(parts):
            o = p["obj"]; par = o.parent; home = o.location.copy(); hrot = o.rotation_euler.copy()
            M = par.matrix_world if par else Matrix(); Minv = M.inverted()
            hw = M @ home  # world home
            start = int(round(s0 + (s1 - s0) * i / max(1, len(parts) - 1))); dur = fly + rr.randint(-3, 4); land = start + dur
            r0 = rr.uniform(7, 18); ph0 = math.atan2(hw.y - centre.y, hw.x - centre.x)
            dphi = sign * math.radians(rr.uniform(70, 140)); h0 = hw.z + rr.uniform(-2, 6)
            rF = (hw.to_2d() - centre.to_2d()).length
            spin = Vector([rr.uniform(-1, 1) * math.radians(rr.uniform(120, 300)) for _ in range(3)])
            drift = Vector([rr.uniform(-1, 1) * math.radians(9) for _ in range(3)])
            slide = Vector((0, 0, 1)) * rr.uniform(0.6, 1.4)  # last 15 %: straight drop into the joint
            dist = math.hypot(r0 - rF, h0 - hw.z) + abs(dphi) * (r0 + rF) / 2
            for f in range(1, f_end + 1):
                if f >= land: u = 1.0
                elif f <= start: u = 0.0
                else: u = (f - start) / (land - start)
                E = _bez_ease(u)
                if f <= start:  # in the cloud, drifting
                    ang = ph0 + dphi + math.radians(0.3) * (f - start) * sign
                    wp = Vector((centre.x + r0 * math.cos(ang), centre.y + r0 * math.sin(ang), h0 + 0.02 * (f - start)))
                    rot = [hrot[k] + spin[k] + drift[k] * (f - start) / 24 for k in range(3)]
                else:
                    if E < 0.85:
                        e = E / 0.85; r = r0 + (rF - r0) * e; ang = ph0 + dphi * (1 - e)
                        z = h0 + (hw.z + slide.z - h0) * e + 0.12 * dist * math.sin(math.pi * e)
                        wp = Vector((centre.x + r * math.cos(ang), centre.y + r * math.sin(ang), z))
                    else:
                        e = (E - 0.85) / 0.15; wp = (hw + slide) * (1 - e) + hw * e
                    er = _bez_ease(min(1, u / 0.8), 0.25, 1, 0.4, 1)
                    rot = [hrot[k] + spin[k] * (1 - er) for k in range(3)]
                o.location = Minv @ wp if par else wp; o.rotation_euler = rot
                o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_euler", frame=f)
                if f >= land + 1: break
            for fc in K._fcurves(o):
                for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
            T.lands.append((start, land, p["group"], o.dimensions.length))
    return T.lands
