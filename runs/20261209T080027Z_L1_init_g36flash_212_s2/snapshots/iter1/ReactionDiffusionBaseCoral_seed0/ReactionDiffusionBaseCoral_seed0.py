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
    # 1. Base Spherical Mesh Creation (High Density)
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

        # Organic macro lobe shape distortion
        lobe = 0.12 * organic_noise(d * 2.0) + 0.04 * organic_noise(d * 5.0)

        # Profile for coral dome structure
        if zenith <= math.pi * 0.52:
            prog = zenith / (math.pi * 0.52)
            r_base = 2.0 * math.sin(prog * (math.pi / 2)) ** 0.65
            z_base = 1.5 * math.cos(prog * (math.pi / 2))
        else:
            # Undercut curving inward towards the base to generate shadow region beneath
            prog = (zenith - math.pi * 0.52) / (math.pi * 0.48)
            prog = min(1.0, max(0.0, prog))
            r_base = 2.0 * (1.0 - 0.40 * (prog ** 1.3))
            z_base = -0.42 * (prog ** 0.85)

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
    dome_verts = [v.co.copy() for v in bm.verts if v.co.z > -0.2]
    random.shuffle(dome_verts)
    
    num_cells = 320
    cell_centers = dome_verts[:num_cells]

    # Relaxation pass for natural, uniform cell distribution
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

    # Build spatial index for cellular distance calculations
    kd_cells = mathutils.kdtree.KDTree(len(cell_centers))
    for idx, c in enumerate(cell_centers):
        kd_cells.insert(c, idx)
    kd_cells.balance()

    # Per-cell anatomical variation properties
    cell_props = []
    for i in range(len(cell_centers)):
        cell_props.append({
            'num_septa': random.choice([8, 10, 12, 14, 16]),
            'depth_mult': random.uniform(0.85, 1.25),
            'phase': random.uniform(0, math.pi * 2)
        })

    # ---------------------------------------------------------
    # 4. Sculpt Deep Pitted Cells, Interconnecting Ridges & Septa
    # ---------------------------------------------------------
    bm.verts.ensure_lookup_table()
    bm.normal_update()

    for v in bm.verts:
        co = v.co.copy()
        norm = v.normal.copy()
        if norm.length < 1e-5:
            continue
        norm.normalize()

        # Find 2 nearest cell centers
        near = kd_cells.find_n(co, 2)
        if len(near) < 2:
            continue

        c1, idx1, d1 = near[0]
        c2, idx2, d2 = near[1]
        prop1 = cell_props[idx1]

        # Voronoi boundary parameter (distance difference between 1st and 2nd cell center)
        w = d2 - d1

        # Multi-scale noise overlays
        n_macro = organic_noise(co * 1.5)
        n_micro = organic_noise(co * 6.0) * 0.3

        # Deep displacement parameters for pronounced corallite cellular structures
        base_pit_depth = (0.24 + 0.06 * n_macro) * prop1['depth_mult']
        base_ridge_height = 0.17 + 0.04 * n_macro

        # Raised interconnecting organic ridges peaking along Voronoi cell boundaries
        ridge_factor = math.exp(-((w / 0.045) ** 1.8))
        ridge_disp = base_ridge_height * ridge_factor

        # Deeply pitted concave bowl profiles inside each corallite cell
        r_cell = (d1 + d2) * 0.5
        d_norm = min(1.0, d1 / max(0.001, r_cell * 0.92))
        pit_factor = (1.0 - d_norm ** 1.8) ** 2 if d_norm < 1.0 else 0.0
        pit_disp = -base_pit_depth * pit_factor

        # Internal radial septa (ribs) within each concave pit
        v_rel = co - c1
        v_proj = v_rel - norm * v_rel.dot(norm)
        if v_proj.length > 1e-5:
            v_proj.normalize()
            ref_tan = Vector((1.0, 0.0, 0.0))
            if abs(norm.dot(ref_tan)) > 0.9:
                ref_tan = Vector((0.0, 1.0, 0.0))
            tan_x = norm.cross(ref_tan).normalized()
            tan_y = norm.cross(tan_x).normalized()
            
            angle = math.atan2(v_proj.dot(tan_y), v_proj.dot(tan_x)) + prop1['phase']
            
            num_septa = prop1['num_septa']
            septa_radial_profile = math.sin(math.pi * d_norm)
            septa_pattern = (math.cos(num_septa * angle) * 0.5 + 0.5) ** 1.5
            septa_disp = 0.07 * septa_pattern * septa_radial_profile * (1.0 - ridge_factor * 0.5)
        else:
            septa_disp = 0.0

        # Micro surface irregularity
        micro_disp = n_micro * 0.025

        # Smooth transition to base undercut rim
        fade = max(0.0, min(1.0, (co.z + 0.35) / 0.4))
        fade = fade * fade

        total_disp = (ridge_disp + pit_disp + septa_disp + micro_disp) * fade
        v.co = co + norm * total_disp

    bm.normal_update()

    # ---------------------------------------------------------
    # 5. Object & Modifier Pipeline Setup
    # ---------------------------------------------------------
    mesh = bpy.data.meshes.new("Coral_Dome_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    coral_obj = bpy.data.objects.new("Coral_Structure", mesh)
    bpy.context.collection.objects.link(coral_obj)

    # Enable smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision modifier to render crisp organic cellular curvature
    subsurf = coral_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    coral_obj.location = (0, 0, 0)

create_coral_dome()
