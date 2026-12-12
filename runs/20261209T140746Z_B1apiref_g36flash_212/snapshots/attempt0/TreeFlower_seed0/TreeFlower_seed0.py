import math
import random
import bmesh
import bpy
from mathutils import Matrix, Vector

random.seed(42)


def clean_scene():
    if bpy.context.active_object and bpy.context.active_object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)
    bpy.context.scene.cursor.location = (0, 0, 0)


def merge_bmesh(target_bm, src_bm, transform_matrix):
    """Safely merges src_bm transformed by matrix into target_bm."""
    vert_map = {}
    for v in src_bm.verts:
        new_pos = transform_matrix @ v.co
        new_v = target_bm.verts.new(new_pos)
        vert_map[v] = new_v

    for f in src_bm.faces:
        new_verts = [vert_map[v] for v in f.verts]
        try:
            target_bm.faces.new(new_verts)
        except ValueError:
            pass


def create_floret_bmesh(is_bud=False):
    """Creates a detailed single floret mesh with 5 star teeth at the rim."""
    bm = bmesh.new()

    rings = 5
    segments = 10
    height = 0.22 if not is_bud else 0.15

    verts_grid = []
    for r_idx in range(rings):
        v_factor = r_idx / (rings - 1)
        z = v_factor * height

        if v_factor < 0.3:
            rad_base = 0.020 + v_factor * 0.010
        elif v_factor < 0.7:
            rad_base = 0.023 + (v_factor - 0.3) * 0.025
        else:
            rad_base = 0.033 + (v_factor - 0.7) * 0.030

        ring_verts = []
        for s_idx in range(segments):
            angle = (s_idx / segments) * 2.0 * math.pi

            if r_idx == rings - 1 and not is_bud:
                star_mod = 1.25 if (s_idx % 2 == 0) else 0.75
                rad = rad_base * star_mod
                z_star = z + (0.04 if (s_idx % 2 == 0) else 0.0)
            elif r_idx == rings - 1 and is_bud:
                star_mod = 0.85 if (s_idx % 2 == 0) else 0.95
                rad = rad_base * star_mod
                z_star = z - 0.01
            else:
                rad = rad_base
                z_star = z

            x = rad * math.cos(angle)
            y = rad * math.sin(angle)
            v = bm.verts.new((x, y, z_star))
            ring_verts.append(v)
        verts_grid.append(ring_verts)

    center_top = bm.verts.new((0, 0, height * 0.75))

    for r in range(rings - 1):
        for s in range(segments):
            s_next = (s + 1) % segments
            v1 = verts_grid[r][s]
            v2 = verts_grid[r][s_next]
            v3 = verts_grid[r + 1][s_next]
            v4 = verts_grid[r + 1][s]
            bm.faces.new((v1, v2, v3, v4))

    top_ring = verts_grid[-1]
    for s in range(segments):
        s_next = (s + 1) % segments
        bm.faces.new((top_ring[s], top_ring[s_next], center_top))

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    return bm


def build_disk_florets_bmesh(
    count=750, radius=1.38, height=0.48, floret_bm_open=None, floret_bm_bud=None
):
    """Generates central florets arranged in a golden ratio spiral on a dome surface."""
    main_bm = bmesh.new()

    phi_golden = math.pi * (3.0 - math.sqrt(5.0))

    for i in range(1, count + 1):
        t = math.sqrt(i / count)
        r = t * radius
        angle = i * phi_golden

        x = r * math.cos(angle)
        y = r * math.sin(angle)

        z = height * math.pow(max(0.0, 1.0 - t * t), 0.65)

        if 0.01 < t < 0.99:
            dz_dr = (
                -height
                * 0.65
                * math.pow(1.0 - t * t, -0.35)
                * (2.0 * r / (radius * radius))
            )
        else:
            dz_dr = 0.0

        tilt_angle = math.atan(-dz_dr)

        is_bud = t < 0.22
        src_bm = floret_bm_bud if is_bud else floret_bm_open

        scale_val = 0.75 + 0.35 * t
        scale_z = scale_val * random.uniform(0.92, 1.08)
        scale_xy = scale_val * random.uniform(0.95, 1.05)

        axis_tilt = Vector((-math.sin(angle), math.cos(angle), 0))
        R_tilt = Matrix.Rotation(tilt_angle, 4, axis_tilt)
        R_self = Matrix.Rotation(
            random.uniform(0, 2 * math.pi), 4, Vector((0, 0, 1))
        )

        S = Matrix.Diagonal((scale_xy, scale_xy, scale_z)).to_4x4()
        T = Matrix.Translation((x, y, z))

        M = T @ R_tilt @ R_self @ S

        merge_bmesh(main_bm, src_bm, M)

    return main_bm


