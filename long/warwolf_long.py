# L001 "The Warwolf" long video (DRAFT 2026-12-09), 16:9. Reuses the Short v2 builders with landscape cameras and
# adds the long-form-only scenes (night watch, assembly, twelve engines, bombardment, loading, the gate).
#   LODESTONE_ENGINE=EEVEE blender -b -P long/warwolf_long.py -- <assets> <out> <shot> <res_pct> <f0> <f1>
import os, sys, math, random, json
os.environ["LODESTONE_ASPECT"] = "16x9"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "short")); sys.path.insert(0, HERE)
import bpy
from mathutils import Vector
import warwolf2 as S          # Short v2 shot builders (s01..s19) + helpers
import edl_long
F, K, PP, SC, W = S.F, S.K, S.PP, S.SC, S.W
LEN = {e["id"]: e["frames"] for e in edl_long.edl()}
SHOT = S.SHOT; N = LEN.get(SHOT, 120)

def stretch_camera(n_old, n_new):
    """Short builders key their camera for the Short's length; spread those keys over this shot's length."""
    k = n_new / max(1, n_old)
    for o in bpy.data.objects:
        if o.name.split(".")[0] in ("cam", "aim", "focus") and o.animation_data and o.animation_data.action:
            for fc in S._action_fcurves(o.animation_data.action):
                for kp in fc.keyframe_points:
                    kp.co.x = 1 + (kp.co.x - 1) * k; kp.handle_left.x = 1 + (kp.handle_left.x - 1) * k; kp.handle_right.x = 1 + (kp.handle_right.x - 1) * k

def stretch_all(n_old, n_new):
    """Stretch every keyed animation (machine, stone, camera) to the new shot length."""
    k = n_new / max(1, n_old)
    for act in bpy.data.actions:
        for fc in S._action_fcurves(act):
            for kp in fc.keyframe_points:
                kp.co.x = 1 + (kp.co.x - 1) * k; kp.handle_left.x = 1 + (kp.handle_left.x - 1) * k; kp.handle_right.x = 1 + (kp.handle_right.x - 1) * k

def reuse(short_id, n_short=None, cam_override=None):
    def build():
        S.BUILD[short_id]()
        n0 = n_short or S.SHOTS.get(short_id, 60)
        if SHOT in edl_long.RETIME: stretch_all(n0, N)
        else: stretch_camera(n0, N)
        if cam_override: cam_override()
    return build

def recam(keys, lens, fstop=None, focus=None):
    """Replace the reused shot's camera path: keys = [(frame, loc, aim), ...] with frames as fractions of the shot."""
    c = bpy.data.objects["cam"]; a = c.constraints[0].target
    for o in (c, a):
        if o.animation_data: o.animation_data_clear()
    c.data.lens = lens
    if fstop: c.data.dof.use_dof = True; c.data.dof.aperture_fstop = fstop
    if focus is not None:
        fo = F.empty("focus2", focus); c.data.dof.focus_object = fo
    W.cam_path(c, a, [(max(1, int(round(1 + u * (N - 1)))), l, t) for u, l, t in keys])

def cocked(arm=39):
    """Static cocked pose: the long end on the floor, the sling laid in the trough toward the target."""
    F.TREB["tip"].rotation_euler = (0, math.radians(92 - arm), 0)

def wframe(word, chunk, default=0.5):
    """Frame inside this shot where a narration word lands (from the cut list), so motion hits the word."""
    t = edl_long.wt(word, chunk); st = {e["id"]: e["start"] for e in edl_long.edl()}[SHOT]
    return int(round((t - st) * edl_long.FPS)) + 1 if t is not None else int(N * default)

def night_light():
    F.world("dawn", 0.05, 160, (20, 120), (0.05, 0.07, 0.12), 0.5); F.sun(25, 40, 0.35, (0.55, 0.65, 1.0), 1)
    F.sc["exposure"] = 0.55; F.sc["haze"] = (0, 0, 0, 0)

