# S001 "The Warwolf" Short v2 (DRAFT 2026-12-09). Mac mini, EEVEE. One shot per call:
#   LODESTONE_ENGINE=EEVEE blender -b -P short/warwolf2.py -- <assets> <out> <shot> <res_pct> <f0> <f1>
# f0/f1 are shot-local frames (1..N). Also writes <out>/<shot>_anchors.json: 2D screen positions of
# named 3D points per frame, used by overlay/ink.py to draw callouts that stick to the model.
import bpy, sys, os, math, json, random
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.join(HERE, "..", "style"), os.path.join(HERE, "..", "world")): sys.path.insert(0, p)
import frames as F
import warwolf as W           # key / cam_path / throw / release helpers from v1
import kit as K
import people as PP
import scenes as SC
from bpy_extras.object_utils import world_to_camera_view

argv = sys.argv[sys.argv.index("--") + 1:]
OUT, SHOT, F0, F1 = argv[1], argv[2], int(argv[4]), int(argv[5])
FPS = 24
# shot -> length in frames (from the v2 narration timeline, see assemble2.py)
import edl2
SHOTS = {e["id"]: e["frames"] for e in edl2.edl()}
ANCH = {}  # name -> object or Vector
PORTRAIT = os.environ.get("LODESTONE_ASPECT", "9x16") == "9x16"   # the long video sets 16x9
AW, AH = (1080, 1920) if PORTRAIT else (1920, 1080)
TS = 1.5   # the Warwolf is bigger than an ordinary trebuchet

def warwolf(at=(0, 0, None), yaw=-150, arm=52, sling=None, cut=False, explode=0.0):
    z = K.height(at[0], at[1]) if at[2] is None else at[2]
    root, pivot = F.trebuchet(arm_deg=arm, sling_deg=sling, at=(at[0], at[1], z), yaw=yaw, cut=cut, explode=explode)
    root.scale = (TS,) * 3
    for o in F.TREB["frame"] + F.TREB["arm"] + F.TREB["cw"]:
        if o.type == "MESH" and not any(m.type == "BOOLEAN" for m in o.modifiers): K.outline(o, 0.022)
    return root, pivot

def crowd(n, center, spread, roles=("labourer", "carpenter", "soldier"), poses=("stand", "pull", "carry", "point"), face=None, seed=1):
    rr = random.Random(seed)
    for i in range(n):
        x = center[0] + rr.uniform(-spread, spread); y = center[1] + rr.uniform(-spread, spread)
        yaw = face if face is not None else rr.uniform(0, 360)
        PP.person2((x, y, K.height(x, y)), yaw + rr.uniform(-25, 25), rr.choice(roles), rr.choice(poses), rr.uniform(1.62, 1.82), seed=seed * 100 + i)

def clear(xy, r):
    """Remove scattered trees/bushes too close to a camera."""
    for o in list(bpy.data.objects):
        if o.data is not None and o.type == "MESH" and o.name.split(".")[0] in ("pine0", "pine1", "oak0", "oak1", "oak2", "bush0", "bush1") \
                and not o.hide_render and math.hypot(o.location.x - xy[0], o.location.y - xy[1]) < r:
            bpy.data.objects.remove(o)

def cam(loc, aim, lens=30, fstop=None, focus=None):
    c = F.camera(loc, aim, lens, fstop, focus, portrait=PORTRAIT)
    return c, c.constraints[0].target

def ground_cam(x, y, up):  # camera height above the local ground
    return (x, y, K.height(x, y) + up)

