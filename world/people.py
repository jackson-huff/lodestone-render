# Lodestone people v3 (DRAFT 2026-12-09). Stylised period figures (c. 1300): every person gets a face built from
# random parts (head and jaw shape, eyes and lids, brows, nose, mouth, ears, age, hair, facial hair), role armour
# (mail, gambesons, surcoats with the cross or saltire, kettle hats, coifs, shields, spears, swords) and varied
# clothing (dyed tunics with hem bands, hoods, straw hats, aprons, rolled sleeves, robes).
# Small parts share unit meshes (no bpy.ops), so a crowd builds quickly.
import bpy, bmesh, math, random
from mathutils import Vector, Matrix
import frames as F
import kit as K

R = random.Random(9)
SKIN = [(0.74, 0.52, 0.4), (0.66, 0.44, 0.32), (0.8, 0.6, 0.47), (0.58, 0.38, 0.27), (0.76, 0.5, 0.42), (0.7, 0.5, 0.36)]
HAIR = [(0.1, 0.07, 0.05), (0.25, 0.15, 0.07), (0.42, 0.28, 0.14), (0.55, 0.42, 0.22), (0.45, 0.17, 0.06), (0.32, 0.2, 0.1)]
GREY = [(0.55, 0.53, 0.5), (0.72, 0.7, 0.66), (0.42, 0.4, 0.38)]
DYES = [(0.45, 0.12, 0.08), (0.18, 0.25, 0.42), (0.5, 0.42, 0.18), (0.3, 0.34, 0.2), (0.42, 0.36, 0.28),
        (0.36, 0.3, 0.24), (0.4, 0.35, 0.26), (0.26, 0.2, 0.3), (0.5, 0.28, 0.12), (0.2, 0.3, 0.28)]  # no near-whites: they clip under AgX
GAMB = [(0.55, 0.45, 0.3), (0.5, 0.48, 0.4), (0.42, 0.3, 0.18), (0.6, 0.55, 0.45), (0.35, 0.33, 0.3)]
PW = 0.008  # ink outline width for people, metres

# ---------------- materials ----------------
_mc = {}
def mail():
    if "mail3" in _mc: return _mc["mail3"]
    m = bpy.data.materials.new("mail3"); m.use_nodes = True; N = m.node_tree.nodes; L = m.node_tree.links
    b = N["Principled BSDF"]; b.inputs["Metallic"].default_value = 0.6; b.inputs["Roughness"].default_value = 0.62
    tc = N.new("ShaderNodeTexCoord"); vo = N.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 140
    vo.feature = "DISTANCE_TO_EDGE"
    ramp = N.new("ShaderNodeValToRGB"); ramp.color_ramp.elements[0].color = (0.04, 0.04, 0.045, 1); ramp.color_ramp.elements[1].color = (0.16, 0.165, 0.175, 1)
    ramp.color_ramp.elements[1].position = 0.18
    bump = N.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.5
    L.new(tc.outputs["Object"], vo.inputs["Vector"]); L.new(vo.outputs["Distance"], ramp.inputs["Fac"])
    L.new(ramp.outputs["Color"], b.inputs["Base Color"]); L.new(vo.outputs["Distance"], bump.inputs["Height"]); L.new(bump.outputs["Normal"], b.inputs["Normal"])
    _mc["mail3"] = m; return m

def quilt(c):
    """Gambeson: padded cloth stitched in vertical channels."""
    key = f"quilt_{c}"
    if key in _mc: return _mc[key]
    m = bpy.data.materials.new(key); m.use_nodes = True; N = m.node_tree.nodes; L = m.node_tree.links
    b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.9
    tc = N.new("ShaderNodeTexCoord"); wv = N.new("ShaderNodeTexWave"); wv.wave_type = "BANDS"; wv.bands_direction = "X"
    wv.inputs["Scale"].default_value = 9; wv.inputs["Distortion"].default_value = 0.4
    ramp = N.new("ShaderNodeValToRGB"); ramp.color_ramp.elements[0].color = (*(x * 0.72 for x in c), 1); ramp.color_ramp.elements[1].color = (*c, 1)
    ramp.color_ramp.elements[1].position = 0.1
    bump = N.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.35
    L.new(tc.outputs["Object"], wv.inputs["Vector"]); L.new(wv.outputs["Fac"], ramp.inputs["Fac"]); L.new(ramp.outputs["Color"], b.inputs["Base Color"])
    L.new(wv.outputs["Fac"], bump.inputs["Height"]); L.new(bump.outputs["Normal"], b.inputs["Normal"])
    _mc[key] = m; return m

def metal(name, c, rough=0.35):
    m = K.paint(name, c, tuple(x * 0.6 for x in c), 30, rough)
    m.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 1.0; return m

P = lambda name, c: K.paint(name, c, None, 8, 0.8)

# ---------------- unit meshes and parts (no bpy.ops) ----------------
_U = {}
def _unit(kind):
    me = _U.get(kind)
    if me is not None and me.name in bpy.data.meshes: return me
    bm = bmesh.new()
    if kind in ("sph", "hemi"): bmesh.ops.create_uvsphere(bm, u_segments=16 if kind == "sph" else 28, v_segments=10 if kind == "sph" else 16, radius=1.0)
    elif kind == "sph2": bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=16, radius=1.0)
    elif kind == "cube": bmesh.ops.create_cube(bm, size=1.0)
    elif kind == "cyl": bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=24, radius1=1.0, radius2=1.0, depth=1.0)
    elif kind == "cone": bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=14, radius1=1.0, radius2=0.0, depth=1.0)
    elif kind == "pyr": bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=4, radius1=1.0, radius2=0.0, depth=1.0)
    if kind == "hemi": bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -1e-4], context="VERTS")
    me = bpy.data.meshes.new("u_" + kind); bm.to_mesh(me); bm.free()
    if kind in ("sph", "sph2", "hemi", "cyl", "cone"): me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.materials.append(None); me.materials.append(K.ink_mat())
    _U[kind] = me; return me