def create_dome_mesh(radius=1.38, height=0.48, segments=32, rings=16):
    """Creates a underlying smooth dome surface mesh for the central disk."""
    bm = bmesh.new()
    for r_idx in range(rings + 1):
        v_fac = r_idx / rings
        t = v_fac
        r = t * radius
        z = height * math.pow(1.0 - t * t, 0.65) if t < 1.0 else 0.0

        for s_idx in range(segments):
            angle = (s_idx / segments) * 2.0 * math.pi
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            bm.verts.new((x, y, z))

    bm.verts.ensure_lookup_table()
    for r in range(rings):
        for s in range(segments):
            s_next = (s + 1) % segments
            v1 = bm.verts[r * segments + s]
            v2 = bm.verts[r * segments + s_next]
            v3 = bm.verts[(r + 1) * segments + s_next]
            v4 = bm.verts[(r + 1) * segments + s]
            bm.faces.new((v1, v2, v3, v4))

    center_bottom = bm.verts.new((0, 0, -0.1))
    bottom_ring_start = rings * segments
    for s in range(segments):
        s_next = (s + 1) % segments
        v1 = bm.verts[bottom_ring_start + s]
        v2 = bm.verts[bottom_ring_start + s_next]
        bm.faces.new((v2, v1, center_bottom))

    me = bpy.data.meshes.new("DiskDome")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("DiskDome", me)
    return obj


def build_single_petal_mesh(length=3.5, width=0.58, u_steps=20, v_steps=10):
    """Builds a single detailed petal geometry with ribbing, cupping, and arched profile."""
    bm = bmesh.new()

    verts_grid = []
    for u_idx in range(u_steps + 1):
        u = u_idx / u_steps

        if u < 0.15:
            w_factor = 0.2 + (u / 0.15) * 0.7
        elif u < 0.82:
            w_factor = 0.9 + 0.1 * math.sin((u - 0.15) / 0.67 * math.pi)
        else:
            rel_u = (u - 0.82) / 0.18
            w_factor = 0.9 * math.sqrt(max(0.0, 1.0 - rel_u * rel_u))

        curr_w = width * w_factor
        z_arch = -0.35 * math.pow(u, 1.5) + 0.12 * math.sin(u * math.pi)

        row = []
        for v_idx in range(v_steps + 1):
            v = (v_idx / v_steps) * 2.0 - 1.0

            x = v * (curr_w / 2.0)
            y = u * length

            z_cup = -0.06 * (1.0 - v * v) * (1.0 - 0.5 * u)
            z_rib = 0.012 * math.cos(3.0 * math.pi * v) * math.sin(u * math.pi)
            z_edge = 0.02 * math.pow(abs(v), 3) if abs(v) > 0.7 else 0.0

            z = z_arch + z_cup + z_rib + z_edge

            vert = bm.verts.new((x, y, z))
            row.append(vert)
        verts_grid.append(row)

    bm.verts.ensure_lookup_table()

    for u in range(u_steps):
        for v in range(v_steps):
            v1 = verts_grid[u][v]
            v2 = verts_grid[u][v + 1]
            v3 = verts_grid[u + 1][v + 1]
            v4 = verts_grid[u + 1][v]
            bm.faces.new((v1, v2, v3, v4))

    bm.faces.ensure_lookup_table()
    return bm


