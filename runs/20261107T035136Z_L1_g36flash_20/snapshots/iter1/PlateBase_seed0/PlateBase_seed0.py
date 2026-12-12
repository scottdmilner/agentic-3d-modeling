import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing scene objects, materials, and meshes
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)

# Define 2D cross-section profile curve (Radius in meters, Height Z in meters)
# Curves smoothly from top center to rim, around the lip, and back to bottom center with base ring
profile_points = [
    (0.000,  0.0025),   # Top center well floor
    (0.035,  0.0025),   # Flat well floor inner
    (0.065,  0.0030),   # Well floor transition
    (0.090,  0.0055),   # Well wall slope
    (0.110,  0.0100),   # Rim slope up
    (0.128,  0.0150),   # Outer rim slope
    (0.137,  0.0170),   # Rim lip top edge curve
    (0.140,  0.0155),   # Rim lip apex outer edge
    (0.138,  0.0130),   # Rim lip bottom curve
    (0.125,  0.0075),   # Underside outer slope
    (0.102,  0.0030),   # Underside middle slope
    (0.088,  0.0010),   # Base ring outer upper transition
    (0.085, -0.0050),   # Base ring outer bottom corner (Dark Base Ring)
    (0.078, -0.0050),   # Base ring inner bottom corner (Dark Base Ring)
    (0.075,  0.0005),   # Base ring inner upper transition
    (0.050, -0.0010),   # Underside inner floor slope
    (0.000, -0.0010),   # Bottom center inner
]

bm = bmesh.new()

# Create profile vertices and connecting edges in X-Z plane
verts_profile = [bm.verts.new((r, 0.0, z)) for r, z in profile_points]
edges_profile = [bm.edges.new((verts_profile[i], verts_profile[i + 1])) for i in range(len(verts_profile) - 1)]

# Revolve profile 360 degrees around Z axis to form rotational geometry
bmesh.ops.spin(
    bm,
    geom=verts_profile + edges_profile,
    angle=math.tau,
    steps=64,
    axis=(0.0, 0.0, 1.0),
    cent=(0.0, 0.0, 0.0)
)

# Merge duplicate center vertices at r=0 (top center and bottom center poles)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)

# Ensure clean outward face normals
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Enable smooth shading for all faces
for f in bm.faces:
    f.smooth = True

# Assign material indices based on face position:
# Material 1 (index 1): Dark base ring foot underneath
# Material 0 (index 0): Pale mint-tinted blue-gray ceramic plate body
for f in bm.faces:
    center = f.calc_center_median()
    r = math.hypot(center.x, center.y)
    z = center.z
    if 0.074 <= r <= 0.089 and z < -0.0005:
        f.material_index = 1
    else:
        f.material_index = 0

# Create object and mesh data
mesh_data = bpy.data.meshes.new("PlateMesh")
bm.to_mesh(mesh_data)
bm.free()

plate_obj = bpy.data.objects.new("DinnerPlate", mesh_data)
bpy.context.collection.objects.link(plate_obj)

# Create Material 1: Pale Blue-Gray (Mint-Tinted) Surface
mat_plate = bpy.data.materials.new(name="PaleMintCeramic")
mat_plate.use_nodes = True
bsdf_plate = mat_plate.node_tree.nodes.get("Principled BSDF")
if bsdf_plate:
    bsdf_plate.inputs["Base Color"].default_value = (0.67, 0.79, 0.77, 1.0)
    bsdf_plate.inputs["Roughness"].default_value = 0.15
    if "Specular IOR Level" in bsdf_plate.inputs:
        bsdf_plate.inputs["Specular IOR Level"].default_value = 0.5
    elif "Specular" in bsdf_plate.inputs:
        bsdf_plate.inputs["Specular"].default_value = 0.5

# Create Material 2: Small Dark Base Ring (Unglazed Foot)
mat_base = bpy.data.materials.new(name="DarkBaseRing")
mat_base.use_nodes = True
bsdf_base = mat_base.node_tree.nodes.get("Principled BSDF")
if bsdf_base:
    bsdf_base.inputs["Base Color"].default_value = (0.13, 0.12, 0.11, 1.0)
    bsdf_base.inputs["Roughness"].default_value = 0.65

plate_obj.data.materials.append(mat_plate)
plate_obj.data.materials.append(mat_base)

# Add Subdivision Surface Modifier for smooth porcelain curvature
subsurf = plate_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Set up Camera for Three-Quarter Perspective view
cam_data = bpy.data.cameras.new(name="PerspectiveCamera")
cam_obj = bpy.data.objects.new(name="PerspectiveCamera", object_data=cam_data)
bpy.context.collection.objects.link(cam_obj)

cam_obj.location = (0.28, -0.28, 0.20)
direction = Vector((0.0, 0.0, 0.003)) - cam_obj.location
cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()

bpy.context.scene.camera = cam_obj

# Set up Key and Fill lights to highlight plate form and materials
key_light_data = bpy.data.lights.new(name="KeyLight", type='SUN')
key_light_data.energy = 3.0
key_light = bpy.data.objects.new(name="KeyLight", object_data=key_light_data)
key_light.location = (0.5, -0.4, 0.8)
key_light.rotation_euler = (math.radians(45), math.radians(15), math.radians(30))
bpy.context.collection.objects.link(key_light)

fill_light_data = bpy.data.lights.new(name="FillLight", type='SUN')
fill_light_data.energy = 1.2
fill_light = bpy.data.objects.new(name="FillLight", object_data=fill_light_data)
fill_light.rotation_euler = (math.radians(-30), math.radians(-30), math.radians(-45))
bpy.context.collection.objects.link(fill_light)

# Select the main plate object
bpy.context.view_layer.objects.active = plate_obj
plate_obj.select_set(True)
