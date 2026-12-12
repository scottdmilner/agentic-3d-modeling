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


def create_base_mound(bm, radius=0.45, height=0.40, segments=36, rings=8):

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

    # Root vertex anchored deep inside the base mound
    cx0 = r0 * math.cos(theta_start)
    cy0 = r0 * math.sin(theta_start)
    cz0 = z0
    root_vert = bm.verts.new(Vector((cx0, cy0, cz0)))

    vert_grid = []

    for i in range(u_steps):
        u = i / (u_steps - 1)

        if i == 0:
            # Entire row at base u=0 converges to single root vertex
            vert_grid.append([root_vert] * v_steps)
            continue

        u_smooth = u
        r = r0 + (r1 - r0) * (u_smooth**0.85)
        theta = theta_start + theta_sweep * (u_smooth**0.95)
        z_spine = z0 + (z1 - z0) * (u_smooth**1.1) + 0.15 * math.sin(math.pi * u_smooth)

        cx = r * math.cos(theta)
        cy = r * math.sin(theta)
        cz = z_spine

        # Tangent vector along spine curve
        dr_du = (r1 - r0) * 0.85 * (max(u_smooth, 0.001) ** -0.15)
        dtheta_du = theta_sweep * 0.95 * (max(u_smooth, 0.001) ** -0.05)
        dz_du = (z1 - z0) * 1.1 * (u_smooth**0.1) + 0.15 * math.pi * math.cos(
            math.pi * u_smooth
        )

        dx_du = dr_du * math.cos(theta) - r * math.sin(theta) * dtheta_du
        dy_du = dr_du * math.sin(theta) + r * math.cos(theta) * dtheta_du
        tang_dir = Vector((dx_du, dy_du, dz_du))
        if tang_dir.length > 1e-5:
            tang_dir.normalize()
        else:
            tang_dir = Vector((math.cos(theta), math.sin(theta), 0.5)).normalized()

        rad_dir = Vector((math.cos(theta), math.sin(theta), 0.0))
        up_dir = Vector((0.0, 0.0, 1.0))

        norm_dir = (
            up_dir * math.cos(tilt) + rad_dir * math.sin(tilt)
        ).normalized()
        width_dir = tang_dir.cross(norm_dir)
        if width_dir.length > 1e-5:
            width_dir.normalize()
        else:
            width_dir = Vector((-math.sin(theta), math.cos(theta), 0.0))

        # Smooth fan width profile starting from 0 at the root
        w = width_max * math.sin(math.pi * 0.5 * (u**0.75))

        row = []
        for j in range(v_steps):
            v = (j / (v_steps - 1)) - 0.5
            dist_trans = v * w

            # Multi-harmonic organic lettuce ruffle waves
            k1 = n_folds * math.pi * 2.0
            w1 = math.sin(k1 * v + phase1)

            k2 = n_folds * 2.2 * math.pi * 2.0
            w2 = 0.35 * math.sin(k2 * v + phase2)

            k3 = n_folds * 1.3 * math.pi * 2.0
            w3 = 0.20 * math.sin(k3 * v + phase3 + u * 4.0)

            # Fluting envelope: smooth expansion towards outer edges and tip
            edge_factor = 1.0 + 1.5 * ((abs(v * 2.0)) ** 2.0)
            u_envelope = u**1.7

            disp_norm = ruffle_amp * u_envelope * (w1 + w2 + w3) * edge_factor

            # In-plane tangential ruffle displacement
            disp_width = 0.20 * disp_norm * math.cos(k1 * v + phase1)

            # Smooth bowl / cup curling
            cup_disp = cup_factor * ((v * 2.0) ** 2) * w * (0.15 + 0.85 * u)

            pos = (
                Vector((cx, cy, cz))
                + width_dir * (dist_trans + disp_width)
                + norm_dir * disp_norm
                + up_dir * cup_disp
            )

            v_obj = bm.verts.new(pos)
            row.append(v_obj)

        vert_grid.append(row)

    # Build smooth quad/tri grid mesh
    for i in range(u_steps - 1):
        for j in range(v_steps - 1):
            v0 = vert_grid[i][j]
            v1 = vert_grid[i + 1][j]
            v2 = vert_grid[i + 1][j + 1]
            v3 = vert_grid[i][j + 1]

            if v0 == v3:
                # Triangular fan at root u=0
                bm.faces.new((v0, v1, v2))
            elif v1 == v2:
                bm.faces.new((v0, v1, v3))
            else:
                bm.faces.new((v0, v1, v2, v3))


