# Lodestone style frames (DRAFT). One call renders one frame:
#   blender -b -P frames.py -- <assets_dir> <out_dir> <frame_id> [res_pct]
# Frame ids are listed in FRAMES at the bottom. Shared builders live above them.
import bpy, sys, math, random, os
from mathutils import Vector, Euler

argv = sys.argv[sys.argv.index("--") + 1:]
ASSETS, OUT, FID = argv[0], argv[1], argv[2]
RES = int(argv[3]) if len(argv) > 3 else 100
random.seed(11)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# ---------------- palette ----------------
PARCH = (0.86, 0.76, 0.58); INK = (0.13, 0.08, 0.05); BRASS = (0.78, 0.55, 0.22)
NAVY = (0.03, 0.05, 0.11); TEAL = (0.05, 0.62, 0.58); RED = (0.55, 0.06, 0.05)

# ---------------- materials ----------------
def _tex(N, path, noncolor=False):
    n = N.new("ShaderNodeTexImage"); n.image = bpy.data.images.load(path, check_existing=True)
    if noncolor: n.image.colorspace_settings.name = "Non-Color"
    n.projection = "BOX"; n.projection_blend = 0.25
    return n

def pbr(name, tid, scale=1.0, tint=None, spec=0.5):
    m = bpy.data.materials.new(name); m.use_nodes = True
    N = m.node_tree.nodes; L = m.node_tree.links; b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (scale,) * 3
    L.new(tc.outputs["Object"], mp.inputs[0])
    base = f"{ASSETS}/{tid}/{tid}_"
    d = _tex(N, base + "diff_2k.jpg"); r = _tex(N, base + "rough_2k.jpg", True); nn = _tex(N, base + "nor_gl_2k.jpg", True)
    for t in (d, r, nn): L.new(mp.outputs[0], t.inputs[0])
    col = d.outputs[0]
    if tint:
        mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs["Factor"].default_value = 1
        L.new(col, mx.inputs[6]); mx.inputs[7].default_value = (*tint, 1); col = mx.outputs[2]
    L.new(col, b.inputs["Base Color"]); L.new(r.outputs[0], b.inputs["Roughness"])
    nm = N.new("ShaderNodeNormalMap"); L.new(nn.outputs[0], nm.inputs["Color"]); L.new(nm.outputs[0], b.inputs["Normal"])
    b.inputs["Specular IOR Level"].default_value = spec
    return m

def flat(name, color, rough=0.6, metal=0.0, emit=0.0, bump=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    N = m.node_tree.nodes; L = m.node_tree.links; b = N["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1); b.inputs["Emission Strength"].default_value = emit
    if bump:  # woven-cloth / skin micro detail
        nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 180; bp = N.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump; L.new(nz.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m

M = {}
def mats():
    M["wood"] = pbr("wood", "rough_wood", 0.6, (0.85, 0.7, 0.55))
    M["wood_dark"] = pbr("wood_dark", "rough_wood", 0.6, (0.45, 0.33, 0.25))
    M["ground"] = pbr("ground", "grass_ground", 0.18, (0.78, 0.86, 0.55), spec=0.12)
    M["rock"] = pbr("rock", "rock_wall_08", 0.5)
    M["wall"] = pbr("wall", "castle_wall_slates", 0.25)
    M["iron"] = flat("iron", (0.05, 0.045, 0.04), 0.45, 1.0)
    M["rope"] = flat("rope", (0.42, 0.33, 0.2), 0.9, bump=0.3)
    M["teal"] = flat("teal_cut", TEAL, 0.45, emit=0.12)
    M["parch"] = flat("parchment", PARCH, 0.9, bump=0.08)
    M["paper_ink"] = flat("paper_ink", PARCH, 1.0, emit=1.0)  # flat paper so only the ink lines read
    M["skin"] = flat("skin", (0.62, 0.42, 0.3), 0.55, bump=0.05)
    M["red"] = flat("red_cloth", RED, 0.8, bump=0.25)
    M["wool"] = flat("wool", (0.34, 0.29, 0.22), 0.9, bump=0.3)
    M["blue"] = flat("blue_cloth", (0.08, 0.12, 0.25), 0.85, bump=0.25)
    M["green"] = flat("green_cloth", (0.16, 0.2, 0.1), 0.85, bump=0.25)
    M["steel"] = flat("steel", (0.5, 0.5, 0.52), 0.3, 1.0)
    M["gold"] = flat("gold", BRASS, 0.3, 1.0)
    M["canvas"] = flat("canvas", (0.72, 0.65, 0.52), 0.85, bump=0.2)
    M["fire"] = flat("fire", (1.0, 0.45, 0.1), 0.5, emit=25)
    M["water"] = flat("water", (0.1, 0.45, 0.8), 0.05, emit=1.5)
    M["stone_lt"] = flat("stone_lt", (0.7, 0.66, 0.6), 0.8, bump=0.4)
    M["clay"] = flat("clay", (0.74, 0.52, 0.4), 0.65, bump=0.02)
    M["eye"] = flat("eye", (0.02, 0.02, 0.02), 0.3)

# ---------------- mesh helpers ----------------
def smooth(o):
    o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons)); return o

def bev(o, w=0.03):
    b = o.modifiers.new("bev", "BEVEL"); b.width = w; b.segments = 2; b.limit_method = "ANGLE"; return smooth(o)

def beam(p0, p1, w=0.32, h=None, mat="wood", name="beam"):
    h = h or w; p0, p1 = Vector(p0), Vector(p1)
    bpy.ops.mesh.primitive_cube_add(size=1); o = bpy.context.active_object; o.name = name
    o.scale = (w, h, (p1 - p0).length); o.location = (p0 + p1) / 2
    o.rotation_mode = "QUATERNION"; o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference((p1 - p0).normalized())
    bpy.ops.object.transform_apply(scale=True); o.data.materials.append(M[mat]); return bev(o)

def box(loc, size, mat="wall", b=0.06):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o = bpy.context.active_object; o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(M[mat]); return bev(o, b)  # origin kept where placed

def cyl(loc, r, d, mat, rot=(0, 0, 0), v=24):
    bpy.ops.mesh.primitive_cylinder_add(vertices=v, radius=r, depth=d, location=loc, rotation=rot)
    o = bpy.context.active_object; o.data.materials.append(M[mat]); return smooth(o)

def sphere(loc, r, mat, scale=(1, 1, 1), seg=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=r, location=loc)
    o = bpy.context.active_object; o.scale = scale; o.data.materials.append(M[mat]); return smooth(o)

def rock(loc, s, mat="rock"):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1, location=loc); o = bpy.context.active_object
    o.scale = (s * random.uniform(0.8, 1.3), s * random.uniform(0.8, 1.2), s * random.uniform(0.5, 0.9))
    o.rotation_euler = [random.random() * 3 for _ in range(3)]
    t = bpy.data.textures.new("rn", "VORONOI"); t.noise_scale = 0.6
    d = o.modifiers.new("d", "DISPLACE"); d.texture = t; d.strength = 0.35
    o.data.materials.append(M[mat]); return smooth(o)