def watch_scene():
    night_light(); K.TER["crag"] = SC.CRAG; K.terrain2(); P = K.protos()
    Pf = K.stirling(*SC.CRAG); K.town(Pf)
    for i, (x, y, yw) in enumerate([(18, -20, 0.3), (21, -17, 0.2), (15, -16, 0.5), (24, -22, 0.1)]):
        K.timber_stack((x, y, K.height(x, y)), yw, 16)
    K.campfire(19, -24, 700)
    PP.person2((17.6, -24.6, K.height(17.6, -24.6)), 60, "labourer", "watch", 1.74, seed=101, dye=(0.16, 0.2, 0.09))  # Reginald: dark green wool
    for x, y in ((-140, 40), (-156, 76), (-130, 58)):  # torches on the castle walls
        bpy.ops.object.light_add(type="POINT", location=(x, y, K.height(x, y) + 9)); l = bpy.context.active_object.data; l.energy = 3000; l.color = (1, 0.55, 0.2)
    return K.height(19, -24)

def L01_watch():  # June 1304, night: Reginald by the fire, the beams behind him, the castle on its rock
    g = watch_scene()
    c, a = S.cam((26, -34, g + 1.6), (14, -16, g + 1.6), 35, 2.8, (17.6, -24.6, g + 1.5))
    W.cam_path(c, a, [(1, (27, -36, g + 1.7), (14, -16, g + 2)), (N, (23.5, -30, g + 1.5), (12, -14, g + 2.2))])
    S.ANCH["reginald"] = Vector((17.6, -24.6, g + 1.9))

def L02_beams():  # close on the beams in firelight, slow slide
    g = watch_scene()
    c, a = S.cam((23, -26, g + 1.2), (19, -18, g + 1.0), 50, 2.0, (20, -19, g + 1))
    W.cam_path(c, a, [(1, (23.5, -26.5, g + 1.1), (19, -18, g + 1.0)), (N, (21, -27, g + 1.4), (18, -18, g + 1.2))])

def L03_assemble():  # the beams fly together into the Warwolf (studio, ink-on-paper look)
    F.studio(); s0 = F.before(); root, pivot = S.warwolf((0, 0, 0), 0, 40); root.scale = (1, 1, 1)
    parts = [o for o in F.since(s0) if o.type == "MESH" and o.parent is not None]
    rr = random.Random(3); bpy.context.view_layer.update()
    for i, o in enumerate(parts):
        home = o.location.copy(); off = Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(0.3, 1))).normalized() * rr.uniform(6, 12)
        start = 1 + int(i / max(1, len(parts)) * N * 0.45)
        W.key(o, "location", 1, home + off); W.key(o, "location", start, home + off); W.key(o, "location", start + int(N * 0.25), home)
    c, a = S.cam((14, -20, 8), (0, 0, 4.5), 30)
    W.cam_path(c, a, [(1, (16, -22, 9), (0, 0, 5)), (N, (10, -19, 6), (0, 0, 4.5))])

def L08_engines():  # April 1304: twelve siege engines in an arc below the crag
    SC.valley(); SC.camp(); cx, cy = SC.CRAG[0], SC.CRAG[1]
    for i in range(12):
        a = math.radians(-70 + i * 11); x, y = cx + 120 * math.cos(a), cy + 120 * math.sin(a) - 30
        F.trebuchet(arm_deg=52, at=(x, y, K.height(x, y)), yaw=math.degrees(math.atan2(cy - y, cx - x)) + 180)
    S.crowd(20, (-40, -20), 30, seed=8)
    c, a = S.cam((40, -90, 70), (-120, 40, 10), 30)
    W.cam_path(c, a, [(1, (40, -90, 70), (-120, 40, 10)), (N, (10, -100, 60), (-130, 50, 12))])

