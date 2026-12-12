import math
import bpy
import bmesh
import mathutils

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

def build_flat_shirt():
    clear_scene()

    bm = bmesh.new()

    # Materials / Indexes: 0 = Pink Blush Fabric, 1 = Dark Trim
    mat_pink_idx = 0
    mat_trim_idx = 1

    # Grid dimensions for Torso
    nx = 16          # X resolution across width
    ny_body = 12     # Y resolution from bottom hem to armpits
    ny_chest = 8     # Y resolution from armpits to top shoulders
    ny = ny_body + ny_chest  # 20 total vertical segments

    y_hem = -0.38
    y_armpit = 0.08
    y_shoulder = 0.34

    # Storage for front (top) and back (bottom) layer vertices
    vf = {}
    vb = {}

    # 1. Generate Front and Back Torso Vertices (Laid Flat with subtle Z cushion & folds)
    for j in range(ny + 1):
        v_ratio = j / ny

        if j <= ny_body:
            t_body = j / ny_body
            y_pos = y_hem + t_body * (y_armpit - y_hem)
            # Gentle waist taper
            w = 0.22 - 0.015 * math.sin(t_body * math.pi)
        else:
            t_chest = (j - ny_body) / ny_chest
            y_pos = y_armpit + t_chest * (y_shoulder - y_armpit)
            # Shoulder flare
            w = 0.22 + t_chest * 0.05

        for i in range(nx + 1):
            u_ratio = i / nx
            x_norm = -1.0 + 2.0 * u_ratio
            x_pos = x_norm * w

            # Subtle realistic cloth folds/drape
            cushion = math.cos(x_norm * math.pi * 0.5) * (1.0 - 0.25 * (v_ratio - 0.4)**2)
            wrinkle_f = 0.002 * math.sin(x_pos * 18.0 + y_pos * 12.0)
            wrinkle_b = 0.001 * math.cos(x_pos * 12.0 - y_pos * 8.0)

            # Laid flat Z heights
            z_top = 0.008 + 0.016 * cushion + wrinkle_f
            z_bot = 0.001 + 0.003 * cushion + wrinkle_b

            # Slight bottom hem curve
            y_pos_adj = y_pos
            if j == 0:
                y_pos_adj -= 0.008 * (1.0 - x_norm**2)

            vf[(i, j)] = bm.verts.new((x_pos, y_pos_adj, z_top))
            vb[(i, j)] = bm.verts.new((x_pos, y_pos_adj, z_bot))

    # Mask for U-shaped Neck Cutout at upper center
    def is_neck_cutout(i_idx, j_idx):
        if j_idx >= 19 and 6 <= i_idx <= 10:
            return True
        if j_idx == 18 and 7 <= i_idx <= 9:
            return True
        if j_idx == 17 and i_idx == 8:
            return True
        return False

    # 2. Build Front (Top) Torso Faces
    for j in range(ny):
        for i in range(nx):
            if is_neck_cutout(i, j):
                continue
            v0 = vf[(i, j)]
            v1 = vf[(i + 1, j)]
            v2 = vf[(i + 1, j + 1)]
            v3 = vf[(i, j + 1)]
            f = bm.faces.new((v0, v1, v2, v3))
            f.material_index = mat_trim_idx if j == 0 else mat_pink_idx

    # 3. Build Back (Bottom) Torso Faces
    for j in range(ny):
        for i in range(nx):
            if is_neck_cutout(i, j):
                continue
            v0 = vb[(i, j)]
            v1 = vb[(i + 1, j)]
            v2 = vb[(i + 1, j + 1)]
            v3 = vb[(i, j + 1)]
            f = bm.faces.new((v0, v3, v2, v1))
            f.material_index = mat_trim_idx if j == 0 else mat_pink_idx

    # 4. Connect Torso Side Seams & Bottom Hem Edges
    # Bottom hem trim closure
    for i in range(nx):
        f = bm.faces.new((vf[(i, 0)], vf[(i + 1, 0)], vb[(i + 1, 0)], vb[(i, 0)]))
        f.material_index = mat_trim_idx

    # Left & Right body side seams (below armpit)
    for j in range(ny_body):
        # Left seam
        f_left = bm.faces.new((vf[(0, j)], vf[(0, j + 1)], vb[(0, j + 1)], vb[(0, j)]))
        f_left.material_index = mat_trim_idx if j == 0 else mat_pink_idx
        # Right seam
        f_right = bm.faces.new((vf[(nx, j)], vb[(nx, j)], vb[(nx, j + 1)], vf[(nx, j + 1)]))
        f_right.material_index = mat_trim_idx if j == 0 else mat_pink_idx

    # Top shoulder seams (outside neck hole)
    for i in range(nx):
        if not is_neck_cutout(i, ny - 1):
            f_top = bm.faces.new((vf[(i, ny)], vb[(i, ny)], vb[(i + 1, ny)], vf[(i + 1, ny)]))
            f_top.material_index = mat_pink_idx

    # 5. Extract Armhole Loops for Continuous Extruded Sleeves
    left_armhole = []
    for j in range(ny_body, ny + 1):
        left_armhole.append(vf[(0, j)])
    for j in range(ny - 1, ny_body, -1):
        left_armhole.append(vb[(0, j)])

    right_armhole = []
    for j in range(ny_body, ny + 1):
        right_armhole.append(vf[(nx, j)])
    for j in range(ny - 1, ny_body, -1):
        right_armhole.append(vb[(nx, j)])

    # 6. Build Sleeves Extruded Outward and Slightly Raised
    def extrude_sleeve(armhole_verts, is_left):
        dir_sign = -1.0 if is_left else 1.0
        n_steps = 12

        c_start = sum((v.co for v in armhole_verts), mathutils.Vector((0, 0, 0))) / len(armhole_verts)
        current_ring = list(armhole_verts)

        for step in range(1, n_steps + 1):
            t = step / n_steps

            # Extends outward horizontally, slightly angled downward and arching up in Z
            target_x = c_start.x + dir_sign * t * 0.38
            target_y = c_start.y - t * 0.10
            # Raised off body surface as requested
            target_z = c_start.z + 0.026 * math.sin(t * math.pi) + 0.006 * t

            target_c = mathutils.Vector((target_x, target_y, target_z))
            scale = 1.0 - 0.22 * t  # Sleeve taper towards cuff

            new_ring = []
            for v in current_ring:
                offset = v.co - c_start
                new_co = target_c + offset * scale
                new_v = bm.verts.new(new_co)
                new_ring.append(new_v)

            n_v = len(current_ring)
            is_cuff = (step >= n_steps - 1)
            mat_idx = mat_trim_idx if is_cuff else mat_pink_idx

            for k in range(n_v):
                k_next = (k + 1) % n_v
                v0 = current_ring[k]
                v1 = current_ring[k_next]
                v2 = new_ring[k_next]
                v3 = new_ring[k]

                if is_left:
                    f = bm.faces.new((v0, v1, v2, v3))
                else:
                    f = bm.faces.new((v0, v3, v2, v1))
                f.material_index = mat_idx

            current_ring = new_ring

    extrude_sleeve(left_armhole, is_left=True)
    extrude_sleeve(right_armhole, is_left=False)

    # 7. Model Raised Ribbed Collar Band along Neck Opening
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()

    collar_center_y = 0.26
    neck_boundary_verts = [v for v in bm.verts if v.is_boundary and v.co.y > 0.12 and abs(v.co.x) < 0.16]

    if len(neck_boundary_verts) >= 6:
        neck_boundary_verts.sort(key=lambda v: math.atan2(v.co.y - collar_center_y, v.co.x))

        inner_collar_verts = []
        n_c = len(neck_boundary_verts)

        for v in neck_boundary_verts:
            dx = v.co.x
            dy = v.co.y - collar_center_y
            dist = math.hypot(dx, dy)
            if dist > 0.001:
                in_x = v.co.x - (dx / dist) * 0.016
                in_y = v.co.y - (dy / dist) * 0.016
                in_z = v.co.z + 0.008
            else:
                in_x, in_y, in_z = v.co.x, v.co.y, v.co.z + 0.008

            v_in = bm.verts.new((in_x, in_y, in_z))
            inner_collar_verts.append(v_in)

        for k in range(n_c):
            k_next = (k + 1) % n_c
            v_out1 = neck_boundary_verts[k]
            v_out2 = neck_boundary_verts[k_next]
            v_in1 = inner_collar_verts[k]
            v_in2 = inner_collar_verts[k_next]

            if (v_out1.co - v_out2.co).length < 0.10:
                f = bm.faces.new((v_out1, v_out2, v_in2, v_in1))
                f.material_index = mat_trim_idx

    # Convert BMesh to Mesh Object
    mesh = bpy.data.meshes.new("Flat_Shirt_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    shirt_obj = bpy.data.objects.new("Flat_Shirt", mesh)
    bpy.context.collection.objects.link(shirt_obj)
    bpy.context.view_layer.objects.active = shirt_obj
    shirt_obj.select_set(True)

    # Enable smooth shading across all faces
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

    # Subdivision Surface Modifier for realistic cloth smoothness
    mod_sub = shirt_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2

build_flat_shirt()