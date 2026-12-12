import math
import random
import bmesh
import bpy
from mathutils import Vector, Matrix, Quaternion

# ---------------------------------------------------------
# Setup Scene
# ---------------------------------------------------------
# Clear existing objects
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

# Reset cursor
if bpy.context.scene:
    bpy.context.scene.cursor.location = (0, 0, 0)

# Set random seed for reproducible organic variation
random.seed(42)

# Create mesh and object
mesh_data = bpy.data.meshes.new("PineBranchMesh")
branch_obj = bpy.data.objects.new("Pine_Needle_Branch", mesh_data)
bpy.context.collection.objects.link(branch_obj)

bpy.context.view_layer.objects.active = branch_obj
branch_obj.select_set(True)

bm = bmesh.new()

# ---------------------------------------------------------
# Helper Math Functions
# ---------------------------------------------------------


def get_orthonormal_basis(tangent):
    """Generates normal and binormal vectors given a tangent vector."""
    t = tangent.normalized()
    up = Vector((0, 0, 1))
    if abs(t.dot(up)) > 0.85:
        up = Vector((1, 0, 0))
    n = t.cross(up).normalized()
    b = t.cross(n).normalized()
    return n, b


def get_branch_point(t_val):
    """Parametric curve for main branch centerline."""
    # Branch curves slightly in X and Z while progressing along Y
    y = t_val * 0.24  # 24 cm length
    x = 0.008 * math.sin(t_val * math.pi * 1.8)
    z = 0.012 * (1.0 - math.cos(t_val * math.pi * 1.2)) + 0.005 * t_val
    return Vector((x, y, z))


def get_branch_tangent(t_val, eps=0.001):
    """Calculates numerical tangent of branch curve."""
    p0 = get_branch_point(max(0.0, t_val - eps))
    p1 = get_branch_point(min(1.0, t_val + eps))
    return (p1 - p0).normalized()


# ---------------------------------------------------------
# 1. Main Branch Stem Generation
# ---------------------------------------------------------
num_stem_rings = 45
sides_per_ring = 12
stem_base_radius = 0.007  # 7mm radius
stem_tip_radius = 0.003  # 3mm radius

stem_rings_verts = []

for i in range(num_stem_rings + 1):
    t = i / float(num_stem_rings)
    center = get_branch_point(t)
    tangent = get_branch_tangent(t)
    n, b = get_orthonormal_basis(tangent)

    r = stem_base_radius * (1.0 - t) + stem_tip_radius * t

    ring = []
    for s in range(sides_per_ring):
        angle = (2.0 * math.pi * s) / sides_per_ring
        # Subtle bark displacement noise
        bark_noise = 1.0 + 0.04 * math.sin(angle * 5.0 + t * 20.0) + random.uniform(-0.02, 0.02)
        r_actual = r * bark_noise

        offset = (n * math.cos(angle) + b * math.sin(angle)) * r_actual
        v = bm.verts.new(center + offset)
        ring.append(v)
    stem_rings_verts.append(ring)

# Bridge stem faces
for i in range(num_stem_rings):
    r1 = stem_rings_verts[i]
    r2 = stem_rings_verts[i + 1]
    for s in range(sides_per_ring):
        s_next = (s + 1) % sides_per_ring
        bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])

# Cap stem base (bottom cap)
base_cap_center = bm.verts.new(get_branch_point(0.0))
for s in range(sides_per_ring):
    s_next = (s + 1) % sides_per_ring
    bm.faces.new([base_cap_center, stem_rings_verts[0][s_next], stem_rings_verts[0][s]])


