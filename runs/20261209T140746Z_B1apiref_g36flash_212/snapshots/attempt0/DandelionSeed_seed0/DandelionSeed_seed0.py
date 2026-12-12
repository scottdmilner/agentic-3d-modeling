import bpy
import bmesh
import math
import random
from mathutils import Vector


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)
    if "Collection" not in bpy.data.collections:
        main_coll = bpy.data.collections.new("Collection")
        bpy.context.scene.collection.children.link(main_coll)


def build_dandelion_seed():
    clear_scene()

    bm = bmesh.new()
    random.seed(101)

    # ----------------------------------------------------
    # 1. ACHENE (Elongated ribbed seed body at bottom)
    # ----------------------------------------------------
    achene_z_start = -2.2
    achene_height = 2.2
    achene_rings = 22
    achene_sides = 12

    ring_verts_prev = []

    for i in range(achene_rings + 1):
        t = i / float(achene_rings)
        z = achene_z_start + t * achene_height

        # Longitudinal profile curve for achene
        if t < 0.08:
            r = 0.015 + (t / 0.08) * 0.095
        elif t < 0.45:
            r = 0.11 + math.sin((t - 0.08) / 0.37 * math.pi * 0.5) * 0.075
        elif t < 0.82:
            r = 0.185 - ((t - 0.45) / 0.37) * 0.095
        else:
            r = 0.09 - ((t - 0.82) / 0.18) * 0.05

        current_ring_verts = []
        for s in range(achene_sides):
            angle = (s / float(achene_sides)) * 2 * math.pi
            # Primary longitudinal ridges and minor texture
            ridge = 1.0 + 0.14 * math.cos(6 * angle) + 0.04 * math.sin(12 * angle)
            noise = 1.0 + random.uniform(-0.015, 0.015)

            radius = r * ridge * noise
            x = radius * math.cos(angle)
            y = radius * math.sin(angle)

            # Upward-pointing tiny barbs/scabrid teeth near the upper crown (t > 0.6)
            if 0.60 < t < 0.92 and s % 2 == 0:
                barb = 1.14 + 0.06 * math.sin(t * 35.0 + s)
                x *= barb
                y *= barb

            v = bm.verts.new((x, y, z))
            current_ring_verts.append(v)

        if ring_verts_prev:
            for s in range(achene_sides):
                s_next = (s + 1) % achene_sides
                bm.faces.new((ring_verts_prev[s], ring_verts_prev[s_next], current_ring_verts[s_next], current_ring_verts[s]))

        ring_verts_prev = current_ring_verts

    # Cap bottom tip of achene
    bottom_center = bm.verts.new((0, 0, achene_z_start - 0.04))
    first_ring = ring_verts_prev  # First iteration stored last ring, let's get bottom verts correctly
    bottom_ring = [v for v in bm.verts if abs(v.co.z - achene_z_start) < 1e-4]
    bottom_ring.sort(key=lambda v: math.atan2(v.co.y, v.co.x))
    for s in range(len(bottom_ring)):
        s_next = (s + 1) % len(bottom_ring)
        bm.faces.new((bottom_center, bottom_ring[s], bottom_ring[s_next]))

    # ----------------------------------------------------
    # 2. STALK (Thin delicate beak extending upward)
    # ----------------------------------------------------
    stalk_start_z = 0.0
    stalk_end_z = 5.2
    stalk_segments = 32
    stalk_sides = 8

    stalk_ring_prev = []

    for i in range(stalk_segments + 1):
        t = i / float(stalk_segments)
        z = stalk_start_z + t * (stalk_end_z - stalk_start_z)

        # Taper smoothly from base up to the flared crown at the top
        if t < 0.94:
            r = 0.038 * (1.0 - t * 0.48)
        else:
            ft = (t - 0.94) / 0.06
            r = 0.0198 + ft * ft * 0.042

        # Gentle natural bend in stalk
        bend_x = 0.05 * math.sin(t * math.pi * 0.9)
        bend_y = 0.03 * (1.0 - math.cos(t * math.pi * 0.7))

        current_ring = []
        for s in range(stalk_sides):
            angle = (s / float(stalk_sides)) * 2 * math.pi
            x = bend_x + r * math.cos(angle)
            y = bend_y + r * math.sin(angle)
            v = bm.verts.new((x, y, z))
            current_ring.append(v)

        if stalk_ring_prev:
            for s in range(stalk_sides):
                s_next = (s + 1) % stalk_sides
                bm.faces.new((stalk_ring_prev[s], stalk_ring_prev[s_next], current_ring[s_next], current_ring[s]))

        stalk_ring_prev = current_ring

    # Top hub cap center
    hub_center_pos = Vector((0.05 * math.sin(math.pi * 0.9), 0.03 * (1.0 - math.cos(math.pi * 0.7)), stalk_end_z))
    hub_center = bm.verts.new(hub_center_pos + Vector((0, 0, 0.02)))
    top_ring = stalk_ring_prev
    for s in range(stalk_sides):
        s_next = (s + 1) % stalk_sides
        bm.faces.new((hub_center, top_ring[s_next], top_ring[s]))

    # ----------------------------------------------------
    # 3. PAPPUS (Radiating parasol of fine filaments)
    # ----------------------------------------------------
    def create_filament(p_start, direction, length, r_start, r_end, num_segs=8):
        dir_norm = direction.normalized()

        up = Vector((0, 0, 1))
        if abs(dir_norm.dot(up)) > 0.92:
            up = Vector((1, 0, 0))
        side1 = dir_norm.cross(up).normalized()
        side2 = dir_norm.cross(side1).normalized()

        prev_ring = []

        for i in range(num_segs + 1):
            t = i / float(num_segs)

            # Parasol upward arch curve along filament length
            arch = 0.16 * (t ** 2.0)
            pos = p_start + dir_norm * (t * length) + Vector((0, 0, arch))
            r = r_start * (1.0 - t) + r_end * t

            # Triangular micro-tube section
            ring = []
            for k in range(3):
                ang = k * (2 * math.pi / 3)
                offset = (side1 * math.cos(ang) + side2 * math.sin(ang)) * r
                v = bm.verts.new(pos + offset)
                ring.append(v)

            if prev_ring:
                for k in range(3):
                    k_next = (k + 1) % 3
                    bm.faces.new((prev_ring[k], prev_ring[k_next], ring[k_next], ring[k]))

            prev_ring = ring

            # Secondary fine cilia/hairlets branching along each filament ray
            if 0.12 < t < 0.92 and (i % 1 == 0):
                num_cilia = 2
                for _ in range(num_cilia):
                    cilia_angle = random.uniform(0, 2 * math.pi)
                    cilia_dir = (side1 * math.cos(cilia_angle) + side2 * math.sin(cilia_angle) + dir_norm * 0.35).normalized()
                    cilia_len = random.uniform(0.12, 0.22) * (1.0 - 0.45 * t)

                    c1 = bm.verts.new(pos + side1 * (r * 0.8))
                    c2 = bm.verts.new(pos - side1 * (r * 0.8))
                    c3 = bm.verts.new(pos + cilia_dir * cilia_len)
                    bm.faces.new((c1, c2, c3))

    # Multiple concentric rings of radiating rays for natural dome density
    ray_layers = [
        {'count': 18, 'elevation_deg': 36.0, 'len_mult': 0.88},
        {'count': 26, 'elevation_deg': 46.0, 'len_mult': 0.95},
        {'count': 34, 'elevation_deg': 56.0, 'len_mult': 1.00},
        {'count': 28, 'elevation_deg': 65.0, 'len_mult': 0.97},
        {'count': 16, 'elevation_deg': 74.0, 'len_mult': 0.90},
    ]

    for layer in ray_layers:
        count = layer['count']
        elev_deg = layer['elevation_deg']
        len_m = layer['len_mult']
        azimuth_offset = random.uniform(0, 2 * math.pi)

        for idx in range(count):
            azimuth = azimuth_offset + (idx / float(count)) * 2 * math.pi + random.uniform(-0.03, 0.03)
            elev_rad = math.radians(elev_deg + random.uniform(-2.0, 2.0))

            dx = math.cos(elev_rad) * math.cos(azimuth)
            dy = math.cos(elev_rad) * math.sin(azimuth)
            dz = math.sin(elev_rad)
            ray_dir = Vector((dx, dy, dz))

            ray_len = (3.5 + random.uniform(-0.2, 0.2)) * len_m

            create_filament(
                p_start=hub_center_pos + ray_dir * 0.035,
                direction=ray_dir,
                length=ray_len,
                r_start=0.0075,
                r_end=0.0012,
                num_segs=8
            )

    # ----------------------------------------------------
    # Convert BMesh to Blender Object
    # ----------------------------------------------------
    mesh = bpy.data.meshes.new("DandelionSeedMesh")
    bm.to_mesh(mesh)
    bm.free()

    mesh.update()

    obj = bpy.data.objects.new("DandelionSeed", mesh)
    bpy.context.collection.objects.link(obj)

    # Set active object and enable smooth shading
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()

    return obj


build_dandelion_seed()
