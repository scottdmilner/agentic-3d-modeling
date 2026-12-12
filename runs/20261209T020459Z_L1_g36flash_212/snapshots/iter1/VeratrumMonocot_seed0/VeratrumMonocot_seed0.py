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
        bsdf_floret.inputs["Base Color"].default_value = (0.30, 0.40, 0.18, 1.0)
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

# Helper: Add pedicel tube into BMESH
def add_pedicel_bmesh(bm, p_start, p_end, radius=0.0009):
    vec = p_end - p_start
    length = vec.length
    if length < 0.0005:
        return
    dir_z = vec.normalized()
    rot_q = Vector((0, 0, 1)).rotation_difference(dir_z)
    
    ring1 = []
    ring2 = []
    for s in range(4):
        a = s * (math.pi / 2.0)
        lp = Vector((radius * math.cos(a), radius * math.sin(a), 0.0))
        ring1.append(bm.verts.new(p_start + (rot_q @ lp)))
        ring2.append(bm.verts.new(p_end + (rot_q @ lp)))
        
    for s in range(4):
        s_next = (s + 1) % 4
        bm.faces.new((ring1[s], ring1[s_next], ring2[s_next], ring2[s]))

# Helper: Add detailed 6-tepaled floret or bud into BMESH
def add_floret_bmesh(bm, matrix, scale=1.0, is_bud=False):
    if is_bud:
        segments = 6
        bud_r = 0.003 * scale
        bud_h = 0.008 * scale
        
        v_base = bm.verts.new(matrix @ Vector((0, 0, 0)))
        v_top = bm.verts.new(matrix @ Vector((0, 0, bud_h)))
        
        mid_verts = []
        for i in range(segments):
            ang = i * (2 * math.pi / segments)
            px = bud_r * math.cos(ang)
            py = bud_r * math.sin(ang)
            pz = bud_h * 0.45
            mid_verts.append(bm.verts.new(matrix @ Vector((px, py, pz))))
            
        for i in range(segments):
            i_next = (i + 1) % segments
            bm.faces.new((v_base, mid_verts[i], mid_verts[i_next]))
            bm.faces.new((mid_verts[i], v_top, mid_verts[i_next]))

    else:
        num_tepals = 6
        floret_r = 0.010 * scale
        
        v_center = bm.verts.new(matrix @ Vector((0, 0, 0.001 * scale)))
        v_ovary_top = bm.verts.new(matrix @ Vector((0, 0, 0.0035 * scale)))
        
        for i in range(num_tepals):
            ang = i * (2 * math.pi / num_tepals)
            ang_l = ang - 0.28
            ang_r = ang + 0.28
            
            p_base_l = matrix @ Vector((0.0018 * scale * math.cos(ang_l), 0.0018 * scale * math.sin(ang_l), 0.0008 * scale))
            p_base_r = matrix @ Vector((0.0018 * scale * math.cos(ang_r), 0.0018 * scale * math.sin(ang_r), 0.0008 * scale))
            
            mid_r = floret_r * 0.55
            p_mid_l = matrix @ Vector((mid_r * math.cos(ang - 0.20), mid_r * math.sin(ang - 0.20), 0.0022 * scale))
            p_mid_r = matrix @ Vector((mid_r * math.cos(ang + 0.20), mid_r * math.sin(ang + 0.20), 0.0022 * scale))
            
            p_tip = matrix @ Vector((floret_r * math.cos(ang), floret_r * math.sin(ang), 0.0028 * scale))
            
            v_bl = bm.verts.new(p_base_l)
            v_br = bm.verts.new(p_base_r)
            v_ml = bm.verts.new(p_mid_l)
            v_mr = bm.verts.new(p_mid_r)
            v_tip = bm.verts.new(p_tip)
            
            bm.faces.new((v_bl, v_ml, v_mr, v_br))
            bm.faces.new((v_ml, v_tip, v_mr))
            bm.faces.new((v_center, v_br, v_bl))
            bm.faces.new((v_center, v_bl, v_ovary_top))
            
            p_stamen = matrix @ Vector((0.0035 * scale * math.cos(ang), 0.0035 * scale * math.sin(ang), 0.003 * scale))
            v_stam = bm.verts.new(p_stamen)
            bm.faces.new((v_center, v_br, v_stam))