# ---------------------------------------------------------
# 2. Terminal Apical Bud at Branch Tip
# ---------------------------------------------------------
def create_apical_bud(bm, tip_pos, direction, length=0.015, base_radius=0.0035):
    """Generates a scaled apical pine bud at tip of branch."""
    n, b = get_orthonormal_basis(direction)
    bud_rings = 10
    bud_sides = 8

    prev_ring = []
    for i in range(bud_rings + 1):
        tb = i / float(bud_rings)
        # Ovoid shape profile
        r_factor = math.sin(tb * math.pi) ** 0.7
        r = base_radius * r_factor
        pos = tip_pos + direction * (tb * length)

        if i == bud_rings:  # Tip vertex
            tip_v = bm.verts.new(pos)
            for s in range(bud_sides):
                s_next = (s + 1) % bud_sides
                bm.faces.new([prev_ring[s], prev_ring[s_next], tip_v])
        else:
            ring = []
            for s in range(bud_sides):
                angle = (2.0 * math.pi * s) / bud_sides
                # Scale-like ridges
                scale_disp = 1.0 + 0.08 * math.cos(angle * 4.0 + tb * 12.0)
                offset = (n * math.cos(angle) + b * math.sin(angle)) * (r * scale_disp)
                v = bm.verts.new(pos + offset)
                ring.append(v)

            if i > 0:
                for s in range(bud_sides):
                    s_next = (s + 1) % bud_sides
                    bm.faces.new([prev_ring[s], prev_ring[s_next], ring[s_next], ring[s]])
            prev_ring = ring


tip_pos = get_branch_point(1.0)
tip_tangent = get_branch_tangent(1.0)
create_apical_bud(bm, tip_pos, tip_tangent, length=0.016, base_radius=0.004)

# ---------------------------------------------------------
# 3. Pine Needle Bundles (Fascicles)
# ---------------------------------------------------------
num_fascicles = 75
golden_angle = 137.507764 * (math.pi / 180.0)