def build_receptacle_and_bracts():
    """Builds the receptacle bowl underneath the flower and overlapping green bracts."""
    bm = bmesh.new()

    rings = 8
    segments = 32
    r_top = 1.35
    r_bot = 0.30
    z_top = 0.15
    z_bot = -0.60

    dome_verts = []
    for r_idx in range(rings + 1):
        vf = r_idx / rings
        r = r_top * (1.0 - vf) + r_bot * vf
        z = z_top * (1.0 - vf) + z_bot * vf
        z -= 0.1 * math.sin(vf * math.pi)

        ring = []
        for s_idx in range(segments):
            angle = (s_idx / segments) * 2.0 * math.pi
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        dome_verts.append(ring)

    bm.verts.ensure_lookup_table()
    for r in range(rings):
        for s in range(segments):
            sn = (s + 1) % segments
            v1 = dome_verts[r][s]
            v2 = dome_verts[r][sn]
            v3 = dome_verts[r + 1][sn]
            v4 = dome_verts[r + 1][s]
            bm.faces.new((v1, v2, v3, v4))

    bract_bm = bmesh.new()
    b_u_steps = 6
    b_v_steps = 4
    b_verts = []
    for u_idx in range(b_u_steps + 1):
        u = u_idx / b_u_steps
        w = 0.22 * (1.0 - u * u)
        z_curve = 0.05 * math.sin(u * math.pi)

        row = []
        for v_idx in range(b_v_steps + 1):
            v = (v_idx / b_v_steps) * 2.0 - 1.0
            bx = v * (w / 2.0)
            by = u * 0.65
            bz = z_curve - 0.02 * (1.0 - v * v)
            row.append(bract_bm.verts.new((bx, by, bz)))
        b_verts.append(row)

    bract_bm.verts.ensure_lookup_table()
    for u in range(b_u_steps):
        for v in range(b_v_steps):
            bract_bm.faces.new(
                (
                    b_verts[u][v],
                    b_verts[u][v + 1],
                    b_verts[u + 1][v + 1],
                    b_verts[u + 1][v],
                )
            )

    bract_rings = [
        {"count": 24, "radius": 1.25, "z": -0.05, "pitch": 25},
        {"count": 20, "radius": 0.95, "z": -0.25, "pitch": 35},
        {"count": 16, "radius": 0.65, "z": -0.42, "pitch": 45},
    ]

    for ring_info in bract_rings:
        cnt = ring_info["count"]
        rad = ring_info["radius"]
        bz = ring_info["z"]
        pitch = ring_info["pitch"]

        for i in range(cnt):
            ang = (i / cnt) * 2.0 * math.pi + random.uniform(-0.05, 0.05)
            x = rad * math.cos(ang)
            y = rad * math.sin(ang)

            T = Matrix.Translation((x, y, bz))
            R_z = Matrix.Rotation(ang - math.pi / 2, 4, "Z")
            R_x = Matrix.Rotation(math.radians(-pitch), 4, "X")
            M = T @ R_z @ R_x

            merge_bmesh(bm, bract_bm, M)

    bract_bm.free()

    me = bpy.data.meshes.new("Receptacle")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("Receptacle", me)
    return obj


def build_stem():
    """Builds a slightly curved stem extending downward from the flower base."""
    bm = bmesh.new()

    z_start = -0.55
    z_end = -3.50
    steps = 24
    segments = 14
    radius = 0.22

    rings_verts = []
    for i in range(steps + 1):
        t = i / steps
        z = z_start * (1.0 - t) + z_end * t

        cx = 0.15 * math.sin(t * math.pi * 1.2)
        cy = 0.08 * (1.0 - math.cos(t * math.pi))
        r = radius * (1.0 - 0.15 * t)

        ring = []
        for s in range(segments):
            ang = (s / segments) * 2.0 * math.pi
            r_ridge = r * (1.0 + 0.03 * math.cos(6.0 * ang))
            x = cx + r_ridge * math.cos(ang)
            y = cy + r_ridge * math.sin(ang)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        rings_verts.append(ring)

    bm.verts.ensure_lookup_table()
    for r in range(steps):
        for s in range(segments):
            sn = (s + 1) % segments
            v1 = rings_verts[r][s]
            v2 = rings_verts[r][sn]
            v3 = rings_verts[r + 1][sn]
            v4 = rings_verts[r + 1][s]
            bm.faces.new((v1, v2, v3, v4))

    bottom_center = bm.verts.new(
        (rings_verts[-1][0].co.x, rings_verts[-1][0].co.y, z_end)
    )
    for s in range(segments):
        sn = (s + 1) % segments
        bm.faces.new((rings_verts[-1][sn], rings_verts[-1][s], bottom_center))

    me = bpy.data.meshes.new("Stem")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("Stem", me)
    return obj


