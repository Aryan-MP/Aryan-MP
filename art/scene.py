"""The cover picture, rendered with Blender (pip install bpy, Python 3.13).

    python scene.py hero-alive|hero-dead|hero-phone-alive|hero-phone-dead <out.png> [width height samples]
"""
import math
import os
import random
import sys

import bpy  # first: it makes the other modules importable
import bmesh
import numpy as np
from mathutils import Vector

C = bpy.context
D = bpy.data
GLOW = (1.0, 0.62, 0.16)     # the light in the box
EYE = (0.72, 0.95, 0.10)


# ---------- small helpers ----------
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = C.scene
    s.render.engine = "CYCLES"
    p = C.preferences.addons["cycles"].preferences
    p.compute_device_type = "METAL"
    p.get_devices()
    for d in p.devices:
        d.use = d.type == "METAL"
    s.cycles.device = "GPU"
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 8
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    w = D.worlds.new("w")
    s.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background") or w.node_tree.nodes.new("ShaderNodeBackground")
    bg.inputs[0].default_value = (0.02, 0.025, 0.04, 1)
    bg.inputs[1].default_value = 0.25
    return s


def material(name, color=(0.8, 0.8, 0.8), rough=0.5, metal=0.0, emit=None, power=0.0, sheen=0.0, coat=0.0, glass=False):
    m = D.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Sheen Weight"].default_value = sheen
    b.inputs["Coat Weight"].default_value = coat
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = power
    if glass:
        b.inputs["Transmission Weight"].default_value = 1
        b.inputs["IOR"].default_value = 1.45
    return m


def cardboard():
    """Brown board: fine fibres, faint corrugation, slightly uneven colour."""
    m = material("card", (0.42, 0.25, 0.12), 0.85)
    t = m.node_tree
    n, l = t.nodes, t.links
    b = n["Principled BSDF"]
    co = n.new("ShaderNodeTexCoord")
    fib = n.new("ShaderNodeTexNoise")
    fib.inputs["Scale"].default_value = 90
    fib.inputs["Detail"].default_value = 8
    sq = n.new("ShaderNodeMapping")
    sq.inputs["Scale"].default_value = (0.25, 1, 1)
    l.new(co.outputs["Object"], sq.inputs[0])
    l.new(sq.outputs[0], fib.inputs["Vector"])
    blot = n.new("ShaderNodeTexNoise")
    blot.inputs["Scale"].default_value = 2.2
    l.new(co.outputs["Object"], blot.inputs["Vector"])
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.3
    ramp.color_ramp.elements[0].color = (0.27, 0.145, 0.06, 1)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (0.50, 0.31, 0.155, 1)
    mix = n.new("ShaderNodeMath")
    mix.operation = "MULTIPLY_ADD"
    mix.inputs[1].default_value = 0.55
    l.new(fib.outputs[0], mix.inputs[0])
    half = n.new("ShaderNodeMath")
    half.operation = "MULTIPLY"
    half.inputs[1].default_value = 0.45
    l.new(blot.outputs[0], half.inputs[0])
    l.new(half.outputs[0], mix.inputs[2])
    l.new(mix.outputs[0], ramp.inputs[0])
    l.new(ramp.outputs[0], b.inputs["Base Color"])
    wave = n.new("ShaderNodeTexWave")
    wave.inputs["Scale"].default_value = 9
    wave.bands_direction = "X"
    l.new(co.outputs["Object"], wave.inputs["Vector"])
    add = n.new("ShaderNodeMath")
    add.operation = "MULTIPLY_ADD"
    add.inputs[1].default_value = 0.25
    l.new(wave.outputs[1], add.inputs[0])
    l.new(fib.outputs[0], add.inputs[2])
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.22
    bump.inputs["Distance"].default_value = 0.02
    l.new(add.outputs[0], bump.inputs["Height"])
    l.new(bump.outputs[0], b.inputs["Normal"])
    return m


def add(obj, mat=None, smooth=False):
    if mat:
        obj.data.materials.append(mat)
    if smooth:
        for p in obj.data.polygons:
            p.use_smooth = True
    return obj


