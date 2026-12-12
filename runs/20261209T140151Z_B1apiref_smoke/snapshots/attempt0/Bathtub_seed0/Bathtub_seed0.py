import bpy
import bmesh
import math
import mathutils
import numpy as np

# -------------------------------------------------------------------------
# 1. Clear Scene
# -------------------------------------------------------------------------
if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# Reset 3D cursor position
bpy.context.scene.cursor.location = (0, 0, 0)

# -------------------------------------------------------------------------
# 2. Profile Generation Function
# -------------------------------------------------------------------------
def generate_bathtub_profile():
    """
    Generates a detailed cross-sectional profile (r, z) from the inner drain
    out to the outer wall and down to the platform base.
    """
    profile = []

    # Helper to add sampled segment
    def add_segment(r_start, z_start, r_end, z_end, count, zone, curve_type='linear'):
        for i in range(count):
            t = i / float(count)
            if curve_type == 'ease_in':
                st = t * t
            elif curve_type == 'ease_out':
                st = 1.0 - (1.0 - t) * (1.0 - t)
            elif curve_type == 'smoothstep':
                st = 3.0 * t * t - 2.0 * t * t * t
            else:
                st = t
            r = r_start + st * (r_end - r_start)
            z = z_start + st * (z_end - z_start)
            profile.append({'r': r, 'z': z, 'zone': zone})

    # A. Drain Stopper & Assembly (Center)
    profile.append({'r': 0.000, 'z': 0.058, 'zone': 'drain'})
    profile.append({'r': 0.032, 'z': 0.058, 'zone': 'drain'})
    profile.append({'r': 0.034, 'z': 0.052, 'zone': 'drain'})
    profile.append({'r': 0.042, 'z': 0.052, 'zone': 'drain'})
    profile.append({'r': 0.044, 'z': 0.065, 'zone': 'drain'})

    # B. Inner Tub Floor (gentle slope towards drain)
    add_segment(0.044, 0.065, 0.440, 0.075, count=10, zone='inner', curve_type='ease_out')

    # C. Inner Bowl Wall (sweeping organic curve to top rim)
    add_segment(0.440, 0.075, 0.770, 0.580, count=24, zone='inner', curve_type='smoothstep')

    # D. Wide Flat Rim (slightly crowned top surface)
    add_segment(0.770, 0.580, 0.840, 0.585, count=5, zone='rim', curve_type='ease_out')
    add_segment(0.840, 0.585, 0.900, 0.580, count=5, zone='rim', curve_type='ease_in')

    # E. Outer Body Wall (smooth organic flare down to base)
    add_segment(0.900, 0.580, 0.670, 0.045, count=28, zone='outer', curve_type='smoothstep')

    # F. Base Platform Reveal & Shadow Gap
    profile.append({'r': 0.650, 'z': 0.045, 'zone': 'base'})
    profile.append({'r': 0.640, 'z': 0.040, 'zone': 'base'})
    profile.append({'r': 0.665, 'z': 0.040, 'zone': 'base'})

    # G. Platform Base Side & Bottom
    add_segment(0.665, 0.040, 0.665, 0.000, count=6, zone='base', curve_type='linear')
    profile.append({'r': 0.000, 'z': 0.000, 'zone': 'base'})

    return profile

# -------------------------------------------------------------------------
# 3. Construct Tub Mesh via BMesh
# -------------------------------------------------------------------------
profile = generate_bathtub_profile()
bm = bmesh.new()

A_AXIS = 0.92  # Length radius (overall length ~ 1.84m)
B_AXIS = 0.54  # Width radius  (overall width ~ 1.08m)
N_ANGULAR = 128  # High resolution angular segments

grid = []
outer_verts = []

for p in profile:
    r_val = p['r']
    z_val = p['z']
    zone = p['zone']
    ring = []

    if r_val == 0.0:
        # Polar center vertex
        v = bm.verts.new((0.0, 0.0, z_val))
        ring.append(v)
    else:
        for j in range(N_ANGULAR):
            theta = (2.0 * math.pi * j) / N_ANGULAR
            cos_t = math.cos(theta)
            sin_t = math.sin(theta)

            # Radial calculation for oval shape
            x = r_val * A_AXIS * cos_t
            y = r_val * B_AXIS * sin_t

            # Elegant end elevation (soaking tub slipper shape)
            if z_val > 0.10:
                lift_weight = math.pow((z_val - 0.10) / 0.48, 1.4)
                z_lift = 0.045 * (cos_t ** 2) * lift_weight
            else:
                z_lift = 0.0

            z = z_val + z_lift
            v = bm.verts.new((x, y, z))

            if zone == 'outer':
                outer_verts.append(v)

            ring.append(v)

    grid.append(ring)

