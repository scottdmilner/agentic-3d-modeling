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


def get_spine_point(u, r0, r1, z0, z1, theta_start, theta_sweep):
    r = r0 + (r1 - r0) * (u**0.85)
    z = z0 + (z1 - z0) * (u**1.15) + 0.15 * math.sin(math.pi * u)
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
    phase3 = rng.uniform(0, math.pi * 2)
    tilt = math.radians(tilt_deg)

    # Root point at u=0 where leaf emerges from substrate
    root_pos = get_spine_point(0.0, r0, r1, z0, z1, theta_start, theta_sweep)
    root_vert = bm.verts.new(root_pos)

    prev_row = []

    for i in range(1, u_steps):
        u_norm = i / (u_steps - 1)
        row = []

        for j in range(v_steps):
            v_raw = (j / (v_steps - 1)) * 2.0 - 1.0  # -1.0 to 1.0

            # Rounded top margin curve: center extends slightly further than corners
            u_eff = u_norm * (1.0 - 0.08 * (v_raw**2))
            u_eff = max(0.001, min(1.0, u_eff))

            # Fan-shaped width envelope: zero at root, expanding smoothly outwards
            w = width_max * math.sin(math.pi * 0.5 * (u_eff**0.65))

            pos_spine = get_spine_point(
                u_eff, r0, r1, z0, z1, theta_start, theta_sweep
            )
            pos_spine_next = get_spine_point(
                min(1.0, u_eff + 0.005),
                r0,
                r1,
                z0,
                z1,
                theta_start,
                theta_sweep,
            )

            # Local coordinate frame along spine curve
            tangent = (pos_spine_next - pos_spine).normalized()
            if tangent.length < 1e-4:
                tangent = Vector((0.0, 0.0, 1.0))

            theta_curr = theta_start + theta_sweep * u_eff
            rad_dir = Vector(
                (math.cos(theta_curr), math.sin(theta_curr), 0.0)
            )
            up_dir = Vector((0.0, 0.0, 1.0))

            norm_ref = (
                up_dir * math.cos(tilt) + rad_dir * math.sin(tilt)
            ).normalized()
            binorm = tangent.cross(norm_ref)
            if binorm.length < 1e-4:
                binorm = Vector((-math.sin(theta_curr), math.cos(theta_curr), 0.0))
            else:
                binorm.normalize()

            norm = binorm.cross(tangent).normalized()

            # Multi-frequency organic ruffle displacement (hyperbolic folds)
            amp = ruffle_amp * (u_eff**1.35)

            k1 = n_folds * math.pi
            w1 = math.sin(k1 * v_raw + phase1) * amp

            k2 = n_folds * 2.6 * math.pi
            w2 = (
                math.sin(k2 * v_raw + phase2)
                * (0.42 * amp)
                * (abs(v_raw) ** 0.8)
            )

            k3 = n_folds * 5.2 * math.pi
            w3 = (
                math.sin(k3 * v_raw + phase3)
                * (0.22 * amp)
                * (abs(v_raw) ** 1.8)
            )

            disp_norm = w1 + w2 + w3

            # Organic bowl / cup curvature
            disp_cup = cup_factor * (v_raw**2) * w * u_eff

            # Tangential buckling (in-plane ripple twist)
            disp_binorm = math.cos(k1 * v_raw + phase1) * (0.25 * amp)

            # Combined 3D organic position
            pos = (
                pos_spine
                + binorm * (v_raw * w + disp_binorm)
                + norm * (disp_norm + disp_cup)
            )

            # Sub-mesh organic micro-jiggle
            j_x = math.sin(u_eff * 12.0 + v_raw * 10.0 + seed) * 0.004 * u_eff
            j_y = math.cos(u_eff * 10.0 - v_raw * 14.0 + seed) * 0.004 * u_eff
            j_z = math.sin(u_eff * 8.0 + v_raw * 16.0 + seed) * 0.005 * u_eff

            v_obj = bm.verts.new(pos + Vector((j_x, j_y, j_z)))
            row.append(v_obj)

        if i == 1:
            # Fan triangles connecting root vertex smoothly to first row
            for j in range(v_steps - 1):
                bm.faces.new((root_vert, row[j], row[j + 1]))
        else:
            # Quad strip faces along leaf body
            for j in range(v_steps - 1):
                bm.faces.new((prev_row[j], prev_row[j + 1], row[j + 1], row[j]))

        prev_row = row


