import math
import bpy
from mathutils import Vector

# Clear existing objects in scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)


def create_revolute_mesh(name, profile_points, segments=64, closed=False):
    """Generates a smooth 3D mesh by revolving a 2D profile (r, z) around the Z axis."""
    n_pts = len(profile_points)
    verts = []
    grid_indices = []

    center_vert_map = {}

    for j, (r, z) in enumerate(profile_points):
        if abs(r) < 1e-5:
            if j not in center_vert_map:
                center_vert_map[j] = len(verts)
                verts.append((0.0, 0.0, z))

    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        ring = []
        for j, (r, z) in enumerate(profile_points):
            if abs(r) < 1e-5:
                ring.append(center_vert_map[j])
            else:
                idx = len(verts)
                verts.append((r * cos_a, r * sin_a, z))
                ring.append(idx)
        grid_indices.append(ring)

    faces = []
    n_steps = n_pts if closed else (n_pts - 1)

    for i in range(segments):
        next_i = (i + 1) % segments
        for j in range(n_steps):
            next_j = (j + 1) % n_pts

            v0 = grid_indices[i][j]
            v1 = grid_indices[next_i][j]
            v2 = grid_indices[next_i][next_j]
            v3 = grid_indices[i][next_j]

            unique_v = []
            for v in (v0, v1, v2, v3):
                if v not in unique_v:
                    unique_v.append(v)

            if len(unique_v) == 4:
                faces.append((v0, v1, v2, v3))
            elif len(unique_v) == 3:
                faces.append(tuple(unique_v))

    mesh = bpy.data.meshes.new(name + "_mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def create_cylinder_mesh(name, p1, p2, radius=0.008, segments=16):
    """Creates a cylindrical tube between two 3D points."""
    v1 = Vector(p1)
    v2 = Vector(p2)
    axis = (v2 - v1).normalized()

    up = Vector((0, 0, 1))
    if abs(axis.dot(up)) > 0.99:
        up = Vector((1, 0, 0))
    right = axis.cross(up).normalized()
    up = right.cross(axis).normalized()

    verts = []
    bot_indices = []
    top_indices = []

    for i in range(segments):
        ang = 2.0 * math.pi * i / segments
        off = (right * math.cos(ang) + up * math.sin(ang)) * radius
        bot_indices.append(len(verts))
        verts.append((v1 + off).to_tuple())
        top_indices.append(len(verts))
        verts.append((v2 + off).to_tuple())

    faces = []
    for i in range(segments):
        ni = (i + 1) % segments
        b0 = bot_indices[i]
        b1 = bot_indices[ni]
        t0 = top_indices[i]
        t1 = top_indices[ni]
        faces.append((b0, b1, t1, t0))

    faces.append(tuple(reversed(bot_indices)))
    faces.append(tuple(top_indices))

    mesh = bpy.data.meshes.new(name + "_mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def create_hex_bolt(name, center, radius=0.006, height=0.005):
    """Creates hardware hex bolt detail with underlying washer."""
    cx, cy, cz = center
    verts = []
    faces = []

    # Washer base
    w_r = radius * 1.4
    w_h = 0.002
    w_bot = []
    w_top = []
    for i in range(16):
        ang = 2.0 * math.pi * i / 16
        x = cx + w_r * math.cos(ang)
        y = cy + w_r * math.sin(ang)
        w_bot.append(len(verts))
        verts.append((x, y, cz))
        w_top.append(len(verts))
        verts.append((x, y, cz + w_h))

    for i in range(16):
        ni = (i + 1) % 16
        faces.append((w_bot[i], w_bot[ni], w_top[ni], w_top[i]))
    faces.append(tuple(reversed(w_bot)))
    faces.append(tuple(w_top))

    # Hex Head
    bz = cz + w_h
    b_bot = []
    b_top = []
    for i in range(6):
        ang = 2.0 * math.pi * i / 6 + math.pi / 6
        x = cx + radius * math.cos(ang)
        y = cy + radius * math.sin(ang)
        b_bot.append(len(verts))
        verts.append((x, y, bz))
        b_top.append(len(verts))
        verts.append((x, y, bz + height))

    for i in range(6):
        ni = (i + 1) % 6
        faces.append((b_bot[i], b_bot[ni], b_top[ni], b_top[i]))
    faces.append(tuple(reversed(b_bot)))
    faces.append(tuple(b_top))

    mesh = bpy.data.meshes.new(name + "_mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


# -------------------------------------------------------------
# 1. PEDESTAL BASE & CENTRAL STEM PROFILE
# -------------------------------------------------------------
stem_profile = [
    (0.0, 0.0),         # Center bottom
    (0.240, 0.0),       # Base outer flat edge
    (0.245, 0.003),     # Soft bottom lip curve
    (0.245, 0.010),     # Base outer vertical rim
    (0.240, 0.016),     # Smooth flare transition start
]

# Curved flare tapering from base rim into slender stem
n_flare = 28
for i in range(1, n_flare):
    t = i / float(n_flare)
    z = 0.016 + (0.22 - 0.016) * t
    w = (1.0 - t) ** 3.0
    r = 0.030 + (0.240 - 0.030) * w
    stem_profile.append((r, z))

# Slender central shaft rising with elegant waist taper
n_shaft = 30
for i in range(n_shaft + 1):
    t = i / float(n_shaft)
    z = 0.22 + (0.95 - 0.22) * t
    r = 0.030 - 0.005 * math.sin(t * math.pi) + 0.002 * (t - 0.5)
    stem_profile.append((r, z))

# Upper trumpet flare out to table mount flange
n_top_flare = 16
for i in range(1, n_top_flare + 1):
    t = i / float(n_top_flare)
    z = 0.95 + (1.03 - 0.95) * t
    r = 0.029 + (0.120 - 0.029) * (t ** 2.0)
    stem_profile.append((r, z))

# Flange plate top rim & center
stem_profile.extend([
    (0.120, 1.040),
    (0.0, 1.040)
])

stem_obj = create_revolute_mesh("Pedestal_Stem", stem_profile, segments=64, closed=False)


# -------------------------------------------------------------
# 2. CIRCULAR TABLETOP PROFILE
# -------------------------------------------------------------
top_profile = [
    (0.0, 1.040),       # Center bottom mount point
    (0.300, 1.040),     # Flat underside
    (0.340, 1.045),     # Undercut bevel start
    (0.350, 1.050),     # Bottom edge outer lip
    (0.350, 1.072),     # Vertical outer rim edge
    (0.345, 1.078),     # Beveled top corner
    (0.335, 1.080),     # Upper surface edge
    (0.0, 1.080)        # Top surface center
]

tabletop_obj = create_revolute_mesh("Tabletop", top_profile, segments=64, closed=False)


# -------------------------------------------------------------
# 3. FOOTREST RING & STEM ATTACHMENT COLLAR
# -------------------------------------------------------------
# Footrest tubular ring profile
footrest_ring_profile = []
r_ring_center = 0.21
z_ring_center = 0.30
r_ring_tube = 0.012
n_ring_pts = 24

for i in range(n_ring_pts):
    ang = 2.0 * math.pi * i / n_ring_pts
    r = r_ring_center + r_ring_tube * math.cos(ang)
    z = z_ring_center + r_ring_tube * math.sin(ang)
    footrest_ring_profile.append((r, z))

footrest_ring_obj = create_revolute_mesh("Footrest_Ring", footrest_ring_profile, segments=64, closed=True)

# Stem collar profile for footrest attachment
collar_profile = [
    (0.029, 0.285),
    (0.037, 0.290),
    (0.039, 0.300),
    (0.037, 0.310),
    (0.029, 0.315)
]
stem_collar_obj = create_revolute_mesh("Footrest_Stem_Collar", collar_profile, segments=48, closed=False)


# -------------------------------------------------------------
# 4. RADIAL FOOTREST SUPPORT STRUTS & CLAMPS
# -------------------------------------------------------------
struts = []
clamps = []
num_struts = 4

for i in range(num_struts):
    angle = (2.0 * math.pi * i) / num_struts
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)

    p_start = (0.036 * cos_a, 0.036 * sin_a, 0.30)
    p_end = (0.198 * cos_a, 0.198 * sin_a, 0.30)

    strut_obj = create_cylinder_mesh(f"Strut_{i+1}", p_start, p_end, radius=0.007, segments=16)
    struts.append(strut_obj)

    # Outer sleeve clamp at footrest connection
    cx = 0.208 * cos_a
    cy = 0.208 * sin_a
    tangent = Vector((-sin_a, cos_a, 0)).normalized()
    p_c1 = Vector((cx, cy, 0.30)) - tangent * 0.014
    p_c2 = Vector((cx, cy, 0.30)) + tangent * 0.014
    clamp_obj = create_cylinder_mesh(f"Clamp_{i+1}", p_c1, p_c2, radius=0.015, segments=16)
    clamps.append(clamp_obj)


# -------------------------------------------------------------
# 5. MOUNTING HARDWARE (HEX BOLTS)
# -------------------------------------------------------------
bolts = []
num_bolts = 6
for i in range(num_bolts):
    b_ang = (2.0 * math.pi * i) / num_bolts
    bx = 0.095 * math.cos(b_ang)
    by = 0.095 * math.sin(b_ang)
    bolt_obj = create_hex_bolt(f"Flange_Bolt_{i+1}", (bx, by, 1.040), radius=0.006, height=0.005)
    bolts.append(bolt_obj)


# -------------------------------------------------------------
# 6. BASE FLOOR GASKET RING
# -------------------------------------------------------------
gasket_profile = [
    (0.239, -0.002),
    (0.246, -0.002),
    (0.246, 0.004),
    (0.239, 0.004)
]
gasket_obj = create_revolute_mesh("Base_Floor_Gasket", gasket_profile, segments=64, closed=True)


# -------------------------------------------------------------
# JOIN ALL PARTS INTO SINGLE FINAL OBJECT
# -------------------------------------------------------------
all_objects = [
    stem_obj,
    tabletop_obj,
    footrest_ring_obj,
    stem_collar_obj,
    gasket_obj,
] + struts + clamps + bolts

bpy.ops.object.select_all(action='DESELECT')
for obj in all_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = stem_obj
bpy.ops.object.join()

final_table = bpy.context.view_layer.objects.active
final_table.name = "Cocktail_Bar_Table"
final_table.location = (0.0, 0.0, 0.0)
final_table.select_set(True)
