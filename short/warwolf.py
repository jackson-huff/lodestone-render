# S001 "The Warwolf" Short (DRAFT v1). Renders one shot (or a slice of it) as a PNG sequence.
#   blender -b -P short/warwolf.py -- <assets> <out> <shot> <res_pct> <f0> <f1>
# Shot lengths come from the narration timing (episodes/S001-warwolf-short/voice/words.json), 24 fps.
import bpy, sys, os, math, random
from mathutils import Vector
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "style"))
import frames as F  # shared builders: same look as the style frames

argv = sys.argv[sys.argv.index("--") + 1:]
SHOT, RES, F0, F1 = argv[2], int(argv[3]), int(argv[4]), int(argv[5])
F.RES = RES; sc = F.sc

# shot -> (first frame, last frame). sh1 starts at 100 so sh8 (the loop tail) can be its pre-roll 40..99.
SHOTS = {"sh1": (100, 258), "sh2": (1, 161), "sh3": (1, 118), "sh4ink": (1, 100), "sh4clay": (76, 156),
         "sh4x": (1, 79), "sh5": (1, 326), "sh6": (1, 125), "sh7": (1, 82), "sh8": (40, 99)}

def key(o, path, f, v):
    setattr(o, path, v); o.keyframe_insert(path, frame=f)

def cam_path(cam, aim, keys, ease=True):
    """keys: [(frame, cam_loc, aim_loc)] -- eased bezier moves, never linear."""
    for f, cl, al in keys:
        key(cam, "location", f, Vector(cl)); key(aim, "location", f, Vector(al))
    for ob in (cam, aim):
        for fc in ob.animation_data.action.fcurves if hasattr(ob.animation_data.action, "fcurves") else []:
            for kp in fc.keyframe_points: kp.interpolation = "BEZIER"; kp.easing = "AUTO"

def handheld(cam, strength=0.03, scale=60):
    """Very light drift so nothing looks locked-off and robotic."""
    act = cam.animation_data.action
    for fc in act.fcurves:
        if fc.data_path == "location":
            m = fc.modifiers.new("NOISE"); m.strength = strength; m.scale = scale; m.phase = random.random() * 50

def throw(pivot, tip, keys_arm, keys_sling):
    for f, a in keys_arm: key(pivot, "rotation_euler", f, (0, math.radians(a), 0))
    for f, a in keys_sling: key(tip, "rotation_euler", f, (0, math.radians(a), 0))

