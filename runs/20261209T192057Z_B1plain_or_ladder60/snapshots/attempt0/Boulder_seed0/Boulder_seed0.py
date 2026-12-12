import bpy
import numpy as np

# 1. Clear existing scene objects and mesh data
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for mesh_block in bpy.data.meshes:
    bpy.data.meshes.remove(mesh_block)

# 2. Procedural Noise Engine (Vectorized 3D Multi-Harmonic Noise in NumPy)
def generate_sandstone_noise(pts):
    """
    Computes multi-frequency 3D surface noise with ridge erosion 
    and micro-pitting for sandstone texture simulation.
    """
    total_noise = np.zeros(len(pts), dtype=np.float32)
    
    # Octave parameters: (frequency, amplitude, rotation_axis, rotation_angle)
    octaves = [
        # Macro geometric undulations
        (0.65, 0.28, [0.577, 0.577, 0.577], 0.85),
        (1.35, 0.14, [-0.4, 0.8, 0.4], 1.72),
        (2.70, 0.07, [0.8, -0.5, 0.3], 2.45),
        # Mid-scale weathering channels and scoop pockets
        (5.20, 0.035, [0.2, 0.3, -0.9], 3.88),
        (10.5, 0.018, [-0.7, 0.2, 0.6], 4.31),
        # Fine granular pitting and sandstone surface grain
        (22.0, 0.009, [0.6, -0.7, -0.3], 5.12),
        (45.0, 0.004, [-0.3, -0.5, 0.8], 6.20),
    ]
    
    for freq, amp, axis, angle in octaves:
        axis = np.array(axis, dtype=np.float32)
        axis /= np.linalg.norm(axis)
        cos_a = np.cos(angle)
        sin_a = np.sin(angle)
        ux, uy, uz = axis
        
        # 3D Rotation matrix to destroy grid alignment across octaves
        R = np.array([
            [cos_a + ux**2*(1-cos_a), ux*uy*(1-cos_a) - uz*sin_a, ux*uz*(1-cos_a) + uy*sin_a],
            [uy*ux*(1-cos_a) + uz*sin_a, cos_a + uy**2*(1-cos_a), uy*uz*(1-cos_a) - ux*sin_a],
            [uz*ux*(1-cos_a) - uy*sin_a, uz*uy*(1-cos_a) + ux*sin_a, cos_a + uz**2*(1-cos_a)]
        ], dtype=np.float32)
        
        p_rot = (pts @ R.T) * freq
        
        # 3D harmonic wave combination
        n1 = np.sin(p_rot[:, 0]) * np.cos(p_rot[:, 1] + 0.5)
        n2 = np.sin(p_rot[:, 1] * 1.3 + p_rot[:, 2]) * np.cos(p_rot[:, 2] * 0.8 - p_rot[:, 0])
        n3 = np.cos(p_rot[:, 2] * 1.7 + p_rot[:, 0] * 0.9) * np.sin(p_rot[:, 0] * 1.1 + p_rot[:, 1])
        
        octave_val = (n1 + n2 + n3) / 2.2
        
        # Create sharp erosion ridges for mid-frequencies
        if 2.0 < freq < 15.0:
            octave_val = 0.45 - np.abs(octave_val)
            
        total_noise += octave_val * amp
        
    return total_noise


# 3. Create Base Geometry
bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, 0, 0))
boulder_obj = bpy.context.active_object
boulder_obj.name = "Weathered_Sandstone_Boulder"

# Initial proportions: wide, low-profile silhouette
boulder_obj.scale = (2.4, 1.75, 0.85)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

# Subdivide into dense quad mesh for displacement detail
subsurf = boulder_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 6
subsurf.render_levels = 6
bpy.ops.object.modifier_apply(modifier=subsurf.name)

# 4. Extract Vertex Coordinates for NumPy Vector Processing
mesh = boulder_obj.data
v_count = len(mesh.vertices)
coords = np.empty((v_count, 3), dtype=np.float32)
mesh.vertices.foreach_get('co', coords.ravel())

# 5. Apply Geological Deformations

# --- Feature A: Radial Asymmetry & Irregular Boundary ---
x, y, z = coords[:, 0], coords[:, 1], coords[:, 2]
r_xy = np.sqrt(x**2 + y**2) + 1e-6
theta = np.arctan2(y, x)