def generate_flower():
    clean_scene()

    floret_open = create_floret_bmesh(is_bud=False)
    floret_bud = create_floret_bmesh(is_bud=True)

    disk_florets_bm = build_disk_florets_bmesh(
        count=750,
        radius=1.38,
        height=0.48,
        floret_bm_open=floret_open,
        floret_bm_bud=floret_bud,
    )
    floret_open.free()
    floret_bud.free()

    disk_me = bpy.data.meshes.new("CentralDiskFlorets")
    disk_florets_bm.to_mesh(disk_me)
    disk_florets_bm.free()
    disk_obj = bpy.data.objects.new("CentralDiskFlorets", disk_me)
    bpy.context.collection.objects.link(disk_obj)

    dome_obj = create_dome_mesh(radius=1.38, height=0.48)
    bpy.context.collection.objects.link(dome_obj)

    petals_bm = bmesh.new()

    layers = [
        {
            "count": 20,
            "radius": 1.18,
            "z": 0.26,
            "pitch": 18.0,
            "len_range": (1.3, 1.6),
            "wid_range": (0.36, 0.42),
            "offset_angle": 0.0,
        },
        {
            "count": 28,
            "radius": 1.26,
            "z": 0.12,
            "pitch": -5.0,
            "len_range": (3.3, 3.6),
            "wid_range": (0.55, 0.62),
            "offset_angle": 0.0,
        },
        {
            "count": 28,
            "radius": 1.32,
            "z": 0.02,
            "pitch": -14.0,
            "len_range": (3.6, 4.0),
            "wid_range": (0.58, 0.65),
            "offset_angle": math.pi / 28.0,
        },
    ]

    for lay in layers:
        cnt = lay["count"]
        rad = lay["radius"]
        z_base = lay["z"]
        pitch_base = lay["pitch"]
        off_ang = lay["offset_angle"]

        for i in range(cnt):
            ang = (i / cnt) * 2.0 * math.pi + off_ang
            p_len = random.uniform(*lay["len_range"])
            p_wid = random.uniform(*lay["wid_range"])

            single_p_bm = build_single_petal_mesh(length=p_len, width=p_wid)

            yaw_j = random.uniform(-3.0, 3.0)
            pitch_j = pitch_base + random.uniform(-3.0, 3.0)
            roll_j = random.uniform(-4.0, 4.0)

            x = rad * math.cos(ang)
            y = rad * math.sin(ang)

            T = Matrix.Translation((x, y, z_base + random.uniform(-0.01, 0.01)))
            R_z = Matrix.Rotation(ang - math.pi / 2.0 + math.radians(yaw_j), 4, "Z")
            R_x = Matrix.Rotation(math.radians(pitch_j), 4, "X")
            R_y = Matrix.Rotation(math.radians(roll_j), 4, "Y")

            M = T @ R_z @ R_x @ R_y

            merge_bmesh(petals_bm, single_p_bm, M)
            single_p_bm.free()

    petals_me = bpy.data.meshes.new("Petals")
    petals_bm.to_mesh(petals_me)
    petals_bm.free()
    petals_obj = bpy.data.objects.new("Petals", petals_me)
    bpy.context.collection.objects.link(petals_obj)

    mod_sol = petals_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    mod_sol.thickness = 0.028
    mod_sol.offset = 0.0

    receptacle_obj = build_receptacle_and_bracts()
    bpy.context.collection.objects.link(receptacle_obj)

    stem_obj = build_stem()
    bpy.context.collection.objects.link(stem_obj)

    all_objs = [disk_obj, dome_obj, petals_obj, receptacle_obj, stem_obj]

    bpy.ops.object.select_all(action="DESELECT")
    for obj in all_objs:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = disk_obj
    bpy.ops.object.join()

    final_obj = bpy.context.active_object
    final_obj.name = "Flower"

    bpy.ops.object.shade_smooth()

    final_obj.location = (0, 0, 0)
    final_obj.rotation_euler = (0, 0, 0)
    final_obj.scale = (1, 1, 1)


generate_flower()