def release(stone, f_rel, vel=(-34, 0, 17), frames=200, slow=1.0, trail=False):
    """At f_rel the sling stone is swapped for a free stone flying a real ballistic path."""
    sc.frame_set(f_rel); bpy.context.view_layer.update()
    p0 = stone.matrix_world.translation.copy()
    for f, v in ((f_rel - 1, False), (f_rel, True)):
        stone.hide_render = v; stone.keyframe_insert("hide_render", frame=f)
    free = F.sphere(p0, 0.4, "rock"); g = Vector((0, 0, -9.8)); v = Vector(vel)
    for f, h in ((f_rel - 1, True), (f_rel, False)):
        free.hide_render = h; free.keyframe_insert("hide_render", frame=f)
    pts = []
    for i in range(frames):
        t = i / 24.0 / slow; p = p0 + v * t + 0.5 * g * t * t; pts.append(p)
        key(free, "location", f_rel + i, p)
    if trail:  # teal flight line, the channel's "measurement" colour
        cu = bpy.data.curves.new("trail", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 0.12
        sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
        for i, p in enumerate(pts): sp.points[i].co = (*p, 1)
        o = bpy.data.objects.new("trail", cu); bpy.context.collection.objects.link(o)
        o.data.materials.append(F.flat("trail", F.TEAL, 0.5, emit=4))
        cu.bevel_factor_end = 0; cu.keyframe_insert("bevel_factor_end", frame=f_rel)
        cu.bevel_factor_end = 1; cu.keyframe_insert("bevel_factor_end", frame=f_rel + frames)
    return free

def label(text, loc, f_in, cam, size=0.9):
    """Inked 3D label that pops in and always faces camera."""
    bpy.ops.object.text_add(location=loc); t = bpy.context.active_object
    t.data.body = text; t.data.size = size; t.data.align_x = "CENTER"; t.data.extrude = 0.02
    t.data.materials.append(F.flat("label_ink", F.INK, 0.8))
    tr = t.constraints.new("TRACK_TO"); tr.target = cam; tr.track_axis = "TRACK_Z"; tr.up_axis = "UP_Y"
    for f, s in ((f_in - 1, 0.0), (f_in + 6, 1.08), (f_in + 9, 1.0)): key(t, "scale", f, (s, s, s))
    return t

def portrait_cam(loc, aim, lens, fstop=None, focus=None):
    cam = F.camera(loc, aim, lens, fstop, focus, portrait=True)
    return cam, [c for c in cam.constraints][0].target

# ---------------- shots ----------------
def sh1():  # hook: the machine is already moving in frame one
    F.golden(); F.terrain(grass=70000); F.castle()
    for x, y in [(-14, 24), (16, 22), (22, 12)]: F.tent((x, y))
    for i in range(6): F.person((random.uniform(4, 10), random.uniform(-8, 6), 0), random.uniform(0, 360), random.choice(["wool", "blue", "green"]))
    root, pivot = F.trebuchet(arm_deg=52); tip = F.TREB["tip"]
    throw(pivot, tip, [(96, 52), (112, 25), (124, -35), (134, -72), (146, -64)],
          [(96, -52), (112, -50), (122, -110), (130, -190), (140, -235)])
    release(F.TREB["stone"][0], 128, trail=True)
    cam, aim = portrait_cam((9.5, -12, 0.5), (0, 0, 6), 20, 8, (0, 0, 5))
    cam_path(cam, aim, [(40, (10.5, -13.5, 0.45), (0, 0, 6)), (100, (8.6, -10.8, 0.6), (0, 0, 6.2)),
                        (128, (7.8, -9.8, 0.8), (-6, 0, 9)), (175, (7.2, -9.0, 1.1), (-40, 0, 22)),
                        (258, (6.8, -8.4, 1.3), (-70, 0, 24))])
    handheld(cam)

def sh2():  # Stirling Castle, July 1304: the siege camp at dawn
    F.dawn(); F.terrain(grass=70000); F.castle(cx=-110, cy=-10, cz=5.5)
    F.trebuchet(at=(0, 0, 0), arm_deg=52, yaw=10)
    for x, y in [(12, 14), (18, 6), (8, 22), (24, 18), (-14, 20), (30, 4)]: F.tent((x, y))
    F.fire((6, 8))
    for _ in range(12): F.person((random.uniform(-6, 16), random.uniform(-6, 14), 0), random.uniform(0, 360), random.choice(["wool", "blue", "green"]))
    cam, aim = portrait_cam((34, -36, 16), (-110, 20, 14), 30)
    cam_path(cam, aim, [(1, (34, -36, 16), (-110, 20, 14)), (161, (22, -24, 7), (-110, 15, 16))])
    handheld(cam, 0.05)

def sh3():  # Edward I refuses the surrender
    F.golden(); F.terrain(grass=90000); F.castle()
    F.person((0, 0, 0), 20, "red", "crown", "point", 1.85)
    for i, x in enumerate((1.4, 2.4)): F.person((x, 1.4 + i, 0), 10, "blue", "helmet")
    cam, aim = portrait_cam((1.6, -3.6, 1.55), (-0.3, 0, 1.6), 50, 2.0, (0, 0, 1.75))
    cam_path(cam, aim, [(1, (1.6, -3.6, 1.55), (-0.3, 0, 1.6)), (118, (0.3, -3.0, 1.7), (-0.6, 0, 1.7))])
    handheld(cam, 0.01)

def _studio_treb(arm=40, ink=False, cut=False):
    F.studio(); s0 = F.before(); r, p = F.trebuchet(arm_deg=arm, cut=cut)
    if ink: F.ink_mode(F.since(s0), 2.2)
    return r, p

def _orbit(cam, aim, f0, f1, r=26, a0=-70, a1=-30, z=(5, 7)):
    keys = []
    for i in range(5):
        t = i / 4; a = math.radians(a0 + (a1 - a0) * t)
        keys.append((round(f0 + (f1 - f0) * t), (r * math.cos(a), r * math.sin(a), z[0] + (z[1] - z[0]) * t), (0, 0, 4.5)))
    cam_path(cam, aim, keys)

def sh4ink():  # "They called it the Warwolf": the blueprint drawing
    _studio_treb(ink=True); cam, aim = portrait_cam((0, -26, 5), (0, 0, 4.5), 32); _orbit(cam, aim, 1, 156)

def sh4clay():  # same move, the drawing has become the 3D model (wipe in the edit)
    _studio_treb(); cam, aim = portrait_cam((0, -26, 5), (0, 0, 4.5), 32); _orbit(cam, aim, 1, 156)

def sh4x():  # "taken apart, it filled thirty wagons": exploded view
    root, pivot = _studio_treb(arm=0); T = F.TREB
    moves = [(o, (0, 0, 1.6)) for o in T["arm"]] + [(T["hang"], (0, 0, -1.8)), (T["tip"], (2.0, 0, 0))]
    moves += [(o, (0, -1.4, 0)) for o in T["frame"][:5]] + [(o, (0, 1.4, 0)) for o in T["frame"][5:10]]
    moves += [(o, (0, 0, -0.6)) for o in T["frame"][10:]]
    for o, d in moves:
        base = o.location.copy(); key(o, "location", 8, base); key(o, "location", 60, base + Vector(d))
    cam, aim = portrait_cam((10, -24, 8), (0, 0, 4.5), 30)
    cam_path(cam, aim, [(1, (10, -24, 8), (0, 0, 4.5)), (79, (14, -21, 10), (0, 0, 4.2))])

def sh5():  # the mechanism, slow motion, counterweight cut open in teal
    root, pivot = _studio_treb(arm=52, cut=True); tip = F.TREB["tip"]
    throw(pivot, tip, [(30, 52), (120, 22), (190, -35), (280, -72), (326, -70)],
          [(30, -52), (120, -44), (190, -75), (240, -150), (280, -215), (326, -240)])
    release(F.TREB["stone"][0], 274, vel=(-34, 0, 17), frames=60, slow=8, trail=True)
    cam, aim = portrait_cam((-7, -8, 3), (-2.6, 0, 3.6), 32, 5.6, (-2.6, 0, 3.4))
    label("COUNTERWEIGHT", (-2.4, -2.2, 0.6), 44, cam, 0.55)
    label("ARM", (3.5, -1.2, 9.6), 125, cam, 0.7)
    label("SLING", (9.5, -1.2, 11), 196, cam, 0.7)
    cam_path(cam, aim, [(1, (-7, -8, 3), (-2.6, 0, 3.6)), (70, (-6, -10, 3.5), (-2.4, 0, 3.2)),
                        (130, (4, -22, 6), (1, 0, 5.5)), (200, (10, -20, 9), (4, 0, 8.5)),
                        (270, (8, -22, 11), (2, 0, 10)), (326, (2, -26, 12), (-6, 0, 12))])

def sh6():  # "a single shot went straight through two walls" (slow motion)
    F.golden(); F.terrain(grass=0)
    walls = [F.box((-60, 0, 5), (2.6, 12, 12)), F.box((-70, 0, 5), (2.6, 12, 12))]
    for w in walls:
        for i in range(-2, 3, 2): F.box((w.location.x, i * 2.2, 11.8), (2.8, 1.2, 1.6))
    fly = F.sphere((-40, 0, 7), 0.9, "rock"); hits = []
    for k, (w, fh) in enumerate(zip(walls, (30, 58))):
        h = F.sphere((w.location.x, 0, 7), 2.4, "stone_lt"); h.hide_render = True
        key(h, "scale", fh - 1, (0.01, 0.01, 0.01)); key(h, "scale", fh + 2, (1, 1, 1))
        b = w.modifiers.new("hole", "BOOLEAN"); b.object = h; b.operation = "DIFFERENCE"; b.solver = "EXACT"
        for i in range(45):  # chunks blown out of the far side
            r = F.rock((w.location.x, 0, 7), random.uniform(0.12, 0.5), "stone_lt")
            s0 = r.scale.copy(); key(r, "scale", fh - 1, s0 * 0.001); key(r, "scale", fh, s0)
            v = Vector((-random.uniform(4, 10), random.uniform(-6, 6), random.uniform(-1, 6)))
            for j in range(0, 125 - fh, 3):
                t = j / 24 / 4; p = Vector((w.location.x - 1.4, 0, 7)) + v * t + Vector((0, 0, -4.9 * t * t))
                key(r, "location", fh + j, p)
    for f, x in ((1, -40), (30, -60), (58, -70), (125, -86)): key(fly, "location", f, (x, 0, 7))
    for fc in fly.animation_data.action.fcurves:
        for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
    cam, aim = portrait_cam((-44, -20, 5), (-62, 0, 7), 32, 8, (-60, 0, 7))
    cam_path(cam, aim, [(1, (-44, -20, 5), (-60, 0, 7)), (60, (-50, -24, 5), (-66, 0, 7)), (125, (-56, -28, 5.5), (-74, 0, 7))])
    handheld(cam, 0.04)

def sh7():  # the garrison on the wall walk, watching
    F.PSTYLE = "b"; F.dawn(); F.terrain(grass=0)
    for i in range(8):
        F.box((0, i * 4, 5), (3, 4, 10)); F.box((-1.3, i * 4 - 1, 10.8), (0.5, 1.4, 1.6))
    for i, y in enumerate((3, 6.5, 10, 14, 18)):
        F.person((0.3, y, 10), 90, random.choice(["blue", "wool", "green"]), "helmet" if i % 2 == 0 else "hood")
    F.trebuchet(at=(-120, 40, 0), yaw=200)
    cam, aim = portrait_cam((1.2, -2.5, 11.9), (-6, 14, 10.6), 30, 4, (0.3, 6.5, 11.5))
    cam_path(cam, aim, [(1, (1.4, -3.5, 11.9), (-6, 14, 10.6)), (82, (1.0, -1.2, 11.8), (-12, 18, 10.2))])

def sh8(): sh1()  # loop tail = sh1's pre-roll: ends exactly where the video starts

if __name__ == "__main__":
    F.mats(); random.seed(7)
    {"sh1": sh1, "sh2": sh2, "sh3": sh3, "sh4ink": sh4ink, "sh4clay": sh4clay, "sh4x": sh4x,
     "sh5": sh5, "sh6": sh6, "sh7": sh7, "sh8": sh8}[SHOT]()
    F.render(samples=48, anim=(F0, F1, SHOT))
