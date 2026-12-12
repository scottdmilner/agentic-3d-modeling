import bpy
import bmesh
import math
from mathutils import Vector, Euler

# --------------------------------------------------------------------
# Scene Reset
# --------------------------------------------------------------------
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# Remove orphan data blocks
for block in [bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights]:
    for item in block:
        block.remove(item)

# --------------------------------------------------------------------
# Materials
# --------------------------------------------------------------------
mat_fabric = bpy.data.materials.new(name="Fabric_Upholstery")
mat_fabric.use_nodes = True
nodes = mat_fabric.node_tree.nodes
bsdf = nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs["Base Color"].default_value = (0.18, 0.24, 0.32, 1.0)  # Deep slate blue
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
# Mesh Helpers
# --------------------------------------------------------------------
def create_rounded_box(name, location, size, bevel_radius=0.03, mat=mat_fabric):
    """Creates a rounded box mesh object."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    # Scale dimensions
    sx, sy, sz = size
    for v in bm.verts:
        v.co.x *= sx / 2.0
        v.co.y *= sy / 2.0
        v.co.z *= sz / 2.0
        
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = location
    
    # Bevel & Subsurf modifiers for soft upholstered look
    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = bevel_radius
    bevel.segments = 4
    bevel.limit_method = 'NONE'
    
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    
    if mat:
        obj.data.materials.append(mat)
        
    return obj


def create_cushion(name, location, size, tufting=False, tilt_x_deg=0.0, mat=mat_fabric):
    """Creates a plush cushion with soft crowned surface and optional button tufting."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    sx, sy, sz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= sx / 2.0
        v.co.y *= sy / 2.0
        v.co.z *= sz / 2.0
        
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=5)
    
    # Soft pillow crowning deformation
    for v in bm.verts:
        nx = max(-1.0, min(1.0, v.co.x / (sx / 2.0)))
        ny = max(-1.0, min(1.0, v.co.y / (sy / 2.0)))
        nz = max(-1.0, min(1.0, v.co.z / (sz / 2.0)))
        
        crown = (1.0 - nx**2) * (1.0 - ny**2) * (sz * 0.15)
        if v.co.z > 0:
            v.co.z += crown
        else:
            v.co.z -= crown * 0.5
            
        side_bulge_x = (1.0 - ny**2) * (1.0 - nz**2) * (sx * 0.04)
        v.co.x += math.copysign(side_bulge_x, v.co.x)

    # Tufting indents if requested
    if tufting:
        grid_x = [-sx * 0.25, 0.0, sx * 0.25]
        grid_y = [-sy * 0.2, sy * 0.2]
        for v in bm.verts:
            if v.co.z > 0:
                for gx in grid_x:
                    for gy in grid_y:
                        dist = math.sqrt((v.co.x - gx)**2 + (v.co.y - gy)**2)
                        if dist < 0.1:
                            v.co.z -= (0.02 * math.cos((dist / 0.1) * (math.pi / 2.0)))
                            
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


def create_tapered_leg(name, p_top, p_bot, r_top=0.028, r_bot=0.014):
    """Creates a sleek tapered chair leg directly attached between two 3D points."""
    vec = p_bot - p_top
    length = vec.length
    if length < 1e-5:
        return
    
    mid = (p_top + p_bot) / 2.0
    dir_norm = vec.normalized()
    
    # Leg Body Mesh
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
    
    # Brass Ferrule Cap at Foot
    cap_len = length * 0.2
    cap_r_top = r_bot + (r_top - r_bot) * 0.2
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
        c_bot.append(bm_c.verts.new((ca * r_bot, sa * r_bot, -cap_len / 2.0)))
        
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
# 1. BUILD UPHOLSTERED ARMCHAIR
# --------------------------------------------------------------------
chair_y = 0.20

# Base Platform Frame (Seat foundation)
chair_base_z = 0.22
chair_base_h = 0.12
chair_base = create_rounded_box(
    "Chair_Base",
    location=Vector((0.0, chair_y, chair_base_z)),
    size=(0.76, 0.74, chair_base_h),
    bevel_radius=0.03
)

# Seat Cushion
cushion_h = 0.14
cushion_z = chair_base_z + (chair_base_h / 2.0) + (cushion_h / 2.0) - 0.015
seat_cushion = create_cushion(
    "Chair_Seat_Cushion",
    location=Vector((0.0, chair_y - 0.02, cushion_z)),
    size=(0.64, 0.64, cushion_h),
    tufting=True
)

# Armrests (Left & Right)
arm_w, arm_d, arm_h = 0.13, 0.78, 0.42
arm_z = chair_base_z - 0.02 + (arm_h / 2.0)
left_arm = create_rounded_box(
    "Chair_Armrest_L",
    location=Vector((-0.42, chair_y, arm_z)),
    size=(arm_w, arm_d, arm_h),
    bevel_radius=0.04
)
right_arm = create_rounded_box(
    "Chair_Armrest_R",
    location=Vector((0.42, chair_y, arm_z)),
    size=(arm_w, arm_d, arm_h),
    bevel_radius=0.04
)

# Reclined Backrest
back_w, back_d, back_h = 0.68, 0.15, 0.52
back_y = chair_y + (arm_d / 2.0) - (back_d / 2.0) - 0.02
back_z = cushion_z + (back_h / 2.0) - 0.02
backrest = create_cushion(
    "Chair_Backrest",
    location=Vector((0.0, back_y, back_z)),
    size=(back_w, back_d, back_h),
    tufting=True,
    tilt_x_deg=-12.0
)

