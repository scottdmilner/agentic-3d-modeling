import math
import bmesh
import bpy
from mathutils import Vector

# Clear existing objects and mesh data
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for mesh in bpy.data.meshes:
    bpy.data.meshes.remove(mesh)

def clamp(val, min_v, max_v):
    return max(min_v, min(val, max_v))

def build_leg(name, loc, height=0.15, r_top=0.03, r_bot=0.018, tilt_angle=(0.0, 0.0)):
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
    # Position top of leg at local z = 0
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

def build_base_frame(name, loc, size, bevel_radius=0.015):
    dx, dy, dz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    for v in bm.verts:
        v.co.x *= dx
        v.co.y *= dy
        v.co.z *= dz

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc

    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = bevel_radius
    bev.segments = 3
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(40)

    for p in mesh.polygons:
        p.use_smooth = True

    return obj

def build_cushion(name, loc, size, puff=0.025, bevel_radius=0.02, rot=(0, 0, 0), tuft_line=False, flat_bottom=True):
    dx, dy, dz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    for v in bm.verts:
        v.co.x *= dx
        v.co.y *= dy
        v.co.z *= dz

    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=5, use_grid_fill=True)

    hx, hy, hz = dx / 2.0, dy / 2.0, dz / 2.0

    for v in bm.verts:
        nx = clamp(v.co.x / hx, -1.0, 1.0) if hx > 0 else 0
        ny = clamp(v.co.y / hy, -1.0, 1.0) if hy > 0 else 0
        nz = clamp(v.co.z / hz, -1.0, 1.0) if hz > 0 else 0

        sx = math.cos(nx * math.pi / 2.0)
        sy = math.cos(ny * math.pi / 2.0)
        sz = math.cos(nz * math.pi / 2.0)

        # Puff upper surface
        if nz > 0:
            v.co.z += puff * sx * sy
        elif not flat_bottom and nz < 0:
            v.co.z -= puff * sx * sy

        # Slight side bulging
        if abs(nx) > 0.2:
            v.co.x += math.copysign(puff * 0.25 * sy * (1.0 - abs(nz)), nx)
        if abs(ny) > 0.2:
            v.co.y += math.copysign(puff * 0.25 * sx * (1.0 - abs(nz)), ny)

        # Tufting line along length center if enabled
        if tuft_line and abs(ny) < 0.15 and nz > 0:
            v.co.z -= 0.015 * sx * (1.0 - abs(ny) / 0.15)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot

    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = bevel_radius
    bev.segments = 3
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(35)

    for p in mesh.polygons:
        p.use_smooth = True

    return obj

def build_pillow(name, loc, size=(0.36, 0.14, 0.36), rot=(0, 0, 0)):
    dx, dy, dz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    for v in bm.verts:
        v.co.x *= dx
        v.co.y *= dy
        v.co.z *= dz

    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=5, use_grid_fill=True)

    hx, hy, hz = dx / 2.0, dy / 2.0, dz / 2.0
    for v in bm.verts:
        nx = clamp(v.co.x / hx, -1.0, 1.0) if hx > 0 else 0
        ny = clamp(v.co.y / hy, -1.0, 1.0) if hy > 0 else 0
        nz = clamp(v.co.z / hz, -1.0, 1.0) if hz > 0 else 0

        factor = math.cos(nx * math.pi / 2.0) * math.cos(nz * math.pi / 2.0)
        v.co.y += math.copysign(0.04 * factor, ny)

        edge_dist = max(abs(nx), abs(nz))
        if edge_dist > 0.8:
            v.co.y *= (1.0 - (edge_dist - 0.8) * 2.0)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot

    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.015
    bev.segments = 3
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(30)

    for p in mesh.polygons:
        p.use_smooth = True

    return obj

collection = bpy.context.collection
created_objects = []

# 1. Tapered Support Legs (top attached directly inside bottom of base platforms)
# Base bottom is at Z = 0.15. Placing leg origin at Z = 0.152 inserts top slightly into base frame.
legs_data = [
    ((-1.35, -1.15, 0.152), (-0.08, -0.08)),  # Chaise front left
    ((-0.55, -1.15, 0.152), (-0.08, 0.08)),   # Chaise front right
    ((-1.35, 0.45, 0.152), (0.08, -0.08)),    # Chaise back left
    ((-0.35, -0.15, 0.152), (-0.08, -0.08)),  # Main front left
    ((1.45, -0.15, 0.152), (-0.08, 0.08)),    # Main front right
    ((0.55, 0.45, 0.152), (0.08, 0.0)),       # Main back middle
    ((1.45, 0.45, 0.152), (0.08, 0.08)),      # Main back right
]

for i, (loc, tilt) in enumerate(legs_data):
    leg = build_leg(f"Leg_{i}", loc, height=0.15, tilt_angle=tilt)
    collection.objects.link(leg)
    created_objects.append(leg)

# 2. Main L-Shaped Base Platforms (Z = 0.15 to 0.33)
chaise_base = build_base_frame("Chaise_Base", (-0.95, -0.35, 0.24), (1.00, 1.80, 0.18), bevel_radius=0.015)
collection.objects.link(chaise_base)
created_objects.append(chaise_base)

