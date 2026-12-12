import bpy
import bmesh
import math
import mathutils
from mathutils import Vector

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def create_material(name, base_color, roughness=0.5, subsurface=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = base_color
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = roughness
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = subsurface
    return mat

def build_pineapple():
    clear_scene()

    # Create Materials
    mat_gold = create_material("Pineapple_Gold", (0.85, 0.52, 0.08, 1.0), roughness=0.38, subsurface=0.06)
    mat_green_gold = create_material("Pineapple_GreenGold", (0.46, 0.54, 0.12, 1.0), roughness=0.42, subsurface=0.06)
    mat_spine = create_material("Pineapple_Spine", (0.22, 0.12, 0.06, 1.0), roughness=0.60)
    mat_crown = create_material("Pineapple_Crown", (0.16, 0.34, 0.25, 1.0), roughness=0.45)

    mesh = bpy.data.meshes.new("PineappleMesh")
    obj = bpy.data.objects.new("Pineapple", mesh)
    bpy.context.collection.objects.link(obj)

    obj.data.materials.append(mat_gold)        # Index 0
    obj.data.materials.append(mat_green_gold)  # Index 1
    obj.data.materials.append(mat_spine)       # Index 2
    obj.data.materials.append(mat_crown)       # Index 3

    bm = bmesh.new()

    # --- 1. FRUIT BODY (OVOID DIAMOND GRID) ---
    N_rows = 16
    N_cols = 16
    Z_min = -1.0
    Z_max = 0.9
    R_max = 0.72

    verts_grid = []
    for u in range(N_rows + 1):
        t = u / N_rows
        z = Z_min + t * (Z_max - Z_min)
        
        # Smooth ovoid profile
        r = R_max * math.pow(math.sin(math.pi * t), 0.65)
        r = max(r, 0.06)
        
        offset = 0.5 if (u % 2 == 1) else 0.0
        row_verts = []
        for v in range(N_cols):
            theta = (v + offset) * (2.0 * math.pi / N_cols)
            p = Vector((r * math.cos(theta), r * math.sin(theta), z))
            vert = bm.verts.new(p)
            row_verts.append(vert)
        verts_grid.append(row_verts)

    # Construct diamond quad faces
    body_faces = []
    for u in range(N_rows - 1):
        for v in range(N_cols):
            if u % 2 == 0:
                p_bot   = verts_grid[u][v]
                p_right = verts_grid[u+1][v]
                p_top   = verts_grid[u+2][v]
                p_left  = verts_grid[u+1][(v - 1) % N_cols]
            else:
                p_bot   = verts_grid[u][v]
                p_right = verts_grid[u+1][(v + 1) % N_cols]
                p_top   = verts_grid[u+2][v]
                p_left  = verts_grid[u+1][v]

            try:
                f = bm.faces.new([p_bot, p_right, p_top, p_left])
                f.material_index = 0
                body_faces.append(f)
            except ValueError:
                pass

    # Detail scale segments (fruitlets)
    for f in body_faces:
        z_c = f.calc_center_median().z
        t_z = (z_c - Z_min) / (Z_max - Z_min)
        
        # Color gradient: green-gold at ends, warm gold in middle
        mat_idx = 1 if (t_z < 0.22 or t_z > 0.78) else 0
        is_bottom = (t_z < 0.38)
        
        f.material_index = mat_idx
        
        # Step 1: Inset base groove
        res1 = bmesh.ops.inset_individual(bm, faces=[f], thickness=0.016, depth=-0.01)
        if not res1['faces']:
            continue
        f1 = res1['faces'][0]
        f1.material_index = mat_idx

        # Step 2: Extrude scale body outwards
        res2 = bmesh.ops.inset_individual(bm, faces=[f1], thickness=0.038, depth=0.032)
        if not res2['faces']:
            continue
        f2 = res2['faces'][0]
        f2.material_index = mat_idx

        # Step 3: Central scale peak
        res3 = bmesh.ops.inset_individual(bm, faces=[f2], thickness=0.065, depth=0.024)
        if res3['faces']:
            f3 = res3['faces'][0]
            f3.material_index = 2 if is_bottom else mat_idx
            
            # Pull peak point outward along face normal
            norm = f3.normal
            for v in f3.verts:
                v.co += norm * 0.012

    # --- 2. STEM & BASE CAP ---
    stem_r = 0.08
    stem_len = 0.22
    N_stem = 10
    z_bot = Z_min - stem_len
    
    stem_top = []
    stem_bot = []
    stem_inner = []
    
    for i in range(N_stem):
        a = i * (2.0 * math.pi / N_stem)
        ca, sa = math.cos(a), math.sin(a)
        stem_top.append(bm.verts.new(Vector((stem_r * ca, stem_r * sa, Z_min))))
        stem_bot.append(bm.verts.new(Vector((stem_r * 0.82 * ca, stem_r * 0.82 * sa, z_bot))))
        stem_inner.append(bm.verts.new(Vector((stem_r * 0.3 * ca, stem_r * 0.3 * sa, z_bot - 0.02))))

    for i in range(N_stem):
        i_next = (i + 1) % N_stem
        # Outer stem wall
        f_st = bm.faces.new([stem_top[i], stem_top[i_next], stem_bot[i_next], stem_bot[i]])
        f_st.material_index = 2
        # Stem bottom cap
        f_cap = bm.faces.new([stem_bot[i], stem_bot[i_next], stem_inner[i_next], stem_inner[i]])
        f_cap.material_index = 2

    # Bottom cap quad ring connecting to stem
    bot_ring = verts_grid[0]
    for i in range(N_cols):
        i_next = (i + 1) % N_cols
        s_i = i % N_stem
        s_next = (i + 1) % N_stem
        try:
            f_bcap = bm.faces.new([bot_ring[i], bot_ring[i_next], stem_top[s_next], stem_top[s_i]])
            f_bcap.material_index = 2
        except ValueError:
            pass

    # --- 3. CROWN ROSETTE (SWORD LEAVES) ---
    N_leaves = 58
    golden_angle = 2.39996323  # Radians (~137.5 degrees)
    N_steps = 10
    N_width = 4

    for k in range(N_leaves):
        t = k / N_leaves  # 0 at center top to 1 at outer crown
        angle = k * golden_angle
        
        r_base = 0.02 + 0.20 * math.pow(t, 0.75)
        z_base = Z_max - 0.02 + 0.16 * (1.0 - t)
        
        tilt_deg = 5.0 + 72.0 * math.pow(t, 1.25)
        tilt_rad = math.radians(tilt_deg)
        
        length = 0.65 + 0.75 * (1.0 - 0.35 * t)
        max_width = 0.045 + 0.075 * math.sqrt(t)
        arch = 0.12 + 0.55 * math.pow(t, 1.4)
        
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        
        dir_rad = Vector((cos_a, sin_a, 0.0))
        dir_width = Vector((-sin_a, cos_a, 0.0))
        dir_up = Vector((0.0, 0.0, 1.0))
        
        grid = []
        curr_r = r_base
        curr_z = z_base
        ds = length / N_steps
        
        for i in range(N_steps + 1):
            s = i / N_steps
            curr_tilt = tilt_rad + arch * math.pow(s, 1.3)
            
            if i > 0:
                curr_r += ds * math.sin(curr_tilt)
                curr_z += ds * math.cos(curr_tilt)
                
            w_s = max_width * (1.0 - math.pow(s, 1.5)) * (0.35 + 0.65 * math.sin(math.pi * math.pow(s, 0.65)))
            w_s = max(w_s, 0.004)
            
            center_pos = dir_rad * curr_r + dir_up * curr_z
            
            row = []
            for j in range(N_width + 1):
                wf = -1.0 + 2.0 * j / N_width
                # V-shape keel depth along leaf centerline
                keel = -0.32 * max_width * (1.0 - wf * wf) * (1.0 - 0.45 * s)
                
                pos = center_pos + dir_width * (wf * w_s * 0.5) + dir_up * keel
                v = bm.verts.new(pos)
                row.append(v)
            grid.append(row)
            
        for i in range(N_steps):
            for j in range(N_width):
                v0 = grid[i][j]
                v1 = grid[i][j+1]
                v2 = grid[i+1][j+1]
                v3 = grid[i+1][j]
                f_leaf = bm.faces.new([v0, v1, v2, v3])
                f_leaf.material_index = 3

    # Finalize BMesh
    bm.to_mesh(mesh)
    bm.free()

    mesh.update()

    # Smooth Shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision Surface Modifier
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Center object origin at geometry bounding center
    bbox = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    z_coords = [p.z for p in bbox]
    z_mid = (max(z_coords) + min(z_coords)) / 2.0
    obj.location.z -= z_mid

build_pineapple()