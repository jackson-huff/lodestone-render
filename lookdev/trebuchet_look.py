# Lodestone look-dev v1: detailed trebuchet in a real environment, cinematic camera.
# Run: blender -b -P trebuchet_look.py -- <assets_dir> <out_dir> <frame_start> <frame_end> [res_pct]
import bpy, sys, math, random, os
from mathutils import Vector, Euler

argv = sys.argv[sys.argv.index("--") + 1:]
ASSETS, OUT = argv[0], argv[1]
F0, F1 = int(argv[2]), int(argv[3])
RES = int(argv[4]) if len(argv) > 4 else 100
random.seed(7)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 24
sc.frame_start, sc.frame_end = 1, 132

# ---------- materials ----------
def tex(nodes, path, noncolor=False, proj="BOX", vec=None):
    n = nodes.new("ShaderNodeTexImage")
    n.image = bpy.data.images.load(path, check_existing=True)
    if noncolor:
        n.image.colorspace_settings.name = "Non-Color"
    n.projection = proj
    n.projection_blend = 0.25
    return n

def pbr(name, tid, scale=1.0, tint=None, rough_mul=1.0, coords="Object"):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links
    bsdf = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    L.new(tc.outputs[coords], mp.inputs["Vector"])
    base = f"{ASSETS}/{tid}/{tid}_"
    d = tex(N, base + "diff_2k.jpg"); r = tex(N, base + "rough_2k.jpg", True); nn = tex(N, base + "nor_gl_2k.jpg", True)
    for t in (d, r, nn):
        L.new(mp.outputs[0], t.inputs[0])
    col = d.outputs[0]
    if tint:
        mix = N.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        L.new(col, mix.inputs[6]); mix.inputs[7].default_value = (*tint, 1)
        col = mix.outputs[2]
    L.new(col, bsdf.inputs["Base Color"])
    mr = N.new("ShaderNodeMath"); mr.operation = "MULTIPLY"; mr.inputs[1].default_value = rough_mul
    L.new(r.outputs[0], mr.inputs[0]); L.new(mr.outputs[0], bsdf.inputs["Roughness"])
    nm = N.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 1.2
    L.new(nn.outputs[0], nm.inputs["Color"]); L.new(nm.outputs[0], bsdf.inputs["Normal"])
    return m

def flat(name, color, rough=0.5, metal=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    return m

WOOD = pbr("wood", "rough_wood", 0.6, tint=(0.85, 0.7, 0.55))
WOOD_DARK = pbr("wood_dark", "rough_wood", 0.6, tint=(0.45, 0.33, 0.25))
GROUND = pbr("ground", "grass_ground", 0.18, tint=(0.95, 0.9, 0.75))
_dirt = pbr("dirt_tmp", "grass_path_3", 0.15)
def _mix_ground():
    nt = GROUND.node_tree; N = nt.nodes; L = nt.links
    out = N["Material Output"]; g_bsdf = N["Principled BSDF"]
    # copy dirt nodes into the ground tree by rebuilding a second textured BSDF
    tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (0.15,) * 3
    L.new(tc.outputs["Object"], mp.inputs[0])
    b2 = N.new("ShaderNodeBsdfPrincipled"); base = f"{ASSETS}/grass_path_3/grass_path_3_"
    d = tex(N, base + "diff_2k.jpg"); r = tex(N, base + "rough_2k.jpg", True)
    for t_ in (d, r): L.new(mp.outputs[0], t_.inputs[0])
    L.new(d.outputs[0], b2.inputs["Base Color"]); L.new(r.outputs[0], b2.inputs["Roughness"])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.08; nz.inputs["Detail"].default_value = 6
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    ramp = N.new("ShaderNodeValToRGB"); ramp.color_ramp.elements[0].position = 0.48; ramp.color_ramp.elements[1].position = 0.56
    L.new(nz.outputs["Fac"], ramp.inputs[0])
    mx = N.new("ShaderNodeMixShader"); L.new(ramp.outputs[0], mx.inputs[0])
    for _b in (g_bsdf, b2): _b.inputs["Specular IOR Level"].default_value = 0.15
    L.new(g_bsdf.outputs[0], mx.inputs[1]); L.new(b2.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], out.inputs[0])
_mix_ground()
ROCK = pbr("rock", "rock_wall_08", 0.5)
WALL = pbr("wall", "castle_wall_slates", 0.25)
IRON = flat("iron", (0.05, 0.045, 0.04), 0.45, 1.0)
ROPE = flat("rope", (0.42, 0.33, 0.2), 0.9)

