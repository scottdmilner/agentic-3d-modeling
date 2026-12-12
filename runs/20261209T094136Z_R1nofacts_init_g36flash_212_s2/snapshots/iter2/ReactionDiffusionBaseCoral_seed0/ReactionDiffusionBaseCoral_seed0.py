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

def dome_surface_point(phi, theta):
    """
    Parametric shape function for the organic coral dome with undercut base.
    phi: zenith angle [0, pi] (0 at top apex, pi/2 at equator, >pi/2 at undercut)
    theta: azimuth angle [0, 2*pi]
    """
    sin_p = math.sin(phi)
    cos_p = math.cos(phi)
    dir_vec = Vector((sin_p * math.cos(theta), sin_p * math.sin(theta), cos_p))

    # Organic macro-lobe distortion
    lobe = 0.12 * organic_noise(dir_vec * 1.8) + 0.04 * organic_noise(dir_vec * 4.5)

    if phi <= math.pi * 0.52:
        # Top dome profile - smoothly approaches apex at phi=0
        prog = phi / (math.pi * 0.52)
        r_base = 2.2 * (math.sin(prog * (math.pi / 2)) ** 0.75)
        z_base = 1.65 * math.cos(prog * (math.pi / 2))
    else:
        # Undercut curving inward towards base to generate strong bottom shadow
        prog = (phi - math.pi * 0.52) / (math.pi * 0.48)
        prog = min(1.0, max(0.0, prog))
        r_base = 2.2 * (1.0 - 0.38 * (prog ** 1.3))
        z_base = -0.45 * (prog ** 0.85)

    r_final = max(0.0, r_base + lobe * sin_p)
    pz = z_base + lobe * 0.25

    return Vector((r_final * math.cos(theta), r_final * math.sin(theta), pz))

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
    # 2. Deform Icosphere into Organic Dome Structure
    # ---------------------------------------------------------
    for v in bm.verts:
        p = v.co.normalized()
        phi = math.acos(max(-1.0, min(1.0, p.z)))
        theta = math.atan2(p.y, p.x)
        v.co = dome_surface_point(phi, theta)

    bm.verts.ensure_lookup_table()
    bm.normal_update()

    # ---------------------------------------------------------
    # 3. Generate Fibonacci Cell Seeds Across Top Dome & Sides
    # ---------------------------------------------------------
    num_seeds = 520
    golden_ratio = (1.0 + 5.0 ** 0.5) / 2.0
    cell_centers = []

    for i in range(num_seeds):
        # Evenly map Fibonacci index across upper dome and undercut (z_frac 1.0 to -0.25)
        z_frac = 1.0 - (i / float(num_seeds - 1)) * 1.25
        z_frac = max(-0.99, min(0.99, z_frac))
        phi = math.acos(z_frac)
        theta = 2.0 * math.pi * i / golden_ratio
        
        seed_pt = dome_surface_point(phi, theta)
        cell_centers.append(seed_pt)

    # Lloyd-style distance relaxation for natural cellular spacing
    for _ in range(2):
        kd_seed = mathutils.kdtree.KDTree(len(cell_centers))
        for idx, c in enumerate(cell_centers):
            kd_seed.insert(c, idx)
        kd_seed.balance()

        relaxed = []
        for idx, c in enumerate(cell_centers):
            neighbors = kd_seed.find_n(c, 7)[1:]
            if neighbors:
                avg_nb = sum((n[0] for n in neighbors), Vector((0, 0, 0))) / len(neighbors)
                c_new = c + (c - avg_nb) * 0.22
                relaxed.append(c_new)
            else:
                relaxed.append(c)
        cell_centers = relaxed

    # Spatial tree for cellular displacement lookup
    kd_cells = mathutils.kdtree.KDTree(len(cell_centers))
    for idx, c in enumerate(cell_centers):
        kd_cells.insert(c, idx)
    kd_cells.balance()

    # ---------------------------------------------------------
    # 4. Sculpt Deep Concave Pits, Defined Ridges & Septa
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

        # Voronoi boundary parameters
        w = d2 - d1  # distance to cell wall (0 at wall)
        u = d1 / max(1e-5, d1 + d2 * 0.5)  # normalized radius inside cell (0 at center, ~1 at rim)

        # Multi-scale noise per cell
        cell_noise = organic_noise(c1 * 2.0)
        pit_depth_max = 0.20 + 0.05 * cell_noise     # Deep concave cavity displacement
        ridge_height_max = 0.09 + 0.02 * cell_noise  # Sharp raised ridge displacement

        # Deep concave pit floor profile (depresses deeply towards center of each cell)
        pit_factor = math.cos(min(1.0, u * 1.1) * (math.pi / 2.0)) ** 1.6

        # Defined narrow interconnecting ridge profile (peaks sharply at Voronoi cell boundaries)
        ridge_factor = math.exp(-((w / 0.038) ** 2))

        # Radial septa plates radiating inside the concave corallite pits
        v_rel = co - c1
        if abs(norm.z) < 0.95:
            u_tan = Vector((-norm.y, norm.x, 0.0)).normalized()
        else:
            u_tan = Vector((1.0, 0.0, 0.0))
        v_tan = norm.cross(u_tan).normalized()

        angle = math.atan2(v_rel.dot(v_tan), v_rel.dot(u_tan))
        num_septa = 12 + (idx1 % 5) * 2
        septa_factor = math.cos(num_septa * angle) * pit_factor * 0.022

        # Smooth transition to base rim
        fade = max(0.0, min(1.0, (co.z + 0.45) / 0.35))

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

    # Subdivision modifier for crisp, smooth organic cellular curvature
    subsurf = coral_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Micro-porous surface texture displacement
    porous_tex = bpy.data.textures.new(name="MicroPores_Tex", type='CLOUDS')
    porous_tex.noise_scale = 0.03
    porous_tex.noise_depth = 4

    displace = coral_obj.modifiers.new(name="MicroPores", type='DISPLACE')
    displace.texture = porous_tex
    displace.strength = 0.015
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