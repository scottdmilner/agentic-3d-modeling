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


def create_coral_material():
    mat = bpy.data.materials.new(name="CoralMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.92, 0.88, 0.82, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.4
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.15
        elif "Subsurface" in bsdf.inputs:
            bsdf.inputs["Subsurface"].default_value = 0.15
    return mat


def generate_ruffled_coral():
    clear_scene()

    mesh = bpy.data.meshes.new("CoralMesh")
    coral_obj = bpy.data.objects.new("LettuceCoral", mesh)
    bpy.context.collection.objects.link(coral_obj)

    bm = bmesh.new()
    rng = random.Random(42)

    # Generate central organic mound
    create_base_mound(bm, radius=0.4, height=0.25, segments=32)

    # Generate nested concentric and overlapping ruffled sheet layers
    layers = [
        # Outer spreading ruffled skirt (low angle, wide spread, strong edge ruffles)
        {"count": 8, "r_range": (0.2, 1.5), "z_range": (0.05, 0.4), "span_deg": 80, "freq": 6.0, "amp": 0.35, "tilt": 25},
        # Mid-tier ascending ruffled ribbons
        {"count": 7, "r_range": (0.15, 1.1), "z_range": (0.1, 0.7), "span_deg": 70, "freq": 7.0, "amp": 0.28, "tilt": 50},
        # Inner crown of tightly curled ruffled crests
        {"count": 6, "r_range": (0.08, 0.75), "z_range": (0.15, 0.95), "span_deg": 65, "freq": 8.0, "amp": 0.22, "tilt": 75},
        # Center core ruffled tufts
        {"count": 4, "r_range": (0.02, 0.45), "z_range": (0.2, 1.05), "span_deg": 90, "freq": 9.0, "amp": 0.16, "tilt": 85},
    ]

    for layer_idx, layer in enumerate(layers):
        count = layer["count"]
        angle_step = (2.0 * math.pi) / count
        rot_offset = layer_idx * 0.7 + rng.uniform(-0.2, 0.2)

        for i in range(count):
            base_angle = rot_offset + i * angle_step + rng.uniform(-0.15, 0.15)
            
            r_start, r_end = layer["r_range"]
            r_end += rng.uniform(-0.1, 0.1)
            z_start, z_end = layer["z_range"]
            z_end += rng.uniform(-0.08, 0.08)

            add_ruffled_sheet(
                bm=bm,
                center_angle=base_angle,
                arc_span=math.radians(layer["span_deg"] * rng.uniform(0.9, 1.1)),
                r_start=r_start,
                r_end=r_end,
                z_start=z_start,
                z_end=z_end,
                tilt_deg=layer["tilt"] + rng.uniform(-8, 8),
                ruffle_freq=layer["freq"],
                ruffle_amp=layer["amp"] * rng.uniform(0.85, 1.15),
                u_res=28,
                v_res=36,
                seed=rng.randint(0, 999999),
            )

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
    bm.to_mesh(mesh)
    bm.free()

    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)

    for poly in mesh.polygons:
        poly.use_smooth = True

    # Modifiers for smooth, realistic organic sheet thickness
    sol = coral_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    sol.thickness = 0.012
    sol.offset = 0.0
    sol.use_rim = True

    sub = coral_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    sub.levels = 2
    sub.render_levels = 2

    mat = create_coral_material()
    coral_obj.data.materials.append(mat)

    # Position base flush on ground
    bpy.context.view_layer.update()
    min_z = min((v.co.z for v in mesh.vertices), default=0.0)
    coral_obj.location.z -= min_z


def create_base_mound(bm, radius, height, segments):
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


def add_ruffled_sheet(
    bm,
    center_angle,
    arc_span,
    r_start,
    r_end,
    z_start,
    z_end,
    tilt_deg,
    ruffle_freq,
    ruffle_amp,
    u_res,
    v_res,
    seed,
):
    rng = random.Random(seed)

    # Phase offsets for multi-harmonic ruffles
    p1 = rng.uniform(0, math.pi * 2)
    p2 = rng.uniform(0, math.pi * 2)
    p3 = rng.uniform(0, math.pi * 2)

    grid = []

    for i in range(u_res):
        u = i / (u_res - 1)  # 0 at base, 1 at crest margin

        # Radius and height progress outward and upward smoothly
        r_base = r_start + (r_end - r_start) * (u ** 0.85)
        z_base = z_start + (z_end - z_start) * (u ** 1.1)

        # Ribbon grows wider towards upper margin
        current_span = arc_span * (0.2 + 0.8 * math.sin(u * math.pi * 0.5))

        # Hyperbolic expansion factor (ruffles intensify exponentially near rim)
        ruffle_scale = (u ** 1.8) * ruffle_amp

        row = []
        for j in range(v_res):
            v_frac = j / (v_res - 1)
            v = v_frac * 2.0 - 1.0  # -1 to +1 along the ribbon width

            ang = center_angle + v * (current_span * 0.5)

            # Primary position along radial fan
            cx = r_base * math.cos(ang)
            cy = r_base * math.sin(ang)
            cz = z_base

            # Radial and tangent vectors for displacement orientation
            rad_vec = Vector((math.cos(ang), math.sin(ang), 0.0))
            tang_vec = Vector((-math.sin(ang), math.cos(ang), 0.0))
            up_vec = Vector((0.0, 0.0, 1.0))

            # Tilt vector away from vertical
            tilt_rad = math.radians(tilt_deg * (0.4 + 0.6 * u))
            normal_vec = (up_vec * math.cos(tilt_rad) + rad_vec * math.sin(tilt_rad)).normalized()

            # Multi-frequency ruffle displacement (creates organic lettuce-like folds)
            w1 = math.sin(v * ruffle_freq * math.pi + p1)
            w2 = math.sin(v * ruffle_freq * 2.3 * math.pi + p2) * 0.4 * (abs(v) ** 0.8)
            w3 = math.cos(u * math.pi * 2.5 + v * 3.0 + p3) * 0.25

            fold_disp = (w1 + w2 + w3) * ruffle_scale

            # Organic bowl curling effect across the width
            curl = math.cos(v * math.pi * 0.5) * 0.12 * u

            pos = Vector((cx, cy, cz)) + normal_vec * (fold_disp + curl)

            # Radial ripple to accentuate folded silhouette
            rad_ripple = math.cos(v * ruffle_freq * math.pi + p1) * (ruffle_scale * 0.5)
            pos += rad_vec * rad_ripple

            # Subtle high-frequency organic jitter
            pos.x += rng.uniform(-1, 1) * 0.002 * u
            pos.y += rng.uniform(-1, 1) * 0.002 * u
            pos.z += rng.uniform(-1, 1) * 0.002 * u

            v_obj = bm.verts.new(pos)
            row.append(v_obj)

        grid.append(row)

    # Build Quad Mesh Grid
    for i in range(u_res - 1):
        for j in range(v_res - 1):
            v0 = grid[i][j]
            v1 = grid[i + 1][j]
            v2 = grid[i + 1][j + 1]
            v3 = grid[i][j + 1]
            bm.faces.new((v0, v1, v2, v3))


generate_ruffled_coral()