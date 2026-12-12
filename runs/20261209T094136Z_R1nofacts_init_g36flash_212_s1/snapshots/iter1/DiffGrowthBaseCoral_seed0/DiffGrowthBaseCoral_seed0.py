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


def create_base_mound(bm, radius=0.45, height=0.25, res=10):
    """Creates a smooth, pure-quad dome base with no apex triangular fan artifacts."""
    grid = []
    N = 2 * res + 1
    for i in range(N):
        row = []
        u = (i / res) - 1.0
        for j in range(N):
            v = (j / res) - 1.0
            d2 = u * u + v * v
            if d2 > 1.0001:
                row.append(None)
                continue
            z = height * math.cos(math.sqrt(d2) * math.pi * 0.5)
            bump = 0.02 * height * math.sin(u * 4.0) * math.cos(v * 4.0)
            x = u * radius
            y = v * radius
            vert = bm.verts.new(Vector((x, y, max(0.0, z + bump))))
            row.append(vert)
        grid.append(row)

    for i in range(N - 1):
        for j in range(N - 1):
            v0 = grid[i][j]
            v1 = grid[i + 1][j]
            v2 = grid[i + 1][j + 1]
            v3 = grid[i][j + 1]
            if v0 and v1 and v2 and v3:
                face = bm.faces.new((v0, v1, v2, v3))
                face.smooth = True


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
    roll_deg,
    n_folds,
    ruffle_amp,
    cup_factor,
    u_steps=34,
    v_steps=42,
    seed=0,
):
    """Generates a smooth, organically curling ruffled ribbon sheet without jagged noise."""
    rng = random.Random(seed)
    phase1 = rng.uniform(0, math.pi * 2)
    phase2 = rng.uniform(0, math.pi * 2)
    phase3 = rng.uniform(0, math.pi * 2)

    tilt_rad = math.radians(tilt_deg)
    roll_rad = math.radians(roll_deg)

    # Precalculate smooth 3D trajectory
    centerline = []
    u_vals = [i / (u_steps - 1) for i in range(u_steps)]

    for u in u_vals:
        r = r0 + (r1 - r0) * (u**0.9)
        th = theta_start + theta_sweep * (u + 0.1 * math.sin(math.pi * u))
        z = z0 + (z1 - z0) * (u**1.1) + 0.12 * (r1 - r0) * math.sin(math.pi * u)
        centerline.append(Vector((r * math.cos(th), r * math.sin(th), z)))

    vert_grid = []

    for i in range(u_steps):
        u = u_vals[i]
        C = centerline[i]

        if i < u_steps - 1:
            C_next = centerline[i + 1]
        else:
            C_next = centerline[i] + (centerline[i] - centerline[i - 1])

        if i > 0:
            C_prev = centerline[i - 1]
        else:
            C_prev = centerline[i] - (centerline[i + 1] - centerline[i])

        tangent = (C_next - C_prev).normalized()

        th_curr = theta_start + theta_sweep * u
        radial_dir = Vector((math.cos(th_curr), math.sin(th_curr), 0.0))
        up_dir = Vector((0.0, 0.0, 1.0))

        base_norm = (up_dir * math.cos(tilt_rad) - radial_dir * math.sin(tilt_rad)).normalized()
        base_side = tangent.cross(base_norm)
        if base_side.length < 1e-4:
            base_side = Vector((-math.sin(th_curr), math.cos(th_curr), 0.0))
        base_side.normalize()
        base_norm = base_side.cross(tangent).normalized()

        roll_angle = roll_rad * u
        cos_r = math.cos(roll_angle)
        sin_r = math.sin(roll_angle)

        side_dir = base_side * cos_r + base_norm * sin_r
        norm_dir = -base_side * sin_r + base_norm * cos_r

        # Width profile tapers gracefully to 0 at stem base (u=0) to prevent inner core collisions
        w_profile = (u**0.7) * (math.sin(math.pi * (0.05 + 0.95 * u)) ** 0.6)
        w = width_max * w_profile

        amp_u = ruffle_amp * (u**1.4)

        row = []
        for j in range(v_steps):
            v_frac = (j / (v_steps - 1)) - 0.5
            dist_trans = v_frac * w

            # Smooth multi-frequency hyperbolic ruffles
            k1 = n_folds * math.pi * 2.0
            w1 = math.sin(k1 * v_frac + phase1) * amp_u

            edge_weight = (abs(v_frac * 2.0)) ** 1.5
            k2 = n_folds * 2.3 * math.pi * 2.0
            w2 = math.sin(k2 * v_frac + phase2) * (amp_u * 0.35) * edge_weight

            edge_weight2 = max(0.0, (abs(v_frac * 2.0) - 0.4) / 0.6) ** 2
            k3 = n_folds * 4.6 * math.pi * 2.0
            w3 = math.sin(k3 * v_frac + phase3) * (amp_u * 0.15) * edge_weight2

            disp_norm = w1 + w2 + w3

            cup_disp = (v_frac**2) * w * cup_factor * (0.1 + 0.9 * u)
            margin_curl = math.sin(v_frac * math.pi) * 0.06 * w * u

            pos = (
                C
                + side_dir * dist_trans
                + norm_dir * (disp_norm + cup_disp + margin_curl)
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
            face = bm.faces.new((v0, v1, v2, v3))
            face.smooth = True


def create_coral_structure():
    clear_scene()

    mesh = bpy.data.meshes.new("RuffledCoralMesh")
    coral_obj = bpy.data.objects.new("RuffledCoral", mesh)
    bpy.context.collection.objects.link(coral_obj)

    bm = bmesh.new()

    # Central smooth quad base mound
    create_base_mound(bm, radius=0.45, height=0.25, res=10)

    random.seed(42)

    tiers = [
        # Tier 1: Outer spreading skirt
        {
            "count": 8,
            "r0": (0.22, 0.32),
            "r1": (2.00, 2.45),
            "z0": (0.04, 0.08),
            "z1": (0.35, 0.55),
            "width": (1.15, 1.45),
            "tilt": (15.0, 28.0),
            "roll": (-25.0, 25.0),
            "folds": (5.0, 7.0),
            "ruffle_amp": (0.30, 0.40),
            "sweep": (0.85, 1.25),
            "cup": (0.15, 0.25),
        },
        # Tier 2: Mid-level flared cup
        {
            "count": 10,
            "r0": (0.14, 0.22),
            "r1": (1.35, 1.85),
            "z0": (0.12, 0.20),
            "z1": (0.70, 1.05),
            "width": (0.95, 1.30),
            "tilt": (35.0, 50.0),
            "roll": (-35.0, 35.0),
            "folds": (6.0, 8.5),
            "ruffle_amp": (0.22, 0.32),
            "sweep": (0.90, 1.40),
            "cup": (0.20, 0.35),
        },
        # Tier 3: Upper rosette
        {
            "count": 8,
            "r0": (0.07, 0.14),
            "r1": (0.85, 1.30),
            "z0": (0.22, 0.35),
            "z1": (1.05, 1.45),
            "width": (0.70, 1.05),
            "tilt": (55.0, 70.0),
            "roll": (-45.0, 45.0),
            "folds": (6.5, 9.0),
            "ruffle_amp": (0.18, 0.26),
            "sweep": (1.00, 1.50),
            "cup": (0.25, 0.40),
        },
        # Tier 4: Inner crown heart (smoothly tapered base prevents intersection spikes)
        {
            "count": 6,
            "r0": (0.02, 0.06),
            "r1": (0.40, 0.70),
            "z0": (0.30, 0.45),
            "z1": (1.20, 1.65),
            "width": (0.45, 0.70),
            "tilt": (72.0, 85.0),
            "roll": (-50.0, 50.0),
            "folds": (6.0, 8.5),
            "ruffle_amp": (0.12, 0.18),
            "sweep": (1.20, 1.80),
            "cup": (0.30, 0.50),
        },
    ]

    for tier_idx, tier in enumerate(tiers):
        count = tier["count"]
        base_angle_step = (math.pi * 2.0) / count
        angle_offset = tier_idx * 0.42 + random.uniform(-0.1, 0.1)

        for i in range(count):
            angle = angle_offset + i * base_angle_step + random.uniform(-0.12, 0.12)
            seed = random.randint(0, 100000)

            r0 = random.uniform(*tier["r0"])
            r1 = random.uniform(*tier["r1"])
            z0 = random.uniform(*tier["z0"])
            z1 = random.uniform(*tier["z1"])
            width = random.uniform(*tier["width"])
            tilt = random.uniform(*tier["tilt"])
            roll = random.uniform(*tier["roll"])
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
                roll_deg=roll,
                n_folds=folds,
                ruffle_amp=ruffle_amp,
                cup_factor=cup,
                u_steps=34,
                v_steps=42,
                seed=seed,
            )

    # Accent ruffled mini-petals to fill intermediate gaps seamlessly
    for i in range(8):
        angle = i * (math.pi * 2.0 / 8) + 0.25
        seed = random.randint(0, 100000)
        generate_ruffled_lobe(
            bm=bm,
            r0=0.08,
            r1=0.65,
            z0=0.18,
            z1=0.85,
            theta_start=angle,
            theta_sweep=0.75,
            width_max=0.50,
            tilt_deg=48.0,
            roll_deg=20.0,
            n_folds=5.5,
            ruffle_amp=0.16,
            cup_factor=0.25,
            u_steps=24,
            v_steps=32,
            seed=seed,
        )

    bm.to_mesh(mesh)
    bm.free()

    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)

    for poly in mesh.polygons:
        poly.use_smooth = True

    # Delicate organic thin sheet thickness
    solid = coral_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    solid.thickness = 0.008
    solid.offset = 0.0
    solid.use_rim = True

    # Subdivision surface creates silky smooth ribbons and soft rounded sheet margins
    subsurf = coral_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Align base object cleanly to origin ground
    bpy.context.view_layer.update()
    min_z = min((v.co.z for v in mesh.vertices), default=0.0)
    if min_z < 0:
        coral_obj.location.z -= min_z


create_coral_structure()
