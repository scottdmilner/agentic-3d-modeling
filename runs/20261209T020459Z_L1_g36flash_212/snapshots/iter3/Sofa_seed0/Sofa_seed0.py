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

def build_leg(name, loc, height=0.14, r_top=0.03, r_bot=0.018, tilt_angle=(0.0, 0.0)):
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

def build_cushion(name, loc, size, puff=0.025, bevel_radius=0.03, rot=(0, 0, 0), tuft_line=False):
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
        nx = clamp(v.co.x / hx, -1.0, 1.0) if hx > 0 else 0
        ny = clamp(v.co.y / hy, -1.0, 1.0) if hy > 0 else 0
        nz = clamp(v.co.z / hz, -1.0, 1.0) if hz > 0 else 0
        
        sx = math.cos(nx * math.pi / 2.0)
        sy = math.cos(ny * math.pi / 2.0)
        sz = math.cos(nz * math.pi / 2.0)
        
        if abs(nz) > 0.4:
            v.co.z += math.copysign(puff * sx * sy, nz)
        if abs(nx) > 0.4:
            v.co.x += math.copysign(puff * 0.4 * sy * sz, nx)
        if abs(ny) > 0.4:
            v.co.y += math.copysign(puff * 0.4 * sx * sz, ny)

        if tuft_line and abs(ny) < 0.1:
            v.co.z -= 0.012 * sx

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

def build_pillow(name, loc, size=(0.36, 0.14, 0.36), rot=(0, 0, 0)):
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

# 1. Tapered Support Legs (Height 0.14m, top at Z=0.14 penetrating into base frame bottom at Z=0.10)
legs_data = [
    ((-1.30, -1.15, 0.07), (-0.05, -0.05)),
    ((-0.65, -1.15, 0.07), (0.05, -0.05)),
    ((-1.30, -0.35, 0.07), (-0.05, 0.0)),
    ((-0.65, -0.35, 0.07), (0.05, 0.0)),
    ((-1.30, 0.35, 0.07), (-0.05, 0.05)),
    ((0.35, 0.35, 0.07), (0.0, 0.05)),
    ((1.30, 0.35, 0.07), (0.05, 0.05)),
    ((0.35, -0.35, 0.07), (0.0, -0.05)),
    ((1.30, -0.35, 0.07), (0.05, -0.05)),
]

for i, (loc, tilt) in enumerate(legs_data):
    leg = build_leg(f"Leg_{i}", loc, height=0.14, r_top=0.03, r_bot=0.018, tilt_angle=tilt)
    collection.objects.link(leg)
    created_objects.append(leg)

# 2. Base Frame Blocks (Z from 0.10 to 0.26, overlapping seamless L-shape assembly)
chaise_base = build_box_block("Chaise_Base", (-0.975, -0.40, 0.18), (0.85, 1.70, 0.16), bevel_radius=0.02)
collection.objects.link(chaise_base)
created_objects.append(chaise_base)

main_base = build_box_block("Main_Base", (0.40, 0.00, 0.18), (2.00, 0.90, 0.16), bevel_radius=0.02)
collection.objects.link(main_base)
created_objects.append(main_base)

# 3. Rear Backrest Structural Frame (Z from 0.18 to 0.65, deeply intersecting base frames)
rear_frame = build_box_block("Rear_Frame_Support", (-0.025, 0.375, 0.415), (2.85, 0.15, 0.47), bevel_radius=0.02)
collection.objects.link(rear_frame)
created_objects.append(rear_frame)

# 4. Solid Armrest Blocks (Intersecting base frame outer sides and rear frame)
left_arm = build_cushion("Left_Armrest", (-1.45, -0.40, 0.32), (0.20, 1.70, 0.44), puff=0.015, bevel_radius=0.03)
collection.objects.link(left_arm)
created_objects.append(left_arm)

right_arm = build_cushion("Right_Armrest", (1.45, 0.00, 0.32), (0.20, 0.90, 0.44), puff=0.015, bevel_radius=0.03)
collection.objects.link(right_arm)
created_objects.append(right_arm)

# 5. Seat Cushions (Z center 0.31, bottom at 0.24 sinking into base frame Z=0.26)
chaise_seat = build_cushion("Chaise_Seat", (-0.975, -0.40, 0.31), (0.78, 1.50, 0.14), puff=0.025, bevel_radius=0.03, tuft_line=True)
collection.objects.link(chaise_seat)
created_objects.append(chaise_seat)

mid_seat = build_cushion("Mid_Seat", (-0.23, -0.05, 0.31), (0.64, 0.70, 0.14), puff=0.025, bevel_radius=0.03)
collection.objects.link(mid_seat)
created_objects.append(mid_seat)

right_seat_1 = build_cushion("Right_Seat_1", (0.40, -0.05, 0.31), (0.64, 0.70, 0.14), puff=0.025, bevel_radius=0.03)
collection.objects.link(right_seat_1)
created_objects.append(right_seat_1)

right_seat_2 = build_cushion("Right_Seat_2", (1.03, -0.05, 0.31), (0.64, 0.70, 0.14), puff=0.025, bevel_radius=0.03)
collection.objects.link(right_seat_2)
created_objects.append(right_seat_2)

# 6. Padded Backrest Segments of Varying Heights (Bottom Z=0.32, intersecting seat cushions & rear frame)
back_1 = build_cushion("Back_Chaise", (-0.975, 0.30, 0.52), (0.78, 0.18, 0.40), puff=0.02, bevel_radius=0.03, rot=(0.06, 0, 0))
collection.objects.link(back_1)
created_objects.append(back_1)

back_2 = build_cushion("Back_Middle_Tall", (-0.23, 0.30, 0.57), (0.64, 0.18, 0.50), puff=0.025, bevel_radius=0.03, rot=(0.04, 0, 0), tuft_line=True)
collection.objects.link(back_2)
created_objects.append(back_2)

back_3 = build_cushion("Back_Right_Med", (0.40, 0.30, 0.54), (0.64, 0.18, 0.44), puff=0.02, bevel_radius=0.03, rot=(0.05, 0, 0))
collection.objects.link(back_3)
created_objects.append(back_3)

back_4 = build_cushion("Back_Right_Low", (1.03, 0.30, 0.50), (0.64, 0.18, 0.36), puff=0.02, bevel_radius=0.03, rot=(0.06, 0, 0))
collection.objects.link(back_4)
created_objects.append(back_4)

# 7. Accent Throw Pillows (Resting naturally and penetrating seat/back cushions)
pillow_1 = build_pillow("Pillow_Chaise", (-0.975, -0.50, 0.40), size=(0.36, 0.14, 0.36), rot=(0.2, 0.3, 0.4))
collection.objects.link(pillow_1)
created_objects.append(pillow_1)

pillow_2 = build_pillow("Pillow_Corner", (0.80, -0.05, 0.40), size=(0.36, 0.14, 0.36), rot=(-0.2, -0.3, -0.4))
collection.objects.link(pillow_2)
created_objects.append(pillow_2)

pillow_lumbar = build_pillow("Pillow_Lumbar", (-0.23, 0.18, 0.40), size=(0.45, 0.12, 0.24), rot=(0.12, 0, 0))
collection.objects.link(pillow_lumbar)
created_objects.append(pillow_lumbar)

# Convert modifier stacks to geometry before joining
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

# Center the complete sofa assembly at origin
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
