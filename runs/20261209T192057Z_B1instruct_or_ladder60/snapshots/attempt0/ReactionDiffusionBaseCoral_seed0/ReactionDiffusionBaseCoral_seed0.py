import bpy
import numpy as np
import math

# Clear default scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# Create base cube primitive to ensure 100% clean quad topology (no poles/triangles at caps)
bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, 0, 0))
coral_obj = bpy.context.active_object
coral_obj.name = "CoralDome"

# Subdivide base cube to generate high-density quad grid (~24.5k vertices)
subsurf_base = coral_obj.modifiers.new(name="Subsurf_Base", type='SUBSURF')
subsurf_base.levels = 6
subsurf_base.render_levels = 6
bpy.ops.object.modifier_apply(modifier="Subsurf_Base")

# Extract vertex coordinates for vectorized numpy operations
mesh = coral_obj.data
num_verts = len(mesh.vertices)
verts_co = np.empty((num_verts, 3), dtype=np.float32)
mesh.vertices.foreach_get("co", verts_co.ravel())

# Spherize base coordinates to unit sphere
norms = np.linalg.norm(verts_co, axis=1, keepdims=True)
norms[norms == 0] = 1.0
verts_unit = verts_co / norms

# Generate organic Voronoi cell seeds distributed on upper hemisphere
num_seeds = 160
np.random.seed(101)

seed_indices = np.arange(num_seeds, dtype=np.float32)
golden_ratio = (1.0 + 5.0**0.5) / 2.0
theta = 2.0 * np.pi * seed_indices / golden_ratio
cos_phi = 1.0 - 0.84 * (seed_indices / num_seeds)
sin_phi = np.sqrt(np.maximum(0.0, 1.0 - cos_phi**2))

sx = sin_phi * np.cos(theta)
sy = sin_phi * np.sin(theta)
sz = cos_phi

seeds = np.column_stack([sx, sy, sz])
# Add organic jitter to break perfect symmetry
seeds += np.random.normal(0, 0.055, seeds.shape).astype(np.float32)
seeds /= np.linalg.norm(seeds, axis=1, keepdims=True)

# Assign per-seed properties for internal cell septa (radiating ribs)
septa_counts = np.random.choice([10, 12, 14, 16], size=num_seeds).astype(np.float32)
random_vecs = np.random.normal(0, 1, (num_seeds, 3)).astype(np.float32)
tangent1 = random_vecs - np.sum(random_vecs * seeds, axis=1, keepdims=True) * seeds
tangent1 /= np.linalg.norm(tangent1, axis=1, keepdims=True)
tangent2 = np.cross(seeds, tangent1)

# Compute distances to nearest and second-nearest seeds for cellular Voronoi patterning
dot_products = np.dot(verts_unit, seeds.T)

# Find top 2 nearest seeds for each vertex
top2_indices = np.argpartition(dot_products, -2, axis=1)[:, -2:]
top2_values = np.take_along_axis(dot_products, top2_indices, axis=1)

top2_sort = np.argsort(top2_values, axis=1)
dot1 = np.take_along_axis(top2_values, top2_sort[:, 1:2], axis=1).squeeze()
dot2 = np.take_along_axis(top2_values, top2_sort[:, 0:1], axis=1).squeeze()
seed1_idx = np.take_along_axis(top2_indices, top2_sort[:, 1:2], axis=1).squeeze()

# Calculate spherical Voronoi distances d1 (cell center) and d2 (neighbor)
d1 = np.sqrt(np.maximum(0.0, 2.0 - 2.0 * dot1))
d2 = np.sqrt(np.maximum(0.0, 2.0 - 2.0 * dot2))
w = d2 - d1  # Ridge proximity metric

# 1. Raised network ridges between cells
sigma_ridge = 0.048
h_ridge = 0.17 * np.exp(- (w / sigma_ridge)**2)

# 2. Deeply pitted concave cell bowls
sigma_bowl = 0.115
h_bowl = -0.22 * np.exp(- (d1 / sigma_bowl)**1.5)

# 3. Radiating septa ribs inside each cell
s1 = seeds[seed1_idx]
t1 = tangent1[seed1_idx]
t2 = tangent2[seed1_idx]
k_septa = septa_counts[seed1_idx]

delta = verts_unit - s1
proj_t1 = np.sum(delta * t1, axis=1)
proj_t2 = np.sum(delta * t2, axis=1)
angles = np.arctan2(proj_t2, proj_t1)

h_septa = 0.04 * np.cos(k_septa * angles) * (d1 / 0.14) * np.exp(- (d1 / 0.10)**2)

# 4. Raised central columella structure inside the pit
h_columella = 0.055 * np.exp(- (d1 / 0.032)**2)

# 5. Fine multi-scale skeletal surface pores
x_u, y_u, z_u = verts_unit[:, 0], verts_unit[:, 1], verts_unit[:, 2]
h_fine = 0.014 * (np.sin(36.0 * x_u) * np.sin(36.0 * y_u) * np.cos(36.0 * z_u) +
                  0.5 * np.cos(70.0 * x_u) * np.sin(70.0 * z_u))

# Fade cellular pattern smoothly towards the base rim
fade = np.clip((z_u + 0.12) / 0.35, 0.0, 1.0)
fade = fade * fade * (3.0 - 2.0 * fade)  # Smoothstep

total_disp = (h_ridge + h_bowl + h_septa + h_columella + h_fine) * fade

# Deform unit sphere into organic dome macro-geometry
dome_scale_xy = 1.80 * (1.0 + 0.10 * (1.0 - z_u**2))
dome_height_z = 1.40

is_upper = z_u >= -0.12
z_upper = (z_u + 0.12) * dome_height_z

# Recessed undercut base shape creating natural ambient shadow underneath
diff_z = np.maximum(0.0, -0.12 - z_u)
undercut_factor = np.where(is_upper, 1.0, np.maximum(0.25, 1.0 - 2.2 * (diff_z**1.4)))
z_lower = (z_u + 0.12) * 0.65

dome_x = x_u * dome_scale_xy * undercut_factor
dome_y = y_u * dome_scale_xy * undercut_factor
dome_z = np.where(is_upper, z_upper, z_lower)

dome_pos = np.column_stack([dome_x, dome_y, dome_z])

# Outward displacement normals
disp_normals = np.column_stack([x_u * dome_scale_xy, y_u * dome_scale_xy, np.maximum(0.15, z_u + 0.4)])
disp_normals /= np.linalg.norm(disp_normals, axis=1, keepdims=True)

# Apply displacement to final vertex positions
final_verts = dome_pos + disp_normals * total_disp[:, None]

# Write positions back to mesh
mesh.vertices.foreach_set("co", final_verts.ravel())
mesh.update()

# Enable Smooth Shading across all polygons
for poly in mesh.polygons:
    poly.use_smooth = True

# Add final Subdivision Surface modifier for clean smooth geometry
subsurf_final = coral_obj.modifiers.new(name="Subsurf_Final", type='SUBSURF')
subsurf_final.levels = 1
subsurf_final.render_levels = 1

# Recalculate mesh normals cleanly
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.normals_make_consistent(inside=False)
bpy.ops.object.mode_set(mode='OBJECT')