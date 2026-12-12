import bpy
import bmesh
import mathutils
from mathutils import Vector
import math
import random

def organic_noise(p):
    """Deterministic multi-frequency organic noise."""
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
    # 1. High-Density Base Sphere Creation
    # ---------------------------------------------------------
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=6, radius=1.0)
    bm.verts.ensure_lookup_table()

    # ---------------------------------------------------------
    # 2. Deform Icosphere into Organic Dome with Undercut Base
    # ---------------------------------------------------------
    for v in bm.verts:
        d = v.co.normalized()
        x, y, z = d.x, d.y, d.z
        zenith = math.acos(max(-1.0, min(1.0, z)))

        # Organic macro-lobe distortion on the base dome
        lobe = 0.16 * organic_noise(d * 1.6) + 0.05 * organic_noise(d * 3.8)

        if zenith <= math.pi * 0.5:
            prog = zenith / (math.pi * 0.5)
            r_base = 2.2 * math.sin(prog * (math.pi / 2)) ** 0.65
            z_base = 1.6 * math.cos(prog * (math.pi / 2))
        else:
            # Undercut curving inward at base for shadow overhang
            prog = (zenith - math.pi * 0.5) / (math.pi * 0.5)
            prog = min(1.0, max(0.0, prog))
            r_base = 2.2 * (1.0 - 0.38 * (prog ** 1.2))
            z_base = -0.42 * (prog ** 0.85)

        horiz = Vector((x, y))
        if horiz.length > 1e-6:
            horiz.normalize()
        else:
            horiz = Vector((1.0, 0.0))

        r_final = max(0.1, r_base + lobe)
        pz = z_base + lobe * 0.25

        v.co = Vector((horiz.x * r_final, horiz.y * r_final, pz))

    bm.verts.ensure_lookup_table()
    bm.normal_update()

    # ---------------------------------------------------------
    # 3. Generate Evenly Distributed Cell Seed Centers
    # ---------------------------------------------------------
    num_cells = 420
    cell_centers = []
    golden_ratio = (1.0 + 5.0 ** 0.5) / 2.0

    for i in range(num_cells):
        z_frac = 1.0 - (i / float(num_cells - 1)) * 1.22
        r_slice = math.sqrt(max(0.0, 1.0 - z_frac ** 2))
        theta = 2.0 * math.pi * i / golden_ratio

        x = r_slice * math.cos(theta) * 2.1
        y = r_slice * math.sin(theta) * 2.1
        z = z_frac * 1.5

        p = Vector((x, y, z))
        jitter = Vector((
            organic_noise(p * 0.7),
            organic_noise(p * 0.7 + Vector((12, 5, 8))),
            organic_noise(p * 0.7 + Vector((3, 19, 11)))
        )) * 0.12
        cell_centers.append(p + jitter)

    # Spatial KDTree for cellular distance fields
    kd_cells = mathutils.kdtree.KDTree(len(cell_centers))
    for idx, c in enumerate(cell_centers):
        kd_cells.insert(c, idx)
    kd_cells.balance()

    # Pre-calculate tangent basis for radiating septa inside corallite pits
    cell_tangents = []
    for c in cell_centers:
        n = c.normalized()
        if abs(n.z) < 0.85:
            u = Vector((-n.y, n.x, 0.0)).normalized()
        else:
            u = Vector((1.0, 0.0, 0.0))
        v_tan = n.cross(u).normalized()
        cell_tangents.append((u, v_tan))

    # ---------------------------------------------------------
    # 4. Sculpt Deeply Pitted Cells & Sharp Interconnecting Ridges
    # ---------------------------------------------------------
    r_avg_cell = 0.18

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

        cell_n = organic_noise(c1 * 1.5)

        # A) Deep concave cell pit floor
        d_norm = min(1.0, d1 / (r_avg_cell * 1.1))
        pit_factor = (1.0 - d_norm ** 2) ** 1.8 if d_norm < 1.0 else 0.0
        pit_depth = 0.22 + 0.04 * cell_n
        pit_disp = -pit_depth * pit_factor

        # B) Sharp interconnecting wall ridges (Voronoi boundaries)
        w = d2 - d1
        ridge_w = 0.055
        ridge_factor = max(0.0, 1.0 - (w / ridge_w)) ** 2.2 if w < ridge_w else 0.0
        ridge_height = 0.15 + 0.03 * cell_n
        ridge_disp = ridge_height * ridge_factor

        # C) Radiating septa plates inside cell pits
        v_rel = co - c1
        u_tan, v_tan = cell_tangents[idx1]
        local_x = v_rel.dot(u_tan)
        local_y = v_rel.dot(v_tan)
        angle = math.atan2(local_y, local_x)

        num_septa = 12 + (idx1 % 3) * 2
        septa_blade = max(0.0, math.cos(num_septa * angle)) ** 4.0
        septa_mask = (d1 / r_avg_cell) * max(0.0, 1.0 - (d1 / (r_avg_cell * 1.15)))
        septa_disp = 0.04 * septa_blade * septa_mask

        # D) Micro-porous surface texture
        micro_tex = 0.012 * math.sin(co.x * 28.0 + co.y * 28.0) * math.cos(co.z * 28.0)

        # Smooth taper towards base rim
        fade = max(0.0, min(1.0, (co.z + 0.35) / 0.45))

        total_disp = (pit_disp + ridge_disp + septa_disp + micro_tex) * fade
        v.co = co + norm * total_disp

    bm.normal_update()

    # ---------------------------------------------------------
    # 5. Build Final Object & Modifier Setup
    # ---------------------------------------------------------
    mesh = bpy.data.meshes.new("Coral_Dome_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    coral_obj = bpy.data.objects.new("Coral_Structure", mesh)
    bpy.context.collection.objects.link(coral_obj)

    # Set smooth shading across faces
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision modifier for organic curvature transitions
    subsurf = coral_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 1

    coral_obj.location = (0, 0, 0)

create_coral_dome()