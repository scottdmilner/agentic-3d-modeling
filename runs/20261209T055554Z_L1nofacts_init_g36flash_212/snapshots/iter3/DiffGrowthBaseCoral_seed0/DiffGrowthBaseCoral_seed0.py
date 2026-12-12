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

    # Create central organic base mound core to seamlessly branch ribbons from
    create_base_mound(bm, radius=0.42, height=0.35, segments=36, rings=8)

    random.seed(42)

    # 4 distinct organic tiers of ruffled, curling lobes growing from the central mass
    tiers = [
        # Tier 1: Low outer spreading skirt
        {
            "count": 7,
            "r0": (0.08, 0.16),
            "r1": (1.85, 2.35),
            "z0": (0.05, 0.12),
            "z1": (0.35, 0.58),
            "width": (1.20, 1.55),
            "tilt": (16.0, 30.0),
            "folds": (5.5, 7.5),
            "ruffle_amp": (0.32, 0.44),
            "sweep": (0.95, 1.35),
            "cup": (0.18, 0.28),
            "curl": (1.1, 1.5),
        },
        # Tier 2: Mid-level flared ruffled cups
        {
            "count": 8,
            "r0": (0.05, 0.12),
            "r1": (1.25, 1.75),
            "z0": (0.12, 0.22),
            "z1": (0.65, 1.05),
            "width": (1.00, 1.35),
            "tilt": (35.0, 52.0),
            "folds": (6.5, 9.5),
            "ruffle_amp": (0.26, 0.36),
            "sweep": (1.05, 1.55),
            "cup": (0.22, 0.38),
            "curl": (1.3, 1.7),
        },
        # Tier 3: Upper rosette ribbon sheets
        {
            "count": 6,
            "r0": (0.03, 0.08),
            "r1": (0.80, 1.25),
            "z0": (0.20, 0.32),
            "z1": (1.05, 1.50),
            "width": (0.75, 1.10),
            "tilt": (55.0, 70.0),
            "folds": (7.5, 11.0),
            "ruffle_amp": (0.20, 0.30),
            "sweep": (1.25, 1.75),
            "cup": (0.28, 0.45),
            "curl": (1.4, 1.9),
        },
        # Tier 4: Inner crown core spirals
        {
            "count": 5,
            "r0": (0.01, 0.04),
            "r1": (0.40, 0.70),
            "z0": (0.28, 0.42),
            "z1": (1.30, 1.80),
            "width": (0.55, 0.85),
            "tilt": (72.0, 88.0),
            "folds": (8.5, 13.0),
            "ruffle_amp": (0.15, 0.24),
            "sweep": (1.45, 2.15),
            "cup": (0.35, 0.55),
            "curl": (1.5, 2.0),
        },
    ]

    u_steps = 36
    v_steps = 48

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
            curl = random.uniform(*tier["curl"])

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
                curl_factor=curl,
                u_steps=u_steps,
                v_steps=v_steps,
                seed=seed,
            )

    # Intermediate filling ruffled mini-petals near base
    for i in range(7):
        angle = i * (math.pi * 2.0 / 7) + 0.25
        seed = random.randint(0, 100000)
        generate_ruffled_lobe(
            bm=bm,
            r0=0.04,
            r1=0.55,
            z0=0.15,
            z1=0.75,
            theta_start=angle,
            theta_sweep=0.85,
            width_max=0.50,
            tilt_deg=42.0,
            n_folds=6.5,
            ruffle_amp=0.18,
            cup_factor=0.30,
            curl_factor=1.3,
            u_steps=24,
            v_steps=32,
            seed=seed,
        )

    # Merge overlapping root vertices to form continuous branching stems from the base
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.012)
    bm.to_mesh(mesh)
    bm.free()

    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)

    for poly in mesh.polygons:
        poly.use_smooth = True

    # Organic thin sheet volume
    solid = coral_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    solid.thickness = 0.018
    solid.offset = 0.0
    solid.use_rim = True

    # Smooth organic subsurf for fluid ruffled curvature
    subsurf = coral_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Align bottom base to origin ground
    bpy.context.view_layer.update()
    min_z = min((v.co.z for v in mesh.vertices), default=0.0)
    if min_z < 0:
        coral_obj.location.z -= min_z


