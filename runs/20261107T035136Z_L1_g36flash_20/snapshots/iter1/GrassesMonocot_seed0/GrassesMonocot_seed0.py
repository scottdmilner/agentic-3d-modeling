import math
import random
import bmesh
import bpy
from mathutils import Quaternion, Vector

# ---------------------------------------------------------
# Scene Initialization
# ---------------------------------------------------------
random.seed(42)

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
def get_stem_point_and_tangent(t, H=1.0):
    """Calculates 3D position and tangent vector along a gracefully curved stem path."""
    # Natural wild grass curve: quadratic/cubic swaying arch leaning under weight/wind
    x = 0.16 * (t ** 2.0) + 0.04 * math.sin(t * math.pi * 1.2)
    y = 0.08 * (t ** 1.6) + 0.02 * (1.0 - math.cos(t * math.pi))
    z = H * (t - 0.06 * (t ** 2.2))

    t_clamp = max(t, 0.001)
    dx = 0.16 * 2.0 * t_clamp + 0.04 * 1.2 * math.pi * math.cos(t * math.pi * 1.2)
    dy = 0.08 * 1.6 * (t_clamp ** 0.6) + 0.02 * math.pi * math.sin(t * math.pi)
    dz = H * (1.0 - 0.06 * 2.2 * (t_clamp ** 1.2))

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
def create_stem(bm, node_targets, H=1.0):
    """Generates the main central stem with swollen nodes."""
    stem_steps = 100
    radial_res = 12
    prev_ring = []

    for i in range(stem_steps + 1):
        t = i / stem_steps
        pos, tangent = get_stem_point_and_tangent(t, H)
        right, normal = get_frame(tangent)

        # Tapering radius from base to top
        r = 0.0042 * (1.0 - 0.70 * t)

        # Swelling effect around node locations
        for n_t in node_targets:
            dist = abs(t - n_t)
            if dist < 0.016:
                w = math.cos((dist / 0.016) * (math.pi / 2)) ** 2
                r *= (1.0 + 0.38 * w)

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

def create_sheath(bm, pos, tangent, right, normal, radius, length=0.045):
    """Generates a leaf sheath wrapping tightly around the stem below a node."""
    steps = 6
    radial_res = 10
    prev_ring = []
    sheath_r = radius * 1.06

    for i in range(steps + 1):
        s = i / steps
        p = pos - tangent * (length * (1.0 - s))
        r = sheath_r * (0.96 + 0.14 * s)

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

def create_leaf(bm, node_t, pos, tangent, right, normal, leaf_index):
    """Generates an elongated, alternate leaf blade with midrib V-crease and realistic dynamic drooping arch."""
    # Alternate phyllotaxy (~160 deg rotation per leaf level)
    angle_offset = leaf_index * math.radians(160) + random.uniform(-0.08, 0.08)

    cos_a, sin_a = math.cos(angle_offset), math.sin(angle_offset)
    outward_stem = (cos_a * right + sin_a * normal).normalized()
    
    # Radial horizontal direction for consistent natural arching
    outward_horiz = Vector((outward_stem.x, outward_stem.y, 0.0))
    if outward_horiz.length < 0.001:
        outward_horiz = Vector((1.0, 0.0, 0.0))
    else:
        outward_horiz = outward_horiz.normalized()

    world_up = Vector((0.0, 0.0, 1.0))
    leaf_side = outward_horiz.cross(world_up).normalized()

    leaf_length = 0.44 - leaf_index * 0.045
    if leaf_length < 0.22:
        leaf_length = 0.22

    length_steps = 32
    width_res = 5

    prev_row = []
    pos_curr = pos.copy()

    initial_pitch = math.radians(52 - leaf_index * 2 + random.uniform(-3, 3))
    
    for i in range(length_steps + 1):
        u = i / length_steps

        # Width profile envelope: sheath attachment -> widest at 20% -> tapering to sharp tip
        if u < 0.20:
            w = 0.0035 + (0.011 - 0.0035) * (u / 0.20)
        else:
            w = 0.011 * ((1.0 - u) / 0.80) ** 0.85
            w = max(w, 0.0003)

        # Dynamic arching pitch angle: starts pointing upward/outward, curves over, droops downward toward tip
        pitch = initial_pitch * (1.0 - 1.4 * u) - math.radians(60) * (u ** 1.6)

        # Subtle lateral wave/twist along leaf blade
        side_curl = 0.07 * math.sin(u * math.pi * 1.2) * (1 if leaf_index % 2 == 0 else -1)

        dir_curr = (outward_horiz * math.cos(pitch) + world_up * math.sin(pitch) + leaf_side * side_curl).normalized()

        step_len = (leaf_length / length_steps)
        if i > 0:
            pos_curr = pos_curr + dir_curr * step_len

        up_vec = dir_curr.cross(leaf_side).normalized()
        side_curr = up_vec.cross(dir_curr).normalized()

        # Torsional twist along blade
        twist_angle = math.radians(20) * (u ** 1.3) * (1 if leaf_index % 2 == 0 else -1)
        rot_q = Quaternion(dir_curr, twist_angle)
        side_curr = rot_q @ side_curr
        up_curr = rot_q @ up_vec

        row_verts = []
        for j in range(width_res):
            v_param = -1.0 + 2.0 * (j / (width_res - 1))
            # V-shaped midrib crease profile
            crease = -0.38 * w * (1.0 - abs(v_param))
            x_off = v_param * (w * 0.5)

            v_pos = pos_curr + side_curr * x_off + up_curr * crease
            v_mesh = bm.verts.new(v_pos)
            row_verts.append(v_mesh)

        if prev_row:
            for j in range(width_res - 1):
                f = bm.faces.new([prev_row[j], prev_row[j + 1], row_verts[j + 1], row_verts[j]])
                f.smooth = True

        prev_row = row_verts

