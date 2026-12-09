# Lodestone world kit v1 (DRAFT, 2026-12-09). Stylised, low-poly, instanced, ink-outlined.
# Built to render fast in EEVEE: no hair grass, no image textures except the machine wood,
# lots of linked-duplicate instances. Import after style/frames.py (uses its helpers + palette).
import bpy, bmesh, math, random
from mathutils import Vector, noise
import frames as F

R = random.Random(4)
OUTLINE = {"on": True, "w": 0.035}

# ---------------- materials ----------------
_mcache = {}
def paint(name, c1, c2=None, scale=3.0, rough=0.85, emit=0.0):
    """Painted look: two close tones broken up by noise, matte. No image textures."""
    name = f"{name}_{c1}"  # cache per colour, not just per name
    if name in _mcache: return _mcache[name]
    m = bpy.data.materials.new(name); m.use_nodes = True; N = m.node_tree.nodes; L = m.node_tree.links
    b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = rough
    if "Specular IOR Level" in b.inputs: b.inputs["Specular IOR Level"].default_value = 0.2
    c2 = c2 or tuple(min(1, x * 0.78) for x in c1)
    tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = 3
    ramp = N.new("ShaderNodeValToRGB"); ramp.color_ramp.elements[0].color = (*c2, 1); ramp.color_ramp.elements[1].color = (*c1, 1)
    ramp.color_ramp.elements[0].position = 0.35; ramp.color_ramp.elements[1].position = 0.65
    L.new(tc.outputs["Object"], nz.inputs["Vector"]); L.new(nz.outputs["Fac"], ramp.inputs["Fac"]); L.new(ramp.outputs["Color"], b.inputs["Base Color"])
    if emit:
        b.inputs["Emission Color"].default_value = (*c1, 1); b.inputs["Emission Strength"].default_value = emit
    _mcache[name] = m; return m

def ink_mat():
    if "ink_line" in _mcache: return _mcache["ink_line"]
    m = bpy.data.materials.new("ink_line"); m.use_nodes = True; N = m.node_tree.nodes
    for n in list(N): N.remove(n)
    out = N.new("ShaderNodeOutputMaterial"); em = N.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.035, 0.025, 0.02, 1); em.inputs["Strength"].default_value = 1.0
    m.node_tree.links.new(em.outputs[0], out.inputs[0])
    m.use_backface_culling = True
    if hasattr(m, "use_backface_culling_shadow"): m.use_backface_culling_shadow = True
    _mcache["ink_line"] = m; return m

def outline(o, w=None):
    """Inverted-hull ink line: the signature 'illustrated book come alive' edge. Nearly free to render."""
    if not OUTLINE["on"] or o.type != "MESH": return o
    w = w or OUTLINE["w"]
    o.data.materials.append(ink_mat())
    s = o.modifiers.new("ink", "SOLIDIFY"); s.thickness = w; s.use_flip_normals = True; s.use_rim = False
    s.offset = 1.0; s.material_offset = len(o.data.materials) - 1
    return o

def mesh_obj(name, bm, mat, smooth=False):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    me.materials.append(mat if not isinstance(mat, str) else F.M[mat])
    if smooth: me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    return o

def inst(proto, loc, rot_z=0.0, scale=1.0, tilt=0.0):
    """Linked duplicate: shares mesh data, so 500 trees cost about as much memory as 1."""
    o = proto.copy(); bpy.context.collection.objects.link(o)
    o.location = loc; o.rotation_euler = (R.uniform(-tilt, tilt), R.uniform(-tilt, tilt), rot_z); o.scale = (scale,) * 3
    o.hide_render = False; o.hide_viewport = False
    return o

