import math
import bmesh
import bpy
from mathutils import Vector

# ------------------------------------------------------------------------------
# Clear existing scene
# ------------------------------------------------------------------------------
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(confirm=False)

# ------------------------------------------------------------------------------
# Mesh and Object Setup
# ------------------------------------------------------------------------------
mesh = bpy.data.meshes.new("FanPalmLeaf")
obj = bpy.data.objects.new("FanPalmLeaf", mesh)
bpy.context.collection.objects.link(obj)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

bm = bmesh.new()

# ------------------------------------------------------------------------------
# Parameters
# ------------------------------------------------------------------------------
num_segments = 28          # Number of main leaf segments (radiating strips)
num_rings = 15             # Radial subdivisions from hastula to leaf tips
i_split = 6                # Ring index where segments split into individual tips
angle_span = math.radians(210)  # Total angular spread of the fan (210 degrees)
angle_start = -angle_span / 2.0

r_min = 0.12               # Inner radius (hastula boundary)
r_base_max = 1.45          # Maximum outer radius of the leaf blade

num_rays = num_segments * 2 + 1  # Alternating Ridge/Valley rays

# ------------------------------------------------------------------------------
# 1. Build Leaf Blade Geometry
# ------------------------------------------------------------------------------
# Continuous inner base vertices grid: base_verts[ring_index][ray_index]
base_verts = []

for i in range(i_split + 1):
    t_ring = i / (num_rings - 1)
    ring_row = []
    for k in range(num_rays):
        t_ray = k / (num_rays - 1)
        theta = angle_start + t_ray * angle_span
        is_ridge = (k % 2 == 1)

        # Segment length contour (slightly longer in middle, shorter at sides)
        norm_angle = theta / (angle_span / 2.0)
        r_max = r_base_max * (1.0 - 0.22 * (norm_angle ** 2))
        r = r_min + t_ring * (r_max - r_min)

        # Base flat position
        x = r * math.sin(theta)
        y = r * math.cos(theta)

        # Accordion pleating amplitude
        h_pleat = 0.045 * math.sin(math.pi * t_ring) ** 0.7
        z_pleat = h_pleat if is_ridge else -h_pleat

        # Overall arching curvature (domed bowl shape curving downward)
        z_arch = -0.11 * ((r / r_base_max) ** 1.6) - 0.14 * (r / r_base_max) * (norm_angle ** 2)

        z = z_pleat + z_arch
        v = bm.verts.new(Vector((x, y, z)))
        ring_row.append(v)
    base_verts.append(ring_row)

# Create faces for the continuous inner section
for i in range(i_split):
    for k in range(num_rays - 1):
        v1 = base_verts[i][k]
        v2 = base_verts[i][k + 1]
        v3 = base_verts[i + 1][k + 1]
        v4 = base_verts[i + 1][k]
        bm.faces.new([v1, v2, v3, v4])

# Build upper split segments: seg_verts[seg_index][ring_index] = {'left': v, 'center': v, 'right': v}
# At tip ring (num_rings - 1), 'tip': v
seg_verts = [{} for _ in range(num_segments)]