# Connect Rings with Quad / Triangle Faces
for i in range(len(profile) - 1):
    p1 = profile[i]
    p2 = profile[i + 1]
    ring1 = grid[i]
    ring2 = grid[i + 1]

    r1_zero = (p1['r'] == 0.0)
    r2_zero = (p2['r'] == 0.0)

    if r1_zero:
        v0 = ring1[0]
        for j in range(N_ANGULAR):
            j_next = (j + 1) % N_ANGULAR
            bm.faces.new((v0, ring2[j], ring2[j_next]))
    elif r2_zero:
        v0 = ring2[0]
        for j in range(N_ANGULAR):
            j_next = (j + 1) % N_ANGULAR
            bm.faces.new((ring1[j_next], ring1[j], v0))
    else:
        for j in range(N_ANGULAR):
            j_next = (j + 1) % N_ANGULAR
            v1 = ring1[j]
            v2 = ring1[j_next]
            v3 = ring2[j_next]
            v4 = ring2[j]
            bm.faces.new((v1, v2, v3, v4))

# Recalculate face normals
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

# -------------------------------------------------------------------------
# 4. Apply Procedural 3D Voronoi Hammered Texture to Outer Body
# -------------------------------------------------------------------------
if outer_verts:
    coords = np.array([v.co for v in outer_verts], dtype=np.float32)

    # 3D Voronoi Seed distribution
    np.random.seed(108)
    n_seeds = 240
    seeds = np.random.uniform(
        low=[-1.2, -0.8, -0.1],
        high=[1.2, 0.8, 0.7],
        size=(n_seeds, 3)
    ).astype(np.float32)

    # Scale coordinates for dimple size/frequency
    scale = 18.0
    scaled_coords = coords * scale
    scaled_seeds = seeds * scale

    num_v = len(coords)
    d1 = np.empty(num_v, dtype=np.float32)
    d2 = np.empty(num_v, dtype=np.float32)

    # Vectorized computation in chunks
    chunk_size = 1000
    for start in range(0, num_v, chunk_size):
        end = min(start + chunk_size, num_v)
        diffs = scaled_coords[start:end, None, :] - scaled_seeds[None, :, :]
        dists_sq = np.sum(diffs ** 2, axis=2)
        part = np.partition(dists_sq, 1, axis=1)
        d1[start:end] = np.sqrt(part[:, 0])
        d2[start:end] = np.sqrt(part[:, 1])

    # Dimple metric (concave hammered facets)
    cell_val = (d2 - d1) * 0.75 - d1 * 0.25
    c_min, c_max = cell_val.min(), cell_val.max()
    cell_norm = (cell_val - c_min) / (c_max - c_min + 1e-6)

    # Depth of hammered dimples (3mm)
    depth = 0.003

    # Displace outer vertices along radial outward vectors
    for idx, v in enumerate(outer_verts):
        nx = v.co.x / (A_AXIS * A_AXIS)
        ny = v.co.y / (B_AXIS * B_AXIS)
        nz = 0.03
        norm_len = math.sqrt(nx * nx + ny * ny + nz * nz)
        nx /= norm_len
        ny /= norm_len
        nz /= norm_len

        disp = (cell_norm[idx] - 0.6) * depth
        v.co.x += nx * disp
        v.co.y += ny * disp
        v.co.z += nz * disp

# -------------------------------------------------------------------------
# 5. Finalize Mesh Object & Apply Smooth Shading
# -------------------------------------------------------------------------
mesh_data = bpy.data.meshes.new("FreestandingSoakingBathtubMesh")
bm.to_mesh(mesh_data)
bm.free()

mesh_data.update()

tub_object = bpy.data.objects.new("FreestandingSoakingBathtub", mesh_data)
bpy.context.collection.objects.link(tub_object)

# Make active
bpy.context.view_layer.objects.active = tub_object
tub_object.select_set(True)

# Set per-face smooth shading
for poly in tub_object.data.polygons:
    poly.use_smooth = True

# Add Subdivision Surface Modifier for pristine smooth finish
subsurf_mod = tub_object.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf_mod.levels = 1
subsurf_mod.render_levels = 2

# -------------------------------------------------------------------------
# 6. Setup Clean Porcelain & Chrome Materials
# -------------------------------------------------------------------------
mat_white = bpy.data.materials.new(name="Bathtub_White_Porcelain")
mat_white.use_nodes = True
nodes_white = mat_white.node_tree.nodes
bsdf_white = nodes_white.get("Principled BSDF")
if bsdf_white:
    bsdf_white.inputs["Base Color"].default_value = (0.96, 0.96, 0.97, 1.0)
    bsdf_white.inputs["Roughness"].default_value = 0.15

mat_chrome = bpy.data.materials.new(name="Drain_Chrome")
mat_chrome.use_nodes = True
nodes_chrome = mat_chrome.node_tree.nodes
bsdf_chrome = nodes_chrome.get("Principled BSDF")
if bsdf_chrome:
    bsdf_chrome.inputs["Base Color"].default_value = (0.9, 0.9, 0.95, 1.0)
    bsdf_chrome.inputs["Metallic"].default_value = 1.0
    bsdf_chrome.inputs["Roughness"].default_value = 0.05

tub_object.data.materials.append(mat_white)
tub_object.data.materials.append(mat_chrome)

# Assign Chrome material to drain faces
for poly in tub_object.data.polygons:
    # Check if face centers are within drain radius
    center_xy_dist = math.sqrt(poly.center.x**2 + poly.center.y**2)
    if center_xy_dist < 0.05 and poly.center.z < 0.07:
        poly.material_index = 1
    else:
        poly.material_index = 0