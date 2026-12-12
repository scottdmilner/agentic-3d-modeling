import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing scene objects and mesh data
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for mesh in bpy.data.meshes:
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

def build_cushion(name, loc, size, puff=0.015, bevel_radius=0.02, tuft_line=False, rot=(0.0, 0.0, 0.0)):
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
            v.co.z -= 0.012 * sx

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
        v.co.y += math.copysign(0.025 * factor, ny)
        
    mesh = bpy.data.meshes.new(f"{name}_mesh")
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

# ---------------------------------------------------------
# Exact Spatial Layout Grid (Ground level Z = 0)
# Frame Base: Z from 0.12 to 0.24 (center Z = 0.18, height 0.12)
# Legs: Z from 0.00 to 0.12 (center Z = 0.06, height 0.12)
# Seat Cushions: Z from 0.24 to 0.38 (center Z = 0.31, height 0.14)
# Armrests: X outer ends, Z from 0.12 to 0.58 (center Z = 0.35)
# Back Structure: Y rear edge, Z from 0.24 to 0.72 (center Z = 0.48)
# Back Cushions: Resting on seat/base at Z = 0.36, varying top heights
# ---------------------------------------------------------

# 1. Tapered Wooden/Metal Support Legs
legs_layout = [
    ("Leg_Chaise_FL", (-1.08, -1.10, 0.06), (-0.05, -0.05)),
    ("Leg_Chaise_FR", (-0.28, -1.10, 0.06), (-0.05, 0.05)),
    ("Leg_Chaise_ML", (-1.08, -0.40, 0.06), (0.0, -0.05)),
    ("Leg_Chaise_RL", (-1.08, 0.32, 0.06), (0.05, -0.05)),
    ("Leg_Corner_RR", (-0.28, 0.32, 0.06), (0.05, 0.05)),
    ("Leg_Main_FM",   (0.55, -0.32, 0.06), (-0.05, 0.0)),
    ("Leg_Main_FR",   (1.48, -0.32, 0.06), (-0.05, 0.05)),
    ("Leg_Main_RM",   (0.55, 0.32, 0.06),  (0.05, 0.0)),
    ("Leg_Main_RR",   (1.48, 0.32, 0.06),  (0.05, 0.05)),
]

for name, loc, tilt in legs_layout:
    leg = build_leg(name, loc, height=0.12, r_top=0.025, r_bot=0.015, tilt=tilt)
    collection.objects.link(leg)
    created_objects.append(leg)

# 2. Base Platform Frames (Seated directly on legs)
chaise_base = build_block("Chaise_Base", (-0.60, -0.40, 0.18), (0.80, 1.60, 0.12), bevel_radius=0.015)
collection.objects.link(chaise_base)
created_objects.append(chaise_base)

main_base = build_block("Main_Base", (0.60, 0.00, 0.18), (1.60, 0.80, 0.12), bevel_radius=0.015)
collection.objects.link(main_base)
created_objects.append(main_base)

# 3. Structural Rear Backrest Frame
rear_chaise = build_block("Rear_Chaise_Frame", (-0.60, 0.33, 0.48), (0.80, 0.14, 0.48), bevel_radius=0.015)
collection.objects.link(rear_chaise)
created_objects.append(rear_chaise)

rear_main = build_block("Rear_Main_Frame", (0.60, 0.33, 0.48), (1.60, 0.14, 0.48), bevel_radius=0.015)
collection.objects.link(rear_main)
created_objects.append(rear_main)

# 4. Solid Armrests (Outer left and right ends)
arm_left = build_cushion("Armrest_Left", (-1.08, -0.40, 0.35), (0.16, 1.60, 0.46), puff=0.01, bevel_radius=0.02)
collection.objects.link(arm_left)
created_objects.append(arm_left)

arm_right = build_cushion("Armrest_Right", (1.48, 0.00, 0.35), (0.16, 0.80, 0.46), puff=0.01, bevel_radius=0.02)
collection.objects.link(arm_right)
created_objects.append(arm_right)

# 5. Modular Seat Cushions (Flush atop base platforms at Z = 0.24)
chaise_seat = build_cushion("Chaise_Seat", (-0.60, -0.47, 0.31), (0.80, 1.46, 0.14), puff=0.018, bevel_radius=0.02, tuft_line=True)
collection.objects.link(chaise_seat)
created_objects.append(chaise_seat)

