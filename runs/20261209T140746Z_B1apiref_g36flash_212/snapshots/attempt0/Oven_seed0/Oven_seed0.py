import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_block(bm, center, size, rotation=(0, 0, 0)):
    mat = (
        Matrix.Translation(center)
        @ Euler(rotation).to_matrix().to_4x4()
        @ Matrix.Scale(size.x, 4, (1, 0, 0))
        @ Matrix.Scale(size.y, 4, (0, 1, 0))
        @ Matrix.Scale(size.z, 4, (0, 0, 1))
    )
    return bmesh.ops.create_cube(bm, size=1.0, matrix=mat)

def create_cylinder(bm, center, radius, height, segments=24, rotation=(0, 0, 0)):
    mat = Matrix.Translation(center) @ Euler(rotation).to_matrix().to_4x4()
    return bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=height,
        matrix=mat
    )

def build_7segment_digit(bm, char, offset, rotation=(0, 0, 0), width=0.016, height=0.028, thick=0.0022, depth=0.003):
    segments = {
        '0': ('a', 'b', 'c', 'd', 'e', 'f'),
        '1': ('b', 'c'),
        '2': ('a', 'b', 'd', 'e', 'g'),
        '3': ('a', 'b', 'c', 'd', 'g'),
        '4': ('b', 'c', 'f', 'g'),
        '5': ('a', 'c', 'd', 'f', 'g'),
        '6': ('a', 'c', 'd', 'e', 'f', 'g'),
        '7': ('a', 'b', 'c'),
        '8': ('a', 'b', 'c', 'd', 'e', 'f', 'g'),
        '9': ('a', 'b', 'c', 'd', 'f', 'g'),
    }

    if char not in segments:
        return

    active = segments[char]
    hw = width / 2.0
    hh = height / 2.0
    rot_mat = Euler(rotation).to_matrix().to_4x4()

    def add_bar(local_pos, local_size):
        world_pos = offset + rot_mat @ local_pos
        create_block(bm, world_pos, local_size, rotation)

    v_len = hh - thick / 2.0

    if 'a' in active:
        add_bar(Vector((0, 0, height)), Vector((width, depth, thick)))
    if 'g' in active:
        add_bar(Vector((0, 0, hh)), Vector((width, depth, thick)))
    if 'd' in active:
        add_bar(Vector((0, 0, 0)), Vector((width, depth, thick)))

    if 'f' in active:
        add_bar(Vector((-hw + thick / 2.0, 0, 0.75 * height)), Vector((thick, depth, v_len)))
    if 'b' in active:
        add_bar(Vector((hw - thick / 2.0, 0, 0.75 * height)), Vector((thick, depth, v_len)))
    if 'e' in active:
        add_bar(Vector((-hw + thick / 2.0, 0, 0.25 * height)), Vector((thick, depth, v_len)))
    if 'c' in active:
        add_bar(Vector((hw - thick / 2.0, 0, 0.25 * height)), Vector((thick, depth, v_len)))

def build_colon(bm, offset, rotation=(0, 0, 0), size=0.0025, depth=0.003):
    rot_mat = Euler(rotation).to_matrix().to_4x4()
    p1 = offset + rot_mat @ Vector((0, 0, 0.018))
    p2 = offset + rot_mat @ Vector((0, 0, 0.008))
    create_block(bm, p1, Vector((size, depth, size)), rotation)
    create_block(bm, p2, Vector((size, depth, size)), rotation)

