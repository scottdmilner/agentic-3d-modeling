import bpy
import bmesh
import math
import numpy as np

# Clear existing scene objects
if bpy.context.object:
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# Reset 3D cursor
bpy.context.scene.cursor.location = (0, 0, 0)

# ---------------------------------------------------------
# Profile Construction for Deep Serving Bowl
# ---------------------------------------------------------

profile_pts = []

# 1. Base center recess (bottom exterior)
profile_pts.append((0.0, 0.025))
profile_pts.append((0.28, 0.025))
profile_pts.append((0.34, 0.008))

# 2. Flat foot ring / circular base contact area
profile_pts.append((0.38, 0.0))
profile_pts.append((0.44, 0.0))

# 3. Outer base corner fillet transition to wall
profile_pts.append((0.48, 0.02))
profile_pts.append((0.52, 0.05))

# 4. Outer wall curve (organic flare expanding upwards and outwards)
num_outer = 32
p0_out = np.array([0.52, 0.05])
p1_out = np.array([0.75, 0.26])
p2_out = np.array([1.25, 0.60])
p3_out = np.array([1.52, 0.94])

for i in range(1, num_outer + 1):
    t = i / num_outer
    pt = (1 - t)**3 * p0_out + 3 * (1 - t)**2 * t * p1_out + 3 * (1 - t) * t**2 * p2_out + t**3 * p3_out
    profile_pts.append((float(pt[0]), float(pt[1])))

# Mark transition zone for material split near rim top
split_idx = len(profile_pts) - 1

# 5. Wide rounded rim profile (curls out slightly and rolls over into interior)
num_rim = 14
for i in range(1, num_rim + 1):
    t = i / num_rim
    angle = t * math.pi
    r = 1.48 + 0.08 * math.sin(angle) - 0.04 * (1 - math.cos(angle))
    z = 0.94 + 0.06 * math.sin(angle)
    profile_pts.append((float(r), float(z)))

# 6. Inner wall curve descending into cavity
num_inner = 32
p0_in = np.array([profile_pts[-1][0], profile_pts[-1][1]])
p1_in = np.array([1.22, 0.60])
p2_in = np.array([0.70, 0.26])
p3_in = np.array([0.40, 0.14])

for i in range(1, num_inner + 1):
    t = i / num_inner
    pt = (1 - t)**3 * p0_in + 3 * (1 - t)**2 * t * p1_in + 3 * (1 - t) * t**2 * p2_in + t**3 * p3_in
    profile_pts.append((float(pt[0]), float(pt[1])))

# 7. Inner bottom floor curve (smooth concave dish floor)
profile_pts.append((0.30, 0.12))
profile_pts.append((0.18, 0.105))
profile_pts.append((0.0, 0.10))

# ---------------------------------------------------------
# Revolve Profile into 3D Mesh
# ---------------------------------------------------------

n_segments = 96
verts = []
faces = []
face_materials = []
ring_indices = []

# Generate vertices for radial rings
for r, z in profile_pts:
    if abs(r) < 1e-6:
        v_idx = len(verts)
        verts.append((0.0, 0.0, z))
        ring_indices.append([v_idx])
    else:
        ring = []
        for s in range(n_segments):
            angle = 2.0 * math.pi * s / n_segments
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            ring.append(len(verts))
            verts.append((x, y, z))
        ring_indices.append(ring)

# Generate faces and assign material IDs (0: Exterior, 1: Interior)
for i in range(len(profile_pts) - 1):
    ringA = ring_indices[i]
    ringB = ring_indices[i + 1]
    mat_id = 0 if i <= split_idx + 6 else 1

    is_centerA = (len(ringA) == 1)
    is_centerB = (len(ringB) == 1)

    if is_centerA and not is_centerB:
        cA = ringA[0]
        for s in range(n_segments):
            s_next = (s + 1) % n_segments
            faces.append([cA, ringB[s], ringB[s_next]])
            face_materials.append(mat_id)

    elif not is_centerA and is_centerB:
        cB = ringB[0]
        for s in range(n_segments):
            s_next = (s + 1) % n_segments
            faces.append([ringA[s], cB, ringA[s_next]])
            face_materials.append(mat_id)

    elif not is_centerA and not is_centerB:
        for s in range(n_segments):
            s_next = (s + 1) % n_segments
            v1 = ringA[s]
            v2 = ringA[s_next]
            v3 = ringB[s_next]
            v4 = ringB[s]
            faces.append([v1, v2, v3, v4])
            face_materials.append(mat_id)

# Create mesh object
mesh = bpy.data.meshes.new("ServingBowlMesh")
mesh.from_pydata(verts, [], faces)
mesh.update()

# Assign face material indices
for poly, mat_id in zip(mesh.polygons, face_materials):
    poly.material_index = mat_id

obj = bpy.data.objects.new("ServingBowl", mesh)
bpy.context.collection.objects.link(obj)

# Recalculate face normals for clean shading
bm = bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
bm.to_mesh(mesh)
bm.free()
mesh.update()

# Add Subdivision Surface Modifier
subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Apply smooth shading
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
bpy.ops.object.shade_smooth()

# ---------------------------------------------------------
# Material Definition
# ---------------------------------------------------------

# Outer Wall: Dark Charcoal / Black Ceramic
mat_outer = bpy.data.materials.new(name="DarkExterior")
nodes_outer = mat_outer.node_tree.nodes
bsdf_outer = nodes_outer.get("Principled BSDF")
if bsdf_outer:
    bsdf_outer.inputs["Base Color"].default_value = (0.035, 0.038, 0.045, 1.0)
    bsdf_outer.inputs["Roughness"].default_value = 0.45

# Interior Wall: Deep Blue-Gray Ceramic Glaze
mat_inner = bpy.data.materials.new(name="DeepBlueGrayInterior")
nodes_inner = mat_inner.node_tree.nodes
bsdf_inner = nodes_inner.get("Principled BSDF")
if bsdf_inner:
    bsdf_inner.inputs["Base Color"].default_value = (0.07, 0.14, 0.20, 1.0)
    bsdf_inner.inputs["Roughness"].default_value = 0.22

# Assign materials to slots
obj.data.materials.append(mat_outer)
obj.data.materials.append(mat_inner)