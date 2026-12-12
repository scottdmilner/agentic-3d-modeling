import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

# Clear existing objects in scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

created_objects = []

def create_cylinder(name, radius, depth, location=(0, 0, 0), rotation=(0, 0, 0), segments=32):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=depth
    )
    mat_loc = Matrix.Translation(location)
    mat_rot = Euler(rotation, 'XYZ').to_matrix().to_4x4()
    transform_mat = mat_loc @ mat_rot
    bmesh.ops.transform(bm, matrix=transform_mat, verts=bm.verts)
    bm.normal_update()
    
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    created_objects.append(obj)
    return obj

def create_uvsphere(name, radius, location=(0, 0, 0), u_segments=32, v_segments=16):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(
        bm,
        u_segments=u_segments,
        v_segments=v_segments,
        radius=radius
    )
    mat_loc = Matrix.Translation(location)
    bmesh.ops.transform(bm, matrix=mat_loc, verts=bm.verts)
    bm.normal_update()
    
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    created_objects.append(obj)
    return obj

def create_rod_between(name, p1, p2, radius, segments=24):
    p1 = Vector(p1)
    p2 = Vector(p2)
    vec = p2 - p1
    length = vec.length
    if length < 1e-6:
        return None
    midpoint = (p1 + p2) * 0.5
    rot_quat = Vector((0, 0, 1)).rotation_difference(vec.normalized())
    
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=length
    )
    transform_mat = Matrix.Translation(midpoint) @ rot_quat.to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=transform_mat, verts=bm.verts)
    bm.normal_update()
    
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    created_objects.append(obj)
    return obj

# Create Glossy Dark Teal-Green Metallic Material
mat = bpy.data.materials.new(name="DarkTealMetallic")
mat.use_nodes = True
bsdf = mat.node_tree.nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs['Base Color'].default_value = (0.010, 0.115, 0.090, 1.0)
    bsdf.inputs['Metallic'].default_value = 0.95
    bsdf.inputs['Roughness'].default_value = 0.12

# 1. Circular Wall-Mount Rosette Assembly (Mounted against Y=0 wall)
create_cylinder("Rosette_Base", radius=0.045, depth=0.006, location=(0, 0.003, 0), rotation=(math.pi/2, 0, 0), segments=36)
create_cylinder("Rosette_Step1", radius=0.038, depth=0.006, location=(0, 0.009, 0), rotation=(math.pi/2, 0, 0), segments=36)
create_cylinder("Rosette_Step2", radius=0.028, depth=0.006, location=(0, 0.015, 0), rotation=(math.pi/2, 0, 0), segments=36)

# Horizontal stem extending forward along Y axis
create_rod_between("Rosette_Stem", (0, 0.018, 0), (0, 0.050, 0), radius=0.014, segments=24)

# 2. Central Vertical Pivot Hub
create_rod_between("Hub_Shaft", (0, 0.050, -0.050), (0, 0.050, 0.050), radius=0.012, segments=24)
create_uvsphere("Hub_TopCap", radius=0.0145, location=(0, 0.050, 0.050), u_segments=24, v_segments=16)
create_uvsphere("Hub_BottomCap", radius=0.0145, location=(0, 0.050, -0.050), u_segments=24, v_segments=16)
create_cylinder("Hub_CenterRing", radius=0.016, depth=0.012, location=(0, 0.050, 0), segments=28)

# 3. Upper Swivel Rod (Arm 1) - Angle = 15 degrees from horizontal X-axis
z_upper = 0.024
p_hub_upper = Vector((0, 0.050, z_upper))
create_cylinder("Arm1_Collar", radius=0.016, depth=0.012, location=p_hub_upper, segments=28)

angle1 = math.radians(15.0)
dir1 = Vector((math.cos(angle1), math.sin(angle1), 0.0))

p_start1 = p_hub_upper + dir1 * 0.015
p_bend1 = p_start1 + dir1 * 0.210
p_tip1 = p_bend1 + Vector((0, 0, 0.028))

create_rod_between("Arm1_MainRod", p_start1, p_bend1, radius=0.0075, segments=24)
create_uvsphere("Arm1_Elbow", radius=0.0075, location=p_bend1, u_segments=20, v_segments=12)
create_rod_between("Arm1_Hook", p_bend1, p_tip1, radius=0.0075, segments=24)
create_uvsphere("Arm1_TipCap", radius=0.0085, location=p_tip1, u_segments=20, v_segments=12)

# 4. Lower Swivel Rod (Arm 2) - Angle = 60 degrees from horizontal X-axis
z_lower = -0.024
p_hub_lower = Vector((0, 0.050, z_lower))
create_cylinder("Arm2_Collar", radius=0.016, depth=0.012, location=p_hub_lower, segments=28)

angle2 = math.radians(60.0)
dir2 = Vector((math.cos(angle2), math.sin(angle2), 0.0))

p_start2 = p_hub_lower + dir2 * 0.015
p_bend2 = p_start2 + dir2 * 0.230
p_tip2 = p_bend2 + Vector((0, 0, 0.028))

create_rod_between("Arm2_MainRod", p_start2, p_bend2, radius=0.0075, segments=24)
create_uvsphere("Arm2_Elbow", radius=0.0075, location=p_bend2, u_segments=20, v_segments=12)
create_rod_between("Arm2_Hook", p_bend2, p_tip2, radius=0.0075, segments=24)
create_uvsphere("Arm2_TipCap", radius=0.0085, location=p_tip2, u_segments=20, v_segments=12)

# Combine all mesh components into a single coherent assembly
bpy.ops.object.select_all(action='DESELECT')
for obj in created_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = created_objects[0]
bpy.ops.object.join()

final_obj = bpy.context.active_object
final_obj.name = "BathroomHardwareFixture"

# Apply material to the final object
if len(final_obj.data.materials) == 0:
    final_obj.data.materials.append(mat)
else:
    final_obj.data.materials[0] = mat

# Smooth shading
bpy.ops.object.shade_smooth()

# Bevel modifier for smooth realistic edges
bevel_mod = final_obj.modifiers.new(name="Bevel", type='BEVEL')
bevel_mod.width = 0.0008
bevel_mod.segments = 2
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(35)