def create_coral_structure():
    clear_scene()

    mesh = bpy.data.meshes.new("RuffledCoralMesh")
    coral_obj = bpy.data.objects.new("RuffledCoral", mesh)
    bpy.context.collection.objects.link(coral_obj)

    bm = bmesh.new()

    # Central organic base mound to anchor all lobes
    create_base_mound(bm, radius=0.45, height=0.40, segments=36, rings=8)

    random.seed(42)

    # 4 distinct organic tiers of ruffled lobes
    tiers = [
        # Tier 1: Outer spreading skirt
        {
            "count": 8,
            "r0": (0.08, 0.14),
            "r1": (2.00, 2.50),
            "z0": (0.05, 0.12),
            "z1": (0.35, 0.65),
            "width": (1.20, 1.60),
            "tilt": (20.0, 35.0),
            "folds": (5.0, 7.5),
            "ruffle_amp": (0.30, 0.42),
            "sweep": (0.8, 1.2),
            "cup": (0.15, 0.25),
        },
        # Tier 2: Mid-level flared cup
        {
            "count": 9,
            "r0": (0.05, 0.10),
            "r1": (1.40, 1.90),
            "z0": (0.15, 0.25),
            "z1": (0.75, 1.15),
            "width": (1.00, 1.35),
            "tilt": (40.0, 58.0),
            "folds": (6.5, 9.5),
            "ruffle_amp": (0.24, 0.35),
            "sweep": (0.9, 1.4),
            "cup": (0.20, 0.35),
        },
        # Tier 3: Upper rosette
        {
            "count": 7,
            "r0": (0.03, 0.08),
            "r1": (0.90, 1.35),
            "z0": (0.28, 0.38),
            "z1": (1.15, 1.60),
            "width": (0.75, 1.10),
            "tilt": (60.0, 75.0),
            "folds": (7.5, 11.0),
            "ruffle_amp": (0.18, 0.28),
            "sweep": (1.1, 1.6),
            "cup": (0.25, 0.40),
        },
        # Tier 4: Inner crown core
        {
            "count": 6,
            "r0": (0.01, 0.04),
            "r1": (0.45, 0.80),
            "z0": (0.38, 0.50),
            "z1": (1.40, 1.90),
            "width": (0.50, 0.85),
            "tilt": (78.0, 88.0),
            "folds": (8.5, 13.0),
            "ruffle_amp": (0.14, 0.24),
            "sweep": (1.3, 2.0),
            "cup": (0.30, 0.50),
        },
    ]

    u_steps = 36
    v_steps = 48

    for tier_idx, tier in enumerate(tiers):
        count = tier["count"]
        base_angle_step = (math.pi * 2.0) / count
        angle_offset = tier_idx * 0.45 + random.uniform(-0.2, 0.2)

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

    # Accent ruffled petals tucked in intermediate gaps
    for i in range(8):
        angle = i * (math.pi * 2.0 / 8) + 0.25
        seed = random.randint(0, 100000)
        generate_ruffled_lobe(
            bm=bm,
            r0=0.05,
            r1=0.75,
            z0=0.20,
            z1=0.85,
            theta_start=angle,
            theta_sweep=0.85,
            width_max=0.55,
            tilt_deg=48.0,
            n_folds=6.5,
            ruffle_amp=0.18,
            cup_factor=0.25,
            u_steps=24,
            v_steps=32,
            seed=seed,
        )

    # Fuse overlapping root vertices seamlessly to central base
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.015)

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

    # Smooth organic curvature modifier
    subsurf = coral_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Align bottom base to origin ground
    bpy.context.view_layer.update()
    min_z = min((v.co.z for v in mesh.vertices), default=0.0)
    if min_z < 0:
        coral_obj.location.z -= min_z


create_coral_structure()