def create_spikelet(bm, center_pos, direction, length=0.011, radius=0.0016):
    """Generates an individual wild grass grain husk with a slender awn needle."""
    rings = 6
    radial = 6
    prev_ring = []

    up = Vector((0, 0, 1))
    if abs(direction.dot(up)) > 0.9:
        up = Vector((1, 0, 0))
    side = direction.cross(up).normalized()
    norm = side.cross(direction).normalized()

    tip_pos = center_pos + direction * length

    for i in range(rings):
        t = i / (rings - 1)
        r_factor = max(0.2, math.sin(t * math.pi))
        r = radius * r_factor
        p = center_pos + direction * (t * length)

        if i == rings - 1:
            tip_pos = p

        ring = []
        for j in range(radial):
            a = 2 * math.pi * j / radial
            offset = side * (r * math.cos(a)) + norm * (r * 0.7 * math.sin(a))
            v = bm.verts.new(p + offset)
            ring.append(v)

        if prev_ring:
            for j in range(radial):
                j_next = (j + 1) % radial
                f = bm.faces.new([prev_ring[j], prev_ring[j_next], ring[j_next], ring[j]])
                f.smooth = True

        prev_ring = ring

    # Fine needle awn extending from tip of spikelet
    awn_len = random.uniform(0.020, 0.028)
    awn_steps = 5
    awn_dir = (direction + Vector((random.uniform(-0.12, 0.12), random.uniform(-0.12, 0.12), random.uniform(0.1, 0.25)))).normalized()

    awn_prev = []
    curr_p = tip_pos.copy()

    for k in range(awn_steps + 1):
        u = k / awn_steps
        r_awn = 0.0003 * (1.0 - 0.8 * u)

        awn_dir = (awn_dir + Vector((0, 0, 0.02 * u))).normalized()
        curr_p = curr_p + awn_dir * (awn_len / awn_steps)

        r_verts = []
        for a_i in range(3):
            ang = a_i * (2 * math.pi / 3)
            off = (side * math.cos(ang) + norm * math.sin(ang)) * r_awn
            v = bm.verts.new(curr_p + off)
            r_verts.append(v)

        if awn_prev:
            for a_i in range(3):
                a_next = (a_i + 1) % 3
                f = bm.faces.new([awn_prev[a_i], awn_prev[a_next], r_verts[a_next], r_verts[a_i]])
                f.smooth = True

        awn_prev = r_verts

def create_inflorescence(bm, start_t=0.72, end_t=0.98, H=1.0):
    """Generates the wild grass seed head array at the top of the curved stalk."""
    num_spikelets = 30
    golden_angle = 2.39996

    for i in range(num_spikelets):
        frac = i / (num_spikelets - 1)
        t = start_t + frac * (end_t - start_t)

        pos, tangent = get_stem_point_and_tangent(t, H)
        right, normal = get_frame(tangent)

        angle = i * golden_angle
        out_dir = (math.cos(angle) * right + math.sin(angle) * normal).normalized()

        pedicel_len = random.uniform(0.009, 0.018) * (1.0 - 0.45 * frac)
        pedicel_angle = math.radians(random.uniform(20, 38))
        sp_dir = (tangent * math.cos(pedicel_angle) + out_dir * math.sin(pedicel_angle)).normalized()

        pedicel_end = pos + sp_dir * pedicel_len

        # Delicate stem pedicel connecting spikelet to rachis
        r_ped = 0.00038
        pedicel_base = []
        pedicel_tip = []
        for k in range(4):
            ang = k * (math.pi / 2)
            off = (right * math.cos(ang) + normal * math.sin(ang)) * r_ped
            pedicel_base.append(bm.verts.new(pos + off))
            pedicel_tip.append(bm.verts.new(pedicel_end + off))

        for k in range(4):
            k_next = (k + 1) % 4
            f = bm.faces.new([pedicel_base[k], pedicel_base[k_next], pedicel_tip[k_next], pedicel_tip[k]])
            f.smooth = True

        grain_dir = (sp_dir + tangent * 0.25).normalized()
        create_spikelet(bm, pedicel_end, grain_dir)

# ---------------------------------------------------------
# Build Stalk
# ---------------------------------------------------------
node_heights = [0.12, 0.26, 0.42, 0.58, 0.72]

# 1. Stem
create_stem(bm, node_heights, H=1.0)

# 2. Leaf Sheaths and Blades
for idx, target_t in enumerate(node_heights):
    pos, tangent = get_stem_point_and_tangent(target_t, H=1.0)
    right, normal = get_frame(tangent)
    stem_r = 0.0042 * (1.0 - 0.70 * target_t) * 1.35
    create_sheath(bm, pos, tangent, right, normal, stem_r, length=0.045)
    create_leaf(bm, target_t, pos, tangent, right, normal, idx)

# 3. Seed Head / Inflorescence
create_inflorescence(bm, start_t=0.72, end_t=0.98, H=1.0)

# Finalize mesh data
bm.to_mesh(mesh_data)
bm.free()

# ---------------------------------------------------------
# Modifiers for Smooth Surface Fidelity
# ---------------------------------------------------------
solid_mod = stalk_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
solid_mod.thickness = 0.00035
solid_mod.offset = 0.0

subsurf_mod = stalk_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf_mod.levels = 1
subsurf_mod.render_levels = 2