main_seat_1 = build_cushion("Main_Seat_1", (0.0665, -0.07, 0.31), (0.531, 0.66, 0.14), puff=0.018, bevel_radius=0.02)
collection.objects.link(main_seat_1)
created_objects.append(main_seat_1)

main_seat_2 = build_cushion("Main_Seat_2", (0.5995, -0.07, 0.31), (0.531, 0.66, 0.14), puff=0.018, bevel_radius=0.02)
collection.objects.link(main_seat_2)
created_objects.append(main_seat_2)

main_seat_3 = build_cushion("Main_Seat_3", (1.133, -0.07, 0.31), (0.532, 0.66, 0.14), puff=0.018, bevel_radius=0.02)
collection.objects.link(main_seat_3)
created_objects.append(main_seat_3)

# 6. Backrest Cushions of Varying Heights
back_chaise = build_cushion("Back_Chaise", (-0.60, 0.19, 0.58), (0.79, 0.14, 0.44), puff=0.015, bevel_radius=0.02)
collection.objects.link(back_chaise)
created_objects.append(back_chaise)

back_tall = build_cushion("Back_Tall", (0.0665, 0.19, 0.62), (0.529, 0.14, 0.52), puff=0.018, bevel_radius=0.02, tuft_line=True)
collection.objects.link(back_tall)
created_objects.append(back_tall)

back_med = build_cushion("Back_Med", (0.5995, 0.19, 0.59), (0.529, 0.14, 0.46), puff=0.015, bevel_radius=0.02)
collection.objects.link(back_med)
created_objects.append(back_med)

back_low = build_cushion("Back_Low", (1.133, 0.19, 0.56), (0.530, 0.14, 0.40), puff=0.015, bevel_radius=0.02)
collection.objects.link(back_low)
created_objects.append(back_low)

# 7. Soft Decorative Throw Pillows
pillow_1 = build_pillow("Pillow_Chaise", (-0.75, -0.70, 0.44), size=(0.32, 0.12, 0.32), rot=(0.15, 0.25, -0.3))
collection.objects.link(pillow_1)
created_objects.append(pillow_1)

pillow_2 = build_pillow("Pillow_Corner", (-0.35, 0.05, 0.45), size=(0.34, 0.12, 0.34), rot=(0.10, -0.30, 0.4))
collection.objects.link(pillow_2)
created_objects.append(pillow_2)

pillow_3 = build_pillow("Pillow_Right", (1.25, -0.05, 0.44), size=(0.32, 0.12, 0.32), rot=(-0.15, -0.20, 0.2))
collection.objects.link(pillow_3)
created_objects.append(pillow_3)

# ---------------------------------------------------------
# Bake Modifiers and Merge into a Single Cohesive Object
# ---------------------------------------------------------
depsgraph = bpy.context.evaluated_depsgraph_get()
joined_bm = bmesh.new()

for obj in created_objects:
    eval_obj = obj.evaluated_get(depsgraph)
    eval_mesh = bpy.data.meshes.new_from_object(eval_obj)
    
    temp_bm = bmesh.new()
    temp_bm.from_mesh(eval_mesh)
    temp_bm.transform(obj.matrix_world)
    
    temp_bm.to_mesh(eval_mesh)
    joined_bm.from_mesh(eval_mesh)
    
    temp_bm.free()
    bpy.data.meshes.remove(eval_mesh)

for obj in created_objects:
    bpy.data.objects.remove(obj, do_unlink=True)

final_mesh = bpy.data.meshes.new("Sectional_Sofa_Mesh")
joined_bm.to_mesh(final_mesh)
joined_bm.free()

final_sofa = bpy.data.objects.new("Sectional_Sofa", final_mesh)
collection.objects.link(final_sofa)

for p in final_mesh.polygons:
    p.use_smooth = True

# Center complete sofa assembly at origin (base sitting on ground Z=0)
bbox = [final_sofa.matrix_world @ Vector(corner) for corner in final_sofa.bound_box]
min_x = min(v.x for v in bbox)
max_x = max(v.x for v in bbox)
min_y = min(v.y for v in bbox)
max_y = max(v.y for v in bbox)
min_z = min(v.z for v in bbox)

center_x = (min_x + max_x) / 2.0
center_y = (min_y + max_y) / 2.0

for v in final_mesh.vertices:
    v.co.x -= center_x
    v.co.y -= center_y
    v.co.z -= min_z

final_mesh.update()