for k in range(num_fascicles):
    # Parametric position along branch (from 0.06 to 0.96)
    t_branch = 0.06 + 0.90 * (k / float(num_fascicles - 1))
    center = get_branch_point(t_branch)
    tangent = get_branch_tangent(t_branch)
    n, b = get_orthonormal_basis(tangent)

    # Spiral angle around branch
    spiral_angle = k * golden_angle + random.uniform(-0.15, 0.15)
    outward_dir = (n * math.cos(spiral_angle) + b * math.sin(spiral_angle)).normalized()

    # Stem surface attachment point
    stem_r = stem_base_radius * (1.0 - t_branch) + stem_tip_radius * t_branch
    attach_pos = center + outward_dir * stem_r

    # Overall direction of the fascicle bundle: angled forward along twig + outward
    forward_angle = random.uniform(0.55, 0.75)  # Radians towards tip (~35-43 deg)
    fascicle_dir = (outward_dir * math.cos(forward_angle) + tangent * math.sin(forward_angle)).normalized()

    # Create Fascicle Sheath (small tubular base wrapping needles)
    sheath_length = random.uniform(0.0035, 0.005)
    sheath_radius = random.uniform(0.0012, 0.0015)
    sheath_sides = 6

    sheath_base_verts = []
    sheath_top_verts = []
    sn, sb = get_orthonormal_basis(fascicle_dir)

    for s in range(sheath_sides):
        a = (2.0 * math.pi * s) / sheath_sides
        off = (sn * math.cos(a) + sb * math.sin(a)) * sheath_radius
        v_b = bm.verts.new(attach_pos + off)
        v_t = bm.verts.new(attach_pos + fascicle_dir * sheath_length + off * 0.85)
        sheath_base_verts.append(v_b)
        sheath_top_verts.append(v_t)

    for s in range(sheath_sides):
        s_next = (s + 1) % sheath_sides
        bm.faces.new([sheath_base_verts[s], sheath_base_verts[s_next], sheath_top_verts[s_next], sheath_top_verts[s]])

    sheath_tip_pos = attach_pos + fascicle_dir * sheath_length

    # Generate 2 to 3 Needles per bundle
    needles_in_bundle = random.choice([2, 3, 3])
    bundle_rot_offset = random.uniform(0, 2.0 * math.pi)

    for n_idx in range(needles_in_bundle):
        needle_angle = bundle_rot_offset + (2.0 * math.pi * n_idx) / needles_in_bundle
        spread_vec = (sn * math.cos(needle_angle) + sb * math.sin(needle_angle)).normalized()

        # Needle initial growth vector: slight outward spread from sheath
        spread_factor = random.uniform(0.12, 0.22)
        needle_dir = (fascicle_dir + spread_vec * spread_factor).normalized()

        needle_length = random.uniform(0.075, 0.115)  # 7.5cm to 11.5cm
        num_needle_segs = 10

        # Base dimensions of needle cross section (flattened triangular shape)
        w_max = random.uniform(0.0011, 0.0014)  # Width
        th_max = random.uniform(0.0006, 0.0008)  # Thickness

        # Precompute needle spine points with organic curve, droop, and slight spiral
        spine_pts = []
        seg_frames = []

        droop_strength = random.uniform(0.015, 0.030)  # Gravity droop
        arch_strength = random.uniform(0.008, 0.016)  # Natural outward arch

        curr_p = Vector(sheath_tip_pos)
        curr_dir = Vector(needle_dir)

        for seg in range(num_needle_segs + 1):
            s_frac = seg / float(num_needle_segs)

            # Position curve: mix of forward vector, outward arch, and downward droop
            p_forward = sheath_tip_pos + needle_dir * (s_frac * needle_length)
            p_arch = spread_vec * (arch_strength * (s_frac**1.3))
            p_droop = Vector((0, 0, -1)) * (droop_strength * (s_frac**1.8))

            pt = p_forward + p_arch + p_droop
            spine_pts.append(pt)

        # Build triangular cross-section geometry along needle spine
        prev_tri = None
        for seg in range(num_needle_segs + 1):
            s_frac = seg / float(num_needle_segs)
            pt = spine_pts[seg]

            if seg < num_needle_segs:
                seg_dir = (spine_pts[seg + 1] - spine_pts[seg]).normalized()
            else:
                seg_dir = (spine_pts[seg] - spine_pts[seg - 1]).normalized()

            n_v, b_v = get_orthonormal_basis(seg_dir)

            # Taper profile towards tip
            taper = math.pow(1.0 - s_frac, 0.75)
            w = w_max * taper
            th = th_max * taper

            if seg == num_needle_segs:
                # Collapse tip to a single vertex for smooth sharp needle point
                tip_v = bm.verts.new(pt)
                if prev_tri:
                    bm.faces.new([prev_tri[0], prev_tri[1], tip_v])
                    bm.faces.new([prev_tri[1], prev_tri[2], tip_v])
                    bm.faces.new([prev_tri[2], prev_tri[0], tip_v])
            else:
                # Triangular cross-section (Ridge top, Left bottom, Right bottom)
                v_top = bm.verts.new(pt + n_v * (th * 0.7))
                v_left = bm.verts.new(pt - b_v * (w * 0.5) - n_v * (th * 0.3))
                v_right = bm.verts.new(pt + b_v * (w * 0.5) - n_v * (th * 0.3))

                curr_tri = [v_top, v_left, v_right]

                if prev_tri:
                    # Connect segment faces
                    bm.faces.new([prev_tri[0], prev_tri[1], curr_tri[1], curr_tri[0]])
                    bm.faces.new([prev_tri[1], prev_tri[2], curr_tri[2], curr_tri[1]])
                    bm.faces.new([prev_tri[2], prev_tri[0], curr_tri[0], curr_tri[2]])

                prev_tri = curr_tri

# ---------------------------------------------------------
# Finalize Mesh and Object
# ---------------------------------------------------------
# Set all faces to smooth shading
for face in bm.faces:
    face.smooth = True

# Recalculate normals
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Update mesh data
bm.to_mesh(mesh_data)
bm.free()

mesh_data.update()

# Center pivot near middle of branch for convenient placement
bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")

# Set position to origin
branch_obj.location = (0, 0, 0)