def L09_bombard():  # four months: engines firing, stones and fire hitting the walls
    SC.valley(trees=False); cx, cy = SC.CRAG[0], SC.CRAG[1]; rr = random.Random(5)
    for i in range(5):
        a = math.radians(-40 + i * 16); x, y = cx + 110 * math.cos(a), cy + 110 * math.sin(a) - 30
        root, pv = F.trebuchet(arm_deg=52, at=(x, y, K.height(x, y)), yaw=math.degrees(math.atan2(cy - y, cx - x)) + 180)
        f0 = 10 + i * int(N / 6); W.key(pv, "rotation_euler", f0, (0, math.radians(52), 0)); W.key(pv, "rotation_euler", f0 + 12, (0, math.radians(-60), 0))
        st = F.sphere((x, y, K.height(x, y) + 12), 0.5, "rock"); to = Vector((cx + rr.uniform(-15, 15), cy + rr.uniform(-15, 15), K.height(cx, cy) + 8))
        for f in range(0, 36, 2):
            t = f / 36; p = Vector((x, y, K.height(x, y) + 12)).lerp(to, t) + Vector((0, 0, 40 * t * (1 - t))); W.key(st, "location", f0 + 10 + f, p)
    for k in range(4):  # Greek fire on the walls
        x, y = cx + rr.uniform(-20, 20), cy + rr.uniform(-20, 20); K.fire(x, y, 3000); K.smoke((x, y, K.height(x, y)), 26)
    c, a = S.cam((cx + 60, cy - 110, K.height(cx, cy) + 20), (cx, cy, K.height(cx, cy) + 6), 45)
    W.cam_path(c, a, [(1, (cx + 70, cy - 112, K.height(cx, cy) + 22), (cx, cy, K.height(cx, cy) + 6)), (N, (cx + 40, cy - 105, K.height(cx, cy) + 18), (cx, cy, K.height(cx, cy) + 8))])
    S.ANCH["castle"] = Vector((cx, cy, K.height(cx, cy) + 12))

def L13_building():  # five master carpenters and forty-nine labourers: the frame half-built, the arm on the ground
    SC.valley(); SC.camp(); g = K.height(0, 0)
    F.trebuchet(arm_deg=52, at=(0, 0, g), yaw=-150, built=0.6)
    S.crowd(16, (2, -2), 7, ("carpenter", "labourer"), ("pull", "carry", "point", "stand"), seed=14)
    K.timber_stack((8, -6, K.height(8, -6)), 0.4, 16)
    c, a = S.cam((16, -16, g + 3), (0, 0, g + 3), 28)
    W.cam_path(c, a, [(1, (18, -17, g + 3.5), (0, 0, g + 3)), (N, (12, -15, g + 2.5), (-1, 1, g + 4))])

def L17_lever():  # the lever, explained: studio model with ink callouts (axle, short end, long end)
    root, pivot = S._studio_warwolf(arm=0, ink=os.environ.get("S10_INK") == "1")
    c, a = S.cam((2, -19, 6), (0, 0, 6), 32)
    W.cam_path(c, a, [(1, (3, -20, 6.2), (0, 0, 6)), (N, (0, -18, 6.6), (0, 0, 6.4))])
    S.ANCH["axle"] = pivot; S.ANCH["short"] = Vector((-2.6, -1.4, 6.0)); S.ANCH["long"] = Vector((8.0, -1.4, 6.0))

def L19_loading():  # the crew hauls the long end down; the box rises
    SC.valley(trees=False); SC.camp(); g = K.height(0, 0); root, pivot = S.warwolf(arm=-60)
    W.key(pivot, "rotation_euler", 1, (0, math.radians(-60), 0)); W.key(pivot, "rotation_euler", int(N * 0.85), (0, math.radians(39), 0))
    W.key(F.TREB["tip"], "rotation_euler", 1, (0, math.radians(60), 0)); W.key(F.TREB["tip"], "rotation_euler", int(N * 0.85), (0, math.radians(53), 0))
    S.crowd(8, (-6, 3), 3, ("labourer", "soldier"), ("pull",), face=-150, seed=19)
    c, a = S.cam((14, -12, g + 2.5), (-2, 2, g + 5), 26)
    W.cam_path(c, a, [(1, (15, -13, g + 2.5), (-2, 2, g + 5)), (N, (12, -11, g + 2.2), (-3, 2, g + 6))])
    S.ANCH["counterweight"] = next(o for o in F.TREB["cw"] if o.type == "MESH")