# ---------------- terrain with a real crag-and-tail ----------------
TER = {}
def height(x, y):
    """Rolling ground + Stirling-style crag (cliff at one end, town 'tail' sloping away) + river channel."""
    h = 3.0 + 2.5 * noise.noise(Vector((x / 90, y / 90, 0.3))) + 0.8 * noise.noise(Vector((x / 25, y / 25, 1.7)))
    cx, cy, a = TER.get("crag", (-150, 60, math.radians(30)))
    u = (x - cx) * math.cos(a) + (y - cy) * math.sin(a); v = -(x - cx) * math.sin(a) + (y - cy) * math.cos(a)
    if u > -42:
        rise = min(1.0, (u + 42) / 9.0); rise = rise * rise * (3 - 2 * rise)
        fall = max(0.0, 1 - max(0.0, u + 20) / 230)
        width = 34 + 0.12 * max(0, u)
        h += 32 * rise * fall * math.exp(-(v / width) ** 4) + 3 * noise.noise(Vector((u / 12, v / 12, 5)))
    # river Forth: a meander well behind the camp
    ry = 150 + 40 * math.sin(x / 70) + 18 * math.sin(x / 23)
    d = abs(y - ry)
    if d < 16: h -= 6.5 * (1 - (d / 16) ** 2)
    return h

def terrain2(size=900, res=220):
    bm = bmesh.new(); step = size / res; verts = {}
    for i in range(res + 1):
        for j in range(res + 1):
            x = -size / 2 + i * step; y = -size / 2 + j * step + 150
            verts[i, j] = bm.verts.new((x, y, height(x, y)))
    for i in range(res):
        for j in range(res):
            bm.faces.new((verts[i, j], verts[i + 1, j], verts[i + 1, j + 1], verts[i, j + 1]))
    g = mesh_obj("terrain", bm, ground_mat(), smooth=True)
    bpy.ops.mesh.primitive_plane_add(size=size * 1.2, location=(0, 150, -0.4)); w = bpy.context.active_object
    w.data.materials.append(water_mat())
    return g

def ground_mat():
    """Photo grass texture (CC0) for close-up detail x painted large-scale colour variation, rock on steep faces."""
    m = bpy.data.materials.new("ground2"); m.use_nodes = True; N = m.node_tree.nodes; L = m.node_tree.links
    b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.95
    if "Specular IOR Level" in b.inputs: b.inputs["Specular IOR Level"].default_value = 0.08
    tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (0.18,) * 3
    L.new(tc.outputs["Object"], mp.inputs[0])
    def img(tid, kind, nc=False):
        t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(f"{F.ASSETS}/{tid}/{tid}_{kind}_2k.jpg", check_existing=True)
        if nc: t.image.colorspace_settings.name = "Non-Color"
        t.projection = "BOX"; t.projection_blend = 0.3; L.new(mp.outputs[0], t.inputs[0]); return t
    gd, rd = img("grass_ground", "diff"), img("rock_wall_08", "diff")
    gn = img("grass_ground", "nor_gl", True)
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.015; nz.inputs["Detail"].default_value = 3
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    ramp = N.new("ShaderNodeValToRGB"); ramp.color_ramp.elements[0].color = (0.55, 0.75, 0.42, 1); ramp.color_ramp.elements[1].color = (1.05, 0.95, 0.62, 1)
    L.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    tint = N.new("ShaderNodeMix"); tint.data_type = "RGBA"; tint.blend_type = "MULTIPLY"; tint.inputs["Factor"].default_value = 1
    L.new(gd.outputs["Color"], tint.inputs[6]); L.new(ramp.outputs["Color"], tint.inputs[7])
    n2 = N.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 0.09; n2.inputs["Detail"].default_value = 5
    L.new(tc.outputs["Object"], n2.inputs["Vector"])
    r2 = N.new("ShaderNodeValToRGB"); r2.color_ramp.elements[0].position = 0.62; r2.color_ramp.elements[1].position = 0.7
    L.new(n2.outputs["Fac"], r2.inputs["Fac"])
    heather = N.new("ShaderNodeMix"); heather.data_type = "RGBA"; heather.blend_type = "MULTIPLY"
    heather.inputs[7].default_value = (0.62, 0.38, 0.5, 1); L.new(r2.outputs["Color"], heather.inputs["Factor"]); L.new(tint.outputs[2], heather.inputs[6])
    geo = N.new("ShaderNodeNewGeometry"); sep = N.new("ShaderNodeSeparateXYZ"); L.new(geo.outputs["Normal"], sep.inputs[0])
    r3 = N.new("ShaderNodeValToRGB"); r3.color_ramp.elements[0].position = 0.7; r3.color_ramp.elements[1].position = 0.8
    r3.color_ramp.elements[0].color = (1, 1, 1, 1); r3.color_ramp.elements[1].color = (0, 0, 0, 1)
    L.new(sep.outputs["Z"], r3.inputs["Fac"])
    rock = N.new("ShaderNodeMix"); rock.data_type = "RGBA"; L.new(r3.outputs["Color"], rock.inputs["Factor"])
    L.new(heather.outputs[2], rock.inputs[6]); L.new(rd.outputs["Color"], rock.inputs[7]); L.new(rock.outputs[2], b.inputs["Base Color"])
    nm = N.new("ShaderNodeNormalMap"); L.new(gn.outputs["Color"], nm.inputs["Color"]); L.new(nm.outputs[0], b.inputs["Normal"])
    return m

