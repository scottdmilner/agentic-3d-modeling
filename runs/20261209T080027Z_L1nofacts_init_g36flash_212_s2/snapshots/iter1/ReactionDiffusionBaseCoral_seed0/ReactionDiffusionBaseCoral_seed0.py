import bpy
import bmesh
import mathutils
from mathutils import Vector
import math
import random

def create_coral_dome():
    # ---------------------------------------------------------
    # 0. Clear Existing Scene Geometry
    # ---------------------------------------------------------
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

    random.seed(42)

    # ---------------------------------------------------------
    # 1. Base Mesh Creation (High Resolution Icosphere)
    # ---------------------------------------------------------
    bm = bmesh.new()
    # Level 6 icosphere provides ~40,962 vertices for fine cellular detail
    bmesh.ops.create_icosphere(bm, subdivisions=6, radius=1.0)
    bm.verts.ensure_lookup_table()

    # Parametric function to deform unit sphere into cohesive hemispherical coral dome
    def dome_transform(v_co):
        x, y, z = v_co.x, v_co.y, v_co.z
        if z >= 0.0:
            # Rounded hemispherical dome profile
            r_scale = 2.0
            z_scale = 1.85
            
            # Gentle macro-lobe variation for natural organic character
            macro_noise = 0.04 * math.sin(x * 3.0 + y * 2.5) * math.cos(z * 3.0)
            
            rad = math.sqrt(x * x + y * y)
            dome_z = z_scale * math.sqrt(max(0.0, 1.0 - 0.72 * rad * rad))
            
            px = x * r_scale * (1.0 + macro_noise)
            py = y * r_scale * (1.0 + macro_noise)
            pz = (z * 0.35 + dome_z * 0.85) * (1.0 + macro_noise * 0.5)
            return Vector((px, py, pz))
        else:
            # Undercut base tapering inward to generate shadow region beneath
            depth = abs(z)
            taper = max(0.42, 1.0 - depth * 1.7)
            macro_noise = 0.03 * math.sin(x * 4.0 + y * 4.0)
            
            px = x * 2.0 * taper * (1.0 + macro_noise)
            py = y * 2.0 * taper * (1.0 + macro_noise)
            pz = z * 0.65
            return Vector((px, py, pz))

    # Deform base icosphere to dome geometry
    for v in bm.verts:
        v.co = dome_transform(v.co.normalized())

    bm.verts.ensure_lookup_table()
    bm.normal_update()

    # ---------------------------------------------------------
    # 2. Cell Seed Generation & Relaxation
    # ---------------------------------------------------------
    seeds_unit = []
    num_cells = 440
    
    # Fibonacci spiral distribution across upper dome hemisphere
    phi = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(num_cells):
        z_val = 1.0 - (i / float(num_cells - 1)) * 0.92
        radius_at_z = math.sqrt(max(0.0, 1.0 - z_val * z_val))
        theta = phi * i
        x_val = math.cos(theta) * radius_at_z
        y_val = math.sin(theta) * radius_at_z
        seeds_unit.append(Vector((x_val, y_val, z_val)))

    # Lloyd distance relaxation for uniform corallite cell layout
    for _ in range(3):
        kd_temp = mathutils.kdtree.KDTree(len(seeds_unit))
        for idx, s in enumerate(seeds_unit):
            kd_temp.insert(s, idx)
        kd_temp.balance()

        relaxed = []
        for s in seeds_unit:
            nb = kd_temp.find_n(s, 7)[1:]
            avg = sum((n[0] for n in nb), Vector((0, 0, 0))) / len(nb)
            diff = s - avg
            s_new = (s + diff * 0.22).normalized()
            if s_new.z < 0.04:
                s_new.z = 0.04
                s_new.normalize()
            relaxed.append(s_new)
        seeds_unit = relaxed

    # Map unit seeds to dome surface
    cell_centers = [dome_transform(s) for s in seeds_unit]

    # Build KDTree index for cell queries
    kd_cells = mathutils.kdtree.KDTree(len(cell_centers))
    for idx, c in enumerate(cell_centers):
        kd_cells.insert(c, idx)
    kd_cells.balance()

    # ---------------------------------------------------------
    # 3. Sculpt Deep Concave Cells, Raised Crests & Septa Ribs
    # ---------------------------------------------------------
    for v in bm.verts:
        co = v.co.copy()
        norm = v.normal.copy()
        if norm.length < 1e-5:
            continue
        norm.normalize()

        # Query nearest 2 cell centers
        near = kd_cells.find_n(co, 2)
        if len(near) < 2:
            continue

        c1, idx1, d1 = near[0]
        c2, idx2, d2 = near[1]

        # Voronoi boundary parameter (0 at cell wall crest)
        w = d2 - d1

        # A. Raised Interconnecting Ridge Wall (peaks sharply along cell boundaries)
        ridge_factor = math.exp(-((w / 0.034) ** 1.8))
        ridge_height = 0.15 * ridge_factor

        # B. Deeply Pitted Concave Pit Floor (depresses deeply at cell center)
        r_norm = min(1.0, d1 / 0.16)
        pit_factor = (1.0 - r_norm ** 2) ** 2
        pit_depth = -0.22 * pit_factor

        # C. Radial Septa Ribs lining inner pit walls
        v_rel = co - c1
        n_c = c1.normalized()
        if abs(n_c.z) < 0.9:
            u_tan = Vector((-n_c.y, n_c.x, 0.0)).normalized()
        else:
            u_tan = Vector((1.0, 0.0, 0.0))
        v_tan = n_c.cross(u_tan).normalized()

        angle = math.atan2(v_rel.dot(v_tan), v_rel.dot(u_tan))
        num_septa = 12 + (idx1 % 3) * 2
        septa_profile = math.cos(num_septa * angle)
        septa_factor = septa_profile * 0.024 * (1.0 - r_norm ** 2) * (d1 / 0.16)

        # D. Calcified Porous Micro-Texture
        x, y, z = co.x, co.y, co.z
        micro_noise = 0.011 * (math.sin(x * 38.0 + y * 28.0) * math.cos(z * 32.0) +
                               0.5 * math.sin(y * 75.0) * math.cos(x * 65.0))

        # Fade displacement near bottom rim for smooth transition to base
        fade = max(0.0, min(1.0, (co.z + 0.15) / 0.4))

        total_disp = (ridge_height + pit_depth + septa_factor + micro_noise) * fade

        v.co = co + norm * total_disp

    # Recompute vertex normals for accurate geometric shading
    bm.normal_update()

    # ---------------------------------------------------------
    # 4. Final Object Creation & Modifiers
    # ---------------------------------------------------------
    mesh = bpy.data.meshes.new("Coral_Dome_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    coral_obj = bpy.data.objects.new("Coral_Structure", mesh)
    bpy.context.collection.objects.link(coral_obj)

    # Enable smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision modifier to render crisp organic cell contours
    subsurf = coral_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 1

    coral_obj.location = (0, 0, 0)

create_coral_dome()
