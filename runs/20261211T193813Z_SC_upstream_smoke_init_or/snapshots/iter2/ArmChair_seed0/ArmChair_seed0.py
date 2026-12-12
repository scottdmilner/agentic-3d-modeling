import bpy
import bmesh
import math
from mathutils import Vector, Euler

# --------------------------------------------------------------------
# Scene Reset
# --------------------------------------------------------------------
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for block in [bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights]:
    for item in list(block):
        block.remove(item)

# --------------------------------------------------------------------
# Materials
# --------------------------------------------------------------------
mat_fabric = bpy.data.materials.new(name="Fabric_Upholstery")
mat_fabric.use_nodes = True
bsdf = mat_fabric.node_tree.nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs["Base Color"].default_value = (0.15, 0.22, 0.30, 1.0)  # Slate blue fabric
    bsdf.inputs["Roughness"].default_value = 0.85

mat_wood = bpy.data.materials.new(name="Wood_Legs")
mat_wood.use_nodes = True
bsdf_w = mat_wood.node_tree.nodes.get("Principled BSDF")
if bsdf_w:
    bsdf_w.inputs["Base Color"].default_value = (0.12, 0.07, 0.04, 1.0)  # Dark walnut
    bsdf_w.inputs["Roughness"].default_value = 0.45

mat_brass = bpy.data.materials.new(name="Brass_Ferrules")
mat_brass.use_nodes = True
bsdf_b = mat_brass.node_tree.nodes.get("Principled BSDF")
if bsdf_b:
    bsdf_b.inputs["Base Color"].default_value = (0.85, 0.65, 0.25, 1.0)
    bsdf_b.inputs["Metallic"].default_value = 0.95
    bsdf_b.inputs["Roughness"].default_value = 0.25

# --------------------------------------------------------------------
# Geometry Generation Helpers
# --------------------------------------------------------------------
def create_rounded_box(name, location, size, bevel_radius=0.04, mat=mat_fabric):
    """Creates a properly dimensioned rounded box mesh object."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    sx, sy, sz = size
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
        
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = location
    
    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = bevel_radius
    bevel.segments = 4
    
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    
    if mat:
        obj.data.materials.append(mat)
        
    return obj

def create_cushion(name, location, size, tilt_x_deg=0.0, mat=mat_fabric):
    """Creates a soft crowned cushion."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    sx, sy, sz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
        
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=4, use_grid_fill=True)
    
    # Soft cushion bulge/crowning
    for v in bm.verts:
        nx = max(-1.0, min(1.0, v.co.x / (sx / 2.0)))
        ny = max(-1.0, min(1.0, v.co.y / (sy / 2.0)))
        crown = (1.0 - nx**2) * (1.0 - ny**2) * (sz * 0.18)
        if v.co.z > 0:
            v.co.z += crown
        else:
            v.co.z -= crown * 0.4
            
    for f in bm.faces:
        f.smooth = True
        
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = location
    if tilt_x_deg != 0:
        obj.rotation_euler.x = math.radians(tilt_x_deg)
        
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    
    if mat:
        obj.data.materials.append(mat)
        
    return obj