def parent(children, par):
    bpy.context.view_layer.update()
    for c in children:
        c.parent = par; c.matrix_parent_inverse = par.matrix_world.inverted()

def empty(name, loc=(0, 0, 0)):
    e = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(e); e.location = loc; return e

def before(): return set(bpy.context.scene.objects)
def since(s): return [o for o in bpy.context.scene.objects if o not in s]

# ---------------- worlds ----------------
def world(hdr="sky", strength=0.6, rot=200, mist=(45, 260), haze=(0.9, 0.76, 0.6), haze_amt=0.28):
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    N = w.node_tree.nodes; L = w.node_tree.links
    env = N.new("ShaderNodeTexEnvironment"); env.image = bpy.data.images.load(f"{ASSETS}/{hdr}.hdr")
    mp = N.new("ShaderNodeMapping"); tc = N.new("ShaderNodeTexCoord"); mp.inputs["Rotation"].default_value[2] = math.radians(rot)
    L.new(tc.outputs["Generated"], mp.inputs[0]); L.new(mp.outputs[0], env.inputs[0])
    L.new(env.outputs[0], N["Background"].inputs[0]); N["Background"].inputs[1].default_value = strength
    w.mist_settings.start, w.mist_settings.depth = mist
    sc["haze"] = (*haze, haze_amt)

def sun(elev=22, az=-120, energy=6.0, color=(1.0, 0.72, 0.45), angle=1.5):
    bpy.ops.object.light_add(type="SUN", rotation=(math.radians(90 - elev), 0, math.radians(az)))
    s = bpy.context.active_object.data; s.energy = energy; s.color = color; s.angle = math.radians(angle); return s

def area(loc, rot, energy, size=4, color=(1, 0.95, 0.88)):
    bpy.ops.object.light_add(type="AREA", location=loc, rotation=rot); l = bpy.context.active_object.data
    l.energy = energy; l.size = size; l.color = color; return l

def point(loc, energy, color=(1.0, 0.55, 0.2), r=0.2):
    bpy.ops.object.light_add(type="POINT", location=loc); l = bpy.context.active_object.data
    l.energy = energy; l.color = color; l.shadow_soft_size = r; return l

def studio():
    """Parchment cyclorama for diagram / cutaway shots."""
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.45, 0.32, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    w.mist_settings.start, w.mist_settings.depth = (200, 300); sc["haze"] = (0, 0, 0, 0)
    # one bent sheet (floor curving up into a back wall) so no edge or horizon shows
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0)); fl = bpy.context.active_object
    fl.scale = (600, 600, 1); bpy.ops.object.transform_apply(scale=True)
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.subdivide(number_cuts=60); bpy.ops.object.mode_set(mode="OBJECT")
    for v in fl.data.vertices:
        if v.co.y > 30: v.co.z = (v.co.y - 30) ** 2 / 40.0
    smooth(fl); fl.data.materials.append(grid_paper())
    area((-8, -10, 14), (math.radians(50), 0, math.radians(-35)), 3500, 10)
    area((10, -6, 6), (math.radians(70), 0, math.radians(55)), 1200, 6, (0.85, 0.9, 1))
    area((0, 10, 12), (math.radians(-60), 0, 0), 1500, 8)

def grid_paper():
    """Parchment with faint ink drafting grid (Living Blueprint floor)."""
    m = bpy.data.materials.new("grid_paper"); m.use_nodes = True; N = m.node_tree.nodes; L = m.node_tree.links
    b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.9
    tc = N.new("ShaderNodeTexCoord"); br = N.new("ShaderNodeTexBrick")
    br.inputs["Color1"].default_value = (*PARCH, 1); br.inputs["Color2"].default_value = (0.83, 0.72, 0.54, 1)
    br.inputs["Mortar"].default_value = (0.55, 0.42, 0.3, 1); br.inputs["Scale"].default_value = 0.5
    br.inputs["Mortar Size"].default_value = 0.008; br.offset = 0; br.squash = 1
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.08
    mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs["Factor"].default_value = 0.25
    L.new(tc.outputs["Object"], br.inputs["Vector"]); L.new(tc.outputs["Object"], nz.inputs["Vector"])
    L.new(br.outputs["Color"], mx.inputs[6]); L.new(nz.outputs["Color"], mx.inputs[7]); L.new(mx.outputs[2], b.inputs["Base Color"])
    return m