# Chair Legs (Splayed tapered legs touching ground Z=0)
leg_top_z = chair_base_z - (chair_base_h / 2.0) + 0.02
chair_legs = [
    ("Chair_Leg_FL", Vector((-0.34, chair_y - 0.30, leg_top_z)), Vector((-0.39, chair_y - 0.35, 0.0))),
    ("Chair_Leg_FR", Vector(( 0.34, chair_y - 0.30, leg_top_z)), Vector(( 0.39, chair_y - 0.35, 0.0))),
    ("Chair_Leg_BL", Vector((-0.34, chair_y + 0.30, leg_top_z)), Vector((-0.39, chair_y + 0.35, 0.0))),
    ("Chair_Leg_BR", Vector(( 0.34, chair_y + 0.30, leg_top_z)), Vector(( 0.39, chair_y + 0.35, 0.0))),
]
for leg_name, p1, p2 in chair_legs:
    create_tapered_leg(leg_name, p1, p2)


# --------------------------------------------------------------------
# 2. BUILD MATCHING FOOTREST / OTTOMAN
# --------------------------------------------------------------------
ott_y = -0.65
ott_base_z = 0.20
ott_base_h = 0.10
ott_w, ott_d = 0.62, 0.48

# Ottoman Base Frame
ottoman_base = create_rounded_box(
    "Ottoman_Base",
    location=Vector((0.0, ott_y, ott_base_z)),
    size=(ott_w, ott_d, ott_base_h),
    bevel_radius=0.03
)

# Ottoman Cushion
ott_cush_h = 0.12
ott_cush_z = ott_base_z + (ott_base_h / 2.0) + (ott_cush_h / 2.0) - 0.015
ottoman_cushion = create_cushion(
    "Ottoman_Cushion",
    location=Vector((0.0, ott_y, ott_cush_z)),
    size=(ott_w - 0.02, ott_d - 0.02, ott_cush_h),
    tufting=True
)

# Ottoman Legs
ott_leg_top_z = ott_base_z - (ott_base_h / 2.0) + 0.02
ott_legs = [
    ("Ott_Leg_FL", Vector((-0.26, ott_y - 0.18, ott_leg_top_z)), Vector((-0.30, ott_y - 0.22, 0.0))),
    ("Ott_Leg_FR", Vector(( 0.26, ott_y - 0.18, ott_leg_top_z)), Vector(( 0.30, ott_y - 0.22, 0.0))),
    ("Ott_Leg_BL", Vector((-0.26, ott_y + 0.18, ott_leg_top_z)), Vector((-0.30, ott_y + 0.22, 0.0))),
    ("Ott_Leg_BR", Vector(( 0.26, ott_y + 0.18, ott_leg_top_z)), Vector(( 0.30, ott_y + 0.22, 0.0))),
]
for leg_name, p1, p2 in ott_legs:
    create_tapered_leg(leg_name, p1, p2)


# --------------------------------------------------------------------
# 3. CAMERA & THREE-POINT LIGHTING
# --------------------------------------------------------------------
# Camera positioned for elevated 3/4 perspective view
cam_data = bpy.data.cameras.new("Camera_34")
cam_data.lens = 45
cam_obj = bpy.data.objects.new("Camera_34", cam_data)
bpy.context.collection.objects.link(cam_obj)

cam_obj.location = Vector((2.2, -2.5, 1.7))
target_loc = Vector((0.0, -0.2, 0.4))

# Point camera to target
direction = target_loc - cam_obj.location
rot_quat = direction.to_track_quat('-Z', 'Y')
cam_obj.rotation_euler = rot_quat.to_euler()

bpy.context.scene.camera = cam_obj

# Key Light
key_light = bpy.data.lights.new(name="Key_Light", type='AREA')
key_light.energy = 550
key_light.size = 2.5
key_obj = bpy.data.objects.new(name="Key_Light", object_data=key_light)
bpy.context.collection.objects.link(key_obj)
key_obj.location = Vector((2.5, -1.8, 3.0))
key_obj.rotation_euler = Euler((math.radians(45), math.radians(15), math.radians(35)), 'XYZ')

# Fill Light
fill_light = bpy.data.lights.new(name="Fill_Light", type='AREA')
fill_light.energy = 220
fill_light.size = 3.5
fill_obj = bpy.data.objects.new(name="Fill_Light", object_data=fill_light)
bpy.context.collection.objects.link(fill_obj)
fill_obj.location = Vector((-2.5, -1.2, 2.0))
fill_obj.rotation_euler = Euler((math.radians(35), math.radians(-25), math.radians(-45)), 'XYZ')

# Rim Light
rim_light = bpy.data.lights.new(name="Rim_Light", type='SPOT')
rim_light.energy = 350
rim_light.spot_size = math.radians(60)
rim_obj = bpy.data.objects.new(name="Rim_Light", object_data=rim_light)
bpy.context.collection.objects.link(rim_obj)
rim_obj.location = Vector((0.5, 2.5, 2.8))
rim_direction = target_loc - rim_obj.location
rim_obj.rotation_euler = rim_direction.to_track_quat('-Z', 'Y').to_euler()