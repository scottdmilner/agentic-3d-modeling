import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing scene objects and mesh data
if bpy.ops.object.select_all.poll():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)

def clamp(val, min_v, max_v):
    return max(min_v, min(val, max_v))

def create_box_mesh(name, size):
    dx, dy, dz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= dx / 2.0
        v.co.y *= dy / 2.0
        v.co.z *= dz / 2.0
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_leg(name, loc, height=0.12, r_top=0.025, r_bot=0.015, tilt=(0.0, 0.0)):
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
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = (tilt[0], tilt[1], 0.0)
    for p in mesh.polygons:
        p.use_smooth = True
    return obj

def build_block(name, loc, size, bevel_radius=0.015):
    mesh = create_box_mesh(f"{name}_mesh", size)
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

def build_cushion(name, loc, size, puff=0.012, bevel_radius=0.018, tuft_line=False, rot=(0.0, 0.0, 0.0)):
    dx, dy, dz = size
    hx, hy, hz = dx / 2.0, dy / 2.0, dz / 2.0
    
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    for v in bm.verts:
        v.co.x *= hx
        v.co.y *= hy
        v.co.z *= hz
        
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=4, use_grid_fill=True)
    
    for v in bm.verts:
        nx = clamp(v.co.x / hx, -1.0, 1.0) if hx > 0 else 0
        ny = clamp(v.co.y / hy, -1.0, 1.0) if hy > 0 else 0
        nz = clamp(v.co.z / hz, -1.0, 1.0) if hz > 0 else 0
        
        sx = math.cos(nx * math.pi * 0.5)
        sy = math.cos(ny * math.pi * 0.5)
        sz = math.cos(nz * math.pi * 0.5)
        
        v.co.x += puff * math.copysign(sy * sz, nx) if hx > 0 else 0
        v.co.y += puff * math.copysign(sx * sz, ny) if hy > 0 else 0
        v.co.z += puff * math.copysign(sx * sy, nz) if hz > 0 else 0

        if tuft_line and abs(ny) < 0.2:
            v.co.z -= 0.01 * sx

    mesh = bpy.data.meshes.new(f"{name}_mesh")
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

def build_pillow(name, loc, size=(0.32, 0.12, 0.32), rot=(0.0, 0.0, 0.0)):
    dx, dy, dz = size
    hx, hy, hz = dx / 2.0, dy / 2.0, dz / 2.0
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= hx
        v.co.y *= hy
        v.co.z *= hz
        
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=4, use_grid_fill=True)
    
    for v in bm.verts:
        nx = clamp(v.co.x / hx, -1.0, 1.0)
        ny = clamp(v.co.y / hy, -1.0, 1.0)
        nz = clamp(v.co.z / hz, -1.0, 1.0)
        
        factor = math.cos(nx * math.pi * 0.5) * math.cos(nz * math.pi * 0.5)
        v.co.y += math.copysign(0.02 * factor, ny)
        
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.012
    bev.segments = 2
    
    subd = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subd.levels = 1
    subd.render_levels = 1
    
    for p in mesh.polygons:
        p.use_smooth = True
    return obj

collection = bpy.context.collection
created_objects = []

# 1. Tapered Support Legs
legs_layout = [
    ("Leg_Chaise_FL", (-0.91, -1.41, 0.06), (-0.05, -0.05)),
    ("Leg_Chaise_FR", (-0.11, -1.41, 0.06), (-0.05, 0.05)),
    ("Leg_Chaise_ML", (-0.91, -0.55, 0.06), (0.0, -0.05)),
    ("Leg_Chaise_RL", (-0.91, 0.31, 0.06),  (0.05, -0.05)),
    ("Leg_Corner_RR", (-0.11, 0.31, 0.06),  (0.05, 0.05)),
    ("Leg_Main_FM",   (0.80, -0.41, 0.06),  (-0.05, 0.0)),
    ("Leg_Main_FR",   (1.71, -0.41, 0.06),  (-0.05, 0.05)),
    ("Leg_Main_RM",   (0.80, 0.31, 0.06),   (0.05, 0.0)),
    ("Leg_Main_RR",   (1.71, 0.31, 0.06),   (0.05, 0.05)),
]

for name, loc, tilt in legs_layout:
    leg = build_leg(name, loc, height=0.12, r_top=0.025, r_bot=0.015, tilt=tilt)
    collection.objects.link(leg)
    created_objects.append(leg)

# 2. Base Platform Frames
chaise_base = build_block("Chaise_Base", (-0.51, -0.55, 0.19), (0.98, 1.90, 0.14), bevel_radius=0.015)
collection.objects.link(chaise_base)
created_objects.append(chaise_base)

