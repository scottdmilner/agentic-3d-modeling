import math
import bpy
import bmesh

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

def build_shirt():
    clear_scene()

    bm = bmesh.new()

    # Grid specifications for high-fidelity cloth drape
    nx_torso = 24
    ny_lower = 16  # Bottom hem to armpit
    ny_upper = 12  # Armpit to shoulder
    ny_torso = ny_lower + ny_upper
    
    nu_sleeve = 16  # Along sleeve length
    nv_sleeve = ny_upper  # Seam matches upper torso grid
    
    # Key shape parameters
    y_hem = -0.40
    y_armpit = 0.05
    y_shoulder = 0.35
    
    w_hem = 0.26
    w_armpit = 0.23
    w_shoulder = 0.27
    
    # Neck hole parameters
    neck_cx = 0.0
    neck_cy = 0.26
    neck_rx = 0.095
    neck_ry = 0.070
    
    # 1. Torso Vertices
    torso_grid = {}
    
    for j in range(ny_torso + 1):
        if j <= ny_lower:
            t = j / ny_lower
            y = y_hem * (1 - t) + y_armpit * t
            w = w_hem * (1 - t) + w_armpit * t
        else:
            t = (j - ny_lower) / ny_upper
            y = y_armpit * (1 - t) + y_shoulder * t
            w = w_armpit * (1 - t) + w_shoulder * t
            
        for i in range(nx_torso + 1):
            u = i / nx_torso
            x = -w + 2.0 * w * u
            
            # Check neck cutout
            n_dist = math.sqrt(((x - neck_cx) / neck_rx)**2 + (((y - neck_cy) / neck_ry)**2))
            
            if n_dist < 0.70:
                continue
            
            # Smoothly snap near-neck rim
            if 0.70 <= n_dist < 1.15:
                ang = math.atan2(y - neck_cy, (x - neck_cx) * (neck_ry / neck_rx))
                x_rim = neck_cx + neck_rx * math.cos(ang)
                y_rim = neck_cy + neck_ry * math.sin(ang)
                factor = max(0.0, min(1.0, 1.0 - (n_dist - 0.70) / 0.45))
                x = x * (1 - factor * 0.7) + x_rim * (factor * 0.7)
                y = y * (1 - factor * 0.7) + y_rim * (factor * 0.7)

            # Base Z drape and fabric wrinkles
            z = 0.015 * (1.0 - (x / 0.3)**2) * (1.0 - (y / 0.45)**2)
            z += 0.003 * math.sin(y * 25.0 + x * 10.0)
            
            v = bm.verts.new((x, y, z))
            torso_grid[(i, j)] = v

    mat_pink_idx = 0
    mat_trim_idx = 1

    # 2. Torso Faces
    for j in range(ny_torso):
        for i in range(nx_torso):
            v00 = torso_grid.get((i, j))
            v10 = torso_grid.get((i + 1, j))
            v11 = torso_grid.get((i + 1, j + 1))
            v01 = torso_grid.get((i, j + 1))
            
            pts = [v for v in [v00, v10, v11, v01] if v is not None]
            if len(pts) == 4:
                f = bm.faces.new((v00, v10, v11, v01))
                if j < 2:
                    f.material_index = mat_trim_idx  # Bottom hem trim
                else:
                    f.material_index = mat_pink_idx
            elif len(pts) == 3:
                f = bm.faces.new(pts)
                f.material_index = mat_pink_idx

    # 3. Left Sleeve Grid
    left_sleeve_grid = {}
    for ui in range(nu_sleeve + 1):
        u_frac = ui / nu_sleeve
        for vi in range(nv_sleeve + 1):
            if ui == nu_sleeve:
                left_sleeve_grid[(ui, vi)] = torso_grid[(0, ny_lower + vi)]
            else:
                v_frac = vi / nv_sleeve
                y_armhole = y_armpit * (1 - v_frac) + y_shoulder * v_frac
                x_armhole = -w_armpit * (1 - v_frac) - w_shoulder * v_frac
                z_armhole = 0.01

                x_cuff = -0.72
                y_cuff = -0.10 + 0.18 * v_frac
                z_cuff = 0.055 + 0.015 * math.sin(v_frac * math.pi)

                x = x_cuff * (1 - u_frac) + x_armhole * u_frac
                y = y_cuff * (1 - u_frac) + y_armhole * u_frac
                z = z_cuff * (1 - u_frac) + z_armhole * u_frac
                z += 0.02 * math.sin(u_frac * math.pi)  # Raised arm arch
                z += 0.003 * math.sin(u_frac * 30.0 + v_frac * 10.0)

                v = bm.verts.new((x, y, z))
                left_sleeve_grid[(ui, vi)] = v

    for ui in range(nu_sleeve):
        for vi in range(nv_sleeve):
            v00 = left_sleeve_grid[(ui, vi)]
            v10 = left_sleeve_grid[(ui + 1, vi)]
            v11 = left_sleeve_grid[(ui + 1, vi + 1)]
            v01 = left_sleeve_grid[(ui, vi + 1)]
            f = bm.faces.new((v00, v10, v11, v01))
            if ui < 2:
                f.material_index = mat_trim_idx  # Left cuff trim
            else:
                f.material_index = mat_pink_idx

    # 4. Right Sleeve Grid
    right_sleeve_grid = {}
    for ui in range(nu_sleeve + 1):
        u_frac = ui / nu_sleeve
        for vi in range(nv_sleeve + 1):
            if ui == 0:
                right_sleeve_grid[(ui, vi)] = torso_grid[(nx_torso, ny_lower + vi)]
            else:
                v_frac = vi / nv_sleeve
                y_armhole = y_armpit * (1 - v_frac) + y_shoulder * v_frac
                x_armhole = w_armpit * (1 - v_frac) + w_shoulder * v_frac
                z_armhole = 0.01

                x_cuff = 0.72
                y_cuff = -0.10 + 0.18 * v_frac
                z_cuff = 0.055 + 0.015 * math.sin(v_frac * math.pi)

                x = x_armhole * (1 - u_frac) + x_cuff * u_frac
                y = y_armhole * (1 - u_frac) + y_cuff * u_frac
                z = z_armhole * (1 - u_frac) + z_cuff * u_frac
                z += 0.02 * math.sin(u_frac * math.pi)  # Raised arm arch
                z += 0.003 * math.sin(u_frac * 30.0 + v_frac * 10.0)

                v = bm.verts.new((x, y, z))
                right_sleeve_grid[(ui, vi)] = v

    for ui in range(nu_sleeve):
        for vi in range(nv_sleeve):
            v00 = right_sleeve_grid[(ui, vi)]
            v10 = right_sleeve_grid[(ui + 1, vi)]
            v11 = right_sleeve_grid[(ui + 1, vi + 1)]
            v01 = right_sleeve_grid[(ui, vi + 1)]
            f = bm.faces.new((v00, v01, v11, v10))
            if ui >= nu_sleeve - 2:
                f.material_index = mat_trim_idx  # Right cuff trim
            else:
                f.material_index = mat_pink_idx

    # 5. Collar Ribbed Trim
    bm.verts.ensure_lookup_table()
    boundary_verts = [v for v in bm.verts if v.is_boundary]
    neck_boundary_verts = []
    for v in boundary_verts:
        if math.hypot(v.co.x - neck_cx, v.co.y - neck_cy) < 0.15 and v.co.y > 0.10:
            neck_boundary_verts.append(v)

    if len(neck_boundary_verts) >= 6:
        neck_boundary_verts.sort(key=lambda v: math.atan2(v.co.y - neck_cy, (v.co.x - neck_cx) * (neck_ry / neck_rx)))
        
        collar_inner_verts = []
        for v in neck_boundary_verts:
            dx = v.co.x - neck_cx
            dy = v.co.y - neck_cy
            dist = math.hypot(dx, dy)
            if dist > 0.001:
                in_x = neck_cx + dx * 0.82
                in_y = neck_cy + dy * 0.82
                in_z = v.co.z + 0.008
                v_in = bm.verts.new((in_x, in_y, in_z))
                collar_inner_verts.append(v_in)
            else:
                collar_inner_verts.append(v)
                
        n_collar = len(neck_boundary_verts)
        for k in range(n_collar):
            k_next = (k + 1) % n_collar
            v_out1 = neck_boundary_verts[k]
            v_out2 = neck_boundary_verts[k_next]
            v_in1 = collar_inner_verts[k]
            v_in2 = collar_inner_verts[k_next]
            
            if (v_out1.co - v_out2.co).length < 0.15:
                f = bm.faces.new((v_out1, v_out2, v_in2, v_in1))
                f.material_index = mat_trim_idx

    # Convert BMesh to Mesh Object
    mesh = bpy.data.meshes.new("Shirt_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    shirt_obj = bpy.data.objects.new("Shirt", mesh)
    bpy.context.collection.objects.link(shirt_obj)
    bpy.context.view_layer.objects.active = shirt_obj
    shirt_obj.select_set(True)

    for poly in shirt_obj.data.polygons:
        poly.use_smooth = True

    # Shader materials creation
    mat_pink = bpy.data.materials.new(name="Pink_Blush_Fabric")
    mat_pink.use_nodes = True
    bsdf_p = mat_pink.node_tree.nodes.get("Principled BSDF")
    if bsdf_p:
        bsdf_p.inputs['Base Color'].default_value = (0.92, 0.68, 0.74, 1.0)  # Blush pink
        bsdf_p.inputs['Roughness'].default_value = 0.65

    mat_trim = bpy.data.materials.new(name="Dark_Patterned_Trim")
    mat_trim.use_nodes = True
    bsdf_t = mat_trim.node_tree.nodes.get("Principled BSDF")
    if bsdf_t:
        bsdf_t.inputs['Base Color'].default_value = (0.15, 0.12, 0.16, 1.0)  # Dark trim
        bsdf_t.inputs['Roughness'].default_value = 0.40

    shirt_obj.data.materials.append(mat_pink)
    shirt_obj.data.materials.append(mat_trim)

    # Modifiers for fabric volume and realistic subdivision curvature
    mod_solid = shirt_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.004
    mod_solid.offset = -1.0

    mod_sub = shirt_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2

build_shirt()