def create_tapered_leg(name, p_top, p_bot, r_top=0.025, r_bot=0.012):
    """Creates a tapered wooden leg with brass ferrule attached between p_top and p_bot."""
    vec = p_bot - p_top
    length = vec.length
    if length < 1e-5:
        return
    
    mid = (p_top + p_bot) / 2.0
    dir_norm = vec.normalized()
    
    # Leg Body
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    segments = 16
    top_v, bot_v = [], []
    for i in range(segments):
        a = 2.0 * math.pi * i / segments
        ca, sa = math.cos(a), math.sin(a)
        top_v.append(bm.verts.new((ca * r_top, sa * r_top, length / 2.0)))
        bot_v.append(bm.verts.new((ca * r_bot, sa * r_bot, -length / 2.0)))
        
    for i in range(segments):
        ni = (i + 1) % segments
        bm.faces.new([bot_v[i], bot_v[ni], top_v[ni], top_v[i]])
    bm.faces.new(reversed(top_v))
    bm.faces.new(bot_v)
    
    for f in bm.faces:
        f.smooth = True
        
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = mid
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = Vector((0, 0, -1)).rotation_difference(dir_norm)
    obj.data.materials.append(mat_wood)
    
    # Brass Ferrule
    cap_len = length * 0.22
    cap_r_top = r_bot + (r_top - r_bot) * 0.22
    cap_mid = p_bot - dir_norm * (cap_len / 2.0)
    
    cap_mesh = bpy.data.meshes.new(name + "_Ferrule")
    cap_obj = bpy.data.objects.new(name + "_Ferrule", cap_mesh)
    bpy.context.collection.objects.link(cap_obj)
    
    bm_c = bmesh.new()
    c_top, c_bot = [], []
    for i in range(segments):
        a = 2.0 * math.pi * i / segments
        ca, sa = math.cos(a), math.sin(a)
        c_top.append(bm_c.verts.new((ca * cap_r_top, sa * cap_r_top, cap_len / 2.0)))
        c_bot.append(bm_c.verts.new((ca * (r_bot * 1.01), sa * (r_bot * 1.01), -cap_len / 2.0)))
        
    for i in range(segments):
        ni = (i + 1) % segments
        bm_c.faces.new([c_bot[i], c_bot[ni], c_top[ni], c_top[i]])
    bm_c.faces.new(reversed(c_top))
    bm_c.faces.new(c_bot)
    
    for f in bm_c.faces:
        f.smooth = True
        
    bm_c.to_mesh(cap_mesh)
    bm_c.free()
    
    cap_obj.location = cap_mid
    cap_obj.rotation_mode = 'QUATERNION'
    cap_obj.rotation_quaternion = Vector((0, 0, -1)).rotation_difference(dir_norm)
    cap_obj.data.materials.append(mat_brass)

# --------------------------------------------------------------------
# 1. ARMCHAIR CONSTRUCTION
# --------------------------------------------------------------------
chair_y = 0.25

# Base Frame (Seat Platform)
chair_base_z = 0.20
chair_base_h = 0.12
chair_base = create_rounded_box(
    "Chair_Base",
    location=Vector((0.0, chair_y, chair_base_z)),
    size=(0.76, 0.72, chair_base_h),
    bevel_radius=0.03
)

# Seat Cushion
cushion_h = 0.12
cushion_z = chair_base_z + (chair_base_h / 2.0) + (cushion_h / 2.0) - 0.02
seat_cushion = create_cushion(
    "Chair_Seat_Cushion",
    location=Vector((0.0, chair_y - 0.02, cushion_z)),
    size=(0.62, 0.62, cushion_h)
)

# Armrests (Left & Right)
arm_w, arm_d, arm_h = 0.12, 0.74, 0.38
arm_z = chair_base_z + 0.12
left_arm = create_rounded_box(
    "Chair_Armrest_L",
    location=Vector((-0.38, chair_y, arm_z)),
    size=(arm_w, arm_d, arm_h),
    bevel_radius=0.04
)
right_arm = create_rounded_box(
    "Chair_Armrest_R",
    location=Vector((0.38, chair_y, arm_z)),
    size=(arm_w, arm_d, arm_h),
    bevel_radius=0.04
)

# Backrest (Slightly Reclined)
back_w, back_d, back_h = 0.62, 0.14, 0.50
back_y = chair_y + (arm_d / 2.0) - (back_d / 2.0) - 0.02
back_z = cushion_z + (back_h / 2.0) - 0.02
backrest = create_cushion(
    "Chair_Backrest",
    location=Vector((0.0, back_y, back_z)),
    size=(back_w, back_d, back_h),
    tilt_x_deg=10.0
)

# Chair Legs (Splayed tapered legs touching Z=0)
leg_top_z = chair_base_z - (chair_base_h / 2.0)
chair_legs = [
    ("Chair_Leg_FL", Vector((-0.32, chair_y - 0.28, leg_top_z)), Vector((-0.36, chair_y - 0.32, 0.0))),
    ("Chair_Leg_FR", Vector(( 0.32, chair_y - 0.28, leg_top_z)), Vector(( 0.36, chair_y - 0.32, 0.0))),
    ("Chair_Leg_BL", Vector((-0.32, chair_y + 0.28, leg_top_z)), Vector((-0.36, chair_y + 0.32, 0.0))),
    ("Chair_Leg_BR", Vector(( 0.32, chair_y + 0.28, leg_top_z)), Vector(( 0.36, chair_y + 0.32, 0.0))),
]
for leg_name, p1, p2 in chair_legs:
    create_tapered_leg(leg_name, p1, p2)