def link(o):
    bpy.context.collection.objects.link(o)
    return o

def bevel(o, w=0.04):
    b = o.modifiers.new("bev", "BEVEL"); b.width = w; b.segments = 2; b.limit_method = "ANGLE"
    o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
    return o

def beam(name, p0, p1, w=0.32, h=None, mat=WOOD, parent=None):
    h = h or w
    p0, p1 = Vector(p0), Vector(p1)
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.active_object; o.name = name
    o.scale = (w, h, (p1 - p0).length)
    o.location = (p0 + p1) / 2
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference((p1 - p0).normalized())
    bpy.ops.object.transform_apply(scale=True)
    o.data.materials.append(mat); bevel(o, 0.03)
    if parent:
        o.parent = parent; o.matrix_parent_inverse = parent.matrix_world.inverted()
    return o

def band(name, loc, rot, r=0.24, parent=None):
    bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=0.025, location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = name; o.data.materials.append(IRON)
    if parent:
        o.parent = parent; o.matrix_parent_inverse = parent.matrix_world.inverted()
    return o

def rock(loc, s, mat=ROCK):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1, location=loc)
    o = bpy.context.active_object
    o.scale = (s * random.uniform(0.8, 1.3), s * random.uniform(0.8, 1.2), s * random.uniform(0.5, 0.9))
    o.rotation_euler = (random.random() * 3, random.random() * 3, random.random() * 3)
    t = bpy.data.textures.new("rn", "VORONOI"); t.noise_scale = 0.6
    d = o.modifiers.new("d", "DISPLACE"); d.texture = t; d.strength = 0.35
    o.data.materials.append(mat)
    o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
    return o

# ---------- world, light ----------
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
wn = w.node_tree.nodes; wl = w.node_tree.links
env = wn.new("ShaderNodeTexEnvironment")
env.image = bpy.data.images.load(f"{ASSETS}/sky.hdr")
mp = wn.new("ShaderNodeMapping"); tc = wn.new("ShaderNodeTexCoord")
mp.inputs["Rotation"].default_value[2] = math.radians(200)
wl.new(tc.outputs["Generated"], mp.inputs[0]); wl.new(mp.outputs[0], env.inputs[0])
wl.new(env.outputs[0], wn["Background"].inputs[0]); wn["Background"].inputs[1].default_value = 0.7
w.mist_settings.start = 30; w.mist_settings.depth = 170

bpy.ops.object.light_add(type="SUN", rotation=(math.radians(72), 0, math.radians(-120)))
sun = bpy.context.active_object.data; sun.energy = 4.5; sun.angle = math.radians(1.5)
sun.color = (1.0, 0.72, 0.45)

# ---------- terrain ----------
bpy.ops.mesh.primitive_plane_add(size=400)
g = bpy.context.active_object; g.name = "ground"
sub = g.modifiers.new("s", "SUBSURF"); sub.subdivision_type = "SIMPLE"; sub.levels = sub.render_levels = 7
sub.levels = sub.render_levels = 8
t = bpy.data.textures.new("hills", "CLOUDS"); t.noise_scale = 22
t2 = bpy.data.textures.new("bumps", "CLOUDS"); t2.noise_scale = 1.6
d2 = g.modifiers.new("d2", "DISPLACE"); d2.texture = t2; d2.strength = 0.15
g.data.materials.append(GROUND)
g.data.polygons.foreach_set("use_smooth", [True] * len(g.data.polygons))

# grass tufts on a patch around the machine (hair particles, rendered as strands)
bpy.ops.mesh.primitive_plane_add(size=130, location=(0, 0, 0.02))
gp = bpy.context.active_object; gp.name = "grass_patch"
gp.modifiers.new("s", "SUBSURF").levels = 4
d3 = gp.modifiers.new("d", "DISPLACE"); d3.texture = t2; d3.strength = 0.15
ps = gp.modifiers.new("grass", "PARTICLE_SYSTEM").particle_system.settings
ps.type = "HAIR"; ps.count = 160000; ps.hair_length = 0.22; ps.use_advanced_hair = True
ps.brownian_factor = 0.05; ps.factor_random = 0.25; ps.root_radius = 0.6; ps.tip_radius = 0.0
ps.child_type = "INTERPOLATED"; ps.rendered_child_count = 4; ps.child_length_threshold = 0.4; ps.roughness_2 = 0.05
GRASS = flat("grass", (0.32, 0.36, 0.12), 0.6)
gp.data.materials.append(GRASS); ps.material = 1
gp.show_instancer_for_render = False

