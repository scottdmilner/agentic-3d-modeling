import bpy
import bmesh
import mathutils
from mathutils import Vector
import math
import random

def organic_noise(p):
    """Deterministic, smooth organic noise constructed from multi-frequency harmonics."""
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
    # 1. Base Spherical Mesh Creation (High Resolution for Pits)
    # ---------------------------------------------------------
    bm = bmesh.new()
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

        # Organic macro-lobe shape distortion
        lobe = 0.15 * organic_noise(d * 1.8) + 0.05 * organic_noise(d * 4.2)

        # Radial and height profiles for classic coral dome structure
        if zenith <= math.pi * 0.52:
            prog = zenith / (math.pi * 0.52)
            r_base = 2.2 * math.sin(prog * (math.pi / 2)) ** 0.65
            z_base = 1.7 * math.cos(prog * (math.pi / 2))
        else:
            # Undercut curving inward towards the base to generate shadow region beneath
            prog = (zenith - math.pi * 0.52) / (math.pi * 0.48)
            prog = min(1.0, max(0.0, prog))
            r_base = 2.2 * (1.0 - 0.42 * (prog ** 1.3))
            z_base = -0.45 * (prog ** 0.85)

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
    # 3. Generate Cellular Seed Centers Across Dome
    # ---------------------------------------------------------
    dome_verts = [v.co.copy() for v in bm.verts if v.co.z > -0.25]
    random.shuffle(dome_verts)
    num_cells = 320
    cell_centers = dome_verts[:num_cells]

    # Lloyd relaxation for even distribution of cell centers
    for _ in range(3):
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

    # Build spatial index for Voronoi cellular distance fields
    kd_cells = mathutils.kdtree.KDTree(len(cell_centers))
    for idx, c in enumerate(cell_centers):
        kd_cells.insert(c, idx)
    kd_cells.balance()

    # ---------------------------------------------------------
    # 4. Sculpt Deeply Pitted Cells & Raised Sharp Interconnecting Ridges
    # ---------------------------------------------------------
    bm.verts.ensure_lookup_table()
    bm.normal_update()

    for v in bm.verts:
        co = v.co.copy()
        norm = v.normal.copy()
        if norm.length < 1e-5:
            continue
        norm.normalize()

        # Fade displacement near bottom undercut rim
        fade = max(0.0, min(1.0, (co.z + 0.35) / 0.4))
        if fade <= 0:
            continue

        # Find 2 nearest cell centers for Voronoi calculation
        near = kd_cells.find_n(co, 2)
        if len(near) < 2:
            continue

        c1, idx1, d1 = near[0]
        c2, idx2, d2 = near[1]

        # Voronoi boundary distance parameter (w -> 0 at boundary)
        w = d2 - d1

        # Multi-scale organic variation per cell
        cell_noise = organic_noise(c1 * 1.5)
        
        # Deep pit displacement depth and pronounced ridge height
        pit_depth_max = 0.24 + 0.06 * cell_noise
        ridge_height_max = 0.16 + 0.04 * cell_noise

        # Sharp interconnecting ridge profile at cell boundaries
        ridge_factor = math.exp(-((w / 0.042) ** 1.6))

        # Deep concave pit bowl profile centered at each cell
        r_cell_est = (d1 + d2) * 0.5
        u = min(1.0, d1 / max(0.04, r_cell_est * 0.88))
        pit_factor = (1.0 - u ** 2.0) ** 1.5

        # Radial septa plates (internal ribs radiating inside each cell pit)
        v_rel = co - c1
        if abs(norm.z) < 0.9:
            u_tan = Vector((-norm.y, norm.x, 0.0)).normalized()
        else:
            u_tan = Vector((1.0, 0.0, 0.0))
        v_tan = norm.cross(u_tan).normalized()

        angle = math.atan2(v_rel.dot(v_tan), v_rel.dot(u_tan))
        num_septa = 12 + (idx1 % 3) * 2
        septa_weight = math.sin(u * math.pi)
        septa_factor = math.cos(num_septa * angle) * septa_weight * 0.035

        # Combined displacement along surface normal
        displacement = (ridge_height_max * ridge_factor - pit_depth_max * pit_factor + septa_factor) * fade

        v.co = co + norm * displacement

    bm.normal_update()

    # ---------------------------------------------------------
    # 5. Object & Modifier Pipeline Setup
    # ---------------------------------------------------------
    mesh = bpy.data.meshes.new("Coral_Dome_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    coral_obj = bpy.data.objects.new("Coral_Structure", mesh)
    bpy.context.collection.objects.link(coral_obj)

    # Enable smooth shading across all polygons
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision modifier to smooth pit walls and ridge crests cleanly
    subsurf = coral_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Micro-porous organic displacement texture
    porous_tex = bpy.data.textures.new(name="MicroPores_Tex", type='CLOUDS')
    porous_tex.noise_scale = 0.03
    porous_tex.noise_depth = 4

    displace = coral_obj.modifiers.new(name="MicroPores", type='DISPLACE')
    displace.texture = porous_tex
    displace.strength = 0.008
    displace.mid_level = 0.5

    coral_obj.location = (0, 0, 0)

create_coral_dome()