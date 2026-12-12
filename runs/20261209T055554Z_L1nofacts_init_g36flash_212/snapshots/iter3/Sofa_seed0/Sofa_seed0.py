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

def build_leg(name, loc, height=0.15, r_top=0.03, r_bot=0.018, tilt=(0.0, 0.0)):
    """
    Creates a tapered leg attached flush at local Z=0 (top of leg)
    extending down to -height.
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
    # Move top of leg to local Z = 0.0
    for v in bm.verts:
        v.co.z -= height / 2.0

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = (tilt[0], tilt[1], 0)

    for p in mesh.polygons:
        p.use_smooth = True

    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.003
    bev.segments = 2

    return obj

def build_box_block(name, loc, size, bevel_radius=0.015):
    """
    Creates a structural box centered horizontally at loc[0], loc[1],
    with its bottom face resting exactly at loc[2].
    """
    dx, dy, dz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= dx
        v.co.y *= dy
        v.co.z = (v.co.z + 0.5) * dz

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc

    for p in mesh.polygons:
        p.use_smooth = True

    if bevel_radius > 0:
        bev = obj.modifiers.new(name="Bevel", type='BEVEL')
        bev.width = bevel_radius
        bev.segments = 3
        bev.limit_method = 'NONE'

    return obj

def build_cushion(name, loc, size, puff_top=0.03, puff_side=0.015, tuft=False, tilt_x=0.0):
    """
    Creates a padded cushion centered horizontally at loc[0], loc[1],
    with a completely flat bottom face AT loc[2] to prevent floating gaps.
    """
    dx, dy, dz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= dx
        v.co.y *= dy
        v.co.z = (v.co.z + 0.5) * dz

    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=5, use_grid_fill=True)

    hx = dx / 2.0
    hy = dy / 2.0

    for v in bm.verts:
        nx = clamp(v.co.x / hx if hx > 0 else 0, -1.0, 1.0)
        ny = clamp(v.co.y / hy if hy > 0 else 0, -1.0, 1.0)
        nz = clamp(v.co.z / dz if dz > 0 else 0, 0.0, 1.0)

        # Bottom face (nz close to 0) remains completely flat at z = 0
        if nz > 0.02:
            shape_factor = math.cos(nx * math.pi / 2.0) * math.cos(ny * math.pi / 2.0)
            v.co.z += puff_top * shape_factor * (nz ** 0.7)

            bulge = math.sin(nz * math.pi) * puff_side
            v.co.x += nx * (1.0 - ny**2) * bulge
            v.co.y += ny * (1.0 - nx**2) * bulge

        # Optional tufting indent line
        if tuft and 0.3 < nz < 0.7 and abs(nx) < 0.85:
            tuft_depth = 0.012 * math.cos(nx * math.pi / 1.7) * math.sin((nz - 0.3) / 0.4 * math.pi)
            v.co.y -= tuft_depth

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    if tilt_x != 0.0:
        obj.rotation_euler = (tilt_x, 0, 0)

    for p in mesh.polygons:
        p.use_smooth = True

    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.015
    bev.segments = 3
    bev.limit_method = 'NONE'

    return obj

def build_pillow(name, loc, size=(0.36, 0.14, 0.36), rot=(0, 0, 0)):
    dx, dy, dz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= dx
        v.co.y *= dy
        v.co.z = (v.co.z + 0.5) * dz

    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=4, use_grid_fill=True)

    hx, hy = dx / 2.0, dy / 2.0
    for v in bm.verts:
        nx = clamp(v.co.x / hx if hx > 0 else 0, -1.0, 1.0)
        nz = clamp(v.co.z / dz if dz > 0 else 0, 0.0, 1.0)

        factor = math.cos(nx * math.pi / 2.0) * math.cos((nz - 0.5) * math.pi)
        v.co.y += math.copysign(0.035 * factor, v.co.y)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot

    for p in mesh.polygons:
        p.use_smooth = True

    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.015
    bev.segments = 2

    return obj

collection = bpy.context.collection
created_objects = []

# Heights reference:
# Ground plane: Z = 0.00
# Leg height: 0.15m (Z = 0.00 to 0.15)
# Base frame height: 0.13m (Z = 0.15 to 0.28)
# Seat cushions / Armrests / Back frames start at Z = 0.28

# 1. Tapered Wooden Legs (Top at Z = 0.15m, flush against base frame bottom)
legs_data = [
    ("Leg_Chaise_FL", (-1.20, -1.00, 0.15), (-0.08, -0.08)),
    ("Leg_Chaise_FR", (-0.30, -1.00, 0.15), (-0.08,  0.08)),
    ("Leg_Chaise_ML", (-1.20, -0.30, 0.15), ( 0.00, -0.08)),
    ("Leg_Rear_L",    (-1.20,  0.40, 0.15), ( 0.08, -0.08)),
    ("Leg_Rear_M",    ( 0.25,  0.40, 0.15), ( 0.08,  0.00)),
    ("Leg_Rear_R",    ( 1.70,  0.40, 0.15), ( 0.08,  0.08)),
    ("Leg_Main_FR",   ( 1.70, -0.30, 0.15), (-0.08,  0.08)),
]

for name, loc, tilt in legs_data:
    leg = build_leg(name, loc, height=0.15, r_top=0.03, r_bot=0.018, tilt=tilt)
    collection.objects.link(leg)
    created_objects.append(leg)

# 2. Base Platform Frame (Z = 0.15m to 0.28m)
chaise_base = build_box_block("Chaise_Base", (-0.75, -0.30, 0.15), (1.10, 1.60, 0.13), bevel_radius=0.015)
collection.objects.link(chaise_base)
created_objects.append(chaise_base)

main_base = build_box_block("Main_Base", (0.80, 0.05, 0.15), (2.00, 0.90, 0.13), bevel_radius=0.015)
collection.objects.link(main_base)
created_objects.append(main_base)

# 3. Solid Padded Armrests (Rest directly on base frame at Z = 0.28m)
left_arm = build_cushion("Left_Armrest", (-1.20, -0.30, 0.28), (0.20, 1.60, 0.34), puff_top=0.015, puff_side=0.01)
collection.objects.link(left_arm)
created_objects.append(left_arm)

right_arm = build_cushion("Right_Armrest", (1.70, 0.05, 0.28), (0.20, 0.90, 0.34), puff_top=0.015, puff_side=0.01)
collection.objects.link(right_arm)
created_objects.append(right_arm)

# 4. Seat Cushions (Rest directly on base frame at Z = 0.28m, height = 0.14m)
chaise_seat = build_cushion("Chaise_Seat", (-0.65, -0.39, 0.28), (0.86, 1.38, 0.14), puff_top=0.025, tuft=True)
collection.objects.link(chaise_seat)
created_objects.append(chaise_seat)

mid_seat = build_cushion("Seat_Mid_Left", (0.10, -0.04, 0.28), (0.56, 0.68, 0.14), puff_top=0.025)
collection.objects.link(mid_seat)
created_objects.append(mid_seat)

right_seat_1 = build_cushion("Seat_Mid_Right", (0.70, -0.04, 0.28), (0.56, 0.68, 0.14), puff_top=0.025)
collection.objects.link(right_seat_1)
created_objects.append(right_seat_1)

right_seat_2 = build_cushion("Seat_Far_Right", (1.30, -0.04, 0.28), (0.56, 0.68, 0.14), puff_top=0.025)
collection.objects.link(right_seat_2)
created_objects.append(right_seat_2)

# 5. Rear Backrest Structural Frame (Rests on base frame at Z = 0.28m)
chaise_rear_frame = build_box_block("Chaise_Rear_Frame", (-0.75, 0.41, 0.28), (0.70, 0.18, 0.48), bevel_radius=0.015)
collection.objects.link(chaise_rear_frame)
created_objects.append(chaise_rear_frame)

main_rear_frame = build_box_block("Main_Rear_Frame", (0.70, 0.41, 0.28), (1.80, 0.18, 0.48), bevel_radius=0.015)
collection.objects.link(main_rear_frame)
created_objects.append(main_rear_frame)

# 6. Padded Backrest Segments of VARYING HEIGHTS (Seated at Z = 0.40m resting flush against seat cushions)
# Segment 1: Chaise Back (Standard height: 0.42m)
back_1 = build_cushion("Back_Chaise", (-0.65, 0.31, 0.40), (0.86, 0.18, 0.42), puff_top=0.02, tilt_x=0.04)
collection.objects.link(back_1)
created_objects.append(back_1)

# Segment 2: Mid-Left Back (TALL height: 0.49m)
back_2 = build_cushion("Back_Mid_Tall", (0.10, 0.31, 0.40), (0.56, 0.18, 0.49), puff_top=0.025, tuft=True, tilt_x=0.04)
collection.objects.link(back_2)
created_objects.append(back_2)

# Segment 3: Mid-Right Back (MEDIUM height: 0.44m)
back_3 = build_cushion("Back_Mid_Med", (0.70, 0.31, 0.40), (0.56, 0.18, 0.44), puff_top=0.02, tilt_x=0.04)
collection.objects.link(back_3)
created_objects.append(back_3)

# Segment 4: Far-Right Back (LOW height: 0.38m)
back_4 = build_cushion("Back_Far_Low", (1.30, 0.31, 0.40), (0.56, 0.18, 0.38), puff_top=0.02, tilt_x=0.04)
collection.objects.link(back_4)
created_objects.append(back_4)

# 7. Accent Throw Pillows
pillow_1 = build_pillow("Pillow_Chaise", (-0.85, -0.20, 0.42), size=(0.36, 0.14, 0.36), rot=(0.35, 0.2, 0.3))
collection.objects.link(pillow_1)
created_objects.append(pillow_1)

pillow_2 = build_pillow("Pillow_Right", (1.40, 0.00, 0.42), size=(0.36, 0.14, 0.36), rot=(-0.35, -0.2, -0.3))
collection.objects.link(pillow_2)
created_objects.append(pillow_2)

pillow_lumbar = build_pillow("Pillow_Lumbar", (0.10, 0.12, 0.42), size=(0.44, 0.12, 0.24), rot=(0.15, 0, 0))
collection.objects.link(pillow_lumbar)
created_objects.append(pillow_lumbar)

# Convert modifier stacks to geometry for clean merging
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

# Center the complete sofa assembly flush at origin (Z=0 at bottom of legs)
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