def create_base_mound(bm, radius=0.42, height=0.35, segments=36, rings=8):
    """Creates a smooth fluted central organic mass from which all lobes emerge."""
    top_v = bm.verts.new(Vector((0.0, 0.0, height)))
    prev_ring = [top_v]

    for r_idx in range(1, rings + 1):
        frac = r_idx / rings
        r = radius * (math.sin(frac * math.pi * 0.5) ** 0.75)
        z = height * (1.0 - (frac**1.2))
        current_ring = []

        for s_idx in range(segments):
            angle = (s_idx / segments) * math.pi * 2.0
            flute = 1.0 + 0.10 * math.sin(angle * 6.0) + 0.06 * math.cos(angle * 9.0)
            x = r * flute * math.cos(angle)
            y = r * flute * math.sin(angle)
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
    curl_factor,
    u_steps,
    v_steps,
    seed,
):
    """Generates a deeply ruffled, lettuce-like organ ribbon sheet with curling edge lips."""
    rng = random.Random(seed)
    phase1 = rng.uniform(0, math.pi * 2)
    phase2 = rng.uniform(0, math.pi * 2)
    phase3 = rng.uniform(0, math.pi * 2)
    tilt = math.radians(tilt_deg)

    vert_grid = []

    for i in range(u_steps):
        u = i / (u_steps - 1)

        # Spine progression from inner core root to outer ruffled lip
        r = r0 + (r1 - r0) * (u**0.85)
        z_spine = z0 + (z1 - z0) * (u**1.1) + 0.14 * math.sin(math.pi * u)
        theta = theta_start + theta_sweep * (u**0.95)

        cx = r * math.cos(theta)
        cy = r * math.sin(theta)
        cz = z_spine

        rad_dir = Vector((math.cos(theta), math.sin(theta), 0.0))
        tang_dir = Vector((-math.sin(theta), math.cos(theta), 0.0))
        up_dir = Vector((0.0, 0.0, 1.0))

        norm_dir = (up_dir * math.cos(tilt) - rad_dir * math.sin(tilt)).normalized()
        width_dir = tang_dir.normalized()

        # Width expands from narrow root stem (u=0) into wide ruffled fan (u=1)
        w_profile = u**0.68
        w = width_max * (0.02 + 0.98 * w_profile)

        row = []
        for j in range(v_steps):
            v_norm = (j / (v_steps - 1)) - 0.5
            v_abs = abs(v_norm) * 2.0

            dist_trans = v_norm * w

            # 1. Primary major undulating folds
            k1 = n_folds * math.pi * 2.0
            w1 = (
                math.sin(k1 * v_norm + phase1 + u * 3.5)
                * ruffle_amp
                * (0.05 + 0.95 * (u**1.2))
            )

            # 2. Secondary edge ruffles (amplified at outer margins)
            k2 = n_folds * 2.6 * math.pi * 2.0
            w2 = (
                math.sin(k2 * v_norm + phase2 + u * 6.5)
                * (ruffle_amp * 0.45)
                * (u**1.5)
                * (v_abs**1.3)
            )

            # 3. High-frequency micro frills right at edge boundary
            k3 = n_folds * 5.2 * math.pi * 2.0
            w3 = (
                math.sin(k3 * v_norm + phase3 + u * 11.0)
                * (ruffle_amp * 0.25)
                * (u**1.8)
                * (v_abs**2.2)
            )

            disp_norm = w1 + w2 + w3

            # Cupping transverse curvature
            cup_disp = (v_norm**2) * w * cup_factor * (0.15 + 0.85 * u)

            # Organic edge curl/roll: leaves curl over dramatically at outer edges
            curl_angle = (
                v_norm
                * 2.0
                * curl_factor
                * (u**1.2)
                * math.pi
                * 0.42
                * math.sin(u * 2.5 + phase1)
            )
            curl_vec = (
                norm_dir * math.cos(curl_angle) + width_dir * math.sin(curl_angle)
            ) - norm_dir

            # Wavy non-planar edge boundary profile (breaks flat outer sheet borders)
            edge_wave = (
                0.05
                * ruffle_amp
                * math.sin(u * 14.0 + v_norm * 8.0 + phase2)
                * (v_abs**1.5)
            )

            # Micro longitudinal striations
            striation = math.sin(v_norm * 80.0 + phase1) * 0.004 * u

            pos = (
                Vector((cx, cy, cz))
                + width_dir * (dist_trans + edge_wave)
                + norm_dir * (disp_norm + striation)
                + up_dir * cup_disp
                + curl_vec * (abs(disp_norm) + 0.06 * v_abs)
            )

            # Natural organic vertex jitter
            j_x = math.sin(u * 12.0 + v_norm * 14.0 + seed) * 0.006 * u
            j_y = math.cos(u * 10.0 - v_norm * 16.0 + seed) * 0.006 * u
            j_z = math.sin(u * 8.0 + v_norm * 18.0 + seed) * 0.008 * u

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
