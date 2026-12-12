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
    num_leaves = 16
    golden_angle = 2.39996

    for i in range(num_leaves):
        t = i / (num_leaves - 1)
        length = 0.68 - t * 0.28
        width = 0.22 - t * 0.09
        arch = 0.38 - t * 0.18

        leaf_obj = build_leaf(f"Leaf_{i}", length=length, max_width=width, pleat_count=7, arch_amount=arch)
        
        angle = i * golden_angle + random.uniform(-0.05, 0.05)
        tilt = math.radians(75.0 - t * 50.0)
        z_pos = t * 0.18

        leaf_obj.location = Vector((0, 0, z_pos))
        leaf_obj.rotation_mode = 'XYZ'
        leaf_obj.rotation_euler = Euler((tilt, 0, angle), 'ZXY')

        base_group.append(leaf_obj)

    return base_group

# Build gracefully arching flower stalk with a rich, densely clustered panicle of florets
def build_flower_stalk():
    bm = bmesh.new()

    # 1. Main Stem Curve & Path setup
    num_pts = 60
    stem_height = 1.35
    arch_strength = 0.45
    arch_angle = math.radians(35.0)

    stem_pts = []
    stem_tangents = []
    stem_radii = []

    for i in range(num_pts):
        t = i / (num_pts - 1)
        # Prominent graceful outward arching curve extending away from center
        bend = (t ** 1.6) * arch_strength
        x = bend * math.cos(arch_angle)
        y = bend * math.sin(arch_angle)
        z = t * stem_height - 0.10 * (t ** 2)

        pt = Vector((x, y, z))
        stem_pts.append(pt)

        # Radius tapers smoothly upward
        r = 0.014 * (1.0 - 0.78 * t)
        stem_radii.append(r)

    # Tangent calculation along path
    for i in range(num_pts):
        if i == 0:
            tang = (stem_pts[1] - stem_pts[0]).normalized()
        elif i == num_pts - 1:
            tang = (stem_pts[-1] - stem_pts[-2]).normalized()
        else:
            tang = (stem_pts[i+1] - stem_pts[i-1]).normalized()
        stem_tangents.append(tang)

    # Extrude Main Stem Tube into bmesh
    prev_ring = None
    segments = 12
    for i in range(num_pts):
        pt = stem_pts[i]
        r = stem_radii[i]
        tang = stem_tangents[i]
        rot_q = Vector((0, 0, 1)).rotation_difference(tang)

        ring = []
        for s in range(segments):
            angle = s * (2 * math.pi / segments)
            lp = Vector((r * math.cos(angle), r * math.sin(angle), 0))
            wp = pt + (rot_q @ lp)
            v = bm.verts.new(wp)
            ring.append(v)

        if prev_ring:
            for s in range(segments):
                f = bm.faces.new((prev_ring[s], prev_ring[(s + 1) % segments], ring[(s + 1) % segments], ring[s]))
                f.material_index = 0
        prev_ring = ring

    # Internal helper to construct detailed 6-star floret meshes (or buds) with pedicels directly in bmesh
    def add_floret(bm, attach_pt, dir_vec, scale=1.0, is_bud=False):
        pedicel_len = random.uniform(0.007, 0.013) * scale
        dir_norm = dir_vec.normalized()
        head_pt = attach_pt + dir_norm * pedicel_len

        # Pedicel Stem
        rot_p = Vector((0,0,1)).rotation_difference(dir_norm)
        prad = 0.0009 * scale

        p_base_verts = []
        p_head_verts = []
        for k in range(4):
            pa = k * math.pi / 2.0
            plocal = Vector((prad * math.cos(pa), prad * math.sin(pa), 0))
            pv_b = bm.verts.new(attach_pt + (rot_p @ plocal))
            pv_h = bm.verts.new(head_pt + (rot_p @ plocal))
            p_base_verts.append(pv_b)
            p_head_verts.append(pv_h)

        for k in range(4):
            f = bm.faces.new((p_base_verts[k], p_base_verts[(k+1)%4], p_head_verts[(k+1)%4], p_head_verts[k]))
            f.material_index = 0

        # Orientation frame at floret head
        z_ax = dir_norm
        up_tmp = Vector((0,0,1)) if abs(z_ax.z) < 0.9 else Vector((1,0,0))
        x_ax = z_ax.cross(up_tmp).normalized()
        y_ax = z_ax.cross(x_ax).normalized()

        if is_bud:
            # Closed Ovate Bud Mesh
            bud_len = 0.006 * scale
            bud_rad = 0.0022 * scale
            v_tip = bm.verts.new(head_pt + z_ax * bud_len)
            v_base = bm.verts.new(head_pt)

            m_verts = []
            for k in range(6):
                ba = k * math.pi / 3.0
                bdir = x_ax * math.cos(ba) + y_ax * math.sin(ba)
                mv = bm.verts.new(head_pt + z_ax * (bud_len * 0.45) + bdir * bud_rad)
                m_verts.append(mv)

            for k in range(6):
                k_next = (k + 1) % 6
                f1 = bm.faces.new((v_base, m_verts[k], m_verts[k_next]))
                f2 = bm.faces.new((m_verts[k], v_tip, m_verts[k_next]))
                f1.material_index = 1
                f2.material_index = 1
        else:
            # Open 6-Star Petaled Floret with Central Ovary and Stamens
            ovary_tip = bm.verts.new(head_pt + z_ax * (0.003 * scale))
            ov_verts = []
            for k in range(6):
                oa = k * math.pi / 3.0
                odir = x_ax * math.cos(oa) + y_ax * math.sin(oa)
                ov = bm.verts.new(head_pt + odir * (0.0012 * scale))
                ov_verts.append(ov)
            for k in range(6):
                f = bm.faces.new((ov_verts[k], ov_verts[(k+1)%6], ovary_tip))
                f.material_index = 1

            # 6 Star Tepals
            tepal_rot = random.uniform(0, math.pi / 3)
            for k in range(6):
                ta = k * (math.pi / 3.0) + tepal_rot
                r_dir = (x_ax * math.cos(ta) + y_ax * math.sin(ta)).normalized()
                t_dir = z_ax.cross(r_dir).normalized()

                t_len = random.uniform(0.0075, 0.0095) * scale
                t_w = 0.0024 * scale
                cup = 0.0012 * scale

                vb = bm.verts.new(head_pt + r_dir * (0.001 * scale))
                vl = bm.verts.new(head_pt + r_dir * (t_len * 0.5) + t_dir * t_w + z_ax * (cup * 0.4))
                vt = bm.verts.new(head_pt + r_dir * t_len + z_ax * cup)
                vr = bm.verts.new(head_pt + r_dir * (t_len * 0.5) - t_dir * t_w + z_ax * (cup * 0.4))

                f_top = bm.faces.new((vb, vl, vt, vr))
                f_top.material_index = 1

                # Stamens with anther tips
                stamen_len = t_len * 0.55
                stamen_tip_pos = head_pt + r_dir * stamen_len + z_ax * (0.0022 * scale)
                anther_r = 0.0006 * scale
                va1 = bm.verts.new(stamen_tip_pos + t_dir * anther_r)
                va2 = bm.verts.new(stamen_tip_pos + z_ax * anther_r)
                va3 = bm.verts.new(stamen_tip_pos - t_dir * anther_r)
                va4 = bm.verts.new(stamen_tip_pos - z_ax * anther_r)
                fa = bm.faces.new((va1, va2, va3, va4))
                fa.material_index = 1

    # 2. Build Lateral Panicle Branches with Dense Clusters of Florets
    num_branches = 16
    golden_ratio_angle = 2.39996

    for b in range(num_branches):
        tb = 0.38 + 0.48 * (b / (num_branches - 1))
        idx = int(tb * (num_pts - 1))
        attach_pt = stem_pts[idx]
        stem_tang = stem_tangents[idx]

        b_angle = b * golden_ratio_angle + random.uniform(-0.1, 0.1)
        up_ref = Vector((0,0,1)) if abs(stem_tang.z) < 0.9 else Vector((1,0,0))
        perp1 = stem_tang.cross(up_ref).normalized()
        perp2 = stem_tang.cross(perp1).normalized()
        
        out_radial = (perp1 * math.cos(b_angle) + perp2 * math.sin(b_angle)).normalized()
        branch_dir = (out_radial * 0.8 + stem_tang * 0.6).normalized()

        max_branch_len = 0.22 * ((1.0 - (tb - 0.38) / 0.50) ** 0.75) + 0.03
        branch_len = max_branch_len * random.uniform(0.9, 1.1)

        br_segs = 10
        br_pts = []
        br_tangents = []
        
        for k in range(br_segs):
            u_k = k / (br_segs - 1)
            sag = -0.02 * (u_k ** 2)
            p_k = attach_pt + branch_dir * (u_k * branch_len) + Vector((0, 0, sag))
            br_pts.append(p_k)

        for k in range(br_segs):
            if k == 0:
                br_tangents.append((br_pts[1] - br_pts[0]).normalized())
            elif k == br_segs - 1:
                br_tangents.append((br_pts[-1] - br_pts[-2]).normalized())
            else:
                br_tangents.append((br_pts[k+1] - br_pts[k-1]).normalized())

        # Branch Tube Faces
        prev_br_ring = None
        for k in range(br_segs):
            u_k = k / (br_segs - 1)
            r_k = 0.0035 * (1.0 - 0.6 * u_k)
            t_k = br_tangents[k]
            rot_qk = Vector((0,0,1)).rotation_difference(t_k)

            ring_k = []
            for s in range(6):
                sa = s * (2 * math.pi / 6)
                lp = Vector((r_k * math.cos(sa), r_k * math.sin(sa), 0))
                wp = br_pts[k] + (rot_qk @ lp)
                ring_k.append(bm.verts.new(wp))

            if prev_br_ring:
                for s in range(6):
                    f = bm.faces.new((prev_br_ring[s], prev_br_ring[(s+1)%6], ring_k[(s+1)%6], ring_k[s]))
                    f.material_index = 0
            prev_br_ring = ring_k

        # Cluster florets densely along each lateral raceme branch
        num_florets_on_branch = int(branch_len * 150)
        for f_idx in range(num_florets_on_branch):
            uf = 0.12 + 0.88 * (f_idx / max(1, num_florets_on_branch - 1))
            k_float = uf * (br_segs - 1)
            k_low = int(k_float)
            k_high = min(br_segs - 1, k_low + 1)
            mix = k_float - k_low
            
            f_pos = br_pts[k_low].lerp(br_pts[k_high], mix)
            f_tang = br_tangents[k_low].lerp(br_tangents[k_high], mix).normalized()

            f_angle = f_idx * golden_ratio_angle * 3.0 + random.uniform(-0.2, 0.2)
            up_ref_b = Vector((0,0,1)) if abs(f_tang.z) < 0.9 else Vector((1,0,0))
            bp1 = f_tang.cross(up_ref_b).normalized()
            bp2 = f_tang.cross(bp1).normalized()
            
            f_dir = (bp1 * math.cos(f_angle) + bp2 * math.sin(f_angle) + f_tang * 0.3).normalized()
            
            is_bud = (uf > 0.84)
            fl_scale = (1.0 - 0.28 * uf) * random.uniform(0.85, 1.15)
            
            add_floret(bm, f_pos, f_dir, scale=fl_scale, is_bud=is_bud)

    # 3. Dense Terminal Raceme Tip florets along upper main stem
    num_tip_florets = 45
    for t_idx in range(num_tip_florets):
        ut = 0.84 + 0.16 * (t_idx / (num_tip_florets - 1))
        idx = int(ut * (num_pts - 1))
        f_pos = stem_pts[idx]
        f_tang = stem_tangents[idx]

        f_angle = t_idx * golden_ratio_angle * 4.0
        up_ref_t = Vector((0,0,1)) if abs(f_tang.z) < 0.9 else Vector((1,0,0))
        tp1 = f_tang.cross(up_ref_t).normalized()
        tp2 = f_tang.cross(tp1).normalized()

        f_dir = (tp1 * math.cos(f_angle) + tp2 * math.sin(f_angle) + f_tang * 0.4).normalized()
        
        is_bud = (ut > 0.94)
        fl_scale = (1.0 - 0.4 * (ut - 0.84) / 0.16) * random.uniform(0.8, 1.1)

        add_floret(bm, f_pos, f_dir, scale=fl_scale, is_bud=is_bud)

    # Smooth shading across all generated faces
    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("FlowerStalkMesh")
    bm.to_mesh(mesh)
    bm.free()

    stalk_obj = bpy.data.objects.new("Veratrum_FlowerStalk", mesh)
    stalk_obj.data.materials.append(mat_stem)
    stalk_obj.data.materials.append(mat_floret)

    return stalk_obj

# Assemble complete plant
collection = bpy.context.collection

# 1. Base Rosette of ribbed leaves
rosette_leaves = create_leafy_base()
for leaf in rosette_leaves:
    collection.objects.link(leaf)

# 2. Arching Stalk & Dense Inflorescence Panicle
flower_stalk = build_flower_stalk()
collection.objects.link(flower_stalk)
