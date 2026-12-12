import math
import bmesh
import bpy
from mathutils import Vector

# Clear existing objects in scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)


def create_revolute_mesh(name, profile_points, segments=64, closed_profile=False):
    """Generates a smooth 3D mesh by revolving a 2D profile (r, z) around the Z axis."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    num_p = len(profile_points)

    # Share center vertices for points on the Z axis (r == 0)
    center_verts = {}
    for j, (r, z) in enumerate(profile_points):
        if abs(r) < 1e-5:
            center_verts[j] = bm.verts.new((0.0, 0.0, z))

    grid = []
    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        ring_verts = []

        for j, (r, z) in enumerate(profile_points):
            if j in center_verts:
                ring_verts.append(center_verts[j])
            else:
                v = bm.verts.new((r * cos_a, r * sin_a, z))
                ring_verts.append(v)
        grid.append(ring_verts)

    num_steps = num_p if closed_profile else (num_p - 1)

    for i in range(segments):
        next_i = (i + 1) % segments
        for j in range(num_steps):
            next_j = (j + 1) % num_p

            v0 = grid[i][j]
            v1 = grid[next_i][j]
            v2 = grid[next_i][next_j]
            v3 = grid[i][next_j]

            unique_verts = []
            for v in (v0, v1, v2, v3):
                if v not in unique_verts:
                    unique_verts.append(v)

            if len(unique_verts) == 4:
                try:
                    bm.faces.new((v0, v1, v2, v3))
                except ValueError:
                    pass
            elif len(unique_verts) == 3:
                try:
                    bm.faces.new(unique_verts)
                except ValueError:
                    pass

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.reorient_faces(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    return obj


def create_strut(start_pos, end_pos, radius=0.007, segments=16, name="Strut"):
    """Creates a cylindrical support strut connecting two points."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    v_start = Vector(start_pos)
    v_end = Vector(end_pos)
    axis = (v_end - v_start).normalized()

    up = Vector((0, 0, 1))
    if abs(axis.dot(up)) > 0.99:
        up = Vector((1, 0, 0))
    right = axis.cross(up).normalized()
    up = right.cross(axis).normalized()

    bot_verts = []
    top_verts = []

    for i in range(segments):
        ang = 2.0 * math.pi * i / segments
        offset = (right * math.cos(ang) + up * math.sin(ang)) * radius
        v1 = bm.verts.new(v_start + offset)
        v2 = bm.verts.new(v_end + offset)
        bot_verts.append(v1)
        top_verts.append(v2)

    for i in range(segments):
        ni = (i + 1) % segments
        bm.faces.new((bot_verts[i], bot_verts[ni], top_verts[ni], top_verts[i]))

    bm.faces.new(reversed(bot_verts))
    bm.faces.new(top_verts)

    bmesh.ops.reorient_faces(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    return obj


def create_strut_clamp(angle, r_pos=0.208, z_pos=0.28, name="Strut_Clamp"):
    """Creates a detailed clamp bracket connecting horizontal struts to the footrest ring."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    cx = r_pos * math.cos(angle)
    cy = r_pos * math.sin(angle)
    center = Vector((cx, cy, z_pos))

    tangent = Vector((-math.sin(angle), math.cos(angle), 0)).normalized()
    radial = Vector((math.cos(angle), math.sin(angle), 0)).normalized()
    up = Vector((0, 0, 1))

    sleeve_r = 0.015
    sleeve_len = 0.026
    segments = 16

    v_start = center - tangent * (sleeve_len * 0.5)
    v_end = center + tangent * (sleeve_len * 0.5)

    bot_verts = []
    top_verts = []

    for i in range(segments):
        a = 2.0 * math.pi * i / segments
        off = (radial * math.cos(a) + up * math.sin(a)) * sleeve_r
        bot_verts.append(bm.verts.new(v_start + off))
        top_verts.append(bm.verts.new(v_end + off))

    for i in range(segments):
        ni = (i + 1) % segments
        bm.faces.new((bot_verts[i], bot_verts[ni], top_verts[ni], top_verts[i]))

    bm.faces.new(reversed(bot_verts))
    bm.faces.new(top_verts)

    bmesh.ops.reorient_faces(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    return obj


def create_hex_bolt(center_pos, radius=0.007, height=0.006, name="Bolt"):
    """Creates hardware bolts on the underside mounting flange."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    cx, cy, cz = center_pos

    # Washer
    w_r = radius * 1.4
    w_h = 0.002
    w_bot = []
    w_top = []
    for i in range(16):
        ang = 2.0 * math.pi * i / 16
        x = cx + w_r * math.cos(ang)
        y = cy + w_r * math.sin(ang)
        w_bot.append(bm.verts.new((x, y, cz)))
        w_top.append(bm.verts.new((x, y, cz + w_h)))

    for i in range(16):
        ni = (i + 1) % 16
        bm.faces.new((w_bot[i], w_bot[ni], w_top[ni], w_top[i]))
    bm.faces.new(reversed(w_bot))
    bm.faces.new(w_top)

    # Hex Head
    b_bot = []
    b_top = []
    bz = cz + w_h
    for i in range(6):
        ang = 2.0 * math.pi * i / 6 + math.pi / 6
        x = cx + radius * math.cos(ang)
        y = cy + radius * math.sin(ang)
        b_bot.append(bm.verts.new((x, y, bz)))
        b_top.append(bm.verts.new((x, y, bz + height)))

    for i in range(6):
        ni = (i + 1) % 6
        bm.faces.new((b_bot[i], b_bot[ni], b_top[ni], b_top[i]))
    bm.faces.new(reversed(b_bot))
    bm.faces.new(b_top)

    bmesh.ops.reorient_faces(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    return obj


# -------------------------------------------------------------
# 1. PEDESTAL BASE & CENTRAL STEM PROFILE
# -------------------------------------------------------------
stem_profile = [
    (0.0, 0.0),         # Center base bottom
    (0.238, 0.0),       # Outer flat base bottom
    (0.240, 0.003),     # Soft rounded bottom corner
    (0.240, 0.008),     # Base rim edge
    (0.235, 0.012),     # Smooth flare transition start
]

# Trumpet flare curve from base rim up to lower stem
n_flare = 28
for i in range(1, n_flare):
    t = i / float(n_flare)
    z = 0.012 + (0.20 - 0.012) * t
    w = math.pow(1.0 - t, 3.2)
    r = 0.031 + (0.235 - 0.031) * w
    stem_profile.append((r, z))

# Central stem with subtle elegant waist taper
n_shaft = 24
for i in range(n_shaft + 1):
    t = i / float(n_shaft)
    z = 0.20 + (0.94 - 0.20) * t
    r = 0.031 - 0.004 * math.sin(t * math.pi) + 0.002 * (t - 0.5)
    stem_profile.append((r, z))

# Upper stem collar details
stem_profile.extend([
    (0.032, 0.945),
    (0.036, 0.960),
    (0.037, 0.965),
    (0.033, 0.970),
    (0.033, 0.995),
    (0.042, 1.002),
    (0.042, 1.008),
    # Under-table mounting flange plate
    (0.130, 1.008),
    (0.130, 1.022),
    (0.0, 1.022)       # Center top of mount plate
])

stem_obj = create_revolute_mesh("Pedestal_Stem", stem_profile, segments=64)


# -------------------------------------------------------------
# 2. CIRCULAR TABLETOP PROFILE
# -------------------------------------------------------------
top_profile = [
    (0.0, 1.022),       # Under-table center mount point
    (0.295, 1.022),     # Under-side flat zone
    (0.312, 1.025),     # Undercut chamfer radius
    (0.325, 1.030),     # Bottom lip outer edge
    (0.325, 1.046),     # Vertical outer rim edge
    (0.321, 1.051),     # Beveled top corner
    (0.315, 1.052),     # Upper rim soft bevel
    (0.0, 1.052)        # Top surface center
]

tabletop_obj = create_revolute_mesh("Tabletop", top_profile, segments=64)


# -------------------------------------------------------------
# 3. FOOTREST RING & STEM COLLAR
# -------------------------------------------------------------
# Footrest torus ring
footrest_ring_profile = []
r_ring_center = 0.21
z_ring_center = 0.28
r_ring_tube = 0.011
n_ring_pts = 20

for i in range(n_ring_pts):
    ang = 2.0 * math.pi * i / n_ring_pts
    r = r_ring_center + r_ring_tube * math.cos(ang)
    z = z_ring_center + r_ring_tube * math.sin(ang)
    footrest_ring_profile.append((r, z))

footrest_obj = create_revolute_mesh("Footrest_Ring", footrest_ring_profile, segments=64, closed_profile=True)

# Central stem collar for footrest attachment
collar_profile = [
    (0.029, 0.266),
    (0.036, 0.270),
    (0.038, 0.280),
    (0.036, 0.290),
    (0.029, 0.294)
]
stem_collar_obj = create_revolute_mesh("Footrest_Stem_Collar", collar_profile, segments=48)


# -------------------------------------------------------------
# 4. RADIAL FOOTREST SUPPORT STRUTS & BRACKETS
# -------------------------------------------------------------
struts = []
brackets = []
num_struts = 4

for i in range(num_struts):
    angle = (2.0 * math.pi * i) / num_struts
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)

    # Strut endpoints from stem collar to footrest ring
    p_start = (0.035 * cos_a, 0.035 * sin_a, 0.28)
    p_end = (0.200 * cos_a, 0.200 * sin_a, 0.28)

    strut_obj = create_strut(p_start, p_end, radius=0.007, segments=16, name=f"Strut_{i+1}")
    clamp_obj = create_strut_clamp(angle, r_pos=0.208, z_pos=0.28, name=f"Clamp_{i+1}")

    struts.append(strut_obj)
    brackets.append(clamp_obj)


# -------------------------------------------------------------
# 5. MOUNTING HARDWARE (HEX BOLTS)
# -------------------------------------------------------------
bolts = []
num_bolts = 6
for i in range(num_bolts):
    b_ang = (2.0 * math.pi * i) / num_bolts
    bx = 0.095 * math.cos(b_ang)
    by = 0.095 * math.sin(b_ang)
    bolt_obj = create_hex_bolt((bx, by, 1.008), radius=0.006, height=0.005, name=f"Flange_Bolt_{i+1}")
    bolts.append(bolt_obj)


# -------------------------------------------------------------
# 6. BASE FLOOR GASKET RING
# -------------------------------------------------------------
gasket_profile = [
    (0.238, -0.001),
    (0.242, -0.001),
    (0.242, 0.003),
    (0.238, 0.003)
]
gasket_obj = create_revolute_mesh("Base_Floor_Gasket", gasket_profile, segments=64, closed_profile=True)


# -------------------------------------------------------------
# COMBINE ALL COMPONENTS INTO ONE COHERENT OBJECT
# -------------------------------------------------------------
all_objects = [
    stem_obj,
    tabletop_obj,
    footrest_obj,
    stem_collar_obj,
    gasket_obj,
] + struts + brackets + bolts

bpy.ops.object.select_all(action='DESELECT')
for obj in all_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = stem_obj
bpy.ops.object.join()

final_table = bpy.context.view_layer.objects.active
final_table.name = "Cocktail_Bar_Table"
final_table.location = (0.0, 0.0, 0.0)
final_table.select_set(True)