for s in range(num_segments):
    k_left = 2 * s
    k_center = 2 * s + 1
    k_right = 2 * s + 2

    theta_left_orig = angle_start + (k_left / (num_rays - 1)) * angle_span
    theta_center = angle_start + (k_center / (num_rays - 1)) * angle_span
    theta_right_orig = angle_start + (k_right / (num_rays - 1)) * angle_span

    norm_angle = theta_center / (angle_span / 2.0)
    r_max = r_base_max * (1.0 - 0.22 * (norm_angle ** 2))

    for i in range(i_split + 1, num_rings):
        t_ring = i / (num_rings - 1)
        r = r_min + t_ring * (r_max - r_min)

        # Progress along the split section (0 to 1)
        u_split = (i - i_split) / (num_rings - 1 - i_split)

        # Tapering segment width towards pointed tip
        width_factor = math.cos(u_split * math.pi / 2.0) ** 0.85

        theta_l = theta_center + (theta_left_orig - theta_center) * width_factor
        theta_r = theta_center + (theta_right_orig - theta_center) * width_factor

        h_pleat = 0.045 * math.sin(math.pi * t_ring) ** 0.7
        z_arch = -0.11 * ((r / r_base_max) ** 1.6) - 0.14 * (r / r_base_max) * (norm_angle ** 2)
        z_droop = -0.22 * (u_split ** 2) * (r / r_base_max)  # Leaf tip gravity droop

        if i == num_rings - 1:
            # Tip vertex
            x_tip = r * math.sin(theta_center)
            y_tip = r * math.cos(theta_center)
            z_tip = z_arch + z_droop
            v_tip = bm.verts.new(Vector((x_tip, y_tip, z_tip)))
            seg_verts[s][i] = {'tip': v_tip}
        else:
            # Left (Valley)
            xl = r * math.sin(theta_l)
            yl = r * math.cos(theta_l)
            zl = -h_pleat + z_arch + z_droop
            vl = bm.verts.new(Vector((xl, yl, zl)))

            # Center (Ridge)
            xc = r * math.sin(theta_center)
            yc = r * math.cos(theta_center)
            zc = h_pleat + z_arch + z_droop
            vc = bm.verts.new(Vector((xc, yc, zc)))

            # Right (Valley)
            xr = r * math.sin(theta_r)
            yr = r * math.cos(theta_r)
            zr = -h_pleat + z_arch + z_droop
            vr = bm.verts.new(Vector((xr, yr, zr)))

            seg_verts[s][i] = {'left': vl, 'center': vc, 'right': vr}

# Create faces for upper split segments
for s in range(num_segments):
    k_left = 2 * s
    k_center = 2 * s + 1
    k_right = 2 * s + 2

    # Transition faces from continuous base (i_split) to first split ring (i_split + 1)
    v_base_l = base_verts[i_split][k_left]
    v_base_c = base_verts[i_split][k_center]
    v_base_r = base_verts[i_split][k_right]

    v_next_l = seg_verts[s][i_split + 1]['left']
    v_next_c = seg_verts[s][i_split + 1]['center']
    v_next_r = seg_verts[s][i_split + 1]['right']

    bm.faces.new([v_base_l, v_base_c, v_next_c, v_next_l])
    bm.faces.new([v_base_c, v_base_r, v_next_r, v_next_c])

    # Quads along split segment length
    for i in range(i_split + 1, num_rings - 2):
        curr = seg_verts[s][i]
        nxt = seg_verts[s][i + 1]

        bm.faces.new([curr['left'], curr['center'], nxt['center'], nxt['left']])
        bm.faces.new([curr['center'], curr['right'], nxt['right'], nxt['center']])

    # Triangles to pointed tip at the end
    penultimate = seg_verts[s][num_rings - 2]
    tip_v = seg_verts[s][num_rings - 1]['tip']

    bm.faces.new([penultimate['left'], penultimate['center'], tip_v])
    bm.faces.new([penultimate['center'], penultimate['right'], tip_v])


# ------------------------------------------------------------------------------
# 2. Build Petiole (Stem) & Spines
# ------------------------------------------------------------------------------
num_petiole_steps = 25
petiole_length = 1.65

petiole_rings = []

