import math
import random
import bmesh
import bpy
from mathutils import Quaternion, Vector


def clear_scene():
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()


def get_shell_point(theta, phi, r_base=1.0, z_scale=0.65):
    # 5-fold ambulacral lobe modulation for echinoderm symmetry
    r_mod = 1.0 + 0.04 * math.cos(5 * theta)
    cos_p = math.cos(phi)
    sin_p = math.sin(phi)

    x = r_base * r_mod * cos_p * math.cos(theta)
    y = r_base * r_mod * cos_p * math.sin(theta)
    z = r_base * z_scale * sin_p

    pos = Vector((x, y, z))

    # Outward normal for oblate spheroid central test
    norm = Vector(
        (x / (r_mod * r_mod), y / (r_mod * r_mod), z / (z_scale * z_scale))
    ).normalized()

    return pos, norm


def get_fibonacci_points(
    count, r_base=1.0, z_scale=0.65, z_min=-0.82, z_max=0.92
):
    """Distributes spine bases evenly across the spherical/oblate shell."""
    points = []
    golden_ratio = (1.0 + math.sqrt(5.0)) / 2.0
    golden_angle = 2.0 * math.pi * (1.0 - 1.0 / golden_ratio)

    for i in range(count):
        t = i / float(count - 1) if count > 1 else 0.5
        z_norm = 1.0 - 2.0 * t  # from +1 (top pole) to -1 (bottom pole)
        # Scale to active z range to leave room for peristome
        z_clamped = z_min + (z_max - z_min) * (0.5 * (z_norm + 1.0))

        phi = math.asin(max(-0.999, min(0.999, z_clamped)))
        theta = i * golden_angle

        pos, norm = get_shell_point(theta, phi, r_base, z_scale)
        points.append((pos, norm, theta, phi))

    return points


def build_shell_bmesh(r_base=1.0, z_scale=0.65, seg_u=64, seg_v=36):
    bm = bmesh.new()
    grid_verts = []

    for iv in range(seg_v + 1):
        v_frac = iv / seg_v
        phi = -math.pi * 0.48 + math.pi * 0.96 * v_frac

        row = []
        for iu in range(seg_u):
            u_frac = iu / seg_u
            theta = 2 * math.pi * u_frac

            pos, _ = get_shell_point(theta, phi, r_base, z_scale)

            # Micro-tubercle surface detail on shell
            bump = 0.008 * (
                math.sin(20 * phi) * math.cos(10 * theta)
                + math.cos(15 * theta)
            )
            pos += pos.normalized() * max(0.0, bump)

            v = bm.verts.new(pos)
            row.append(v)
        grid_verts.append(row)

    for iv in range(seg_v):
        for iu in range(seg_u):
            iu_next = (iu + 1) % seg_u
            v1 = grid_verts[iv][iu]
            v2 = grid_verts[iv][iu_next]
            v3 = grid_verts[iv + 1][iu_next]
            v4 = grid_verts[iv + 1][iu]

            f = bm.faces.new((v1, v2, v3, v4))
            f.smooth = True

    return bm


def add_tubercle(bm, pos, normal, radius=0.045, height=0.022):
    up = Vector((0, 0, 1))
    rot_quat = up.rotation_difference(normal)

    rings, seg = 3, 8
    grid = []
    for r in range(rings):
        t = r / (rings - 1)
        rad = radius * (1.0 - 0.35 * t)
        z = height * math.sin(t * math.pi * 0.5)

        ring = []
        for i in range(seg):
            angle = 2 * math.pi * i / seg
            p_local = Vector((rad * math.cos(angle), rad * math.sin(angle), z))
            p_world = pos + rot_quat @ p_local
            v = bm.verts.new(p_world)
            ring.append(v)
        grid.append(ring)

    for r in range(rings - 1):
        for i in range(seg):
            i_next = (i + 1) % seg
            f = bm.faces.new(
                (
                    grid[r][i],
                    grid[r][i_next],
                    grid[r + 1][i_next],
                    grid[r + 1][i],
                )
            )
            f.smooth = True


def add_spine(
    bm,
    base_pos,
    direction,
    length,
    base_rad,
    tip_rad=0.002,
    ribs=8,
    is_secondary=False,
):
    up = Vector((0, 0, 1))
    dir_norm = direction.normalized()
    rot_quat = up.rotation_difference(dir_norm)

    num_rings = 7 if not is_secondary else 4
    rings_verts = []

    for r in range(num_rings):
        t = r / (num_rings - 1)

        if t < 0.08:
            # Swollen base collar
            r_factor = 1.0 + 0.35 * math.sin(t / 0.08 * math.pi)
        else:
            t_shaft = (t - 0.08) / 0.92
            r_factor = (1.0 - t_shaft**0.85) * (
                1.0 - tip_rad / base_rad
            ) + (tip_rad / base_rad)

        cur_rad = base_rad * r_factor
        local_z = t * length

        ring = []
        for i in range(ribs):
            angle = 2 * math.pi * i / ribs
            rib_mod = 1.0 + (
                0.04 * math.cos(ribs * angle) if not is_secondary else 0.0
            )

            x = cur_rad * rib_mod * math.cos(angle)
            y = cur_rad * rib_mod * math.sin(angle)
            z = local_z

            p_world = base_pos + rot_quat @ Vector((x, y, z))
            v = bm.verts.new(p_world)
            ring.append(v)
        rings_verts.append(ring)

    for r in range(num_rings - 1):
        for i in range(ribs):
            i_next = (i + 1) % ribs
            f = bm.faces.new(
                (
                    rings_verts[r][i],
                    rings_verts[r][i_next],
                    rings_verts[r + 1][i_next],
                    rings_verts[r + 1][i],
                )
            )
            f.smooth = True

    # Sharp tip vertex
    tip_world = base_pos + rot_quat @ Vector((0, 0, length))
    tip_vert = bm.verts.new(tip_world)
    last_ring = rings_verts[-1]
    for i in range(ribs):
        i_next = (i + 1) % ribs
        f = bm.faces.new((last_ring[i], last_ring[i_next], tip_vert))
        f.smooth = True


