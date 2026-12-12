import math
import random
import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

# Clear existing objects in scene
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(confirm=False)


def trunk_radius(z):

    # Base flare
    r_base = 0.38
    if z < 0.8:
        r_base += 0.18 * ((0.8 - z) / 0.8) ** 2

    # Mid-section bulge centered around z = 4.0
    bulge = 0.24 * math.exp(-(((z - 4.0) / 1.1) ** 2))

    # Top neck taper
    top_taper = 0.0
    if z > 6.0:
        top_taper = -0.05 * ((z - 6.0) / 1.5)

    r = r_base + bulge + top_taper

    # Horizontal ridges (ring scars) along the trunk height
    ridge_freq = 2.0 * math.pi / 0.12
    ridge = 0.03 * math.sin(z * ridge_freq)
    fine_ridge = 0.008 * math.sin(z * ridge_freq * 3.1)

    return max(0.1, r + ridge + fine_ridge)


def create_trunk():
    mesh = bpy.data.meshes.new("TrunkMesh")
    obj = bpy.data.objects.new("Trunk", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    z_steps = 160
    r_steps = 32
    max_z = 7.4

    rings_verts = []

    for i in range(z_steps + 1):
        t = i / z_steps
        z = t * max_z
        r = trunk_radius(z)

        ring = []
        for j in range(r_steps):
            angle = (j / r_steps) * 2.0 * math.pi
            r_var = r * (1.0 + 0.015 * math.cos(3 * angle + z * 2.0))
            x = r_var * math.cos(angle)
            y = r_var * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        rings_verts.append(ring)

    # Connect ring quads
    for i in range(z_steps):
        r1 = rings_verts[i]
        r2 = rings_verts[i + 1]
        for j in range(r_steps):
            j_next = (j + 1) % r_steps
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

    # Bottom cap
    bm.faces.new(rings_verts[0])
    # Top cap
    bm.faces.new(reversed(rings_verts[-1]))

    bm.to_mesh(mesh)
    bm.free()

    return obj


def create_stubs():
    mesh = bpy.data.meshes.new("StubsMesh")
    obj = bpy.data.objects.new("Stubs", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    num_stubs = 90
    z_min, z_max = 2.8, 6.2
    golden_angle = 137.507764 * math.pi / 180.0

    for i in range(num_stubs):
        t = i / num_stubs
        z = z_min + t * (z_max - z_min)

        r_trunk = trunk_radius(z)
        angle = i * golden_angle + random.uniform(-0.08, 0.08)

        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        base_pos = Vector((r_trunk * cos_a, r_trunk * sin_a, z))

        # Radial outward direction angled slightly upwards
        out_dir = Vector((cos_a, sin_a, 0.18)).normalized()
        tangent = Vector((-sin_a, cos_a, 0.0)).normalized()
        up_dir = out_dir.cross(tangent).normalized()

        stub_len = random.uniform(0.28, 0.48)
        width_base = random.uniform(0.14, 0.20)
        thickness = random.uniform(0.035, 0.055)

        # Base rectangle verts
        v0 = (
            base_pos
            - tangent * (width_base * 0.5)
            - up_dir * (thickness * 0.5)
        )
        v1 = (
            base_pos
            + tangent * (width_base * 0.5)
            - up_dir * (thickness * 0.5)
        )
        v2 = (
            base_pos
            + tangent * (width_base * 0.4)
            + up_dir * (thickness * 0.5)
        )
        v3 = (
            base_pos
            - tangent * (width_base * 0.4)
            + up_dir * (thickness * 0.5)
        )

        # Split fibrous tips
        tip_center = base_pos + out_dir * stub_len
        t0 = (
            tip_center
            - tangent * (width_base * 0.55)
            + up_dir * random.uniform(-0.02, 0.02)
        )
        t1 = (
            tip_center
            - tangent * (width_base * 0.1)
            - up_dir * random.uniform(0.01, 0.03)
        )
        t2 = (
            tip_center
            + tangent * (width_base * 0.55)
            + up_dir * random.uniform(-0.02, 0.02)
        )

        bv0 = bm.verts.new(v0)
        bv1 = bm.verts.new(v1)
        bv2 = bm.verts.new(v2)
        bv3 = bm.verts.new(v3)

        bt0 = bm.verts.new(t0)
        bt1 = bm.verts.new(t1)
        bt2 = bm.verts.new(t2)

        bm.faces.new([bv0, bv1, bt1, bt0])
        bm.faces.new([bv1, bv2, bt2, bt1])
        bm.faces.new([bv3, bv0, bt0])
        bm.faces.new([bv2, bv3, bt2])

    bm.to_mesh(mesh)
    bm.free()

    return obj


def create_fan_frond_mesh(
    num_segments=24,
    blade_radius=1.75,
    arc_angle_deg=220.0,
    petiole_len=1.9,
    pleat_depth=0.14,
):
    mesh = bpy.data.meshes.new("FanFrondMesh")
    obj = bpy.data.objects.new("FanFrond", mesh)

    bm = bmesh.new()
    arc_rad = math.radians(arc_angle_deg)
    num_cols = num_segments * 2

    # Build Petiole (stalk along +Y)
    petiole_rings = 12
    petiole_verts = []
    for p in range(petiole_rings + 1):
        t = p / petiole_rings
        y = t * petiole_len
        z = 0.18 * math.sin(t * math.pi * 0.5) - 0.06 * (t**2)
        w = 0.065 * (1.0 - 0.45 * t)
        h = 0.035 * (1.0 - 0.35 * t)

        v_l = bm.verts.new((-w, y, z + h))
        v_r = bm.verts.new((w, y, z + h))
        v_rb = bm.verts.new((w * 0.7, y, z - h))
        v_lb = bm.verts.new((-w * 0.7, y, z - h))
        petiole_verts.append([v_l, v_r, v_rb, v_lb])

    for p in range(petiole_rings):
        r1 = petiole_verts[p]
        r2 = petiole_verts[p + 1]
        bm.faces.new([r1[0], r1[1], r2[1], r2[0]])
        bm.faces.new([r1[1], r1[2], r2[2], r2[1]])
        bm.faces.new([r1[2], r1[3], r2[3], r2[2]])
        bm.faces.new([r1[3], r1[0], r2[0], r2[3]])

    # Build Fan Blade Grid starting at petiole end
    hastula_y = petiole_len
    hastula_z = petiole_verts[-1][0].co.z

    r_steps = 7
    grid = []

    for r_i in range(r_steps + 1):
        r_t = r_i / r_steps
        r_curr = 0.08 + r_t * (blade_radius - 0.08)

        row = []
        for c_i in range(num_cols + 1):
            col_t = c_i / num_cols
            angle = -arc_rad * 0.5 + col_t * arc_rad

            # Pleating alternation
            pleat_sign = 1.0 if (c_i % 2 == 0) else -1.0
            pleat_h = pleat_depth * math.sin(r_t * math.pi) * pleat_sign

            # Parabolic leaf arch droop
            droop = -0.40 * (r_t**1.85)

            # Serrated / split tips
            r_mod = r_curr
            if r_i == r_steps:
                if c_i % 2 != 0:
                    r_mod *= 0.80  # inner split
                else:
                    r_mod *= 1.03  # outer tip point

            x = r_mod * math.sin(angle)
            y = hastula_y + r_mod * math.cos(angle)
            z = hastula_z + pleat_h + droop

            v = bm.verts.new((x, y, z))
            row.append(v)
        grid.append(row)

    # Face generation for fan blade
    for r_i in range(r_steps):
        r1 = grid[r_i]
        r2 = grid[r_i + 1]
        for c_i in range(num_cols):
            bm.faces.new([r1[c_i], r1[c_i + 1], r2[c_i + 1], r2[c_i]])

    bm.to_mesh(mesh)
    bm.free()

    return obj


def generate_crown(base_frond_obj, trunk_top_z=7.3):
    frond_objects = []

    layers = [
        # Top upright fronds
        {"count": 7, "pitch": (18, 35), "z_off": 0.12, "scale": (0.85, 0.95)},
        # Upper spreading fronds
        {"count": 9, "pitch": (42, 58), "z_off": 0.02, "scale": (1.0, 1.1)},
        # Mid horizontal fronds
        {"count": 10, "pitch": (68, 84), "z_off": -0.08, "scale": (1.05, 1.18)},
        # Lower drooping fronds
        {"count": 8, "pitch": (96, 118), "z_off": -0.22, "scale": (0.88, 1.0)},
    ]

    for layer in layers:
        n = layer["count"]
        angle_step = 360.0 / n
        start_angle = random.uniform(0, 360)

        for i in range(n):
            azimuth = start_angle + i * angle_step + random.uniform(-10, 10)
            pitch = random.uniform(layer["pitch"][0], layer["pitch"][1])
            roll = random.uniform(-8, 8)
            sc = random.uniform(layer["scale"][0], layer["scale"][1])

            new_obj = base_frond_obj.copy()
            new_obj.data = base_frond_obj.data.copy()
            bpy.context.collection.objects.link(new_obj)

            rot_pitch = Quaternion(
                Vector((1, 0, 0)), math.radians(pitch)
            ).to_matrix()
            rot_roll = Quaternion(
                Vector((0, 1, 0)), math.radians(roll)
            ).to_matrix()
            rot_azimuth = Quaternion(
                Vector((0, 0, 1)), math.radians(azimuth)
            ).to_matrix()

            rot_mat = rot_azimuth @ rot_pitch @ rot_roll
            loc = Vector(
                (
                    random.uniform(-0.04, 0.04),
                    random.uniform(-0.04, 0.04),
                    trunk_top_z + layer["z_off"],
                )
            )

            new_obj.matrix_world = (
                Matrix.Translation(loc)
                @ rot_mat.to_4x4()
                @ Matrix.Scale(sc, 4)
            )
            frond_objects.append(new_obj)

    return frond_objects


def main():
    random.seed(42)

    trunk_obj = create_trunk()
    stubs_obj = create_stubs()
    proto_frond = create_fan_frond_mesh()

    frond_objs = generate_crown(proto_frond, trunk_top_z=7.3)
    bpy.data.objects.remove(proto_frond, do_unlink=True)

    all_objs = [trunk_obj, stubs_obj] + frond_objs

    bpy.ops.object.select_all(action="DESELECT")
    for obj in all_objs:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = trunk_obj
    bpy.ops.object.join()

    final_tree = bpy.context.active_object
    final_tree.name = "PalmTree"

    for poly in final_tree.data.polygons:
        poly.use_smooth = True

    final_tree.location = (0, 0, 0)


main()