def create_base_mound(bm, radius=0.55, height=0.35, segments=36, rings=8):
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
                1.0
                + 0.09 * math.sin(angle * 4.0)
                + 0.05 * math.cos(angle * 7.0)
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


def create_coral_structure():
    clear_scene()

    mesh = bpy.data.meshes.new("RuffledCoralMesh")
    coral_obj = bpy.data.objects.new("RuffledCoral", mesh)
    bpy.context.collection.objects.link(coral_obj)

    bm = bmesh.new()

    # Shared organic central substrate mound
    create_base_mound(bm, radius=0.50, height=0.35, segments=36, rings=8)

    random.seed(42)

    # Concentric organic tiers of ruffled fan lobes
    tiers = [
        # Tier 1: Spreading outer ruffled skirt
        {
            "count": 8,
            "r0": (0.15, 0.28),
            "r1": (1.80, 2.30),
            "z0": (0.05, 0.12),
            "z1": (0.30, 0.55),
            "width": (1.00, 1.35),
            "tilt": (20.0, 35.0),
            "folds": (4.5, 6.5),
            "ruffle_amp": (0.28, 0.38),
            "sweep": (0.7, 1.1),
            "cup": (0.15, 0.28),
        },
        # Tier 2: Mid flared rosette
        {
            "count": 9,
            "r0": (0.10, 0.20),
            "r1": (1.25, 1.75),
            "z0": (0.12, 0.22),
            "z1": (0.65, 1.05),
            "width": (0.85, 1.15),
            "tilt": (40.0, 58.0),
            "folds": (5.5, 8.0),
            "ruffle_amp": (0.22, 0.32),
            "sweep": (0.8, 1.3),
            "cup": (0.20, 0.35),
        },
        # Tier 3: Upper blooming crown
        {
            "count": 7,
            "r0": (0.05, 0.12),
            "r1": (0.80, 1.20),
            "z0": (0.22, 0.32),
            "z1": (1.00, 1.45),
            "width": (0.65, 0.95),
            "tilt": (60.0, 75.0),
            "folds": (6.5, 9.5),
            "ruffle_amp": (0.18, 0.26),
            "sweep": (0.9, 1.4),
            "cup": (0.25, 0.40),
        },
        # Tier 4: Inner ruffled core
        {
            "count": 5,
            "r0": (0.02, 0.06),
            "r1": (0.40, 0.65),
            "z0": (0.30, 0.38),
            "z1": (1.20, 1.65),
            "width": (0.45, 0.70),
            "tilt": (78.0, 88.0),
            "folds": (7.0, 11.0),
            "ruffle_amp": (0.12, 0.20),
            "sweep": (1.1, 1.6),
            "cup": (0.30, 0.50),
        },
    ]

    u_steps = 32
    v_steps = 40

    for tier_idx, tier in enumerate(tiers):
        count = tier["count"]
        base_angle_step = (math.pi * 2.0) / count
        angle_offset = tier_idx * 0.42 + random.uniform(-0.15, 0.15)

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

    # Accent mini ruffled petals tucked into mid-tier gaps
    for i in range(8):
        angle = i * (math.pi * 2.0 / 8) + 0.25
        seed = random.randint(0, 100000)
        generate_ruffled_lobe(
            bm=bm,
            r0=0.08,
            r1=0.55,
            z0=0.18,
            z1=0.75,
            theta_start=angle,
            theta_sweep=0.7,
            width_max=0.40,
            tilt_deg=48.0,
            n_folds=5.5,
            ruffle_amp=0.14,
            cup_factor=0.25,
            u_steps=22,
            v_steps=28,
            seed=seed,
        )

    # Fuse base vertices into continuous shared substrate
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.012)

    bm.to_mesh(mesh)
    bm.free()

    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)

    for poly in mesh.polygons:
        poly.use_smooth = True

    # Organic thin sheet volumetric solidify modifier
    solid = coral_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    solid.thickness = 0.015
    solid.offset = 0.0
    solid.use_rim = True

    # High-quality smooth organic curvature
    subsurf = coral_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Align base to ground plane
    bpy.context.view_layer.update()
    min_z = min((v.co.z for v in mesh.vertices), default=0.0)
    if min_z < 0:
        coral_obj.location.z -= min_z


create_coral_structure()
