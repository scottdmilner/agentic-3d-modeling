import math
import random
import bmesh
import bpy
from mathutils import Quaternion, Vector

# ---------------------------------------------------------
# Scene Initialization
# ---------------------------------------------------------
random.seed(101)

# Clear existing scene geometry
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Create mesh and object
mesh_data = bpy.data.meshes.new("GrassStalkMesh")
stalk_obj = bpy.data.objects.new("GrassStalk", mesh_data)
bpy.context.collection.objects.link(stalk_obj)

bm = bmesh.new()

# ---------------------------------------------------------
# Curve & Frame Math Functions
# ---------------------------------------------------------
def get_stem_point_and_tangent(t, H=1.15):
    """Calculates 3D position and tangent vector along a gracefully curved stem path."""
    # Gentle continuous curve arching smoothly across height
    x = 0.18 * (t ** 1.5)
    y = 0.06 * math.sin(t * math.pi * 0.85)
    z = H * t - 0.05 * (t ** 2.0)

    t_c = max(t, 0.0001)
    dx = 0.18 * 1.5 * (t_c ** 0.5)
    dy = 0.06 * math.pi * 0.85 * math.cos(t * math.pi * 0.85)
    dz = H - 0.05 * 2.0 * t_c

    pos = Vector((x, y, z))
    tangent = Vector((dx, dy, dz)).normalized()
    return pos, tangent

def get_frame(tangent):
    """Computes an orthogonal local coordinate frame (right, normal) for a tangent."""
    up = Vector((0, 0, 1))
    if abs(tangent.dot(up)) > 0.92:
        up = Vector((1, 0, 0))
    right = tangent.cross(up).normalized()
    normal = right.cross(tangent).normalized()
    return right, normal

# ---------------------------------------------------------
# Geometry Generators
# ---------------------------------------------------------
def create_stem(bm, node_targets, H=1.15):
    """Generates the main central stem with subtle swelling at nodes."""
    stem_steps = 120
    radial_res = 12
    prev_ring = []

    for i in range(stem_steps + 1):
        t = i / stem_steps
        pos, tangent = get_stem_point_and_tangent(t, H)
        right, normal = get_frame(tangent)

        # Smooth tapering radius from base to delicate tip
        r = 0.0036 * (1.0 - 0.82 * t)
        r = max(r, 0.0006)

        # Subtle swelling at nodes
        for n_t in node_targets:
            dist = abs(t - n_t)
            if dist < 0.014:
                w = math.cos((dist / 0.014) * (math.pi / 2)) ** 2
                r *= (1.0 + 0.28 * w)

        ring = []
        for j in range(radial_res):
            angle = (2 * math.pi * j) / radial_res
            offset = (math.cos(angle) * right + math.sin(angle) * normal) * r
            v = bm.verts.new(pos + offset)
            ring.append(v)

        if prev_ring:
            for j in range(radial_res):
                j_next = (j + 1) % radial_res
                f = bm.faces.new([prev_ring[j], prev_ring[j_next], ring[j_next], ring[j]])
                f.smooth = True

        prev_ring = ring

def create_sheath(bm, pos, tangent, right, normal, radius, length=0.04):
    """Generates a slender leaf sheath wrapping tightly around the stem below a node."""
    steps = 6
    radial_res = 10
    prev_ring = []
    sheath_r = radius * 1.05

    for i in range(steps + 1):
        s = i / steps
        p = pos - tangent * (length * (1.0 - s))
        r = sheath_r * (0.95 + 0.12 * s)

        ring = []
        for j in range(radial_res):
            angle = (2 * math.pi * j) / radial_res
            offset = (math.cos(angle) * right + math.sin(angle) * normal) * r
            v = bm.verts.new(p + offset)
            ring.append(v)

        if prev_ring:
            for j in range(radial_res):
                j_next = (j + 1) % radial_res
                f = bm.faces.new([prev_ring[j], prev_ring[j_next], ring[j_next], ring[j]])
                f.smooth = True

        prev_ring = ring

