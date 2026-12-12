import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

# Set random seed for reproducibility
random.seed(42)

# Clear default scene reliably
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

# Create Materials with muted green tones
def create_materials():
    # Leaf material: Deep muted olive green
    mat_leaf = bpy.data.materials.new(name="Mat_Veratrum_Leaf")
    mat_leaf.use_nodes = True
    nodes_leaf = mat_leaf.node_tree.nodes
    bsdf_leaf = nodes_leaf.get("Principled BSDF")
    if bsdf_leaf:
        bsdf_leaf.inputs["Base Color"].default_value = (0.11, 0.18, 0.08, 1.0)
        bsdf_leaf.inputs["Roughness"].default_value = 0.35

    # Stem material: Slightly lighter muted green
    mat_stem = bpy.data.materials.new(name="Mat_Veratrum_Stem")
    mat_stem.use_nodes = True
    nodes_stem = mat_stem.node_tree.nodes
    bsdf_stem = nodes_stem.get("Principled BSDF")
    if bsdf_stem:
        bsdf_stem.inputs["Base Color"].default_value = (0.16, 0.26, 0.11, 1.0)
        bsdf_stem.inputs["Roughness"].default_value = 0.40

    # Floret material: Pale muted yellow-green
    mat_floret = bpy.data.materials.new(name="Mat_Veratrum_Floret")
    mat_floret.use_nodes = True
    nodes_floret = mat_floret.node_tree.nodes
    bsdf_floret = nodes_floret.get("Principled BSDF")
    if bsdf_floret:
        bsdf_floret.inputs["Base Color"].default_value = (0.32, 0.42, 0.20, 1.0)
        bsdf_floret.inputs["Roughness"].default_value = 0.45

    return mat_leaf, mat_stem, mat_floret

mat_leaf, mat_stem, mat_floret = create_materials()

# Generate a broad, longitudinally ribbed (pleated) leaf
def build_leaf(name, length=0.60, max_width=0.18, pleat_count=7, arch_amount=0.28):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bm = bmesh.new()

    rows = 30
    cols = pleat_count * 2 + 1

    grid = []
    for r in range(rows):
        u = r / (rows - 1)
        
        # Width envelope for broad elliptic leaf with sheathing base and tapered tip
        if u < 0.15:
            w_env = 0.3 + 0.7 * (u / 0.15)
        else:
            w_env = math.sin(math.pi * ((1.0 - u) / 0.85) ** 0.65)
        w_env = max(0.005, w_env)

        # Arching curvature along length
        y = u * length
        z_arch = -arch_amount * (u ** 2.2) + 0.03 * math.sin(u * math.pi)

        row_verts = []
        for c in range(cols):
            v = (c / (cols - 1)) - 0.5
            x = v * max_width * w_env

            # Parallel longitudinal pleating (accordion shape)
            pleat = math.cos(c * math.pi) * 0.014 * w_env * (1.0 - 0.8 * (v**2))
            
            # Central trough/rib
            center_fold = -0.012 * (1.0 - abs(v)*2) * w_env

            # Base sheathing curve
            sheath = (1.0 - u/0.25) * 0.02 * (1.0 - (2*v)**2) if u < 0.25 else 0.0

            pos = Vector((x, y, z_arch + pleat + center_fold + sheath))
            vert = bm.verts.new(pos)
            row_verts.append(vert)
        grid.append(row_verts)

    # Face creation
    for r in range(rows - 1):
        for c in range(cols - 1):
            v1 = grid[r][c]
            v2 = grid[r][c+1]
            v3 = grid[r+1][c+1]
            v4 = grid[r+1][c]
            bm.faces.new((v1, v2, v3, v4))

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(mat_leaf)

    # Solidify & Subsurf
    mod_sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.0015
    
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 1
    mod_sub.render_levels = 1

    return obj

# Create Rosette at base
def create_leafy_base():
    base_group = []
    num_leaves = 15
    golden_angle = 2.39996 # ~137.5 degrees

    for i in range(num_leaves):
        t = i / (num_leaves - 1)
        length = 0.65 - t * 0.25
        width = 0.20 - t * 0.08
        arch = 0.35 - t * 0.15

        leaf_obj = build_leaf(f"Leaf_{i}", length=length, max_width=width, pleat_count=7, arch_amount=arch)
        
        angle = i * golden_angle + random.uniform(-0.06, 0.06)
        tilt = math.radians(72.0 - t * 48.0)
        z_pos = t * 0.20

        leaf_obj.location = Vector((0, 0, z_pos))
        leaf_obj.rotation_mode = 'XYZ'
        leaf_obj.rotation_euler = Euler((tilt, 0, angle), 'ZXY')

        base_group.append(leaf_obj)

    return base_group