_grass = {}
def grass_patch(center, radius=25, count=3000):
    """Instanced grass tufts (hand-built blades) only near the camera; the ground texture does the rest."""
    if "proto" not in _grass:
        bm = bmesh.new(); rr = random.Random(3)
        for b in range(14):
            a = rr.uniform(0, 6.28); lean = rr.uniform(0.05, 0.25); hgt = rr.uniform(0.12, 0.3); w = 0.018
            bx, by = rr.uniform(-0.08, 0.08), rr.uniform(-0.08, 0.08)
            v0 = bm.verts.new((bx - w * math.sin(a), by + w * math.cos(a), 0)); v1 = bm.verts.new((bx + w * math.sin(a), by - w * math.cos(a), 0))
            v2 = bm.verts.new((bx + math.cos(a) * lean, by + math.sin(a) * lean, hgt)); bm.faces.new((v0, v1, v2))
        o = mesh_obj("tuft", bm, paint("blades", (0.27, 0.32, 0.1), (0.14, 0.2, 0.06), 0.3)); o.hide_render = True; o.hide_viewport = True
        _grass["proto"] = o
    pr = _grass["proto"]; out = []
    for i in range(count):
        r = radius * math.sqrt(R.random()); a = R.uniform(0, 6.28)
        x, y = center[0] + r * math.cos(a), center[1] + r * math.sin(a)
        out.append(inst(pr, (x, y, height(x, y) - 0.03), R.uniform(0, 6.28), R.uniform(0.7, 1.5), 0.15))
    return out

def cinematic_light(sun_az=160, elev=13, fog=0.0008):
    """Low sun, dim sky fill, and a thin world fog: gives aerial depth and light shafts in EEVEE."""
    F.world("sky", 0.32, 200); F.sun(elev, sun_az, 7.5, (1.0, 0.68, 0.4), 1.2)
    # fog lives in a big box, not the world: an EEVEE world volume would swallow the sky
    m = bpy.data.materials.new("aerial"); m.use_nodes = True; N = m.node_tree.nodes; L = m.node_tree.links
    for n in list(N): N.remove(n)
    out = N.new("ShaderNodeOutputMaterial"); vol = N.new("ShaderNodeVolumePrincipled")
    vol.inputs["Density"].default_value = fog; vol.inputs["Color"].default_value = (0.95, 0.86, 0.76, 1)
    vol.inputs["Anisotropy"].default_value = 0.55; L.new(vol.outputs[0], out.inputs["Volume"])
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 120, 60)); box = bpy.context.active_object
    box.scale = (1400, 1400, 160); box.data.materials.append(m); box.name = "aerial_fog"
    e = F.sc.eevee
    for k, v in (("use_volumetric_shadows", True), ("volumetric_tile_size", "8"), ("volumetric_end", 700.0),
                 ("volumetric_samples", 48)):
        if hasattr(e, k): setattr(e, k, v)
    F.sc["haze"] = (0, 0, 0, 0)

def water_mat():
    m = bpy.data.materials.new("water2"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.05, 0.12, 0.16, 1); b.inputs["Roughness"].default_value = 0.08
    return m

# ---------------- vegetation ----------------
def _cone(r1, r2, d, z, v=7, mat=None):
    bpy.ops.mesh.primitive_cone_add(vertices=v, radius1=r1, radius2=r2, depth=d, location=(0, 0, z))
    o = bpy.context.active_object; o.data.materials.append(mat); return o

def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]; bpy.ops.object.join(); o = bpy.context.active_object; o.name = name
    return o

