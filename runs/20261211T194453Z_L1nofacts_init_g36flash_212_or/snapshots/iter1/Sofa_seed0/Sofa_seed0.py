import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing objects and mesh data
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for mesh in bpy.data.meshes:
    bpy.data.meshes.remove(mesh)

def clamp(val, min_v, max_v):
    return max(min_v, min(val, max_v))

def build_leg(name, loc, height=0.12, r_top=0.025, r_bot=0.015, tilt_angle=(0.0, 0.0)):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=16,
        radius1=r_bot,
        radius2=r_top,
        depth=height
    )
    for v in bm.verts:
        v.co.z -= height / 2.0

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = (tilt_angle[0], tilt_angle[1], 0)
    
    for p in mesh.polygons:
        p.use_smooth = True
        
    return obj

def build_box_block(name, loc, size, bevel_radius=0.02):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    for v in bm.verts:
        v.co.x *= size[0] / 2.0
        v.co.y *= size[1] / 2.0
        v.co.z *= size[2] / 2.0
        
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    
    if bevel_radius > 0:
        bev = obj.modifiers.new(name="Bevel", type='BEVEL')
        bev.width = bevel_radius
        bev.segments = 3
        bev.limit_method = 'NONE'
        
    for p in mesh.polygons:
        p.use_smooth = True
        
    return obj

def build_cushion(name, loc, size, puff=0.03, bevel_radius=0.025, rot=(0, 0, 0), tuft_line=False):
    dx, dy, dz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    for v in bm.verts:
        v.co.x *= dx / 2.0
        v.co.y *= dy / 2.0
        v.co.z *= dz / 2.0
        
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=5, use_grid_fill=True)
    
    hx, hy, hz = dx / 2.0, dy / 2.0, dz / 2.0
    for v in bm.verts:
        nx = clamp(v.co.x / hx, -1.0, 1.0) if hx > 0 else 0
        ny = clamp(v.co.y / hy, -1.0, 1.0) if hy > 0 else 0
        nz = clamp(v.co.z / hz, -1.0, 1.0) if hz > 0 else 0
        
        sx = math.cos(nx * math.pi / 2.0)
        sy = math.cos(ny * math.pi / 2.0)
        sz = math.cos(nz * math.pi / 2.0)
        
        v.co.x += math.copysign(puff * 0.3 * sy * sz, nx)
        v.co.y += math.copysign(puff * 0.3 * sx * sz, ny)
        v.co.z += math.copysign(puff * sx * sy, nz)

        if tuft_line and abs(ny) < 0.15:
            v.co.z -= 0.015 * sx

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = bevel_radius
    bev.segments = 2
    bev.limit_method = 'NONE'
    
    subd = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subd.levels = 1
    subd.render_levels = 1
    
    for p in mesh.polygons:
        p.use_smooth = True
        
    return obj

def build_pillow(name, loc, size=(0.34, 0.14, 0.34), rot=(0, 0, 0)):
    dx, dy, dz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    for v in bm.verts:
        v.co.x *= dx / 2.0
        v.co.y *= dy / 2.0
        v.co.z *= dz / 2.0
        
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=4, use_grid_fill=True)
    
    hx, hy, hz = dx / 2.0, dy / 2.0, dz / 2.0
    for v in bm.verts:
        nx = clamp(v.co.x / hx, -1.0, 1.0)
        ny = clamp(v.co.y / hy, -1.0, 1.0)
        nz = clamp(v.co.z / hz, -1.0, 1.0)
        
        factor = math.cos(nx * math.pi / 2.0) * math.cos(nz * math.pi / 2.0)
        if abs(ny) > 0.3:
            v.co.y += math.copysign(0.035 * factor, ny)
            
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.02
    bev.segments = 2
    
    subd = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subd.levels = 1
    subd.render_levels = 1
    
    for p in mesh.polygons:
        p.use_smooth = True
        
    return obj

collection = bpy.context.collection
created_objects = []

# ---------------------------------------------------------
# Modular Layout Coordinates & Alignment Parameters
# Floor level: Z = 0.0
# Base frames: Z = 0.12 to 0.24 (center Z = 0.18, height 0.12)
# Seat cushions: Z = 0.24 to 0.38 (center Z = 0.31, height 0.14)
# Backrests & Armrests interlock seamlessly with base
# ---------------------------------------------------------

# 1. Tapered Angled Feet (Resting on floor Z=0 to Z=0.12)
legs_data = [
    ((-1.00, -1.25, 0.06), (-0.08, -0.08)),
    ((-0.40, -1.25, 0.06), (-0.08, 0.08)),
    ((-1.00,  0.35, 0.06), (0.08, -0.08)),
    ((-0.30,  0.35, 0.06), (0.08, 0.08)),
    (( 1.58,  0.35, 0.06), (0.08, 0.08)),
    (( 0.60, -0.35, 0.06), (-0.08, 0.0)),
    (( 1.58, -0.35, 0.06), (-0.08, 0.08)),
]

for i, (loc, tilt) in enumerate(legs_data):
    leg = build_leg(f"Leg_{i}", loc, height=0.12, tilt_angle=tilt)
    collection.objects.link(leg)
    created_objects.append(leg)

# 2. Main L-Shaped Frame Base Platforms
chaise_base = build_box_block("Chaise_Base", (-0.70, -0.45, 0.18), (0.80, 1.80, 0.12), bevel_radius=0.015)
collection.objects.link(chaise_base)
created_objects.append(chaise_base)