def build_grate(bm, center):
    cx, cy, cz = center.x, center.y, center.z
    gw, gd, gh = 0.32, 0.26, 0.02
    t = 0.016

    create_block(bm, Vector((cx, cy + gd / 2.0 - t / 2.0, cz + gh / 2.0)), Vector((gw, t, gh)))
    create_block(bm, Vector((cx, cy - gd / 2.0 + t / 2.0, cz + gh / 2.0)), Vector((gw, t, gh)))
    create_block(bm, Vector((cx - gw / 2.0 + t / 2.0, cy, cz + gh / 2.0)), Vector((t, gd, gh)))
    create_block(bm, Vector((cx + gw / 2.0 - t / 2.0, cy, cz + gh / 2.0)), Vector((t, gd, gh)))

    for fx in [-gw / 2.0 + t, gw / 2.0 - t]:
        for fy in [-gd / 2.0 + t, gd / 2.0 - t]:
            create_cylinder(bm, Vector((cx + fx, cy + fy, cz - 0.004)), 0.008, 0.008, segments=8)

    prong_w = 0.014
    create_block(bm, Vector((cx - gw / 4.0, cy, cz + gh / 2.0)), Vector((gw / 2.0 - 0.02, prong_w, gh)))
    create_block(bm, Vector((cx + gw / 4.0, cy, cz + gh / 2.0)), Vector((gw / 2.0 - 0.02, prong_w, gh)))
    create_block(bm, Vector((cx, cy + gd / 4.0, cz + gh / 2.0)), Vector((prong_w, gd / 2.0 - 0.02, gh)))
    create_block(bm, Vector((cx, cy - gd / 4.0, cz + gh / 2.0)), Vector((prong_w, gd / 2.0 - 0.02, gh)))

    d_len = 0.11
    create_block(bm, Vector((cx - 0.05, cy + 0.05, cz + gh / 2.0)), Vector((d_len, prong_w, gh)), rotation=(0, 0, math.radians(45)))
    create_block(bm, Vector((cx + 0.05, cy + 0.05, cz + gh / 2.0)), Vector((d_len, prong_w, gh)), rotation=(0, 0, math.radians(-45)))
    create_block(bm, Vector((cx - 0.05, cy - 0.05, cz + gh / 2.0)), Vector((d_len, prong_w, gh)), rotation=(0, 0, math.radians(-45)))
    create_block(bm, Vector((cx + 0.05, cy - 0.05, cz + gh / 2.0)), Vector((d_len, prong_w, gh)), rotation=(0, 0, math.radians(45)))

    create_cylinder(bm, Vector((cx, cy, cz + gh / 2.0)), 0.065, gh, segments=20)