# distant hills
for i in range(7):
    a = math.radians(110 + i * 24); r = random.uniform(140, 190)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1, location=(r * math.cos(a), r * math.sin(a), -6))
    h = bpy.context.active_object; h.scale = (random.uniform(40, 70), random.uniform(30, 50), random.uniform(10, 22))
    bpy.ops.object.transform_apply(scale=True)
    dd = h.modifiers.new("d", "DISPLACE"); dd.texture = t; dd.strength = 4
    h.data.materials.append(GROUND); h.data.polygons.foreach_set("use_smooth", [True] * len(h.data.polygons))

# castle on the far rise (Stirling-style curtain wall + towers)
def block(loc, size, mat=WALL):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object; o.scale = size
    bpy.ops.object.transform_apply(scale=True); o.data.materials.append(mat); bevel(o, 0.08)
    return o
cx, cy = -165, 10
bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=1, location=(cx + 5, cy + 30, -14))
_r = bpy.context.active_object; _r.scale = (45, 70, 20); bpy.ops.object.transform_apply(scale=True); _r.data.materials.append(GROUND)
_r.data.polygons.foreach_set("use_smooth", [True] * len(_r.data.polygons))
CZ = 5.5
for i in range(9):
    block((cx, cy + i * 7, 4 + CZ), (3, 7, 12))
    if i % 2 == 0:
        for k in range(3):
            block((cx, cy + i * 7 - 2.3 + k * 2.3, 10.8 + CZ), (3.2, 1.2, 1.6))
for ty in (cy - 4, cy + 30, cy + 60):
    tx = cx
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=4.2, depth=22, location=(tx, ty, 8 + CZ))
    tw = bpy.context.active_object; tw.data.materials.append(WALL)
    bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=4.8, depth=6, location=(tx, ty, 22 + CZ))
    bpy.context.active_object.data.materials.append(WOOD_DARK)

# scattered rocks and props near the machine
for i in range(40):
    a = random.random() * 6.283; r = random.uniform(6, 30)
    rock((r * math.cos(a), r * math.sin(a), -0.2), random.uniform(0.15, 0.7))