def wall_walk(x0=0.0, n=9, zbase=None, face_yaw=-90, people=5, flag=False, damage=True):
    """A stretch of curtain wall with wall-walk, merlons, defenders. Returns the wall-top z."""
    K.castle_stone()
    zt = 12.0 if zbase is None else zbase
    for i in range(n):
        y = i * 4.0
        K.outline(F.box((x0, y, zt / 2), (3.2, 4.0, zt), "cstone", 0.04), 0.03)
        if not (damage and i in (3, 6)):
            K.outline(F.box((x0 - 1.4, y - 1, zt + 0.8), (0.5, 1.5, 1.6), "cstone", 0.03), 0.02)
        else:
            for r in range(5): F.rock((x0 - 1.2 + random.uniform(-0.4, 0.6), y - 1 + random.uniform(-0.8, 0.8), zt + 0.2), 0.25, "cstone")
    rr = random.Random(5)
    for i in range(people):
        y = 2 + i * 3.6 + rr.uniform(-0.6, 0.6)
        pose = "wave_flag" if (flag and i == 1) else rr.choice(["watch", "stand", "hands_hips", "watch"])
        PP.person2((x0 + 0.2, y, zt), face_yaw + rr.uniform(-20, 20), "defender", pose, rr.uniform(1.65, 1.8), seed=40 + i)
    return zt

# ---------------- shots ----------------
def s01():  # HOOK: the Warwolf already firing, low hero angle, camp around it
    SC.valley(); SC.camp(); K.grass_patch((10, -14), 14, 2600)
    root, pivot = warwolf(); tip = F.TREB["tip"]
    W.throw(pivot, tip, [(-30, 52), (1, 46), (14, 15), (24, -38), (32, -72), (44, -64)],
            [(-30, -52), (1, -51), (14, -55), (22, -115), (29, -195), (40, -240)])
    W.release(F.TREB["stone"][0], 27, vel=(-30, 18, 20), trail=False)
    crowd(7, (7, -2), 4, face=150, seed=2); clear((8, -10), 9)
    g = K.height(0, 0)
    c, a = cam(ground_cam(8.5, -10.5, 1.0), (0, 0, g + 9), 20, 8, (0, 0, g + 6))
    W.cam_path(c, a, [(-30, ground_cam(9.5, -11.5, 0.9), (0, 0, g + 8)), (1, ground_cam(8.5, -10.5, 1.0), (0, 0, g + 9)),
                      (30, ground_cam(8.0, -9.8, 1.1), (-4, 3, g + 14)), (61, ground_cam(7.6, -9.2, 1.2), (-10, 6, g + 18))])
    ANCH["machine"] = Vector((0, 0, K.height(0, 0) + 6))

def s02():  # 'stopped a surrender': defender waves a white flag on the battered wall, smoke behind
    K.cinematic_light(160, 13, 0.0012); K.TER["crag"] = SC.CRAG; K.terrain2()
    zt = wall_walk(0, 9, 12, -90, 5, flag=True)
    K.smoke((-30, 20, 0), 30); K.smoke((-50, -10, 0), 26)
    g = K.height(-13, 3)
    K.smoke((10, 12, 0), 26); K.smoke((16, -2, 0), 30)  # behind the wall, from the camera's side
    c, a = cam((-13, 3, max(g + 1.7, 4)), (0.2, 5.6, zt + 1.7), 110, 8, (0.2, 5.6, zt + 1.9))  # tight on the man with the flag
    W.cam_path(c, a, [(1, (-13, 2.6, max(g + 1.7, 4)), (0.2, 5.6, zt + 1.5)), (44, (-12.6, 3.4, max(g + 1.6, 4)), (0.2, 5.6, zt + 1.9))])
    W.handheld(c, 0.015)

def s03():  # ESTABLISHING: Stirling on its crag, the siege camp below; date card overlay
    SC.valley(); SC.camp(); warwolf(); crowd(14, (-6, 10), 12, seed=3); crowd(10, (-36, 24), 12, seed=13); K.birds()
    clear((35, -5), 14); g = K.height(35, -5)
    c, a = cam((35, -5, g + 7), (-150, 60, K.height(-150, 60) + 6), 32)
    W.cam_path(c, a, [(1, (37, -6, g + 8), (-150, 60, K.height(-150, 60) + 5)), (75, (31, -3, g + 6), (-150, 60, K.height(-150, 60) + 8))])
    ANCH["castle"] = Vector((-150, 60, K.height(-150, 60) + 10))

