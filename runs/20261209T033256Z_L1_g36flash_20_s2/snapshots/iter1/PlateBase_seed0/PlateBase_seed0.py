import bpy
import bmesh
import math

# Clear existing objects in scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# Profile definition for a round dinner plate (r = radius, z = height)
# Units in meters: Diameter ~ 0.28m (28cm), height ~ 0.022m (2.2cm)
profile = [
    # --- Top Surface (Center to Rim Edge) ---
    (0.000, 0.0075),   # 0: Center top surface
    (0.025, 0.0077),   # 1
    (0.050, 0.0083),   # 2
    (0.075, 0.0095),   # 3: Basin edge
    (0.092, 0.0135),   # 4: Inner rim curve (rising)
    (0.108, 0.0180),   # 5: Rim slope
    (0.125, 0.0215),   # 6: Rim outer flat
    (0.137, 0.0220),   # 7: Rim edge top curve
    
    # --- Outer Lip (Rounded edge) ---
    (0.140, 0.0210),   # 8: Outer lip top
    (0.141, 0.0190),   # 9: Outer lip apex
    (0.140, 0.0170),   # 10: Outer lip bottom
    
    # --- Underside Surface (Rim to Base) ---
    (0.136, 0.0162),   # 11: Rim underside edge
    (0.122, 0.0150),   # 12: Rim underside
    (0.105, 0.0125),   # 13: Under-slope
    (0.085, 0.0090),   # 14: Under-slope to base
    (0.072, 0.0070),   # 15: Plate bottom near foot ring
    
    # --- Base Foot Ring (Underneath) ---
    (0.068, 0.0065),   # 16: Foot ring outer transition
    (0.067, 0.0020),   # 17: Foot ring outer wall
    (0.066, 0.0000),   # 18: Foot ring bottom outer corner (ground contact)
    (0.063, 0.0000),   # 19: Foot ring bottom inner corner (ground contact)
    (0.062, 0.0020),   # 20: Foot ring inner wall
    (0.061, 0.0060),   # 21: Foot ring inner transition
    
    # --- Bottom Center Recess ---
    (0.050, 0.0055),   # 22: Underside center basin
    (0.025, 0.0052),   # 23
    (0.000, 0.0050),   # 24: Center bottom surface
]

# Create mesh and object
mesh = bpy.data.meshes.new("DinnerPlateMesh")
plate_obj = bpy.data.objects.new("DinnerPlate", mesh)
bpy.context.collection.objects.link(plate_obj)
bpy.context.view_layer.objects.active = plate_obj
plate_obj.select_set(True)

bm = bmesh.new()

SECTORS = 64
angle_step = (2.0 * math.pi) / SECTORS

# Build vertex rings for each profile node
grid = []
for r, z in profile:
    if r == 0.0:
        v = bm.verts.new((0.0, 0.0, z))
        grid.append([v])
    else:
        ring = []
        for j in range(SECTORS):
            angle = j * angle_step
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        grid.append(ring)

# Material indices range for foot ring
FOOT_RING_START = 17
FOOT_RING_END = 20

# Create quad face loops and center fans
for i in range(len(profile) - 1):
    ring_curr = grid[i]
    ring_next = grid[i + 1]
    
    mat_id = 1 if (FOOT_RING_START <= i < FOOT_RING_END) else 0

    if len(ring_curr) == 1 and len(ring_next) > 1:
        # Top center fan
        v_center = ring_curr[0]
        for j in range(SECTORS):
            j_next = (j + 1) % SECTORS
            face = bm.faces.new((v_center, ring_next[j], ring_next[j_next]))
            face.material_index = mat_id
            
    elif len(ring_curr) > 1 and len(ring_next) > 1:
        # Quad ring loop
        for j in range(SECTORS):
            j_next = (j + 1) % SECTORS
            v1 = ring_curr[j]
            v2 = ring_next[j]
            v3 = ring_next[j_next]
            v4 = ring_curr[j_next]
            face = bm.faces.new((v1, v2, v3, v4))
            face.material_index = mat_id
            
    elif len(ring_curr) > 1 and len(ring_next) == 1:
        # Bottom center fan
        v_center = ring_next[0]
        for j in range(SECTORS):
            j_next = (j + 1) % SECTORS
            face = bm.faces.new((ring_curr[j], v_center, ring_curr[j_next]))
            face.material_index = mat_id

bm.normal_update()
bm.to_mesh(mesh)
bm.free()

# Set smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True
mesh.update()

# Create materials
# Material 0: Pale blue-gray (mint-tinted) glazed surface
mat_plate = bpy.data.materials.new(name="MintPlateGlaze")
mat_plate.use_nodes = True
bsdf_plate = mat_plate.node_tree.nodes.get("Principled BSDF")
if bsdf_plate:
    if "Base Color" in bsdf_plate.inputs:
        bsdf_plate.inputs["Base Color"].default_value = (0.70, 0.82, 0.79, 1.0)
    if "Roughness" in bsdf_plate.inputs:
        bsdf_plate.inputs["Roughness"].default_value = 0.15
    if "Coat Weight" in bsdf_plate.inputs:
        bsdf_plate.inputs["Coat Weight"].default_value = 0.3
    elif "Coat" in bsdf_plate.inputs:
        bsdf_plate.inputs["Coat"].default_value = 0.3

# Material 1: Small dark unglazed base ring
mat_ring = bpy.data.materials.new(name="DarkBaseRing")
mat_ring.use_nodes = True
bsdf_ring = mat_ring.node_tree.nodes.get("Principled BSDF")
if bsdf_ring:
    if "Base Color" in bsdf_ring.inputs:
        bsdf_ring.inputs["Base Color"].default_value = (0.16, 0.14, 0.13, 1.0)
    if "Roughness" in bsdf_ring.inputs:
        bsdf_ring.inputs["Roughness"].default_value = 0.65

# Assign materials to object
plate_obj.data.materials.append(mat_plate)
plate_obj.data.materials.append(mat_ring)

# Add Subdivision Surface Modifier for smooth ceramic finish
subsurf = plate_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2