def main():
    clear_scene()

    mesh = bpy.data.meshes.new("GasRangeMesh")
    obj = bpy.data.objects.new("GasRange", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    bm = bmesh.new()

    body_w, body_d, body_h = 0.76, 0.62, 0.84
    body_center = Vector((0, 0, 0.04 + body_h / 2.0))
    create_block(bm, body_center, Vector((body_w, body_d, body_h)))

    side_trim_w = 0.015
    create_block(bm, Vector((-body_w / 2.0 + side_trim_w / 2.0, 0, body_center.z)), Vector((side_trim_w, body_d + 0.01, body_h)))
    create_block(bm, Vector((body_w / 2.0 - side_trim_w / 2.0, 0, body_center.z)), Vector((side_trim_w, body_d + 0.01, body_h)))

    foot_r, foot_h = 0.025, 0.04
    for fx in [-0.34, 0.34]:
        for fy in [-0.26, 0.26]:
            create_cylinder(bm, Vector((fx, fy, foot_h / 2.0)), foot_r, foot_h, segments=12)
            create_cylinder(bm, Vector((fx, fy, foot_h - 0.005)), foot_r * 1.2, 0.01, segments=12)

    drawer_h = 0.18
    drawer_center = Vector((0, body_d / 2.0 + 0.01, 0.04 + drawer_h / 2.0))
    create_block(bm, drawer_center, Vector((body_w - 0.02, 0.025, drawer_h - 0.01)))
    create_block(bm, drawer_center + Vector((0, 0, drawer_h / 2.0 - 0.015)), Vector((0.25, 0.015, 0.015)))

    door_h = 0.54
    door_z = 0.04 + drawer_h + 0.01 + door_h / 2.0
    door_center = Vector((0, body_d / 2.0 + 0.015, door_z))
    create_block(bm, door_center, Vector((body_w - 0.02, 0.035, door_h)))

    glass_center = door_center + Vector((0, 0.008, 0))
    create_block(bm, glass_center, Vector((body_w - 0.16, 0.025, door_h - 0.14)))

    for i in range(10):
        vx = -0.28 + i * 0.062
        create_block(bm, door_center + Vector((vx, 0.012, door_h / 2.0 - 0.02)), Vector((0.045, 0.015, 0.008)))

    handle_y = door_center.y + 0.05
    handle_z = door_center.z + door_h / 2.0 - 0.06
    create_cylinder(bm, Vector((-0.26, door_center.y + 0.025, handle_z)), 0.012, 0.04, segments=12, rotation=(math.radians(90), 0, 0))
    create_cylinder(bm, Vector((0.26, door_center.y + 0.025, handle_z)), 0.012, 0.04, segments=12, rotation=(math.radians(90), 0, 0))

    handle_bar_pos = Vector((0, handle_y, handle_z))
    create_cylinder(bm, handle_bar_pos, 0.014, 0.62, segments=16, rotation=(0, math.radians(90), 0))
    create_cylinder(bm, handle_bar_pos + Vector((-0.31, 0, 0)), 0.016, 0.015, segments=16, rotation=(0, math.radians(90), 0))
    create_cylinder(bm, handle_bar_pos + Vector((0.31, 0, 0)), 0.016, 0.015, segments=16, rotation=(0, math.radians(90), 0))

    top_z = 0.88
    basin_h = 0.03
    create_block(bm, Vector((0, 0, top_z + basin_h / 2.0)), Vector((body_w, body_d, basin_h)))
    create_block(bm, Vector((0, 0, top_z + basin_h + 0.004)), Vector((body_w + 0.01, body_d + 0.01, 0.008)))

    create_block(bm, Vector((0, 0.01, top_z + basin_h)), Vector((body_w - 0.06, body_d - 0.08, 0.015)))

    burner_positions = [
        Vector((-0.20, 0.13, top_z + basin_h)),
        Vector((-0.20, -0.11, top_z + basin_h)),
        Vector((0.20, -0.11, top_z + basin_h)),
        Vector((0.20, 0.13, top_z + basin_h)),
    ]

    for bp in burner_positions:
        create_cylinder(bm, bp + Vector((0, 0, -0.005)), 0.075, 0.008, segments=24)
        create_cylinder(bm, bp + Vector((0, 0, 0.006)), 0.055, 0.015, segments=24)
        create_cylinder(bm, bp + Vector((0, 0, 0.015)), 0.048, 0.008, segments=24)
        create_cylinder(bm, bp + Vector((0, 0, 0.021)), 0.052, 0.005, segments=24)
        create_cylinder(bm, bp + Vector((0.045, 0.02, 0.01)), 0.004, 0.02, segments=8)

        grate_center = Vector((bp.x, bp.y, bp.z + 0.015))
        build_grate(bm, grate_center)

    bs_angle = math.radians(-8)
    bs_h = 0.22
    bs_center = Vector((0, -body_d / 2.0 + 0.04, top_z + basin_h + bs_h / 2.0))

    create_block(bm, bs_center, Vector((body_w, 0.08, bs_h)), rotation=(bs_angle, 0, 0))
    create_block(bm, bs_center + Vector((0, -0.005, bs_h / 2.0)), Vector((body_w + 0.008, 0.088, 0.015)), rotation=(bs_angle, 0, 0))

    rot_mat = Euler((bs_angle, 0, 0)).to_matrix().to_4x4()
    disp_local = Vector((0, 0.041, 0.02))
    disp_world = bs_center + rot_mat @ disp_local

    create_block(bm, disp_world, Vector((0.18, 0.008, 0.06)), rotation=(bs_angle, 0, 0))
    create_block(bm, disp_world + rot_mat @ Vector((0, 0.003, 0)), Vector((0.16, 0.006, 0.045)), rotation=(bs_angle, 0, 0))

    clock_rot = (bs_angle, 0, 0)
    digit_y_offset = 0.007
    build_7segment_digit(bm, '1', disp_world + rot_mat @ Vector((-0.052, digit_y_offset, -0.012)), rotation=clock_rot)
    build_7segment_digit(bm, '2', disp_world + rot_mat @ Vector((-0.026, digit_y_offset, -0.012)), rotation=clock_rot)
    build_colon(bm, disp_world + rot_mat @ Vector((-0.003, digit_y_offset, -0.012)), rotation=clock_rot)
    build_7segment_digit(bm, '0', disp_world + rot_mat @ Vector((0.012, digit_y_offset, -0.012)), rotation=clock_rot)
    build_7segment_digit(bm, '1', disp_world + rot_mat @ Vector((0.038, digit_y_offset, -0.012)), rotation=clock_rot)

    knob_xs = [-0.30, -0.22, -0.14, 0.14, 0.22, 0.30]
    for kx in knob_xs:
        knob_local = Vector((kx, 0.042, 0.02))
        knob_world = bs_center + rot_mat @ knob_local

        create_cylinder(bm, knob_world, 0.028, 0.006, segments=20, rotation=(bs_angle + math.radians(90), 0, 0))
        create_cylinder(bm, knob_world + rot_mat @ Vector((0, 0.012, 0)), 0.022, 0.018, segments=20, rotation=(bs_angle + math.radians(90), 0, 0))
        create_block(bm, knob_world + rot_mat @ Vector((0, 0.018, 0)), Vector((0.006, 0.012, 0.042)), rotation=(bs_angle, 0, 0))
        create_block(bm, knob_world + rot_mat @ Vector((0, 0.022, 0.015)), Vector((0.004, 0.006, 0.01)), rotation=(bs_angle, 0, 0))

    bm.to_mesh(mesh)
    bm.free()

    mesh.update()

    obj.rotation_euler = (math.radians(15), 0, math.radians(35))

if __name__ == "__main__":
    main()