def s05():  # 'four months under siege, thirty defenders give up': the battered wall-walk, smoke, quiet
    K.cinematic_light(200, 9, 0.0015); K.TER["crag"] = SC.CRAG; K.terrain2()
    zt = wall_walk(0, 10, 12, -90, 7, flag=False)
    K.smoke((-25, 10, 0), 28); K.smoke((-40, 30, 0), 24); K.smoke((-60, -5, 0), 30)
    for i in range(14):  # rubble and spent stones on the wall-walk
        F.rock((random.uniform(-0.8, 1.2), random.uniform(-1, 34), zt + 0.1), random.uniform(0.12, 0.35), "cstone")
    c, a = cam((0.7, -2.6, zt + 1.6), (-1.6, 12, zt + 1.2), 28, 4, (0.2, 2, zt + 1.6))
    W.cam_path(c, a, [(1, (0.8, -3.0, zt + 1.6), (-1.6, 12, zt + 1.2)), (113, (0.5, -1.4, zt + 1.7), (-2.0, 12, zt + 1.4))])

def s06():  # EDWARD says no: close, low, the camp soft behind him
    SC.valley(trees=False); SC.camp(); g = K.height(6, -6)
    PP.person2((6, -6, g), -25, "king", "refuse", 1.86, seed=77)
    PP.person2((7.3, -4.6, K.height(7.3, -4.6)), -15, "soldier", "stand", 1.8, seed=78)
    c, a = cam((4.6, -9.6, g + 1.2), (6.0, -6.0, g + 1.35), 45, 2.8, (6, -6.1, g + 1.6))
    W.cam_path(c, a, [(1, (4.5, -9.9, g + 1.15), (6.0, -6.0, g + 1.2)), (75, (4.8, -9.0, g + 1.25), (6.0, -6.0, g + 1.35))])
    ANCH["king"] = Vector((6, -6, g + 2.2))

def s07():  # REVEAL: tilt up the finished Warwolf, carpenters still on the frame
    SC.valley(); SC.camp(); warwolf(arm=52); K.grass_patch((6, -8), 10, 1800)
    crowd(10, (4, -3), 5, ("carpenter", "labourer"), ("pull", "carry", "point", "stand"), seed=4)
    g = K.height(5, -9)
    c, a = cam((4.2, -8.0, g + 1.3), (0, 0, g + 1.2), 22)   # start on the carpenters, tilt up the frame to the arm
    W.cam_path(c, a, [(1, (4.4, -8.2, g + 1.3), (0.5, 0, g + 1.0)), (107, (4.8, -9.2, g + 1.0), (0, 0, g + 11))])
    ANCH["warwolf"] = Vector((0, 0, g + 14))

def s08():  # Edward and Master James look up at it
    SC.valley(trees=False); SC.camp(); warwolf()
    g = K.height(8, -7)
    PP.person2((8, -7, g), -131, "king", "point", 1.86, seed=77)  # both face the machine; we see them three-quarter
    PP.person2((9.3, -5.6, K.height(9.3, -5.6)), -122, "engineer", "hands_hips", 1.76, 15, seed=79)
    clear((14, -2), 6)
    c, a = cam((11.6, -5.2, g + 1.0), (5, -3, g + 3.0), 16, 8, (8.6, -6.3, g + 1.7))
    W.cam_path(c, a, [(1, (11.8, -5.0, g + 0.9), (5, -3, g + 2.6)), (61, (11.3, -5.4, g + 1.2), (4.5, -2.8, g + 4.0))])
    ANCH["james"] = Vector((9.3, -5.6, K.height(9.3, -5.6) + 2.0))

def _studio_warwolf(arm=40, ink=False, cut=False, explode=0.0):
    F.studio(); s0 = F.before(); root, pivot = warwolf((0, 0, 0), 0, arm, cut=cut, explode=explode)
    root.scale = (1, 1, 1)
    if ink: F.ink_mode(F.since(s0), 2.0)
    return root, pivot

