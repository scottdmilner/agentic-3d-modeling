import bpy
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
    # 1. Base Mesh Creation (Quad Sphere Topology)
    # Start with a cube and subdivide it for 100% pure quad topology
    # ---------------------------------------------------------
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, 0, 0))
    coral_obj = bpy.context.active_object
    coral_obj.name = "Coral_Structure"

    # Dense quad subdivision (6144 quads, zero triangles/n-gons, no high-valence poles)
    submod = coral_obj.modifiers.new(name="Initial_Subdiv", type='SUBSURF')
    submod.levels = 5
    submod.render_levels = 5
    bpy.ops.object.modifier_apply(modifier=submod.name)

    mesh = coral_obj.data

    # ---------------------------------------------------------
    # 2. Deform Quad Mesh into Organic Dome with Undercut Base
    # ---------------------------------------------------------
    for v in mesh.vertices:
        p = v.co.copy()
        d = p.normalized()

        zenith = math.acos(max(-1.0, min(1.0, d.z)))

        # Organic macro-lobe shape distortion
        macro = 0.12 * organic_noise(d * 1.6) + 0.04 * organic_noise(d * 4.0)

        # Radial and height profiles for classic coral dome structure
        if zenith <= math.pi * 0.52:
            prog = zenith / (math.pi * 0.52)
            r_base = 2.0 * math.sin(prog * (math.pi / 2)) ** 0.65
            z_base = 1.5 * math.cos(prog * (math.pi / 2))
        else:
            # Undercut curving inward towards the base to generate shadow region beneath
            prog = (zenith - math.pi * 0.52) / (math.pi * 0.48)
            prog = min(1.0, max(0.0, prog))
            r_base = 2.0 * (1.0 - 0.42 * (prog ** 1.3))
            z_base = -0.45 * (prog ** 0.85)

        horiz = Vector((d.x, d.y))
        if horiz.length > 1e-6:
            horiz.normalize()
        else:
            horiz = Vector((1.0, 0.0))

        r_final = max(0.1, r_base + macro)
        z_final = z_base + macro * 0.25

        v.co = Vector((horiz.x * r_final, horiz.y * r_final, z_final))

    mesh.update()

    # ---------------------------------------------------------
    # 3. Generate Cellular Seed Centers Across Dome Surface
    # ---------------------------------------------------------
    upper_coords = [v.co.copy() for v in mesh.vertices if v.co.z > -0.3]
    random.shuffle(upper_coords)
    cell_centers = upper_coords[:420]

    # Lloyd-style distance relaxation for organic cell uniformity
    for _ in range(3):
        kd = mathutils.kdtree.KDTree(len(cell_centers))
        for idx, c in enumerate(cell_centers):
            kd.insert(c, idx)
        kd.balance()

        relaxed = []
        for c in cell_centers:
            neighbors = kd.find_n(c, 6)[1:]
            if neighbors:
                avg = sum((n[0] for n in neighbors), Vector((0, 0, 0))) / len(neighbors)
                c_new = c + (c - avg) * 0.25
                relaxed.append(c_new)
            else:
                relaxed.append(c)
        cell_centers = relaxed

    kd_cells = mathutils.kdtree.KDTree(len(cell_centers))
    for idx, c in enumerate(cell_centers):
        kd_cells.insert(c, idx)
    kd_cells.balance()

    # ---------------------------------------------------------
    # 4. Sculpt Deep Concave Cells, Sharp Raised Ridges & Septa
    # ---------------------------------------------------------
    mesh.update()

    for v in mesh.vertices:
        co = v.co.copy()

        # Outward normal for cellular surface displacement
        norm = v.normal.copy()
        if norm.length < 1e-5:
            norm = co.normalized()
        else:
            norm = (norm * 0.6 + co.normalized() * 0.4).normalized()

        near = kd_cells.find_n(co, 2)
        if len(near) < 2:
            continue

        c1, idx1, d1 = near[0]
        c2, idx2, d2 = near[1]

        # Voronoi boundary parameter (difference between 1st and 2nd nearest distance)
        w = d2 - d1

        # Noise variation per cell
        cell_noise = organic_noise(c1 * 1.5)
        pit_depth_max = 0.13 + 0.03 * cell_noise
        ridge_height_max = 0.08 + 0.02 * cell_noise

        # Sharp interconnecting raised ridge along Voronoi cell boundaries
        ridge_w = 0.036
        ridge_factor = math.exp(-((w / ridge_w) ** 2))
        ridge_factor = math.pow(ridge_factor, 0.85)

        # Deep concave cell pit floor (depresses deeply inward towards cell center)
        r_cell_est = 0.16
        d_norm = min(1.0, d1 / r_cell_est)
        pit_factor = (1.0 - d_norm ** 2) ** 1.8

        # Radial septa plates radiating within the concave corallite pit
        v_rel = co - c1
        if abs(norm.z) < 0.9:
            u_tan = Vector((-norm.y, norm.x, 0.0)).normalized()
        else:
            u_tan = Vector((1.0, 0.0, 0.0))
        v_tan = norm.cross(u_tan).normalized()

        angle = math.atan2(v_rel.dot(v_tan), v_rel.dot(u_tan))
        num_septa = 10 + (idx1 % 3) * 2
        septa_wave = math.cos(num_septa * angle)
        septa_factor = max(0.0, septa_wave) ** 1.5 * pit_factor * 0.028

        # Fade displacement towards the base undercut
        fade = max(0.0, min(1.0, (co.z + 0.4) / 0.35))

        displacement = (ridge_height_max * ridge_factor - pit_depth_max * pit_factor + septa_factor) * fade

        v.co = co + norm * displacement

    mesh.update()

    # ---------------------------------------------------------
    # 5. Smooth Shading & Subdivision Modifier
    # ---------------------------------------------------------
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Secondary subdivision modifier for organic curvature on carved cells
    subsurf = coral_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    coral_obj.location = (0, 0, 0)

create_coral_dome()