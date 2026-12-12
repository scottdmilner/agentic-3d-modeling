import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing objects in the scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# Create main plate mesh and object
mesh = bpy.data.meshes.new("DinnerPlateMesh")
plate_obj = bpy.data.objects.new("DinnerPlate", mesh)
bpy.context.scene.collection.objects.link(plate_obj)

# Define 2D cross-section profile (radius, height)
# From center top down around to center bottom
profile_coords = [
    (0.0000,  0.0035),  # 0: Center top
    (0.0350,  0.0030),  # 1: Well inner floor
    (0.0750,  0.0025),  # 2: Well outer floor
    (0.0900,  0.0040),  # 3: Well-to-rim transition curve
    (0.1120,  0.0095),  # 4: Rim inner slope
    (0.1360,  0.0160),  # 5: Rim outer upper edge
    (0.1400,  0.0165),  # 6: Rim outer lip top curve
    (0.1410,  0.0150),  # 7: Rim outer lip apex
    (0.1395,  0.0135),  # 8: Rim outer lip bottom curve
    (0.1120,  0.0070),  # 9: Underside rim slope
    (0.0840,  0.0035),  # 10: Base ring outer shoulder
    (0.0810, -0.0005),  # 11: Base ring outer wall upper
    (0.0790, -0.0030),  # 12: Base ring outer bottom corner (dark ring start)
    (0.0740, -0.0035),  # 13: Base ring flat bottom (dark ring)
    (0.0690, -0.0030),  # 14: Base ring inner bottom corner (dark ring end)
    (0.0670, -0.0005),  # 15: Base ring inner wall upper
    (0.0640,  0.0020),  # 16: Base ring inner shoulder
    (0.0300,  0.0022),  # 17: Center underside mid
    (0.0000,  0.0022)   # 18: Center bottom
]

bm = bmesh.new()

# Create profile vertices along X-Z plane (Y = 0)
profile_verts = []
for r, z in profile_coords:
    v = bm.verts.new((r, 0.0, z))
    profile_verts.append(v)

# Connect profile vertices with edges
profile_edges = []
for i in range(len(profile_verts) - 1):
    # Skip creating zero-length edge at center if any
    if profile_verts[i].co == profile_verts[i+1].co:
        continue
    e = bm.edges.new((profile_verts[i], profile_verts[i+1]))
    profile_edges.append(e)

# Spin profile around Z axis to create 3D plate
spin_result = bmesh.ops.spin(
    bm,
    geom=bm.verts[:] + bm.edges[:],
    axis=(0.0, 0.0, 1.0),
    cent=(0.0, 0.0, 0.0),
    angle=2.0 * math.pi,
    steps=128
)

# Merge central vertices at r=0 to ensure solid manifold geometry
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)

# Recalculate normals outwards
bmesh.ops.normal_update_mesh(bm)

# Assign geometry to mesh object
bm.to_mesh(mesh)
bm.free()

# --------------------------------------------------------------------
# Materials Setup
# --------------------------------------------------------------------

# Main Ceramic Material (Pale Mint Blue-Gray)
mat_mint = bpy.data.materials.new(name="Pale_Mint_Ceramic")
mat_mint.use_nodes = True
nodes_mint = mat_mint.node_tree.nodes
bsdf_mint = nodes_mint.get("Principled BSDF")
if bsdf_mint:
    # Mint blue-gray hue: sRGB ~ (0.64, 0.76, 0.74)
    bsdf_mint.inputs["Base Color"].default_value = (0.36, 0.54, 0.51, 1.0)
    bsdf_mint.inputs["Roughness"].default_value = 0.12
    if "Specular IOR Level" in bsdf_mint.inputs:
        bsdf_mint.inputs["Specular IOR Level"].default_value = 0.5

