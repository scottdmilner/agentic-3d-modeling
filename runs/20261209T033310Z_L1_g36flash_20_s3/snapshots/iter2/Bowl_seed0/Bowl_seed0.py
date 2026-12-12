import bpy
import bmesh
import math
from mathutils import Vector

# Clear default scene objects
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# Clear unused materials
for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

# Define profile curve points (Radius, Height/Z) for the deep serving bowl
# Outer profile -> Rounded rim apex -> Inner profile
profile_points = [
    # --- Recessed Foot & Exterior Base ---
    (0.000, 0.025),  # 0: Center of bottom recess
    (0.300, 0.025),  # 1: Inner boundary of foot ring
    (0.340, 0.000),  # 2: Foot ring inner contact point
    (0.420, 0.000),  # 3: Foot ring outer contact point
    (0.460, 0.035),  # 4: Foot ring transition to main outer wall
    
    # --- Exterior Curved Wall ---
    (0.600, 0.090),  # 5: Lower exterior curve
    (0.780, 0.190),  # 6: Mid-lower exterior
    (0.980, 0.350),  # 7: Mid exterior wall
    (1.170, 0.550),  # 8: Upper exterior wall
    (1.330, 0.770),  # 9: Upper exterior flare
    (1.410, 0.940),  # 10: Sub-rim lip outer
    (1.425, 1.000),  # 11: Outer rim lip
    
    # --- Wide Rounded Rim Apex ---
    (1.405, 1.025),  # 12: Apex of the wide rounded rim
    
    # --- Interior Curved Wall & Deep Basin ---
    (1.370, 1.000),  # 13: Inner rim edge
    (1.320, 0.910),  # 14: Upper interior wall
    (1.210, 0.720),  # 15: Mid-upper interior wall
    (1.060, 0.500),  # 16: Mid interior wall
    (0.870, 0.310),  # 17: Lower interior wall curve
    (0.650, 0.160),  # 18: Transition to basin floor
    (0.400, 0.085),  # 19: Outer basin floor
    (0.180, 0.065),  # 20: Inner basin floor
    (0.000, 0.060),  # 21: Basin floor center
]

SEGMENTS = 64
SPLIT_INDEX = 12  # Profile segments < 12 are Outer wall, >= 12 are Inner basin

