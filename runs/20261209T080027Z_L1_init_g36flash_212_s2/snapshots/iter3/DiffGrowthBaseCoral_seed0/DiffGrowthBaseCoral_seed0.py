import math
import random
import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)


def create_coral_structure():
    clear_scene()

    mesh = bpy.data.meshes.new("RuffledCoralMesh")
    coral_obj = bpy.data.objects.new("RuffledCoral", mesh)
    bpy.context.collection.objects.link(coral_obj)

    bm = bmesh.new()

    # Create smooth central organic base mound
    create_base_mound(bm, radius=0.45, height=0.28, rings=8, segments=36)

    random.seed(42)

    # 4 distinct organic tiers of ruffled lobes
    tiers = [
        # Tier 1: Outer spreading skirt
        {
            "count": 8,
            "r0": (0.22, 0.32),
            "r1": (1.95, 2.45),
            "z0": (0.04, 0.08),
            "z1": (0.32, 0.55),
            "width": (1.15, 1.50),
            "tilt": (16.0, 30.0),
            "folds": (4.5, 6.5),
            "ruffle_amp": (0.26, 0.36),
            "sweep": (0.9, 1.3),
            "cup": (0.15, 0.25),
        },
        # Tier 2: Mid-level flared cup
        {
            "count": 9,
            "r0": (0.14, 0.24),
            "r1": (1.35, 1.90),
            "z0": (0.12, 0.22),
            "z1": (0.65, 1.05),
            "width": (0.95, 1.30),
            "tilt": (35.0, 52.0),
            "folds": (5.5, 8.0),
            "ruffle_amp": (0.20, 0.30),
            "sweep": (1.0, 1.4),
            "cup": (0.20, 0.32),
        },
        # Tier 3: Upper rosette
        {
            "count": 7,
            "r0": (0.07, 0.15),
            "r1": (0.90, 1.35),
            "z0": (0.25, 0.36),
            "z1": (1.05, 1.50),
            "width": (0.75, 1.10),
            "tilt": (55.0, 70.0),
            "folds": (6.5, 9.5),
            "ruffle_amp": (0.16, 0.26),
            "sweep": (1.1, 1.6),
            "cup": (0.25, 0.38),
        },
        # Tier 4: Inner crown core
        {
            "count": 5,
            "r0": (0.02, 0.08),
            "r1": (0.45, 0.78),
            "z0": (0.38, 0.50),
            "z1": (1.30, 1.80),
            "width": (0.55, 0.85),
            "tilt": (72.0, 86.0),
            "folds": (7.5, 11.0),
            "ruffle_amp": (0.12, 0.20),
            "sweep": (1.3, 2.0),
            "cup": (0.30, 0.48),
        },
    ]

    u_steps = 30
    v_steps = 38

    for tier_idx, tier in enumerate(tiers):
        count = tier["count"]
        base_angle_step = (math.pi * 2.0) / count
        angle_offset = tier_idx * 0.45 + random.uniform(-0.15, 0.15)

        for i in range(count):
            angle = angle_offset + i * base_angle_step + random.uniform(-0.12, 0.12)
            seed = random.randint(0, 100000)

            r0 = random.uniform(*tier["r0"])
            r1 = random.uniform(*tier["r1"])
            z0 = random.uniform(*tier["z0"])
            z1 = random.uniform(*tier["z1"])
            width = random.uniform(*tier["width"])
            tilt = random.uniform(*tier["tilt"])
            folds = random.uniform(*tier["folds"])
            ruffle_amp = random.uniform(*tier["ruffle_amp"])
            sweep = random.uniform(*tier["sweep"])
            cup = random.uniform(*tier["cup"])

            sweep_dir = 1.0 if (i % 2 == 0) else -0.85
            sweep *= sweep_dir

            generate_ruffled_lobe(
                bm=bm,
                r0=r0,
                r1=r1,
                z0=z0,
                z1=z1,
                theta_start=angle,
                theta_sweep=sweep,
                width_max=width,
                tilt_deg=tilt,
                n_folds=folds,
                ruffle_amp=ruffle_amp,
                cup_factor=cup,
                u_steps=u_steps,
                v_steps=v_steps,
                seed=seed,
            )

    # Intermediate accent ruffled lobes
    for i in range(8):
        angle = i * (math.pi * 2.0 / 8) + 0.25
        seed = random.randint(0, 100000)
        generate_ruffled_lobe(
            bm=bm,
            r0=0.08,
            r1=0.65,
            z0=0.18,
            z1=0.75,
            theta_start=angle,
            theta_sweep=0.75,
            width_max=0.50,
            tilt_deg=42.0,
            n_folds=5.5,
            ruffle_amp=0.14,
            cup_factor=0.22,
            u_steps=24,
            v_steps=30,
            seed=seed,
        )

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    bm.to_mesh(mesh)
    bm.free()

    coral_obj.select_set(True)
    bpy.context.view_layer.objects.active = coral_obj

    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision FIRST to ensure smooth organic ribbon sheet geometry
    subsurf = coral_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Solidify SECOND to give uniform thin sheet thickness without blocky edge swelling
    solid = coral_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    solid.thickness = 0.008
    solid.offset = 0.0
    solid.use_rim = True

    # Align bottom base to origin ground
    bpy.context.view_layer.update()
    min_z = min((v.co.z for v in mesh.vertices), default=0.0)
    if min_z < 0:
        coral_obj.location.z -= min_z


