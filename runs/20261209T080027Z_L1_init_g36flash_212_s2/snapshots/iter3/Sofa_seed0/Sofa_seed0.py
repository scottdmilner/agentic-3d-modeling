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

def build_leg(name, loc, height=0.16, r_top=0.03, r_bot=0.018, tilt_angle=(0.0, 0.0)):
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

def build_cushion(name, loc, size, puff=0.02, bevel_radius=0.02, rot=(0, 0, 0), tuft_line=False):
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
            v.co.x += math.copysign(puff * 0.3 * sy * sz, nx)
        if abs(ny) > 0.4:
            v.co.y += math.copysign(puff * 0.3 * sx * sz, ny)

        if tuft_line and abs(ny) < 0.1:
            v.co.z -= 0.01 * sx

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
            v.co.y += math.copysign(0.03 * factor, ny)
            
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.015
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
# Placed at Z = 0.07 so top of leg (Z ~ 0.15) extends 6 cm into base frame bottom (Z = 0.09)
legs_data = [
    ((-1.35, -1.00, 0.07), (-0.05, -0.05)),
    ((-0.65, -1.00, 0.07), (-0.05, 0.05)),
    ((-1.35, -0.38, 0.07), (0.0, -0.05)),
    ((-1.35, 0.30, 0.07), (0.05, -0.05)),
    ((-0.30, 0.30, 0.07), (0.05, 0.0)),
    ((1.30, 0.30, 0.07), (0.05, 0.05)),
    ((1.30, -0.30, 0.07), (-0.05, 0.05)),
    ((0.30, -0.30, 0.07), (-0.05, 0.0)),
]

for i, (loc, tilt) in enumerate(legs_data):
    leg = build_leg(f"Leg_{i}", loc, height=0.16, r_top=0.03, r_bot=0.018, tilt_angle=tilt)
    collection.objects.link(leg)
    created_objects.append(leg)

# 2. Continuous L-Shaped Frame Base (Z bounds: 0.09 to 0.25)
main_base = build_box_block("Main_Base", (0.35, 0.0, 0.17), (2.10, 0.76, 0.16), bevel_radius=0.02)
collection.objects.link(main_base)
created_objects.append(main_base)

chaise_base = build_box_block("Chaise_Base", (-1.00, -0.38, 0.17), (0.90, 1.52, 0.16), bevel_radius=0.02)
collection.objects.link(chaise_base)
created_objects.append(chaise_base)

# 3. Solid Backrest Frame Support Structure (Z bounds: 0.20 to 0.52, overlaps base Z=0.09..0.25)
rear_frame = build_box_block("Rear_Frame", (-0.025, 0.28, 0.36), (2.85, 0.20, 0.32), bevel_radius=0.02)
collection.objects.link(rear_frame)
created_objects.append(rear_frame)

# 4. Padded Solid Armrests on Each End (Z bounds: 0.17 to 0.51, penetrating base frame)
left_arm = build_cushion("Left_Armrest", (-1.38, -0.38, 0.34), (0.22, 1.54, 0.34), puff=0.015, bevel_radius=0.02)
collection.objects.link(left_arm)
created_objects.append(left_arm)

right_arm = build_cushion("Right_Armrest", (1.33, 0.0, 0.34), (0.22, 0.78, 0.34), puff=0.015, bevel_radius=0.02)
collection.objects.link(right_arm)
created_objects.append(right_arm)

# 5. Seat Cushions (Z center = 0.29, thickness = 0.18, un-subdivided lower bound Z=0.20 penetrates base top Z=0.25)
chaise_seat = build_cushion("Chaise_Seat", (-0.91, -0.45, 0.29), (0.78, 1.36, 0.18), puff=0.02, bevel_radius=0.02, tuft_line=True)
collection.objects.link(chaise_seat)
created_objects.append(chaise_seat)

mid_seat = build_cushion("Mid_Seat", (-0.22, -0.07, 0.29), (0.60, 0.62, 0.18), puff=0.02, bevel_radius=0.02)
collection.objects.link(mid_seat)
created_objects.append(mid_seat)

right_seat_1 = build_cushion("Right_Seat_1", (0.35, -0.07, 0.29), (0.56, 0.62, 0.18), puff=0.02, bevel_radius=0.02)
collection.objects.link(right_seat_1)
created_objects.append(right_seat_1)

right_seat_2 = build_cushion("Right_Seat_2", (0.91, -0.07, 0.29), (0.58, 0.62, 0.18), puff=0.02, bevel_radius=0.02)
collection.objects.link(right_seat_2)
created_objects.append(right_seat_2)

# 6. Padded Backrest Segments of Varying Heights
# Lower bounds reach Z=0.26, penetrating Rear_Frame (0.20..0.52) and Seat Cushions (0.20..0.38)
back_1 = build_cushion("Back_Chaise", (-0.91, 0.24, 0.46), (0.74, 0.22, 0.40), puff=0.018, bevel_radius=0.02, rot=(0.04, 0, 0))
collection.objects.link(back_1)
created_objects.append(back_1)

back_2 = build_cushion("Back_Middle_Tall", (-0.22, 0.24, 0.52), (0.58, 0.22, 0.50), puff=0.02, bevel_radius=0.02, rot=(0.04, 0, 0), tuft_line=True)
collection.objects.link(back_2)
created_objects.append(back_2)

back_3 = build_cushion("Back_Right_Med", (0.35, 0.24, 0.48), (0.54, 0.22, 0.44), puff=0.018, bevel_radius=0.02, rot=(0.04, 0, 0))
collection.objects.link(back_3)
created_objects.append(back_3)

back_4 = build_cushion("Back_Right_Low", (0.91, 0.24, 0.44), (0.56, 0.22, 0.36), puff=0.018, bevel_radius=0.02, rot=(0.04, 0, 0))
collection.objects.link(back_4)
created_objects.append(back_4)

# 7. Accent Throw Pillows (Positioned to sit firmly embedded in seat cushion tops)
pillow_1 = build_pillow("Pillow_Chaise", (-0.91, -0.45, 0.35), size=(0.38, 0.16, 0.38), rot=(0.2, 0.25, 0.3))
collection.objects.link(pillow_1)
created_objects.append(pillow_1)

pillow_2 = build_pillow("Pillow_Corner", (1.00, -0.05, 0.35), size=(0.36, 0.16, 0.36), rot=(-0.2, -0.25, -0.3))
collection.objects.link(pillow_2)
created_objects.append(pillow_2)

pillow_lumbar = build_pillow("Pillow_Lumbar", (-0.22, 0.08, 0.34), size=(0.44, 0.14, 0.24), rot=(0.1, 0, 0))
collection.objects.link(pillow_lumbar)
created_objects.append(pillow_lumbar)

# Convert modifier stack into explicit mesh geometry before joining
for obj in list(created_objects):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target='MESH')
    obj.select_set(False)

# Join all elements into one cohesive 3D sectional sofa object
bpy.ops.object.select_all(action='DESELECT')
for obj in created_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = created_objects[0]
bpy.ops.object.join()

final_sofa = bpy.context.view_layer.objects.active
final_sofa.name = "Sectional_Sofa"

# Center the complete sofa assembly at the origin (base of feet at Z=0)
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