for j in range(num_petiole_steps):
    t_p = j / (num_petiole_steps - 1)  # 0 at base, 1 at hastula junction

    # Curve path from bottom-back up to origin
    y_p = -petiole_length * (1.0 - t_p)
    z_p = -0.52 * ((1.0 - t_p) ** 1.35) - 0.02 * math.sin(math.pi * t_p)
    x_p = 0.0

    center_pos = Vector((x_p, y_p, z_p))

    # Tangent vector calculation
    dy = petiole_length
    dz = 0.52 * 1.35 * ((1.0 - t_p) ** 0.35) - 0.02 * math.pi * math.cos(math.pi * t_p)
    tangent = Vector((0.0, dy, dz)).normalized()

    binormal = Vector((1.0, 0.0, 0.0))
    normal = tangent.cross(binormal).normalized()

    # Tapered dimensions along stem
    w = 0.042 * (1.0 - 0.38 * t_p)  # Width
    h = 0.032 * (1.0 - 0.42 * t_p)  # Thickness

    # D-shaped cross section with top channel groove
    profile_offsets = [
        0.0 * binormal + 0.1 * h * normal,           # Top center (depressed)
        0.95 * w * binormal + 0.35 * h * normal,      # Top right ridge
        0.90 * w * binormal - 0.25 * h * normal,      # Mid right
        0.50 * w * binormal - 0.85 * h * normal,      # Bottom right
        0.0 * binormal - 1.00 * h * normal,           # Bottom center
        -0.50 * w * binormal - 0.85 * h * normal,     # Bottom left
        -0.90 * w * binormal - 0.25 * h * normal,     # Mid left
        -0.95 * w * binormal + 0.35 * h * normal      # Top left ridge
    ]

    ring_verts = []
    for offset in profile_offsets:
        v_pos = center_pos + offset
        ring_verts.append(bm.verts.new(v_pos))
    petiole_rings.append((ring_verts, center_pos, binormal, tangent))

# Connect petiole rings into quads
for j in range(num_petiole_steps - 1):
    r1 = petiole_rings[j][0]
    r2 = petiole_rings[j + 1][0]
    num_p = len(r1)
    for p in range(num_p):
        p_next = (p + 1) % num_p
        bm.faces.new([r1[p], r1[p_next], r2[p_next], r2[p]])

# Cap the base end of the petiole
bm.faces.new(list(reversed(petiole_rings[0][0])))

# Add small sharp spines along the petiole edges (Washingtonia style)
for j in range(2, num_petiole_steps - 4, 2):
    r_curr, center_pos, binormal, tangent = petiole_rings[j]
    
    # Right spine
    v_base_r = r_curr[1]
    spine_dir_r = (binormal + 0.4 * tangent).normalized()
    v_tip_r = bm.verts.new(v_base_r.co + spine_dir_r * 0.022)
    v_next_r = petiole_rings[j + 1][0][1]
    bm.faces.new([v_base_r, v_next_r, v_tip_r])

    # Left spine
    v_base_l = r_curr[7]
    spine_dir_l = (-binormal + 0.4 * tangent).normalized()
    v_tip_l = bm.verts.new(v_base_l.co + spine_dir_l * 0.022)
    v_next_l = petiole_rings[j + 1][0][7]
    bm.faces.new([v_base_l, v_next_l, v_tip_l])


# ------------------------------------------------------------------------------
# 3. Build Hastula (Stem-Leaf Junction Crest)
# ------------------------------------------------------------------------------
# Triangular raised boss on the upper surface at the junction
hastula_apex = bm.verts.new(Vector((0.0, 0.05, 0.038)))
hastula_base_verts = []

# Select inner arc vertices from the blade's base ring
for k in range(num_rays):
    t_ray = k / (num_rays - 1)
    theta = angle_start + t_ray * angle_span
    if math.radians(-75) <= theta <= math.radians(75):
        hastula_base_verts.append(base_verts[0][k])

for idx in range(len(hastula_base_verts) - 1):
    bm.faces.new([hastula_base_verts[idx], hastula_base_verts[idx + 1], hastula_apex])


# ------------------------------------------------------------------------------
# Finalize Mesh & Apply Modifiers
# ------------------------------------------------------------------------------
# Set smooth shading on all faces
for face in bm.faces:
    face.smooth = True

bm.to_mesh(mesh)
bm.free()

# Add Solidify Modifier for natural blade thickness
sol_mod = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
sol_mod.thickness = 0.0035
sol_mod.offset = 0.0

# Add Subdivision Surface Modifier for organic curvature
sub_mod = obj.modifiers.new(name="Subsurface", type='SUBSURF')
sub_mod.levels = 1
sub_mod.render_levels = 2

# Position object slightly elevated and back for ideal view frame
obj.location = Vector((0.0, 0.0, 0.0))
obj.rotation_euler = (math.radians(12), math.radians(-5), math.radians(0))

mesh.update()
