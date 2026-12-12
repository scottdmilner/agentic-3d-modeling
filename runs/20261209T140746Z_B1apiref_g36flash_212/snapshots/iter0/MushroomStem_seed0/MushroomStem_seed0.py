import bpy
import bmesh
import math
import random
from mathutils import Vector, noise

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.context.scene.cursor.location = (0, 0, 0)

def generate_mushroom_stem():
    clear_scene()

    mesh = bpy.data.meshes.new("MushroomStemMesh")
    obj = bpy.data.objects.new("MushroomStem", mesh)
    bpy.context.collection.objects.link(obj)

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    bm = bmesh.new()

    num_rings = 120
    num_radial = 64
    height = 3.8

    def sample_noise(p):
        val = 0.0
        freq = 1.0
        amp = 1.0
        for _ in range(3):
            val += noise.noise(p * freq) * amp
            freq *= 2.1
            amp *= 0.45
        return val

    ring_verts = []

    for i in range(num_rings):
        t = i / (num_rings - 1)
        z = t * height

        # Curved path for an elongated organic bending form
        cx = 0.32 * math.sin(t * math.pi * 0.95) + 0.06 * math.sin(t * math.pi * 2.4)
        cy = 0.18 * (1.0 - math.cos(t * math.pi * 0.85)) + 0.05 * math.sin(t * math.pi * 1.8)

        # Flared base and tapered upper stem
        base_flare = 0.48 * math.exp(-z * 2.4) + 0.22 * math.exp(-z * 1.0)
        taper = 1.0 - 0.3 * (t ** 0.85)

        # Annulus / skirt remnant ring around t = 0.68
        skirt_dist = abs(t - 0.68)
        if skirt_dist < 0.06:
            skirt_factor = math.cos((t - 0.68) / 0.06 * math.pi * 0.5) ** 2
            skirt_flare = 0.12 * skirt_factor
        else:
            skirt_factor = 0.0
            skirt_flare = 0.0

        top_flare = 0.06 * math.exp(-(1.0 - t) * 12.0)
        r_base = (0.34 + base_flare + skirt_flare + top_flare) * taper

        current_ring = []
        for j in range(num_radial):
            theta = (j / num_radial) * 2.0 * math.pi

            # Natural cross-sectional asymmetry
            elliptical = 1.0 + 0.05 * math.sin(2 * theta + 0.4) + 0.03 * math.cos(3 * theta)

            # Ruffled edges on the annulus skirt
            if skirt_factor > 0:
                ruffle = 1.0 + skirt_factor * 0.25 * math.sin(12 * theta)
            else:
                ruffle = 1.0

            # Procedural organic noise for rough surface texture
            nx = math.cos(theta) * r_base
            ny = math.sin(theta) * r_base
            p_sample = Vector((nx * 3.5 + 1.2, ny * 3.5 + 3.4, z * 2.2 + 0.7))

            bump = sample_noise(p_sample) * 0.045

            # Fine vertical fibrous striations along the stem length
            fibers = 0.012 * math.sin(20 * theta + cx * 2.0) * (0.7 + 0.3 * math.sin(30 * theta))

            # Small scabrous scales/bumps
            p_scab = Vector((nx * 7.0 + 5.1, ny * 7.0 + 2.3, z * 5.0 + 1.1))
            scab = max(0.0, noise.noise(p_scab) - 0.15) * 0.04

            r_total = (r_base * elliptical * ruffle) + bump + fibers + scab

            vx = cx + r_total * math.cos(theta)
            vy = cy + r_total * math.sin(theta)
            vz = z

            v = bm.verts.new((vx, vy, vz))
            current_ring.append(v)

        ring_verts.append(current_ring)

    # Construct quad faces along the length of the stem cylinder
    for i in range(num_rings - 1):
        r1 = ring_verts[i]
        r2 = ring_verts[i + 1]
        for j in range(num_radial):
            jn = (j + 1) % num_radial
            bm.faces.new((r1[j], r1[jn], r2[jn], r2[j]))

    # Rounded root base cap
    base_center_x = sum(v.co.x for v in ring_verts[0]) / num_radial
    base_center_y = sum(v.co.y for v in ring_verts[0]) / num_radial
    bottom_center = bm.verts.new((base_center_x, base_center_y, -0.16))

    for j in range(num_radial):
        jn = (j + 1) % num_radial
        bm.faces.new((bottom_center, ring_verts[0][jn], ring_verts[0][j]))

    # Stem top cap
    top_center_x = sum(v.co.x for v in ring_verts[-1]) / num_radial
    top_center_y = sum(v.co.y for v in ring_verts[-1]) / num_radial
    top_center = bm.verts.new((top_center_x, top_center_y, height + 0.02))

    for j in range(num_radial):
        jn = (j + 1) % num_radial
        bm.faces.new((top_center, ring_verts[-1][j], ring_verts[-1][jn]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    bm.to_mesh(mesh)
    bm.free()

    # Apply Subdivision Surface modifier for smooth geometry
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Smooth shading operator
    bpy.ops.object.shade_smooth()

generate_mushroom_stem()