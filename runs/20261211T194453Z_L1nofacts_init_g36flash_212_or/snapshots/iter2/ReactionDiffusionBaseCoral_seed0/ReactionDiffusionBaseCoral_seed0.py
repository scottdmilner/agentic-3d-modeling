import bpy
import bmesh
import mathutils
from mathutils import Vector
import math
import random

def organic_noise(p):
    """Deterministic multi-frequency organic harmonic noise."""
    x, y, z = p.x, p.y, p.z
    n1 = math.sin(x * 2.3 + y * 1.7) * math.cos(z * 2.1 + x * 0.9)
    n2 = math.sin(y * 4.5 - z * 3.1) * math.cos(x * 4.1 + y * 1.3) * 0.5
    n3 = math.sin(z * 8.7 + x * 7.3) * math.cos(y * 8.1 - z * 5.2) * 0.25
    return n1 + n2 + n3

def create_coral_dome():
    # ---------------------------------------------------------
    # 0. Clear Existing Scene Geometry
    # ---------------------------------------------------------
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

    random.seed(42)

    # ---------------------------------------------------------
    # 1. Base High-Resolution Spherical Mesh Creation
    # ---------------------------------------------------------
    bm = bmesh.new()
    # Subdivision level 6 creates 40,962 vertices for crisp geometric features
    bmesh.ops.create_icosphere(bm, subdivisions=6, radius=1.0)
    bm.verts.ensure_lookup_table()

    # ---------------------------------------------------------
    # 2. Deform Icosphere into Organic Dome with Undercut Base
    # ---------------------------------------------------------
    for v in bm.verts:
        p = v.co.copy()
        d = p.normalized()
        x, y, z = d.x, d.y, d.z

        zenith = math.acos(max(-1.0, min(1.0, z)))

        # Organic macro-lobe distortion
        lobe = 0.15 * organic_noise(d * 1.8) + 0.05 * organic_noise(d * 4.2)

        if zenith <= math.pi * 0.52:
            prog = zenith / (math.pi * 0.52)
            r_base = 2.2 * math.sin(prog * (math.pi / 2)) ** 0.65
            z_base = 1.7 * math.cos(prog * (math.pi / 2))
        else:
            # Undercut curving inward towards the base to generate dramatic self-shadowing
            prog = (zenith - math.pi * 0.52) / (math.pi * 0.48)
            prog = min(1.0, max(0.0, prog))
            r_base = 2.2 * (1.0 - 0.45 * (prog ** 1.3))
            z_base = -0.50 * (prog ** 0.85)

        horiz = Vector((x, y))
        if horiz.length > 1e-6:
            horiz.normalize()
        else:
            horiz = Vector((1.0, 0.0))

        r_final = max(0.1, r_base + lobe)
        pz = z_base + lobe * 0.2

        v.co = Vector((horiz.x * r_final, horiz.y * r_final, pz))

    bm.verts.ensure_lookup_table()
    bm.normal_update()

    # ---------------------------------------------------------
    # 3. Generate Corallite Seed Centers Across Dome
    # ---------------------------------------------------------
    dome_verts = [v.co.copy() for v in bm.verts if v.co.z > -0.3]
    random.shuffle(dome_verts)
    cell_centers = dome_verts[:420]

    # Lloyd-style distance relaxation for natural corallite density
    for _ in range(2):
        kd_seed = mathutils.kdtree.KDTree(len(cell_centers))
        for idx, c in enumerate(cell_centers):
            kd_seed.insert(c, idx)
        kd_seed.balance()

        relaxed = []
        for idx, c in enumerate(cell_centers):
            nb = kd_seed.find_n(c, 7)[1:]
            if nb:
                avg = sum((n[0] for n in nb), Vector((0, 0, 0))) / len(nb)
                c_new = c + (c - avg) * 0.25
                relaxed.append(c_new)
            else:
                relaxed.append(c)
        cell_centers = relaxed

    # Build spatial index for cellular distance fields
    kd_cells = mathutils.kdtree.KDTree(len(cell_centers))
    for idx, c in enumerate(cell_centers):
        kd_cells.insert(c, idx)
    kd_cells.balance()

    # ---------------------------------------------------------
    # 4. Deep Cellular Pits, Sharp Ridges & Radial Septa Sculpting
    # ---------------------------------------------------------
    bm.verts.ensure_lookup_table()
    bm.normal_update()

    for v in bm.verts:
        co = v.co.copy()
        norm = v.normal.copy()
        if norm.length < 1e-5:
            continue
        norm.normalize()

        # Find 2 nearest cell seeds
        near = kd_cells.find_n(co, 2)
        if len(near) < 2:
            continue

        c1, idx1, d1 = near[0]
        c2, idx2, d2 = near[1]

        # Voronoi boundary parameter (d2 - d1 is zero along the inter-cell ridge wall)
        w = d2 - d1
        cell_noise = organic_noise(c1 * 1.5)

        # Deep profile parameters scaled for clear relief
        local_ridge = 0.16 + 0.04 * cell_noise
        local_pit = 0.25 + 0.05 * cell_noise

        # Ridge factor: sharp peak along Voronoi cell boundaries
        ridge_factor = math.exp(-((w / 0.038) ** 2))

        # Pit factor: deep concave floor depression towards center of each cell
        pit_radius = 0.18
        r_norm = min(1.0, d1 / pit_radius)
        pit_factor = (1.0 - r_norm ** 2) ** 2

        # Radial septa blades radiating down the inner walls of each corallite cup
        v_rel = co - c1
        norm_c = c1.normalized()
        if abs(norm_c.z) < 0.9:
            u_tan = Vector((-norm_c.y, norm_c.x, 0.0)).normalized()
        else:
            u_tan = Vector((1.0, 0.0, 0.0))
        v_tan = norm_c.cross(u_tan).normalized()

        x_loc = v_rel.dot(u_tan)
        y_loc = v_rel.dot(v_tan)
        angle = math.atan2(y_loc, x_loc)

        num_septa = 12 + (idx1 % 3) * 2
        septa_wave = math.cos(num_septa * angle)
        septa_blade = math.pow(max(0.0, septa_wave), 1.6)
        septa_mask = (1.0 - r_norm ** 2) * r_norm * 2.2
        septa_factor = septa_blade * septa_mask * 0.045

        # Fine calcified porosity texture
        fine_noise = 0.008 * organic_noise(co * 12.0)

        # Smooth fade towards the undercut stem
        fade = max(0.0, min(1.0, (co.z + 0.45) / 0.4))

        displacement = (local_ridge * ridge_factor - local_pit * pit_factor + septa_factor + fine_noise) * fade

        v.co = co + norm * displacement

    bm.normal_update()

    # ---------------------------------------------------------
    # 5. Mesh Finalization & Subdivision Setup
    # ---------------------------------------------------------
    mesh = bpy.data.meshes.new("Coral_Dome_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    coral_obj = bpy.data.objects.new("Coral_Structure", mesh)
    bpy.context.collection.objects.link(coral_obj)

    # Smooth shading across all faces
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision Surface modifier for smooth, sharp organic curves
    subsurf = coral_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    coral_obj.location = (0, 0, 0)

create_coral_dome()