def slab(name, size, loc, mat, rot=(0, 0, 0), bevel=0.008, pivot=(0, 0, 0)):
    """A board; pivot moves the mesh relative to the point it turns around."""
    me = D.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0] + pivot[0], v.co.y * size[1] + pivot[1], v.co.z * size[2] + pivot[2]))
    bm.to_mesh(me)
    o = D.objects.new(name, me)
    C.collection.objects.link(o)
    o.location, o.rotation_euler = loc, rot
    if bevel:
        mod = o.modifiers.new("b", "BEVEL")
        mod.width, mod.segments = bevel, 2
    return add(o, mat)


def ball(loc, r, mat, scale=(1, 1, 1), seg=48, parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=r, location=loc)
    o = C.object
    o.scale = scale
    o.parent = parent
    return add(o, mat, True)


def tube(points, r, mat, cyclic=False, parent=None):
    cu = D.curves.new("t", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth, cu.bevel_resolution = r, 6
    cu.resolution_u = 16
    sp = cu.splines.new("NURBS")
    sp.points.add(len(points) - 1)
    for p, c in zip(sp.points, points):
        p.co = (*c, 1)
    sp.use_endpoint_u = not cyclic
    sp.use_cyclic_u = cyclic
    sp.order_u = 4
    o = D.objects.new("t", cu)
    C.collection.objects.link(o)
    cu.materials.append(mat)
    o.parent = parent
    return o


def area(loc, target, size, power, color=(1, 1, 1), size_y=None):
    li = D.lights.new("a", "AREA")
    li.energy, li.color, li.size = power, color, size
    if size_y:
        li.shape, li.size_y = "RECTANGLE", size_y
    o = D.objects.new("a", li)
    C.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    o.visible_camera = False
    return o


def point(loc, power, color, r=0.1):
    li = D.lights.new("p", "POINT")
    li.energy, li.color, li.shadow_soft_size = power, color, r
    o = D.objects.new("p", li)
    C.collection.objects.link(o)
    o.location = loc
    o.visible_camera = False
    return o


def camera(loc, target, lens, shift=(0, 0), fstop=None, focus=None):
    cam = D.cameras.new("c")
    cam.lens = lens
    cam.shift_x, cam.shift_y = shift
    if fstop:
        cam.dof.use_dof = True
        cam.dof.aperture_fstop = fstop
        cam.dof.focus_distance = (Vector(focus) - Vector(loc)).length
    o = D.objects.new("c", cam)
    C.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    C.scene.camera = o
    return o


def words(body, size, loc, rot, mat, font, align="CENTER", space=1.0):
    cu = D.curves.new("w", "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y = body, size, align, "CENTER"
    cu.font = D.fonts.load(font)
    cu.extrude = 0.0008
    cu.space_character = space
    o = D.objects.new("w", cu)
    C.collection.objects.link(o)
    o.location, o.rotation_euler = loc, rot
    cu.materials.append(mat)
    return o


# ---------- the things ----------
def floor(rough=0.32):
    m = material("floor", (0.010, 0.010, 0.012), rough)
    bpy.ops.mesh.primitive_plane_add(size=60)
    ground = add(C.object, m)
    w = C.scene.world.node_tree.nodes["Background"]
    w.inputs[0].default_value, w.inputs[1].default_value = (0, 0, 0, 1), 0
    li = area((0.3, 1.2, 5.5), (0, 0.2, 0), 3.2, 46, (0.86, 0.90, 1.0))
    li.data.spread = math.radians(95)
    col = D.collections.new("ground")
    col.objects.link(ground)
    li.light_linking.receiver_collection = col
    return ground


def box(w=2.0, d=1.6, h=1.25, flaps=(118, 128, 112, 124), card=None):
    """An open carton standing on the floor, front towards -Y. Flap angles in degrees: front, back, left, right."""
    t = 0.028
    card = card or cardboard()
    slab("front", (w, t, h), (0, -d / 2, h / 2), card)
    slab("back", (w, t, h), (0, d / 2, h / 2), card)
    slab("left", (t, d, h), (-w / 2, 0, h / 2), card)
    slab("right", (t, d, h), (w / 2, 0, h / 2), card)
    slab("bottom", (w, d, t), (0, 0, t), card)
    f = d * 0.46
    r = [math.radians(a) for a in flaps]
    # each flap is hinged on its edge; 0 = closed, 90 = straight up, more = folded outwards
    slab("ff", (w * 0.985, f, t), (0, -d / 2, h), card, (r[0], 0, 0), pivot=(0, f / 2, 0))
    slab("fb", (w * 0.985, f, t), (0, d / 2, h), card, (-r[1], 0, 0), pivot=(0, -f / 2, 0))
    slab("fl", (f, d * 0.97, t), (-w / 2, 0, h), card, (0, -r[2], 0), pivot=(f / 2, 0, 0))
    slab("fr", (f, d * 0.97, t), (w / 2, 0, h), card, (0, r[3], 0), pivot=(-f / 2, 0, 0))
    return card


def cat(loc=(0, 0, 0), scale=1.0, yaw=0.0, tilt=0.0, hair=True, left="alive", right="dead"):
    """A black cat's head and shoulders. Shapes are joined with a voxel remesh, then get fur."""
    rig = D.objects.new("cat", None)
    C.collection.objects.link(rig)

    parts = []

    def blob(loc, r, s=(1, 1, 1), rot=(0, 0, 0)):
        o = ball(loc, r, None, s, 32)
        o.rotation_euler = rot
        parts.append(o)

    blob((0, 0.02, 0.0), 0.5, (1.08, 0.88, 0.82))                 # skull
    blob((0, -0.04, -0.13), 0.42, (1.20, 0.90, 0.62))        # cheeks
    blob((-0.082, -0.455, -0.165), 0.118, (1.05, 0.95, 0.80))   # muzzle
    blob((0.082, -0.455, -0.165), 0.118, (1.05, 0.95, 0.80))
    blob((0, -0.42, -0.25), 0.09, (1, 0.8, 0.7))             # chin
    blob((0, -0.40, -0.06), 0.085, (0.8, 0.9, 1.2))          # bridge of the nose
    blob((0, 0.12, -0.62), 0.42, (0.98, 0.85, 1.2))          # neck
    blob((0, 0.18, -1.15), 0.60, (1.05, 0.85, 1.0))          # chest
    for s in (-1, 1):                                        # front legs and paws on the edge of the box
        blob((s * 0.36, -0.30, -0.66), 0.17, (0.9, 1.5, 0.9), (0.45, 0, 0))
        blob((s * 0.37, -0.62, -0.42), 0.135, (1.05, 1.5, 0.80))
        blob((s * 0.37, -0.80, -0.44), 0.145, (1.12, 1.0, 0.82))
        for k in (-1, 0, 1):
            blob((s * 0.37 + k * 0.085, -0.895 + 0.02 * abs(k), -0.475), 0.062, (0.85, 1.0, 1.0))
    for s in (-1, 1):                                        # ears: thin curved shells
        me = D.meshes.new("ear")
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=0.25, radius2=0.035, depth=0.44)
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=3)
        for v in bm.verts:
            v.co.y *= 0.46
            k = (v.co.z + 0.22) / 0.44
            v.co.y += 0.05 * k * k
            if v.co.y < 0:                                    # hollow front
                v.co.y *= 0.12
        bm.to_mesh(me)
        e = D.objects.new("ear", me)
        C.collection.objects.link(e)
        e.location = (s * 0.30, 0.02, 0.455)
        e.rotation_euler = (math.radians(-6), s * math.radians(21), s * math.radians(-16))
        parts.append(e)
    for o in parts:
        o.select_set(True)
    C.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    body = C.object
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    m = body.modifiers.new("r", "REMESH")
    m.mode, m.voxel_size = "VOXEL", 0.014
    m = body.modifiers.new("s", "SMOOTH")
    m.factor, m.iterations = 0.5, 9
    bpy.ops.object.modifier_apply(modifier="r")
    bpy.ops.object.modifier_apply(modifier="s")
    # sockets, so the eyes sit in the head and not on it
    for v in body.data.vertices:
        for s in (-1, 1):
            d = (v.co - Vector((s * 0.205, -0.43, 0.045))).length
            if d < 0.17:
                v.co.y += 0.055 * (1 - (d / 0.17) ** 2)
    skin = material("skin", (0.006, 0.006, 0.007), 0.55, sheen=0.15)
    add(body, skin, True)
    body.parent = rig

    if hair:
        fur = D.materials.new("fur")
        fur.use_nodes = True
        nt = fur.node_tree
        nt.nodes.clear()
        h = nt.nodes.new("ShaderNodeBsdfHairPrincipled")
        h.parametrization = "MELANIN"
        h.inputs["Melanin"].default_value = 0.97
        h.inputs["Melanin Redness"].default_value = 0.35
        h.inputs["Roughness"].default_value = 0.28
        h.inputs["Radial Roughness"].default_value = 0.45
        o = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(h.outputs[0], o.inputs[0])
        grow(body, fur, rig)

    # eyes
    dark = material("pupil", (0, 0, 0), 0.1)
    for s, state in ((-1, left), (1, right)):
        c = Vector((s * 0.205, -0.375, 0.045))
        on = state == "alive"
        white = material(f"eye{s}", (0.02, 0.03, 0.0) if on else (0.01, 0.01, 0.01), 0.12, coat=1.0)
        if on:
            iris(white, s)
        ball(c, 0.112, white, (1, 0.72, 0.92), 64, rig)
        if state == "dead":
            bone = material("bone", (0.9, 0.84, 0.7), 0.4, emit=(1, 0.88, 0.66), power=0.9)
            for a in (-1, 1):
                k = 0.052
                tube([(c.x - k, c.y - 0.092, c.z - a * k), (c.x, c.y - 0.100, c.z), (c.x + k, c.y - 0.092, c.z + a * k)],
                     0.0125, bone, parent=rig)
    ball((0, -0.535, -0.088), 0.034, material("nose", (0.05, 0.022, 0.018), 0.35), (1.25, 0.6, 0.8), 32, rig)

    # wire glasses
    wire = material("wire", (0.83, 0.62, 0.34), 0.18, metal=1.0)
    lens = material("lens", (1, 1, 1), 0.0, glass=True)
    lens.node_tree.nodes["Principled BSDF"].inputs["IOR"].default_value = 1.08
    R = 0.178
    for s in (-1, 1):
        cx, cy, cz = s * 0.212, -0.545, 0.045
        bpy.ops.mesh.primitive_torus_add(location=(cx, cy, cz), rotation=(math.pi / 2, 0, s * 0.10),
                                         major_radius=R, minor_radius=0.0115, major_segments=128, minor_segments=16)
        o = add(C.object, wire, True)
        o.parent = rig
        tube([(cx + s * R * 0.98, cy + 0.01, cz + 0.03), (s * 0.47, -0.42, 0.09), (s * 0.53, -0.1, 0.13), (s * 0.50, 0.1, 0.10)],
             0.009, wire, parent=rig)
    tube([(-0.040, -0.560, 0.075), (-0.02, -0.582, 0.100), (0.02, -0.582, 0.100), (0.040, -0.560, 0.075)], 0.0105, wire, parent=rig)

    # whiskers
    wh = material("whisker", (0.9, 0.88, 0.82), 0.3)
    rnd = random.Random(4)
    for s in (-1, 1):
        for i in range(5):
            z = -0.13 - 0.030 * i
            L = 0.50 + rnd.uniform(-0.06, 0.08)
            rise = 0.10 - 0.055 * i
            tube([(s * 0.13, -0.50, z), (s * (0.13 + L * 0.5), -0.53, z + rise * 0.9), (s * (0.13 + L), -0.44, z + rise * 0.7 - 0.04)],
                 0.0021, wh, parent=rig)
    rig.location, rig.scale = loc, (scale,) * 3
    rig.rotation_euler = (tilt, 0, yaw)
    return rig