def terrain(patch=130, grass=160000):
    bpy.ops.mesh.primitive_plane_add(size=600); g = bpy.context.active_object
    s = g.modifiers.new("s", "SUBSURF"); s.subdivision_type = "SIMPLE"; s.levels = s.render_levels = 8
    t2 = bpy.data.textures.new("bumps", "CLOUDS"); t2.noise_scale = 1.6
    d = g.modifiers.new("d", "DISPLACE"); d.texture = t2; d.strength = 0.15
    g.data.materials.append(M["ground"]); smooth(g)
    if grass:
        bpy.ops.mesh.primitive_plane_add(size=patch, location=(0, 0, 0.02)); gp = bpy.context.active_object
        gp.modifiers.new("s", "SUBSURF").levels = 4
        d3 = gp.modifiers.new("d", "DISPLACE"); d3.texture = t2; d3.strength = 0.15
        ps = gp.modifiers.new("grass", "PARTICLE_SYSTEM").particle_system.settings
        ps.type = "HAIR"; ps.count = grass; ps.hair_length = 0.22; ps.use_advanced_hair = True
        ps.brownian_factor = 0.05; ps.factor_random = 0.25; ps.root_radius = 0.6; ps.tip_radius = 0
        ps.child_type = "INTERPOLATED"; ps.rendered_child_count = 4; ps.child_length_threshold = 0.4
        gp.data.materials.append(flat("grass", (0.32, 0.36, 0.12), 0.6)); ps.material = 1; gp.show_instancer_for_render = False
    tc = bpy.data.textures.new("hills", "CLOUDS"); tc.noise_scale = 22
    for i in range(8):
        a = math.radians(90 + i * 26); r = random.uniform(160, 220)
        h = sphere((r * math.cos(a), r * math.sin(a), -6), 1, "ground", seg=48)
        h.scale = (random.uniform(40, 70), random.uniform(30, 50), random.uniform(12, 24)); bpy.ops.object.transform_apply(scale=True)
        dd = h.modifiers.new("d", "DISPLACE"); dd.texture = tc; dd.strength = 4
    for i in range(40):
        a = random.random() * 6.283; r = random.uniform(6, 40); rock((r * math.cos(a), r * math.sin(a), -0.2), random.uniform(0.15, 0.7))

def castle(cx=-165, cy=10, cz=5.5, crag=True, length=9):
    if crag:
        c = sphere((cx + 5, cy + 30, cz - 19.5), 1, "ground", seg=64); c.scale = (45, 70, 22); bpy.ops.object.transform_apply(scale=True)
        tt = bpy.data.textures.new("crag", "VORONOI"); tt.noise_scale = 0.25
        dd = c.modifiers.new("d", "DISPLACE"); dd.texture = tt; dd.strength = 3
    parts = []
    for i in range(length):
        parts.append(box((cx, cy + i * 7, 4 + cz), (3, 7, 12)))
        if i % 2 == 0:
            for k in range(3): parts.append(box((cx, cy + i * 7 - 2.3 + k * 2.3, 10.8 + cz), (3.2, 1.2, 1.6)))
    for ty in (cy - 4, cy + 30, cy + 60):
        parts.append(cyl((cx, ty, 8 + cz), 4.2, 22, "wall"))
        bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=4.8, depth=6, location=(cx, ty, 22 + cz))
        bpy.context.active_object.data.materials.append(M["wood_dark"])
    return parts