def protos():
    """Build each prop once (hidden); the scene uses linked duplicates."""
    P = {}
    bark = paint("bark", (0.24, 0.16, 0.1));
    for k, (c1, c2) in enumerate([((0.08, 0.2, 0.1), (0.05, 0.13, 0.07)), ((0.11, 0.24, 0.1), (0.06, 0.15, 0.07))]):
        nd = paint(f"needles{k}", c1, c2, 1.5)
        parts = [_cone(0.25, 0.18, 2.0, 1.0, 6, bark)]
        for i, (r, z) in enumerate([(2.4, 3.2), (1.9, 4.8), (1.35, 6.2), (0.8, 7.4)]):
            parts.append(_cone(r, 0.1, 2.6 - i * 0.3, z, 8, nd))
        P[f"pine{k}"] = join(parts, f"pine{k}")
    tx = bpy.data.textures.new("bushn", "CLOUDS"); tx.noise_scale = 0.35
    for k, c in enumerate([(0.06, 0.1, 0.03), (0.09, 0.12, 0.035), (0.12, 0.11, 0.035)]):
        lf = paint(f"leaf{k}", c, None, 1.2)
        parts = [_cone(0.35, 0.22, 3.0, 1.5, 6, bark)]
        for i in range(7):  # soft, lumpy canopy (smooth + displaced, not faceted)
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=R.uniform(1.3, 2.0),
                                                  location=(R.uniform(-1.3, 1.3), R.uniform(-1.3, 1.3), R.uniform(3.6, 5.4)))
            s = bpy.context.active_object; s.data.materials.append(lf); parts.append(s)
            d = s.modifiers.new("d", "DISPLACE"); d.texture = tx; d.strength = 0.6
            s.data.polygons.foreach_set("use_smooth", [True] * len(s.data.polygons))
            bpy.context.view_layer.objects.active = s; bpy.ops.object.modifier_apply(modifier="d")
        P[f"oak{k}"] = join(parts, f"oak{k}")
    for k, c in enumerate([(0.06, 0.09, 0.03), (0.1, 0.065, 0.06)]):  # gorse bush, heather mound
        lf = paint(f"bush{k}", c, None, 4)
        parts = []
        for i in range(4):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=R.uniform(0.45, 0.85), location=(R.uniform(-0.6, 0.6), R.uniform(-0.6, 0.6), 0.3))
            s = bpy.context.active_object; s.scale.z = 0.65; s.data.materials.append(lf)
            d = s.modifiers.new("d", "DISPLACE"); d.texture = tx; d.strength = 0.35
            s.data.polygons.foreach_set("use_smooth", [True] * len(s.data.polygons)); parts.append(s)
        for q in parts: bpy.context.view_layer.objects.active = q; bpy.ops.object.modifier_apply(modifier="d")
        P[f"bush{k}"] = join(parts, f"bush{k}")
    for o in P.values():
        outline(o, 0.05); o.hide_render = True; o.hide_viewport = True
    return P

def scatter(P, keys, n, area, avoid=(), scale=(0.8, 1.3), min_h=-0.2, max_h=40, cluster=None):
    """Scatter instances on the terrain, optionally clumped into woods; keep out of 'avoid' circles."""
    out = []; tries = 0
    while len(out) < n and tries < n * 30:
        tries += 1
        if cluster:
            c = R.choice(cluster); x = c[0] + R.gauss(0, c[2]); y = c[1] + R.gauss(0, c[2])
        else:
            x = R.uniform(area[0], area[1]); y = R.uniform(area[2], area[3])
        if any((x - a) ** 2 + (y - b) ** 2 < r * r for a, b, r in avoid): continue
        h = height(x, y)
        if not (min_h < h < max_h): continue
        out.append(inst(P[R.choice(keys)], (x, y, h - 0.15), R.uniform(0, 6.28), R.uniform(*scale), 0.06))
    return out