# Helper: Compute stalk curve point & tangent for arching stalk
def get_stalk_point_and_tangent(t, stem_height=1.25, arch_dist=0.42):
    bend_angle = math.radians(35)
    cos_b, sin_b = math.cos(bend_angle), math.sin(bend_angle)
    
    dt = 0.001
    t_n = min(1.0, t + dt)
    t_p = max(0.0, t - dt)
    
    def calc_pos(param):
        lat = arch_dist * (param ** 1.65)
        z = stem_height * (param - 0.15 * (param ** 2.8))
        return Vector((lat * cos_b, lat * sin_b, z))
    
    pos = calc_pos(t)
    tangent = (calc_pos(t_n) - calc_pos(t_p)).normalized()
    return pos, tangent

# Helper: Compute transform matrix for orientation
def get_transform_matrix(pos, dir_vec, scale=1.0, twist=0.0):
    z_axis = dir_vec.normalized()
    if abs(z_axis.z) < 0.99:
        x_axis = z_axis.cross(Vector((0, 0, 1))).normalized()
    else:
        x_axis = z_axis.cross(Vector((1, 0, 0))).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    
    rot = Matrix([
        [x_axis.x, y_axis.x, z_axis.x],
        [x_axis.y, y_axis.y, z_axis.y],
        [x_axis.z, y_axis.z, z_axis.z]
    ])
    
    if twist != 0.0:
        rot = rot @ Matrix.Rotation(twist, 3, 'Z')
        
    return Matrix.Translation(pos) @ rot.to_4x4() @ Matrix.Scale(scale, 4)

# Helper: Append floret or bud geometry directly into a BMesh
def add_floret_geometry(bm, transform_m, is_bud=False):
    if not is_bud:
        # Open Star-shaped Floret (6 tepals, pistil, stamens, pedicel)
        # 1. Pedicel tube
        ped_verts = []
        for i in range(4):
            a = i * math.pi / 2
            v_bot = transform_m @ Vector((0.0008 * math.cos(a), 0.0008 * math.sin(a), 0.0))
            v_top = transform_m @ Vector((0.0010 * math.cos(a), 0.0010 * math.sin(a), 0.006))
            ped_verts.append((bm.verts.new(v_bot), bm.verts.new(v_top)))
        for i in range(4):
            v1, v2 = ped_verts[i]
            v4, v3 = ped_verts[(i + 1) % 4]
            f = bm.faces.new((v1, v2, v3, v4))
            f.smooth = True

        # 2. 6 Starry Tepals
        for i in range(6):
            a = i * math.pi / 3
            cos_a, sin_a = math.cos(a), math.sin(a)
            
            p_base = transform_m @ Vector((0.001 * cos_a, 0.001 * sin_a, 0.006))
            p_mr = transform_m @ Vector((0.0045 * cos_a + 0.0022 * sin_a, 0.0045 * sin_a - 0.0022 * cos_a, 0.007))
            p_tip = transform_m @ Vector((0.009 * cos_a, 0.009 * sin_a, 0.008))
            p_ml = transform_m @ Vector((0.0045 * cos_a - 0.0022 * sin_a, 0.0045 * sin_a + 0.0022 * cos_a, 0.007))
            
            vb = bm.verts.new(p_base)
            vmr = bm.verts.new(p_mr)
            vtip = bm.verts.new(p_tip)
            vml = bm.verts.new(p_ml)
            f = bm.faces.new((vb, vmr, vtip, vml))
            f.smooth = True

        # 3. Central Ovary Cone
        ovary_base = []
        for i in range(6):
            a = i * math.pi / 3
            p_ov = transform_m @ Vector((0.0018 * math.cos(a), 0.0018 * math.sin(a), 0.0062))
            ovary_base.append(bm.verts.new(p_ov))
        v_top = bm.verts.new(transform_m @ Vector((0, 0, 0.010)))
        for i in range(6):
            f = bm.faces.new((ovary_base[i], ovary_base[(i + 1) % 6], v_top))
            f.smooth = True

        # 4. Stamens
        for i in range(6):
            a = i * math.pi / 3 + math.pi / 6
            cos_a, sin_a = math.cos(a), math.sin(a)
            p_st_base = transform_m @ Vector((0.0012 * cos_a, 0.0012 * sin_a, 0.0065))
            p_st_tip = transform_m @ Vector((0.0035 * cos_a, 0.0035 * sin_a, 0.0095))
            
            v_sb = bm.verts.new(p_st_base)
            v_st = bm.verts.new(p_st_tip)
            p_a1 = transform_m @ Vector((0.0038 * cos_a + 0.0006 * sin_a, 0.0038 * sin_a - 0.0006 * cos_a, 0.0098))
            p_a2 = transform_m @ Vector((0.0038 * cos_a - 0.0006 * sin_a, 0.0038 * sin_a + 0.0006 * cos_a, 0.0098))
            v_a1 = bm.verts.new(p_a1)
            v_a2 = bm.verts.new(p_a2)
            f1 = bm.faces.new((v_sb, v_st, v_a1))
            f2 = bm.faces.new((v_sb, v_a1, v_a2))
            f3 = bm.faces.new((v_sb, v_a2, v_st))
            f1.smooth = f2.smooth = f3.smooth = True
    else:
        # Bud Geometry (Ovoid closed floret)
        ped_verts = []
        for i in range(4):
            a = i * math.pi / 2
            v_bot = transform_m @ Vector((0.0007 * math.cos(a), 0.0007 * math.sin(a), 0.0))
            v_top = transform_m @ Vector((0.0009 * math.cos(a), 0.0009 * math.sin(a), 0.004))
            ped_verts.append((bm.verts.new(v_bot), bm.verts.new(v_top)))
        for i in range(4):
            v1, v2 = ped_verts[i]
            v4, v3 = ped_verts[(i + 1) % 4]
            f = bm.faces.new((v1, v2, v3, v4))
            f.smooth = True

        mid_verts = []
        for i in range(6):
            a = i * math.pi / 3
            p_m = transform_m @ Vector((0.0026 * math.cos(a), 0.0026 * math.sin(a), 0.007))
            mid_verts.append(bm.verts.new(p_m))
            
        v_base = bm.verts.new(transform_m @ Vector((0, 0, 0.004)))
        v_tip = bm.verts.new(transform_m @ Vector((0, 0, 0.011)))
        
        for i in range(6):
            f1 = bm.faces.new((v_base, mid_verts[i], mid_verts[(i + 1) % 6]))
            f2 = bm.faces.new((mid_verts[i], v_tip, mid_verts[(i + 1) % 6]))
            f1.smooth = f2.smooth = True