for i in range(6):  # stone ammunition
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.38, location=(4.2 + (i % 3) * 0.8, -3.2 + (i // 3) * 0.8, 0.3))
    bpy.context.active_object.data.materials.append(ROCK)
for i, (x, y) in enumerate([(-5, 3.5), (-5.8, 4.4), (-4.6, 4.6)]):
    c = block((x, y, 0.45), (0.9, 0.9, 0.9), WOOD_DARK); c.rotation_euler.z = random.random()

# ---------- trebuchet ----------
AX = 6.0  # axle height
for y in (-1.3, 1.3):
    beam(f"rail{y}", (-4.5, y, 0.2), (4.5, y, 0.2), 0.4, 0.45)
    beam(f"upA{y}", (-2.2, y, 0.3), (0, y, AX), 0.34)
    beam(f"upB{y}", (2.2, y, 0.3), (0, y, AX), 0.34)
    beam(f"brace{y}", (-3.6, y, 0.4), (-1.0, y, 3.2), 0.22)
    beam(f"brace2{y}", (3.6, y, 0.4), (1.0, y, 3.2), 0.22)
    beam(f"mid{y}", (-1.2, y, 3.0), (1.2, y, 3.0), 0.26)
    for x in (-0.25, 0.25):  # iron straps at the apex
        band(f"strap{y}{x}", (x * 2, y, AX - 0.5), (0, math.radians(90 + x * 60), 0), 0.3)
for x in (-4.0, -1.5, 1.5, 4.0):
    beam(f"cross{x}", (x, -1.5, 0.35), (x, 1.5, 0.35), 0.3)
bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.16, depth=3.4, location=(0, 0, AX), rotation=(math.radians(90), 0, 0))
bpy.context.active_object.data.materials.append(IRON)

pivot = link(bpy.data.objects.new("pivot", None)); pivot.location = (0, 0, AX)
LONG, SHORT = 9.0, 2.6
arm = beam("arm", (-SHORT, 0, AX), (LONG, 0, AX), 0.42, 0.5, parent=pivot)
for x in (-1.8, -0.6, 0.6, 2.0, 3.6, 5.4, 7.2):
    band(f"aband{x}", (x, 0, AX), (0, math.radians(90), 0), 0.36, parent=pivot)

# counterweight box, hung from the short end, kept upright
upright = link(bpy.data.objects.new("upright", None))
cw_hang = link(bpy.data.objects.new("cw_hang", None)); cw_hang.location = (-SHORT + 0.2, 0, AX)
cw_hang.parent = pivot; cw_hang.matrix_parent_inverse = pivot.matrix_world.inverted()
cr = cw_hang.constraints.new("COPY_ROTATION"); cr.target = upright
cw_parts = []
for y in (-0.55, 0.55):
    cw_parts.append(beam(f"hanger{y}", (-SHORT + 0.2, y, AX), (-SHORT + 0.2, y, AX - 2.2), 0.08, 0.14, IRON))
box_c = Vector((-SHORT + 0.2, 0, AX - 3.0))
for k in range(5):  # plank walls
    z = box_c.z - 0.8 + k * 0.34
    cw_parts.append(beam(f"pf{k}", (box_c.x - 1.1, -1.0, z), (box_c.x + 1.1, -1.0, z), 0.3, 0.12, WOOD_DARK))
    cw_parts.append(beam(f"pb{k}", (box_c.x - 1.1, 1.0, z), (box_c.x + 1.1, 1.0, z), 0.3, 0.12, WOOD_DARK))
    cw_parts.append(beam(f"pl{k}", (box_c.x - 1.0, -1.0, z), (box_c.x - 1.0, 1.0, z), 0.3, 0.12, WOOD_DARK))
    cw_parts.append(beam(f"pr{k}", (box_c.x + 1.0, -1.0, z), (box_c.x + 1.0, 1.0, z), 0.3, 0.12, WOOD_DARK))
for i in range(14):
    cw_parts.append(rock((box_c.x + random.uniform(-0.7, 0.7), random.uniform(-0.7, 0.7), box_c.z + 0.6 + random.uniform(0, 0.3)), random.uniform(0.25, 0.4)))
for o in cw_parts:
    o.parent = cw_hang; o.matrix_parent_inverse = cw_hang.matrix_world.inverted()

# sling: two ropes from the arm tip to a pouch holding the stone
tip = link(bpy.data.objects.new("tip", None)); tip.location = (LONG, 0, AX)
tip.parent = pivot; tip.matrix_parent_inverse = pivot.matrix_world.inverted()
SL = 4.2
pouch = link(bpy.data.objects.new("pouch", None)); pouch.location = (LONG, 0, AX - SL)
pouch.parent = tip; pouch.matrix_parent_inverse = tip.matrix_world.inverted()
def rope(name, a_obj, b_obj, off):
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 0.025; cu.bevel_resolution = 2
    sp = cu.splines.new("POLY"); sp.points.add(1)
    o = link(bpy.data.objects.new(name, cu)); o.data.materials.append(ROPE)
    for i, tgt in enumerate((a_obj, b_obj)):  # hooks keep the rope attached while things move
        sp.points[i].co = (*(tgt.matrix_world.translation + Vector((0, off, 0))), 1)
        h = o.modifiers.new(f"h{i}", "HOOK"); h.object = tgt; h.vertex_indices_set([i]); h.matrix_inverse = tgt.matrix_world.inverted()
    return o
bpy.context.view_layer.update()
rope("ropeA", tip, pouch, -0.18); rope("ropeB", tip, pouch, 0.18)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.4, location=(LONG, 0, AX - SL))
stone = bpy.context.active_object; stone.name = "stone"; stone.data.materials.append(ROCK)
stone.parent = pouch; stone.matrix_parent_inverse = pouch.matrix_world.inverted()

# ---------- animation (24 fps, 132 frames) ----------
def key(obj, path, frame, val, interp="BEZIER"):
    setattr(obj, path, val); obj.keyframe_insert(path, frame=frame)
    for fc in obj.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            if kp.co.x == frame:
                kp.interpolation = interp