# Dark Base Ring Material (Dark Slate Gray/Charcoal)
mat_dark = bpy.data.materials.new(name="Dark_Base_Ring")
mat_dark.use_nodes = True
nodes_dark = mat_dark.node_tree.nodes
bsdf_dark = nodes_dark.get("Principled BSDF")
if bsdf_dark:
    bsdf_dark.inputs["Base Color"].default_value = (0.05, 0.06, 0.07, 1.0)
    bsdf_dark.inputs["Roughness"].default_value = 0.45
    if "Specular IOR Level" in bsdf_dark.inputs:
        bsdf_dark.inputs["Specular IOR Level"].default_value = 0.3

# Attach materials to plate object
plate_obj.data.materials.append(mat_mint)  # Material index 0
plate_obj.data.materials.append(mat_dark)  # Material index 1

# Assign dark material to bottom foot ring faces based on coordinates
for poly in plate_obj.data.polygons:
    # Compute centroid radius and height
    c_x = sum(plate_obj.data.vertices[v].co.x for v in poly.vertices) / len(poly.vertices)
    c_y = sum(plate_obj.data.vertices[v].co.y for v in poly.vertices) / len(poly.vertices)
    c_z = sum(plate_obj.data.vertices[v].co.z for v in poly.vertices) / len(poly.vertices)
    radius = math.sqrt(c_x**2 + c_y**2)
    
    # Base ring sits at radius ~ 0.068 to 0.080 and below z = 0.0
    if 0.067 <= radius <= 0.081 and c_z <= -0.0002:
        poly.material_index = 1
    else:
        poly.material_index = 0

# Apply Smooth Shading
for poly in plate_obj.data.polygons:
    poly.use_smooth = True

# Add Subdivision Surface Modifier for pristine smooth edges
subsurf = plate_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 2

# --------------------------------------------------------------------
# Camera & Three-Quarter View Setup
# --------------------------------------------------------------------

camera_data = bpy.data.cameras.new(name="Camera")
camera_data.lens = 85  # Telephoto feel to showcase proportions
camera_obj = bpy.data.objects.new("Camera", camera_data)
bpy.context.scene.collection.objects.link(camera_obj)
bpy.context.scene.camera = camera_obj

# Three-quarter perspective position looking down at the plate
camera_obj.location = (0.35, -0.35, 0.22)

# Constraint camera to look at the center of the plate
track_constraint = camera_obj.constraints.new(type='TRACK_TO')
track_constraint.target = plate_obj
track_constraint.track_axis = 'TRACK_NEGATIVE_Z'
track_constraint.up_axis = 'UP_Y'

# --------------------------------------------------------------------
# Studio Lighting Setup
# --------------------------------------------------------------------

# Key Light
key_light_data = bpy.data.lights.new(name="Key_Light", type='AREA')
key_light_data.energy = 40
key_light_data.size = 0.5
key_light_obj = bpy.data.objects.new("Key_Light", key_light_data)
bpy.context.scene.collection.objects.link(key_light_obj)
key_light_obj.location = (0.4, -0.3, 0.5)
key_light_obj.rotation_euler = (math.radians(45), math.radians(15), math.radians(35))

# Soft Fill Light
fill_light_data = bpy.data.lights.new(name="Fill_Light", type='AREA')
fill_light_data.energy = 15
fill_light_data.size = 0.8
fill_light_obj = bpy.data.objects.new("Fill_Light", fill_light_data)
bpy.context.scene.collection.objects.link(fill_light_obj)
fill_light_obj.location = (-0.4, -0.2, 0.3)
fill_light_obj.rotation_euler = (math.radians(50), math.radians(-20), math.radians(-45))

# Rim / Accent Light to highlight edge and base ring
rim_light_data = bpy.data.lights.new(name="Rim_Light", type='SPOT')
rim_light_data.energy = 25
rim_light_data.spot_size = math.radians(45)
rim_light_obj = bpy.data.objects.new("Rim_Light", rim_light_data)
bpy.context.scene.collection.objects.link(rim_light_obj)
rim_light_obj.location = (-0.2, 0.4, 0.2)
rim_light_obj.rotation_euler = (math.radians(-30), math.radians(30), math.radians(-135))
