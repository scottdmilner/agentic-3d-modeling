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

def build_leg(name, loc, height=0.10, r_top=0.03, r_bot=0.018, tilt_angle=(0.0, 0.0)):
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

def build_box_block(name, loc, size, bevel_radius=0.015):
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

def build_cushion(name, loc, size, puff=0.015, bevel_radius=0.02, rot=(0, 0, 0), tuft_line=False):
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
        
        if abs(nz) > 0.2:
            v.co.z += math.copysign(puff * sx * sy, nz)
        if abs(nx) > 0.2:
            v.co.x += math.copysign(puff * 0.3 * sy * sz, nx)
        if abs(ny) > 0.2:
            v.co.y += math.copysign(puff * 0.3 * sx * sz, ny)

        if tuft_line and abs(ny) < 0.08:
            v.co.z -= 0.008 * sx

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
        if abs(ny) > 0.2:
            v.co.y += math.copysign(0.03 * factor, ny)
            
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

# 1. Tapered Wooden Support Legs (Z: 0.00 to 0.10)
legs_data = [
    ((-1.32, -0.92, 0.05), (-0.04, -0.04)),
    ((-0.58, -0.92, 0.05), (-0.04, 0.04)),
    ((-1.32, 0.52, 0.05), (0.04, -0.04)),
    ((-0.58, -0.22, 0.05), (0.04, 0.04)),
    ((0.39, 0.52, 0.05), (0.04, 0.0)),
    ((1.22, 0.52, 0.05), (0.04, 0.04)),
    ((1.22, -0.22, 0.05), (-0.04, 0.04)),
    ((0.39, -0.22, 0.05), (-0.04, 0.0)),
]

for i, (loc, tilt) in enumerate(legs_data):
    leg = build_leg(f"Leg_{i}", loc, height=0.10, tilt_angle=tilt)
    collection.objects.link(leg)
    created_objects.append(leg)

# 2. Contiguous Solid L-Shaped Base Platform (Z: 0.10 to 0.24)
# Chaise base section (left end extension)
chaise_base = build_box_block("Chaise_Base", (-0.95, -0.20, 0.17), (0.90, 1.60, 0.14), bevel_radius=0.015)
collection.objects.link(chaise_base)
created_objects.append(chaise_base)

# Main seating base section (flush attached against chaise base at X = -0.50)
main_base = build_box_block("Main_Base", (0.40, 0.15, 0.17), (1.80, 0.90, 0.14), bevel_radius=0.015)
collection.objects.link(main_base)
created_objects.append(main_base)

# 3. Solid Padded Armrests (Caps the outer ends flush with the base frame)
# Left Armrest capping outer chaise side (X: -1.55 to -1.40, Z: 0.10 to 0.55)
left_arm = build_cushion("Left_Armrest", (-1.475, -0.20, 0.325), (0.15, 1.60, 0.45), puff=0.01, bevel_radius=0.02)
collection.objects.link(left_arm)
created_objects.append(left_arm)

# Right Armrest capping outer main side (X: 1.30 to 1.45, Z: 0.10 to 0.55)
right_arm = build_cushion("Right_Armrest", (1.375, 0.15, 0.325), (0.15, 0.90, 0.45), puff=0.01, bevel_radius=0.02)
collection.objects.link(right_arm)
created_objects.append(right_arm)

# 4. Rear Backrest Support Frame (Rests on top of base along rear edge, Z: 0.24 to 0.70)
rear_frame = build_box_block("Rear_Frame_Support", (-0.05, 0.53, 0.47), (2.70, 0.14, 0.46), bevel_radius=0.015)
collection.objects.link(rear_frame)
created_objects.append(rear_frame)

# 5. Seat Cushions (Rests directly on top of base structure, Z: 0.24 to 0.38)
chaise_seat = build_cushion("Chaise_Seat", (-0.95, -0.27, 0.31), (0.88, 1.42, 0.14), puff=0.015, bevel_radius=0.025, tuft_line=True)
collection.objects.link(chaise_seat)
created_objects.append(chaise_seat)

mid_seat = build_cushion("Mid_Seat", (-0.20, 0.08, 0.31), (0.58, 0.72, 0.14), puff=0.015, bevel_radius=0.025)
collection.objects.link(mid_seat)
created_objects.append(mid_seat)

right_seat_1 = build_cushion("Right_Seat_1", (0.39, 0.08, 0.31), (0.58, 0.72, 0.14), puff=0.015, bevel_radius=0.025)
collection.objects.link(right_seat_1)
created_objects.append(right_seat_1)

right_seat_2 = build_cushion("Right_Seat_2", (0.98, 0.08, 0.31), (0.58, 0.72, 0.14), puff=0.015, bevel_radius=0.025)
collection.objects.link(right_seat_2)
created_objects.append(right_seat_2)

# 6. Padded Backrest Segments of Varying Heights (Rests on seat cushions against rear frame)
back_chaise = build_cushion("Back_Chaise", (-0.95, 0.51, 0.58), (0.88, 0.16, 0.42), puff=0.015, bevel_radius=0.025, rot=(0.04, 0, 0))
collection.objects.link(back_chaise)
created_objects.append(back_chaise)

back_tall = build_cushion("Back_Middle_Tall", (-0.20, 0.51, 0.63), (0.58, 0.16, 0.52), puff=0.015, bevel_radius=0.025, rot=(0.04, 0, 0), tuft_line=True)
collection.objects.link(back_tall)
created_objects.append(back_tall)

back_med = build_cushion("Back_Right_Med", (0.39, 0.51, 0.60), (0.58, 0.16, 0.46), puff=0.015, bevel_radius=0.025, rot=(0.04, 0, 0))
collection.objects.link(back_med)
created_objects.append(back_med)

back_low = build_cushion("Back_Right_Low", (0.98, 0.51, 0.56), (0.58, 0.16, 0.38), puff=0.015, bevel_radius=0.025, rot=(0.04, 0, 0))
collection.objects.link(back_low)
created_objects.append(back_low)

# 7. Accent Throw Pillows (Positioned naturally against backrest and armrests)
pillow_chaise = build_pillow("Pillow_Chaise", (-0.95, -0.20, 0.44), size=(0.34, 0.14, 0.34), rot=(0.15, 0.2, 0.25))
collection.objects.link(pillow_chaise)
created_objects.append(pillow_chaise)

pillow_corner = build_pillow("Pillow_Corner", (0.95, 0.15, 0.44), size=(0.34, 0.14, 0.34), rot=(-0.15, -0.2, -0.25))
collection.objects.link(pillow_corner)
created_objects.append(pillow_corner)

pillow_lumbar = build_pillow("Pillow_Lumbar", (-0.20, 0.25, 0.44), size=(0.42, 0.12, 0.22), rot=(0.08, 0, 0))
collection.objects.link(pillow_lumbar)
created_objects.append(pillow_lumbar)

# Convert modifier stacks to explicit mesh geometry before joining
for obj in list(created_objects):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.convert(target='MESH')

# Join all elements into one cohesive 3D sectional sofa object
bpy.ops.object.select_all(action='DESELECT')
for obj in created_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = created_objects[0]
bpy.ops.object.join()

final_sofa = bpy.context.view_layer.objects.active
final_sofa.name = "Sectional_Sofa"

# Center the complete sofa assembly at the origin (base resting on ground Z=0)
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
