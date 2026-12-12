import bpy
import bmesh
import math
import random

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

def create_materials():
    # Cap Material (Broad Tan)
    cap_mat = bpy.data.materials.new(name="MushroomCapMat")
    cap_mat.use_nodes = True
    nodes = cap_mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.62, 0.44, 0.28, 1.0) # Tan / warm brown
        bsdf.inputs["Roughness"].default_value = 0.6

    # Stem Material (Rough Bumpy Pale)
    stem_mat = bpy.data.materials.new(name="MushroomStemMat")
    stem_mat.use_nodes = True
    s_nodes = stem_mat.node_tree.nodes
    s_bsdf = s_nodes.get("Principled BSDF")
    if s_bsdf:
        s_bsdf.inputs["Base Color"].default_value = (0.91, 0.88, 0.82, 1.0) # Pale off-white
        s_bsdf.inputs["Roughness"].default_value = 0.85

    return cap_mat, stem_mat

def build_mushroom():
    bm = bmesh.new()

    # Settings
    num_radial = 64
    num_stem_rings = 40
    cap_rings = 24
    
    # -------------------------------------------------------------
    # 1. CURVED THICK STEM (Tilted Base -> Upward Curve)
    # -------------------------------------------------------------
    stem_verts_grid = []
    
    for i in range(num_stem_rings):
        t = i / (num_stem_rings - 1)
        
        # Height and curve trajectory
        z = t * 1.8
        # Curved path starting tilted at base (x tilt offset)
        x_center = 0.35 * ((1.0 - t) ** 1.8) + 0.04 * math.sin(t * math.pi)
        y_center = -0.12 * ((1.0 - t) ** 2.0)
        
        # Radius profile: thick flared base, sturdy middle, flared apex
        if t < 0.2:
            r = 0.32 * (1.0 + 0.8 * ((0.2 - t) / 0.2) ** 1.5)
        elif t > 0.85:
            r = 0.22 + 0.14 * ((t - 0.85) / 0.15)
        else:
            r = 0.22 + 0.03 * math.sin(t * math.pi * 2.5)

        ring = []
        for j in range(num_radial):
            angle = (j / num_radial) * 2.0 * math.pi
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            
            # Organic bumpy texture displacement
            bump1 = 0.025 * math.sin(angle * 9.0 + t * 12.0)
            bump2 = 0.015 * math.cos(angle * 17.0 - t * 20.0)
            bump3 = 0.010 * math.sin(angle * 31.0 + t * 8.0)
            
            # Base flare asymmetry (tilted foot)
            tilt_asym = 1.0 + 0.25 * cos_a * (1.0 - min(1.0, t / 0.25))
            
            r_final = (r + bump1 + bump2 + bump3) * tilt_asym
            
            vx = x_center + r_final * cos_a
            vy = y_center + r_final * sin_a
            vz = z
            
            ring.append(bm.verts.new((vx, vy, vz)))
        stem_verts_grid.append(ring)

    # Stem quad faces
    for i in range(num_stem_rings - 1):
        for j in range(num_radial):
            j_next = (j + 1) % num_radial
            v1 = stem_verts_grid[i][j]
            v2 = stem_verts_grid[i][j_next]
            v3 = stem_verts_grid[i + 1][j_next]
            v4 = stem_verts_grid[i + 1][j]
            bm.faces.new([v1, v2, v3, v4])

    # Bottom cap for stem base
    bottom_center = bm.verts.new((0.35, -0.12, -0.05))
    for j in range(num_radial):
        j_next = (j + 1) % num_radial
        bm.faces.new([bottom_center, stem_verts_grid[0][j_next], stem_verts_grid[0][j]])

    # Stem apex position
    apex_center = (0.04 * math.sin(math.pi), 0.0, 1.8)

    # -------------------------------------------------------------
    # 2. BROAD TAN CAP WITH SURFACE DETAIL
    # -------------------------------------------------------------
    cap_top_grid = []
    cap_bot_grid = []
    
    max_cap_r = 1.45

    for i in range(1, cap_rings + 1):
        u = i / cap_rings  # 0 to 1 normalized radius
        
        top_ring = []
        bot_ring = []

        for j in range(num_radial):
            angle = (j / num_radial) * 2.0 * math.pi
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            # Cap shape: umbrella dome profile + central umbo bump
            r_curr = u * max_cap_r
            
            # Organic rim wobbliness
            wobble = 1.0 + 0.04 * math.sin(5 * angle) + 0.02 * math.cos(11 * angle)
            r_curr *= wobble

            z_dome = 0.52 * math.cos(u * math.pi * 0.48)
            z_umbo = 0.08 * math.exp(-((u / 0.25) ** 2))
            
            # Radial wrinkles and surface noise detail
            radial_ridges = 0.022 * u * math.sin(32 * angle + 2 * math.sin(5 * angle))
            surface_bumps = 0.015 * math.sin(r_curr * 15.0) * math.cos(angle * 12.0)
            
            z_top = z_dome + z_umbo + radial_ridges + surface_bumps

            # Underneath profile
            thickness = 0.09 * (1.0 - u ** 1.2) + 0.02
            z_bot = z_top - thickness

            vx_top = apex_center[0] + r_curr * cos_a
            vy_top = apex_center[1] + r_curr * sin_a
            vz_top = apex_center[2] + z_top

            vx_bot = apex_center[0] + r_curr * cos_a
            vy_bot = apex_center[1] + r_curr * sin_a
            vz_bot = apex_center[2] + z_bot

            top_ring.append(bm.verts.new((vx_top, vy_top, vz_top)))
            bot_ring.append(bm.verts.new((vx_bot, vy_bot, vz_bot)))

        cap_top_grid.append(top_ring)
        cap_bot_grid.append(bot_ring)

    # Cap apex top center
    top_center_v = bm.verts.new((apex_center[0], apex_center[1], apex_center[2] + 0.52 + 0.08 + 0.01))
    for j in range(num_radial):
        j_next = (j + 1) % num_radial
        bm.faces.new([top_center_v, cap_top_grid[0][j], cap_top_grid[0][j_next]])

    # Top surface quads
    for i in range(cap_rings - 1):
        for j in range(num_radial):
            j_next = (j + 1) % num_radial
            bm.faces.new([cap_top_grid[i][j], cap_top_grid[i + 1][j], cap_top_grid[i + 1][j_next], cap_top_grid[i][j_next]])

    # Rim quads connecting top and bottom cap
    for j in range(num_radial):
        j_next = (j + 1) % num_radial
        bm.faces.new([cap_top_grid[-1][j], cap_top_grid[-1][j_next], cap_bot_grid[-1][j_next], cap_bot_grid[-1][j]])

    # Bottom cap surface quads
    for i in range(cap_rings - 1):
        for j in range(num_radial):
            j_next = (j + 1) % num_radial
            bm.faces.new([cap_bot_grid[i][j], cap_bot_grid[i][j_next], cap_bot_grid[i + 1][j_next], cap_bot_grid[i + 1][j]])

    # Connect stem top ring to inner ring of cap underside
    stem_top_ring = stem_verts_grid[-1]
    bot_inner_ring = cap_bot_grid[0]
    for j in range(num_radial):
        j_next = (j + 1) % num_radial
        bm.faces.new([stem_top_ring[j], stem_top_ring[j_next], bot_inner_ring[j_next], bot_inner_ring[j]])

    # -------------------------------------------------------------
    # 3. UNDERSIDE GILLS
    # -------------------------------------------------------------
    num_gills = 64
    for g in range(num_gills):
        g_angle = (g / num_gills) * 2.0 * math.pi
        cos_g = math.cos(g_angle)
        sin_g = math.sin(g_angle)
        
        # Alternate primary and secondary gills
        is_primary = (g % 2 == 0)
        r_inner = 0.36 if is_primary else 0.65
        r_outer = 1.35
        
        steps = 8
        gill_top_v = []
        gill_bot_v = []
        
        perp_x = -sin_g * 0.004
        perp_y = cos_g * 0.004

        for s in range(steps):
            frac = s / (steps - 1)
            r_c = r_inner + (r_outer - r_inner) * frac
            u_c = r_c / max_cap_r
            
            z_dome = 0.52 * math.cos(u_c * math.pi * 0.48)
            z_umbo = 0.08 * math.exp(-((u_c / 0.25) ** 2))
            thickness = 0.09 * (1.0 - u_c ** 1.2) + 0.02
            
            z_att = z_dome + z_umbo - thickness
            gill_depth = (0.15 if is_primary else 0.10) * math.sin(frac * math.pi) ** 0.8
            z_free = z_att - gill_depth
            
            px = apex_center[0] + r_c * cos_g
            py = apex_center[1] + r_c * sin_g
            
            v_att = bm.verts.new((px, py, apex_center[2] + z_att))
            v_free = bm.verts.new((px + perp_x, py + perp_y, apex_center[2] + z_free))
            
            gill_top_v.append(v_att)
            gill_bot_v.append(v_free)

        for s in range(steps - 1):
            bm.faces.new([gill_top_v[s], gill_top_v[s + 1], gill_bot_v[s + 1], gill_bot_v[s]])

    # Recalculate face normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Finish Mesh Object
    mesh = bpy.data.meshes.new("MushroomMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Mushroom", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Set Smooth Shading
    for p in mesh.polygons:
        p.use_smooth = True

    # Assign Materials
    cap_mat, stem_mat = create_materials()
    obj.data.materials.append(cap_mat)
    obj.data.materials.append(stem_mat)

    # Assign Stem vs Cap Material slots by vertex group / face selection
    # Slot 0: Cap, Slot 1: Stem
    # Cap faces are those with Z > 1.75 in local bounding, stem faces Z <= 1.8
    for poly in mesh.polygons:
        center_z = sum(mesh.vertices[v].co.z for v in poly.vertices) / len(poly.vertices)
        if center_z < 1.76:
            poly.material_index = 1
        else:
            poly.material_index = 0

    # Add Subdivision Surface for subtle organic flow
    subd = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subd.levels = 1
    subd.render_levels = 2

    # Slight aesthetic presentation tilt
    obj.rotation_euler = (math.radians(4), math.radians(-6), math.radians(12))

    return obj

def main():
    clear_scene()
    build_mushroom()

if __name__ == "__main__":
    main()