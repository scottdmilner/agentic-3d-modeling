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

def build_leg(name, loc, height=0.12, r_top=0.03, r_bot=0.018, tilt_angle=(0.0, 0.0)):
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
    # Move top face to Z=0 so origin is at the top attachment point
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

def build_box_block(name, loc, size, bevel_radius=0.015):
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
        
        if abs(nz) > 0.3:
            v.co.z += math.copysign(puff * sx * sy, nz)
        if abs(nx) > 0.3:
            v.co.x += math.copysign(puff * 0.25 * sy * sz, nx)
        if abs(ny) > 0.3:
            v.co.y += math.copysign(puff * 0.25 * sx * sz, ny)

        if tuft_line and abs(ny) < 0.15:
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

def build_pillow(name, loc, size=(0.34, 0.12, 0.34), rot=(0, 0, 0)):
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

# --- 1. Wooden / Metal Tapered Legs ---
# Legs top plane attached at Z = 0.12, reaching ground at Z = 0.0
legs_data = [
    ((-1.35, -1.25, 0.12), (-0.08, -0.08)),  # Chaise front-left
    ((-0.55, -1.25, 0.12), (0.08, -0.08)),   # Chaise front-right
    ((-1.35, -0.40, 0.12), (-0.08, 0.0)),    # Chaise mid-left
    ((0.40, -0.30, 0.12),  (0.0, -0.08)),   # Main front mid
    ((1.25, -0.30, 0.12),  (0.08, -0.08)),  # Main front right
    ((-1.35, 0.30, 0.12),  (-0.08, 0.08)),  # Rear left
    ((0.00, 0.30, 0.12),   (0.0, 0.08)),    # Rear center
    ((1.25, 0.30, 0.12),   (0.08, 0.08)),   # Rear right
]

for i, (loc, tilt) in enumerate(legs_data):
    leg = build_leg(f"Leg_{i}", loc, height=0.12, r_top=0.028, r_bot=0.016, tilt_angle=tilt)
    collection.objects.link(leg)
    created_objects.append(leg)

# --- 2. Cohesive L-Shaped Base Platform ---
# Z range: [0.12, 0.24] (Height 0.12, Center Z = 0.18)
# Chaise Base: X [-1.35, -0.50], Y [-1.35, 0.40]
chaise_base = build_box_block("Chaise_Base", (-0.925, -0.475, 0.18), (0.85, 1.75, 0.12), bevel_radius=0.012)
collection.objects.link(chaise_base)
created_objects.append(chaise_base)

# Main Base: X [-0.50, 1.35], Y [-0.40, 0.40] -> seamlessly touches Chaise Base at X = -0.50
main_base = build_box_block("Main_Base", (0.425, 0.00, 0.18), (1.85, 0.80, 0.12), bevel_radius=0.012)
collection.objects.link(main_base)
created_objects.append(main_base)

# --- 3. Solid Backrest Frame Structure ---
# Attached directly on top of base platform at Z = 0.24. Z range: [0.24, 0.74] (Height 0.50, Center Z = 0.49)
# Spans along the rear edge Y [0.22, 0.40], X [-1.35, 1.35]
back_frame = build_box_block("Backrest_Frame", (0.00, 0.31, 0.49), (2.70, 0.18, 0.50), bevel_radius=0.015)
collection.objects.link(back_frame)
created_objects.append(back_frame)

# --- 4. Solid Padded Armrests on Each End ---
# Left Armrest attached to Chaise left side: X [-1.50, -1.35], Y [-1.35, 0.40], Z [0.24, 0.58]
left_arm = build_cushion("Left_Armrest", (-1.425, -0.475, 0.41), (0.15, 1.75, 0.34), puff=0.01, bevel_radius=0.02)
collection.objects.link(left_arm)
created_objects.append(left_arm)

# Right Armrest attached to Main base right side: X [1.35, 1.50], Y [-0.40, 0.40], Z [0.24, 0.58]
right_arm = build_cushion("Right_Armrest", (1.425, 0.00, 0.41), (0.15, 0.80, 0.34), puff=0.01, bevel_radius=0.02)
collection.objects.link(right_arm)
created_objects.append(right_arm)

