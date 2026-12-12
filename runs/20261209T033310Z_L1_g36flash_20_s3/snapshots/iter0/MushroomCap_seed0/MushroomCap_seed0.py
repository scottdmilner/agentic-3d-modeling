import math
import random
import bmesh
import bpy
from mathutils import Matrix, Vector


def create_mushroom_cap():
    # Clear existing scene geometry and materials
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

    # Dimensions
    R_max = 2.2  # Cap radius
    H_cap = 1.2  # Cap height

    # Mesh & Object setup
    mesh_body = bpy.data.meshes.new("MushroomCap_Mesh")
    obj_body = bpy.data.objects.new("MushroomCap", mesh_body)
    bpy.context.scene.collection.objects.link(obj_body)

    bm = bmesh.new()

    # Create Material Slots (Beige-tan upper cap, Dark brown underside/gills)
    mat_cap = bpy.data.materials.new(name="MushroomCap_Top")
    mat_cap.use_nodes = True
    bsdf_cap = mat_cap.node_tree.nodes.get("Principled BSDF")
    if bsdf_cap:
        bsdf_cap.inputs["Base Color"].default_value = (0.76, 0.63, 0.47, 1.0)
        if "Roughness" in bsdf_cap.inputs:
            bsdf_cap.inputs["Roughness"].default_value = 0.55

    mat_gills = bpy.data.materials.new(name="MushroomCap_Underside")
    mat_gills.use_nodes = True
    bsdf_gills = mat_gills.node_tree.nodes.get("Principled BSDF")
    if bsdf_gills:
        bsdf_gills.inputs["Base Color"].default_value = (0.14, 0.08, 0.05, 1.0)
        if "Roughness" in bsdf_gills.inputs:
            bsdf_gills.inputs["Roughness"].default_value = 0.75

    obj_body.data.materials.append(mat_cap)
    obj_body.data.materials.append(mat_gills)

    # Overall cap asymmetry helper
    def cap_asym(theta):
        dr = (
            1.0
            + 0.045 * math.sin(3 * theta + 0.4)
            + 0.030 * math.cos(5 * theta - 1.1)
            + 0.020 * math.sin(7 * theta + 1.8)
        )
        dz = 0.07 * H_cap * (math.sin(2 * theta + 0.2) + 0.5 * math.cos(4 * theta - 0.7))
        return dr, dz

    # --- 1. Upper Cap Dome Grid Generation ---
    N_rings = 70
    N_segs = 140

    grid_verts = []

    for i in range(N_rings + 1):
        u = i / N_rings  # Normalized radial distance: 0 at apex, 1 at margin
        ring_verts = []

        # Radial profile curves
        z_dome = H_cap * math.pow(max(0.0, 1.0 - math.pow(u, 2.1)), 0.65)
        z_margin = -0.12 * H_cap * math.pow(u, 4.0)

        for j in range(N_segs):
            theta = (j / N_segs) * 2.0 * math.pi
            dr, dz = cap_asym(theta)

            r_base = R_max * u * dr
            z_base = (z_dome + z_margin) + dz * math.pow(u, 1.5)

            # Organic wavy line patterns (3D physical ridges on upper surface)
            theta_snake = theta + 0.18 * math.sin(6 * u) + 0.10 * math.cos(14 * u)

            w1 = math.sin(36 * theta_snake + 16.0 * math.pow(u, 1.2))
            w2 = 0.5 * math.sin(72 * theta_snake - 10.0 * u + 3.0 * math.cos(4 * theta))
            w3 = 0.35 * math.cos(18 * theta_snake + 25.0 * u * u)
            wave = w1 + w2 + w3

            wave_shaped = math.copysign(math.pow(abs(wave), 0.7), wave)
            ridge_amp = 0.04 * R_max * math.sqrt(u) * (1.1 - 0.85 * u)
            conc_wave = 0.012 * R_max * math.sin(40 * u + 2 * math.sin(5 * theta))

            disp = wave_shaped * ridge_amp + conc_wave

            # Normal vector direction approximation
            nx = math.cos(theta) * 0.7
            ny = math.sin(theta) * 0.7
            nz = 0.7 * (1.0 - 0.7 * u)
            n_len = math.sqrt(nx * nx + ny * ny + nz * nz)
            nx, ny, nz = nx / n_len, ny / n_len, nz / n_len

            x = r_base * math.cos(theta) + nx * disp
            y = r_base * math.sin(theta) + ny * disp
            z = z_base + nz * disp

            v = bm.verts.new((x, y, z))
            ring_verts.append(v)

        grid_verts.append(ring_verts)

    # Faces for Upper Cap Surface
    for i in range(N_rings):
        for j in range(N_segs):
            j_next = (j + 1) % N_segs
            v1 = grid_verts[i][j]
            v2 = grid_verts[i][j_next]
            v3 = grid_verts[i + 1][j_next]
            v4 = grid_verts[i + 1][j]
            f = bm.faces.new((v1, v2, v3, v4))
            f.material_index = 0  # Upper cap material

    # --- 2. Underside Ceiling & Central Stem Cavity ---
    N_ceil_rings = 25
    r_stem_top = 0.28 * R_max

    ceil_verts = [grid_verts[N_rings]]  # Start from margin edge

    for i in range(1, N_ceil_rings + 1):
        uc = i / N_ceil_rings  # 0 at margin rim, 1 at stem attachment
        ring_verts = []

        for j in range(N_segs):
            theta = (j / N_segs) * 2.0 * math.pi
            dr, dz = cap_asym(theta)

            r_margin = R_max * dr
            r_curr = r_margin * (1.0 - uc) + r_stem_top * uc

            z_margin_edge = -0.12 * H_cap + dz
            z_stem_top = z_margin_edge + 0.15 * H_cap
            arch = 0.35 * H_cap * math.sin(math.pi * uc)
            z_curr = z_margin_edge * (1.0 - uc) + z_stem_top * uc + arch

            v = bm.verts.new((r_curr * math.cos(theta), r_curr * math.sin(theta), z_curr))
            ring_verts.append(v)

        ceil_verts.append(ring_verts)

        for j in range(N_segs):
            j_next = (j + 1) % N_segs
            v1 = ceil_verts[i - 1][j]
            v2 = ceil_verts[i - 1][j_next]
            v3 = ceil_verts[i][j_next]
            v4 = ceil_verts[i][j]
            f = bm.faces.new((v1, v4, v3, v2))  # Facing downward
            f.material_index = 1  # Underside material

    # --- 3. Short Cut Stem Stub ---
    N_stem_rings = 8
    stem_top_ring = ceil_verts[N_ceil_rings]
    stem_bottom_z = z_stem_top - 0.45 * H_cap
    stem_r_bottom = r_stem_top * 0.85

    stem_rings_verts = [stem_top_ring]
    for i in range(1, N_stem_rings + 1):
        us = i / N_stem_rings
        ring_verts = []
        r_s = r_stem_top * (1.0 - us) + stem_r_bottom * us
        z_s = z_stem_top * (1.0 - us) + stem_bottom_z * us

        for j in range(N_segs):
            theta = (j / N_segs) * 2.0 * math.pi
            fibers = 0.01 * R_max * math.sin(16 * theta)
            x = (r_s + fibers) * math.cos(theta)
            y = (r_s + fibers) * math.sin(theta)
            z = z_s
            v = bm.verts.new((x, y, z))
            ring_verts.append(v)

        stem_rings_verts.append(ring_verts)

        for j in range(N_segs):
            j_next = (j + 1) % N_segs
            v1 = stem_rings_verts[i - 1][j]
            v2 = stem_rings_verts[i - 1][j_next]
            v3 = stem_rings_verts[i][j_next]
            v4 = stem_rings_verts[i][j]
            f = bm.faces.new((v1, v4, v3, v2))
            f.material_index = 1

    # Stem Cut End Face
    center_cut_v = bm.verts.new((0, 0, stem_bottom_z + 0.05 * H_cap))
    bot_ring = stem_rings_verts[N_stem_rings]
    for j in range(N_segs):
        j_next = (j + 1) % N_segs
        f = bm.faces.new((center_cut_v, bot_ring[j_next], bot_ring[j]))
        f.material_index = 1

    # Ceiling position helper for attaching gills
    def get_ceiling_z(r, theta):
        dr, dz = cap_asym(theta)
        r_margin = R_max * dr
        uc = max(0.0, min(1.0, (r_margin - r) / max(0.001, r_margin - r_stem_top)))
        z_margin_edge = -0.12 * H_cap + dz
        z_stem_top_loc = z_margin_edge + 0.15 * H_cap
        arch = 0.35 * H_cap * math.sin(math.pi * uc)
        return z_margin_edge * (1.0 - uc) + z_stem_top_loc * uc + arch

    # --- 4. Physical 3D Gill Blades (Lamellae) ---
    N_gills = 192
    r_outer_gill = 0.95 * R_max

    for k in range(N_gills):
        angle_base = (k / N_gills) * 2.0 * math.pi

        # Tiered gill lengths (Primary, Secondary, Tertiary)
        if k % 4 == 0:
            r_inner_gill = r_stem_top * 1.05
        elif k % 2 == 0:
            r_inner_gill = R_max * 0.42
        else:
            r_inner_gill = R_max * 0.65

        N_gill_steps = 14
        gill_strip = []

        for s in range(N_gill_steps + 1):
            frac = s / N_gill_steps
            r_g = r_inner_gill + frac * (r_outer_gill - r_inner_gill)

            wave_angle = angle_base + 0.02 * math.sin(16 * (r_g / R_max) + k * 0.5) + 0.015 * math.cos(30 * (r_g / R_max) - k)

            dr_loc, _ = cap_asym(wave_angle)
            r_g_actual = min(r_g, R_max * dr_loc * 0.96)

            z_top = get_ceiling_z(r_g_actual, wave_angle)

            span_frac = (r_g_actual - r_inner_gill) / max(0.001, (r_outer_gill - r_inner_gill))
            gill_h = 0.38 * H_cap * math.pow(math.sin(math.pi * max(0.0, min(1.0, span_frac))), 0.6)
            z_bot = z_top - gill_h

            thick_top = 0.0045 * R_max
            thick_bot = 0.0012 * R_max

            tangent_x = -math.sin(wave_angle)
            tangent_y = math.cos(wave_angle)

            px = r_g_actual * math.cos(wave_angle)
            py = r_g_actual * math.sin(wave_angle)

            vLT = bm.verts.new((px + tangent_x * thick_top, py + tangent_y * thick_top, z_top))
            vRT = bm.verts.new((px - tangent_x * thick_top, py - tangent_y * thick_top, z_top))
            vRB = bm.verts.new((px - tangent_x * thick_bot, py - tangent_y * thick_bot, z_bot))
            vLB = bm.verts.new((px + tangent_x * thick_bot, py + tangent_y * thick_bot, z_bot))

            gill_strip.append((vLT, vRT, vRB, vLB))

        # Gill blade faces
        for s in range(N_gill_steps):
            s1 = gill_strip[s]
            s2 = gill_strip[s + 1]

            f1 = bm.faces.new((s1[0], s2[0], s2[3], s1[3]))  # Left face
            f1.material_index = 1
            f2 = bm.faces.new((s1[1], s1[2], s2[2], s2[1]))  # Right face
            f2.material_index = 1
            f3 = bm.faces.new((s1[3], s2[3], s2[2], s1[2]))  # Bottom blade edge
            f3.material_index = 1

        # End caps for gill blade
        f_start = bm.faces.new((gill_strip[0][0], gill_strip[0][3], gill_strip[0][2], gill_strip[0][1]))
        f_start.material_index = 1
        f_end = bm.faces.new((gill_strip[-1][0], gill_strip[-1][1], gill_strip[-1][2], gill_strip[-1][3]))
        f_end.material_index = 1

    # --- 5. Finalize Mesh & View Orientation ---
    bm.to_mesh(mesh_body)
    bm.free()

    for poly in mesh_body.polygons:
        poly.use_smooth = True

    # Elevated perspective angle revealing upper wavy surface, margin, and underside gills
    obj_body.rotation_euler = (math.radians(35), math.radians(-12), math.radians(15))
    obj_body.location = (0, 0, 0.1)

    # Modifier for organic smooth surface finish
    subd = obj_body.modifiers.new(name="Subdivision", type='SUBSURF')
    subd.levels = 1
    subd.render_levels = 1

    bpy.ops.object.select_all(action='DESELECT')
    obj_body.select_set(True)
    bpy.context.view_layer.objects.active = obj_body


create_mushroom_cap()