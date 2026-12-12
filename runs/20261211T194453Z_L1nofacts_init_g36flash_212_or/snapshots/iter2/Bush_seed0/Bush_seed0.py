import math
import random
import bpy
from mathutils import Vector, Quaternion

# Clear default scene objects
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for block in list(bpy.data.meshes):
    bpy.data.meshes.remove(block)
for block in list(bpy.data.curves):
    bpy.data.curves.remove(block)
for block in list(bpy.data.materials):
    bpy.data.materials.remove(block)

random.seed(42)

branches = []

def get_orthogonal(v):
    v_norm = v.normalized()
    if abs(v_norm.z) < 0.85:
        axis = Vector((0, 0, 1))
    else:
        axis = Vector((1, 0, 0))
    return v_norm.cross(axis).normalized()

def generate_branch(start_pos, direction, length, r_start, r_end, depth, max_depth):
    direction = direction.normalized()
    num_seg_pts = 4

    pts = []
    radii = []

    curr_pos = start_pos.copy()
    curr_dir = direction.copy()

    for i in range(num_seg_pts):
        t = i / (num_seg_pts - 1)
        r = r_start + (r_end - r_start) * t

        if i == 0:
            pts.append(curr_pos.copy())
            radii.append(r)
        else:
            step_len = length / (num_seg_pts - 1)

            ortho1 = get_orthogonal(curr_dir)
            ortho2 = curr_dir.cross(ortho1).normalized()

            noise_scale = 0.18 * step_len
            jitter = (
                ortho1 * random.uniform(-1, 1) + 
                ortho2 * random.uniform(-1, 1)
            ) * noise_scale

            if depth > 2:
                jitter += Vector((0, 0, 0.14 * step_len))
            else:
                jitter += Vector((curr_dir.x * 0.06, curr_dir.y * 0.06, -0.015 * step_len))

            curr_dir = (curr_dir + jitter).normalized()
            curr_pos += curr_dir * step_len
            pts.append(curr_pos.copy())
            radii.append(r)

    branches.append((pts, radii))

    if depth >= max_depth:
        if random.random() < 0.45:
            tip_dir = (
                curr_dir + Vector((
                    random.uniform(-0.5, 0.5),
                    random.uniform(-0.5, 0.5),
                    random.uniform(0.1, 0.6)
                ))
            ).normalized()
            tip_end = curr_pos + tip_dir * (length * 0.45)
            branches.append(([curr_pos.copy(), tip_end], [r_end, r_end * 0.35]))
        return

    if depth < 2:
        num_children = random.choices([2, 3], weights=[0.55, 0.45])[0]
    else:
        num_children = random.choices([2, 3], weights=[0.8, 0.2])[0]

    base_tilt = math.radians(random.uniform(24, 38))
    spin_start = random.uniform(0, 2 * math.pi)

    dome_center = Vector((0, 0, 0.65))
    dist_from_center = (curr_pos - dome_center).length

    for c in range(num_children):
        spin_angle = spin_start + (2 * math.pi * c / num_children) + random.uniform(-0.3, 0.3)
        tilt_angle = base_tilt * random.uniform(0.85, 1.15)

        ortho = get_orthogonal(curr_dir)
        q_tilt = Quaternion(ortho, tilt_angle)
        tilted = q_tilt @ curr_dir
        q_spin = Quaternion(curr_dir, spin_angle)
        child_dir = (q_spin @ tilted).normalized()

        if curr_pos.z > 0.85 and child_dir.z > 0.6:
            child_dir.z *= 0.4
            child_dir.normalize()

        child_len = length * random.uniform(0.70, 0.83)
        child_r_start = r_end * random.uniform(0.85, 0.95)
        child_r_end = child_r_start * random.uniform(0.55, 0.70)

        if dist_from_center > 1.15:
            child_len *= 0.65

        generate_branch(
            start_pos=curr_pos,
            direction=child_dir,
            length=child_len,
            r_start=child_r_start,
            r_end=child_r_end,
            depth=depth + 1,
            max_depth=max_depth
        )

    if depth in [1, 2, 3] and random.random() < 0.35:
        stub_dir = (
            curr_dir + Vector((
                random.uniform(-0.8, 0.8),
                random.uniform(-0.8, 0.8),
                random.uniform(-0.3, 0.3)
            ))
        ).normalized()
        stub_len = length * random.uniform(0.18, 0.32)
        branches.append((
            [curr_pos.copy(), curr_pos + stub_dir * stub_len],
            [r_end * 0.75, r_end * 0.2]
        ))

num_trunks = 16
for i in range(num_trunks):
    angle = (2 * math.pi * i / num_trunks) + random.uniform(-0.12, 0.12)
    dist = random.uniform(0.02, 0.14)
    start_x = math.cos(angle) * dist
    start_y = math.sin(angle) * dist
    start_pos = Vector((start_x, start_y, 0.0))

    tilt = math.radians(random.uniform(16, 52))
    dir_x = math.cos(angle) * math.sin(tilt)
    dir_y = math.sin(angle) * math.sin(tilt)
    dir_z = math.cos(tilt)
    direction = Vector((dir_x, dir_y, dir_z)).normalized()

    trunk_length = random.uniform(0.40, 0.48)
    r_start = random.uniform(0.035, 0.048)
    r_end = r_start * random.uniform(0.65, 0.75)

    root_start = start_pos - Vector((0, 0, 0.06))
    branches.append(([root_start, start_pos], [r_start * 1.25, r_start]))

    generate_branch(
        start_pos=start_pos,
        direction=direction,
        length=trunk_length,
        r_start=r_start,
        r_end=r_end,
        depth=0,
        max_depth=5
    )

curve_data = bpy.data.curves.new(name="BareBushCurve", type='CURVE')
curve_data.dimensions = '3D'
curve_data.fill_mode = 'FULL'
curve_data.bevel_depth = 1.0
curve_data.bevel_resolution = 2
curve_data.use_fill_caps = True

for pts, radii in branches:
    spline = curve_data.splines.new(type='POLY')
    spline.points.add(len(pts) - 1)
    for idx, (pt, r) in enumerate(zip(pts, radii)):
        spline.points[idx].co = (pt.x, pt.y, pt.z, 1.0)
        spline.points[idx].radius = r

temp_bush_obj = bpy.data.objects.new("TempBush", curve_data)
bpy.context.collection.objects.link(temp_bush_obj)

depsgraph = bpy.context.evaluated_depsgraph_get()
temp_eval = temp_bush_obj.evaluated_get(depsgraph)
mesh_data = bpy.data.meshes.new_from_object(temp_eval)

final_bush = bpy.data.objects.new("BareDeciduousBush", mesh_data)
bpy.context.collection.objects.link(final_bush)

bpy.context.collection.objects.unlink(temp_bush_obj)
bpy.data.objects.remove(temp_bush_obj)

for poly in final_bush.data.polygons:
    poly.use_smooth = True

final_bush.location = (0, 0, 0)
bpy.context.view_layer.objects.active = final_bush
final_bush.select_set(True)