# ---------------- the trebuchet ----------------
TREB = {}
def trebuchet(arm_deg=52, sling_deg=None, built=1.0, at=(0, 0, 0), yaw=0, cut=False, explode=0.0):
    """arm_deg: + = long end down (cocked). built<1 leaves the arm off (under construction)."""
    s0 = before(); AX = 6.0; LONG, SHORT = 9.0, 2.6
    for y in (-1.3, 1.3):
        beam((-4.5, y, 0.2), (4.5, y, 0.2), 0.4, 0.45)
        beam((-2.2, y, 0.3), (0, y, AX), 0.34); beam((2.2, y, 0.3), (0, y, AX), 0.34)
        beam((-3.6, y, 0.4), (-1.0, y, 3.2), 0.22); beam((3.6, y, 0.4), (1.0, y, 3.2), 0.22)
        beam((-1.2, y, 3.0), (1.2, y, 3.0), 0.26)
    for x in (-4.0, -1.5, 1.5, 4.0): beam((x, -1.5, 0.35), (x, 1.5, 0.35), 0.3)
    cyl((0, 0, AX), 0.16, 3.4, "iron", (math.radians(90), 0, 0))
    frame_parts = since(s0)
    pivot = empty("pivot", (0, 0, AX)); s1 = before()
    if built >= 1.0:
        beam((-SHORT, 0, AX), (LONG, 0, AX), 0.42, 0.5, name="arm")
        for x in (-1.8, -0.6, 0.6, 2.0, 3.6, 5.4, 7.2):
            bpy.ops.mesh.primitive_torus_add(major_radius=0.36, minor_radius=0.03, location=(x, 0, AX), rotation=(0, math.radians(90), 0))
            bpy.context.active_object.data.materials.append(M["iron"])
    arm_parts = since(s1); parent(arm_parts, pivot)
    # counterweight
    hang = empty("hang", (-SHORT + 0.2, 0, AX)); parent([hang], pivot); s2 = before()
    for y in (-0.55, 0.55): beam((-SHORT + 0.2, y, AX), (-SHORT + 0.2, y, AX - 2.2), 0.08, 0.14, "iron")
    c = Vector((-SHORT + 0.2, 0, AX - 3.0)); box_parts = []
    for k in range(5):
        z = c.z - 0.8 + k * 0.34
        for p0, p1 in [((c.x - 1.1, -1.0, z), (c.x + 1.1, -1.0, z)), ((c.x - 1.1, 1.0, z), (c.x + 1.1, 1.0, z)),
                       ((c.x - 1.0, -1.0, z), (c.x - 1.0, 1.0, z)), ((c.x + 1.0, -1.0, z), (c.x + 1.0, 1.0, z))]:
            box_parts.append(beam(p0, p1, 0.3, 0.12, "wood_dark"))
    fill = box((c.x, 0, c.z - 0.25), (1.8, 1.8, 1.0), "rock", 0.02)  # packed rubble core
    for i in range(14):
        rock((c.x + random.uniform(-0.7, 0.7), random.uniform(-0.7, 0.7), c.z + 0.4 + random.uniform(0, 0.3)), random.uniform(0.25, 0.4))
    cw = since(s2); parent(cw, hang)
    if cut:  # teal cut through the counterweight box: shows the rubble that does the work
        bpy.ops.mesh.primitive_cube_add(size=1, location=(c.x, -1.6, c.z)); cutter = bpy.context.active_object
        cutter.scale = (4, 2.2, 4); cutter.data.materials.append(M["teal"]); cutter.hide_render = True
        cutter.display_type = "WIRE"; parent([cutter], hang)
        for o in cw:
            if o.type == "MESH":
                b = o.modifiers.new("cut", "BOOLEAN"); b.object = cutter; b.operation = "DIFFERENCE"; b.solver = "EXACT"
                b.material_mode = "TRANSFER"
    # sling
    s3 = before(); tip = empty("tip", (LONG, 0, AX)); parent([tip], pivot)
    if built >= 1.0:
        SL = 4.2
        for off in (-0.18, 0.18): beam((LONG, off, AX), (LONG, off * 0.4, AX - SL), 0.04, 0.04, "rope")
        sphere((LONG, 0, AX - SL), 0.4, "rock")
        parent([o for o in since(s3) if o is not tip], tip)
    root = empty("treb", (0, 0, 0))
    parent(frame_parts + [pivot], root); root.location = at  # parent first, then move: children follow
    pivot.rotation_euler = (0, math.radians(arm_deg), 0)
    hang.constraints.new("COPY_ROTATION").target = empty("upright")
    tip.rotation_euler = (0, math.radians(sling_deg if sling_deg is not None else -arm_deg), 0)
    root.rotation_euler.z = math.radians(yaw)
    TREB.update(root=root, pivot=pivot, tip=tip, hang=hang, arm=arm_parts, frame=frame_parts, cw=cw,
                stone=[o for o in since(s3) if o.name.startswith("Sphere")])
    if explode:
        for o in arm_parts: o.location.z += explode * 1.2
        hang.location.z -= explode * 1.5; tip.location.x += explode * 1.5
        for o in frame_parts[:6]: o.location.y -= explode * 0.8
        for o in frame_parts[6:12]: o.location.y += explode * 0.8
    return root, pivot

# ---------------- people (stylised, simple faces) ----------------
PSTYLE = "b"  # "a" = faceless clay figures, "b" = stylised period people with simple faces

def person(loc, yaw=0, cloth="wool", hat=None, pose="stand", h=1.75, style=None):
    style = style or PSTYLE; s0 = before(); k = h / 1.75
    skin = "clay" if style == "a" else "skin"
    for sx in (-0.11, 0.11):
        cyl((sx * k, 0, 0.42 * k), 0.075 * k, 0.84 * k, skin if style == "a" else ("wool" if cloth != "red" else "blue"))
        if style == "b": box((sx * k, -0.04 * k, 0.04 * k), (0.12 * k, 0.24 * k, 0.08 * k), "wood_dark", 0.02)
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.31 * k, radius2=0.2 * k, depth=0.72 * k, location=(0, 0, 1.12 * k))
    t = bpy.context.active_object; t.data.materials.append(M[cloth]); bev(t, 0.04)
    if style == "b": cyl((0, 0, 1.0 * k), 0.25 * k, 0.06 * k, "wood_dark")  # belt
    sphere((0, 0, 1.47 * k), 0.17 * k, cloth, (1.35, 0.95, 0.6))  # shoulders
    cyl((0, 0, 1.58 * k), 0.06 * k, 0.12 * k, skin)
    if style == "a":  # smooth egg head, no features: reads like a museum model figure
        sphere((0, 0, 1.76 * k), 0.13 * k, "clay", (0.92, 0.95, 1.2), 32)
    else:
        sphere((0, 0, 1.76 * k), 0.13 * k, "skin", (0.92, 0.95, 1.12), 32)
        for ex in (-0.045, 0.045): sphere((ex * k, -0.115 * k, 1.79 * k), 0.017 * k, "eye", seg=12)
        bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.022 * k, depth=0.05 * k, location=(0, -0.13 * k, 1.75 * k), rotation=(math.radians(-80), 0, 0))
        bpy.context.active_object.data.materials.append(M["skin"])
        if hat not in ("helmet", "hood"): sphere((0, 0.025 * k, 1.81 * k), 0.135 * k, "wood_dark", (0.97, 1.0, 0.8))  # hair
        if hat == "crown": sphere((0, -0.07 * k, 1.68 * k), 0.08 * k, "wood_dark", (1.1, 0.7, 0.9))  # beard
    arms = {"stand": (8, 8), "point": (95, 10), "pull": (60, 60), "raise": (160, 10), "carry": (40, 40)}[pose]
    for side, ang in zip((-1, 1), arms):
        a = math.radians(ang)
        p0 = Vector((side * 0.26 * k, 0, 1.47 * k)); p1 = p0 + Vector((side * 0.05 * k, -math.sin(a) * 0.6 * k, -math.cos(a) * 0.6 * k))
        beam(p0, p1, 0.1 * k, 0.1 * k, cloth); sphere(p1, 0.055 * k, skin)
    if hat == "crown":
        cyl((0, 0, 1.9 * k), 0.12 * k, 0.07 * k, "gold")
        for i in range(6):
            a = i * math.pi / 3; bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.025 * k, depth=0.08 * k, location=(math.cos(a) * 0.11 * k, math.sin(a) * 0.11 * k, 1.96 * k))
            bpy.context.active_object.data.materials.append(M["gold"])
        bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.44 * k, radius2=0.26 * k, depth=1.15 * k, location=(0, 0.1 * k, 0.98 * k))
        bpy.context.active_object.data.materials.append(M["red"]); smooth(bpy.context.active_object)  # cloak
    elif hat == "helmet":
        sphere((0, 0.01 * k, 1.82 * k), 0.145 * k, "steel", (1, 1, 0.85)); cyl((0, -0.13 * k, 1.75 * k), 0.012 * k, 0.12 * k, "steel")
    elif hat == "hood":
        sphere((0, 0.03 * k, 1.8 * k), 0.155 * k, cloth, (1, 1.05, 1.1))
    root = empty("person", (0, 0, 0))
    parts = [o for o in since(s0) if o is not root]; parent(parts, root); root.location = loc
    root.rotation_euler.z = math.radians(yaw); return root

