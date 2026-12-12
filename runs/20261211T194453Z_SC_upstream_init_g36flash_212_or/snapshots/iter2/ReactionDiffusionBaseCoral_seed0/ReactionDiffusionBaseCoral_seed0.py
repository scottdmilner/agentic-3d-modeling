import bpy
import bmesh
import mathutils
from mathutils import Vector, kdtree
import math
import random

def build_coral_dome():
    # Clear existing mesh objects
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

    random.seed(101)

    # 1. Base High-Density Icosphere
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=6, radius=1.0)
    bm.verts.ensure_lookup_table()

    # Dome base dimensions
    R_BASE = 2.2
    H_DOME = 1.5

    # Deform icosphere into a organic coral dome with undercut base
    for v in bm.verts:
        p = v.co.normalized()
        x, y, z = p.x, p.y, p.z

        # Polar angle from top pole (0 at top, pi at bottom)
        theta = math.acos(max(-1.0, min(1.0, z)))

        # Organic macro distortion
        noise_macro = 0.08 * math.sin(x * 3.5 + y * 2.1) * math.cos(z * 3.0)

        if theta <= math.pi * 0.55:
            # Main upper dome shape
            t = theta / (math.pi * 0.55)
            r_scale = R_BASE * math.sin(t * math.pi * 0.5) ** 0.8
            z_val = H_DOME * math.cos(t * math.pi * 0.5)
        else:
            # Undercut lower base creating dark shadow zone underneath
            t = (theta - math.pi * 0.55) / (math.pi * 0.45)
            t = min(1.0, max(0.0, t))
            r_scale = R_BASE * (1.0 - 0.35 * (t ** 1.2))
            z_val = -0.4 * (t ** 0.8)

        # Horizontal direction
        h_dir = Vector((x, y))
        if h_dir.length > 1e-5:
            h_dir.normalize()
        else:
            h_dir = Vector((1.0, 0.0))

        r_final = max(0.1, r_scale + noise_macro)
        v.co = Vector((h_dir.x * r_final, h_dir.y * r_final, z_val + noise_macro * 0.5))

    bm.verts.ensure_lookup_table()
    bm.normal_update()

    # 2. Generate Primary Corallite Cell Centers (Fibonacci Dome Distribution)
    N_CELLS = 220
    cell_centers = []
    golden_ratio = (1 + 5**0.5) / 2

    for i in range(N_CELLS):
        z_sample = 1.0 - (i / float(N_CELLS - 1)) * 1.15  # cover upper and mid dome
        r_sample = math.sqrt(max(0.0, 1.0 - z_sample * z_sample))
        phi = 2 * math.pi * i / golden_ratio

        cx = r_sample * math.cos(phi) * R_BASE * 1.05
        cy = r_sample * math.sin(phi) * R_BASE * 1.05
        cz = max(-0.2, z_sample * H_DOME)

        # Add minor jitter for natural organic layout
        cx += random.uniform(-0.08, 0.08)
        cy += random.uniform(-0.08, 0.08)
        cz += random.uniform(-0.05, 0.05)
        cell_centers.append(Vector((cx, cy, cz)))

    # Secondary micro-cell centers for multi-scale cellular texture
    N_MICRO = 500
    micro_centers = []
    for i in range(N_MICRO):
        z_sample = 1.0 - (i / float(N_MICRO - 1)) * 1.2
        r_sample = math.sqrt(max(0.0, 1.0 - z_sample * z_sample))
        phi = 2.3 * math.pi * i / golden_ratio
        micro_centers.append(Vector((
            r_sample * math.cos(phi) * R_BASE * 1.05,
            r_sample * math.sin(phi) * R_BASE * 1.05,
            max(-0.3, z_sample * H_DOME)
        )))

    # Spatial KD-Trees
    kd_primary = kdtree.KDTree(len(cell_centers))
    for idx, c in enumerate(cell_centers):
        kd_primary.insert(c, idx)
    kd_primary.balance()

    kd_micro = kdtree.KDTree(len(micro_centers))
    for idx, c in enumerate(micro_centers):
        kd_micro.insert(c, idx)
    kd_micro.balance()

    # 3. Sculpt Deep Pitted Cavities, Sharp Interconnecting Ridges & Internal Septa
    R_CELL_AVG = 0.32

    for v in bm.verts:
        pos = v.co.copy()
        norm = v.normal.copy()
        if norm.length < 1e-5:
            continue
        norm.normalize()

        # Primary cell query
        near = kd_primary.find_n(pos, 2)
        if len(near) < 2:
            continue

        c1, idx1, d1 = near[0]
        c2, idx2, d2 = near[1]

        # Voronoi boundary parameter (distance difference between 1st & 2nd cell centers)
        w = d2 - d1

        # Deep concave pit factor
        r_norm = min(1.0, d1 / R_CELL_AVG)
        pit_depth = 0.18 * ((1.0 - r_norm**2) ** 2)

        # High sharp ridge factor at cell boundaries
        ridge_height = 0.12 * math.exp(-((w / 0.045) ** 2))

        # Radial septa ridges inside each corallite pit
        v_rel = pos - c1
        # Project onto tangent plane
        if abs(norm.z) < 0.9:
            u_tan = Vector((-norm.y, norm.x, 0.0)).normalized()
        else:
            u_tan = Vector((1.0, 0.0, 0.0))
        v_tan = norm.cross(u_tan).normalized()

        angle = math.atan2(v_rel.dot(v_tan), v_rel.dot(u_tan))
        num_septa = 12 + (idx1 % 3) * 2
        septa = 0.025 * math.cos(num_septa * angle) * (1.0 - r_norm) if r_norm < 1.0 else 0.0

        # Micro-scale cellular variation
        near_m = kd_micro.find_n(pos, 2)
        w_m = near_m[1][2] - near_m[0][2]
        micro_ridge = 0.025 * math.exp(-((w_m / 0.03) ** 2))

        # Attenuate displacement at bottom base rim
        fade = max(0.0, min(1.0, (pos.z + 0.35) / 0.4))

        # Total normal offset
        disp = (ridge_height - pit_depth + septa + micro_ridge) * fade
        v.co = pos + norm * disp

    bm.normal_update()

    # 4. Final Mesh Object Generation
    mesh = bpy.data.meshes.new("Coral_Dome_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    coral_obj = bpy.data.objects.new("Coral_Structure", mesh)
    bpy.context.collection.objects.link(coral_obj)

    # Shade Smooth
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision modifier for crisp organic curves
    subsurf = coral_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 1

    # Organic micro-texture displacement
    noise_tex = bpy.data.textures.new(name="OrganicPores", type='CLOUDS')
    noise_tex.noise_scale = 0.03
    noise_tex.noise_depth = 3

    displace = coral_obj.modifiers.new(name="MicroDisplace", type='DISPLACE')
    displace.texture = noise_tex
    displace.strength = 0.015
    displace.mid_level = 0.5

    # 5. Organic Coral Shader Setup
    mat = bpy.data.materials.new(name="Coral_Ivory_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")

    if bsdf:
        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = (0.96, 0.94, 0.90, 1.0)
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = 0.35
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.3
        elif "Subsurface" in bsdf.inputs:
            bsdf.inputs["Subsurface"].default_value = 0.3
        if "Subsurface Color" in bsdf.inputs:
            bsdf.inputs["Subsurface Color"].default_value = (0.98, 0.88, 0.80, 1.0)

    coral_obj.data.materials.append(mat)
    coral_obj.location = (0, 0, 0)

build_coral_dome()