main_base = build_box_block("Main_Base", (0.69, 0.00, 0.18), (1.98, 0.90, 0.12), bevel_radius=0.015)
collection.objects.link(main_base)
created_objects.append(main_base)

# 3. Rear Support Frame (Structural back structure attached to base)
rear_frame_chaise = build_box_block("Rear_Frame_Chaise", (-0.70, 0.375, 0.52), (0.80, 0.15, 0.56), bevel_radius=0.015)
collection.objects.link(rear_frame_chaise)
created_objects.append(rear_frame_chaise)

rear_frame_main = build_box_block("Rear_Frame_Main", (0.69, 0.375, 0.52), (1.98, 0.15, 0.56), bevel_radius=0.015)
collection.objects.link(rear_frame_main)
created_objects.append(rear_frame_main)

# 4. Solid Armrests on outer ends
left_arm = build_cushion("Left_Armrest", (-1.01, -0.45, 0.42), (0.18, 1.80, 0.36), puff=0.015, bevel_radius=0.025)
collection.objects.link(left_arm)
created_objects.append(left_arm)

right_arm = build_cushion("Right_Armrest", (1.59, 0.00, 0.42), (0.18, 0.90, 0.36), puff=0.015, bevel_radius=0.025)
collection.objects.link(right_arm)
created_objects.append(right_arm)

# 5. Seat Cushions (snapped directly onto top of base frame at Z=0.24)
chaise_seat = build_cushion("Chaise_Seat", (-0.61, -0.525, 0.31), (0.60, 1.59, 0.14), puff=0.025, bevel_radius=0.025, tuft_line=True)
collection.objects.link(chaise_seat)
created_objects.append(chaise_seat)

mid_seat = build_cushion("Mid_Seat", (-0.01, -0.08, 0.31), (0.58, 0.72, 0.14), puff=0.025, bevel_radius=0.025)
collection.objects.link(mid_seat)
created_objects.append(mid_seat)

right_seat_1 = build_cushion("Right_Seat_1", (0.60, -0.08, 0.31), (0.58, 0.72, 0.14), puff=0.025, bevel_radius=0.025)
collection.objects.link(right_seat_1)
created_objects.append(right_seat_1)

right_seat_2 = build_cushion("Right_Seat_2", (1.21, -0.08, 0.31), (0.58, 0.72, 0.14), puff=0.025, bevel_radius=0.025)
collection.objects.link(right_seat_2)
created_objects.append(right_seat_2)

# 6. Padded Backrest Segments of Varying Heights (attached to rear frame)
back_chaise = build_cushion("Back_Chaise", (-0.61, 0.30, 0.58), (0.60, 0.16, 0.44), puff=0.02, bevel_radius=0.025, rot=(0.08, 0, 0))
collection.objects.link(back_chaise)
created_objects.append(back_chaise)

back_tall = build_cushion("Back_Tall", (-0.01, 0.30, 0.65), (0.58, 0.16, 0.58), puff=0.025, bevel_radius=0.025, rot=(0.08, 0, 0), tuft_line=True)
collection.objects.link(back_tall)
created_objects.append(back_tall)

back_med = build_cushion("Back_Med", (0.60, 0.30, 0.61), (0.58, 0.16, 0.50), puff=0.02, bevel_radius=0.025, rot=(0.08, 0, 0))
collection.objects.link(back_med)
created_objects.append(back_med)

back_low = build_cushion("Back_Low", (1.21, 0.30, 0.56), (0.58, 0.16, 0.40), puff=0.02, bevel_radius=0.025, rot=(0.08, 0, 0))
collection.objects.link(back_low)
created_objects.append(back_low)

# 7. Decorative Accent Throw Pillows
pillow_1 = build_pillow("Pillow_Chaise", (-0.75, -0.80, 0.44), size=(0.34, 0.14, 0.34), rot=(0.2, 0.3, 0.4))
collection.objects.link(pillow_1)
created_objects.append(pillow_1)

pillow_2 = build_pillow("Pillow_Corner", (-0.45, 0.10, 0.45), size=(0.36, 0.14, 0.36), rot=(0.1, -0.4, 0.2))
collection.objects.link(pillow_2)
created_objects.append(pillow_2)

pillow_3 = build_pillow("Pillow_Right", (1.35, 0.00, 0.44), size=(0.34, 0.14, 0.34), rot=(-0.2, -0.3, -0.2))
collection.objects.link(pillow_3)
created_objects.append(pillow_3)

# Convert all modifier stacks into geometry before combining
for obj in list(created_objects):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target='MESH')
    obj.select_set(False)

# Join all elements into one cohesive 3D object
bpy.ops.object.select_all(action='DESELECT')
for obj in created_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = created_objects[0]
bpy.ops.object.join()

final_sofa = bpy.context.view_layer.objects.active
final_sofa.name = "Sectional_Sofa"

# Center the complete sofa assembly at the origin (base on ground plane)
bbox = [final_sofa.matrix_world @ Vector(corner) for corner in final_sofa.bound_box]
min_x = min(v.x for v in bbox)
max_x = max(v.x for v in bbox)
min_y = min(v.y for v in bbox)
max_y = max(v.y for v in bbox)
min_z = min(v.z for v in bbox)

center_x = (min_x + max_x) / 2.0
center_y = (min_y + max_y) / 2.0

final_sofa.location.x -= center_x
final_sofa.location.y -= center_y
final_sofa.location.z -= min_z

bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