# --- 5. Seat Cushions ---
# Sitting flush on top of base platform at Z = 0.24. Z range: [0.24, 0.38] (Height 0.14, Center Z = 0.31)
chaise_seat = build_cushion("Chaise_Seat", (-0.925, -0.565, 0.31), (0.81, 1.53, 0.14), puff=0.018, bevel_radius=0.02, tuft_line=True)
collection.objects.link(chaise_seat)
created_objects.append(chaise_seat)

# 3 Main seat cushion segments filling X from -0.48 to 1.33
mid_seat_1 = build_cushion("Seat_Cushion_1", (-0.185, -0.09, 0.31), (0.59, 0.58, 0.14), puff=0.018, bevel_radius=0.02)
collection.objects.link(mid_seat_1)
created_objects.append(mid_seat_1)

mid_seat_2 = build_cushion("Seat_Cushion_2", (0.425, -0.09, 0.31), (0.59, 0.58, 0.14), puff=0.018, bevel_radius=0.02)
collection.objects.link(mid_seat_2)
created_objects.append(mid_seat_2)

mid_seat_3 = build_cushion("Seat_Cushion_3", (1.035, -0.09, 0.31), (0.59, 0.58, 0.14), puff=0.018, bevel_radius=0.02)
collection.objects.link(mid_seat_3)
created_objects.append(mid_seat_3)

# --- 6. Padded Backrest Segments of Varying Heights ---
# Resting on seat cushions / base at Z = 0.35 and touching backrest frame (Y = 0.22)
back_1 = build_cushion("Back_Chaise", (-0.925, 0.145, 0.56), (0.81, 0.17, 0.42), puff=0.02, bevel_radius=0.02, rot=(0.04, 0, 0))
collection.objects.link(back_1)
created_objects.append(back_1)

# Tallest backrest segment
back_2 = build_cushion("Back_Middle_Tall", (-0.185, 0.145, 0.62), (0.59, 0.17, 0.54), puff=0.022, bevel_radius=0.02, rot=(0.04, 0, 0), tuft_line=True)
collection.objects.link(back_2)
created_objects.append(back_2)

# Medium height backrest segment
back_3 = build_cushion("Back_Right_Med", (0.425, 0.145, 0.58), (0.59, 0.17, 0.46), puff=0.02, bevel_radius=0.02, rot=(0.04, 0, 0))
collection.objects.link(back_3)
created_objects.append(back_3)

# Lower height backrest segment
back_4 = build_cushion("Back_Right_Low", (1.035, 0.145, 0.54), (0.59, 0.17, 0.38), puff=0.02, bevel_radius=0.02, rot=(0.04, 0, 0))
collection.objects.link(back_4)
created_objects.append(back_4)

# --- 7. Accent Throw Pillows ---
pillow_1 = build_pillow("Pillow_Chaise", (-1.00, -0.60, 0.43), size=(0.34, 0.12, 0.34), rot=(0.15, 0.20, 0.25))
collection.objects.link(pillow_1)
created_objects.append(pillow_1)

pillow_2 = build_pillow("Pillow_Corner", (1.15, -0.05, 0.43), size=(0.34, 0.12, 0.34), rot=(-0.15, -0.20, -0.25))
collection.objects.link(pillow_2)
created_objects.append(pillow_2)

pillow_lumbar = build_pillow("Pillow_Lumbar", (-0.185, 0.00, 0.42), size=(0.40, 0.10, 0.22), rot=(0.08, 0, 0))
collection.objects.link(pillow_lumbar)
created_objects.append(pillow_lumbar)

# Convert modifier stacks to final mesh geometry for all components
for obj in list(created_objects):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target='MESH')
    obj.select_set(False)

# Join all elements into one solid cohesive object
bpy.ops.object.select_all(action='DESELECT')
for obj in created_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = created_objects[0]
bpy.ops.object.join()

final_sofa = bpy.context.view_layer.objects.active
final_sofa.name = "Sectional_Sofa"

# Center entire assembly at origin with bottom resting exactly on floor (Z=0)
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