# Create mesh and object
mesh = bpy.data.meshes.new("DeepServingBowlMesh")
obj = bpy.data.objects.new("DeepServingBowl", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

# Generate vertex grid by revolving profile points around Z-axis
grid = []
for r, z in profile_points:
    ring = []
    if abs(r) < 1e-5:
        # Single central vertex for R=0
        v = bm.verts.new((0.0, 0.0, z))
        ring.append(v)
    else:
        for j in range(SEGMENTS):
            angle = 2.0 * math.pi * j / SEGMENTS
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring.append(v)
    grid.append(ring)

bm.verts.ensure_lookup_table()

# Construct quads and triangle fans connecting adjacent rings
for i in range(len(profile_points) - 1):
    r1, z1 = profile_points[i]
    r2, z2 = profile_points[i + 1]
    ring1 = grid[i]
    ring2 = grid[i + 1]
    
    # Material index selection (0: Dark Outer, 1: Deep Blue-Gray Inner)
    mat_idx = 0 if i < SPLIT_INDEX else 1

    is_center1 = (abs(r1) < 1e-5)
    is_center2 = (abs(r2) < 1e-5)

    if is_center1 and not is_center2:
        # Fan out from bottom center
        v_center = ring1[0]
        for j in range(SEGMENTS):
            v_curr = ring2[j]
            v_next = ring2[(j + 1) % SEGMENTS]
            face = bm.faces.new((v_center, v_curr, v_next))
            face.material_index = mat_idx
    elif not is_center1 and is_center2:
        # Fan in to interior bottom center
        v_center = ring2[0]
        for j in range(SEGMENTS):
            v_curr = ring1[j]
            v_next = ring1[(j + 1) % SEGMENTS]
            face = bm.faces.new((v_curr, v_center, v_next))
            face.material_index = mat_idx
    elif not is_center1 and not is_center2:
        # Regular quad ring
        for j in range(SEGMENTS):
            j_next = (j + 1) % SEGMENTS
            v1 = ring1[j]
            v2 = ring1[j_next]
            v3 = ring2[j_next]
            v4 = ring2[j]
            face = bm.faces.new((v1, v2, v3, v4))
            face.material_index = mat_idx

# Calculate smooth normals
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(mesh)
bm.free()

# Set smooth shading for all faces
for p in mesh.polygons:
    p.use_smooth = True

# Add Subdivision Surface modifier for smooth ceramic curvature
subd = obj.modifiers.new(name="Subdivision", type='SUBSURF')
subd.levels = 2
subd.render_levels = 3

# --- Create Materials ---

# Outer Dark Wall Material (Dark slate/charcoal matte ceramic finish)
mat_outer = bpy.data.materials.new(name="Dark_Outer_Wall")
mat_outer.use_nodes = True
nodes_outer = mat_outer.node_tree.nodes
bsdf_outer = nodes_outer.get("Principled BSDF")
if bsdf_outer:
    bsdf_outer.inputs["Base Color"].default_value = (0.04, 0.045, 0.05, 1.0)
    bsdf_outer.inputs["Roughness"].default_value = 0.42

# Inner Contrasting Blue-Gray Glaze Material
mat_inner = bpy.data.materials.new(name="Deep_Blue_Gray_Interior")
mat_inner.use_nodes = True
nodes_inner = mat_inner.node_tree.nodes
bsdf_inner = nodes_inner.get("Principled BSDF")
if bsdf_inner:
    # Rich deep blue-gray glazed ceramic color
    bsdf_inner.inputs["Base Color"].default_value = (0.035, 0.09, 0.15, 1.0)
    bsdf_inner.inputs["Roughness"].default_value = 0.14

obj.data.materials.append(mat_outer)
obj.data.materials.append(mat_inner)

# Ensure object is selected and active
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# --- Set up Elevated Three-Quarter Perspective View ---

# Camera setup
cam_data = bpy.data.cameras.new(name="BowlCamera")
cam_obj = bpy.data.objects.new("BowlCamera", cam_data)
bpy.context.collection.objects.link(cam_obj)

# Slightly elevated three-quarter view location
cam_obj.location = (2.7, -2.7, 2.1)

# Point camera towards center of bowl basin
target_point = Vector((0.0, 0.0, 0.45))
direction = target_point - cam_obj.location
rot_quat = direction.to_track_quat('-Z', 'Y')
cam_obj.rotation_euler = rot_quat.to_euler()
cam_data.lens = 50

bpy.context.scene.camera = cam_obj

# Key Light (Main soft light showing interior color and outer wall curve)
key_light_data = bpy.data.lights.new(name="KeyLight", type='AREA')
key_light_data.energy = 220
key_light_data.size = 1.8
key_light_obj = bpy.data.objects.new("KeyLight", key_light_data)
bpy.context.collection.objects.link(key_light_obj)
key_light_obj.location = (2.2, -1.2, 3.2)
key_light_obj.rotation_euler = (math.radians(38), math.radians(18), math.radians(-25))

# Soft Fill Light
fill_light_data = bpy.data.lights.new(name="FillLight", type='AREA')
fill_light_data.energy = 70
fill_light_data.size = 2.5
fill_light_data.color = (0.7, 0.8, 1.0)
fill_light_obj = bpy.data.objects.new("FillLight", fill_light_data)
bpy.context.collection.objects.link(fill_light_obj)
fill_light_obj.location = (-2.5, -1.2, 1.8)
fill_light_obj.rotation_euler = (math.radians(40), math.radians(-35), math.radians(65))

# Rim Accent Light (Highlights rounded rim silhouette)
rim_light_data = bpy.data.lights.new(name="RimLight", type='POINT')
rim_light_data.energy = 100
rim_light_obj = bpy.data.objects.new("RimLight", rim_light_data)
bpy.context.collection.objects.link(rim_light_obj)
rim_light_obj.location = (-1.2, 2.4, 2.6)