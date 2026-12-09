# Lodestone people v2 (DRAFT). Stylised period figures: real proportions, hands, layered clothes,
# faces with eyes and brows, hair/beards, role kits (king, soldier, carpenter, labourer, defender).
import bpy, bmesh, math, random
from mathutils import Vector, Matrix
import frames as F
import kit as K

R = random.Random(9)
SKIN = [(0.72, 0.5, 0.38), (0.62, 0.42, 0.3), (0.78, 0.58, 0.45)]
HAIR = [(0.12, 0.08, 0.05), (0.3, 0.18, 0.08), (0.45, 0.3, 0.15), (0.5, 0.48, 0.45)]

def lathe(name, prof, mat, sx=1.0, sy=0.78, seg=20):
    """Body part from a (radius, z) profile spun around Z; elliptical so torsos aren't tubes."""
    bm = bmesh.new(); rings = []
    for r, z in prof:
        rings.append([bm.verts.new((math.cos(a) * r * sx, math.sin(a) * r * sy, z))
                      for a in (i * 2 * math.pi / seg for i in range(seg))])
    for a, b in zip(rings, rings[1:]):
        for i in range(seg):
            bm.faces.new((a[i], a[(i + 1) % seg], b[(i + 1) % seg], b[i]))
    bm.faces.new(rings[-1]); bm.faces.new(list(reversed(rings[0])))
    o = K.mesh_obj(name, bm, mat, smooth=True); o.modifiers.new("s", "SUBSURF").levels = 1
    return o

def limb(p0, p1, r0, r1, mat, name="limb"):
    d = (Vector(p1) - Vector(p0)); L = d.length
    o = lathe(name, [(r0 * 0.6, 0), (r0, 0.06 * L), (r1, L * 0.94), (r1 * 0.6, L)], mat, 1, 1, 12)
    o.matrix_world = Matrix.Translation(Vector(p0)) @ Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
    return o

def ball(loc, r, mat, sc=(1, 1, 1), seg=16):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=r, location=loc)
    o = bpy.context.active_object; o.scale = sc; o.data.materials.append(mat)
    o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons)); return o

ROLES = {  # tunic, hose, extra
    "king":      dict(tunic=(0.55, 0.06, 0.05), hose=(0.12, 0.1, 0.2), hat="crown", cloak=(0.5, 0.04, 0.04), beard=True),
    "soldier":   dict(tunic=(0.62, 0.6, 0.58), hose=(0.2, 0.18, 0.16), hat="kettle", surcoat=(0.65, 0.08, 0.06)),
    "defender":  dict(tunic=(0.6, 0.6, 0.6), hose=(0.18, 0.2, 0.25), hat="kettle", surcoat=(0.15, 0.2, 0.45)),
    "carpenter": dict(tunic=(0.45, 0.36, 0.22), hose=(0.25, 0.2, 0.15), hat="coif", apron=(0.7, 0.64, 0.52)),
    "labourer":  dict(tunic=(0.35, 0.38, 0.26), hose=(0.3, 0.24, 0.18), hat=None),
    "engineer":  dict(tunic=(0.18, 0.22, 0.4), hose=(0.15, 0.12, 0.1), hat="hood", beard=True),
}
POSES = {  # (left shoulder pitch, right shoulder pitch, elbow bend, spread) degrees
    "stand": (5, 5, 10, 8), "point": (5, 95, 5, 10), "raise": (5, 160, 10, 15), "pull": (70, 70, 40, 12),
    "carry": (55, 55, 80, 18), "hands_hips": (20, 20, 120, 40), "refuse": (5, 70, 100, 25), "wave_flag": (5, 170, 20, 10),
    "watch": (25, 25, 110, 15),
}

