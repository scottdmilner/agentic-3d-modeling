import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)

clear_scene()

# Create Materials
mat_dark = bpy.data.materials.new("Dark_Body")
mat_dark.use_nodes = True
bsdf = mat_dark.node_tree.nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs["Base Color"].default_value = (0.02, 0.022, 0.025, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.3
    bsdf.inputs["Roughness"].default_value = 0.35

mat_steel = bpy.data.materials.new("Stainless_Steel")
mat_steel.use_nodes = True
bsdf = mat_steel.node_tree.nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs["Base Color"].default_value = (0.75, 0.77, 0.80, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.9
    bsdf.inputs["Roughness"].default_value = 0.2

mat_blue = bpy.data.materials.new("Blue_Top_Cap")
mat_blue.use_nodes = True
bsdf = mat_blue.node_tree.nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs["Base Color"].default_value = (0.02, 0.45, 0.95, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.1
    bsdf.inputs["Roughness"].default_value = 0.1

mat_led = bpy.data.materials.new("LED_Light")
mat_led.use_nodes = True
bsdf = mat_led.node_tree.nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs["Base Color"].default_value = (1.0, 0.95, 0.85, 1.0)
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (1.0, 0.95, 0.85, 1.0)
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = 5.0

# Builder helper functions
created_objects = []

# 1. Base Canopy
mesh_canopy = bpy.data.meshes.new("Canopy_Mesh")
obj_canopy = bpy.data.objects.new("Canopy", mesh_canopy)
bm = bmesh.new()

w_bot, d_bot, h_lip = 0.90, 0.50, 0.05
w_top, d_top, h_top = 0.36, 0.26, 0.26

v0 = bm.verts.new((-w_bot/2, -d_bot/2, 0.0))
v1 = bm.verts.new(( w_bot/2, -d_bot/2, 0.0))
v2 = bm.verts.new(( w_bot/2,  d_bot/2, 0.0))
v3 = bm.verts.new((-w_bot/2,  d_bot/2, 0.0))

v4 = bm.verts.new((-w_bot/2, -d_bot/2, h_lip))
v5 = bm.verts.new(( w_bot/2, -d_bot/2, h_lip))
v6 = bm.verts.new(( w_bot/2,  d_bot/2, h_lip))
v7 = bm.verts.new((-w_bot/2,  d_bot/2, h_lip))

v8  = bm.verts.new((-w_top/2, -d_top/2, h_top))
v9  = bm.verts.new(( w_top/2, -d_top/2, h_top))
v10 = bm.verts.new(( w_top/2,  d_top/2, h_top))
v11 = bm.verts.new((-w_top/2,  d_top/2, h_top))

bm.faces.new([v0, v1, v5, v4])
bm.faces.new([v1, v2, v6, v5])
bm.faces.new([v2, v3, v7, v6])
bm.faces.new([v3, v0, v4, v7])

bm.faces.new([v4, v5, v9, v8])
bm.faces.new([v5, v6, v10, v9])
bm.faces.new([v6, v7, v11, v10])
bm.faces.new([v7, v4, v8, v11])
bm.faces.new([v8, v9, v10, v11])

# Recessed underside
w_in, d_in, h_cav = 0.80, 0.40, 0.08
v0_i = bm.verts.new((-w_in/2, -d_in/2, 0.0))
v1_i = bm.verts.new(( w_in/2, -d_in/2, 0.0))
v2_i = bm.verts.new(( w_in/2,  d_in/2, 0.0))
v3_i = bm.verts.new((-w_in/2,  d_in/2, 0.0))

v0_c = bm.verts.new((-w_in/2 + 0.02, -d_in/2 + 0.02, h_cav))
v1_c = bm.verts.new(( w_in/2 - 0.02, -d_in/2 + 0.02, h_cav))
v2_c = bm.verts.new(( w_in/2 - 0.02,  d_in/2 - 0.02, h_cav))
v3_c = bm.verts.new((-w_in/2 + 0.02,  d_in/2 - 0.02, h_cav))

bm.faces.new([v0, v1, v1_i, v0_i])
bm.faces.new([v1, v2, v2_i, v1_i])
bm.faces.new([v2, v3, v3_i, v2_i])
bm.faces.new([v3, v0, v0_i, v3_i])

bm.faces.new([v0_i, v1_i, v1_c, v0_c])
bm.faces.new([v1_i, v2_i, v2_c, v1_c])
bm.faces.new([v2_i, v3_i, v3_c, v2_c])
bm.faces.new([v3_i, v0_i, v0_c, v3_c])
bm.faces.new([v0_c, v1_c, v2_c, v3_c])

bm.to_mesh(mesh_canopy)
bm.free()
obj_canopy.data.materials.append(mat_dark)
created_objects.append(obj_canopy)

# 2. Chimney Column
mesh_chimney = bpy.data.meshes.new("Chimney_Mesh")
obj_chimney = bpy.data.objects.new("Chimney", mesh_chimney)
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
for v in bm.verts:
    v.co.x *= 0.34
    v.co.y *= 0.24
    v.co.z *= 0.52
    v.co.z += 0.52
bm.to_mesh(mesh_chimney)
bm.free()
obj_chimney.data.materials.append(mat_dark)
created_objects.append(obj_chimney)

# Trim Collar at Canopy-Chimney junction
mesh_trim = bpy.data.meshes.new("Trim_Mesh")
obj_trim = bpy.data.objects.new("Trim", mesh_trim)
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
for v in bm.verts:
    v.co.x *= 0.37
    v.co.y *= 0.27
    v.co.z *= 0.02
    v.co.z += 0.26
bm.to_mesh(mesh_trim)
bm.free()
obj_trim.data.materials.append(mat_steel)
created_objects.append(obj_trim)

# Seam band in upper middle
mesh_seam = bpy.data.meshes.new("Seam_Mesh")
obj_seam = bpy.data.objects.new("Seam", mesh_seam)
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
for v in bm.verts:
    v.co.x *= 0.348
    v.co.y *= 0.248
    v.co.z *= 0.012
    v.co.z += 0.55
bm.to_mesh(mesh_seam)
bm.free()
obj_seam.data.materials.append(mat_steel)
created_objects.append(obj_seam)

# 3. Chimney Cap Base & Blue Top Surface
mesh_cap_base = bpy.data.meshes.new("Cap_Base_Mesh")
obj_cap_base = bpy.data.objects.new("Cap_Base", mesh_cap_base)
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
for v in bm.verts:
    v.co.x *= 0.37
    v.co.y *= 0.27
    v.co.z *= 0.02
    v.co.z += 0.77
bm.to_mesh(mesh_cap_base)
bm.free()
obj_cap_base.data.materials.append(mat_dark)
created_objects.append(obj_cap_base)

mesh_blue_top = bpy.data.meshes.new("Blue_Top_Mesh")
obj_blue_top = bpy.data.objects.new("Blue_Top", mesh_blue_top)
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
for v in bm.verts:
    v.co.x *= 0.36
    v.co.y *= 0.26
    v.co.z *= 0.015
    v.co.z += 0.785
bm.to_mesh(mesh_blue_top)
bm.free()
obj_blue_top.data.materials.append(mat_blue)
created_objects.append(obj_blue_top)

# 4. Filters tucked properly inside recess
for idx, x_offset in enumerate([-0.24, 0.0, 0.24]):
    mesh_filt = bpy.data.meshes.new(f"Filter_{idx}_Mesh")
    obj_filt = bpy.data.objects.new(f"Filter_{idx}", mesh_filt)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= 0.22
        v.co.y *= 0.34
        v.co.z *= 0.015
    bm.to_mesh(mesh_filt)
    bm.free()
    obj_filt.location = (x_offset, 0.0, 0.04)
    obj_filt.data.materials.append(mat_steel)
    created_objects.append(obj_filt)

# 5. Front Control Bar & Buttons
mesh_ctrl = bpy.data.meshes.new("Control_Bar_Mesh")
obj_ctrl = bpy.data.objects.new("Control_Bar", mesh_ctrl)
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
for v in bm.verts:
    v.co.x *= 0.30
    v.co.y *= 0.01
    v.co.z *= 0.025
bm.to_mesh(mesh_ctrl)
bm.free()
obj_ctrl.location = (0.0, -0.251, 0.025)
obj_ctrl.data.materials.append(mat_steel)
created_objects.append(obj_ctrl)

for bx in [-0.10, -0.05, 0.0, 0.05, 0.10]:
    mesh_b = bpy.data.meshes.new("Btn_Mesh")
    obj_b = bpy.data.objects.new("Btn", mesh_b)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, radius1=0.007, radius2=0.007, depth=0.006, segments=12)
    bmesh.ops.rotate(bm, cent=(0,0,0), matrix=Matrix.Rotation(math.radians(90), 4, 'X'), verts=bm.verts)
    bm.to_mesh(mesh_b)
    bm.free()
    obj_b.location = (bx, -0.256, 0.025)
    obj_b.data.materials.append(mat_steel)
    created_objects.append(obj_b)

# 6. LED Lights on Underside
for lx in [-0.28, 0.28]:
    mesh_l = bpy.data.meshes.new("LED_Mesh")
    obj_l = bpy.data.objects.new("LED", mesh_l)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, radius1=0.025, radius2=0.025, depth=0.008, segments=16)
    bm.to_mesh(mesh_l)
    bm.free()
    obj_l.location = (lx, -0.12, 0.02)
    obj_l.data.materials.append(mat_led)
    created_objects.append(obj_l)

# Link all created objects to active collection
collection = bpy.context.collection
for obj in created_objects:
    collection.objects.link(obj)

# Select all and join into one unified Mesh object
bpy.ops.object.select_all(action='DESELECT')
for obj in created_objects:
    obj.select_set(True)
bpy.context.view_layer.objects.active = created_objects[0]
bpy.ops.object.join()

final_hood = bpy.context.active_object
final_hood.name = "Kitchen_Range_Hood"

# Add smooth bevel
bev = final_hood.modifiers.new(name="Bevel", type='BEVEL')
bev.width = 0.004
bev.segments = 2
bev.limit_method = 'ANGLE'
bev.angle_limit = math.radians(40)

# Set up three-quarter view camera framing whole hood (including top cap)
cam_data = bpy.data.cameras.new("Camera")
cam_obj = bpy.data.objects.new("Camera", cam_data)
collection.objects.link(cam_obj)

cam_obj.location = (1.4, -1.6, 1.05)
target = Vector((0.0, 0.0, 0.40))
direction = target - cam_obj.location
cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()

bpy.context.scene.camera = cam_obj