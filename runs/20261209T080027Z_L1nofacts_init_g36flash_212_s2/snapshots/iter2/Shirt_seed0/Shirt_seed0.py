import math
import bpy
import bmesh
import mathutils

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

def build_shirt():
    clear_scene()

    bm = bmesh.new()

    # Grid dimensions for torso shell
    nx = 16
    ny_body = 14
    ny_chest = 8
    ny = ny_body + ny_chest  # 22 total vertical divisions

    mat_pink_idx = 0
    mat_trim_idx = 1

    # Store vertices for front and back layers
    vf = {}
    vb = {}

    rx_neck = 0.105

    # 1. Generate Front and Back Torso Vertices with soft cloth curvature & drape
    for j in range(ny + 1):
        v_fac = j / ny
        y_base = -0.42 + 0.72 * v_fac

        # Width profile (narrower waist, flared shoulders)
        if v_fac < 0.6:
            w = 0.26 - 0.015 * math.sin((v_fac / 0.6) * math.pi)
        else:
            t_chest = (v_fac - 0.6) / 0.4
            w = 0.245 + 0.055 * t_chest

        for i in range(nx + 1):
            u_fac = i / nx
            x_norm = -1.0 + 2.0 * u_fac
            x = x_norm * w

            y_f = y_base
            y_b = y_base

            # Neck contouring near top
            if v_fac >= 0.65 and abs(x) < rx_neck:
                neck_t = math.cos((x / rx_neck) * (math.pi / 2))
                drop_f = 0.13 * (neck_t ** 1.3)
                drop_b = 0.04 * (neck_t ** 1.3)
                blend = (v_fac - 0.65) / 0.35
                y_f -= drop_f * blend
                y_b -= drop_b * blend

            edge_factor = math.cos(x_norm * (math.pi / 2))
            
            # Subtle realistic cloth folds/wrinkles
            wrinkle_f = 0.003 * math.sin(x * 15.0 + y_f * 10.0) * math.cos(y_f * 5.0)
            wrinkle_b = 0.001 * math.sin(x * 10.0 - y_b * 8.0)

            # Volumetric Z heights (garment laid flat with gentle cushion)
            z_f = 0.006 + 0.022 * edge_factor * (1.0 - 0.3 * (v_fac - 0.3)**2) + wrinkle_f
            z_b = 0.001 + 0.004 * edge_factor + wrinkle_b

            if j == 0:
                y_f -= 0.012 * (1.0 - x_norm**2)
                y_b -= 0.012 * (1.0 - x_norm**2)

            # Weld top shoulder vertices outside the neck opening
            if j == ny and (i < 5 or i > 11):
                v_top = bm.verts.new((x, (y_f + y_b) * 0.5, (z_f + z_b) * 0.5))
                vf[(i, j)] = v_top
                vb[(i, j)] = v_top
            else:
                vf[(i, j)] = bm.verts.new((x, y_f, z_f))
                vb[(i, j)] = bm.verts.new((x, y_b, z_b))

    # Mask for smooth rounded neck cutout
    def is_neck_cutout(i_idx, j_idx):
        if j_idx == 21 and 5 <= i_idx <= 10:
            return True
        if j_idx == 20 and 6 <= i_idx <= 9:
            return True
        if j_idx == 19 and 7 <= i_idx <= 8:
            return True
        return False

    # 2. Construct Front Torso Faces
    for j in range(ny):
        for i in range(nx):
            if is_neck_cutout(i, j):
                continue
            v0 = vf[(i, j)]
            v1 = vf[(i + 1, j)]
            v2 = vf[(i + 1, j + 1)]
            v3 = vf[(i, j + 1)]
            quad = [v0, v1, v2, v3]
            unique_q = []
            for v in quad:
                if v not in unique_q:
                    unique_q.append(v)
            if len(unique_q) >= 3:
                f = bm.faces.new(unique_q)
                f.material_index = mat_trim_idx if j == 0 else mat_pink_idx

    # 3. Construct Back Torso Faces (Outward Normals)
    for j in range(ny):
        for i in range(nx):
            if is_neck_cutout(i, j):
                continue
            v0 = vb[(i, j)]
            v1 = vb[(i + 1, j)]
            v2 = vb[(i + 1, j + 1)]
            v3 = vb[(i, j + 1)]
            quad = [v0, v3, v2, v1]
            unique_q = []
            for v in quad:
                if v not in unique_q:
                    unique_q.append(v)
            if len(unique_q) >= 3:
                f = bm.faces.new(unique_q)
                f.material_index = mat_trim_idx if j == 0 else mat_pink_idx

    # 4. Construct Side Seam Faces (Below Armpits)
    for j in range(ny_body):
        # Left side seam
        v_f0 = vf[(0, j)]
        v_f1 = vf[(0, j + 1)]
        v_b1 = vb[(0, j + 1)]
        v_b0 = vb[(0, j)]
        if len(set([v_f0, v_f1, v_b1, v_b0])) == 4:
            f_left = bm.faces.new((v_f0, v_f1, v_b1, v_b0))
            f_left.material_index = mat_trim_idx if j == 0 else mat_pink_idx

        # Right side seam
        v_f0_r = vf[(nx, j)]
        v_f1_r = vf[(nx, j + 1)]
        v_b1_r = vb[(nx, j + 1)]
        v_b0_r = vb[(nx, j)]
        if len(set([v_f0_r, v_b0_r, v_b1_r, v_f1_r])) == 4:
            f_right = bm.faces.new((v_f0_r, v_b0_r, v_b1_r, v_f1_r))
            f_right.material_index = mat_trim_idx if j == 0 else mat_pink_idx

    # 5. Extract Armhole Loops for Sleeve Attachments
    left_armhole_verts = []
    for j in range(ny_body, ny + 1):
        left_armhole_verts.append(vf[(0, j)])
    for j in range(ny - 1, ny_body - 1, -1):
        if vb[(0, j)] not in left_armhole_verts:
            left_armhole_verts.append(vb[(0, j)])

    right_armhole_verts = []
    for j in range(ny_body, ny + 1):
        right_armhole_verts.append(vf[(nx, j)])
    for j in range(ny - 1, ny_body - 1, -1):
        if vb[(nx, j)] not in right_armhole_verts:
            right_armhole_verts.append(vb[(nx, j)])

    # 6. Build Tubular Sleeves with Raised Arches and Smooth Cuffs
    def build_sleeve(armhole_loop, is_left):
        c_start = sum((v.co for v in armhole_loop), mathutils.Vector((0, 0, 0))) / len(armhole_loop)
        current_ring = list(armhole_loop)
        n_steps = 14
        dir_sign = -1.0 if is_left else 1.0

        for step in range(1, n_steps + 1):
            t = step / n_steps

            # Smooth sleeve path extending outward, slightly downward, and arched in Z
            target_x = c_start.x + dir_sign * t * 0.48
            target_y = c_start.y - t * 0.16 + 0.02 * math.sin(t * math.pi)
            target_z = c_start.z + 0.060 * math.sin(t * math.pi) - t * 0.005

            target_c = mathutils.Vector((target_x, target_y, target_z))
            scale = 1.0 - 0.28 * t  # Natural sleeve taper towards cuff

            new_ring = []
            for idx, v in enumerate(current_ring):
                offset = v.co - c_start
                angle = (idx / len(current_ring)) * 2.0 * math.pi
                w_disp = 0.0025 * math.sin(t * 18.0 + angle * 2.0)

                new_co = target_c + offset * scale + mathutils.Vector((0, 0, w_disp))
                v_new = bm.verts.new(new_co)
                new_ring.append(v_new)

            n_v = len(current_ring)
            for k in range(n_v):
                k_next = (k + 1) % n_v
                v0 = current_ring[k]
                v1 = current_ring[k_next]
                v2 = new_ring[k_next]
                v3 = new_ring[k]

                quad = (v0, v1, v2, v3) if is_left else (v0, v3, v2, v1)
                f = bm.faces.new(quad)
                if step >= n_steps - 1:
                    f.material_index = mat_trim_idx  # Dark cuff trim band
                else:
                    f.material_index = mat_pink_idx

            current_ring = new_ring

    build_sleeve(left_armhole_verts, is_left=True)
    build_sleeve(right_armhole_verts, is_left=False)

    # 7. Model Ribbed Collar Band Ring around Neck Opening
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    
    neck_boundary_verts = [v for v in bm.verts if v.is_boundary and v.co.y > 0.08 and abs(v.co.x) < 0.15]
    
    if len(neck_boundary_verts) >= 8:
        center_neck_y = 0.20
        center_neck_z = 0.015
        
        # Sort boundary verts radially around neck center
        neck_boundary_verts.sort(key=lambda v: math.atan2(v.co.y - center_neck_y, v.co.x))
        
        collar_inner_verts = []
        n_neck = len(neck_boundary_verts)
        
        for v in neck_boundary_verts:
            dx = v.co.x
            dy = v.co.y - center_neck_y
            length = math.hypot(dx, dy)
            if length > 0.001:
                in_x = v.co.x - (dx / length) * 0.016
                in_y = v.co.y - (dy / length) * 0.016
                in_z = v.co.z + 0.006
            else:
                in_x, in_y, in_z = v.co.x, v.co.y, v.co.z + 0.006
            v_in = bm.verts.new((in_x, in_y, in_z))
            collar_inner_verts.append(v_in)

        for k in range(n_neck):
            k_next = (k + 1) % n_neck
            v_out1 = neck_boundary_verts[k]
            v_out2 = neck_boundary_verts[k_next]
            v_in1 = collar_inner_verts[k]
            v_in2 = collar_inner_verts[k_next]

            if (v_out1.co - v_out2.co).length < 0.12:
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

    # Enable smooth shading across all polygons
    for poly in shirt_obj.data.polygons:
        poly.use_smooth = True

    # Shader Materials
    mat_pink = bpy.data.materials.new(name="Pink_Blush_Fabric")
    mat_pink.use_nodes = True
    bsdf_p = mat_pink.node_tree.nodes.get("Principled BSDF")
    if bsdf_p:
        bsdf_p.inputs['Base Color'].default_value = (0.92, 0.68, 0.74, 1.0)
        bsdf_p.inputs['Roughness'].default_value = 0.65

    mat_trim = bpy.data.materials.new(name="Dark_Patterned_Trim")
    mat_trim.use_nodes = True
    bsdf_t = mat_trim.node_tree.nodes.get("Principled BSDF")
    if bsdf_t:
        bsdf_t.inputs['Base Color'].default_value = (0.15, 0.12, 0.16, 1.0)
        bsdf_t.inputs['Roughness'].default_value = 0.40

    shirt_obj.data.materials.append(mat_pink)
    shirt_obj.data.materials.append(mat_trim)

    # Subdivision Surface Modifier for smooth organic cloth curvature
    mod_sub = shirt_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2

build_shirt()