def add_aristotles_lantern(bm, center_z=-0.62, r_center=0.18):
    """Adds the 5-jawed Aristotle's lantern structure at the underside."""
    for i in range(5):
        angle = 2 * math.pi * i / 5
        angle_next = 2 * math.pi * (i + 0.4) / 5

        p1 = Vector(
            (r_center * math.cos(angle), r_center * math.sin(angle), center_z)
        )
        p2 = Vector(
            (
                r_center * math.cos(angle_next),
                r_center * math.sin(angle_next),
                center_z,
            )
        )
        tip = Vector(
            (
                0.04 * math.cos(angle + 0.2),
                0.04 * math.sin(angle + 0.2),
                center_z - 0.08,
            )
        )
        top = Vector((0.5 * p1.x, 0.5 * p1.y, center_z + 0.05))

        v1, v2, vt, vtop = (
            bm.verts.new(p1),
            bm.verts.new(p2),
            bm.verts.new(tip),
            bm.verts.new(top),
        )
        for tri in [(v1, v2, vt), (v1, vt, vtop), (v2, vtop, vt)]:
            f = bm.faces.new(tri)
            f.smooth = True


def add_apical_system(bm, center_z=0.64, r_center=0.14):
    """Adds the apical periproct ring detail at the top pole."""
    seg = 10
    ring_verts = []
    for i in range(seg):
        angle = 2 * math.pi * i / seg
        p = Vector(
            (r_center * math.cos(angle), r_center * math.sin(angle), center_z)
        )
        ring_verts.append(bm.verts.new(p))

    center_v = bm.verts.new(Vector((0, 0, center_z - 0.02)))
    for i in range(seg):
        i_next = (i + 1) % seg
        f = bm.faces.new((ring_verts[i], ring_verts[i_next], center_v))
        f.smooth = True


def generate_sea_urchin():
    clear_scene()
    random.seed(42)

    r_base = 1.0
    z_scale = 0.65

    # 1. Base central body shell (test)
    bm = build_shell_bmesh(r_base=r_base, z_scale=z_scale, seg_u=64, seg_v=36)

    # 2. Primary long sharp spines radiating omnidirectionally
    num_primary = 360
    primary_pts = get_fibonacci_points(
        num_primary, r_base, z_scale, z_min=-0.80, z_max=0.92
    )

    for pos, norm, theta, phi in primary_pts:
        # Subtle organic jitter, keeping orientation pointing strictly outwards
        jitter_axis = Vector(
            (
                random.uniform(-1, 1),
                random.uniform(-1, 1),
                random.uniform(-1, 1),
            )
        ).normalized()
        tilt_angle = math.radians(random.uniform(0.5, 3.5))
        rot_tilt = Quaternion(jitter_axis, tilt_angle)
        dir_vec = rot_tilt @ norm

        lat_factor = 0.75 + 0.35 * math.cos(phi)
        length = random.uniform(2.1, 2.7) * lat_factor
        base_rad = random.uniform(0.040, 0.052)

        # Base mounting boss
        add_tubercle(bm, pos, norm, radius=base_rad * 1.25, height=0.022)

        # Primary spine
        add_spine(
            bm,
            pos,
            dir_vec,
            length,
            base_rad,
            tip_rad=0.002,
            ribs=8,
            is_secondary=False,
        )

    # 3. Secondary dense shorter spines fill gaps evenly
    num_secondary = 480
    secondary_pts = get_fibonacci_points(
        num_secondary, r_base, z_scale, z_min=-0.84, z_max=0.94
    )

    for pos, norm, theta, phi in secondary_pts:
        pos_sec = pos + norm * 0.005

        jitter_axis = Vector(
            (
                random.uniform(-1, 1),
                random.uniform(-1, 1),
                random.uniform(-1, 1),
            )
        ).normalized()
        tilt_angle = math.radians(random.uniform(1.0, 6.0))
        rot_tilt = Quaternion(jitter_axis, tilt_angle)
        dir_vec = rot_tilt @ norm

        lat_factor = 0.75 + 0.35 * math.cos(phi)
        length = random.uniform(0.5, 1.1) * lat_factor
        base_rad = random.uniform(0.020, 0.032)

        add_spine(
            bm,
            pos_sec,
            dir_vec,
            length,
            base_rad,
            tip_rad=0.0015,
            ribs=6,
            is_secondary=True,
        )

    # 4. Anatomic pole details
    add_aristotles_lantern(bm, center_z=-z_scale * 0.95)
    add_apical_system(bm, center_z=z_scale * 0.98)

    # Build final combined Object
    mesh = bpy.data.meshes.new("SeaUrchinMesh")
    bm.to_mesh(mesh)
    bm.free()

    urchin_obj = bpy.data.objects.new("SeaUrchin", mesh)
    bpy.context.collection.objects.link(urchin_obj)

    urchin_obj.location = (0, 0, 0)
    bpy.context.view_layer.objects.active = urchin_obj
    urchin_obj.select_set(True)


generate_sea_urchin()
