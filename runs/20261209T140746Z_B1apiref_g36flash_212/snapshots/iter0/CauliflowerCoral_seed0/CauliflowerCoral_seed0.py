import math
import bmesh
import bpy
import numpy as np

# ---------------------------------------------------------
# 1. Clear Scene and Initialize Context
# ---------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.cursor.location = (0, 0, 0)

# ---------------------------------------------------------
# 2. Create High-Density Base Geometry (Icosphere)
# ---------------------------------------------------------
bm = bmesh.new()
# Subdivisions 5 generates 10,242 vertices and 20,480 faces for smooth performance and rich organic detail
bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.0)

mesh = bpy.data.meshes.new("CauliflowerCoral_Mesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("CauliflowerCoral", mesh)
bpy.context.collection.objects.link(obj)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# ---------------------------------------------------------
# 3. Procedural Deformation with Numpy Math
# ---------------------------------------------------------
num_verts = len(mesh.vertices)
verts = np.empty((num_verts, 3), dtype=np.float32)
mesh.vertices.foreach_get("co", verts.reshape(-1))

# Overall mound proportions: low and wide cauliflower shape
sx, sy, sz = 1.35, 1.25, 0.75

# Rescale base coordinates
x_base = verts[:, 0] * sx
y_base = verts[:, 1] * sy
z_base = verts[:, 2] * sz

# Compress the bottom (z < -0.05) to form a flat attachment substrate
bottom_mask = z_base < -0.05
z_base[bottom_mask] = -0.05 + (z_base[bottom_mask] + 0.05) * 0.30

coords = np.column_stack([x_base, y_base, z_base])

# ---------------------------------------------------------
# Level 1: Primary Cauliflower Florets / Lobes
# ---------------------------------------------------------
N1 = 48  # Number of primary floret centers across the dome
golden_angle = math.pi * (3.0 - math.sqrt(5.0))
primary_seeds = []

for k in range(N1):
    zk_raw = 0.02 + 0.93 * (k / (N1 - 1))
    rk = math.sqrt(max(0.0, 1.0 - zk_raw * zk_raw))
    phi = k * golden_angle

    xk = rk * math.cos(phi) * sx
    yk = rk * math.sin(phi) * sy
    zk = zk_raw * sz
    primary_seeds.append([xk, yk, zk])

primary_seeds = np.array(primary_seeds, dtype=np.float32)

# Distance matrix to primary seeds (V, N1)
diff1 = coords[:, None, :] - primary_seeds[None, :, :]
dist1 = np.linalg.norm(diff1, axis=2)

partition1 = np.partition(dist1, 1, axis=1)
d1 = partition1[:, 0]  # Nearest seed distance
d2 = partition1[:, 1]  # 2nd nearest seed distance (defines crevices)

sigma1 = 0.32
delta1 = 0.065
A1 = 0.30

# Lobe bulge with deep natural crevice valleys between florets
h1 = (
    A1
    * np.exp(-((d1 / sigma1) ** 2))
    * (1.0 - np.exp(-np.maximum(0.0, d2 - d1) / delta1))
)

# ---------------------------------------------------------
# Level 2: Secondary Knobby Sub-lobes (Verrucae Clusters)
# ---------------------------------------------------------
secondary_seeds = []
np.random.seed(101)

for p_seed in primary_seeds:
    secondary_seeds.append(p_seed)  # Center knob

    p_norm = np.linalg.norm(p_seed)
    up = p_seed / p_norm if p_norm > 1e-4 else np.array([0, 0, 1.0])

    t1 = np.array([-up[1], up[0], 0.0])
    if np.linalg.norm(t1) < 1e-4:
        t1 = np.array([1.0, 0.0, 0.0])
    t1 /= np.linalg.norm(t1)
    t2 = np.cross(up, t1)

    num_sub = 5
    r_sub = 0.125
    for m in range(num_sub):
        angle = m * (2.0 * math.pi / num_sub) + np.random.uniform(-0.15, 0.15)
        offset = (
            math.cos(angle) * t1 + math.sin(angle) * t2
        ) * r_sub
        secondary_seeds.append(p_seed + offset)

secondary_seeds = np.array(secondary_seeds, dtype=np.float32)

# Distance matrix to secondary sub-seeds (V, N2)
diff2 = coords[:, None, :] - secondary_seeds[None, :, :]
dist2 = np.linalg.norm(diff2, axis=2)

partition2 = np.partition(dist2, 1, axis=1)
e1 = partition2[:, 0]
e2 = partition2[:, 1]

sigma2 = 0.105
delta2 = 0.032
A2 = 0.11

h2 = (
    A2
    * np.exp(-((e1 / sigma2) ** 2))
    * (1.0 - np.exp(-np.maximum(0.0, e2 - e1) / delta2))
)

# ---------------------------------------------------------
# Level 3: Fine Granular Surface Bumps (Polyp Texture)
# ---------------------------------------------------------
cx, cy, cz = coords[:, 0], coords[:, 1], coords[:, 2]

f1 = 42.0
g1 = 0.016 * (
    np.sin(f1 * cx + 1.1) * np.cos(f1 * cy + 0.5)
    + np.sin(f1 * cy + 2.3) * np.cos(f1 * cz + 1.7)
    + np.sin(f1 * cz + 0.4) * np.cos(f1 * cx + 2.9)
)

f2 = 90.0
g2 = 0.007 * (
    np.sin(f2 * cx + 3.2) * np.cos(f2 * cy + 1.4)
    + np.sin(f2 * cy + 0.8) * np.cos(f2 * cz + 2.1)
    + np.sin(f2 * cz + 1.9) * np.cos(f2 * cx + 0.7)
)

f3 = 18.0
g3 = 0.022 * (
    np.sin(f3 * cx + 0.5) * np.sin(f3 * cy + 1.2) * np.sin(f3 * cz + 0.8)
)

granular = g1 + g2 + g3

# ---------------------------------------------------------
# Combine Displacements and Apply to Mesh
# ---------------------------------------------------------
# Smooth fade mask so displacement vanishes near the attachment plane
fade_mask = np.clip((coords[:, 2] + 0.08) / 0.25, 0.0, 1.0)
fade_mask = fade_mask**1.8

total_disp = (h1 + h2 + granular) * fade_mask

# Outward displacement direction centered slightly below origin
outward_dirs = coords - np.array([0.0, 0.0, -0.15], dtype=np.float32)
outward_norms = np.linalg.norm(outward_dirs, axis=1, keepdims=True)
outward_norms[outward_norms == 0] = 1.0
outward_dirs /= outward_norms

final_coords = coords + outward_dirs * total_disp[:, None]

# Update object mesh
mesh.vertices.foreach_set("co", final_coords.reshape(-1))
mesh.update()

# ---------------------------------------------------------
# 4. Modifiers and Final Polish
# ---------------------------------------------------------
bpy.ops.object.shade_smooth()

# Add Subdivision Surface modifier for smooth floret silhouettes
subsurf = obj.modifiers.new(name="Subsurf", type="SUBSURF")
subsurf.levels = 1
subsurf.render_levels = 2
