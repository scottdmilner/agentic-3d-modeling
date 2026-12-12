import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing objects and mesh data
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for mesh in bpy.data.meshes:
    bpy.data.meshes.remove(mesh)

def create_block(name, size, loc, bevel=0.02):
    """Creates a clean box block centered at loc."""
    bm = bmesh.new()
    sx, sy, sz = size
    bmesh.ops.create_cube(bm, size=1.0)
    
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
        
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    
    if bevel > 0:
        bev = obj.modifiers.new(name="Bevel", type='BEVEL')
        bev.width = bevel
        bev.segments = 3
        bev.limit_method = 'NONE'
        
    for p in mesh.polygons:
        p.use_smooth = True
        
    return obj

def create_cushion(name, size, loc, puffiness=0.03, bevel=0.025, rot=(0, 0, 0)):
    """Creates a plush cushion with soft crowned surface."""
    bm = bmesh.new()
    sx, sy, sz = size
    
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=5, use_grid_fill=True)
    
    for v in bm.verts:
        nx = v.co.x * 2.0  # -1 to 1
        ny = v.co.y * 2.0
        nz = v.co.z * 2.0
        
        # Smooth crowning curve
        px = math.cos(nx * math.pi * 0.5)
        py = math.cos(ny * math.pi * 0.5)
        pz = math.cos(nz * math.pi * 0.5)
        
        puff_z = puffiness * px * py
        puff_x = puffiness * 0.25 * py * pz
        puff_y = puffiness * 0.25 * px * pz
        
        if nz > 0:
            v.co.z += puff_z
        else:
            v.co.z -= puff_z * 0.4
            
        v.co.x += math.copysign(puff_x, nx) if abs(nx) > 0.1 else 0
        v.co.y += math.copysign(puff_y, ny) if abs(ny) > 0.1 else 0

    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = bevel
    bev.segments = 2
    
    subd = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subd.levels = 1
    
    for p in mesh.polygons:
        p.use_smooth = True
        
    return obj

def create_leg(name, loc, height=0.12, r_top=0.025, r_bot=0.015):
    """Creates a tapered support leg with top at loc."""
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
    
    for p in mesh.polygons:
        p.use_smooth = True
        
    return obj

collection = bpy.context.collection
created_objects = []

# --- Structure Dimensions & Layout ---
# Legs: height 0.12, Z top at 0.12
# Base: thickness 0.14, Z from 0.12 to 0.26 (center Z = 0.19)
# Armrests: Z from 0.26 to 0.64 (center Z = 0.45)
# Seat Cushions: Z from 0.25 to 0.41 (center Z = 0.33)
# Back Support Structure: Z from 0.26 to 0.64 (center Z = 0.45)

# 1. Tapered Wooden Feet
leg_positions = [
    (-1.15, -1.05, 0.12),
    (-0.45, -1.05, 0.12),
    (-1.15, -0.35, 0.12),
    (1.45, -0.35, 0.12),
    (1.45, 0.35, 0.12),
    (-1.15, 0.35, 0.12),
    (0.15, 0.35, 0.12),
]

for i, pos in enumerate(leg_positions):
    leg = create_leg(f"Leg_{i}", pos, height=0.12)
    collection.objects.link(leg)
    created_objects.append(leg)

# 2. Main L-Shaped Frame Base
chaise_base = create_block("Chaise_Base", (0.90, 1.60, 0.14), (-0.80, -0.35, 0.19), bevel=0.02)
collection.objects.link(chaise_base)
created_objects.append(chaise_base)

main_base = create_block("Main_Base", (1.90, 0.90, 0.14), (0.60, 0.00, 0.19), bevel=0.02)
collection.objects.link(main_base)
created_objects.append(main_base)

# 3. Outer Armrests
left_arm = create_cushion("Left_Armrest", (0.16, 1.60, 0.38), (-1.17, -0.35, 0.45), puffiness=0.015, bevel=0.025)
collection.objects.link(left_arm)
created_objects.append(left_arm)

right_arm = create_cushion("Right_Armrest", (0.16, 0.90, 0.38), (1.47, 0.00, 0.45), puffiness=0.015, bevel=0.025)
collection.objects.link(right_arm)
created_objects.append(right_arm)

# 4. Rear Structural Frame
back_frame = create_block("Back_Frame", (2.56, 0.15, 0.38), (0.15, 0.375, 0.45), bevel=0.02)
collection.objects.link(back_frame)
created_objects.append(back_frame)

# 5. Seat Cushions (Including Chaise Extension)
chaise_seat = create_cushion("Chaise_Seat", (0.74, 1.45, 0.16), (-0.72, -0.425, 0.33), puffiness=0.035, bevel=0.025)
collection.objects.link(chaise_seat)
created_objects.append(chaise_seat)

mid_seat = create_cushion("Mid_Seat", (0.87, 0.75, 0.16), (0.085, -0.075, 0.33), puffiness=0.035, bevel=0.025)
collection.objects.link(mid_seat)
created_objects.append(mid_seat)

right_seat = create_cushion("Right_Seat", (0.87, 0.75, 0.16), (0.955, -0.075, 0.33), puffiness=0.035, bevel=0.025)
collection.objects.link(right_seat)
created_objects.append(right_seat)

# 6. Backrest Segments of Varying Heights
back_chaise = create_cushion("Back_Chaise", (0.72, 0.18, 0.42), (-0.71, 0.21, 0.59), puffiness=0.03, bevel=0.025, rot=(0.05, 0, 0))
collection.objects.link(back_chaise)
created_objects.append(back_chaise)

back_mid_tall = create_cushion("Back_Mid_Tall", (0.87, 0.18, 0.52), (0.085, 0.21, 0.64), puffiness=0.035, bevel=0.025, rot=(0.04, 0, 0))
collection.objects.link(back_mid_tall)
created_objects.append(back_mid_tall)

back_right_low = create_cushion("Back_Right_Low", (0.87, 0.18, 0.36), (0.955, 0.21, 0.56), puffiness=0.03, bevel=0.025, rot=(0.05, 0, 0))
collection.objects.link(back_right_low)
created_objects.append(back_right_low)

# 7. Accent Throw Pillows
pillow_1 = create_cushion("Pillow_Chaise", (0.35, 0.12, 0.35), (-0.85, -0.60, 0.47), puffiness=0.04, bevel=0.02, rot=(0.2, 0.2, 0.3))
collection.objects.link(pillow_1)
created_objects.append(pillow_1)

pillow_2 = create_cushion("Pillow_Corner", (0.35, 0.12, 0.35), (1.20, -0.05, 0.47), puffiness=0.04, bevel=0.02, rot=(-0.15, -0.2, -0.3))
collection.objects.link(pillow_2)
created_objects.append(pillow_2)

# Convert all modifier stacks into geometry before combining
for obj in list(created_objects):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target='MESH')
    obj.select_set(False)

# Join all elements into one cohesive 3D mesh
bpy.ops.object.select_all(action='DESELECT')
for obj in created_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = created_objects[0]
bpy.ops.object.join()

final_sofa = bpy.context.view_layer.objects.active
final_sofa.name = "Sectional_Sofa"

# Center completed assembly perfectly at the origin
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