main_base = build_block("Main_Base", (0.89, -0.05, 0.19), (1.82, 0.90, 0.14), bevel_radius=0.015)
collection.objects.link(main_base)
created_objects.append(main_base)

# 3. Solid Armrests
arm_left = build_cushion("Armrest_Left", (-0.91, -0.55, 0.36), (0.18, 1.90, 0.48), puff=0.008, bevel_radius=0.02)
collection.objects.link(arm_left)
created_objects.append(arm_left)

arm_right = build_cushion("Armrest_Right", (1.71, -0.05, 0.36), (0.18, 0.90, 0.48), puff=0.008, bevel_radius=0.02)
collection.objects.link(arm_right)
created_objects.append(arm_right)

# 4. Rear Backrest Frame
rear_chaise = build_block("Rear_Chaise_Frame", (-0.42, 0.31, 0.49), (0.80, 0.18, 0.46), bevel_radius=0.015)
collection.objects.link(rear_chaise)
created_objects.append(rear_chaise)

rear_main = build_block("Rear_Main_Frame", (0.80, 0.31, 0.49), (1.64, 0.18, 0.46), bevel_radius=0.015)
collection.objects.link(rear_main)
created_objects.append(rear_main)

# 5. Modular Seat Cushions
chaise_seat = build_cushion("Chaise_Seat", (-0.42, -0.64, 0.33), (0.78, 1.68, 0.14), puff=0.015, bevel_radius=0.02, tuft_line=True)
collection.objects.link(chaise_seat)
created_objects.append(chaise_seat)

main_seat_1 = build_cushion("Main_Seat_1", (0.255, -0.14, 0.33), (0.53, 0.68, 0.14), puff=0.015, bevel_radius=0.02)
collection.objects.link(main_seat_1)
created_objects.append(main_seat_1)

main_seat_2 = build_cushion("Main_Seat_2", (0.800, -0.14, 0.33), (0.53, 0.68, 0.14), puff=0.015, bevel_radius=0.02)
collection.objects.link(main_seat_2)
created_objects.append(main_seat_2)

main_seat_3 = build_cushion("Main_Seat_3", (1.345, -0.14, 0.33), (0.53, 0.68, 0.14), puff=0.015, bevel_radius=0.02)
collection.objects.link(main_seat_3)
created_objects.append(main_seat_3)

# 6. Backrest Cushions of Varying Heights
back_chaise = build_cushion("Back_Chaise", (-0.42, 0.14, 0.59), (0.78, 0.16, 0.42), puff=0.015, bevel_radius=0.02)
collection.objects.link(back_chaise)
created_objects.append(back_chaise)

back_tall = build_cushion("Back_Tall", (0.255, 0.14, 0.62), (0.53, 0.16, 0.48), puff=0.018, bevel_radius=0.02, tuft_line=True)
collection.objects.link(back_tall)
created_objects.append(back_tall)

back_med = build_cushion("Back_Med", (0.800, 0.14, 0.60), (0.53, 0.16, 0.44), puff=0.015, bevel_radius=0.02)
collection.objects.link(back_med)
created_objects.append(back_med)

back_low = build_cushion("Back_Low", (1.345, 0.14, 0.57), (0.53, 0.16, 0.38), puff=0.015, bevel_radius=0.02)
collection.objects.link(back_low)
created_objects.append(back_low)

# 7. Soft Throw Pillows
pillow_1 = build_pillow("Pillow_Chaise", (-0.50, -0.70, 0.48), size=(0.32, 0.12, 0.32), rot=(0.20, 0.15, -0.20))
collection.objects.link(pillow_1)
created_objects.append(pillow_1)

pillow_2 = build_pillow("Pillow_Corner", (-0.10, 0.02, 0.48), size=(0.32, 0.12, 0.32), rot=(0.15, -0.20, 0.30))
collection.objects.link(pillow_2)
created_objects.append(pillow_2)

pillow_3 = build_pillow("Pillow_Right", (1.30, -0.10, 0.48), size=(0.32, 0.12, 0.32), rot=(-0.15, -0.20, 0.15))
collection.objects.link(pillow_3)
created_objects.append(pillow_3)

# ---------------------------------------------------------
# Convert and Join into a Single Final Object
# ---------------------------------------------------------
bpy.ops.object.select_all(action='DESELECT')
for obj in created_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = created_objects[0]
bpy.ops.object.convert(target='MESH')
bpy.ops.object.join()

final_sofa = bpy.context.view_layer.objects.active
final_sofa.name = "Sectional_Sofa"

# Center assembly at origin (X=0, Y=0) and place bottom at Z=0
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