def tent(loc, r=2.2, h=3.2, mat="canvas"):
    bpy.ops.mesh.primitive_cone_add(vertices=12, radius1=r, depth=h, location=(loc[0], loc[1], h / 2))
    o = bpy.context.active_object; o.data.materials.append(M[mat]); bev(o, 0.05)
    cyl((loc[0], loc[1], h + 0.4), 0.04, 1.0, "wood_dark"); banner((loc[0], loc[1], h + 0.8))
    return o

def banner(loc, mat="red"):
    bpy.ops.mesh.primitive_plane_add(size=1, location=(loc[0] + 0.35, loc[1], loc[2]), rotation=(math.radians(90), 0, 0))
    o = bpy.context.active_object; o.scale = (0.7, 0.4, 1); o.data.materials.append(M[mat])
    w = o.modifiers.new("w", "WAVE"); w.height = 0.08; w.width = 0.6; return o

def fire(loc, power=600):
    for i in range(6): rock((loc[0] + math.cos(i) * 0.5, loc[1] + math.sin(i) * 0.5, 0.1), 0.18)
    bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.35, depth=0.8, location=(loc[0], loc[1], 0.45))
    bpy.context.active_object.data.materials.append(M["fire"]); point((loc[0], loc[1], 1.0), power)

# ---------------- camera, render ----------------
def camera(loc, aim, lens=35, fstop=None, focus=None, portrait=False):
    cd = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cd); bpy.context.collection.objects.link(cam)
    sc.camera = cam; cam.location = loc; cd.lens = lens
    t = empty("aim", aim); tr = cam.constraints.new("TRACK_TO"); tr.target = t; tr.track_axis = "TRACK_NEGATIVE_Z"; tr.up_axis = "UP_Y"
    if fstop:
        cd.dof.use_dof = True; cd.dof.aperture_fstop = fstop; cd.dof.focus_object = empty("focus", focus or aim)
    sc.render.resolution_x, sc.render.resolution_y = (1080, 1920) if portrait else (1920, 1080)
    return cam

def ink_mode(objs, thickness=2.0, paper=True):
    """Freestyle ink lines; objects listed become flat paper so only lines show (Blueprint Open)."""
    sc.render.use_freestyle = True; sc.render.line_thickness_mode = "ABSOLUTE"; sc.render.line_thickness = thickness
    fs = sc.view_layers[0].freestyle_settings
    ls = fs.linesets[0] if len(fs.linesets) else fs.linesets.new("ink")
    if ls.linestyle is None: ls.linestyle = bpy.data.linestyles.new("ink")
    ls.select_by_visibility = True; ls.select_crease = True; ls.select_silhouette = True; ls.select_border = True
    ls.linestyle.color = INK; ls.linestyle.thickness = thickness
    ls.linestyle.geometry_modifiers.new("jit", "PERLIN_NOISE_1D").amplitude = 0.6  # hand-drawn wobble
    if paper:
        for o in objs:
            if o.type == "MESH":
                o.data.materials.clear(); o.data.materials.append(M["paper_ink"])

def render(samples=64, anim=None):
    """anim=(f0, f1, prefix) renders an image sequence instead of one still."""
    c = sc.cycles; sc.render.engine = "CYCLES"; c.device = sc.get("device", "CPU"); c.samples = samples
    c.use_adaptive_sampling = True; c.adaptive_threshold = 0.03; c.use_denoising = True; c.denoiser = "OPENIMAGEDENOISE"
    c.max_bounces = 5; c.diffuse_bounces = 2; c.glossy_bounces = 2
    if os.environ.get("LODESTONE_ENGINE", "CYCLES") == "EEVEE":  # real-time engine: seconds per frame
        names = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
        sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in names else "BLENDER_EEVEE"
        e = sc.eevee; e.taa_render_samples = int(os.environ.get("LODESTONE_SAMPLES", "64"))
        for k, v in (("use_raytracing", True), ("use_shadows", True), ("shadow_ray_count", 2), ("shadow_step_count", 8),
                     ("use_gtao", True), ("fast_gi_method", "GLOBAL_ILLUMINATION"), ("ray_tracing_method", "SCREEN")):
            if hasattr(e, k): setattr(e, k, v)
        if hasattr(e, "ray_tracing_options"): e.ray_tracing_options.resolution_scale = "2"
        sc.render.hair_type = "STRIP"
        for o in sc.objects:  # sun shadows need a sensible cascade range for big landscapes
            if o.type == "LIGHT" and o.data.type == "SUN" and hasattr(o.data, "shadow_cascade_max_distance"):
                o.data.shadow_cascade_max_distance = 300
    sc.render.resolution_percentage = RES
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = sc.get("exposure", -0.15)
    hz = sc.get("haze", (0.86, 0.74, 0.62, 0.5))
    if hz[3] > 0 and hasattr(sc, "node_tree"):  # 4.5 compositor (cloud); skipped on Blender 5.x
        sc.view_layers[0].use_pass_mist = True; sc.use_nodes = True
        N = sc.node_tree.nodes; L = sc.node_tree.links
        for n in list(N): N.remove(n)
        rl = N.new("CompositorNodeRLayers"); comp = N.new("CompositorNodeComposite")
        mx = N.new("CompositorNodeMixRGB"); mx.inputs[2].default_value = (hz[0], hz[1], hz[2], 1)
        f = N.new("CompositorNodeMath"); f.operation = "MULTIPLY"; f.inputs[1].default_value = hz[3]
        L.new(rl.outputs["Mist"], f.inputs[0]); L.new(f.outputs[0], mx.inputs[0])
        L.new(rl.outputs["Image"], mx.inputs[1]); L.new(mx.outputs[0], comp.inputs[0])
    sc.render.image_settings.file_format = "PNG"
    if anim:
        sc.frame_start, sc.frame_end = anim[0], anim[1]; sc.render.fps = 24
        sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
        if os.environ.get("LODESTONE_BLURPOS"): sc.render.motion_blur_position = os.environ["LODESTONE_BLURPOS"]  # START: no smear back across a cut
        sc.render.filepath = os.path.join(OUT, anim[2] + "_")
        bpy.ops.render.render(animation=True)
    else:
        sc.render.filepath = os.path.join(OUT, FID + ".png")
        bpy.ops.render.render(write_still=True)

