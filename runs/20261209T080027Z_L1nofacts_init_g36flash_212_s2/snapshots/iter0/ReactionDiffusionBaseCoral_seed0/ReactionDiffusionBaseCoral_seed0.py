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
    # 1. Base Spherical Mesh Creation
    # ---------------------------------------------------------
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.0)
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
        lobe = 0.14 * organic_noise(d * 1.8) + 0.05 * organic_noise(d * 4.2)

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
    dome_verts = [v.co.copy() for v in bm.verts if v.co.z > -0.3]
    random.shuffle(dome_verts)
    cell_centers = dome_verts[:480]

    # Lloyd-style distance relaxation for natural, organic cell size uniformity
    for _ in range(2):
        kd_seed = mathutils.kdtree.KDTree(len(cell_centers))
        for idx, c in enumerate(cell_centers):
            kd_seed.insert(c, idx)
        kd_seed.balance()

        relaxed = []
        for idx, c in enumerate(cell_centers):
            nb = kd_seed.find_n(c, 6)[1:]
            if nb:
                avg = sum((n[0] for n in nb), Vector((0, 0, 0))) / len(nb)
                c_new = c + (c - avg) * 0.2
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
    # 4. Sculpt Concave Pits, Interconnecting Ridges & Septa
    # ---------------------------------------------------------
    bm.verts.ensure_lookup_table()
    bm.normal_update()

    r_avg_cell = 0.135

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

        # Voronoi boundary parameter (difference between 1st and 2nd nearest)
        w = d2 - d1

        # Multi-scale noise variation per cell
        cell_noise = organic_noise(c1 * 1.8)
        pit_depth_max = 0.075 + 0.025 * cell_noise
        ridge_height_max = 0.048 + 0.015 * cell_noise

        # Interconnecting ridge profile (peaks sharply at Voronoi cell boundaries)
        ridge_factor = math.exp(-((w / 0.028) ** 2))

        # Concave pit floor profile (depresses deeply towards center of each cell)
        d_norm = min(1.0, d1 / (r_avg_cell * 1.15))
        pit_factor = (1.0 - d_norm ** 2) ** 2 if d_norm < 1.0 else 0.0

        # Radial septa plates radiating within the concave corallite pits
        v_rel = co - c1
        if abs(norm.z) < 0.9:
            u_tan = Vector((-norm.y, norm.x, 0.0)).normalized()
        else:
            u_tan = Vector((1.0, 0.0, 0.0))
        v_tan = norm.cross(u_tan).normalized()

        angle = math.atan2(v_rel.dot(v_tan), v_rel.dot(u_tan))
        num_septa = 10 + (idx1 % 4) * 2
        septa_factor = math.cos(num_septa * angle) * pit_factor * 0.012

        # Transition smoothly to base rim
        fade = max(0.0, min(1.0, (co.z + 0.4) / 0.35))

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

    # Enable smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision modifier for smooth organic corallite curvature
    subsurf = coral_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Micro-porous surface texture displacement
    porous_tex = bpy.data.textures.new(name="MicroPores_Tex", type='CLOUDS')
    porous_tex.noise_scale = 0.04
    porous_tex.noise_depth = 4

    displace = coral_obj.modifiers.new(name="MicroPores", type='DISPLACE')
    displace.texture = porous_tex
    displace.strength = 0.012
    displace.mid_level = 0.5

    # ---------------------------------------------------------
    # 6. Coral Surface Material Configuration
    # ---------------------------------------------------------
    mat = bpy.data.materials.new(name="Organic_Coral_White")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")

    if bsdf:
        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = (0.95, 0.93, 0.89, 1.0)
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = 0.42
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.22
        elif "Subsurface" in bsdf.inputs:
            bsdf.inputs["Subsurface"].default_value = 0.22

    coral_obj.data.materials.append(mat)
    coral_obj.location = (0, 0, 0)

create_coral_dome()