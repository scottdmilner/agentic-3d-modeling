import bpy
import math
from mathutils import Vector

# Clear existing scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# Create dark teal-green glossy metallic material
mat = bpy.data.materials.new(name="DarkTealMetallic")
mat.use_nodes = True
nodes = mat.node_tree.nodes
nodes.clear()

output_node = nodes.new(type='ShaderNodeOutputMaterial')
bsdf_node = nodes.new(type='ShaderNodeBsdfPrincipled')

bsdf_node.inputs['Base Color'].default_value = (0.010, 0.115, 0.090, 1.0)
bsdf_node.inputs['Metallic'].default_value = 0.95
bsdf_node.inputs['Roughness'].default_value = 0.12

mat.node_tree.links.new(bsdf_node.outputs['BSDF'], output_node.inputs['Surface'])

created_objects = []

def create_cylinder(name, radius, depth, location, rotation_euler=(0, 0, 0), vertices=36):
    bpy.ops.mesh.primitive_cylinder_add(
        radius=radius,
        depth=depth,
        vertices=vertices,
        location=location,
        rotation=rotation_euler
    )
    obj = bpy.context.active_object
    obj.name = name
    created_objects.append(obj)
    return obj

def create_sphere(name, radius, location, segments=36, ring_count=18):
    bpy.ops.mesh.primitive_uv_sphere_add(
        radius=radius,
        segments=segments,
        ring_count=ring_count,
        location=location
    )
    obj = bpy.context.active_object
    obj.name = name
    created_objects.append(obj)
    return obj

def create_rod_between(name, p1, p2, radius=0.0075, vertices=24):
    v1 = Vector(p1)
    v2 = Vector(p2)
    vec = v2 - v1
    length = vec.length
    if length < 1e-6:
        return None
    
    midpoint = (v1 + v2) / 2.0
    axis = Vector((0, 0, 1))
    direction = vec.normalized()
    rot_quat = axis.rotation_difference(direction)
    rot_euler = rot_quat.to_euler()
    
    bpy.ops.mesh.primitive_cylinder_add(
        radius=radius,
        depth=length,
        vertices=vertices,
        location=midpoint,
        rotation=rot_euler
    )
    obj = bpy.context.active_object
    obj.name = name
    created_objects.append(obj)
    return obj

# 1. Circular Wall-Mount Rosette & Extension Stem
# Layered backplate against wall (Y = 0)
create_cylinder("Rosette_Base", radius=0.045, depth=0.006, location=(0, 0.003, 0), rotation_euler=(math.pi/2, 0, 0))
create_cylinder("Rosette_Step1", radius=0.038, depth=0.006, location=(0, 0.009, 0), rotation_euler=(math.pi/2, 0, 0))
create_cylinder("Rosette_Step2", radius=0.030, depth=0.006, location=(0, 0.015, 0), rotation_euler=(math.pi/2, 0, 0))

# Horizontal stem extending forward to pivot hub
create_rod_between("Rosette_Stem", (0, 0.018, 0), (0, 0.045, 0), radius=0.015, vertices=36)

# 2. Central Pivot Hub Assembly
create_rod_between("Hub_Shaft", (0, 0.045, -0.048), (0, 0.045, 0.048), radius=0.013, vertices=36)
create_sphere("Hub_TopCap", radius=0.0145, location=(0, 0.045, 0.048))
create_sphere("Hub_BottomCap", radius=0.0145, location=(0, 0.045, -0.048))
create_cylinder("Hub_CenterRing", radius=0.016, depth=0.010, location=(0, 0.045, 0))

# 3. Upper Swivel Rod (Angle = 12 degrees from horizontal X-axis)
z_upper = 0.022
p_hub_upper = Vector((0, 0.045, z_upper))
create_cylinder("Arm1_Collar", radius=0.0175, depth=0.012, location=p_hub_upper)

rad1 = math.radians(12.0)
dir1 = Vector((math.cos(rad1), math.sin(rad1), 0.0))

p_start1 = p_hub_upper + dir1 * 0.016
p_bend1 = p_start1 + dir1 * 0.20
p_tip1 = p_bend1 + Vector((0, 0, 0.025))

create_rod_between("Arm1_MainRod", p_start1, p_bend1, radius=0.0075)
create_sphere("Arm1_Elbow", radius=0.0075, location=p_bend1)
create_rod_between("Arm1_Hook", p_bend1, p_tip1, radius=0.0075)
create_sphere("Arm1_TipCap", radius=0.008, location=p_tip1)

# 4. Lower Swivel Rod (Angle = 55 degrees from horizontal X-axis)
z_lower = -0.022
p_hub_lower = Vector((0, 0.045, z_lower))
create_cylinder("Arm2_Collar", radius=0.0175, depth=0.012, location=p_hub_lower)

rad2 = math.radians(55.0)
dir2 = Vector((math.cos(rad2), math.sin(rad2), 0.0))

p_start2 = p_hub_lower + dir2 * 0.016
p_bend2 = p_start2 + dir2 * 0.23
p_tip2 = p_bend2 + Vector((0, 0, 0.025))

create_rod_between("Arm2_MainRod", p_start2, p_bend2, radius=0.0075)
create_sphere("Arm2_Elbow", radius=0.0075, location=p_bend2)
create_rod_between("Arm2_Hook", p_bend2, p_tip2, radius=0.0075)
create_sphere("Arm2_TipCap", radius=0.008, location=p_tip2)

# Combine all mesh elements into one object
bpy.ops.object.select_all(action='DESELECT')
for obj in created_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = created_objects[0]
bpy.ops.object.join()

final_obj = bpy.context.active_object
final_obj.name = "BathroomHardwareFixture"

# Apply Material
final_obj.data.materials.append(mat)

# Smooth shading
mesh = final_obj.data
for poly in mesh.polygons:
    poly.use_smooth = True

# Edge Bevel Modifier for clean metallic highlights
bevel_mod = final_obj.modifiers.new(name="Bevel", type='BEVEL')
bevel_mod.width = 0.0008
bevel_mod.segments = 2
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(30)