# --------------------------------------------------------------------
# 2. OTTOMAN / FOOTREST CONSTRUCTION
# --------------------------------------------------------------------
ott_y = -0.45
ott_base_z = 0.18
ott_base_h = 0.10
ott_w, ott_d = 0.58, 0.44

# Ottoman Base Frame
ottoman_base = create_rounded_box(
    "Ottoman_Base",
    location=Vector((0.0, ott_y, ott_base_z)),
    size=(ott_w, ott_d, ott_base_h),
    bevel_radius=0.03
)

# Ottoman Cushion
ott_cush_h = 0.10
ott_cush_z = ott_base_z + (ott_base_h / 2.0) + (ott_cush_h / 2.0) - 0.015
ottoman_cushion = create_cushion(
    "Ottoman_Cushion",
    location=Vector((0.0, ott_y, ott_cush_z)),
    size=(ott_w - 0.02, ott_d - 0.02, ott_cush_h)
)

# Ottoman Legs
ott_leg_top_z = ott_base_z - (ott_base_h / 2.0)
ott_legs = [
    ("Ott_Leg_FL", Vector((-0.24, ott_y - 0.17, ott_leg_top_z)), Vector((-0.27, ott_y - 0.20, 0.0))),
    ("Ott_Leg_FR", Vector(( 0.24, ott_y - 0.17, ott_leg_top_z)), Vector(( 0.27, ott_y - 0.20, 0.0))),
    ("Ott_Leg_BL", Vector((-0.24, ott_y + 0.17, ott_leg_top_z)), Vector((-0.27, ott_y + 0.20, 0.0))),
    ("Ott_Leg_BR", Vector(( 0.24, ott_y + 0.17, ott_leg_top_z)), Vector(( 0.27, ott_y + 0.20, 0.0))),
]
for leg_name, p1, p2 in ott_legs:
    create_tapered_leg(leg_name, p1, p2)

# --------------------------------------------------------------------
# 3. CAMERA & LIGHTING
# --------------------------------------------------------------------
cam_data = bpy.data.cameras.new("Camera_34")
cam_data.lens = 45
cam_obj = bpy.data.objects.new("Camera_34", cam_data)
bpy.context.collection.objects.link(cam_obj)

cam_obj.location = Vector((2.0, -2.4, 1.6))
target_loc = Vector((0.0, -0.1, 0.3))

direction = target_loc - cam_obj.location
cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
bpy.context.scene.camera = cam_obj

# Lighting Setup
key_light = bpy.data.lights.new(name="Key_Light", type='AREA')
key_light.energy = 600
key_light.size = 2.5
key_obj = bpy.data.objects.new(name="Key_Light", object_data=key_light)
bpy.context.collection.objects.link(key_obj)
key_obj.location = Vector((2.5, -2.0, 3.0))
key_obj.rotation_euler = Euler((math.radians(45), math.radians(15), math.radians(35)), 'XYZ')

fill_light = bpy.data.lights.new(name="Fill_Light", type='AREA')
fill_light.energy = 250
fill_light.size = 3.5
fill_obj = bpy.data.objects.new(name="Fill_Light", object_data=fill_light)
bpy.context.collection.objects.link(fill_obj)
fill_obj.location = Vector((-2.5, -1.2, 2.0))
fill_obj.rotation_euler = Euler((math.radians(35), math.radians(-25), math.radians(-45)), 'XYZ')

rim_light = bpy.data.lights.new(name="Rim_Light", type='SPOT')
rim_light.energy = 400
rim_light.spot_size = math.radians(60)
rim_obj = bpy.data.objects.new(name="Rim_Light", object_data=rim_light)
bpy.context.collection.objects.link(rim_obj)
rim_obj.location = Vector((0.5, 2.5, 2.8))
rim_obj.rotation_euler = (target_loc - rim_obj.location).to_track_quat('-Z', 'Y').to_euler()