# ---------------- buildings ----------------
def house(loc, yaw=0, w=4.5, d=7, h=2.6, wall=(0.42, 0.36, 0.27), roof=(0.3, 0.22, 0.11)):
    s0 = F.before()
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, h / 2)); b = bpy.context.active_object; b.scale = (w, d, h)
    bpy.ops.object.transform_apply(scale=True); b.data.materials.append(paint("daub", wall, None, 0.8))
    bm = bmesh.new()  # thatched roof prism with deep eaves
    e = 0.45; rz = h + w * 0.55
    vs = [bm.verts.new(p) for p in [(-w / 2 - e, -d / 2 - e, h - 0.3), (w / 2 + e, -d / 2 - e, h - 0.3), (0, -d / 2 - e, rz),
                                    (-w / 2 - e, d / 2 + e, h - 0.3), (w / 2 + e, d / 2 + e, h - 0.3), (0, d / 2 + e, rz)]]
    for f in [(0, 1, 2), (3, 5, 4), (0, 2, 5, 3), (1, 4, 5, 2), (0, 3, 4, 1)]: bm.faces.new([vs[i] for i in f])
    rf = mesh_obj("roof", bm, paint("thatch", roof, None, 6))
    rf.modifiers.new("t", "SOLIDIFY").thickness = 0.25
    bpy.ops.mesh.primitive_cube_add(size=1, location=(w / 2 + 0.01, 0.8, 0.9)); dr = bpy.context.active_object
    dr.scale = (0.05, 1.0, 1.8); dr.data.materials.append(paint("door", (0.2, 0.13, 0.08)))
    parts = F.since(s0)
    for p in parts: outline(p)
    root = F.empty("house", (0, 0, 0)); F.parent(parts, root)
    root.location = loc; root.rotation_euler.z = yaw; return root

def pavilion(loc, r=2.6, h=2.4, c1=(0.6, 0.55, 0.44), c2=(0.6, 0.08, 0.06), pennant=(0.75, 0.55, 0.15)):
    """Striped round campaign tent with a scalloped valance and pennant: reads 'royal army' instantly."""
    s0 = F.before()
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=r, depth=h, location=(0, 0, h / 2)); wall = bpy.context.active_object
    m1, m2 = paint("canvas_a", c1, None, 1), paint("canvas_b", c2, None, 1)
    wall.data.materials.append(m1); wall.data.materials.append(m2)
    for i, p in enumerate(wall.data.polygons):
        if len(p.vertices) == 4: p.material_index = (i // 2) % 2
    bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=r * 1.12, depth=h * 0.9, location=(0, 0, h + h * 0.45))
    top = bpy.context.active_object; top.data.materials.append(m2)
    for i in range(16):
        a = (i + 0.5) / 16 * 6.283
        bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=4, radius=0.32, location=(math.cos(a) * r * 1.1, math.sin(a) * r * 1.1, h - 0.05))
        sc = bpy.context.active_object; sc.scale = (0.22, 1.05, 0.75); sc.rotation_euler.z = a; sc.data.materials.append(m1 if i % 2 else m2)  # flat dagged valance
    F.cyl((0, 0, h * 1.9 + 0.6), 0.04, 1.4, "wood_dark")
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0.45, 0, h * 1.9 + 1.1), rotation=(math.radians(90), 0, 0)); pn = bpy.context.active_object
    pn.scale = (0.9, 0.3, 1); pn.data.materials.append(paint("pennant", pennant)); pn.modifiers.new("w", "WAVE").height = 0.06
    parts = F.since(s0)
    for p in parts:
        if p.type == "MESH" and p is not pn: outline(p, 0.03)
    root = F.empty("pav", (0, 0, 0)); F.parent(parts, root); root.location = loc; return root