# =============== the frames ===============
def golden(): world("sky"); sun()
def dawn(): world("dawn", 0.8, 160, (40, 220), (0.8, 0.8, 0.84), 0.32); sun(8, -60, 3.0, (1.0, 0.75, 0.6), 2)
def night():
    world("dawn", 0.05, 160, (20, 120), (0.05, 0.07, 0.12), 0.5); sun(25, 40, 0.25, (0.55, 0.65, 1.0), 1)
    sc["exposure"] = 0.2

def L01_establishing():
    dawn(); terrain(); castle()
    trebuchet(at=(0, 0, 0), built=0.0, yaw=10)
    for i, (x, y) in enumerate([(12, 14), (18, 6), (8, 22), (24, 18), (-14, 20)]): tent((x, y))
    fire((6, 8)); [person((random.uniform(-6, 10), random.uniform(-4, 10), 0), random.uniform(0, 360), random.choice(["wool", "blue", "green"])) for _ in range(9)]
    for i in range(5): beam((8 + i * 0.5, -6, 0.2), (8 + i * 0.5, -1, 0.2 + i * 0.05), 0.35)  # timber pile
    camera((38, -30, 7), (-40, 20, 8), 28)

def L02_edward():
    golden(); terrain(grass=90000); castle()
    person((0, 0, 0), 20, "red", "crown", "point", 1.85)
    for i, x in enumerate((1.4, 2.4)): person((x, 1.4 + i, 0), 10, "blue", "helmet")
    camera((1.0, -3.4, 1.6), (-0.5, 0, 1.6), 50, 2.0, (0, 0, 1.7))

def L03_raising():
    golden(); terrain(); castle()
    trebuchet(built=0.0)
    beam((-1, -3, 0.5), (8, -5, 0.5), 0.42, 0.5)  # the arm, waiting on the ground
    for i in range(4): person((3 + i * 1.1, -6.5 - i * 0.3, 0), 200, random.choice(["wool", "green", "blue"]), "hood" if i % 2 else None, "pull")
    person((-3, -4, 0), 60, "red", None, "point")
    beam((0, 0, 6.2), (6, -7, 0.3), 0.05, 0.05, "rope")
    camera((14, -16, 3.5), (1, -2, 3), 32, 4, (2, -4, 2))

def L04_blueprint():
    studio(); s0 = before(); trebuchet(arm_deg=40); ink_mode(since(s0))
    for o in bpy.context.scene.objects:  # the backdrop becomes the parchment sheet
        if o.type == "MESH" and o not in since(s0): o.data.materials.clear(); o.data.materials.append(M["parch"])
    camera((0, -30, 5), (0, 0, 4.5), 50)

def L05_ink_to_3d():
    studio(); s0 = before(); trebuchet(arm_deg=40); objs = since(s0); bpy.context.view_layer.update()
    def cx(o): return sum(((o.matrix_world @ Vector(c)).x for c in o.bound_box), 0) / 8
    ink_mode([o for o in objs if o.type == "MESH" and cx(o) > 0.0], 1.8)  # right half still drawing, left half built
    camera((6, -26, 6), (0, 0, 4.5), 50)

def L06_cutaway():
    studio(); trebuchet(arm_deg=48, cut=True)
    camera((-9, -11, 4.5), (-3.5, 0, 3.6), 45, 4, (-3.5, -1, 3.5))

def L07_exploded():
    studio(); trebuchet(arm_deg=0, explode=1.0)
    camera((14, -20, 9), (1.5, 0, 5), 40)

def L08_naive_fails():
    golden(); terrain(grass=80000)
    s0 = before()
    for y in (-0.6, 0.6): beam((-1, y, 0.2), (1, y, 1.6), 0.18); beam((1, y, 0.2), (-1, y, 1.6), 0.18)
    arm = beam((0, 0, 1.6), (4.5, 0, 0.1), 0.2, 0.22); arm.rotation_euler.y = 0.15
    beam((-2.4, 0, 0.1), (-0.4, 0.3, 0.6), 0.2, 0.22)  # snapped stub on the ground
    for i in range(10): rock((random.uniform(2, 5), random.uniform(-1, 1), 0.05), 0.08, "wood")  # splinters
    sphere((5, 0.4, 0.35), 0.35, "rock")
    person((-3, -2, 0), 40, "wool", "hood", "raise")
    camera((6, -6, 1.6), (0.5, 0, 0.8), 30, 3.5, (1.5, 0, 0.8))

