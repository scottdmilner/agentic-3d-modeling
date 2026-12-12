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
        z_pos = t * 0.18

        leaf_obj.location = Vector((0, 0, z_pos))
        leaf_obj.rotation_mode = 'XYZ'
        leaf_obj.rotation_euler = Euler((tilt, 0, angle), 'ZXY')

        base_group.append(leaf_obj)

    return base_group

# Prototype star-shaped 6-petaled floret mesh with short stem pedicel
def build_floret_mesh(mat):
    bm = bmesh.new()
    
    # 6 star tepals
    num_tepals = 6
    tepal_len = 0.014
    tepal_w = 0.0045

    for i in range(num_tepals):
        angle = i * (2 * math.pi / num_tepals)
        rot_m = Matrix.Rotation(angle, 3, 'Z')
        
        p0 = rot_m @ Vector((0, 0, 0))
        p1 = rot_m @ Vector((tepal_w * 0.5, tepal_len * 0.45, 0.0015))
        p2 = rot_m @ Vector((0.0, tepal_len, -0.001))
        p3 = rot_m @ Vector((-tepal_w * 0.5, tepal_len * 0.45, 0.0015))

        v0 = bm.verts.new(p0)
        v1 = bm.verts.new(p1)
        v2 = bm.verts.new(p2)
        v3 = bm.verts.new(p3)

        bm.faces.new((v0, v1, v2, v3))

    # Center ovary cone
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        segments=6,
        radius1=0.0022,
        radius2=0.0006,
        depth=0.005,
        matrix=Matrix.Translation((0, 0, 0.0025))
    )

    # Small pedicel (stem attachment) extending in -Z
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        segments=6,
        radius1=0.001,
        radius2=0.001,
        depth=0.008,
        matrix=Matrix.Translation((0, 0, -0.004))
    )

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("FloretMesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    return mesh

# Prototype bud mesh with short pedicel stem
def build_bud_mesh(mat):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.0032)
    for v in bm.verts:
        v.co.z *= 1.7
        if v.co.z > 0:
            scale_factor = max(0.25, 1.0 - v.co.z * 12.0)
            v.co.x *= scale_factor
            v.co.y *= scale_factor

    # Small pedicel stem extending in -Z
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        segments=6,
        radius1=0.001,
        radius2=0.001,
        depth=0.007,
        matrix=Matrix.Translation((0, 0, -0.004))
    )

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("BudMesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    return mesh

# Build gracefully arching stalk with dense florets & side raceme panicles
def build_flower_stalk():
    bm_stem = bmesh.new()
    
    num_pts = 55
    stem_height = 1.25
    arch_angle = math.radians(35.0) # Direction of main stalk bend
    arch_dir = Vector((math.cos(arch_angle), math.sin(arch_angle), 0))

    points = []
    radii = []
    for i in range(num_pts):
        t = i / (num_pts - 1)
        # Graceful arching trajectory curving outward as it rises
        arch_dist = (t ** 1.85) * 0.38
        z = t * stem_height - (t ** 3.0) * 0.08 # slight terminal droop
        x = arch_dir.x * arch_dist
        y = arch_dir.y * arch_dist
        r = 0.014 * (1.0 - 0.72 * t)
        points.append(Vector((x, y, z)))
        radii.append(max(0.003, r))

    # Extrude main stem tube
    prev_ring = None
    segments = 12
    for i, pt in enumerate(points):
        r = radii[i]
        tangent = (points[min(i+1, num_pts-1)] - points[max(i-1, 0)]).normalized()
        rot_q = Vector((0, 0, 1)).rotation_difference(tangent)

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

    for f in bm_stem.faces:
        f.smooth = True

    stem_mesh = bpy.data.meshes.new("FlowerStalk")
    bm_stem.to_mesh(stem_mesh)
    bm_stem.free()

    stem_obj = bpy.data.objects.new("FlowerStalk", stem_mesh)
    stem_obj.data.materials.append(mat_stem)
    
    mod_sub = stem_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 1

    floret_mesh = build_floret_mesh(mat_floret)
    bud_mesh = build_bud_mesh(mat_floret)

    stalk_elements = [stem_obj]

    # Side raceme branches in upper 60% of stem
    num_branches = 14
    for b in range(num_branches):
        tb = 0.38 + 0.54 * (b / num_branches)
        idx = int(tb * (num_pts - 1))
        attach_pt = points[idx]

        b_phi = b * 2.39996 + random.uniform(-0.1, 0.1)
        branch_len = (0.18 - (tb - 0.38) * 0.14) * random.uniform(0.85, 1.15)
        branch_len = max(0.045, branch_len)

        tangent_main = (points[min(idx+1, num_pts-1)] - points[max(idx-1, 0)]).normalized()
        dir_vec = Vector((math.cos(b_phi), math.sin(b_phi), 0.35)).normalized()

        bm_br = bmesh.new()
        br_pts = []
        br_segs = 12
        for k in range(br_segs):
            tk = k / (br_segs - 1)
            # Slight gravitational droop along side branch
            p_br = attach_pt + dir_vec * (tk * branch_len) + Vector((0, 0, -0.012 * (tk**2)))
            br_pts.append(p_br)

            # Densely populate florets around side branch
            if k >= 1:
                num_fl_at_node = random.randint(2, 4)
                for nf in range(num_fl_at_node):
                    sub_angle = (nf / num_fl_at_node) * 2 * math.pi + random.uniform(-0.3, 0.3) + k
                    br_tang = (br_pts[k] - br_pts[max(k-1, 0)]).normalized()
                    
                    ref_v = Vector((0, 0, 1)) if abs(br_tang.z) < 0.9 else Vector((1, 0, 0))
                    v_out1 = br_tang.cross(ref_v).normalized()
                    v_out2 = br_tang.cross(v_out1).normalized()
                    
                    fl_dir = (v_out1 * math.cos(sub_angle) + v_out2 * math.sin(sub_angle) + br_tang * 0.25).normalized()
                    
                    inst_mesh = bud_mesh if (tk > 0.72 or random.random() < 0.18) else floret_mesh
                    fl_inst = bpy.data.objects.new("Floret", inst_mesh)
                    fl_inst.location = p_br + fl_dir * 0.0025
                    
                    rot_q = Vector((0, 0, 1)).rotation_difference(fl_dir)
                    jitter = Matrix.Rotation(random.uniform(-0.4, 0.4), 3, 'Z')
                    fl_inst.rotation_euler = (rot_q.to_matrix() @ jitter).to_euler()
                    
                    sc = random.uniform(0.70, 1.05) * (1.0 - tk * 0.3)
                    fl_inst.scale = Vector((sc, sc, sc))
                    stalk_elements.append(fl_inst)

        # Build branch tube mesh
        prev_br_ring = None
        for k, pt_b in enumerate(br_pts):
            r_b = 0.0032 * (1.0 - 0.6 * (k / (br_segs - 1)))
            tang = (br_pts[min(k+1, br_segs-1)] - br_pts[max(k-1, 0)]).normalized()
            rot_q_b = Vector((0, 0, 1)).rotation_difference(tang)

            ring = []
            for s in range(6):
                a_s = s * (2 * math.pi / 6)
                lp = Vector((r_b * math.cos(a_s), r_b * math.sin(a_s), 0))
                wp = pt_b + (rot_q_b @ lp)
                ring.append(bm_br.verts.new(wp))

            if prev_br_ring:
                for s in range(6):
                    bm_br.faces.new((prev_br_ring[s], prev_br_ring[(s+1)%6], ring[(s+1)%6], ring[s]))
            prev_br_ring = ring

        for f in bm_br.faces:
            f.smooth = True

        br_mesh = bpy.data.meshes.new(f"RacemeBranch_{b}")
        bm_br.to_mesh(br_mesh)
        bm_br.free()
        br_obj = bpy.data.objects.new(f"RacemeBranch_{b}", br_mesh)
        br_obj.data.materials.append(mat_stem)
        stalk_elements.append(br_obj)

    # Dense florets along central upper terminal spike
    terminal_start_idx = int(num_pts * 0.60)
    for i in range(terminal_start_idx, num_pts):
        t_main = i / (num_pts - 1)
        pt_main = points[i]
        tang_main = (points[min(i+1, num_pts-1)] - points[max(i-1, 0)]).normalized()
        
        num_fl = random.randint(3, 5)
        for nf in range(num_fl):
            sub_angle = (nf / num_fl) * 2 * math.pi + random.uniform(-0.2, 0.2) + i * 1.3
            ref_vec = Vector((0, 0, 1)) if abs(tang_main.z) < 0.9 else Vector((1, 0, 0))
            v1 = tang_main.cross(ref_vec).normalized()
            v2 = tang_main.cross(v1).normalized()
            
            fl_dir = (v1 * math.cos(sub_angle) + v2 * math.sin(sub_angle) + tang_main * 0.3).normalized()
            
            inst_mesh = bud_mesh if t_main > 0.88 else floret_mesh
            fl_inst = bpy.data.objects.new("Floret_Terminal", inst_mesh)
            fl_inst.location = pt_main + fl_dir * (radii[i] * 0.75)
            
            rot_q = Vector((0, 0, 1)).rotation_difference(fl_dir)
            jitter = Matrix.Rotation(random.uniform(-0.35, 0.35), 3, 'Z')
            fl_inst.rotation_euler = (rot_q.to_matrix() @ jitter).to_euler()
            
            sc = random.uniform(0.70, 1.0) * (1.0 - (t_main - 0.60) * 0.75)
            sc = max(0.38, sc)
            fl_inst.scale = Vector((sc, sc, sc))
            stalk_elements.append(fl_inst)

    return stalk_elements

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
