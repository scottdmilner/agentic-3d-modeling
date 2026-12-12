import math
import random
import bmesh
import bpy
from mathutils import Matrix, Vector


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)


def create_trunk():
    bm = bmesh.new()
    n_rings = 140
    n_seg = 32
    height = 7.5

    ring_verts = []
    for i in range(n_rings + 1):
        t = i / n_rings
        z = t * height

        # Vertical profile logic: flared base, narrow lower trunk, mid-bulge, upper taper
        if z < 0.8:
            r_base = 0.45 - 0.13 * (z / 0.8)
        elif z < 3.5:
            r_base = 0.32 + 0.03 * ((z - 0.8) / 2.7)
        elif z < 5.8:
            b_t = (z - 3.5) / 2.3
            r_base = 0.35 + 0.16 * math.sin(b_t * math.pi)
        elif z < 7.2:
            r_base = 0.35 - 0.10 * ((z - 5.8) / 1.4)
        else:
            r_base = 0.25 + 0.03 * ((z - 7.2) / 0.3)

        # Horizontal rings / ridges
        ridge = 0.022 * math.sin(z * 48.0)
        if 3.3 <= z <= 6.0:
            ridge += 0.015 * math.sin(z * 30.0)

        r = r_base + ridge

        current_ring = []
        for j in range(n_seg):
            angle = (2 * math.pi * j) / n_seg
            r_var = r + 0.005 * math.sin(angle * 5 + z * 10)
            x = r_var * math.cos(angle)
            y = r_var * math.sin(angle)
            v = bm.verts.new((x, y, z))
            current_ring.append(v)
        ring_verts.append(current_ring)

    for i in range(n_rings):
        r1 = ring_verts[i]
        r2 = ring_verts[i + 1]
        for j in range(n_seg):
            j_next = (j + 1) % n_seg
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

    bm.faces.new(reversed(ring_verts[0]))

    bm.normal_update()
    mesh = bpy.data.meshes.new("TrunkMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Trunk", mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def create_fibrous_stubs():
    bm = bmesh.new()

    num_stubs = 110
    z_min, z_max = 3.3, 6.0
    golden_angle = 137.5 * math.pi / 180.0

    for k in range(num_stubs):
        t = k / num_stubs
        z = z_min + t * (z_max - z_min)
        angle = k * golden_angle

        b_t = (z - 3.5) / 2.3
        if 3.5 <= z <= 5.8:
            r_trunk = 0.35 + 0.16 * math.sin(max(0.0, min(1.0, b_t)) * math.pi)
        else:
            r_trunk = 0.35

        pos = Vector((
            r_trunk * math.cos(angle),
            r_trunk * math.sin(angle),
            z,
        ))

        normal = Vector((math.cos(angle), math.sin(angle), 0.15)).normalized()
        tangent = Vector((-math.sin(angle), math.cos(angle), 0.0))
        up = normal.cross(tangent).normalized()

        scale_len = 0.22 + 0.08 * math.sin(k * 1.7)
        scale_width = 0.14 + 0.04 * math.cos(k * 2.3)
        scale_thick = 0.035

        # Base vertices attached near trunk face
        v0 = pos - tangent * (scale_width * 0.5) - up * (scale_thick * 0.5)
        v1 = pos + tangent * (scale_width * 0.5) - up * (scale_thick * 0.5)
        v2 = pos + tangent * (scale_width * 0.4) + up * (scale_thick * 0.5)
        v3 = pos - tangent * (scale_width * 0.4) + up * (scale_thick * 0.5)

        # Outward projecting triangular tips (fibrous stub boots)
        tip_pos = (
            pos
            + normal * scale_len
            + up * (scale_len * 0.35)
            + tangent * (0.02 * math.sin(k))
        )
        tip_pos2 = (
            pos
            + normal * (scale_len * 0.85)
            + up * (scale_len * 0.45)
            + tangent * 0.03
        )

        bv0 = bm.verts.new(v0)
        bv1 = bm.verts.new(v1)
        bv2 = bm.verts.new(v2)
        bv3 = bm.verts.new(v3)
        b_tip = bm.verts.new(tip_pos)
        b_tip2 = bm.verts.new(tip_pos2)

        bm.faces.new([bv0, bv1, bv2, bv3])
        bm.faces.new([bv0, bv1, b_tip])
        bm.faces.new([bv1, bv2, b_tip2])
        bm.faces.new([bv2, bv3, b_tip2, b_tip])
        bm.faces.new([bv3, bv0, b_tip])
        bm.faces.new([bv1, b_tip2, b_tip])

    bm.normal_update()
    mesh = bpy.data.meshes.new("StubsMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("FibrousStubs", mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def create_crown_collar(z_top=7.45):
    bm = bmesh.new()
    n_rings = 20
    n_seg = 24
    height = 0.6
    z_base = z_top - height

    ring_verts = []
    for i in range(n_rings + 1):
        t = i / n_rings
        z = z_base + t * height
        r = 0.26 + 0.08 * (t**1.5)

        ring = []
        for j in range(n_seg):
            angle = (2 * math.pi * j) / n_seg
            disp = 0.015 * math.sin(angle * 12 + z * 20)
            x = (r + disp) * math.cos(angle)
            y = (r + disp) * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        ring_verts.append(ring)

    for i in range(n_rings):
        r1 = ring_verts[i]
        r2 = ring_verts[i + 1]
        for j in range(n_seg):
            j_next = (j + 1) % n_seg
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

    bm.normal_update()
    mesh = bpy.data.meshes.new("CrownCollarMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("CrownCollar", mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def create_fan_frond_mesh(name="MasterFrond"):
    bm = bmesh.new()

    petiole_len = 1.8
    petiole_segs = 16
    blade_radius = 1.5
    num_rays = 28
    fan_angle = math.radians(150.0)
    ray_rings = 10

    # Petiole stem geometry
    petiole_verts_rings = []
    for s in range(petiole_segs + 1):
        t = s / petiole_segs
        y = t * petiole_len
        z = -0.15 * (t**2)

        width = 0.06 * (1.0 - 0.4 * t)
        thick = 0.03 * (1.0 - 0.3 * t)

        cs_pts = [
            Vector((-width, 0, thick)),
            Vector((-width * 0.8, 0, -thick)),
            Vector((0, 0, -thick * 1.2)),
            Vector((width * 0.8, 0, -thick)),
            Vector((width, 0, thick)),
        ]

        ring_v = []
        for pt in cs_pts:
            v = bm.verts.new((pt.x, y, z + pt.z))
            ring_v.append(v)
        petiole_verts_rings.append(ring_v)

        # Petiole margin teeth
        if 0 < s < petiole_segs and s % 2 == 0:
            t_left = bm.verts.new((-width * 1.4, y + 0.02, z + thick * 0.8))
            bm.faces.new([ring_v[0], t_left, petiole_verts_rings[s - 1][0]])
            t_right = bm.verts.new((width * 1.4, y + 0.02, z + thick * 0.8))
            bm.faces.new([petiole_verts_rings[s - 1][4], t_right, ring_v[4]])

    for s in range(petiole_segs):
        r1 = petiole_verts_rings[s]
        r2 = petiole_verts_rings[s + 1]
        for k in range(4):
            bm.faces.new([r1[k], r1[k + 1], r2[k + 1], r2[k]])

    hastula_center = Vector((0, petiole_len, -0.15))

    split_ring_idx = 4
    ray_grids = []

    angle_start = -fan_angle / 2.0
    angle_step = fan_angle / (num_rays - 1)

    # Fan Leaf Blade Rays with Accordion Pleating & Split Tips
    for i in range(num_rays):
        ray_angle = angle_start + i * angle_step
        cone_tilt = math.radians(10.0) * math.cos(ray_angle)

        dir_x = math.sin(ray_angle) * math.cos(cone_tilt)
        dir_y = math.cos(ray_angle) * math.cos(cone_tilt)
        dir_z = math.sin(cone_tilt)

        ray_dir = Vector((dir_x, dir_y, dir_z)).normalized()
        ray_perp = Vector((-dir_y, dir_x, 0.0)).normalized()

        pleat_sign = 1.0 if (i % 2 == 0) else -1.0
        ring_verts_ray = []

        for r_idx in range(ray_rings + 1):
            fr = r_idx / ray_rings
            dist = 0.08 + fr * blade_radius

            droop = 0.0
            if fr > 0.3:
                droop = -0.45 * ((fr - 0.3) / 0.7) ** 2.2

            pleat_amp = 0.06 * fr * (1.1 - 0.3 * fr)
            pleat_z = pleat_sign * pleat_amp

            base_pos = hastula_center + ray_dir * dist + Vector((0, 0, droop))

            arc_len = dist * angle_step
            half_w = arc_len * 0.48

            if r_idx >= split_ring_idx:
                gap_factor = 1.0 - 0.45 * (
                    (r_idx - split_ring_idx) / (ray_rings - split_ring_idx)
                )
                if r_idx == ray_rings:
                    half_w = 0.002
                else:
                    half_w *= gap_factor

            p_center = base_pos + Vector((0, 0, pleat_z))
            p_left = (
                base_pos
                - ray_perp * half_w
                + Vector((0, 0, pleat_z * 0.5))
            )
            p_right = (
                base_pos
                + ray_perp * half_w
                + Vector((0, 0, pleat_z * 0.5))
            )

            v_left = bm.verts.new(p_left)
            v_center = bm.verts.new(p_center)
            v_right = bm.verts.new(p_right)

            ring_verts_ray.append((v_left, v_center, v_right))

        ray_grids.append(ring_verts_ray)

    # Faces along ray strips
    for i in range(num_rays):
        grid = ray_grids[i]
        for r_idx in range(ray_rings):
            l1, c1, r1 = grid[r_idx]
            l2, c2, r2 = grid[r_idx + 1]
            bm.faces.new([l1, c1, c2, l2])
            bm.faces.new([c1, r1, r2, c2])

    # Connect adjacent rays before the split point
    for i in range(num_rays - 1):
        grid_curr = ray_grids[i]
        grid_next = ray_grids[i + 1]

        for r_idx in range(split_ring_idx):
            r1 = grid_curr[r_idx][2]
            r2 = grid_curr[r_idx + 1][2]
            l1 = grid_next[r_idx][0]
            l2 = grid_next[r_idx + 1][0]

            bm.faces.new([r1, l1, l2, r2])

    hastula_v = bm.verts.new(hastula_center)
    for i in range(num_rays):
        l0, c0, r0 = ray_grids[i][0]
        bm.faces.new([hastula_v, l0, c0])
        bm.faces.new([hastula_v, c0, r0])

    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    return obj


def build_palm_crown(base_frond_obj, crown_center_z=7.45):
    crown_objects = []

    # Tiers of fronds spreading in 3D dome
    tiers = [
        (6, 20, 38, 0.20, 0.85, 10),
        (8, 45, 62, 0.10, 1.00, 12),
        (9, 70, 90, 0.00, 1.05, 15),
        (8, 98, 118, -0.10, 0.95, 18),
        (6, 125, 142, -0.22, 0.88, 20),
    ]

    golden_angle = 137.5 * math.pi / 180.0
    global_rot = 0.0

    for tier_idx, (num_f, p_min, p_max, z_off, sc, twist_max) in enumerate(
        tiers
    ):
        for f in range(num_f):
            new_f = base_frond_obj.copy()
            new_f.data = base_frond_obj.data.copy()
            new_f.name = f"Frond_{tier_idx}_{f}"
            bpy.context.collection.objects.link(new_f)

            yaw = (
                global_rot
                + (f * 2 * math.pi / num_f)
                + (0.15 * math.sin(f * 3.1))
            )
            pitch_deg = p_min + (p_max - p_min) * (
                (f + 0.5) / num_f
            ) + random.uniform(-4, 4)
            pitch = math.radians(pitch_deg)
            roll = math.radians(random.uniform(-twist_max, twist_max))

            rot_z = Matrix.Rotation(yaw, 4, "Z")
            rot_x = Matrix.Rotation(pitch, 4, "X")
            rot_y = Matrix.Rotation(roll, 4, "Y")

            rot_mat = rot_z @ rot_x @ rot_y
            scale_mat = Matrix.Scale(sc, 4)

            r_offset = 0.08 * math.sin(pitch)
            loc = Vector((
                r_offset * math.cos(yaw),
                r_offset * math.sin(yaw),
                crown_center_z + z_off + random.uniform(-0.03, 0.03),
            ))
            trans_mat = Matrix.Translation(loc)

            new_f.matrix_world = trans_mat @ rot_mat @ scale_mat
            crown_objects.append(new_f)

        global_rot += golden_angle * 0.7

    return crown_objects


def main():
    random.seed(42)
    clear_scene()

    trunk = create_trunk()
    stubs = create_fibrous_stubs()
    collar = create_crown_collar(z_top=7.45)

    master_frond = create_fan_frond_mesh("MasterFrond")
    bpy.context.collection.objects.link(master_frond)

    crown = build_palm_crown(master_frond, crown_center_z=7.45)

    bpy.data.objects.remove(master_frond, do_unlink=True)

    # Join all generated meshes into one coherent 3D object
    bpy.ops.object.select_all(action="DESELECT")
    mesh_objs = [
        o for o in bpy.context.collection.objects if o.type == "MESH"
    ]
    for o in mesh_objs:
        o.select_set(True)

    bpy.context.view_layer.objects.active = trunk
    bpy.ops.object.join()

    final_palm = bpy.context.view_layer.objects.active
    final_palm.name = "PalmTree"

    bpy.ops.object.shade_smooth()


main()
