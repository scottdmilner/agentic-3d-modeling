import bpy
import numpy as np

# Reset scene and 3D cursor
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

bpy.context.scene.cursor.location = (0, 0, 0)

# Create base high-density icosphere for detail capture
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=6, radius=1.2, location=(0, 0, 0))
obj = bpy.context.active_object
obj.name = "Coral_Dome"

bpy.context.view_layer.objects.active = obj
obj.select_set(True)

mesh = obj.data
verts = mesh.vertices
N = len(verts)

# Extract vertex coordinates into Numpy array
coords = np.empty(N * 3, dtype=np.float32)
verts.foreach_get("co", coords)
coords = coords.reshape((N, 3))

# Compute normalized unit vectors
norms = np.linalg.norm(coords, axis=1, keepdims=True)
norms = np.maximum(norms, 1e-6)
U = coords / norms

# Shape deformation: Flatten bottom into a rounded dome profile
z_raw = U[:, 2]
dome_z_scale = np.where(z_raw < 0, 0.35 + 0.65 * (1.0 + z_raw)**2, 1.0)
coords[:, 2] *= dome_z_scale

# Re-compute directions on deformed dome
norms_deformed = np.linalg.norm(coords, axis=1, keepdims=True)
U_def = coords / norms_deformed

# Large scale organic surface variation
macro_noise = 0.04 * np.sin(2.5 * U_def[:, 0]) * np.cos(2.5 * U_def[:, 1]) + 0.03 * np.cos(4.0 * U_def[:, 2])

# Helper function to generate evenly distributed seeds on sphere
def generate_seeds(n_seeds, seed_val=42):
    np.random.seed(seed_val)
    golden_ratio = (1.0 + 5.0**0.5) / 2.0
    i = np.arange(n_seeds)
    phi = np.arccos(1.0 - 2.0 * (i + 0.5) / n_seeds)
    theta = 2.0 * np.pi * i / golden_ratio
    
    x = np.sin(phi) * np.cos(theta)
    y = np.sin(phi) * np.sin(theta)
    z = np.cos(phi)
    
    seeds = np.stack([x, y, z], axis=1)
    seeds += np.random.normal(0, 0.05, seeds.shape)
    seeds /= np.linalg.norm(seeds, axis=1, keepdims=True)
    return seeds

# 1. Primary Corallites (Large Pitted Cells)
N_seeds1 = 180
seeds1 = generate_seeds(N_seeds1, seed_val=101)

cos_sim1 = np.clip(np.dot(U_def, seeds1.T), -1.0, 1.0)
dist_sq1 = 2.0 * (1.0 - cos_sim1)

part1 = np.partition(dist_sq1, 1, axis=1)
d1_1 = np.sqrt(np.maximum(0.0, part1[:, 0]))
d2_1 = np.sqrt(np.maximum(0.0, part1[:, 1]))
idx1_1 = np.argmin(dist_sq1, axis=1)

w1 = d2_1 - d1_1  # Ridge wall distance metric

# Primary cell walls and deep concave pits
H_wall1 = 0.11 * np.exp(-(w1 / 0.038)**2) * (1.0 - np.exp(-(d1_1 / 0.02)**2))
D_pit1 = -0.14 * np.exp(-(d1_1 / 0.095)**2)

# Vectorized Septa (radiating internal blade ridges inside each corallite)
up = np.array([0.0, 0.0, 1.0])
alt_up = np.array([1.0, 0.0, 0.0])

dots_up = np.abs(seeds1[:, 2])
use_alt = dots_up > 0.98

up_vecs = np.tile(up, (len(seeds1), 1))
up_vecs[use_alt] = alt_up

T1 = np.cross(seeds1, up_vecs)
T1 /= np.linalg.norm(T1, axis=1, keepdims=True)
T2 = np.cross(seeds1, T1)
T2 /= np.linalg.norm(T2, axis=1, keepdims=True)

v_seed1 = seeds1[idx1_1]
v_T1 = T1[idx1_1]
v_T2 = T2[idx1_1]

V_rel = U_def - v_seed1
x_loc = np.sum(V_rel * v_T1, axis=1)
y_loc = np.sum(V_rel * v_T2, axis=1)
theta_septa = np.arctan2(y_loc, x_loc)

S_septa = 0.02 * np.cos(12 * theta_septa) * np.exp(-((d1_1 - 0.055) / 0.038)**2)

# 2. Secondary Corallites (Multi-scale small cell network)
N_seeds2 = 650
seeds2 = generate_seeds(N_seeds2, seed_val=202)

cos_sim2 = np.clip(np.dot(U_def, seeds2.T), -1.0, 1.0)
dist_sq2 = 2.0 * (1.0 - cos_sim2)

part2 = np.partition(dist_sq2, 1, axis=1)
d1_2 = np.sqrt(np.maximum(0.0, part2[:, 0]))
d2_2 = np.sqrt(np.maximum(0.0, part2[:, 1]))
w2 = d2_2 - d1_2

H_wall2 = 0.03 * np.exp(-(w2 / 0.022)**2)
D_pit2 = -0.02 * np.exp(-(d1_2 / 0.035)**2)

# Combine all procedural displacements
total_disp = D_pit1 + H_wall1 + S_septa + D_pit2 + H_wall2 + macro_noise

# Apply displacement along surface normals
coords += U_def * total_disp[:, np.newaxis]

# Base undercut (curves inward underneath for deep shadow contrast)
z_vals = coords[:, 2]
tuck_mask = z_vals < 0.0
tuck_factor = np.maximum(0.0, -z_vals[tuck_mask] / 0.45)
coords[tuck_mask, 0] *= (1.0 - 0.3 * tuck_factor**1.5)
coords[tuck_mask, 1] *= (1.0 - 0.3 * tuck_factor**1.5)
coords[tuck_mask, 2] -= 0.06 * tuck_factor

# Write modified coordinates back to Blender mesh
flat_coords = coords.astype(np.float32).ravel()
verts.foreach_set("co", flat_coords)

mesh.update()

# Set smooth shading
bpy.ops.object.shade_smooth()

# Subdivision surface modifier to yield fine organic surface curvature
subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 1