COCK, RELEASE, TOP = math.radians(52), 70, 88   # arm angle: long end down behind
pivot.rotation_mode = "XYZ"; tip.rotation_mode = "XYZ"
key(pivot, "rotation_euler", 1, Euler((0, COCK, 0)))
key(pivot, "rotation_euler", RELEASE, Euler((0, COCK, 0)), "CUBIC")
key(pivot, "rotation_euler", TOP, Euler((0, math.radians(-72), 0)))
key(pivot, "rotation_euler", 104, Euler((0, math.radians(-58), 0)))
key(pivot, "rotation_euler", 132, Euler((0, math.radians(-64), 0)))
# sling whips round past the arm
key(tip, "rotation_euler", 1, Euler((0, -COCK, 0)))
key(tip, "rotation_euler", RELEASE + 4, Euler((0, -COCK + math.radians(20), 0)))
key(tip, "rotation_euler", TOP - 2, Euler((0, math.radians(-200), 0)))
key(tip, "rotation_euler", 132, Euler((0, math.radians(-150), 0)))
# stone leaves the pouch at TOP-3 and flies toward the castle
REL = TOP - 3
sc.frame_set(REL); bpy.context.view_layer.update()
p0 = stone.matrix_world.translation.copy()
stone.parent = None; stone.matrix_world.translation = p0
for f in range(1, REL + 1):
    sc.frame_set(f); bpy.context.view_layer.update()
    stone.location = pouch.matrix_world.translation; stone.keyframe_insert("location", frame=f)
v = Vector((-1.0, 0.12, 0.5)).normalized() * 1.6  # metres per frame
for f in range(REL + 1, 133, 2):
    tt = f - REL
    stone.location = p0 + v * tt + Vector((0, 0, -0.012 * tt * tt)); stone.keyframe_insert("location", frame=f)

# ---------- camera: crane in low, settle, then follow the throw ----------
cam_d = bpy.data.cameras.new("cam"); cam = link(bpy.data.objects.new("cam", cam_d)); sc.camera = cam
cam_d.dof.use_dof = True; cam_d.dof.aperture_fstop = 5.6
cam_d.sensor_width = 36
aim = link(bpy.data.objects.new("aim", None))
tr = cam.constraints.new("TRACK_TO"); tr.target = aim; tr.track_axis = "TRACK_NEGATIVE_Z"; tr.up_axis = "UP_Y"
focus = link(bpy.data.objects.new("focus", None)); focus.location = (0, 0, 3.5); cam_d.dof.focus_object = focus
for f, loc, a, lens in [
    (1,   (16, -9, 0.9),  (2.0, 0, 1.2), 24),
    (40,  (13, -12, 2.6), (0, 0, 3.5),   28),
    (70,  (12.5, -13.5, 3.2), (-1.0, 0, 4.0), 30),
    (92,  (11, -14.5, 4.2), (1.0, 6, 9.0), 32),
    (132, (9, -15.5, 5.0), (-6, 28, 12.0), 40),
]:
    cam.location = loc; cam.keyframe_insert("location", frame=f)
    aim.location = a; aim.keyframe_insert("location", frame=f)
    cam_d.lens = lens; cam_d.keyframe_insert("lens", frame=f)
for fc in cam.animation_data.action.fcurves:  # subtle handheld drift
    m = fc.modifiers.new("NOISE"); m.scale = 40; m.strength = 0.06; m.phase = random.random() * 10

# ---------- render ----------
sc.render.engine = "CYCLES"
cy = sc.cycles; cy.device = "CPU"; cy.samples = 40; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.03
cy.use_denoising = True; cy.denoiser = "OPENIMAGEDENOISE"
cy.max_bounces = 4; cy.diffuse_bounces = 2; cy.glossy_bounces = 2; cy.transmission_bounces = 2
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.4
sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
sc.render.resolution_percentage = RES
sc.view_settings.exposure = -0.35; sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
sc.view_layers[0].use_pass_mist = True
sc.use_nodes = True
cn = sc.node_tree.nodes; cl = sc.node_tree.links
for n in list(cn):
    cn.remove(n)
rl = cn.new("CompositorNodeRLayers"); comp = cn.new("CompositorNodeComposite")
mix = cn.new("CompositorNodeMixRGB"); mix.blend_type = "MIX"; mix.inputs[2].default_value = (0.86, 0.74, 0.62, 1)
fac = cn.new("CompositorNodeMath"); fac.operation = "MULTIPLY"; fac.inputs[1].default_value = 0.5
cl.new(rl.outputs["Mist"], fac.inputs[0]); cl.new(fac.outputs[0], mix.inputs[0])
cl.new(rl.outputs["Image"], mix.inputs[1]); cl.new(mix.outputs[0], comp.inputs[0])
sc.render.image_settings.file_format = "PNG"
sc.render.filepath = os.path.join(OUT, "f_####")
sc.frame_start, sc.frame_end = F0, F1
bpy.ops.render.render(animation=True)