def create_leaf_blade(bm, node_t, pos, tangent, right, normal, leaf_index):
    """Generates a long, narrow, ribbon-like leaf blade branching at varied upward/outward angles."""
    # Alternate phyllotaxy (~180 degrees opposite each other with natural variation)
    phi = leaf_index * math.pi + random.uniform(-0.12, 0.12)

    cos_p, sin_p = math.cos(phi), math.sin(phi)
    outward_dir = (cos_p * right + sin_p * normal).normalized()

    # Leaf blade dimensions: long, narrow, ribbon-like
    leaf_length = 0.42 - leaf_index * 0.035
    leaf_length = max(leaf_length, 0.22)
    max_width = 0.0048 - leaf_index * 0.0004
    max_width = max(max_width, 0.0028)

    length_steps = 36
    width_res = 5

    # Growth direction branching upward and outward from stem
    upward_bias = 0.55 + 0.15 * (leaf_index % 2)
    outward_bias = 0.60
    base_dir = (tangent * upward_bias + outward_dir * outward_bias).normalized()

    prev_row = []
    pos_curr = pos.copy()
    dir_curr = base_dir.copy()

    side_vec = dir_curr.cross(tangent).normalized()
    if side_vec.length < 0.001:
        side_vec = dir_curr.cross(Vector((0, 0, 1))).normalized()

    for i in range(length_steps + 1):
        u = i / length_steps

        # Narrow ribbon width profile tapering gracefully to a sharp point
        if u < 0.15:
            w = max_width * (0.4 + 0.6 * (u / 0.15))
        else:
            w = max_width * ((1.0 - u) / 0.85) ** 0.90
        w = max(w, 0.0002)

        # Gentle natural flex along leaf length (upward/outward angle with soft tip bend)
        bend_angle = math.radians(-18.0 * (u ** 1.3) + 5.0 * math.sin(u * math.pi))
        rot_bend = Quaternion(side_vec, bend_angle)
        dir_curr = (rot_bend @ dir_curr).normalized()

        step_len = leaf_length / length_steps
        if i > 0:
            pos_curr = pos_curr + dir_curr * step_len

        up_curr = dir_curr.cross(side_vec).normalized()
        side_curr = up_curr.cross(dir_curr).normalized()

        # Slight natural twist along the thin blade ribbon
        twist_angle = math.radians(12.0 * u * (1 if leaf_index % 2 == 0 else -1))
        rot_twist = Quaternion(dir_curr, twist_angle)
        side_curr = rot_twist @ side_curr
        up_curr = rot_twist @ up_curr

        row_verts = []
        for j in range(width_res):
            v_param = -1.0 + 2.0 * (j / (width_res - 1))
            # Shallow ribbon cross-section (almost flat with slight organic curve)
            crease = -0.12 * w * (1.0 - v_param ** 2)
            x_off = v_param * (w * 0.5)

            v_pos = pos_curr + side_curr * x_off + up_curr * crease
            v_mesh = bm.verts.new(v_pos)
            row_verts.append(v_mesh)

        if prev_row:
            for j in range(width_res - 1):
                f = bm.faces.new([prev_row[j], prev_row[j + 1], row_verts[j + 1], row_verts[j]])
                f.smooth = True

        prev_row = row_verts

# ---------------------------------------------------------
# Build Stalk
# ---------------------------------------------------------
node_heights = [0.10, 0.24, 0.40, 0.58, 0.74, 0.88]

# 1. Main Stem
create_stem(bm, node_heights, H=1.15)

# 2. Sheaths & Elongated Blade Leaves
for idx, target_t in enumerate(node_heights):
    pos, tangent = get_stem_point_and_tangent(target_t, H=1.15)
    right, normal = get_frame(tangent)
    stem_r = 0.0036 * (1.0 - 0.82 * target_t)
    stem_r = max(stem_r, 0.0006)
    
    create_sheath(bm, pos, tangent, right, normal, stem_r, length=0.038)
    create_leaf_blade(bm, target_t, pos, tangent, right, normal, idx)

# Finalize mesh data
bm.to_mesh(mesh_data)
bm.free()

# ---------------------------------------------------------
# Modifiers for Shell Thickness and Smooth Geometry
# ---------------------------------------------------------
solid_mod = stalk_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
solid_mod.thickness = 0.00025
solid_mod.offset = 0.0

subsurf_mod = stalk_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf_mod.levels = 1
subsurf_mod.render_levels = 2