def L09_the_test():
    golden(); terrain(grass=0); castle(cx=-200, crag=False)
    trebuchet(arm_deg=-70, sling_deg=-160)
    # throw arcs: 3 counterweights, 3 ranges
    for k, (rng, top) in enumerate([(120, 35), (170, 48), (220, 60)]):
        cu = bpy.data.curves.new("arc", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 0.25 + 0.1 * k
        sp = cu.splines.new("POLY"); n = 40; sp.points.add(n - 1)
        for i in range(n):
            t = i / (n - 1); sp.points[i].co = (-t * rng, 0, 8 + 4 * top * t * (1 - t), 1)
        o = bpy.data.objects.new("arc", cu); bpy.context.collection.objects.link(o)
        o.data.materials.append(flat(f"arc{k}", [TEAL, BRASS, RED][k], 0.5, emit=3))
    camera((-60, -140, 40), (-110, 0, 20), 30)

def L10_night():
    night(); terrain(grass=60000); castle(cx=-60, cy=-20, cz=2)
    trebuchet(arm_deg=52)
    for p in [(3, -3), (-4, 2), (-58, -10), (-58, 10), (-58, 30)]:
        cyl((p[0], p[1], 1.2), 0.04, 2.4, "wood_dark"); sphere((p[0], p[1], 2.5), 0.12, "fire"); point((p[0], p[1], 2.6), 300)
    person((4, -4.5, 0), 150, "blue", "helmet")
    camera((14, -14, 2.2), (-10, 0, 6), 30, 2.8, (0, 0, 4))

def L11_defenders():
    dawn(); terrain(grass=0)
    for i in range(8):
        box((0, i * 4, 5), (3, 4, 10)); box((-1.3, i * 4 - 1, 10.8), (0.5, 1.4, 1.6))
    for i, y in enumerate((3, 6.5, 10, 14, 18)): person((0.3, y, 10), 90, random.choice(["blue", "wool", "green"]), "helmet" if i % 2 == 0 else "hood", "point" if i == 1 else "stand")
    trebuchet(at=(-120, 40, 0), yaw=200)
    camera((1.2, -2.5, 11.9), (-6, 14, 10.6), 30, 4, (0.3, 6.5, 11.5))

def L12_impact():
    golden(); terrain(grass=60000); castle(cx=-60, cy=-30, cz=0, crag=False, length=10)
    hole = sphere((-60, 2, 8), 3.0, "stone_lt"); hole.hide_render = True
    for o in bpy.context.scene.objects:
        if o.type == "MESH" and o.name.startswith("Cube") and abs(o.location.y - 2) < 9:
            b = o.modifiers.new("hole", "BOOLEAN"); b.object = hole; b.operation = "DIFFERENCE"; b.solver = "EXACT"
    for i in range(90):  # debris frozen mid-air, blown inward and outward
        a = random.random() * 6.283; r = random.uniform(0.5, 7)
        rock((-58 + r * 0.9, 2 + r * math.cos(a), 8 + r * math.sin(a) * 0.8), random.uniform(0.08, 0.45), "stone_lt")
    sphere((-57, 2, 8), 0.9, "rock")
    camera((-30, -22, 3), (-58, 2, 8), 45, 5.6, (-58, 2, 8))

def L13_release():
    golden(); terrain(); castle()
    trebuchet(arm_deg=-55, sling_deg=-150)
    camera((12.5, -14.5, 4.2), (0, 0, 7), 30, 5.6, (0, 0, 5))

def L14_thumb_base():  # thumbnail plate: hero machine mid-throw, stone + teal path, castle; sky left clear for 2-3 words
    golden(); terrain(grass=90000); castle(cx=-120, cy=-20)
    trebuchet(arm_deg=-48, sling_deg=-170)
    cu = bpy.data.curves.new("arc", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 0.14
    sp = cu.splines.new("POLY"); n = 40; sp.points.add(n - 1)
    for k in range(n):
        t = k / (n - 1); sp.points[k].co = (5 - t * 60, 0, 13 + 26 * t - 22 * t * t, 1)
    o = bpy.data.objects.new("arc", cu); bpy.context.collection.objects.link(o); o.data.materials.append(M["teal"])
    sphere((-12, 0, 21.5), 0.6, "rock")
    for o in TREB["stone"]: o.hide_render = True  # the stone has left the sling
    for i in range(3): person((4 + i * 1.3, -4 - i * 0.6, 0), 120, random.choice(["wool", "blue"]), None, "raise" if i == 1 else "stand")
    camera((15, -17, 0.8), (-6, 0, 9), 18, 8, (0, 0, 5))

def S01_first_frame():
    golden(); terrain(); castle()
    trebuchet(arm_deg=-10, sling_deg=-60)
    camera((7, -9, 0.6), (0, 0, 7), 20, 5.6, (0, 0, 5), portrait=True)

def S02_counterweight():
    golden(); terrain(grass=60000); trebuchet(arm_deg=20)
    camera((-5.5, -6.5, 2.5), (-2.4, 0, 3.2), 40, 3.2, (-2.4, 0, 3.2), portrait=True)

def S03_screw():
    studio(); TILT = math.radians(55)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0)); bl = bpy.context.active_object
    bl.scale = (0.8, 0.06, 1); bpy.ops.object.transform_apply(scale=True)
    for v in bl.data.vertices: v.co.x += 0.55
    sc_ = bl.modifiers.new("helix", "SCREW"); sc_.angle = math.radians(360); sc_.screw_offset = 1.4; sc_.iterations = 6; sc_.steps = 48; sc_.render_steps = 48
    bl.modifiers.new("th", "SOLIDIFY").thickness = 0.08; bl.data.materials.append(M["wood"])
    shaft = cyl((0, 0, 4.2), 0.18, 8.6, "wood_dark")
    tube = cyl((0, 0, 4.2), 1.05, 8.6, "wood", v=64); tube.modifiers.new("sh", "SOLIDIFY").thickness = 0.12
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -2, 4.2)); cutter = bpy.context.active_object; cutter.scale = (6, 4, 12)
    cutter.hide_render = True; cutter.data.materials.append(M["teal"])
    b = tube.modifiers.new("cut", "BOOLEAN"); b.object = cutter; b.operation = "DIFFERENCE"; b.solver = "EXACT"; b.material_mode = "TRANSFER"
    for i in range(6):  # water caught in each turn of the blade
        sphere((0.6 * math.cos(i), 0.6 * math.sin(i) + 0.3, 0.9 + i * 1.4), 0.38, "water", (1.4, 1.0, 0.5))
    rt = empty("screw"); parent([bl, shaft, tube, cutter] + [o for o in bpy.context.scene.objects if o.name.startswith("Sphere")], rt)
    rt.rotation_euler.y = -TILT; rt.location = (2, 0, 0.6)
    box((4, 0, 0.1), (4, 4, 0.4), "water", 0)
    camera((6, -14, 6), (0, 0, 3.2), 40, portrait=True)