def person2(loc, yaw=0.0, role="labourer", pose="stand", h=1.75, look=0.0, seed=None):
    """One figure. yaw in degrees (0 = facing -Y). Returns root empty."""
    rr = random.Random(seed if seed is not None else R.random()); k = h / 1.75; rl = ROLES[role]
    s0 = F.before(); P = lambda name, c: K.paint(name, c, None, 8, 0.8)
    skin = P("skin", rr.choice(SKIN)); hair = P("hair", rr.choice(HAIR))
    tun = P("tunic", rl["tunic"]); hose = P("hose", rl["hose"]); shoe = P("shoe", (0.12, 0.08, 0.05))
    if role in ("soldier", "defender"):  # mail: grey with fine noise reads as chainmail at a distance
        tun = K.paint("mail", (0.24, 0.25, 0.27), (0.1, 0.1, 0.11), 120, 0.45)
    for sx in (-1, 1):  # legs + shoes
        limb((sx * 0.1 * k, 0, 0.08 * k), (sx * 0.095 * k, 0, 0.82 * k), 0.055 * k, 0.08 * k, hose)
        ball((sx * 0.1 * k, -0.05 * k, 0.05 * k), 0.07 * k, shoe, (0.85, 1.5, 0.6))
    # tunic: fitted chest, belted waist, flared skirt to the knee
    lathe("tunic", [(0.2 * k, 0.5 * k), (0.22 * k, 0.62 * k), (0.18 * k, 0.95 * k), (0.17 * k, 1.05 * k), (0.2 * k, 1.3 * k),
                    (0.21 * k, 1.42 * k), (0.12 * k, 1.5 * k), (0.06 * k, 1.53 * k)], tun)
    if "surcoat" in rl:
        lathe("surcoat", [(0.215 * k, 0.55 * k), (0.2 * k, 0.9 * k), (0.185 * k, 1.05 * k), (0.205 * k, 1.38 * k), (0.12 * k, 1.42 * k)],
              P("surcoat", rl["surcoat"]), 1.02, 0.82)
    if "apron" in rl:
        lathe("apron", [(0.2 * k, 0.6 * k), (0.185 * k, 1.05 * k), (0.15 * k, 1.12 * k)], P("apron", rl["apron"]), 1.05, 0.83)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.18 * k, minor_radius=0.018 * k, location=(0, 0, 1.02 * k))
    belt = bpy.context.active_object; belt.scale.y = 0.8; belt.data.materials.append(P("leather", (0.2, 0.12, 0.06)))
    ball((0.14 * k, -0.08 * k, 0.97 * k), 0.045 * k, P("leather", (0.2, 0.12, 0.06)), (1, 0.6, 1.1))  # pouch
    # head
    ball((0, 0, 1.6 * k), 0.05 * k, skin)  # neck
    hc = Vector((0, 0, 1.73 * k)); ball(hc, 0.115 * k, skin, (0.92, 0.98, 1.1), 24)
    for sx in (-1, 1):
        ball(hc + Vector((sx * 0.04 * k, -0.098 * k, 0.012 * k)), 0.022 * k, K.paint("eyewhite", (0.9, 0.88, 0.84)), (1, 0.6, 0.8))
        ball(hc + Vector((sx * 0.04 * k, -0.11 * k, 0.012 * k)), 0.012 * k, K.paint("pupil", (0.03, 0.03, 0.03)))
        bpy.ops.mesh.primitive_cube_add(size=1, location=hc + Vector((sx * 0.042 * k, -0.105 * k, 0.045 * k)))
        br = bpy.context.active_object; br.scale = (0.04 * k, 0.012 * k, 0.01 * k); br.rotation_euler.y = sx * 0.15; br.data.materials.append(hair)
        ball(hc + Vector((sx * 0.105 * k, 0, 0)), 0.025 * k, skin, (0.5, 1, 1.2))  # ears
    ball(hc + Vector((0, -0.115 * k, -0.02 * k)), 0.022 * k, skin, (0.8, 1.1, 1.2))  # nose
    bpy.ops.mesh.primitive_cube_add(size=1, location=hc + Vector((0, -0.105 * k, -0.06 * k)))
    mo = bpy.context.active_object; mo.scale = (0.04 * k, 0.01 * k, 0.006 * k); mo.data.materials.append(K.paint("mouth", (0.3, 0.12, 0.1)))
    if rl.get("beard") or rr.random() < 0.35:
        ball(hc + Vector((0, -0.07 * k, -0.065 * k)), 0.075 * k, hair, (1.05, 0.75, 0.8))
    hat = rl["hat"]
    if hat in (None, "crown", "coif"):
        ball(hc + Vector((0, 0.015 * k, 0.03 * k)), 0.12 * k, hair, (0.97, 0.99, 0.9))
    if hat == "crown":
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.112 * k, depth=0.06 * k, location=hc + Vector((0, 0, 0.1 * k)))
        cr = bpy.context.active_object; gold = K.paint("gold2", (0.85, 0.62, 0.2), (0.6, 0.4, 0.1), 20, 0.3)
        cr.data.materials.append(gold); cr.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 1
        for i in range(8):
            a = i * math.pi / 4; bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.022 * k, depth=0.07 * k,
                                                                 location=hc + Vector((math.cos(a) * 0.105 * k, math.sin(a) * 0.105 * k, 0.16 * k)))
            bpy.context.active_object.data.materials.append(gold)
    elif hat == "kettle":  # kettle helmet: dome + wide brim
        ball(hc + Vector((0, 0, 0.04 * k)), 0.13 * k, K.paint("steel2", (0.2, 0.21, 0.23), (0.1, 0.1, 0.11), 30, 0.3), (1, 1, 0.8))
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.2 * k, depth=0.012 * k, location=hc + Vector((0, 0, 0.03 * k)))
        bpy.context.active_object.data.materials.append(K.paint("steel2", (0.2, 0.21, 0.23), (0.1, 0.1, 0.11), 30, 0.3))
    elif hat == "coif":
        ball(hc + Vector((0, 0.02 * k, 0.04 * k)), 0.125 * k, K.paint("linen", (0.86, 0.82, 0.72)), (1, 1, 0.92))
    elif hat == "hood":
        ball(hc + Vector((0, 0.06 * k, 0.03 * k)), 0.14 * k, tun, (1, 1.05, 1.08))
        ball((0, 0.02 * k, 1.52 * k), 0.2 * k, tun, (1.2, 1, 0.45))  # hood cape on the shoulders
    if "cloak" in rl:
        lathe("cloak", [(0.27 * k, 0.12 * k), (0.25 * k, 0.8 * k), (0.22 * k, 1.3 * k), (0.15 * k, 1.5 * k)], P("cloak", rl["cloak"]), 1.1, 0.9)
        bpy.ops.mesh.primitive_torus_add(major_radius=0.14 * k, minor_radius=0.045 * k, location=(0, 0, 1.5 * k))
        bpy.context.active_object.data.materials.append(K.paint("ermine", (0.92, 0.9, 0.85), (0.7, 0.68, 0.64), 40))
    # arms: shoulder -> elbow -> wrist, with a mitten hand and thumb
    lp, rp, el, spread = POSES[pose]
    for sx, pitch in ((-1, lp), (1, rp)):
        sh = Vector((sx * 0.22 * k, 0, 1.42 * k)); a = math.radians(pitch); sp = math.radians(spread)
        up = Vector((sx * math.sin(sp) * 0.29 * k, -math.sin(a) * 0.29 * k, -math.cos(a) * 0.29 * k))
        elb = sh + up
        b = a + math.radians(el)
        fore = Vector((sx * math.sin(sp) * 0.05 * k, -math.sin(b) * 0.26 * k, -math.cos(b) * 0.26 * k))
        wr = elb + fore
        limb(sh, elb, 0.06 * k, 0.05 * k, tun); limb(elb, wr, 0.05 * k, 0.04 * k, tun)
        hd = ball(wr + fore.normalized() * 0.04 * k, 0.045 * k, skin, (0.75, 1, 1.25))
        ball(wr + fore.normalized() * 0.02 * k + Vector((-sx * 0.035 * k, -0.02 * k, 0)), 0.018 * k, skin, (1, 1, 1.6))
    if pose == "wave_flag":
        F.beam((0.3 * k, -0.15 * k, 1.9 * k), (0.3 * k, -0.15 * k, 2.9 * k), 0.03, 0.03, "wood_dark")
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=16, y_subdivisions=10, size=1, location=(0.75 * k, -0.15 * k, 2.55 * k), rotation=(math.radians(90), 0, 0))
        fl = bpy.context.active_object; fl.scale = (0.9, 0.6, 1); fl.data.materials.append(K.paint("white_flag", (0.8, 0.78, 0.72)))
        wv = fl.modifiers.new("w", "WAVE"); wv.height = 0.07; wv.width = 0.35; wv.speed = 0.06; wv.use_normal = True
        wv.start_position_x = -0.45
    parts = F.since(s0)
    for p in parts:
        if p.type == "MESH": K.outline(p, 0.008 * k)
    root = F.empty("p2", (0, 0, 0)); F.parent(parts, root)
    root.location = loc; root.rotation_euler.z = math.radians(yaw); return root