r_distortion = (1.0 
                + 0.16 * np.sin(2.0 * theta + 0.3) 
                + 0.12 * np.cos(3.0 * theta - 0.8) 
                + 0.07 * np.sin(5.0 * theta + 1.6)
                + 0.04 * np.cos(7.0 * theta - 0.4))

coords[:, 0] *= r_distortion
coords[:, 1] *= r_distortion

x, y, z = coords[:, 0], coords[:, 1], coords[:, 2]

# --- Feature B: Broad Flat Top Profile ---
z_max = np.max(z)
z_min = np.min(z)
z_norm = (z - z_min) / (z_max - z_min + 1e-6)

# Smooth blending mask for upper section
top_mask = np.clip((z_norm - 0.40) / 0.60, 0.0, 1.0)
top_smooth = top_mask * top_mask * (3.0 - 2.0 * top_mask)

# Flatten upper top face with subtle wind-erosion tilt
target_flat_z = z_max * 0.70 + 0.07 * x - 0.05 * y
coords[:, 2] = z * (1.0 - top_smooth * 0.68) + target_flat_z * (top_smooth * 0.68)

# Flared rim expanding top edge of sedimentary slab
rim_flare = 1.0 + top_smooth * 0.10 * (1.0 - np.clip((z_norm - 0.85) / 0.15, 0.0, 1.0))
coords[:, 0] *= rim_flare
coords[:, 1] *= rim_flare

# --- Feature C: Horizontal Sedimentary Strata (Bedding Ledges) ---
z_curr = coords[:, 2]
strata_freq = 7.0
strata_phase = z_curr * strata_freq + 0.35 * np.sin(coords[:, 0] * 1.1) + 0.35 * np.cos(coords[:, 1] * 1.1)
strata_wave = np.sin(strata_phase) + 0.30 * np.sin(2.0 * strata_phase + 0.4)
strata_step = np.tanh(3.8 * strata_wave)

# Side mask (strata terraces prominent on sides, soft on top)
side_mask = 1.0 - np.power(top_smooth, 1.6)

dir_x = coords[:, 0] / r_xy
dir_y = coords[:, 1] / r_xy

strata_displacement = strata_step * 0.08 * side_mask
coords[:, 0] += dir_x * strata_displacement
coords[:, 1] += dir_y * strata_displacement
coords[:, 2] += strata_step * 0.022 * side_mask

# --- Feature D: Sheer Vertical Fractures & Joint Planes ---
p1 = coords[:, 0] * 0.707 + coords[:, 1] * 0.707
p2 = coords[:, 0] * -0.600 + coords[:, 1] * 0.800
fracture_mask = np.maximum(
    np.tanh(5.5 * (np.sin(p1 * 1.7) - 0.76)),
    np.tanh(5.5 * (np.sin(p2 * 1.4 + 1.1) - 0.80))
) * side_mask

coords[:, 0] -= dir_x * fracture_mask * 0.13
coords[:, 1] -= dir_y * fracture_mask * 0.13

# --- Feature E: Multi-Scale Noise & Surface Weathering ---
noise_disp = generate_sandstone_noise(coords)
norm_approx = coords / (np.linalg.norm(coords, axis=1, keepdims=True) + 1e-6)
coords += norm_approx * noise_disp[:, np.newaxis]

# --- Feature F: Fine Top Surface Pitting & Scoops ---
top_pitting = (np.sin(coords[:, 0] * 32.0) * np.cos(coords[:, 1] * 32.0) +
               np.sin(coords[:, 1] * 48.0 + coords[:, 0] * 18.0)) * 0.007
coords[:, 2] += np.where(top_smooth > 0.4, top_pitting, 0.0)

# --- Feature G: Base Ground Flatness Alignment ---
z_min_final = np.min(coords[:, 2])
coords[:, 2] -= z_min_final

# Flatten bottom contact area so boulder rests solidly on origin plane
ground_contact_mask = np.clip((0.14 - coords[:, 2]) / 0.14, 0.0, 1.0)
coords[:, 2] *= (1.0 - ground_contact_mask * 0.75)

# 6. Update Mesh Geometry and Normals
mesh.vertices.foreach_set('co', coords.ravel())
mesh.update()

# Set smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

mesh.calc_normals()
mesh.update()

# Add Weighted Normal modifier for crisp sedimentary edge definition
weighted_normal = boulder_obj.modifiers.new(name="WeightedNormal", type='WEIGHTED_NORMAL')
weighted_normal.keep_sharp = True
