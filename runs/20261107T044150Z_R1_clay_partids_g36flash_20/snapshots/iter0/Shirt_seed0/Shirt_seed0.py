import bpy
import bmesh
import math

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for collection in (bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.images):
        for item in list(collection):
            collection.remove(item)

def build_materials():
    # Base Blush Pink Material
    mat_blush = bpy.data.materials.new(name="Blush_Fabric")
    mat_blush.use_nodes = True
    nodes_b = mat_blush.node_tree.nodes
    bsdf_b = nodes_b.get("Principled BSDF")
    if bsdf_b:
        bsdf_b.inputs['Base Color'].default_value = (0.91, 0.68, 0.71, 1.0)
        bsdf_b.inputs['Roughness'].default_value = 0.75

    # Dark Patterned Trim Material
    mat_trim = bpy.data.materials.new(name="Dark_Patterned_Trim")
    mat_trim.use_nodes = True
    nodes_t = mat_trim.node_tree.nodes
    links_t = mat_trim.node_tree.links
    bsdf_t = nodes_t.get("Principled BSDF")
    if bsdf_t:
        bsdf_t.inputs['Roughness'].default_value = 0.55
        
        tex_wave = nodes_t.new(type='ShaderNodeTexWave')
        if hasattr(tex_wave, 'wave_type'):
            tex_wave.wave_type = 'BANDS'
        tex_wave.inputs['Scale'].default_value = 50.0

        ramp = nodes_t.new(type='ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].position = 0.35
        ramp.color_ramp.elements[0].color = (0.08, 0.09, 0.12, 1.0)
        ramp.color_ramp.elements[1].position = 0.65
        ramp.color_ramp.elements[1].color = (0.22, 0.16, 0.20, 1.0)

        links_t.new(tex_wave.outputs[0], ramp.inputs[0])
        links_t.new(ramp.outputs[0], bsdf_t.inputs['Base Color'])

    return mat_blush, mat_trim

def get_torso_z(x, y):
    # Base Z elevation giving fabric volume laid on surface
    r_sq = (x / 0.24)**2 + (y / 0.40)**2
    z = max(0.0, 0.018 * (1.0 - min(1.0, r_sq)))
    # Natural cloth wrinkles and drape folds
    z += 0.003 * math.sin(x * 24.0 + y * 16.0)
    z += 0.002 * math.cos(x * 38.0 - y * 22.0)
    z += 0.0015 * math.sin(y * 28.0)
    return z

def create_garment():
    clear_scene()
    mat_blush, mat_trim = build_materials()

    bm = bmesh.new()

    # --- 1. TORSO GRID ---
    cols = 28
    rows = 36
    x_half = 0.22
    y_min, y_max = -0.38, 0.22

    neck_cx, neck_cy = 0.0, 0.15
    neck_rx, neck_ry = 0.09, 0.07

    torso_grid = [[None for _ in range(rows + 1)] for _ in range(cols + 1)]

    for i in range(cols + 1):
        u = i / cols
        x = (u - 0.5) * (2.0 * x_half)
        for j in range(rows + 1):
            v = j / rows
            y = y_min + v * (y_max - y_min)

            # Shoulder line angle cut
            abs_x = abs(x)
            max_y = y_max
            if abs_x > 0.08:
                max_y = y_max - (abs_x - 0.08) * 0.42
            if y > max_y:
                continue

            # Neck cutout check
            neck_val = ((x - neck_cx) / neck_rx)**2 + ((y - neck_cy) / neck_ry)**2
            if neck_val < 0.96:
                continue

            z = get_torso_z(x, y)
            torso_grid[i][j] = bm.verts.new((x, y, z))

    # Construct Torso Faces
    for i in range(cols):
        for j in range(rows):
            v00 = torso_grid[i][j]
            v10 = torso_grid[i+1][j]
            v11 = torso_grid[i+1][j+1]
            v01 = torso_grid[i][j+1]

            if v00 and v10 and v11 and v01:
                f = bm.faces.new((v00, v10, v11, v01))
                f.smooth = True
                # Bottom Hem Trim
                if j <= 2:
                    f.material_index = 1
                else:
                    f.material_index = 0

    # --- 2. SLEEVES ---
    s_cols = 18
    s_rows = 14

    def build_sleeve(side_sign):
        slv_grid = [[None for _ in range(s_rows + 1)] for _ in range(s_cols + 1)]

        for i in range(s_cols + 1):
            t = i / s_cols  # 0 at shoulder, 1 at cuff
            x = side_sign * (0.20 + t * 0.36)
            y_mid = 0.17 - t * 0.12
            half_w = 0.125 - t * 0.035

            for j in range(s_rows + 1):
                s = j / s_rows
                y = y_mid + (s - 0.5) * (2.0 * half_w)

                # Arms raised from body surface profile
                lift = 0.042 * math.sin(t * math.pi) + 0.012 * (1.0 - (s - 0.5)**2)
                arch = 0.016 * (1.0 - (2.0 * (s - 0.5))**2)
                wrinkle = 0.003 * math.sin(t * 30.0 + s * 14.0) + 0.002 * math.cos(t * 45.0)

                z = lift + arch + wrinkle
                slv_grid[i][j] = bm.verts.new((x, y, z))

        for i in range(s_cols):
            for j in range(s_rows):
                v00 = slv_grid[i][j]
                v10 = slv_grid[i+1][j]
                v11 = slv_grid[i+1][j+1]
                v01 = slv_grid[i][j+1]

                if side_sign > 0:
                    f = bm.faces.new((v00, v01, v11, v10))
                else:
                    f = bm.faces.new((v00, v10, v11, v01))
                f.smooth = True

                # Cuff Trim at sleeve end
                if i >= s_cols - 2:
                    f.material_index = 1
                else:
                    f.material_index = 0

    build_sleeve(-1.0)
    build_sleeve(1.0)

    # --- 3. NECK COLLAR TRIM RING ---
    collar_segs = 36
    collar_w = 0.02
    v_inner = []
    v_outer = []

    for k in range(collar_segs):
        ang = (k / collar_segs) * 2.0 * math.pi
        ca, sa = math.cos(ang), math.sin(ang)

        xi = neck_cx + neck_rx * ca
        yi = neck_cy + neck_ry * sa
        zi = get_torso_z(xi, yi) + 0.003

        xo = neck_cx + (neck_rx + collar_w) * ca
        yo = neck_cy + (neck_ry + collar_w) * sa
        zo = get_torso_z(xo, yo) + 0.005

        v_inner.append(bm.verts.new((xi, yi, zi)))
        v_outer.append(bm.verts.new((xo, yo, zo)))

    for k in range(collar_segs):
        kn = (k + 1) % collar_segs
        vi0, vi1 = v_inner[k], v_inner[kn]
        vo0, vo1 = v_outer[k], v_outer[kn]
        f = bm.faces.new((vi0, vi1, vo1, vo0))
        f.smooth = True
        f.material_index = 1

    # Merge seam vertices and recalculate normals
    bmesh.ops.find_doubles(bm, verts=bm.verts, dist=0.008)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Garment_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Shirt_Garment", mesh)
    bpy.context.collection.objects.link(obj)

    obj.data.materials.append(mat_blush)
    obj.data.materials.append(mat_trim)

    # Fabric thickness modifier
    mod_sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.003
    mod_sol.offset = -1.0

    # Smooth curve subdivision surface
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2

    obj.location = (0, 0, 0)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

if __name__ == "__main__":
    create_garment()