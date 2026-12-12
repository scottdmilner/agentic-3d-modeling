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

    # Create central organic base mound
    create_base_mound(bm, radius=0.45, height=0.3, segments=32)

    random.seed(42)

    # 4 distinct organic tiers of ruffled lobes
    tiers = [
        # Tier 1: Outer spreading skirt
        {
            "count": 7,
            "r0": (0.20, 0.30),
            "r1": (1.90, 2.40),
            "z0": (0.05, 0.10),
            "z1": (0.35, 0.60),
            "width": (1.10, 1.45),
            "tilt": (18.0, 32.0),
            "folds": (5.0, 7.0),
            "ruffle_amp": (0.28, 0.38),
            "sweep": (0.9, 1.3),
            "cup": (0.15, 0.25),
        },
        # Tier 2: Mid-level flared cup
        {
            "count": 8,
            "r0": (0.12, 0.22),
            "r1": (1.30, 1.85),
            "z0": (0.15, 0.25),
            "z1": (0.70, 1.10),
            "width": (0.90, 1.25),
            "tilt": (38.0, 55.0),
            "folds": (6.0, 9.0),
            "ruffle_amp": (0.22, 0.32),
            "sweep": (1.0, 1.5),
            "cup": (0.20, 0.35),
        },
        # Tier 3: Upper rosette
        {
            "count": 6,
            "r0": (0.06, 0.14),
            "r1": (0.85, 1.30),
            "z0": (0.28, 0.40),
            "z1": (1.10, 1.55),
            "width": (0.70, 1.05),
            "tilt": (58.0, 72.0),
            "folds": (7.0, 10.0),
            "ruffle_amp": (0.18, 0.28),
            "sweep": (1.2, 1.7),
            "cup": (0.25, 0.40),
        },
        # Tier 4: Inner crown core
        {
            "count": 5,
            "r0": (0.02, 0.08),
            "r1": (0.45, 0.75),
            "z0": (0.40, 0.55),
            "z1": (1.35, 1.85),
            "width": (0.50, 0.80),
            "tilt": (75.0, 88.0),
            "folds": (8.0, 12.0),
            "ruffle_amp": (0.14, 0.22),
            "sweep": (1.4, 2.1),
            "cup": (0.30, 0.50),
        },
    ]

    u_steps = 32
    v_steps = 42

    for tier_idx, tier in enumerate(tiers):
        count = tier["count"]
        base_angle_step = (math.pi * 2.0) / count
        angle_offset = tier_idx * 0.45 + random.uniform(-0.2, 0.2)

        for i in range(count):
            angle = angle_offset + i * base_angle_step + random.uniform(-0.15, 0.15)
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

            sweep_dir = 1.0 if (i % 2 == 0) else -0.8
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

    # Accent ruffled mini-petals tucked in intermediate gaps
    for i in range(6):
        angle = i * (math.pi * 2.0 / 6) + 0.3
        seed = random.randint(0, 100000)
        generate_ruffled_lobe(
            bm=bm,
            r0=0.1,
            r1=0.6,
            z0=0.2,
            z1=0.8,
            theta_start=angle,
            theta_sweep=0.8,
            width_max=0.45,
            tilt_deg=45.0,
            n_folds=6.0,
            ruffle_amp=0.15,
            cup_factor=0.25,
            u_steps=20,
            v_steps=28,
            seed=seed,
        )

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    bm.to_mesh(mesh)
    bm.free()

    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)

    for poly in mesh.polygons:
        poly.use_smooth = True

    # Organic thin sheet volume
    solid = coral_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    solid.thickness = 0.016
    solid.offset = 0.0
    solid.use_rim = True

    # Smooth organic curvature
    subsurf = coral_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Align bottom base to origin ground
    bpy.context.view_layer.update()
    min_z = min((v.co.z for v in mesh.vertices), default=0.0)
    if min_z < 0:
        coral_obj.location.z -= min_z


def create_base_mound(bm, radius=0.45, height=0.3, segments=32):
    top_v = bm.verts.new(Vector((0.0, 0.0, height)))
    rings = 6
    prev_ring = [top_v]

    for r_idx in range(1, rings + 1):
        frac = r_idx / rings
        r = radius * math.sin(frac * math.pi * 0.5)
        z = height * math.cos(frac * math.pi * 0.5)
        current_ring = []

        for s_idx in range(segments):
            angle = (s_idx / segments) * math.pi * 2.0
            noise_r = r * (
                1.0 + 0.08 * math.sin(angle * 5.0) + 0.05 * math.cos(angle * 8.0)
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
    phase3 = rng.uniform(0, math.pi * 2)
    tilt = math.radians(tilt_deg)

    vert_grid = []

    for i in range(u_steps):
        u = i / (u_steps - 1)

        r = r0 + (r1 - r0) * (u**0.85)
        z_spine = z0 + (z1 - z0) * (u**1.15) + 0.12 * math.sin(math.pi * u)
        theta = theta_start + theta_sweep * u

        cx = r * math.cos(theta)
        cy = r * math.sin(theta)
        cz = z_spine

        rad_dir = Vector((math.cos(theta), math.sin(theta), 0.0))
        tang_dir = Vector((-math.sin(theta), math.cos(theta), 0.0))
        up_dir = Vector((0.0, 0.0, 1.0))

        norm_dir = (up_dir * math.cos(tilt) - rad_dir * math.sin(tilt)).normalized()
        width_dir = tang_dir.normalized()

        w_profile = math.sin(math.pi * (u**0.55))
        w = width_max * (0.08 + 0.92 * w_profile)

        row = []
        for j in range(v_steps):
            v = (j / (v_steps - 1)) - 0.5

            dist_trans = v * w

            # Hyperbolic ruffled wave math
            k1 = n_folds * math.pi * 2.0
            w1 = math.sin(k1 * v + phase1) * ruffle_amp * (u**1.35)

            k2 = n_folds * 2.7 * math.pi * 2.0
            edge_w1 = (abs(v * 2.0)) ** 1.5
            w2 = (
                math.sin(k2 * v + phase2)
                * (ruffle_amp * 0.42)
                * (u**1.75)
                * edge_w1
            )

            k3 = n_folds * 5.4 * math.pi * 2.0
            edge_w2 = max(0.0, (abs(v * 2.0) - 0.45) / 0.55) ** 2
            w3 = (
                math.sin(k3 * v + phase3)
                * (ruffle_amp * 0.22)
                * (u**2.0)
                * edge_w2
            )

            disp_norm = w1 + w2 + w3

            cup_disp = (v**2) * w * cup_factor * (0.2 + 0.8 * u)

            striation = math.sin(v * 90.0 + phase1) * 0.005 * u

            pos = (
                Vector((cx, cy, cz))
                + width_dir * dist_trans
                + norm_dir * (disp_norm + striation)
                + up_dir * cup_disp
            )

            j_x = math.sin(u * 14.0 + v * 12.0 + seed) * 0.008 * u
            j_y = math.cos(u * 11.0 - v * 15.0 + seed) * 0.008 * u
            j_z = math.sin(u * 9.0 + v * 18.0 + seed) * 0.012 * u

            v_obj = bm.verts.new(pos + Vector((j_x, j_y, j_z)))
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