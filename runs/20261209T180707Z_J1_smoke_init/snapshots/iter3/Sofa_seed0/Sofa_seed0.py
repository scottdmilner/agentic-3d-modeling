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

def build_leg(name, loc, height=0.15, r_top=0.025, r_bot=0.015, tilt_angle=(0.0, 0.0)):
    """
    Creates a tapered modern leg with top at local Z=0.0 and bottom at Z=-height.
    """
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

def build_cushion(name, loc, size, puff=0.025, bevel_radius=0.02, rot=(0, 0, 0), tuft_line=False):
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
        
        v.co.z += math.copysign(puff * sx * sy, v.co.z)
        v.co.x += math.copysign(puff * 0.3 * sy * sz, v.co.x)
        v.co.y += math.copysign(puff * 0.3 * sx * sz, v.co.y)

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

def build_pillow(name, loc, size=(0.36, 0.12, 0.36), rot=(0, 0, 0)):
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

def finalize_object(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.convert(target='MESH')

collection = bpy.context.collection
created_objects = []

# 1. Base Support Legs (Tops attach seamlessly to under-frame at Z = 0.15)
legs_data = [
    ((-1.38, -0.83, 0.15), (-0.06, -0.06)),
    ((-0.48, -0.83, 0.15), (-0.06, 0.06)),
    ((-1.38, -0.20, 0.15), (0.0, -0.06)),
    ((-0.48, -0.38, 0.15), (-0.06, 0.0)),
    ((0.44, -0.38, 0.15), (-0.06, 0.0)),
    ((1.38, -0.38, 0.15), (-0.06, 0.06)),
    ((-1.38, 0.38, 0.15), (0.06, -0.06)),
    ((0.0, 0.38, 0.15), (0.06, 0.0)),
    ((1.38, 0.38, 0.15), (0.06, 0.06)),
]

for i, (loc, tilt) in enumerate(legs_data):
    leg = build_leg(f"Leg_{i}", loc, height=0.15, r_top=0.025, r_bot=0.015, tilt_angle=tilt)
    collection.objects.link(leg)
    created_objects.append(leg)

# 2. Contiguous Base Frame Platform (Z = 0.15 to Z = 0.30)
# Chaise Lounge Base Section
chaise_base = build_box_block("Chaise_Base", (-0.90, -0.225, 0.225), (0.90, 1.35, 0.15), bevel_radius=0.015)
collection.objects.link(chaise_base)
created_objects.append(chaise_base)

# Main Seating Base Section (meets chaise base seamlessly)
main_base = build_box_block("Main_Base", (0.45, 0.0, 0.225), (1.80, 0.90, 0.15), bevel_radius=0.015)
collection.objects.link(main_base)
created_objects.append(main_base)

# 3. Rear Structural Back Frame (Rests on base top Z = 0.30 to Z = 0.80)
back_frame = build_box_block("Back_Frame", (0.0, 0.375, 0.55), (2.70, 0.15, 0.50), bevel_radius=0.015)
collection.objects.link(back_frame)
created_objects.append(back_frame)

# 4. Solid Padded Armrests on Each End (Resting directly on base frame Z = 0.30 to Z = 0.65)
left_arm = build_cushion("Left_Armrest", (-1.425, -0.225, 0.475), (0.15, 1.35, 0.35), puff=0.015, bevel_radius=0.02)
collection.objects.link(left_arm)
created_objects.append(left_arm)

right_arm = build_cushion("Right_Armrest", (1.425, 0.0, 0.475), (0.15, 0.90, 0.35), puff=0.015, bevel_radius=0.02)
collection.objects.link(right_arm)
created_objects.append(right_arm)

# 5. Modular Seat Cushions (Resting flush on base top Z = 0.30 to Z = 0.46)
chaise_seat = build_cushion("Chaise_Seat", (-0.90, -0.365, 0.38), (0.86, 1.01, 0.16), puff=0.02, bevel_radius=0.02, tuft_line=True)
collection.objects.link(chaise_seat)
created_objects.append(chaise_seat)

seat_1 = build_cushion("Seat_Corner", (-0.16, -0.155, 0.38), (0.57, 0.57, 0.16), puff=0.02, bevel_radius=0.02)
collection.objects.link(seat_1)
created_objects.append(seat_1)

seat_2 = build_cushion("Seat_Middle", (0.44, -0.155, 0.38), (0.57, 0.57, 0.16), puff=0.02, bevel_radius=0.02)
collection.objects.link(seat_2)
created_objects.append(seat_2)

seat_3 = build_cushion("Seat_Right", (1.04, -0.155, 0.38), (0.57, 0.57, 0.16), puff=0.02, bevel_radius=0.02)
collection.objects.link(seat_3)
created_objects.append(seat_3)

# 6. Padded Backrest Segments of Varying Heights (Rest against back frame & cushion tops)
back_1 = build_cushion("Back_Chaise", (-0.90, 0.21, 0.63), (0.86, 0.16, 0.40), puff=0.02, bevel_radius=0.02, rot=(0.08, 0, 0))
collection.objects.link(back_1)
created_objects.append(back_1)

back_2 = build_cushion("Back_Corner_Tall", (-0.16, 0.21, 0.68), (0.57, 0.16, 0.50), puff=0.02, bevel_radius=0.02, rot=(0.08, 0, 0), tuft_line=True)
collection.objects.link(back_2)
created_objects.append(back_2)

back_3 = build_cushion("Back_Middle_Med", (0.44, 0.21, 0.65), (0.57, 0.16, 0.44), puff=0.02, bevel_radius=0.02, rot=(0.08, 0, 0))
collection.objects.link(back_3)
created_objects.append(back_3)

back_4 = build_cushion("Back_Right_Low", (1.04, 0.21, 0.61), (0.57, 0.16, 0.36), puff=0.02, bevel_radius=0.02, rot=(0.08, 0, 0))
collection.objects.link(back_4)
created_objects.append(back_4)

# 7. Decorative Accent Throw Pillows
pillow_1 = build_pillow("Pillow_Chaise", (-0.90, -0.50, 0.50), size=(0.35, 0.12, 0.35), rot=(0.3, 0.2, 0.1))
collection.objects.link(pillow_1)
created_objects.append(pillow_1)

pillow_2 = build_pillow("Pillow_Corner", (-0.25, 0.05, 0.52), size=(0.36, 0.12, 0.36), rot=(0.15, -0.25, -0.2))
collection.objects.link(pillow_2)
created_objects.append(pillow_2)

pillow_3 = build_pillow("Pillow_Lumbar", (1.04, 0.02, 0.48), size=(0.42, 0.10, 0.22), rot=(0.1, 0, 0))
collection.objects.link(pillow_3)
created_objects.append(pillow_3)

# Finalize modifier stacks reliably into mesh data
for obj in list(created_objects):
    finalize_object(obj)

# Join all elements into one single cohesive sectional sofa assembly
bpy.ops.object.select_all(action='DESELECT')
for obj in created_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = created_objects[0]
bpy.ops.object.join()

final_sofa = bpy.context.view_layer.objects.active
final_sofa.name = "Sectional_Sofa"

# Center the complete sofa assembly at origin (min_z resting precisely at Z=0.0)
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