def L28_gate():  # nobody in, nobody out: soldiers bar the road below the gate
    SC.valley(); cx, cy, a_ = SC.CRAG; ux, uy = math.cos(a_), math.sin(a_)
    gx, gy = cx + 26 * ux, cy + 26 * uy   # the gatehouse faces down the tail
    for i in range(10):
        x, y = gx + 30 * ux + (i % 5 - 2) * 2.2 * -uy, gy + 30 * uy + (i % 5 - 2) * 2.2 * ux + (i // 5) * 2
        PP.person2((x, y, K.height(x, y)), math.degrees(math.atan2(gy - y, gx - x)) + 90, "soldier", "stand", 1.8, seed=280 + i)
    ex, ey = gx + 46 * ux, gy + 46 * uy
    c, a = S.cam((ex, ey, K.height(ex, ey) + 2.2), (gx, gy, K.height(gx, gy) + 6), 40, 4, (gx + 30 * ux, gy + 30 * uy, K.height(gx, gy) + 1.5))
    W.cam_path(c, a, [(1, (ex, ey, K.height(ex, ey) + 2.2), (gx, gy, K.height(gx, gy) + 6)), (N, (ex - 4 * ux, ey - 4 * uy, K.height(ex, ey) + 2.6), (gx, gy, K.height(gx, gy) + 7))])

def L08a_crag():  # the rock: cliffs on three sides, the river crossing below
    SC.valley(); K.birds(); cx, cy, a_ = SC.CRAG
    c, a = S.cam((-40, -50, 80), (-165, 85, 8), 28)
    W.cam_path(c, a, [(1, (-30, -60, 85), (-165, 85, 8)), (N, (-60, -45, 70), (-160, 90, 10))])
    S.ANCH["cliffs"] = Vector((cx - 42 * math.cos(a_), cy - 42 * math.sin(a_), K.height(cx, cy) - 8))
    S.ANCH["river"] = Vector((-150, 112, 0))
    S.ANCH["castle"] = Vector((cx, cy, K.height(cx, cy) + 10))

def L06_army():  # 'six more years': the English army camped across the valley
    SC.valley(); SC.camp(); K.birds()
    S.crowd(26, (10, -20), 18, ("soldier",), ("stand", "point", "hands_hips"), face=-150, seed=6)
    c, a = S.cam((60, -70, 30), (-40, 20, 4), 30)
    W.cam_path(c, a, [(1, (60, -70, 30), (-40, 20, 4)), (N, (40, -78, 24), (-50, 24, 6))])

def L20_drop():  # the box drops, the long end swings up (slowed, cutaway box)
    root, pivot, tip = S._mech(6, int(N * 0.45), int(N * 0.8), cut=True)
    c, a = S.cam((0, -24, 7.5), (-0.5, 0, 7.5), 28)
    W.cam_path(c, a, [(1, (1, -24.5, 7), (-0.5, 0, 7.5)), (N, (-0.5, -23, 8), (-1, 0, 8.5))])
    S.ANCH["tip"] = tip; S.ANCH["pivot"] = pivot; S.ANCH["counterweight"] = next(o for o in F.TREB["cw"] if o.type == "MESH")

def L21_tip():  # the sling at rest in the trough: pouch, two ropes, the hook (slow move, nothing moves yet)
    root, pivot = S._studio_warwolf(arm=39); cocked(); bpy.context.view_layer.update()
    p = F.TREB["tip"].matrix_world.translation.copy(); st = F.TREB["stone"][0].matrix_world.translation.copy()
    mid = (p + st) / 2 + Vector((0, 0, 0.3))
    c, a = S.cam(mid + Vector((2.5, -7.5, 2.4)), mid, 35, 4, mid)
    W.cam_path(c, a, [(1, mid + Vector((3.5, -7.2, 2.4)), mid), (N, mid + Vector((0.5, -7.8, 2.8)), mid)])
    S.ANCH["sling"] = F.TREB["tip"]; S.ANCH["stone"] = F.TREB["stone"][0]

def L22_sling():  # the arm whips over and the sling swings out (slowed), released near the end
    root, pivot, tip = S._mech(1, int(N * 0.4), N + 8, cut=False)  # cut just before the release: that belongs to L23 ('flies free')
    c, a = S.cam((10, -26, 7), (1.5, 0, 8), 30)
    W.cam_path(c, a, [(1, (10, -26, 7), (1.5, 0, 7.5)), (N, (6, -27, 9), (0.5, 0, 10))])
    S.ANCH["sling"] = tip

def L16_question():  # 'how does a pile of timber...': the machine as an ink drawing, slow orbit
    S._studio_warwolf(ink=True); c, a = S.cam((14, -18, 6), (0, 0, 4.8), 30)
    W.cam_path(c, a, [(1, (16, -16, 6), (0, 0, 4.8)), (int(N / 2), (4, -21, 5.6), (0, 0, 4.8)), (N, (-8, -19, 5.2), (0, 0, 4.8))])

def L02_reg():  # 'his job is a strange one': close on Reginald in the firelight
    watch_scene(); g = K.height(17.6, -24.6); h = (17.6, -24.6, g + 1.62)
    c, a = S.cam((19.9, -26.2, g + 1.55), h, 55, 2.0, h)
    W.cam_path(c, a, [(1, (20.1, -26.4, g + 1.5), h), (N, (19.5, -25.9, g + 1.6), (17.6, -24.6, g + 1.8))])
    S.ANCH["reginald"] = Vector(h) + Vector((0, 0, 0.25))

def L02c_wide():  # 'paid to watch them for forty nights': the beams, the fire, the castle on its rock above
    g = watch_scene()
    hc = K.height(-150, 60)
    c, a = S.cam((31, -35, g + 2.0), (-150, 60, hc + 6), 28, 8, (19, -22, g + 1))
    W.cam_path(c, a, [(1, (31, -35, g + 2.0), (-150, 60, hc + 6)), (N, (30, -34, g + 2.6), (-150, 60, hc + 9))])
    S.ANCH["beams"] = Vector((19, -19, g + 1.5))

def L18_box():  # the counterweight box: hold still, push in to the cutaway (rocks and earth inside)
    root, pivot = S._studio_warwolf(arm=39, cut=True); cocked(); bpy.context.view_layer.update()
    vol = lambda o: o.dimensions.x * o.dimensions.y * o.dimensions.z
    cw = max((o for o in F.TREB["cw"] if o.type == "MESH"), key=vol)  # the box, not a hanger beam
    p = sum((cw.matrix_world @ Vector(v) for v in cw.bound_box), Vector()) / 8
    c, a = S.cam(p + Vector((-5, -10, 1.5)), p, 32)
    W.cam_path(c, a, [(1, p + Vector((-6, -12, 2)), p), (N, p + Vector((-3, -6.5, 0.8)), p)])
    S.ANCH["counterweight"] = cw

def L19b_pin():  # 'then someone pulls the pin': close on the long end held down at the floor, a labourer at the rope
    root, pivot = S._studio_warwolf(arm=39); cocked(); bpy.context.view_layer.update()
    p = F.TREB["tip"].matrix_world.translation.copy()  # about (7, 0, 0.35)
    PP.person2((p.x + 1.5, p.y - 0.5, 0), -75, "labourer", "pull", 1.75, -10, seed=191)  # in profile, hands on the rope
    aim = p + Vector((-0.4, 0, 0.7))
    c, a = S.cam(p + Vector((3.2, -5.2, 1.6)), aim, 35, 4, p + Vector((0, 0, 0.4)))
    W.cam_path(c, a, [(1, p + Vector((3.4, -5.6, 1.7)), aim), (N, p + Vector((2.6, -4.4, 1.3)), aim)])
    S.ANCH["pin"] = F.TREB["tip"]

def L23_free():  # 'one rope slips off a hook, and the stone flies free': the release lands on 'free'
    fr = min(N - 30, max(20, wframe("free", 23, 0.6)))
    root, pivot, tip = S._mech(max(2, fr - 40), fr - 16, fr, cut=False)
    W.release(F.TREB["stone"][0], fr, vel=(-34, 0, 17), frames=60, slow=4, trail=False)
    c, a = S.cam((8, -26, 8), (0, 0, 9), 30)
    W.cam_path(c, a, [(1, (8, -26, 8), (0.5, 0, 9)), (fr, (5, -27, 9), (-1, 0, 11)), (N, (0, -28, 10), (-12, 0, 14))])
    S.ANCH["sling"] = tip; S.ANCH["stone"] = F.TREB["stone"][0]

def L24_fire():  # 'now picture all of that, at the largest size': the full machine fires at Stirling (the thumbnail view)
    SC.valley(); SC.camp(); K.birds()
    root, pivot = S.warwolf((0, 0, None)); tip = F.TREB["tip"]
    W.throw(pivot, tip, [(1, 52), (20, 46), (38, 15), (51, -38), (62, -72), (77, -64)],
            [(1, -52), (20, -51), (38, -55), (49, -115), (58, -195), (72, -240)])
    W.release(F.TREB["stone"][0], 55, vel=(-30, 12, 20), trail=False)
    S.crowd(9, (5, -3), 5, face=150, seed=2); S.clear((19, -19), 10); g = K.height(19, -19)
    c, a = S.cam((19, -19, g + 1.0), (-70, 22, K.height(-70, 22) + 20), 24, 11, (0, 0, K.height(0, 0) + 6))
    W.cam_path(c, a, [(1, (19.5, -19.5, g + 0.9), (-70, 22, K.height(-70, 22) + 18)), (N, (17.5, -17.5, g + 1.3), (-70, 22, K.height(-70, 22) + 26))])
    S.ANCH["castle"] = Vector((-150, 60, K.height(-150, 60) + 12)); S.ANCH["stone"] = F.TREB["stone"][0]

def L26_flag2():  # 'they offer to surrender': the white flag from lower and closer, against the sky
    S.BUILD["s02"](); F.sc.frame_set(1); zt = bpy.data.objects["cam"].constraints[0].target.location.z - 1.5
    z = max(K.height(-8, 4) + 1.7, zt - 1.0)
    recam([(0, (-8, 4.0, z), (0.2, 5.6, zt + 2.0)), (1, (-7.6, 4.4, z + 0.2), (0.2, 5.6, zt + 2.3))], 50)

def L26_castle():  # 'they offer to surrender': Stirling seen from the siege lines, an ink white flag rises over it
    SC.valley(); SC.camp(); K.birds(); cx, cy, a_ = SC.CRAG; hc = K.height(cx, cy)
    x0, y0 = -55, 5; S.clear((x0, y0), 8); g = K.height(x0, y0)
    c, a = S.cam((x0, y0, g + 6.0), (cx, cy, hc + 8), 32)
    W.cam_path(c, a, [(1, (x0, y0, g + 6.0), (cx, cy, hc + 8)), (N, (x0 - 5, y0 + 2, g + 6.5), (cx, cy, hc + 9))])
    S.ANCH["castle"] = Vector((cx, cy, hc + 14))

def L27_king2():  # 'Edward refuses': eye level, from his right-front side so the raised hand doesn't hide his face
    S.BUILD["s06"](); g = K.height(6, -6)
    recam([(0, (3.1, -7.6, g + 1.72), (6, -6, g + 1.9)), (1, (3.4, -7.4, g + 1.72), (6, -6, g + 1.92))], 50, 2.8, (6, -6.1, g + 1.9))

def L33_surrender():  # '24 July: the garrison was finally allowed to surrender': from the castle, down to the camp
    S.BUILD["s03"](); h = K.height(-112, 34)
    recam([(0, (-112, 34, h + 22), (0, 0, K.height(0, 0) + 4)), (1, (-106, 30, h + 20), (0, 0, K.height(0, 0) + 6))], 30)

def L37_end():  # the end: from Reginald at the fire, a slow pull back and up to the castle on its rock
    g = watch_scene()
    c, a = S.cam((21, -27, g + 1.5), (17.6, -24.6, g + 1.7), 40)
    W.cam_path(c, a, [(1, (21, -27, g + 1.5), (17.6, -24.6, g + 1.7)), (int(N * 0.5), (30, -36, g + 6), (0, -10, g + 8)),
                      (N, (40, -46, g + 14), (-120, 40, g + 30))])
    S.ANCH["reginald"] = Vector((17.6, -24.6, g + 1.9))

def T01_thumb():  # thumbnail plate: the Warwolf mid-throw in the foreground, Stirling on its crag behind
    E_ = lambda k, d: float(os.environ.get(k, d))
    SC.valley(); SC.camp(); K.birds()
    S.warwolf((0, 0, None), yaw=E_("TYAW", "-150"), arm=E_("TARM", "-35"), sling=E_("TSLING", "-150"))
    S.crowd(9, (5, -3), 5, face=150, seed=2)
    cx, cy = E_("CX", "14"), E_("CY", "-14"); S.clear((cx, cy), 10); g = K.height(cx, cy)
    tx, ty = E_("AX", "-60"), E_("AY", "20")
    S.cam((cx, cy, g + E_("CZ", "1.2")), (tx, ty, K.height(tx, ty) + E_("AZ", "18")), E_("LENS", "24"), 11, (0, 0, K.height(0, 0) + 6))
    S.ANCH["castle"] = Vector((-150, 60, K.height(-150, 60) + 12)); S.ANCH["arm_tip"] = F.TREB["tip"]

BUILD = dict(T01=T01_thumb, L01=L01_watch, L02=L02_reg, L02b=L02_beams, L02c=L02c_wide, L03=L03_assemble, L06=L06_army,
             L08a=L08a_crag, L08=L08_engines, L09=L09_bombard, L13=L13_building, L16=L16_question, L17=L17_lever, L18=L18_box,
             L19=L19_loading, L19b=L19b_pin, L20=L20_drop, L21=L21_tip, L22=L22_sling, L23=L23_free, L24=L24_fire,
             L26=L26_castle, L27=L27_king2, L28=L28_gate, L32=L13_building, L33=L33_surrender, L37=L37_end)
for lid, sid in edl_long.REUSE.items(): BUILD[lid] = reuse(sid)

if __name__ == "__main__":
    p = bpy.context.preferences.addons["cycles"].preferences
    try:
        p.compute_device_type = "METAL"; p.get_devices()
        for d in p.devices: d.use = True
    except Exception: pass
    F.mats(); random.seed(7); BUILD[SHOT]()
    name = SHOT + ("ink" if os.environ.get("S10_INK") == "1" else "")
    S.export_anchors(os.path.join(S.OUT, f"{name}_anchors.json"), S.F0, S.F1)
    if os.environ.get("LODESTONE_PROBE"):  # print where the machine's key parts are (for framing)
        bpy.context.scene.frame_set(int(os.environ["LODESTONE_PROBE"])); bpy.context.view_layer.update()
        T = F.TREB; print("PROBE tip", tuple(round(v, 2) for v in T["tip"].matrix_world.translation))
        for o in T.get("cw", []):
            if o.type == "MESH":
                bb = [o.matrix_world @ Vector(v) for v in o.bound_box]; lo = [min(p[i] for p in bb) for i in range(3)]; hi = [max(p[i] for p in bb) for i in range(3)]
                print("PROBE cw", o.name, [round(v, 2) for v in lo], [round(v, 2) for v in hi])
        st = T.get("stone"); print("PROBE stone", tuple(round(v, 2) for v in st[0].matrix_world.translation) if st else None)
        sys.exit(0)
    if os.environ.get("LODESTONE_DRYRUN") == "1": print("DRYRUN_OK", SHOT, len(bpy.data.objects)); sys.exit(0)
    if os.environ.get("LODESTONE_STEP"): F.sc.frame_step = max(1, int(os.environ["LODESTONE_STEP"]))  # preview: first/middle/last frames
    F.render(samples=int(os.environ.get("LODESTONE_SAMPLES", "32")), anim=(S.F0, S.F1, name))
