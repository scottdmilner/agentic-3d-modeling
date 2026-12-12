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


def generate_coral():
    clear_scene()

    mesh = bpy.data.meshes.new("CoralMesh")
    coral_obj = bpy.data.objects.new("RuffledCoral", mesh)
    bpy.context.collection.objects.link(coral_obj)

    bm = bmesh.new()

    random.seed(101)

    # Central base mound
    create_base(bm, radius=0.35, height=0.2, segments=24)

    # Concentric tiers of ruffled organic lobes
    tiers = [
        # Outer spreading tier
        {
            "count": 7,
            "r_span": (0.15, 1.45),
            "z_span": (0.05, 0.35),
            "width": 0.85,
            "tilt_deg": 22,
            "ruffle_freq": 3.5,
            "ruffle_amp": 0.24,
            "cup": 0.15,
        },
        # Mid-level curling tier
        {
            "count": 6,
            "r_span": (0.10, 1.05),
            "z_span": (0.12, 0.65),
            "width": 0.75,
            "tilt_deg": 48,
            "ruffle_freq": 4.0,
            "ruffle_amp": 0.19,
            "cup": 0.25,
        },
        # Inner crown tier
        {
            "count": 5,
            "r_span": (0.05, 0.70),
            "z_span": (0.20, 0.88),
            "width": 0.60,
            "tilt_deg": 72,
            "ruffle_freq": 4.5,
            "ruffle_amp": 0.15,
            "cup": 0.30,
        },
    ]

    for tier_idx, tier in enumerate(tiers):
        count = tier["count"]
        angle_step = 2.0 * math.pi / count
        rot_offset = tier_idx * 0.5 + random.uniform(-0.1, 0.1)

        for i in range(count):
            base_angle = rot_offset + i * angle_step + random.uniform(-0.15, 0.15)

            r0, r1 = tier["r_span"]
            r1 += random.uniform(-0.1, 0.1)
            z0, z1 = tier["z_span"]
            z1 += random.uniform(-0.08, 0.08)

            add_ruffled_lobe(
                bm=bm,
                center_angle=base_angle,
                r_start=r0,
                r_end=r1,
                z_start=z0,
                z_end=z1,
                width_scale=tier["width"] * random.uniform(0.9, 1.1),
                tilt_deg=tier["tilt_deg"] + random.uniform(-5, 5),
                ruffle_freq=tier["ruffle_freq"],
                ruffle_amp=tier["ruffle_amp"] * random.uniform(0.85, 1.15),
                cup_factor=tier["cup"],
                u_res=32,
                v_res=32,
                seed=random.randint(0, 99999),
            )

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0008)
    bm.to_mesh(mesh)
    bm.free()

    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)

    for poly in mesh.polygons:
        poly.use_smooth = True

    # Organic thin sheet volume
    sol = coral_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    sol.thickness = 0.015
    sol.offset = 0.0
    sol.use_rim = True

    # Smooth organic curvature
    sub = coral_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    sub.levels = 2
    sub.render_levels = 2

    # Place on ground plane
    bpy.context.view_layer.update()
    min_z = min((v.co.z for v in mesh.vertices), default=0.0)
    coral_obj.location.z -= min_z


def create_base(bm, radius, height, segments):
    top_v = bm.verts.new((0, 0, height))
    rings = 4
    prev_ring = [top_v]

    for r_i in range(1, rings + 1):
        frac = r_i / rings
        r = radius * math.sin(frac * math.pi * 0.5)
        z = height * math.cos(frac * math.pi * 0.5)
        curr_ring = []

        for s_i in range(segments):
            ang = s_i * 2.0 * math.pi / segments
            v = bm.verts.new((r * math.cos(ang), r * math.sin(ang), z))
            curr_ring.append(v)

        if len(prev_ring) == 1:
            for s_i in range(segments):
                bm.faces.new((top_v, curr_ring[s_i], curr_ring[(s_i + 1) % segments]))
        else:
            for s_i in range(segments):
                bm.faces.new((
                    prev_ring[s_i],
                    prev_ring[(s_i + 1) % segments],
                    curr_ring[(s_i + 1) % segments],
                    curr_ring[s_i],
                ))
        prev_ring = curr_ring


def add_ruffled_lobe(
    bm,
    center_angle,
    r_start,
    r_end,
    z_start,
    z_end,
    width_scale,
    tilt_deg,
    ruffle_freq,
    ruffle_amp,
    cup_factor,
    u_res,
    v_res,
    seed,
):
    rng = random.Random(seed)
    phase1 = rng.uniform(0, math.pi * 2)
    phase2 = rng.uniform(0, math.pi * 2)
    phase3 = rng.uniform(0, math.pi * 2)

    angle_curl = rng.uniform(-0.25, 0.25)
    grid = []

    for i in range(u_res):
        u = i / (u_res - 1)

        r = r_start + (r_end - r_start) * (u**0.9)
        z_base = z_start + (z_end - z_start) * (u**1.1)
        ang = center_angle + angle_curl * u

        cx = r * math.cos(ang)
        cy = r * math.sin(ang)
        cz = z_base

        # Tapered organic leaf silhouette
        if u < 0.7:
            w_u = math.sin(math.pi * (u / 0.7) * 0.5)
        else:
            w_u = math.cos(math.pi * ((u - 0.7) / 0.3) * 0.5)
        w = width_scale * max(0.01, w_u)

        rad_v = Vector((math.cos(ang), math.sin(ang), 0.0))
        tang_v = Vector((-math.sin(ang), math.cos(ang), 0.0))
        up_v = Vector((0.0, 0.0, 1.0))

        tilt = math.radians(tilt_deg * (0.3 + 0.7 * u))
        norm_v = (up_v * math.cos(tilt) - rad_v * math.sin(tilt)).normalized()

        row = []
        for j in range(v_res):
            v = (j / (v_res - 1)) * 2.0 - 1.0

            dist_trans = v * w * 0.5

            # Hyperbolic ruffle math growing towards outer margin
            u_factor = u**1.6
            wave1 = math.sin(v * ruffle_freq * math.pi + phase1) * ruffle_amp
            edge_weight = abs(v) ** 1.2
            wave2 = (
                math.sin(v * ruffle_freq * 2.3 * math.pi + phase2)
                * (ruffle_amp * 0.5)
                * edge_weight
            )
            wave3 = math.sin(u * math.pi * 3.0 + phase3) * (ruffle_amp * 0.25)

            disp = u_factor * (wave1 + wave2 + wave3)
            cup_disp = (1.0 - v**2) * cup_factor * u * 0.3

            p = (
                Vector((cx, cy, cz))
                + tang_v * dist_trans
                + norm_v * (disp + cup_disp)
            )

            # Tiny organic vertex noise
            p.x += rng.uniform(-1, 1) * 0.003 * u
            p.y += rng.uniform(-1, 1) * 0.003 * u
            p.z += rng.uniform(-1, 1) * 0.003 * u

            v_obj = bm.verts.new(p)
            row.append(v_obj)

        grid.append(row)

    for i in range(u_res - 1):
        for j in range(v_res - 1):
            v0 = grid[i][j]
            v1 = grid[i + 1][j]
            v2 = grid[i + 1][j + 1]
            v3 = grid[i][j + 1]
            bm.faces.new((v0, v1, v2, v3))


generate_coral()