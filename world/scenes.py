# Lodestone world scenes v1 (DRAFT). Local look tests on the Mac mini (Blender 5.x, EEVEE):
#   LODESTONE_ENGINE=EEVEE blender -b -P world/scenes.py -- <assets> <out> <scene_id> <res_pct>
import os, bpy, sys, os, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "style"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frames as F
import kit as K
import people as PP

CRAG = (-150, 60, math.radians(30))
CAMP = [(0, 0, 18)]  # keep woods out of the siege camp

def valley(trees=True):
    """The whole Stirling valley: crag + castle + town, river, woods, siege camp. Shared by every exterior shot."""
    K.TER["crag"] = CRAG
    K.cinematic_light(); K.terrain2()
    P = K.protos()
    Pf = K.stirling(*CRAG); K.town(Pf)
    if trees:
        woods = [(120, 120, 30), (-40, 200, 40), (160, -60, 25), (-260, 160, 45), (60, 260, 50), (-60, -120, 30)]
        K.scatter(P, ["pine0", "pine1", "oak0", "oak1", "oak2"], 420, None, CAMP + [(-150, 60, 60)], (0.8, 1.4), 0.3, 18, woods)
        K.scatter(P, ["oak0", "oak1", "oak2", "pine0"], 70, (-300, 300, -150, 350), CAMP + [(-150, 60, 70)], (0.9, 1.3), 0.3, 14)
        K.scatter(P, ["bush0", "bush1"], 260, (-120, 120, -80, 120), [(0, 0, 10)], (0.8, 1.6), -1, 12)
    return P, Pf

def camp():
    """English siege camp: royal pavilions, ridge tents, 30 wagons of Warwolf parts, timber, fires."""
    K.pavilion((14, 10, K.height(14, 10)), 3.2, 2.6)
    for i, (x, y) in enumerate([(22, 4), (8, 20), (26, 16), (-12, 18), (32, 0), (18, 28)]):
        K.pavilion((x, y, K.height(x, y)), 2.2 + (i % 2) * 0.5, 2.1,
                   c2=[(0.6, 0.08, 0.06), (0.12, 0.2, 0.45), (0.7, 0.55, 0.15)][i % 3])
    for i, (x, y) in enumerate([(-30, 30), (-45, 14), (-24, 46), (-58, 34), (-38, 52), (-66, 16)]):  # forward camp toward the crag
        K.pavilion((x, y, K.height(x, y)), 2.0 + (i % 3) * 0.4, 2.0, c2=[(0.12, 0.2, 0.45), (0.6, 0.08, 0.06), (0.7, 0.55, 0.15)][i % 3])
    for x, y in [(-50, 26), (-34, 40)]:
        K.fire(x, y); K.smoke((x, y, K.height(x, y)), 12)
    for i, (x, y) in enumerate([(-26, 6), (-32, -2), (-40, 4)]):
        K.wagon((x, y, K.height(x, y)), 0.6 + i * 0.4, "stone")
    for i in range(10):
        x, y = 36 + (i % 5) * 5.5, -14 + (i // 5) * 6
        K.wagon((x, y, K.height(x, y)), 0.1, "timber" if i % 3 else "stone")
    for x, y in [(-14, -8), (-20, 2)]: K.timber_stack((x, y, K.height(x, y)), 0.4)
    for x, y in [(6, 14), (20, 22)]:
        K.fire(x, y); K.smoke((x, y, K.height(x, y)))

def W01_valley():
    valley(); camp(); F.trebuchet(at=(0, 0, K.height(0, 0)), arm_deg=52, yaw=-150)
    K.birds()
    F.camera((60, -70, 26), (-110, 60, 18), 30)

def W02_valley_portrait():
    valley(); camp(); K.grass_patch((24, -26), 22, 4000); F.trebuchet(at=(0, 0, K.height(0, 0)), arm_deg=52, yaw=-150)
    K.birds()
    F.camera((30, -34, 6), (-120, 70, 22), 26, 5.6, (0, 0, 6), portrait=True)

def C01_cast():  # lineup: every role, full body
    K.cinematic_light(-30, 24, 0.0); K.TER["crag"] = CRAG; K.terrain2(); K.grass_patch((0, 1), 5, 600)
    g = K.height(0, 0); s0 = int(os.environ.get("SEED0", "0"))
    cast = [("king", "refuse"), ("soldier", "stand"), ("soldier", "watch"), ("defender", "stand"), ("defender", "wave_flag"),
            ("engineer", "point"), ("carpenter", "stand"), ("labourer", "pull"), ("labourer", "hands_hips")]
    for i, (role, pose) in enumerate(cast):
        x = -4.4 + i * 1.1; PP.person2((x, 0, K.height(x, 0)), 0, role, pose, None, 0, seed=s0 + i)
    F.camera((0, -9.5, K.height(0, -9.5) + 1.3), (0, 0, g + 1.15), 32, 8, (0, 0, g + 1.2))

def C02_faces():  # head-and-shoulders: do the faces read, and are they all different?
    K.cinematic_light(-30, 24, 0.0); K.TER["crag"] = CRAG; K.terrain2()
    g = K.height(0, 0); s0 = int(os.environ.get("SEED0", "0"))
    cast = [("king", "stand"), ("soldier", "stand"), ("defender", "stand"), ("engineer", "stand"), ("carpenter", "stand"), ("labourer", "stand"), ("defender", "watch"), ("soldier", "watch")]
    for i, (role, pose) in enumerate(cast):
        x = -1.85 + i * 0.53; PP.person2((x, i % 2 * 0.5, K.height(x, 0)), 0, role, pose, 1.75, 0, seed=s0 + 20 + i)
    F.camera((0, -4.2, g + 1.85), (0, 0, g + 1.7), 50, 8, (0, 0, g + 1.75))

SCENES = {f.__name__: f for f in [W01_valley, W02_valley_portrait, C01_cast, C02_faces]}

if __name__ == "__main__":
    p = bpy.context.preferences.addons["cycles"].preferences
    try:
        p.compute_device_type = "METAL"; p.get_devices()
        for d in p.devices: d.use = True
    except Exception: pass
    F.sc["device"] = "GPU"; F.mats(); SCENES[F.FID](); F.render(samples=64)
