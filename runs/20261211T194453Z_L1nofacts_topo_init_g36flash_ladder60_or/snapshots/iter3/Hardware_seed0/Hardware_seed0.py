import bpy
import math
from mathutils import Vector, Quaternion, Euler

# Clear existing objects in scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

created_objects = []

def add_cylinder(location, radius, depth, rotation_euler=(0, 0, 0), name="Cylinder"):
    bpy.ops.mesh.primitive_cylinder_add(
        radius=radius,
        depth=depth,
        vertices=32,
        location=location,
        rotation=rotation_euler
    )
    obj = bpy.context.active_object
    obj.name = name
    created_objects.append(obj)
    return obj

def add_sphere(location, radius, name="Sphere"):
    bpy.ops.mesh.primitive_uv_sphere_add(
        radius=radius,
        segments=32,
        ring_count=16,
        location=location
    )
    obj = bpy.context.active_object
    obj.name = name
    created_objects.append(obj)
    return obj

def add_rod_between(p1, p2, radius, name="Rod"):
    p1 = Vector(p1)
    p2 = Vector(p2)
    vec = p2 - p1
    length = vec.length
    if length < 1e-6:
        return None
    center = (p1 + p2) * 0.5
    rot_quat = Vector((0, 0, 1)).rotation_difference(vec.normalized())
    
    bpy.ops.mesh.primitive_cylinder_add(
        radius=radius,
        depth=length,
        vertices=32,
        location=center
    )
    obj = bpy.context.active_object
    obj.name = name
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = rot_quat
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
add_cylinder(location=(0, 0.004, 0), radius=0.048, depth=0.008, rotation_euler=(math.pi/2, 0, 0), name="Rosette_Base")
add_cylinder(location=(0, 0.010, 0), radius=0.040, depth=0.006, rotation_euler=(math.pi/2, 0, 0), name="Rosette_Mid")
add_cylinder(location=(0, 0.015, 0), radius=0.030, depth=0.006, rotation_euler=(math.pi/2, 0, 0), name="Rosette_Top")

# Horizontal stalk extending forward along Y axis
add_rod_between((0, 0.018, 0), (0, 0.065, 0), radius=0.014, name="Rosette_Stalk")

# 2. Central Vertical Pivot Hub
add_rod_between((0, 0.065, -0.065), (0, 0.065, 0.065), radius=0.012, name="Hub_Shaft")
add_sphere((0, 0.065, 0.065), radius=0.015, name="Hub_TopCap")
add_sphere((0, 0.065, -0.065), radius=0.015, name="Hub_BottomCap")
add_cylinder((0, 0.065, 0), radius=0.016, depth=0.012, name="Hub_CenterRing")

# 3. Upper Swivel Rod (Arm 1) - Angle = 18 degrees
z_upper = 0.030
p_hub_upper = Vector((0, 0.065, z_upper))
add_cylinder(p_hub_upper, radius=0.016, depth=0.018, name="Arm1_Collar")

angle1 = math.radians(18.0)
dir1 = Vector((math.cos(angle1), math.sin(angle1), 0.0))

p_start1 = p_hub_upper + dir1 * 0.016
p_bend1 = p_start1 + dir1 * 0.220
p_tip1 = p_bend1 + Vector((0, 0, 0.035))

add_rod_between(p_start1, p_bend1, radius=0.0075, name="Arm1_MainRod")
add_sphere(p_bend1, radius=0.0075, name="Arm1_Elbow")
add_rod_between(p_bend1, p_tip1, radius=0.0075, name="Arm1_Hook")
add_sphere(p_tip1, radius=0.0085, name="Arm1_TipCap")

# 4. Lower Swivel Rod (Arm 2) - Angle = 60 degrees
z_lower = -0.030
p_hub_lower = Vector((0, 0.065, z_lower))
add_cylinder(p_hub_lower, radius=0.016, depth=0.018, name="Arm2_Collar")

angle2 = math.radians(60.0)
dir2 = Vector((math.cos(angle2), math.sin(angle2), 0.0))

p_start2 = p_hub_lower + dir2 * 0.016
p_bend2 = p_start2 + dir2 * 0.240
p_tip2 = p_bend2 + Vector((0, 0, 0.035))

add_rod_between(p_start2, p_bend2, radius=0.0075, name="Arm2_MainRod")
add_sphere(p_bend2, radius=0.0075, name="Arm2_Elbow")
add_rod_between(p_bend2, p_tip2, radius=0.0075, name="Arm2_Hook")
add_sphere(p_tip2, radius=0.0085, name="Arm2_TipCap")

# Combine all mesh components into a single coherent assembly
bpy.ops.object.select_all(action='DESELECT')
for obj in created_objects:
    if obj and obj.name in bpy.data.objects:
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