# Build complete arching flower stalk with dense florets & side racemes
def create_flower_stalk_and_inflorescence():
    bm_stalk = bmesh.new()
    bm_florets = bmesh.new()

    stem_height = 1.25
    arch_dist = 0.42
    num_pts = 50

    # 1. Main Arching Stem Tube
    points = []
    tangents = []
    radii = []
    
    for i in range(num_pts):
        t = i / (num_pts - 1)
        pos, tang = get_stalk_point_and_tangent(t, stem_height, arch_dist)
        r = 0.014 * (1.0 - 0.75 * t)
        points.append(pos)
        tangents.append(tang)
        radii.append(r)

    prev_ring = None
    segments = 10
    for i in range(num_pts):
        pt = points[i]
        tang = tangents[i]
        r = radii[i]
        
        rot_q = Vector((0, 0, 1)).rotation_difference(tang)
        
        ring = []
        for s in range(segments):
            angle = s * (2 * math.pi / segments)
            lp = Vector((r * math.cos(angle), r * math.sin(angle), 0))
            wp = pt + (rot_q @ lp)
            ring.append(bm_stalk.verts.new(wp))

        if prev_ring:
            for s in range(segments):
                v1 = prev_ring[s]
                v2 = prev_ring[(s + 1) % segments]
                v3 = ring[(s + 1) % segments]
                v4 = ring[s]
                f = bm_stalk.faces.new((v1, v2, v3, v4))
                f.smooth = True
        prev_ring = ring

    # 2. Side Raceme Branches and Dense Florets
    num_branches = 16
    golden_angle = 2.39996

    for b in range(num_branches):
        tb = 0.35 + 0.53 * (b / (num_branches - 1))
        idx = int(tb * (num_pts - 1))
        P_stem = points[idx]
        T_stem = tangents[idx]

        if abs(T_stem.z) < 0.99:
            Right = T_stem.cross(Vector((0, 0, 1))).normalized()
        else:
            Right = T_stem.cross(Vector((1, 0, 0))).normalized()
        Forward = Right.cross(T_stem).normalized()

        a_br = b * golden_angle
        radial_dir = (math.cos(a_br) * Right + math.sin(a_br) * Forward).normalized()
        V_br = (radial_dir + T_stem * 0.60).normalized()

        branch_len = max(0.04, 0.24 * ((1.0 - (tb - 0.35) / 0.53) ** 0.8))

        num_br_pts = 12
        br_pts = []
        for k in range(num_br_pts):
            tk = k / (num_br_pts - 1)
            p_br = P_stem + V_br * (tk * branch_len) + Vector((0, 0, -0.018 * (tk ** 2)))
            br_pts.append(p_br)

        # Build Side Branch Tube
        prev_br_ring = None
        for k in range(num_br_pts):
            tk = k / (num_br_pts - 1)
            r_br = 0.0035 * (1.0 - 0.6 * tk)
            p_k = br_pts[k]
            tang_k = (br_pts[min(k+1, num_br_pts-1)] - br_pts[max(k-1, 0)]).normalized()
            rot_q_br = Vector((0, 0, 1)).rotation_difference(tang_k)

            ring = []
            for s in range(6):
                a_s = s * (2 * math.pi / 6)
                lp = Vector((r_br * math.cos(a_s), r_br * math.sin(a_s), 0))
                wp = p_k + (rot_q_br @ lp)
                ring.append(bm_stalk.verts.new(wp))

            if prev_br_ring:
                for s in range(6):
                    f = bm_stalk.faces.new((prev_br_ring[s], prev_br_ring[(s + 1) % 6], ring[(s + 1) % 6], ring[s]))
                    f.smooth = True
            prev_br_ring = ring

        # Add Dense Florets along the Branch
        for k in range(1, num_br_pts):
            tk = k / (num_br_pts - 1)
            p_node = br_pts[k]
            tang_br = (br_pts[min(k+1, num_br_pts-1)] - br_pts[max(k-1, 0)]).normalized()
            
            if abs(tang_br.z) < 0.99:
                r_axis = tang_br.cross(Vector((0, 0, 1))).normalized()
            else:
                r_axis = tang_br.cross(Vector((1, 0, 0))).normalized()
            f_axis = r_axis.cross(tang_br).normalized()

            num_fl_node = 3 if tk < 0.8 else 2
            for f_idx in range(num_fl_node):
                angle_fl = f_idx * (2 * math.pi / num_fl_node) + k * 1.3
                out_dir = (math.cos(angle_fl) * r_axis + math.sin(angle_fl) * f_axis + tang_br * 0.3).normalized()
                p_fl_base = p_node + (math.cos(angle_fl) * r_axis + math.sin(angle_fl) * f_axis) * (0.003 * (1.0 - 0.5 * tk))

                is_bud = (tk >= 0.78) or (b >= 13 and tk >= 0.5)
                sc = (1.0 - 0.3 * tk) * random.uniform(0.85, 1.15)
                tw = random.uniform(0, 6.28)

                trans_m = get_transform_matrix(p_fl_base, out_dir, scale=sc, twist=tw)
                add_floret_geometry(bm_florets, trans_m, is_bud=is_bud)

    # 3. Dense Terminal Florets along Upper Main Stalk
    for i in range(int(0.42 * num_pts), num_pts):
        t = i / (num_pts - 1)
        P_m = points[i]
        T_m = tangents[i]

        if abs(T_m.z) < 0.99:
            r_m = T_m.cross(Vector((0, 0, 1))).normalized()
        else:
            r_m = T_m.cross(Vector((1, 0, 0))).normalized()
        f_m = r_m.cross(T_m).normalized()

        num_fl_m = 3 if t < 0.88 else 2
        for f_idx in range(num_fl_m):
            angle_fl = f_idx * (2 * math.pi / num_fl_m) + i * 2.1
            stem_r = radii[i]
            out_dir = (math.cos(angle_fl) * r_m + math.sin(angle_fl) * f_m + T_m * 0.25).normalized()
            p_fl_base = P_m + (math.cos(angle_fl) * r_m + math.sin(angle_fl) * f_m) * stem_r

            is_bud = (t >= 0.90)
            sc = (1.0 - 0.25 * t) * random.uniform(0.85, 1.15)
            tw = random.uniform(0, 6.28)

            trans_m = get_transform_matrix(p_fl_base, out_dir, scale=sc, twist=tw)
            add_floret_geometry(bm_florets, trans_m, is_bud=is_bud)

    # Create Objects from BMeshes
    stalk_mesh = bpy.data.meshes.new("FlowerStalkMesh")
    bm_stalk.to_mesh(stalk_mesh)
    bm_stalk.free()
    stalk_obj = bpy.data.objects.new("Veratrum_Stalk", stalk_mesh)
    stalk_obj.data.materials.append(mat_stem)

    mod_sub = stalk_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 1

    floret_mesh = bpy.data.meshes.new("FloretMesh")
    bm_florets.to_mesh(floret_mesh)
    bm_florets.free()
    floret_obj = bpy.data.objects.new("Veratrum_Florets", floret_mesh)
    floret_obj.data.materials.append(mat_floret)

    return stalk_obj, floret_obj

# Assemble complete plant
collection = bpy.context.collection

# 1. Base Rosette
rosette_leaves = create_leafy_base()
for leaf in rosette_leaves:
    collection.objects.link(leaf)

# 2. Arching Stalk & Clustered Florets
stalk_obj, floret_obj = create_flower_stalk_and_inflorescence()
collection.objects.link(stalk_obj)
collection.objects.link(floret_obj)