def create_base_mound(bm, radius=0.45, height=0.28, rings=8, segments=36):
    top_v = bm.verts.new(Vector((0.0, 0.0, height)))
    prev_ring = [top_v]

    for r_idx in range(1, rings + 1):
        frac = r_idx / rings
        r = radius * math.sin(frac * math.pi * 0.5)
        z = height * math.cos(frac * math.pi * 0.5)
        current_ring = []

        for s_idx in range(segments):
            angle = (s_idx / segments) * math.pi * 2.0
            noise_r = r * (
                1.0 + 0.06 * math.sin(angle * 4.0) + 0.04 * math.cos(angle * 7.0)
            )
            x = noise_r * math.cos(angle)
            y = noise_r * math.sin(angle)
            v = bm.verts.new(Vector((x, y, z)))
            current_ring.append(v)

        if len(prev_ring) == 1:
            for s_idx in range(segments):
                v_next = current_ring[(s_idx + 1) % segments]
                bm.faces.new((top_v, current_ring[s_idx], v_next))
        else:
            for s_idx in range(segments):
                v0 = prev_ring[s_idx]
                v1 = prev_ring[(s_idx + 1) % segments]
                v2 = current_ring[(s_idx + 1) % segments]
                v3 = current_ring[s_idx]
                bm.faces.new((v0, v1, v2, v3))

        prev_ring = current_ring


def get_spine_pos(u, r0, r1, z0, z1, theta_start, theta_sweep):
    r = r0 + (r1 - r0) * (u**0.85)
    z = z0 + (z1 - z0) * (u**1.15) + 0.12 * math.sin(math.pi * u)
    theta = theta_start + theta_sweep * u
    return Vector((r * math.cos(theta), r * math.sin(theta), z))


def generate_ruffled_lobe(
    bm,
    r0,
    r1,
    z0,
    z1,
    theta_start,
    theta_sweep,
    width_max,
    tilt_deg,
    n_folds,
    ruffle_amp,
    cup_factor,
    u_steps,
    v_steps,
    seed,
):
    rng = random.Random(seed)
    phase1 = rng.uniform(0, math.pi * 2)
    phase2 = rng.uniform(0, math.pi * 2)

    vert_grid = []

    for i in range(u_steps):
        u = i / (u_steps - 1)

        pos_curr = get_spine_pos(u, r0, r1, z0, z1, theta_start, theta_sweep)
        u_next = min(1.0, u + 0.002)
        u_prev = max(0.0, u - 0.002)
        pos_next = get_spine_pos(u_next, r0, r1, z0, z1, theta_start, theta_sweep)
        pos_prev = get_spine_pos(u_prev, r0, r1, z0, z1, theta_start, theta_sweep)

        tangent = (pos_next - pos_prev).normalized()

        up_ref = Vector((0.0, 0.0, 1.0))
        if abs(tangent.dot(up_ref)) > 0.95:
            up_ref = Vector((1.0, 0.0, 0.0))

        width_dir = tangent.cross(up_ref).normalized()
        norm_dir = width_dir.cross(tangent).normalized()

        tilt_rad = math.radians(tilt_deg)
        cos_t = math.cos(tilt_rad)
        sin_t = math.sin(tilt_rad)

        width_dir_t = width_dir * cos_t + norm_dir * sin_t
        norm_dir_t = -width_dir * sin_t + norm_dir * cos_t

        width_dir = width_dir_t.normalized()
        norm_dir = norm_dir_t.normalized()

        w_profile = math.sin(math.pi * (u**0.6))
        w = width_max * (0.08 + 0.92 * w_profile)

        row = []
        for j in range(v_steps):
            v = (j / (v_steps - 1)) - 0.5
            dist_trans = v * w

            # Smooth wave math for fluid organic ruffles
            k1 = n_folds * math.pi * 2.0
            w1 = math.sin(k1 * v + phase1) * ruffle_amp * (u**1.3)

            edge_weight = (abs(v * 2.0)) ** 1.6
            k2 = n_folds * 2.6 * math.pi * 2.0
            w2 = (
                math.sin(k2 * v + phase2)
                * (ruffle_amp * 0.35)
                * (u**1.7)
                * edge_weight
            )

            disp_norm = w1 + w2
            cup_disp = (v**2) * w * cup_factor * (0.15 + 0.85 * u)

            pos = (
                pos_curr
                + width_dir * dist_trans
                + norm_dir * (disp_norm + cup_disp)
            )

            v_obj = bm.verts.new(pos)
            row.append(v_obj)

        vert_grid.append(row)

    for i in range(u_steps - 1):
        for j in range(v_steps - 1):
            v0 = vert_grid[i][j]
            v1 = vert_grid[i + 1][j]
            v2 = vert_grid[i + 1][j + 1]
            v3 = vert_grid[i][j + 1]
            bm.faces.new((v0, v1, v2, v3))


create_coral_structure()