def S04_pantheon():
    studio(); s0 = before()
    cyl((0, 0, 4), 10, 8, "stone_lt", v=96)
    sphere((0, 0, 8), 10, "stone_lt", seg=96)
    for i in range(16):  # ribs of coffers, inside the dome
        a = i * math.pi / 8; box((math.cos(a) * 9.2, math.sin(a) * 9.2, 12), (0.5, 0.5, 6), "stone_lt", 0.02).rotation_euler.z = a
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -12, 8)); cut = bpy.context.active_object; cut.scale = (40, 24, 40); cut.hide_render = True
    cut.data.materials.append(M["teal"])
    for o in since(s0):
        if o.type == "MESH" and o is not cut:
            if o.name.startswith(("Cylinder", "Sphere")): o.modifiers.new("shell", "SOLIDIFY").thickness = 1.4
            b = o.modifiers.new("cut", "BOOLEAN"); b.object = cut; b.operation = "DIFFERENCE"; b.solver = "EXACT"; b.material_mode = "TRANSFER"
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=2.2, depth=6, location=(0, 0, 17.5)); oc = bpy.context.active_object; oc.hide_render = True
    for o in since(s0):
        if o.name.startswith("Sphere"):
            b = o.modifiers.new("oculus", "BOOLEAN"); b.object = oc; b.operation = "DIFFERENCE"; b.solver = "EXACT"
    bpy.ops.object.light_add(type="SPOT", location=(3, 3, 30)); sp = bpy.context.active_object
    sp.data.energy = 40000; sp.data.spot_size = math.radians(8); sp.data.color = (1, 0.85, 0.6)
    sp.rotation_euler = (math.radians(-6), math.radians(6), 0)
    for i, x in enumerate((-3, 0.5, 3.5)): person((x, 2 + i, 0), 180 + i * 30, random.choice(["wool", "blue", "green"]))
    camera((14, -34, 7), (0, 0, 8), 32, portrait=True)

def S05_wall_section():
    studio(); s0 = before()
    wall = box((0, 0, 4), (3, 8, 8), "wall"); fill = box((0, 0, 4), (1.6, 7.9, 7.8), "rock", 0.02)
    for i in range(30): rock((random.uniform(-0.6, 0.6), random.uniform(-3.5, -2.6), random.uniform(0.5, 7.5)), 0.25)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -6.5, 4)); cut = bpy.context.active_object; cut.scale = (6, 6, 10); cut.hide_render = True
    cut.data.materials.append(M["teal"])
    b = wall.modifiers.new("cut", "BOOLEAN"); b.object = cut; b.operation = "DIFFERENCE"; b.solver = "EXACT"; b.material_mode = "TRANSFER"
    camera((7, -11, 6), (0, -2, 4), 40, portrait=True)

def S06_loop_wide():
    golden(); terrain(); castle()
    trebuchet(arm_deg=52)
    camera((20, -10, 1.2), (0, 0, 9), 24, portrait=True)

def _lineup(style):
    global PSTYLE; PSTYLE = style
    golden(); terrain(grass=90000); castle()
    cast = [("red", "crown", "point", 1.85), ("blue", "helmet", "stand", 1.8), ("wool", "hood", "carry", 1.7), ("green", None, "pull", 1.75), ("wool", None, "raise", 1.72)]
    for i, (c, hat, pose, h) in enumerate(cast): person((-3.2 + i * 1.6, 0, 0), 15 - i * 6, c, hat, pose, h)
    trebuchet(at=(4, 14, 0), yaw=20)
    camera((0, -9, 1.7), (0, 0, 1.2), 45, 4, (0, 0, 1.3))

def P01_people_clay(): _lineup("a")
def P02_people_stylised(): _lineup("b")
def L03b_raising_clay():
    global PSTYLE; PSTYLE = "a"; L03_raising()

FRAMES = {f.__name__: f for f in [L01_establishing, L02_edward, L03_raising, L04_blueprint, L05_ink_to_3d, L06_cutaway,
          L07_exploded, L08_naive_fails, L09_the_test, L10_night, L11_defenders, L12_impact, L13_release, L14_thumb_base,
          S01_first_frame, S02_counterweight, S03_screw, S04_pantheon, S05_wall_section, S06_loop_wide,
          P01_people_clay, P02_people_stylised, L03b_raising_clay]}

if __name__ == "__main__":
    mats()
    FRAMES[FID]()
    render()