def wagon(loc, yaw=0, load="timber"):
    s0 = F.before(); wd = paint("cartwood", (0.45, 0.32, 0.2), None, 4)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 1.0)); bed = bpy.context.active_object
    bed.scale = (3.4, 1.5, 0.25); bed.data.materials.append(wd)
    for sy in (-0.72, 0.72):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, sy, 1.35)); sd = bpy.context.active_object; sd.scale = (3.4, 0.08, 0.5); sd.data.materials.append(wd)
        for sx in (-1.1, 1.1):  # spoked wheels
            bpy.ops.mesh.primitive_torus_add(major_radius=0.62, minor_radius=0.07, major_segments=16, minor_segments=6,
                                             location=(sx, sy * 1.18, 0.65), rotation=(math.radians(90), 0, 0))
            bpy.context.active_object.data.materials.append(wd)
            for k in range(6):
                a = k * math.pi / 6
                F.beam((sx + math.cos(a) * 0.6, sy * 1.18, 0.65 + math.sin(a) * 0.6), (sx - math.cos(a) * 0.6, sy * 1.18, 0.65 - math.sin(a) * 0.6), 0.05, 0.05, "wood_dark")
    for sy in (-0.45, 0.45): F.beam((1.7, sy, 1.0), (3.6, sy * 0.5, 0.8), 0.08, 0.08, "wood_dark")
    if load == "timber":
        for i in range(6): F.beam((-1.8, -0.5 + (i % 3) * 0.5, 1.35 + (i // 3) * 0.4), (2.2, -0.5 + (i % 3) * 0.5, 1.35 + (i // 3) * 0.4), 0.38, 0.38, "wood")
    elif load == "stone":
        for i in range(5): F.rock((R.uniform(-1.2, 1.2), R.uniform(-0.4, 0.4), 1.5), 0.42, "stone_lt")
    parts = F.since(s0)
    for p in parts: outline(p, 0.025)
    root = F.empty("wagon", (0, 0, 0)); F.parent(parts, root); root.location = loc; root.rotation_euler.z = yaw; return root

def timber_stack(loc, yaw=0, n=12):
    s0 = F.before()
    for i in range(n):
        lay = i // 4; k = i % 4
        F.beam((-3, -1.2 + k * 0.62 + (lay % 2) * 0.3, 0.3 + lay * 0.5), (3, -1.2 + k * 0.62 + (lay % 2) * 0.3, 0.3 + lay * 0.5), 0.45, 0.45, "wood")
    parts = F.since(s0)
    for p in parts: outline(p, 0.03)
    root = F.empty("timber", (0, 0, 0)); F.parent(parts, root); root.location = loc; root.rotation_euler.z = yaw; return root

def castle_stone():
    """Real stone texture, warmed and darkened (paint() colours are linear: 0.6 reads near-white)."""
    if "cstone" not in F.M or not F.M["cstone"].name.startswith("cstone_tex"):
        F.M["cstone"] = F.pbr("cstone_tex", "castle_wall_slates", 0.3, (0.72, 0.6, 0.48), spec=0.15)
    return F.M["cstone"]

def stirling(cx=-150, cy=60, a=math.radians(30)):
    """Castle on the crag top: curtain wall, gatehouse facing the tail, keep, great hall, chapel."""
    s0 = F.before(); stone = castle_stone(); roofm = paint("slate", (0.2, 0.22, 0.26)); F.M["slate"] = roofm
    def P(u, v): return (cx + u * math.cos(a) - v * math.sin(a), cy + u * math.sin(a) + v * math.cos(a))
    def top(u, v): x, y = P(u, v); return height(x, y)
    ring = [(-34, -22), (-34, 22), (8, 26), (22, 14), (22, -14), (8, -26)]
    for (u0, v0), (u1, v1) in zip(ring, ring[1:] + ring[:1]):
        n = max(1, int(math.hypot(u1 - u0, v1 - v0) / 6))
        for i in range(n):
            t0, t1 = i / n, (i + 1) / n
            p0 = P(u0 + (u1 - u0) * t0, v0 + (v1 - v0) * t0); p1 = P(u0 + (u1 - u0) * t1, v0 + (v1 - v0) * t1)
            z = min(top(*((u0 + (u1 - u0) * t0), (v0 + (v1 - v0) * t0))), top(u0 + (u1 - u0) * t1, v0 + (v1 - v0) * t1)) - 2
            F.beam((p0[0], p0[1], z), (p1[0], p1[1], z), 1.8, 1.0, "cstone").scale = (1, 1, 1)
            mid = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
            wall = F.box((mid[0], mid[1], z + 4.5), (math.hypot(p1[0] - p0[0], p1[1] - p0[1]) + 0.4, 1.8, 9), "cstone", 0.05)
            wall.rotation_euler.z = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
            for k in (-1, 1):
                mer = F.box((mid[0] + k * 1.5 * math.cos(wall.rotation_euler.z), mid[1] + k * 1.5 * math.sin(wall.rotation_euler.z), z + 9.6), (1.2, 2.0, 1.2), "cstone", 0.02)
                mer.rotation_euler.z = wall.rotation_euler.z
        x, y = P(u0, v0); z = top(u0, v0) - 2
        F.cyl((x, y, z + 6), 3.2, 14, "cstone", v=20)
        bpy.ops.mesh.primitive_cone_add(vertices=20, radius1=3.7, depth=5, location=(x, y, z + 15.5)); bpy.context.active_object.data.materials.append(roofm)
    for v in (-6, 6):  # gatehouse: twin drum towers on the tail side
        x, y = P(22, v); z = top(22, v) - 2; F.cyl((x, y, z + 7.5), 3.8, 17, "cstone", v=20)
        bpy.ops.mesh.primitive_cone_add(vertices=20, radius1=4.3, depth=6, location=(x, y, z + 19)); bpy.context.active_object.data.materials.append(roofm)
    x, y = P(-16, -4); z = top(-16, -4); keep = F.box((x, y, z + 9), (12, 12, 18), "cstone", 0.05); keep.rotation_euler.z = a
    for i in range(4):
        cxk, cyk = x + 6.6 * math.cos(a + i * math.pi / 2 + 0.78) * 1.41 / 1.41, y + 6.6 * math.sin(a + i * math.pi / 2 + 0.78)
        F.cyl((x + 8.2 * math.cos(a + i * math.pi / 2 + math.pi / 4), y + 8.2 * math.sin(a + i * math.pi / 2 + math.pi / 4), z + 10), 1.4, 20, "cstone", v=12)
    x, y = P(0, 12); z = top(0, 12); hall = house((x, y, z), a, 10, 22, 8, (0.8, 0.66, 0.42), (0.2, 0.22, 0.26))
    parts = F.since(s0)
    for p in parts: outline(p, 0.06)
    return P

def town(Pf, n=28):
    """Houses climbing the crag's tail toward the gate, along one street (Stirling's real layout)."""
    out = []
    for i in range(n):
        u = 40 + i * 6.5 + R.uniform(-1, 1); side = 1 if i % 2 else -1; v = side * R.uniform(8, 12)
        x, y = Pf(u, v); out.append(house((x, y, height(x, y) - 0.2), math.radians(30) + (0 if side > 0 else math.pi),
                                         R.uniform(4, 5.5), R.uniform(6, 9), R.uniform(2.4, 3.4),
                                         R.choice([(0.78, 0.7, 0.56), (0.72, 0.64, 0.5), (0.84, 0.78, 0.66)])))
    return out

def birds(n=9, center=(-60, 60, 45)):
    for i in range(n):
        bm = bmesh.new()
        vs = [bm.verts.new(p) for p in [(-0.9, 0.2, 0.15), (0, 0, 0), (0.9, 0.2, 0.15), (0, -0.25, 0.02)]]
        bm.faces.new([vs[0], vs[1], vs[3]]); bm.faces.new([vs[1], vs[2], vs[3]])
        o = mesh_obj("bird", bm, paint("birdink", (0.04, 0.03, 0.03)))
        o.location = (center[0] + R.uniform(-30, 30), center[1] + R.uniform(-20, 20), center[2] + R.uniform(-8, 8))
        o.rotation_euler.z = R.uniform(-0.4, 0.4); o.scale = (1.4,) * 3

def smoke(loc, h=16):
    """Camp-fire smoke: a leaning column of low-density volume with noise. Cheap in EEVEE at this size."""
    m = bpy.data.materials.new("smoke"); m.use_nodes = True; N = m.node_tree.nodes; L = m.node_tree.links
    for n in list(N): N.remove(n)
    out = N.new("ShaderNodeOutputMaterial"); vol = N.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.8, 0.78, 0.74, 1)
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 2.5; nz.inputs["Detail"].default_value = 4
    gr = N.new("ShaderNodeTexGradient"); gr.gradient_type = "SPHERICAL"; tc = N.new("ShaderNodeTexCoord")
    L.new(tc.outputs["Object"], gr.inputs["Vector"]); L.new(tc.outputs["Object"], nz.inputs["Vector"])
    mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; L.new(gr.outputs["Fac"], mul.inputs[0]); L.new(nz.outputs["Fac"], mul.inputs[1])
    d = N.new("ShaderNodeMath"); d.operation = "MULTIPLY"; d.inputs[1].default_value = 0.9; L.new(mul.outputs[0], d.inputs[0])
    L.new(d.outputs[0], vol.inputs["Density"]); L.new(vol.outputs[0], out.inputs["Volume"])
    for i in range(5):
        t = i / 4
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1, location=(loc[0] + t * 4, loc[1] + t * 2, loc[2] + 1.5 + t * h))
        o = bpy.context.active_object; o.scale = (1 + t * 2.5, 1 + t * 2.5, 2.2 + t * 2); o.data.materials.append(m)

def fire(x, y, power=600):
    """Camp fire on the terrain (frames.fire assumes flat ground at z=0)."""
    s0 = F.before(); F.fire((x, y), power); z = height(x, y)
    for o in F.since(s0): o.location.z += z

def _flame_mat(name, c, strength):
    if name in _mcache: return _mcache[name]
    m = bpy.data.materials.new(name); m.use_nodes = True; N = m.node_tree.nodes; L = m.node_tree.links
    for n in list(N): N.remove(n)
    em = N.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (*c, 1); em.inputs["Strength"].default_value = strength
    out = N.new("ShaderNodeOutputMaterial"); L.new(em.outputs[0], out.inputs[0]); _mcache[name] = m; return m

def campfire(x, y, power=900, seed=0):
    """Stylised camp fire: a teepee of logs in a ring of grey stones, three nested flame tongues that flicker, and a
    flickering warm light. Saturated, moderate emission so AgX keeps it orange instead of clipping to white."""
    import random as _r
    rr = _r.Random(seed); z = height(x, y)
    logm = paint("firelog", (0.16, 0.08, 0.035), (0.08, 0.04, 0.02), 9, 0.9); stone = paint("firestone", (0.2, 0.19, 0.17), (0.12, 0.115, 0.1), 6, 0.9)
    for i in range(9):
        a = i / 9 * math.tau; F.rock((x + math.cos(a) * 0.62, y + math.sin(a) * 0.62, z + 0.06), 0.13)
        o = bpy.context.active_object; o.data.materials.clear(); o.data.materials.append(stone)
    for i in range(5):
        a = i / 5 * math.tau + rr.uniform(-0.2, 0.2)
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.055, depth=0.95, location=(x + math.cos(a) * 0.22, y + math.sin(a) * 0.22, z + 0.3))
        o = bpy.context.active_object; o.rotation_euler = (0, math.radians(32), a + math.pi); o.data.materials.append(logm)
    cols = (((1.0, 0.16, 0.015), 1.6, 0.36, 1.05), ((1.0, 0.38, 0.04), 2.4, 0.25, 0.85), ((1.0, 0.68, 0.2), 3.4, 0.13, 0.55))
    for j, (c, st, r, h) in enumerate(cols):
        for k in range(3 if j == 0 else 2):
            a = k / 3 * math.tau + j; off = 0.08 if j == 0 else 0.04
            bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=r, depth=h, location=(x + math.cos(a) * off, y + math.sin(a) * off, z + 0.12 + h / 2))
            o = bpy.context.active_object; o.data.materials.append(_flame_mat(f"flame{j}", c, st))
            o.rotation_euler = (rr.uniform(-0.15, 0.15), rr.uniform(-0.15, 0.15), rr.uniform(0, 3))
            sw = o.modifiers.new("tw", "SIMPLE_DEFORM"); sw.deform_method = "TWIST"; sw.angle = rr.uniform(0.6, 1.4)
            for idx in range(3):  # flicker: noisy scale
                o.keyframe_insert("scale", index=idx, frame=1)
            if o.animation_data and o.animation_data.action:
                for fc in _fcurves(o):
                    m = fc.modifiers.new("NOISE"); m.scale = 4 + j; m.strength = 0.35 if fc.array_index == 2 else 0.18; m.phase = rr.random() * 90
    bpy.ops.object.light_add(type="POINT", location=(x, y, z + 0.9)); L = bpy.context.active_object
    L.data.energy = power; L.data.color = (1.0, 0.5, 0.18); L.data.shadow_soft_size = 0.4
    L.data.keyframe_insert("energy", frame=1)
    for fc in _fcurves(L.data):
        m = fc.modifiers.new("NOISE"); m.scale = 3; m.strength = power * 0.25

def _fcurves(idb):
    ad = idb.animation_data
    if not ad or not ad.action: return []
    act = ad.action
    if hasattr(act, "fcurves"): return list(act.fcurves)
    from bpy_extras import anim_utils
    cb = anim_utils.action_get_channelbag_for_slot(act, ad.action_slot); return list(cb.fcurves) if cb else []