main_base = build_base_frame("Main_Base", (0.55, 0.15, 0.24), (2.00, 0.80, 0.18), bevel_radius=0.015)
collection.objects.link(main_base)
created_objects.append(main_base)

# 3. Solid Armrests (sits flush on base platform edges from Z=0.31 to 0.65)
left_arm = build_cushion("Left_Armrest", (-1.35, -0.35, 0.48), (0.20, 1.80, 0.34), puff=0.015, bevel_radius=0.02, flat_bottom=True)
collection.objects.link(left_arm)
created_objects.append(left_arm)

right_arm = build_cushion("Right_Armrest", (1.45, 0.15, 0.48), (0.20, 0.80, 0.34), puff=0.015, bevel_radius=0.02, flat_bottom=True)
collection.objects.link(right_arm)
created_objects.append(right_arm)

# 4. Rear Backrest Support Framing (sits directly on rear of base frame from Z=0.33 to 0.80)
rear_frame_chaise = build_base_frame("Rear_Frame_Chaise", (-0.85, 0.475, 0.565), (0.80, 0.15, 0.47), bevel_radius=0.015)
collection.objects.link(rear_frame_chaise)
created_objects.append(rear_frame_chaise)

rear_frame_main = build_base_frame("Rear_Frame_Main", (0.45, 0.475, 0.565), (1.80, 0.15, 0.47), bevel_radius=0.015)
collection.objects.link(rear_frame_main)
created_objects.append(rear_frame_main)

# 5. Seat Cushions (sits firmly on top of base frames from Z=0.31 to 0.47)
chaise_seat = build_cushion("Chaise_Seat", (-0.85, -0.425, 0.39), (0.76, 1.61, 0.16), puff=0.025, bevel_radius=0.025, tuft_line=True, flat_bottom=True)
collection.objects.link(chaise_seat)
created_objects.append(chaise_seat)

mid_seat = build_cushion("Seat_Left", (-0.15, 0.075, 0.39), (0.58, 0.61, 0.16), puff=0.025, bevel_radius=0.025, flat_bottom=True)
collection.objects.link(mid_seat)
created_objects.append(mid_seat)

right_seat_1 = build_cushion("Seat_Mid", (0.45, 0.075, 0.39), (0.58, 0.61, 0.16), puff=0.025, bevel_radius=0.025, flat_bottom=True)
collection.objects.link(right_seat_1)
created_objects.append(right_seat_1)

right_seat_2 = build_cushion("Seat_Right", (1.05, 0.075, 0.39), (0.58, 0.61, 0.16), puff=0.025, bevel_radius=0.025, flat_bottom=True)
collection.objects.link(right_seat_2)
created_objects.append(right_seat_2)

# 6. Padded Backrest Segments of Varying Heights (leaning against back frame, flush with seat cushions)
back_1 = build_cushion("Back_Chaise", (-0.85, 0.35, 0.66), (0.76, 0.16, 0.44), puff=0.02, bevel_radius=0.025, rot=(0.10, 0, 0), flat_bottom=False)
collection.objects.link(back_1)
created_objects.append(back_1)

back_2 = build_cushion("Back_Tall", (-0.15, 0.35, 0.72), (0.58, 0.16, 0.56), puff=0.025, bevel_radius=0.025, rot=(0.10, 0, 0), tuft_line=True, flat_bottom=False)
collection.objects.link(back_2)
created_objects.append(back_2)

back_3 = build_cushion("Back_Med", (0.45, 0.35, 0.68), (0.58, 0.16, 0.48), puff=0.02, bevel_radius=0.025, rot=(0.10, 0, 0), flat_bottom=False)
collection.objects.link(back_3)
created_objects.append(back_3)

back_4 = build_cushion("Back_Low", (1.05, 0.35, 0.64), (0.58, 0.16, 0.40), puff=0.02, bevel_radius=0.025, rot=(0.10, 0, 0), flat_bottom=False)
collection.objects.link(back_4)
created_objects.append(back_4)

# 7. Accent Throw Pillows (resting on seat cushions)
pillow_1 = build_pillow("Pillow_Chaise", (-1.05, -0.60, 0.50), size=(0.36, 0.14, 0.36), rot=(0.3, 0.2, 0.4))
collection.objects.link(pillow_1)
created_objects.append(pillow_1)

pillow_2 = build_pillow("Pillow_Corner", (1.15, 0.05, 0.50), size=(0.36, 0.14, 0.36), rot=(-0.3, -0.2, -0.4))
collection.objects.link(pillow_2)
created_objects.append(pillow_2)

pillow_lumbar = build_pillow("Pillow_Lumbar", (0.45, 0.18, 0.48), size=(0.42, 0.12, 0.24), rot=(0.1, 0, 0))
collection.objects.link(pillow_lumbar)
created_objects.append(pillow_lumbar)

# Convert all modifier stacks into mesh geometry before combining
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

# Center the complete sofa assembly at origin (X=0, Y=0, Z_min=0)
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
