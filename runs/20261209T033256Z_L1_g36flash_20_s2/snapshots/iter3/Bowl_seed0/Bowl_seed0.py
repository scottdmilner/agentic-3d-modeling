import bpy
import math

# -------------------------------------------------------------------------
# Scene Cleanup
# -------------------------------------------------------------------------
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# -------------------------------------------------------------------------
# 1. Profile Generation for Lathe Construction (XZ Plane)
# -------------------------------------------------------------------------
profile = []

# Section 1: Interior cavity profile (center top down inside bowl to inner rim)
N_INT = 32
for i in range(N_INT):
    t = i / (N_INT - 1)
    # Smooth deep interior bowl curve
    r = 1.45 * (t ** 0.68)
    z = 0.06 + 0.82 * (t ** 1.6)
    profile.append((r, z, True))  # True = Interior material

# Section 2: Wide rounded rim crest
N_RIM = 14
r_inner, z_inner = profile[-1][0], profile[-1][1]
for i in range(1, N_RIM + 1):
    u = i / N_RIM
    angle = math.pi * u
    r = r_inner + 0.08 * math.sin(angle)
    z = z_inner + 0.045 * math.sin(angle * 0.95) - 0.035 * u
    profile.append((r, z, False))  # False = Exterior material

# Section 3: Smooth outer wall curve (dropping from outer rim to base foot)
N_EXT = 32
r_ext_start, z_ext_start = profile[-1][0], profile[-1][1]
r_foot, z_foot = 0.56, 0.02
for i in range(1, N_EXT + 1):
    s = i / N_EXT
    r = r_ext_start * ((1.0 - s) ** 0.62) + r_foot * (s ** 1.25)
    z = z_ext_start * (1.0 - s) + z_foot * s
    profile.append((r, z, False))

# Section 4: Foot ring and recessed flat base
profile.append((0.56, 0.00, False))   # Outer foot ring contact point
profile.append((0.50, 0.00, False))   # Foot bottom flat zone
profile.append((0.46, 0.022, False))  # Inner foot recess notch

# Recessed bottom center
N_BASE = 8
for i in range(1, N_BASE + 1):
    w = i / N_BASE
    r = 0.46 * (1.0 - w)
    z = 0.022 + 0.006 * math.sin((1.0 - w) * math.pi)
    profile.append((r, z, False))

# -------------------------------------------------------------------------
# 2. Revolve Profile into 3D Quad Mesh
# -------------------------------------------------------------------------
S = 72  # Radial segments
V_prof = len(profile)

verts = []
faces = []
face_materials = []

# Generate Vertices
# Index 0: Top interior center (r=0)
verts.append((0.0, 0.0, profile[0][1]))

# Ring vertices for intermediate profile points (1 to V_prof - 2)
for j in range(1, V_prof - 1):
    r, z, _ = profile[j]
    for k in range(S):
        angle = 2.0 * math.pi * k / S
        x = r * math.cos(angle)
        y = r * math.sin(angle)
        verts.append((x, y, z))

# Index last: Bottom exterior center (r=0)
verts.append((0.0, 0.0, profile[-1][1]))
bottom_center_idx = len(verts) - 1

def ring_vidx(j_idx, k_idx):
    return 1 + (j_idx - 1) * S + (k_idx % S)

# Generate Faces & Assign Material Flags
# Top fan (connecting center vertex 0 to first ring)
for k in range(S):
    k_next = (k + 1) % S
    v1 = 0
    v2 = ring_vidx(1, k_next)
    v3 = ring_vidx(1, k)
    faces.append([v1, v2, v3])
    face_materials.append(1 if profile[0][2] else 0)

# Intermediate Quad Rings
for j in range(1, V_prof - 2):
    is_int = profile[j][2]
    mat_id = 1 if is_int else 0
    for k in range(S):
        k_next = (k + 1) % S
        v1 = ring_vidx(j, k)
        v2 = ring_vidx(j, k_next)
        v3 = ring_vidx(j + 1, k_next)
        v4 = ring_vidx(j + 1, k)
        faces.append([v1, v4, v3, v2])
        face_materials.append(mat_id)

# Bottom fan (connecting last ring to bottom center vertex)
j_last_ring = V_prof - 2
for k in range(S):
    k_next = (k + 1) % S
    v1 = ring_vidx(j_last_ring, k)
    v2 = ring_vidx(j_last_ring, k_next)
    v3 = bottom_center_idx
    faces.append([v3, v1, v2])
    face_materials.append(0)

# Build Mesh Data
mesh = bpy.data.meshes.new("ServingBowlMesh")
mesh.from_pydata(verts, [], faces)
mesh.update()

bowl_obj = bpy.data.objects.new("ServingBowl", mesh)
bpy.context.collection.objects.link(bowl_obj)
bpy.context.view_layer.objects.active = bowl_obj
bowl_obj.select_set(True)

# Smooth Shading
for poly in mesh.polygons:
    poly.use_smooth = True

# -------------------------------------------------------------------------
# 3. Materials Creation and Assignment
# -------------------------------------------------------------------------
# Slot 0: Exterior Dark Ceramic Material
mat_ext = bpy.data.materials.new(name="Dark_Exterior_Ceramic")
mat_ext.use_nodes = True
nodes_ext = mat_ext.node_tree.nodes
bsdf_ext = nodes_ext.get("Principled BSDF")
if bsdf_ext:
    bsdf_ext.inputs['Base Color'].default_value = (0.025, 0.025, 0.03, 1.0)
    bsdf_ext.inputs['Roughness'].default_value = 0.50

# Slot 1: Interior Deep Blue-Gray Glaze Material
mat_int = bpy.data.materials.new(name="Deep_BlueGray_Interior")
mat_int.use_nodes = True
nodes_int = mat_int.node_tree.nodes
bsdf_int = nodes_int.get("Principled BSDF")
if bsdf_int:
    bsdf_int.inputs['Base Color'].default_value = (0.035, 0.085, 0.145, 1.0)
    bsdf_int.inputs['Roughness'].default_value = 0.20

bowl_obj.data.materials.append(mat_ext)  # Slot 0
bowl_obj.data.materials.append(mat_int)  # Slot 1

# Apply assigned material indices per face
for idx, poly in enumerate(mesh.polygons):
    poly.material_index = face_materials[idx]

# -------------------------------------------------------------------------
# 4. Subdivision Polish Modifier
# -------------------------------------------------------------------------
subsurf = bowl_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Final transform cleanup
bowl_obj.location = (0.0, 0.0, 0.0)
bowl_obj.rotation_euler = (0.0, 0.0, 0.0)
bowl_obj.scale = (1.0, 1.0, 1.0)