def grow(body, mat, rig, count=330_000, points=6):
    """Fur, strand by strand: away from the nose on the head, down on the chest, forward on the paws."""
    rng = np.random.default_rng(7)
    me = body.data
    me.calc_loop_triangles()
    nv, nt = len(me.vertices), len(me.loop_triangles)
    co = np.empty(nv * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    no = np.empty(nv * 3, np.float32); me.vertices.foreach_get("normal", no); no = no.reshape(-1, 3)
    tr = np.empty(nt * 3, np.int32); me.loop_triangles.foreach_get("vertices", tr); tr = tr.reshape(-1, 3)
    a, b, c = co[tr[:, 0]], co[tr[:, 1]], co[tr[:, 2]]
    size = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    size[a[:, 2] < -1.0] = 0                                   # never seen
    f = rng.choice(nt, count, p=size / size.sum())
    u, v = rng.random((2, count, 1)).astype(np.float32)
    flip = u + v > 1
    u, v = np.where(flip, 1 - u, u), np.where(flip, 1 - v, v)
    P = a[f] * (1 - u - v) + b[f] * u + c[f] * v
    N = no[tr[f, 0]] * (1 - u - v) + no[tr[f, 1]] * u + no[tr[f, 2]] * v
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    x, y, z = P.T
    eye = np.minimum(*(np.linalg.norm(P - np.array([s * 0.205, -0.42, 0.045]), axis=1) for s in (-1, 1)))
    nose = np.linalg.norm(P - np.array([0, -0.53, -0.09]), axis=1)
    keep = (eye > 0.112) & (nose > 0.05)
    P, N, x, y, z, eye, nose = (q[keep] for q in (P, N, x, y, z, eye, nose))
    n = len(P)
    flow = P - np.array([0, -0.56, -0.03])
    flow[z < -0.33] = (0, 0.1, -1)
    paw = (y < -0.45) & (z < -0.28)
    flow[paw] = (0, -1, -0.5)
    ear = z > 0.40
    flow[ear] = (0, 0.25, 1)
    flow -= (flow * N).sum(1, keepdims=True) * N
    flow /= np.linalg.norm(flow, axis=1, keepdims=True) + 1e-6
    length = 0.030 + 0.050 * np.clip((nose - 0.10) / 0.45, 0, 1)
    length[(z < -0.33) & ~paw] = 0.135
    length[paw] = 0.026
    length[ear] = 0.030
    cheek = (np.abs(x) > 0.38) & (z < 0.02) & (z > -0.36)
    length[cheek] = 0.115
    length *= rng.uniform(0.65, 1.2, n)
    # neighbours lean the same way, which makes soft tufts
    cell = np.floor(P / 0.030).astype(np.int64)
    h = (cell @ np.array([73856093, 19349663, 83492791])) % 4096
    lean = rng.normal(0, 0.24, (4096, 3))[h] + rng.normal(0, 0.10, (n, 3))
    k = np.linspace(0, 1, points, dtype=np.float32)[None, :, None]
    L = length[:, None, None]
    lift = 0.46
    line = (N * lift)[:, None] * (k - 0.42 * k ** 2) + (flow + lean)[:, None] * (0.35 * k + 0.62 * k ** 2)
    pts = P[:, None] + line * L
    cu = D.hair_curves.new("fur")
    cu.add_curves([points] * n)
    cu.attributes["position"].data.foreach_set("vector", pts.astype(np.float32).ravel())
    rad = cu.attributes.get("radius") or cu.attributes.new("radius", "FLOAT", "POINT")
    rad.data.foreach_set("value", np.tile(0.00145 * (1 - 0.88 * k[0, :, 0] ** 1.5), n).astype(np.float32))
    cu.materials.append(mat)
    o = D.objects.new("fur", cu)
    C.collection.objects.link(o)
    o.parent = rig


def iris(m, s):
    """Slit pupil, bright ring, darker rim; slightly lit from inside."""
    t = m.node_tree
    n, l = t.nodes, t.links
    b = n["Principled BSDF"]
    co = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(co.outputs["Object"], sep.inputs[0])

    def op(kind, a, b_=None):
        x = n.new("ShaderNodeMath")
        x.operation = kind
        for i, v in enumerate((a, b_)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                x.inputs[i].default_value = v
            else:
                l.new(v, x.inputs[i])
        return x.outputs[0]

    X, Z = op("DIVIDE", sep.outputs[0], 0.112), op("DIVIDE", sep.outputs[2], 0.112)
    slit = op("ADD", op("POWER", op("ABSOLUTE", op("DIVIDE", X, 0.20)), 2.0), op("POWER", op("ABSOLUTE", op("DIVIDE", Z, 0.80)), 2.0))
    r = op("SQRT", op("ADD", op("MULTIPLY", X, X), op("MULTIPLY", Z, Z)))
    ramp = n.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.15, (0.95, 0.85, 0.10, 1)
    e[1].position, e[1].color = 1.0, (0.03, 0.07, 0.0, 1)
    mid = ramp.color_ramp.elements.new(0.62)
    mid.color = (0.50, 0.72, 0.05, 1)
    l.new(r, ramp.inputs[0])
    noise = n.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 40
    l.new(co.outputs["Object"], noise.inputs["Vector"])
    mixc = n.new("ShaderNodeMix")
    mixc.data_type = "RGBA"
    edge = n.new("ShaderNodeMapRange")
    edge.inputs["From Min"].default_value, edge.inputs["From Max"].default_value = 0.88, 1.12
    l.new(slit, edge.inputs["Value"])
    l.new(edge.outputs[0], mixc.inputs["Factor"])
    mixc.inputs[6].default_value = (0, 0, 0, 1)
    l.new(ramp.outputs[0], mixc.inputs[7])
    l.new(mixc.outputs[2], b.inputs["Base Color"])
    l.new(mixc.outputs[2], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 1.1


# ---------- the pictures ----------
FONT = os.environ.get("BOX_FONT", "JetBrainsMono.ttf")  # the print on the box


def only(light, *skip):
    """Let a light reach everything except the given objects."""
    col = D.collections.new("lit")
    for o in C.scene.collection.all_objects:
        if o not in skip and o.type in ("MESH", "CURVE", "CURVES", "FONT"):
            col.objects.link(o)
    light.light_linking.receiver_collection = col


def hero(phone=False, left="alive", right="dead"):
    ground = floor(0.30)
    w, d, h = 2.1, 1.7, 1.12
    box(w, d, h, (187, 109, 150, 145))
    carton = [o for o in C.collection.objects if o is not ground]
    cat((0, 0.02, h + 0.55), 1.2, yaw=math.radians(-7), tilt=math.radians(4), left=left, right=right)
    ink = material("ink", (0.035, 0.016, 0.008), 0.8)
    words("DO NOT OBSERVE", 0.15, (0, -d / 2 - 0.0165, h * 0.36), (math.pi / 2, 0, 0), ink, FONT, space=1.06)
    # the light in the box: the only warm one
    area((0, 0, 0.12), (0, 0, 5), 1.35, 300, GLOW)
    area((0, -0.74, h - 0.16), (0, -0.30, h + 0.7), 1.5, 34, GLOW, 0.08)
    area((0, 0.70, h - 0.10), (0, 0.9, h + 0.8), 1.7, 30, GLOW, 0.06)
    # cold edges, so black fur stands out from black
    for loc, power, size in (((-3.2, 2.9, 4.2), 620, 1.3), ((3.6, 2.6, 3.6), 520, 1.1), ((0, 3.5, 5.0), 380, 1.6)):
        only(area(loc, (0, 0, 1.6), size, power, (0.66, 0.79, 1.0)), ground, *carton)
        only(area(loc, (0, 0, 1.0), size, power * 0.16, (0.84, 0.88, 1.0)), ground)
    # a little front light for the face and the carton
    only(area((-3.0, -4.6, 3.4), (0, 0, 1.2), 1.8, 135, (1.0, 0.89, 0.77)), ground)
    if phone:
        camera((-0.25, -8.6, 2.5), (0, 0, 1.18), 62, shift=(0, 0.155), fstop=2.8, focus=(0, -0.6, 1.7))
    else:
        camera((-0.5, -8.6, 2.45), (0, 0, 1.235), 45.5, shift=(-0.212, 0.0), fstop=2.8, focus=(0, -0.6, 1.7))


def main():
    name, out = sys.argv[1:3]
    w, h, samples = (int(x) for x in (sys.argv[3:6] or (900, 450, 48)))
    s = reset()
    s.render.resolution_x, s.render.resolution_y, s.cycles.samples = w, h, samples
    if name.startswith("hero"):
        hero("phone" in name, *{"alive": ("alive", "alive"), "dead": ("dead", "dead")}.get(name.split("-")[-1], ("alive", "dead")))
    s.render.filepath = out
    s.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