def s09():  # BLUEPRINT OPEN: the machine as an ink drawing
    _studio_warwolf(ink=True); c, a = cam((4, -22, 5), (0, 0, 4.6), 30)
    W.cam_path(c, a, [(1, (5, -23, 5), (0, 0, 4.6)), (50, (2, -21, 5.4), (0, 0, 4.8))])
    ANCH["name"] = Vector((0, 0, 9.5))

def s10():  # INK -> 3D (rendered twice: s10 ink + s10b model; the edit wipes between them)
    ink = os.environ.get("S10_INK") == "1"
    _studio_warwolf(ink=ink); c, a = cam((2, -21, 5.4), (0, 0, 4.8), 30)
    W.cam_path(c, a, [(1, (2, -21, 5.4), (0, 0, 4.8)), (53, (-2, -20, 5.8), (0, 0, 5))])

def s11():  # 'thirty wagons': tracking along the wagon train carrying the parts
    SC.valley(); s0 = F.before()
    for i in range(30):
        x, y = 30 + (i % 15) * 5.2, -30 + (i // 15) * 7
        K.wagon((x, y, K.height(x, y)), 0.05, "timber")  # the machine, taken apart
    crowd(16, (70, -22), 14, ("labourer", "soldier"), ("stand", "pull", "carry"), face=90, seed=6)
    clear((50, -30), 22); g = K.height(40, -36)
    c, a = cam((30, -38, g + 3.2), (44, -26, g + 1), 24, 5.6, (40, -28, g + 1))
    W.cam_path(c, a, [(1, (30, -38, g + 3.2), (44, -26, g + 1)), (79, (46, -39, g + 3.6), (62, -26, g + 1))])
    ANCH["wagons"] = Vector((60, -27, g + 2))

def _mech(f_drop, f_whip, f_rel, cut=True):
    root, pivot = _studio_warwolf(arm=52, cut=cut); tip = F.TREB["tip"]
    # Cocked: arm at 39 deg puts the long end on the floor (52 buried it), and the sling lies in the trough toward the
    # target (sling angle + arm = 92). The sling then turns one way only: dragged, hanging, trailing, whipped over.
    W.throw(pivot, tip, [(1, 39), (f_drop, 30), (f_whip, -10), (f_rel, -66), (f_rel + 30, -70)],
            [(1, 53), (f_drop, 52), (f_whip, -60), (f_rel - 8, -160), (f_rel, -215), (f_rel + 30, -235)])
    return root, pivot, tip

def s12():  # counterweight drops (slow), teal cut shows the rocks inside
    _mech(46, 140, 220); c, a = cam((-7, -8, 4.5), (-2.6, 0, 5), 32, 5.6, (-2.6, 0, 5))
    W.cam_path(c, a, [(1, (-7, -8, 5), (-2.6, 0, 6)), (46, (-6.5, -8.5, 3.4), (-2.6, 0, 3.8))])
    ANCH["counterweight"] = next(o for o in F.TREB["cw"] if o.type == "MESH")

def s13():  # the arm whips up: wide side view, ink motion arcs drawn by the overlay
    root, pivot, tip = _mech(1, 30, 90, cut=True); c, a = cam((0, -19, 7), (-0.5, 0, 8), 24)
    W.cam_path(c, a, [(1, (1, -19.5, 6.5), (-0.5, 0, 7.5)), (39, (-0.5, -18, 7.5), (-1, 0, 9))])
    ANCH["tip"] = tip; ANCH["pivot"] = pivot

def s14():  # the sling whips and lets go (slow motion), callout 'SLING'
    root, pivot, tip = _mech(1, 1, 40, cut=False)
    W.release(F.TREB["stone"][0], 40, vel=(-34, 0, 17), frames=26, slow=6, trail=False)  # the ink trail is drawn in the overlay
    c, a = cam((10, -16, 11), (6, 0, 10), 32)
    W.cam_path(c, a, [(1, (10, -16, 11), (6, 0, 10)), (65, (4, -20, 14), (-2, 0, 13))])
    ANCH["sling"] = tip; ANCH["stone"] = F.TREB["stone"][0]

def s15():  # stone flight over the valley toward the castle, teal path (no voice: music carries it)
    SC.valley(); SC.camp(); warwolf(arm=-64, sling=-235)
    g = K.height(0, 0); p0 = Vector((-6, 4, g + 22))
    to = Vector((-150, 60, K.height(-150, 60) + 8)); stone = F.sphere(p0, 1.0, "rock"); K.outline(stone, 0.06)
    n = SHOTS["s15"]; c, a = cam((10, -12, g + 20), (-20, 10, g + 26), 28)
    for f in range(1, n + 1):
        t = 0.55 * f / n; p = p0.lerp(to, t) + Vector((0, 0, 60 * t * (1 - t)))  # the first half of the flight
        W.key(stone, "location", f, p)
        back = (p - to).normalized() * (16 - 6 * f / n) + Vector((5, -6, 4 + 2 * f / n))  # chase from behind and above
        W.key(c, "location", f, p + back); W.key(a, "location", f, p.lerp(to, 0.25 + 0.5 * f / n))
    for o in (stone, c, a):
        for fc in W.fcurves(o):
            for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
    ANCH["stone"] = stone

def s17():  # IMPACT: through two walls, seen from inside the castle (slow motion)
    K.cinematic_light(200, 10, 0.001); K.TER["crag"] = SC.CRAG; K.terrain2()
    # rebuild v1's two-wall impact with the new materials and outlines
    K.castle_stone(); gz = K.height(-65, 10)
    walls = [F.box((-60, 14, gz + 4), (2.6, 44, 14), "cstone"), F.box((-70, 14, gz + 4), (2.6, 44, 14), "cstone")]
    for w in walls:
        K.outline(w, 0.04)
        for i in range(-3, 18): K.outline(F.box((w.location.x, i * 2.4, gz + 11.8), (2.8, 1.2, 1.6), "cstone"), 0.03)
    F.box((-65, 14, gz - 0.3), (8, 44, 1), "cstone")  # the gap between the walls, paved
    for i in range(4): PP.person2((-74 - i * 1.6, 10 + i * 2.5, K.height(-74, 10)), 90 + i * 10, "defender", "watch", 1.75, seed=60 + i)
    fly = F.sphere((-40, 0, gz + 7), 0.9, "rock"); K.outline(fly, 0.05)
    for k, (w, fh) in enumerate(zip(walls, (30, 64))):
        h = F.sphere((w.location.x, 0, gz + 7), 2.4, "stone_lt"); h.hide_render = True
        W.key(h, "scale", fh - 1, (0.01,) * 3); W.key(h, "scale", fh + 2, (1, 1, 1))
        b = w.modifiers.new("hole", "BOOLEAN"); b.object = h; b.operation = "DIFFERENCE"; b.solver = "EXACT"
        w.modifiers.move(len(w.modifiers) - 1, 0)
        for i in range(50):
            r = F.rock((w.location.x, 0, gz + 7), random.uniform(0.12, 0.5), "cstone")
            s0 = r.scale.copy(); W.key(r, "scale", fh - 1, s0 * 0.001); W.key(r, "scale", fh, s0)
            v = Vector((-random.uniform(4, 10), random.uniform(-6, 6), random.uniform(-1, 6)))
            for j in range(0, 104 - fh, 3):
                t = j / 24 / 4; W.key(r, "location", fh + j, Vector((w.location.x - 1.4, 0, gz + 7)) + v * t + Vector((0, 0, -4.9 * t * t)))
    for f, x in ((1, -40), (30, -60), (64, -70), (103, -84)): W.key(fly, "location", f, (x, 0, gz + 7))
    for fc in W.fcurves(fly):
        for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
    c, a = cam((-88, -16, gz + 4), (-64, 4, gz + 8), 28, 8, (-70, 0, gz + 7))
    W.cam_path(c, a, [(1, (-88, -16, gz + 4), (-63, 4, gz + 8)), (64, (-86, -19, gz + 4), (-67, 3, gz + 8)), (103, (-84, -22, gz + 4.5), (-72, 2, gz + 7.5))])
    W.handheld(c, 0.03)
    ANCH["wall1"] = Vector((-60, -8, gz + 13.5)); ANCH["wall2"] = Vector((-70, -8, gz + 13.5))

def s18():  # the garrison watches; Edward's machine far below
    K.cinematic_light(160, 12, 0.001); K.TER["crag"] = SC.CRAG; K.terrain2(); P = K.protos()
    zt = wall_walk(0, 10, 12, -90, 7, flag=False, damage=False)
    warwolf((-60, 30, None), yaw=30); K.smoke((-70, 40, K.height(-70, 40)), 18)
    for i, (x, y, pose) in enumerate(((-0.8, 5.4, "watch"), (-0.5, 7.6, "stand"), (-1.0, 3.1, "watch"))):  # the garrison, backs to us, facing the machine
        PP.person2((x, y, zt), -117 + i * 9, "defender", pose, 1.72 + i * 0.04, -20, seed=180 + i)
    c, a = cam((1.4, 3.6, zt + 1.8), (-30, 20, zt - 4), 32, 4, (0.2, 5.4, zt + 1.7))
    W.cam_path(c, a, [(1, (1.5, 3.4, zt + 1.8), (-30, 20, zt - 4)), (99, (1.1, 3.9, zt + 1.75), (-40, 25, zt - 6))])

def s19():  # loop tail = s01's pre-roll: s19 frame k == s01 frame k-29, so its last frame leads into s01 frame 1
    s01()
    for act in bpy.data.actions:
        for fc in W.fcurves_of_action(act) if hasattr(W, "fcurves_of_action") else _action_fcurves(act):
            for kp in fc.keyframe_points:
                kp.co.x += 29; kp.handle_left.x += 29; kp.handle_right.x += 29
    for o in bpy.data.objects:  # the WAVE modifiers etc. are time-based too; shift their start
        for m in o.modifiers:
            if m.type == "WAVE": m.time_offset += 29

def _action_fcurves(act):
    if hasattr(act, "fcurves"): return list(act.fcurves)
    out = []
    for layer in act.layers:
        for strip in layer.strips:
            for cb in strip.channelbags: out += list(cb.fcurves)
    return out

BUILD = {k: v for k, v in globals().items() if k.startswith("s") and k[1:3].isdigit()}

def export_anchors(path, f0, f1):
    sc = F.sc; cam_ = sc.camera; out = {}
    rx = sc.render.resolution_x * sc.render.resolution_percentage / 100; ry = sc.render.resolution_y * sc.render.resolution_percentage / 100
    for f in range(f0, f1 + 1):
        sc.frame_set(f); fr = {}
        for n, o in ANCH.items():
            if hasattr(o, "matrix_world"):  # meshes: centre of their world-space bounds; empties: their origin
                p = (sum((o.matrix_world @ Vector(c) for c in o.bound_box), Vector()) / 8) if o.type == "MESH" else o.matrix_world.translation
            else: p = o
            v = world_to_camera_view(sc, cam_, p); fr[n] = [round(v.x * AW, 1), round((1 - v.y) * AH, 1), v.z > 0]
        out[f] = fr
    json.dump(out, open(path, "w"))

if __name__ == "__main__":
    p = bpy.context.preferences.addons["cycles"].preferences
    try:
        p.compute_device_type = "METAL"; p.get_devices()
        for d in p.devices: d.use = True
    except Exception: pass
    F.mats(); random.seed(7); BUILD[SHOT]()
    name = SHOT + ("ink" if os.environ.get("S10_INK") == "1" else "")
    export_anchors(os.path.join(OUT, f"{name}_anchors.json"), F0, F1)
    F.render(samples=int(os.environ.get("LODESTONE_SAMPLES", "32")), anim=(F0, F1, name))