class Fig:
    def __init__(self, k, rr): self.k, self.rr, self.parts = k, rr, []

    def prim(self, kind, loc, scale, mat, rot=None, ink=1.0):
        o = bpy.data.objects.new("pp", _unit(kind)); bpy.context.collection.objects.link(o)
        o.location = loc; o.scale = scale
        if rot is not None:
            if len(rot) == 4: o.rotation_mode = "QUATERNION"; o.rotation_quaternion = rot
            else: o.rotation_euler = rot
        sl = o.material_slots[0]; sl.link = "OBJECT"; sl.material = mat
        if ink and K.OUTLINE["on"]:
            s = o.modifiers.new("ink", "SOLIDIFY"); s.thickness = PW * self.k * ink * 3 / (abs(scale[0]) + abs(scale[1]) + abs(scale[2]))
            s.use_flip_normals = True; s.use_rim = False; s.offset = 1.0; s.material_offset = 1
        self.parts.append(o); return o

    def ball(self, loc, r, mat, sc=(1, 1, 1), hi=False, ink=1.0, rot=None):
        return self.prim("sph2" if hi else "sph", loc, (r * sc[0], r * sc[1], r * sc[2]), mat, rot, ink)

    def box(self, loc, size, mat, rot=None, ink=1.0):
        return self.prim("cube", loc, size, mat, rot, ink)

    def rod(self, p0, p1, r, mat, kind="cyl", ink=1.0):
        p0, p1 = Vector(p0), Vector(p1); d = p1 - p0
        q = Vector((0, 0, 1)).rotation_difference(d.normalized())
        return self.prim(kind, (p0 + p1) / 2, (r, r, d.length), mat, q, ink)

    def lathe(self, name, prof, mat, sx=1.0, sy=0.78, seg=20, ink=True):
        """Body part from a (radius, z) profile spun around Z; elliptical so torsos aren't tubes."""
        bm = bmesh.new(); rings = []
        for r, z in prof:
            rings.append([bm.verts.new((math.cos(a) * r * sx, math.sin(a) * r * sy, z)) for a in (i * 2 * math.pi / seg for i in range(seg))])
        for a, b in zip(rings, rings[1:]):
            for i in range(seg): bm.faces.new((a[i], a[(i + 1) % seg], b[(i + 1) % seg], b[i]))
        bm.faces.new(rings[-1]); bm.faces.new(list(reversed(rings[0])))
        o = K.mesh_obj(name, bm, mat, smooth=True); o.modifiers.new("s", "SUBSURF").levels = 1
        if ink: K.outline(o, PW * self.k)
        self.parts.append(o); return o

    def limb(self, p0, p1, r0, r1, mat, name="limb"):
        d = (Vector(p1) - Vector(p0)); L = d.length
        o = self.lathe(name, [(r0 * 0.85, 0), (r0, 0.06 * L), (r1, L * 0.94), (r1 * 0.85, L)], mat, 1, 1, 12)
        o.matrix_world = Matrix.Translation(Vector(p0)) @ Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
        return o

    def tube(self, pts, radii, mat, seg=14, name="tube", ink=True):
        """A smooth tube through points (parallel-transport frames): continuous sleeves instead of jointed limbs."""
        pts = [Vector(p) for p in pts]; n = len(pts); T = []
        for i in range(n): T.append((pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized())
        up = Vector((0, 0, 1)) if abs(T[0].z) < 0.9 else Vector((1, 0, 0))
        Nv = T[0].cross(up).normalized(); frames = []
        for i in range(n):
            if i: Nv = T[i - 1].rotation_difference(T[i]) @ Nv
            Bv = T[i].cross(Nv).normalized(); Nv = Bv.cross(T[i]).normalized(); frames.append((Nv.copy(), Bv))
        bm = bmesh.new(); rings = []
        for p, r, (nv, bv) in zip(pts, radii, frames):
            rings.append([bm.verts.new(p + r * (math.cos(t) * nv + math.sin(t) * bv)) for t in (2 * math.pi * j / seg for j in range(seg))])
        for ra, rb in zip(rings, rings[1:]):
            for j in range(seg): bm.faces.new((ra[j], ra[(j + 1) % seg], rb[(j + 1) % seg], rb[j]))
        bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        o = K.mesh_obj(name, bm, mat, smooth=True); o.modifiers.new("s", "SUBSURF").levels = 1
        if ink: K.outline(o, PW * self.k)
        self.parts.append(o); return o

    def ring(self, c, R_, r, mat, sy=0.8, seg=24, tseg=8, ink=True, axis=None):
        bm = bmesh.new(); rows = []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            rows.append([bm.verts.new((math.cos(a) * (R_ + r * math.cos(b)), math.sin(a) * (R_ + r * math.cos(b)) * sy, r * math.sin(b)))
                         for b in (2 * math.pi * j / tseg for j in range(tseg))])
        for i in range(seg):
            a, b = rows[i], rows[(i + 1) % seg]
            for j in range(tseg): bm.faces.new((a[j], b[j], b[(j + 1) % tseg], a[(j + 1) % tseg]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        o = K.mesh_obj("ring", bm, mat, smooth=True); o.location = c
        if axis is not None: o.rotation_mode = "QUATERNION"; o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(Vector(axis).normalized())
        if ink: K.outline(o, PW * self.k * 0.7)
        self.parts.append(o); return o

    def flat(self, pts, thick, mat, loc, rot=(0, 0, 0)):
        """A flat prism from an outline in the XZ plane (shields, heraldic charges)."""
        bm = bmesh.new(); front = [bm.verts.new((x, -thick / 2, z)) for x, z in pts]; back = [bm.verts.new((x, thick / 2, z)) for x, z in pts]
        bm.faces.new(front); bm.faces.new(list(reversed(back))); n = len(pts)
        for i in range(n): bm.faces.new((front[(i + 1) % n], front[i], back[i], back[(i + 1) % n]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        o = K.mesh_obj("flat", bm, mat); o.location = loc; o.rotation_euler = rot; K.outline(o, PW * self.k)
        self.parts.append(o); return o

def heater(w, h, n=8):
    side = [(w * (1 - (i / n) ** 2), -h * i / n) for i in range(n + 1)]
    return [(-w, 0.0)] + [(-x, z) for x, z in side[1:-1]] + [(0.0, -h)] + [(x, z) for x, z in reversed(side[1:-1])] + [(w, 0.0)]

# ---------------- roles, poses ----------------
ROLES = {
    "king":      dict(body="robe", hat="crown"),
    "soldier":   dict(body="mail", hat="helm"),
    "defender":  dict(body="gambeson", hat="helm_or_none"),
    "carpenter": dict(body="tunic", hat="work", apron=True, sleeves="rolled"),
    "labourer":  dict(body="tunic", hat="work"),
    "engineer":  dict(body="robe_long", hat="hood"),
}
POSES = {  # (left shoulder pitch, right shoulder pitch, elbow bend, spread) degrees
    "stand": (5, 5, 10, 8), "point": (5, 95, 5, 10), "raise": (5, 160, 10, 15), "pull": (70, 70, 40, 12),
    "carry": (55, 55, 80, 18), "hands_hips": (20, 20, 120, 40), "refuse": (5, 70, 100, 25), "wave_flag": (5, 170, 20, 10),
    "watch": (25, 25, 110, 15),
}

def face_spec(rr, role):
    old = role == "king" or rr.random() < 0.22
    sp = dict(
        hw=rr.uniform(0.86, 1.0), hh=rr.uniform(1.03, 1.16), jw=rr.uniform(0.82, 1.18),
        es=rr.uniform(0.036, 0.046), er=rr.uniform(0.019, 0.024), ez=rr.uniform(-0.004, 0.016), look=rr.uniform(-0.004, 0.004),
        lid=rr.choice((1.48, 1.3, 1.3, 1.15, 1.05)), droop=False,
        brow=rr.uniform(-0.2, 0.3), bt=rr.uniform(0.009, 0.016), bl=rr.uniform(0.85, 1.2),
        nose=rr.choice(("button", "long", "broad", "hook", "big")), ns=rr.uniform(0.85, 1.2),
        mw=rr.uniform(0.028, 0.046), mc=rr.uniform(-0.25, 0.25), ear=rr.uniform(0.85, 1.2),
        cheeks=rr.random() < 0.5, old=old, skin=rr.choice(SKIN),
        hair=rr.choice(GREY) if old else rr.choice(HAIR),
        style=rr.choice(("cap", "bob", "bob", "long", "curly", "short") + (("bald", "bald") if old else ())),
        fh=rr.choice(("none", "none", "stubble", "moustache", "beard", "goatee", "long", "forked")),
    )
    if role == "soldier": sp["brow"] = rr.uniform(0.1, 0.35); sp["mc"] = rr.uniform(0.05, 0.25)
    if role == "defender": sp["brow"] = rr.uniform(-0.3, 0.05); sp["lid"] = rr.choice((1.15, 1.05, 1.3))  # tired, worried
    if role == "king":  # Edward I in 1304: 65, tall, grey, and (like his father) a drooping left eyelid
        sp.update(hair=(0.72, 0.7, 0.66), style="bob", fh="forked", brow=0.28, mc=0.18, droop=True, nose="long", hw=0.9, hh=1.14, jw=0.95)
    if role == "engineer": sp.update(fh=rr.choice(("beard", "goatee", "moustache")))
    return sp

def build_face(f, hc, kk, sp, skin, hair, helmet=False):
    hw, hh, jw = sp["hw"], sp["hh"], sp["jw"]
    V = lambda x, y, z: hc + Vector((x * kk, y * kk, z * kk))
    f.ball(hc, 0.115 * kk, skin, (hw, 0.98, hh), hi=True)
    f.ball(V(0, -0.022, -0.058), 0.085 * kk, skin, (jw, 0.9, 0.72), hi=True)  # jaw and chin
    eyew, pup = K.paint("eyewhite", (0.9, 0.88, 0.84)), K.paint("pupil", (0.03, 0.03, 0.03))
    er, es, ez = sp["er"], sp["es"], sp["ez"]
    for sx in (-1, 1):
        e = V(sx * es, -0.1, ez)
        f.ball(e, er * kk, eyew, (1, 0.6, 0.85), ink=0.3)
        f.ball(e + Vector((sp["look"] * kk, -0.012 * kk, -0.001 * kk)), er * 0.55 * kk, pup, ink=0)
        lid = 0.75 if (sp["droop"] and sx == -1) else sp["lid"]
        f.ball(e + Vector((0, -0.002 * kk, er * kk * lid)), er * 1.15 * kk, skin, (1.05, 0.62, 0.85), ink=0)
        f.box(e + Vector((sx * 0.002 * kk, -0.01 * kk, (0.033 + 0.6 * er) * kk)), (0.045 * kk * sp["bl"], 0.012 * kk, sp["bt"] * kk), hair, (0, -sx * sp["brow"], 0), ink=0)
        f.ball(V(sx * 0.108 * hw, 0.0, -0.005), 0.026 * kk * sp["ear"], skin, (0.5, 1, 1.25))
        if sp["cheeks"]: f.ball(V(sx * 0.058, -0.088, -0.035), 0.03 * kk, P("cheek", tuple(min(1, c * m) for c, m in zip(sp["skin"], (1.12, 0.82, 0.8)))), (1, 0.6, 0.8), ink=0)
    n, ns = sp["nose"], sp["ns"] * kk; nb = V(0, -0.118, -0.018)
    if n == "button": f.ball(nb, 0.02 * ns, skin, (1, 0.9, 1))
    elif n == "long": f.ball(nb + Vector((0, 0, -0.008 * kk)), 0.021 * ns, skin, (0.8, 1.0, 1.65))
    elif n == "broad": f.ball(nb, 0.025 * ns, skin, (1.35, 0.9, 1.0))
    elif n == "big": f.ball(nb, 0.03 * ns, skin, (1, 1, 1.2))
    else: f.ball(nb, 0.02 * ns, skin, (0.8, 1.1, 1.5)); f.ball(nb + Vector((0, -0.01 * kk, 0.012 * kk)), 0.012 * ns, skin)
    if sp["old"]:
        for i in range(2): f.box(V(0, -0.106, 0.075 + 0.017 * i), (0.05 * kk, 0.004 * kk, 0.003 * kk), P("wrinkle", tuple(c * 0.6 for c in sp["skin"])), ink=0)
    fh = sp["fh"]; mouth_y = -0.106
    if fh == "stubble":
        f.ball(V(0, -0.022, -0.06), 0.087 * kk, P("stubble", tuple(a * 0.65 + b * 0.35 for a, b in zip(sp["skin"], sp["hair"]))), (jw * 1.01, 0.91, 0.73), hi=True, ink=0)
        mouth_y = -0.112
    if fh in ("beard", "long", "forked"):
        f.ball(V(0, -0.07, -0.07), 0.075 * kk, hair, (1.05 * jw, 0.75, 0.8)); mouth_y = -0.13
    if fh == "long": f.ball(V(0, -0.075, -0.11), 0.06 * kk, hair, (1.0, 0.7, 1.5))
    if fh == "forked":
        for sx in (-1, 1): f.ball(V(sx * 0.025, -0.085, -0.13), 0.032 * kk, hair, (1, 0.8, 1.5))
    if fh == "goatee": f.ball(V(0, -0.1, -0.1), 0.03 * kk, hair, (1, 0.8, 1.25))
    if fh in ("moustache", "beard", "long", "forked", "goatee"):
        for sx in (-1, 1): f.ball(V(sx * 0.02, -0.12, -0.046), 0.016 * kk, hair, (1.7, 0.7, 0.6), ink=0.6, rot=(0, sx * 0.4, 0))
    lips = P("mouth", (0.32, 0.12, 0.1))
    for sx in (-1, 1):
        f.box(V(sx * sp["mw"] / 4, mouth_y, -0.064), (sp["mw"] / 2 * kk, 0.01 * kk, 0.007 * kk), lips, (0, sx * sp["mc"], 0), ink=0)
    st = sp["style"]
    if helmet and st in ("cap", "curly"): st = "short"
    if st in ("cap", "bob", "long", "curly", "short"):
        f.ball(V(0, 0.015, 0.03), 0.12 * kk * (0.97 if st == "short" else 1), hair, (0.97 * hw, 0.99, 0.9))
    if st == "bob":
        f.ball(V(0, 0.03, -0.025), 0.122 * kk, hair, (1.04 * hw, 0.95, 0.9)); f.ring(V(0, 0.02, -0.065), 0.105 * kk * hw, 0.024 * kk, hair, 0.85)
    if st == "long": f.ball(V(0, 0.05, -0.06), 0.11 * kk, hair, (1, 0.8, 1.45))
    if st == "curly":
        for i in range(8):
            a = i * 2 * math.pi / 8; f.ball(V(math.cos(a) * 0.085, math.sin(a) * 0.07 + 0.02, 0.08 + 0.02 * math.sin(3 * a)), 0.04 * kk, hair, ink=0.6)
    if st == "bald": f.ring(V(0, 0.025, 0.005), 0.1 * kk * hw, 0.026 * kk, hair, 0.9)

ARMS = {}  # root name -> [(shoulder empty, elbow empty, side)] for figures built with animate_arms


def person2(loc, yaw=0.0, role="labourer", pose="stand", h=None, look=0.0, seed=None, dye=None, animate_arms=False):
    """One figure. yaw in degrees (0 = facing -Y). Returns the root empty. animate_arms: each arm hangs from a shoulder
    and an elbow empty so it can be keyed (see cross_arms)."""
    rr = random.Random(seed if seed is not None else R.random())
    h = h or (1.88 if role == "king" else 1.75); k = h / 1.75; rl = ROLES[role]; f = Fig(k, rr)
    sp = face_spec(rr, role); skin = P("skin", sp["skin"]); hair = P("hair", sp["hair"])
    body = rl["body"]; tcol = rr.choice(DYES)
    if dye: tcol = dye  # a named character keeps one costume across shots
    if body == "mail": tun = mail()
    elif body == "gambeson": tun = quilt(rr.choice(GAMB))
    elif body == "robe": tun = P("robe", (0.32, 0.02, 0.03))
    elif body == "robe_long": tun = P("robe", rr.choice(((0.14, 0.18, 0.36), (0.2, 0.14, 0.1), (0.28, 0.1, 0.12))))
    else: tun = P("tunic", tcol)
    sleeve = tun
    hose = mail() if (body == "mail" and rr.random() < 0.6) else P("hose", rr.choice(((0.2, 0.18, 0.16), (0.3, 0.24, 0.18), (0.18, 0.2, 0.25), (0.35, 0.3, 0.22), (0.25, 0.12, 0.08))))
    shoe = P("shoe", rr.choice(((0.12, 0.08, 0.05), (0.18, 0.11, 0.06), (0.08, 0.06, 0.05))))
    leather = P("leather", (0.2, 0.12, 0.06)); glove = P("glove", (0.22, 0.14, 0.08)) if body == "mail" else skin
    steel3 = metal("steel3", (0.5, 0.5, 0.52)); wood = P("wood_dark2", (0.16, 0.1, 0.06))
    # legs + boots
    bare = body == "tunic" and rr.random() < 0.3  # labourers with hose rolled to the knee
    for sx in (-1, 1):
        if bare:
            f.limb((sx * 0.1 * k, 0, 0.08 * k), (sx * 0.097 * k, 0, 0.46 * k), 0.06 * k, 0.07 * k, skin)
            f.limb((sx * 0.097 * k, 0, 0.44 * k), (sx * 0.095 * k, 0, 0.82 * k), 0.08 * k, 0.095 * k, hose)
        else:
            f.limb((sx * 0.1 * k, 0, 0.08 * k), (sx * 0.095 * k, 0, 0.82 * k), 0.07 * k, 0.095 * k, hose)
        f.ball((sx * 0.1 * k, -0.05 * k, 0.05 * k), 0.07 * k, shoe, (0.85, 1.55, 0.62))
        f.ball((sx * 0.1 * k, 0.0, 0.12 * k), 0.065 * k, shoe, (1, 1, 0.7))  # boot cuff
    # body garment
    long_robe = body in ("robe", "robe_long")
    hem = 0.12 if long_robe else rr.uniform(0.44, 0.55)
    f.lathe("tunic", [((0.25 if long_robe else 0.21) * k, hem * k), (0.23 * k, (hem + 0.12) * k), (0.19 * k, 0.95 * k), (0.185 * k, 1.05 * k),
                      (0.215 * k, 1.22 * k), (0.235 * k, 1.34 * k), (0.228 * k, 1.42 * k), (0.175 * k, 1.5 * k), (0.1 * k, 1.555 * k), (0.06 * k, 1.57 * k)], tun)
    trim = None
    if body == "tunic" and rr.random() < 0.6: trim = P("trim", rr.choice(DYES))
    if body == "robe": trim = metal("gold3", (0.85, 0.62, 0.2), 0.3)
    if body == "robe_long": trim = P("trim", (0.6, 0.52, 0.3))
    if trim is not None: f.ring((0, 0, (hem + 0.015) * k), (0.25 if long_robe else 0.21) * k, 0.016 * k, trim, 0.78)
    if body == "mail":  # surcoat: white with the red cross (English foot soldiers under Edward I)
        sc = P("surcoat", (0.72, 0.7, 0.64)); red = P("cross_red", (0.55, 0.05, 0.04))
        f.lathe("surcoat", [(0.235 * k, 0.5 * k), (0.215 * k, 0.62 * k), (0.2 * k, 0.9 * k), (0.185 * k, 1.05 * k), (0.205 * k, 1.38 * k), (0.12 * k, 1.42 * k)], sc, 1.02, 0.82)
        for yy in (-1, 1):
            f.box((0, yy * 0.162 * k, 1.17 * k), (0.055 * k, 0.03 * k, 0.36 * k), red, ink=0.6)
            f.box((0, yy * 0.165 * k, 1.24 * k), (0.3 * k, 0.03 * k, 0.055 * k), red, ink=0.6)
    if body == "gambeson" and rr.random() < 0.35:  # some of the garrison in surcoats with the saltire
        sc = P("surcoat", (0.12, 0.18, 0.42)); wh = P("saltire", (0.75, 0.74, 0.7))
        f.lathe("surcoat", [(0.235 * k, 0.55 * k), (0.215 * k, 0.65 * k), (0.2 * k, 0.9 * k), (0.185 * k, 1.05 * k), (0.205 * k, 1.38 * k), (0.12 * k, 1.42 * k)], sc, 1.02, 0.82)
        for a in (0.7, -0.7): f.box((0, -0.163 * k, 1.19 * k), (0.05 * k, 0.03 * k, 0.4 * k), wh, (0, a, 0), ink=0.6)
    if body == "robe":  # royal arms: three gold lions (stylised charges) + ermine-collared cloak
        gold = metal("gold3", (0.85, 0.62, 0.2), 0.3)
        lion = [(0.06, 0.0), (0.068, -0.012), (0.05, -0.02), (0.038, -0.022), (0.04, -0.042), (0.028, -0.042), (0.022, -0.025), (-0.03, -0.025),
                (-0.034, -0.042), (-0.046, -0.042), (-0.045, -0.02), (-0.058, -0.006), (-0.072, 0.014), (-0.06, 0.016), (-0.045, 0.0), (0.03, -0.004), (0.038, 0.012), (0.055, 0.012)]
        for i in range(3): f.flat([(x * k * 1.25, z * k * 1.25) for x, z in lion], 0.012 * k, gold, (0, -0.176 * k, (1.36 - i * 0.09) * k))  # three lions passant
        cl = f.lathe("cloak", [(0.28 * k, 0.1 * k), (0.26 * k, 0.8 * k), (0.23 * k, 1.3 * k), (0.15 * k, 1.5 * k)], P("cloak", (0.42, 0.03, 0.05)), 1.1, 0.9)
        cl.location.y = 0.075 * k  # hangs behind: the robe and the arms show at the front
        f.ring((0, 0, 1.49 * k), 0.17 * k, 0.04 * k, K.paint("ermine", (0.72, 0.7, 0.66), (0.5, 0.48, 0.45), 40), 0.8)
        dot = K.paint("ink_dot", (0.02, 0.02, 0.02))
        for i in range(10):
            a = i * 2 * math.pi / 10; f.ball((math.cos(a) * 0.17 * k, math.sin(a) * 0.17 * k * 0.8, 1.51 * k), 0.012 * k, dot, ink=0)
    if rl.get("apron"):
        f.lathe("apron", [(0.2 * k, 0.6 * k), (0.185 * k, 1.05 * k), (0.15 * k, 1.12 * k)], P("apron", rr.choice(((0.42, 0.3, 0.18), (0.6, 0.55, 0.44)))), 1.05, 0.83)
    # belt, pouch, kit
    f.ring((0, 0, 1.02 * k), 0.185 * k, 0.018 * k, leather, 0.8)
    f.ball((0.14 * k, -0.08 * k, 0.97 * k), 0.045 * k, leather, (1, 0.6, 1.1))
    if body == "mail":  # sword at the left hip
        f.rod((-0.2 * k, -0.02 * k, 1.0 * k), (-0.26 * k, 0.12 * k, 0.25 * k), 0.025 * k, P("scabbard", (0.1, 0.07, 0.05)))
        f.box((-0.2 * k, -0.02 * k, 1.03 * k), (0.03 * k, 0.16 * k, 0.025 * k), steel3, ink=0.6)
        f.ball((-0.19 * k, -0.04 * k, 1.12 * k), 0.025 * k, steel3)
    if body in ("mail", "gambeson") and rr.random() < 0.5:  # heater shield slung on the back
        eng = body == "mail"; shc = P("shield", (0.72, 0.7, 0.64) if eng else rr.choice(((0.12, 0.18, 0.42), (0.45, 0.4, 0.3), (0.5, 0.1, 0.06))))
        f.flat(heater(0.2 * k, 0.48 * k), 0.025 * k, shc, (0, 0.2 * k, 1.42 * k), (0.12, 0, 0))
        if eng:
            red = P("cross_red", (0.55, 0.05, 0.04))
            f.box((0, 0.222 * k, 1.2 * k), (0.045 * k, 0.03 * k, 0.4 * k), red, (0.12, 0, 0), ink=0.5)
            f.box((0, 0.226 * k, 1.3 * k), (0.36 * k, 0.03 * k, 0.045 * k), red, (0.12, 0, 0), ink=0.5)
    # head (a touch larger than life so faces read at Shorts size), on a pivot so it can turn
    kk = k * 1.14; hc = Vector((0, 0, 1.73 * k))
    f.ball(Vector((0, 0, 1.6 * k)), 0.05 * k, skin)  # neck
    n0 = len(f.parts)
    helm = None; hat = rl["hat"]
    if hat == "helm": helm = rr.choice(("kettle", "kettle", "cerv"))
    elif hat == "helm_or_none": helm = rr.choice(("kettle", "cerv", None, None, "coif_mail", "bandage"))
    elif hat == "work": helm = rr.choice((None, None, "straw", "hood", "coif", "felt")) if role == "labourer" else rr.choice((None, "coif", "felt", "coif"))
    elif hat == "hood": helm = "hood"
    elif hat == "crown": helm = "crown"
    covered = helm in ("kettle", "cerv", "coif_mail", "coif", "hood", "felt", "straw")
    build_face(f, hc, kk, sp, skin, hair, helmet=covered)
    steel = metal("steel2b", (0.3, 0.31, 0.33), 0.4)
    mail_coif = (body == "mail" and rr.random() < 0.7) or helm == "coif_mail"
    if mail_coif:  # mail hood: a shell behind the face + a cape over the shoulders
        f.ball(hc + Vector((0, 0.032 * kk, 0.018 * kk)), 0.124 * kk, mail(), (1.02 * sp["hw"] + 0.06, 1.0, 1.12), hi=True)
        f.lathe("aventail", [(0.07 * k, 1.66 * k), (0.12 * k, 1.58 * k), (0.25 * k, 1.44 * k), (0.27 * k, 1.38 * k)], mail(), 1.0, 0.85)
    if helm == "kettle":
        f.prim("hemi", hc + Vector((0, 0.008 * kk, 0.06 * kk)), (0.135 * kk, 0.135 * kk, 0.11 * kk), steel)
        f.prim("cyl", hc + Vector((0, 0.008 * kk, 0.06 * kk)), (0.205 * kk, 0.205 * kk, 0.012 * kk), steel, (rr.uniform(-0.08, 0.08), 0, 0))
    elif helm == "cerv":
        f.prim("hemi", hc + Vector((0, 0.01 * kk, 0.05 * kk)), (0.128 * kk, 0.128 * kk, 0.11 * kk), steel)
        f.ring(hc + Vector((0, 0.01 * kk, 0.05 * kk)), 0.126 * kk, 0.008 * kk, steel, 1.0)
    elif helm == "coif":
        f.ball(hc + Vector((0, 0.02 * kk, 0.04 * kk)), 0.125 * kk, P("linen", (0.86, 0.82, 0.72)), (1, 1, 0.92))
    elif helm == "felt":
        felt = P("felt", rr.choice(DYES))  # soft round cap with a rolled brim
        f.prim("hemi", hc + Vector((0, 0.012 * kk, 0.035 * kk)), (0.132 * kk, 0.132 * kk, 0.13 * kk), felt, (rr.uniform(-0.12, 0.05), rr.uniform(-0.1, 0.1), 0))
        f.ring(hc + Vector((0, 0.012 * kk, 0.04 * kk)), 0.13 * kk, 0.016 * kk, felt, 1.0)
    elif helm == "straw":
        straw = K.paint("straw", (0.62, 0.5, 0.25), (0.45, 0.35, 0.15), 60, 0.9)
        f.prim("cyl", hc + Vector((0, 0, 0.07 * kk)), (0.26 * kk, 0.26 * kk, 0.012 * kk), straw)
        f.prim("cone", hc + Vector((0, 0, 0.12 * kk)), (0.12 * kk, 0.12 * kk, 0.11 * kk), straw)
    elif helm == "hood":
        hood = P("hood", rr.choice(DYES))
        f.ball(hc + Vector((0, 0.06 * kk, 0.03 * kk)), 0.14 * kk, hood, (1, 1.05, 1.08), hi=True)
        f.lathe("hoodcape", [(0.08 * k, 1.64 * k), (0.16 * k, 1.56 * k), (0.27 * k, 1.42 * k), (0.28 * k, 1.34 * k)], hood, 1.0, 0.85)
        if rr.random() < 0.6: f.rod(hc + Vector((0, 0.17 * kk, 0.05 * kk)), hc + Vector((0, 0.32 * kk, -0.25 * kk)), 0.025 * kk, hood, "cone")  # liripipe tail
    elif helm == "bandage":
        f.ring(hc + Vector((0, 0.01 * kk, 0.065 * kk)), 0.113 * kk, 0.018 * kk, P("bandage", (0.78, 0.74, 0.66)), 0.95)
        f.ball(hc + Vector((0.07 * kk, -0.07 * kk, 0.07 * kk)), 0.02 * kk, P("blood", (0.35, 0.04, 0.03)), (1, 0.5, 0.8), ink=0)
    elif helm == "crown":
        gold = metal("gold3", (0.85, 0.62, 0.2), 0.3)
        f.prim("cyl", hc + Vector((0, 0, 0.1 * kk)), (0.112 * kk, 0.112 * kk, 0.06 * kk), gold)
        for i in range(8):
            a = i * math.pi / 4; f.prim("pyr", hc + Vector((math.cos(a) * 0.105 * kk, math.sin(a) * 0.105 * kk, 0.155 * kk)), (0.022 * kk, 0.022 * kk, 0.06 * kk), gold)
        for i in range(4):
            a = i * math.pi / 2 + 0.4; f.ball(hc + Vector((math.cos(a) * 0.112 * kk, math.sin(a) * 0.112 * kk * 0.98, 0.1 * kk)), 0.012 * kk, P("gem", (0.5, 0.03, 0.05)), ink=0)
    head = F.empty("head", hc)
    head.rotation_euler = (math.radians(rr.uniform(-6, 6)), math.radians(rr.uniform(-4, 4)), math.radians(look + rr.uniform(-14, 14)))
    inv = Matrix.Translation(hc).inverted()
    for o in f.parts[n0:]: o.parent = head; o.matrix_parent_inverse = inv
    # arms: shoulder -> elbow -> wrist, mitten hands with thumbs
    lp, rp, el, spread = POSES[pose]; arms_list = []
    rolled = rl.get("sleeves") == "rolled" or (body == "tunic" and rr.random() < 0.3)
    hands = []
    for sx, pitch in ((-1, lp), (1, rp)):
        shp = Vector((sx * 0.215 * k, 0, 1.41 * k)); a = math.radians(pitch); spr = math.radians(spread)
        up_ = Vector((sx * math.sin(spr) * 0.29 * k, -math.sin(a) * 0.29 * k, -math.cos(a) * 0.29 * k)); elb = shp + up_
        b = a + math.radians(el); fore = Vector((sx * math.sin(spr) * 0.05 * k, -math.sin(b) * 0.26 * k, -math.cos(b) * 0.26 * k)); wr = elb + fore
        arm_mat = sleeve
        upper = [shp - up_ * 0.12, shp + up_ * 0.15, shp + up_ * 0.55, shp + up_ * 0.86, elb]
        lower = [elb + fore * 0.14, elb + fore * 0.5, wr]
        n_arm = len(f.parts)
        if animate_arms:  # split at the elbow so the forearm can bend
            wide = 1.6 if long_robe else 1.0
            up_o = f.tube(upper + [elb + fore * 0.06], [0.074 * k, 0.074 * k, 0.068 * k, 0.062 * k, 0.06 * k, 0.059 * k], arm_mat, name="sleeve_up")
            lo_o = f.tube([elb - up_ * 0.06, elb] + lower, [0.059 * k, 0.058 * k, 0.057 * k, 0.054 * k * (1 + (wide - 1) * 0.4), 0.048 * k * wide], arm_mat, name="sleeve_lo")
            f.ball(elb, 0.06 * k, arm_mat)
        elif rolled:
            f.tube(upper + [elb + fore * 0.08], [0.074 * k, 0.074 * k, 0.068 * k, 0.062 * k, 0.06 * k, 0.058 * k], arm_mat, name="sleeve")
            f.tube([elb] + lower, [0.05 * k, 0.05 * k, 0.047 * k, 0.04 * k], skin, name="forearm")
            f.ring(elb + fore * 0.08, 0.058 * k, 0.018 * k, arm_mat, 1.0, axis=fore)
        else:
            wide = 1.6 if long_robe else 1.0
            f.tube(upper + lower, [0.074 * k, 0.074 * k, 0.068 * k, 0.062 * k, 0.06 * k, 0.057 * k, 0.054 * k * (1 + (wide - 1) * 0.4), 0.048 * k * wide], arm_mat, name="sleeve")
        d = fore.normalized(); q = Vector((0, 0, 1)).rotation_difference(d)
        hand = wr + d * 0.05 * k
        f.ball(hand, 0.052 * k, glove, (0.88, 0.55, 1.15), rot=q)
        f.ball(wr + d * 0.035 * k + Vector((-sx * 0.032 * k, -0.022 * k, 0)), 0.017 * k, glove, (1, 1, 1.7), rot=q)
        hands.append(hand)
        if animate_arms:
            es = F.empty("shoulder", shp); ee = F.empty("elbow", elb); ee.parent = es; ee.matrix_parent_inverse = Matrix.Translation(shp).inverted()
            for o in f.parts[n_arm:]:
                tgt = es if o is up_o else ee; o.parent = tgt; o.matrix_parent_inverse = Matrix.Translation(shp if tgt is es else elb).inverted()  # explicit: matrix_world is stale until a depsgraph update
            arms_list.append((es, ee, sx)); f.parts.append(es)
    rh = hands[1]
    # things in hand
    if pose == "wave_flag":
        f.rod((0.3 * k, -0.15 * k, 1.9 * k), (0.3 * k, -0.15 * k, 2.9 * k), 0.016 * k, wood)
        bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=16, y_segments=10, size=0.5)
        for v in bm.verts: v.co.z += 0.07 * math.sin(v.co.x * 9 + v.co.y * 2) * (v.co.x + 0.55)  # cloth ripple, more at the free end
        me = bpy.data.meshes.new("flag"); bm.to_mesh(me); bm.free(); fl = bpy.data.objects.new("flag", me); bpy.context.collection.objects.link(fl)
        fl.location = (0.75 * k, -0.15 * k, 2.55 * k); fl.rotation_euler = (math.radians(90), 0, 0); fl.scale = (0.9, 0.6, 1)
        me.materials.append(K.paint("white_flag", (0.8, 0.78, 0.72)))
        wv = fl.modifiers.new("w", "WAVE"); wv.height = 0.07; wv.width = 0.35; wv.speed = 0.06; wv.use_normal = True; wv.start_position_x = -0.45
        K.outline(fl, PW * k); f.parts.append(fl)
    elif pose in ("stand", "watch") and body in ("mail", "gambeson") and rr.random() < 0.55:  # spear
        f.rod((rh.x, rh.y, 0.05 * k), (rh.x, rh.y, 2.35 * k), 0.016 * k, wood)
        f.prim("cone", (rh.x, rh.y, 2.43 * k), (0.03 * k, 0.012 * k, 0.16 * k), steel3)
    elif pose in ("stand", "point") and role == "carpenter":  # mallet
        lw = P("wood_l", (0.45, 0.32, 0.18))
        f.rod(rh, rh + Vector((0, -0.05, -0.32)) * k, 0.014 * k, lw)
        f.prim("cyl", rh + Vector((0, -0.05, -0.34)) * k, (0.05 * k, 0.05 * k, 0.14 * k), lw, (0, math.radians(90), 0))
    elif role == "engineer":  # a rolled drawing in the left hand
        f.prim("cyl", hands[0], (0.025 * k, 0.025 * k, 0.32 * k), P("parch", (0.8, 0.72, 0.52)), (math.radians(70), 0, 0))
    # parent everything to one root and place it
    root = F.empty("p2", (0, 0, 0))
    for o in f.parts:
        if o.parent is None: o.parent = root
    head.parent = root
    root.location = loc; root.rotation_euler.z = math.radians(yaw)
    if animate_arms: ARMS[root.name] = arms_list
    check_figure(root, h + 1.3, f"{role} {root.name}")   # every figure, every time: nothing may float off the body
    return root


def cross_arms(root, f0, f1, ease=True):
    """Key a figure built with animate_arms from arms down to arms folded across the chest between frames f0 and f1.
    Upper arms come forward and in; forearms bend up and swing across (right arm over left)."""
    for es, ee, sx in ARMS[root.name]:
        es.rotation_euler = (0, 0, 0); es.keyframe_insert("rotation_euler", frame=f0)
        ee.rotation_euler = (0, 0, 0); ee.keyframe_insert("rotation_euler", frame=f0)
        es.rotation_euler = (math.radians(-22), math.radians(sx * 6), math.radians(-sx * 12)); es.keyframe_insert("rotation_euler", frame=f1)
        ee.rotation_euler = (math.radians(-98 if sx > 0 else -88), 0, math.radians(-sx * 68)); ee.keyframe_insert("rotation_euler", frame=f1)
        for o in (es, ee):
            ad = o.animation_data
            for fc in (K._fcurves(o) if hasattr(K, "_fcurves") else []):
                for kp in fc.keyframe_points: kp.interpolation = "BEZIER"
    sc = bpy.context.scene; fc0 = sc.frame_current; sc.frame_set(f1); check_figure(root, 3.2, "crossed arms"); sc.frame_set(fc0)



def accept_terms(root, f0, f1, f2):
    """From arms folded (already keyed) to accepting: the arms unfold (f0-f1), then the right hand opens forward and
    a little out, palm up, as if granting the request (f1-f2). The left arm settles at his side."""
    for es, ee, sx in ARMS[root.name]:
        es.keyframe_insert("rotation_euler", frame=f0); ee.keyframe_insert("rotation_euler", frame=f0)
        es.rotation_euler = (math.radians(-8), 0, 0); es.keyframe_insert("rotation_euler", frame=f1)
        ee.rotation_euler = (math.radians(-20), 0, 0); ee.keyframe_insert("rotation_euler", frame=f1)
        es.rotation_euler = (math.radians(-28), 0, math.radians(sx * 32)); ee.rotation_euler = (math.radians(-30), 0, 0)   # both hands open, out to the sides: "very well"
        es.keyframe_insert("rotation_euler", frame=f2); ee.keyframe_insert("rotation_euler", frame=f2)
    sc = bpy.context.scene; fc0 = sc.frame_current
    for f in (f1, f2): sc.frame_set(f); check_figure(root, 3.2, "accepting")
    sc.frame_set(fc0)


def check_figure(root, h=1.9, what="figure"):
    """Every visible part of a figure must stay on the figure: within 1.3 m of its root sideways and between the
    ground and just above its head. Raises AssertionError (stops the render) if any part floats away."""
    bpy.context.view_layer.update(); r = root.matrix_world.translation; bad = []
    for o in root.children_recursive:
        if o.type != "MESH" or o.hide_render: continue
        c = o.matrix_world @ (sum((Vector(v) for v in o.bound_box), Vector()) / 8)
        if (c.to_2d() - r.to_2d()).length > 1.3 or not (r.z - 0.3 < c.z < r.z + h + 0.7): bad.append((o.name, tuple(round(x, 2) for x in c)))
    assert not bad, f"{what}: parts off the body {bad[:4]}"
