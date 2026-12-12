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

# Detailed prototype floret mesh (star-shaped with pedicel, 6 tepals, central ovary and stamens)
def build_floret_mesh(mat):
    bm = bmesh.new()
    
    # 1. Pedicel (tiny stem from (0,0,0) up to pedicel_len)
    pedicel_len = 0.007
    pedicel_rad = 0.0006
    segs = 5
    r0 = [bm.verts.new(Vector((pedicel_rad * math.cos(i*2*math.pi/segs), pedicel_rad * math.sin(i*2*math.pi/segs), 0))) for i in range(segs)]
    r1 = [bm.verts.new(Vector((pedicel_rad * math.cos(i*2*math.pi/segs), pedicel_rad * math.sin(i*2*math.pi/segs), pedicel_len))) for i in range(segs)]
    for i in range(segs):
        bm.faces.new((r0[i], r0[(i+1)%segs], r1[(i+1)%segs], r1[i]))

    head_center = Vector((0, 0, pedicel_len))

    # 2. 6 Star-shaped tepals curving outward
    num_tepals = 6
    tepal_len = 0.0075
    tepal_w = 0.0028
    for i in range(num_tepals):
        angle = i * (2 * math.pi / num_tepals)
        cos_a, sin_a = math.cos(angle), math.sin(angle)
        tang = Vector((-sin_a, cos_a, 0))
        rad_dir = Vector((cos_a, sin_a, 0.22)).normalized()

        v0 = bm.verts.new(head_center)
        v1 = bm.verts.new(head_center + rad_dir * (tepal_len * 0.45) + tang * (tepal_w * 0.5))
        v2 = bm.verts.new(head_center + rad_dir * tepal_len + Vector((0, 0, -0.0012)))
        v3 = bm.verts.new(head_center + rad_dir * (tepal_len * 0.45) - tang * (tepal_w * 0.5))

        bm.faces.new((v0, v1, v2, v3))

    # 3. Central Ovary
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        segments=6,
        radius1=0.0016,
        radius2=0.0004,
        depth=0.003,
        matrix=Matrix.Translation(head_center + Vector((0, 0, 0.0015)))
    )

    # 4. 6 Stamens with tiny anther tips
    for i in range(num_tepals):
        st_angle = i * (2 * math.pi / num_tepals) + math.pi / 6
        st_dir = Vector((math.cos(st_angle), math.sin(st_angle), 0.7)).normalized()
        stamen_tip = head_center + st_dir * 0.0035
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.0005, matrix=Matrix.Translation(stamen_tip))

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("FloretMesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    return mesh

# Prototype flower bud mesh
def build_bud_mesh(mat):
    bm = bmesh.new()
    pedicel_len = 0.005
    pedicel_rad = 0.0005
    segs = 5
    r0 = [bm.verts.new(Vector((pedicel_rad * math.cos(i*2*math.pi/segs), pedicel_rad * math.sin(i*2*math.pi/segs), 0))) for i in range(segs)]
    r1 = [bm.verts.new(Vector((pedicel_rad * math.cos(i*2*math.pi/segs), pedicel_rad * math.sin(i*2*math.pi/segs), pedicel_len))) for i in range(segs)]
    for i in range(segs):
        bm.faces.new((r0[i], r0[(i+1)%segs], r1[(i+1)%segs], r1[i]))

    head_center = Vector((0, 0, pedicel_len + 0.0025))

    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.0022, matrix=Matrix.Translation(head_center))
    for v in bm.verts:
        if v.co.z > pedicel_len:
            dz = v.co.z - head_center.z
            v.co.z += dz * 0.45

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("BudMesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    return mesh

# Helper to place floret instance oriented along outward vector
def place_floret(mesh, location, outward_dir, scale=1.0):
    fl_inst = bpy.data.objects.new("Floret", mesh)
    fl_inst.location = location
    rot_q = Vector((0, 0, 1)).rotation_difference(outward_dir.normalized())
    fl_inst.rotation_euler = rot_q.to_euler()
    fl_inst.scale = Vector((scale, scale, scale))
    return fl_inst

# Build main arching flower stalk with dense panicle / raceme of florets
def build_flower_stalk():
    bm_stem = bmesh.new()
    
    num_pts = 60
    stem_height = 1.15

    # Gracefully arching parabolic curve bowing outward from center
    points = []
    radii = []
    for i in range(num_pts):
        t = i / (num_pts - 1)
        z = stem_height * (t - 0.08 * (t ** 2))
        x = 0.35 * (t ** 1.35)
        y = 0.16 * math.sin(t * math.pi * 0.85)
        r = 0.013 * (1.0 - 0.72 * t)
        points.append(Vector((x, y, z)))
        radii.append(r)

    # Extrude main stem tube
    prev_ring = None
    segments = 10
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

    # 1. Lateral Racemes (side branches densely packed with florets)
    num_branches = 14
    for b in range(num_branches):
        tb = 0.32 + 0.48 * (b / num_branches)
        idx = int(tb * (num_pts - 1))
        attach_pt = points[idx]

        stem_tang = (points[min(idx+1, num_pts-1)] - points[max(idx-1, 0)]).normalized()

        branch_angle = b * 2.39996 + random.uniform(-0.1, 0.1)
        # Direction out from main stalk
        radial_dir = Vector((math.cos(branch_angle), math.sin(branch_angle), 0.35)).normalized()
        
        branch_len = (0.20 - (tb - 0.32) * 0.20) * random.uniform(0.9, 1.1)
        branch_len = max(0.045, branch_len)

        bm_br = bmesh.new()
        br_pts = []
        br_segs = 12
        for k in range(br_segs):
            tk = k / (br_segs - 1)
            # Gentle droop under gravity
            p_br = attach_pt + radial_dir * (tk * branch_len) + Vector((0, 0, -0.015 * (tk**2)))
            br_pts.append(p_br)

        # Build branch tube
        prev_br_ring = None
        for k, pt_b in enumerate(br_pts):
            r_b = 0.0028 * (1.0 - 0.60 * (k / (br_segs - 1)))
            tang_b = (br_pts[min(k+1, br_segs-1)] - br_pts[max(k-1, 0)]).normalized()
            rot_q_b = Vector((0, 0, 1)).rotation_difference(tang_b)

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

        # Populate branch densely with florets spiraling around it
        num_florets_branch = int(14 + (1.0 - (tb - 0.32) / 0.48) * 12)
        for f_i in range(num_florets_branch):
            tf = (f_i + 0.5) / num_florets_branch
            seg_f = tf * (br_segs - 1)
            idx_f = int(seg_f)
            frac_f = seg_f - idx_f
            idx_f2 = min(idx_f + 1, br_segs - 1)
            pos_f = br_pts[idx_f].lerp(br_pts[idx_f2], frac_f)

            tang_f = (br_pts[idx_f2] - br_pts[idx_f]).normalized() if idx_f2 > idx_f else radial_dir

            fl_angle = f_i * 2.39996 + random.uniform(-0.15, 0.15)
            ref_v = Vector((0, 0, 1)) if abs(tang_f.z) < 0.9 else Vector((1, 0, 0))
            perp1 = tang_f.cross(ref_v).normalized()
            perp2 = tang_f.cross(perp1).normalized()

            out_dir = (perp1 * math.cos(fl_angle) + perp2 * math.sin(fl_angle)).normalized()
            fl_dir = (out_dir * 0.75 + tang_f * 0.35).normalized()

            inst_mesh = bud_mesh if tf > 0.80 else floret_mesh
            sc = random.uniform(0.75, 1.05) * (1.0 - tf * 0.3)
            fl_obj = place_floret(inst_mesh, pos_f, fl_dir, scale=sc)
            stalk_elements.append(fl_obj)

    # 2. Terminal Raceme Spike (top portion of central stalk packed densely with florets)
    terminal_start_idx = int(num_pts * 0.70)
    for i in range(terminal_start_idx, num_pts):
        t_term = (i - terminal_start_idx) / (num_pts - terminal_start_idx)
        pt_main = points[i]
        stem_tang = (points[min(i+1, num_pts-1)] - points[max(i-1, 0)]).normalized()

        florets_at_level = 3 if t_term < 0.75 else 2
        for f_l in range(florets_at_level):
            angle_term = (i * 3 + f_l) * 2.39996 + random.uniform(-0.15, 0.15)
            ref_v = Vector((0, 0, 1)) if abs(stem_tang.z) < 0.9 else Vector((1, 0, 0))
            perp1 = stem_tang.cross(ref_v).normalized()
            perp2 = stem_tang.cross(perp1).normalized()

            out_dir = (perp1 * math.cos(angle_term) + perp2 * math.sin(angle_term)).normalized()
            fl_dir = (out_dir * 0.8 + stem_tang * 0.25).normalized()

            inst_mesh = bud_mesh if t_term > 0.82 else floret_mesh
            sc = random.uniform(0.7, 1.0) * (1.0 - t_term * 0.35)
            fl_obj = place_floret(inst_mesh, pt_main, fl_dir, scale=sc)
            stalk_elements.append(fl_obj)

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