# Build long arching stalk with rich panicle raceme florets
def build_flower_stalk():
    num_pts = 60
    stem_height = 1.30

    points = []
    radii = []
    tangents = []

    # Calculate smooth arching stem curve swaying outward from center
    for i in range(num_pts):
        t = i / (num_pts - 1)
        z = t * stem_height
        sway = math.sin(t * math.pi * 0.75)
        x = 0.35 * (t ** 1.3) + 0.08 * sway
        y = 0.20 * (t ** 1.2)
        r = 0.014 * (1.0 - 0.72 * (t ** 0.8))
        points.append(Vector((x, y, z)))
        radii.append(r)

    for i in range(num_pts):
        if i == 0:
            tang = (points[1] - points[0]).normalized()
        elif i == num_pts - 1:
            tang = (points[-1] - points[-2]).normalized()
        else:
            tang = (points[i+1] - points[i-1]).normalized()
        tangents.append(tang)

    bm_stem = bmesh.new()
    bm_floret = bmesh.new()

    # 1. Main Stem Tube
    prev_ring = None
    segments = 10
    for i, pt in enumerate(points):
        r = radii[i]
        tang = tangents[i]
        rot_q = Vector((0, 0, 1)).rotation_difference(tang)

        ring_verts = []
        for s in range(segments):
            angle = s * (2 * math.pi / segments)
            lp = Vector((r * math.cos(angle), r * math.sin(angle), 0))
            wp = pt + (rot_q @ lp)
            v = bm_stem.verts.new(wp)
            ring_verts.append(v)

        if prev_ring:
            for s in range(segments):
                v1 = prev_ring[s]
                v2 = prev_ring[(s + 1) % segments]
                v3 = ring_verts[(s + 1) % segments]
                v4 = ring_verts[s]
                bm_stem.faces.new((v1, v2, v3, v4))
        prev_ring = ring_verts

    v_cap_top = bm_stem.verts.new(points[-1])
    for s in range(segments):
        bm_stem.faces.new((prev_ring[s], prev_ring[(s + 1) % segments], v_cap_top))

    # 2. Side Raceme Branches along upper half of stem
    num_branches = 16
    golden_angle = 2.39996

    for b in range(num_branches):
        tb = 0.35 + 0.58 * (b / num_branches)
        idx = int(tb * (num_pts - 1))
        attach_pt = points[idx]

        branch_angle = b * golden_angle + random.uniform(-0.1, 0.1)
        
        out_x = math.cos(branch_angle)
        out_y = math.sin(branch_angle)
        dir_vec = Vector((out_x, out_y, 0.35)).normalized()

        branch_len = (0.24 - (tb - 0.35) * 0.22) * random.uniform(0.9, 1.1)
        branch_len = max(0.04, branch_len)

        br_segs = 8
        br_pts = []
        for k in range(br_segs):
            tk = k / (br_segs - 1)
            p_br = attach_pt + dir_vec * (tk * branch_len) + Vector((0, 0, -0.02 * (tk**2)))
            br_pts.append(p_br)

        prev_br_ring = None
        br_sides = 6
        for k, pt_b in enumerate(br_pts):
            r_b = 0.0035 * (1.0 - 0.6 * (k / (br_segs - 1)))
            if k < br_segs - 1:
                tang_b = (br_pts[k+1] - br_pts[max(k-1, 0)]).normalized()
            else:
                tang_b = (br_pts[-1] - br_pts[-2]).normalized()
            rot_q_b = Vector((0, 0, 1)).rotation_difference(tang_b)

            ring = []
            for s in range(br_sides):
                a_s = s * (2 * math.pi / br_sides)
                lp = Vector((r_b * math.cos(a_s), r_b * math.sin(a_s), 0))
                wp = pt_b + (rot_q_b @ lp)
                ring.append(bm_stem.verts.new(wp))

            if prev_br_ring:
                for s in range(br_sides):
                    bm_stem.faces.new((prev_br_ring[s], prev_br_ring[(s+1)%br_sides], ring[(s+1)%br_sides], ring[s]))
            prev_br_ring = ring

        # Dense clusters of florets along this branch
        num_nodes = max(3, int(br_segs * 1.5))
        for n in range(num_nodes):
            tn = (n + 1) / (num_nodes + 1)
            k_float = tn * (br_segs - 1)
            k_idx = int(k_float)
            k_frac = k_float - k_idx
            if k_idx >= br_segs - 1:
                p_node = br_pts[-1]
                tang_n = (br_pts[-1] - br_pts[-2]).normalized()
            else:
                p_node = br_pts[k_idx].lerp(br_pts[k_idx+1], k_frac)
                tang_n = (br_pts[k_idx+1] - br_pts[k_idx]).normalized()

            rot_q_n = Vector((0, 0, 1)).rotation_difference(tang_n)

            florets_at_node = random.randint(2, 4)
            for fn in range(florets_at_node):
                fl_angle = fn * (2 * math.pi / florets_at_node) + random.uniform(-0.3, 0.3)
                ped_dir = rot_q_n @ Vector((math.cos(fl_angle), math.sin(fl_angle), random.uniform(0.1, 0.4))).normalized()
                ped_len = random.uniform(0.010, 0.018)
                p_floret = p_node + ped_dir * ped_len

                add_pedicel_bmesh(bm_stem, p_node, p_floret, radius=0.0008)

                is_bud = (tn > 0.82) or (tb > 0.85 and tn > 0.5)
                fl_rot = Vector((0, 0, 1)).rotation_difference(ped_dir).to_matrix().to_4x4()
                mat_fl = Matrix.Translation(p_floret) @ fl_rot
                sc = (1.0 - 0.25 * tn) * random.uniform(0.8, 1.1)

                add_floret_bmesh(bm_floret, mat_fl, scale=sc, is_bud=is_bud)

    # 3. Dense Terminal Raceme along upper main stalk
    terminal_start_idx = int(0.55 * (num_pts - 1))
    for i in range(terminal_start_idx, num_pts - 1):
        t_main = i / (num_pts - 1)
        pt_main = points[i]
        tang_main = tangents[i]
        rot_q_m = Vector((0, 0, 1)).rotation_difference(tang_main)

        florets_at_main_node = random.randint(3, 5)
        for fn in range(florets_at_main_node):
            fl_angle = fn * (2 * math.pi / florets_at_main_node) + random.uniform(-0.2, 0.2)
            ped_dir = rot_q_m @ Vector((math.cos(fl_angle), math.sin(fl_angle), random.uniform(0.2, 0.5))).normalized()
            ped_len = random.uniform(0.008, 0.016) * (1.0 - 0.4 * t_main)
            p_floret = pt_main + ped_dir * ped_len

            add_pedicel_bmesh(bm_stem, pt_main, p_floret, radius=0.0008)

            is_bud = t_main > 0.88
            fl_rot = Vector((0, 0, 1)).rotation_difference(ped_dir).to_matrix().to_4x4()
            mat_fl = Matrix.Translation(p_floret) @ fl_rot
            sc = (1.0 - 0.3 * t_main) * random.uniform(0.75, 1.05)

            add_floret_bmesh(bm_floret, mat_fl, scale=sc, is_bud=is_bud)

    # Finalize meshes
    for f in bm_stem.faces:
        f.smooth = True
    for f in bm_floret.faces:
        f.smooth = True

    mesh_stem = bpy.data.meshes.new("FlowerStalk_Stem")
    bm_stem.to_mesh(mesh_stem)
    bm_stem.free()
    obj_stem = bpy.data.objects.new("FlowerStalk_Stem", mesh_stem)
    obj_stem.data.materials.append(mat_stem)

    mesh_floret = bpy.data.meshes.new("FlowerStalk_Florets")
    bm_floret.to_mesh(mesh_floret)
    bm_floret.free()
    obj_floret = bpy.data.objects.new("FlowerStalk_Florets", mesh_floret)
    obj_floret.data.materials.append(mat_floret)

    mod_sub_stem = obj_stem.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub_stem.levels = 1

    return [obj_stem, obj_floret]

# Assemble complete plant
collection = bpy.context.collection

# 1. Base Rosette
rosette_leaves = create_leafy_base()
for leaf in rosette_leaves:
    collection.objects.link(leaf)

# 2. Arching Stalk & Florets
stalk_objects = build_flower_stalk()
for elem in stalk_objects:
    collection.objects.link(elem)
