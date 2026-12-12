import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

# Set random seed for reproducibility
random.seed(42)

# Clear default scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# Create Materials with muted green tones
def create_materials():
    mat_leaf = bpy.data.materials.new(name="Mat_Veratrum_Leaf")
    mat_leaf.use_nodes = True
    bsdf = mat_leaf.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.11, 0.18, 0.08, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.35

    mat_stem = bpy.data.materials.new(name="Mat_Veratrum_Stem")
    mat_stem.use_nodes = True
    bsdf = mat_stem.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.16, 0.26, 0.11, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.40

    mat_floret = bpy.data.materials.new(name="Mat_Veratrum_Floret")
    mat_floret.use_nodes = True
    bsdf = mat_floret.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.30, 0.40, 0.18, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.45

    return mat_leaf, mat_stem, mat_floret

mat_leaf, mat_stem, mat_floret = create_materials()

# Generate a broad, longitudinally ribbed (pleated) leaf
def build_leaf(name, length=0.60, max_width=0.18, pleat_count=7, arch_amount=0.28):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bm = bmesh.new()

    rows = 28
    cols = pleat_count * 2 + 1

    grid = []
    for r in range(rows):
        u = r / (rows - 1)
        
        # Envelope for broad elliptic leaf with sheathing base and tapered tip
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

# Prototype star floret bmesh
def create_floret_prototype():
    bm = bmesh.new()
    num_tepals = 6
    tepal_len = 0.009
    tepal_w = 0.0032
    
    v_center_bot = bm.verts.new(Vector((0, 0, -0.001)))
    v_center_top = bm.verts.new(Vector((0, 0, 0.002)))
    
    for i in range(num_tepals):
        a = i * (2 * math.pi / num_tepals)
        rot_z = Matrix.Rotation(a, 4, 'Z')
        
        p0 = rot_z @ Vector((0, 0, 0))
        p1 = rot_z @ Vector((tepal_w * 0.5, tepal_len * 0.45, 0.001))
        p2 = rot_z @ Vector((0, tepal_len, 0.0005))
        p3 = rot_z @ Vector((-tepal_w * 0.5, tepal_len * 0.45, 0.001))
        
        v0 = bm.verts.new(p0)
        v1 = bm.verts.new(p1)
        v2 = bm.verts.new(p2)
        v3 = bm.verts.new(p3)
        
        bm.faces.new((v_center_bot, v0, v1))
        bm.faces.new((v_center_bot, v1, v2))
        bm.faces.new((v_center_bot, v2, v3))
        bm.faces.new((v_center_bot, v3, v0))
        
    # Central ovary & stamens
    for i in range(num_tepals):
        a = (i + 0.5) * (2 * math.pi / num_tepals)
        stamen_tip = Vector((0.0025 * math.cos(a), 0.0025 * math.sin(a), 0.0035))
        stamen_base = Vector((0.0012 * math.cos(a), 0.0012 * math.sin(a), 0.001))
        
        v_s_base = bm.verts.new(stamen_base)
        v_s_tip = bm.verts.new(stamen_tip)
        off = Vector((-0.0005 * math.sin(a), 0.0005 * math.cos(a), 0))
        v_s_tip_off = bm.verts.new(stamen_tip + off)
        bm.faces.new((v_s_base, v_s_tip, v_s_tip_off))

    for f in bm.faces:
        f.smooth = True
    return bm

# Prototype bud bmesh
def create_bud_prototype():
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.003)
    for v in bm.verts:
        v.co.z *= 1.8
        if v.co.z > 0:
            s = max(0.1, 1.0 - v.co.z * 12.0)
            v.co.x *= s
            v.co.y *= s
    for f in bm.faces:
        f.smooth = True
    return bm

# Helper to transfer prototype geometry transformed into target bmesh
def transform_mesh_into_bmesh(src_bm, target_bm, matrix):
    v_map = {}
    for v in src_bm.verts:
        new_v = target_bm.verts.new(matrix @ v.co)
        v_map[v] = new_v
    for f in src_bm.faces:
        target_bm.faces.new([v_map[v] for v in f.verts])

# Add pedicel tube connecting branch to floret
def add_pedicel_to_bmesh(bm, p1, p2, radius=0.0008):
    axis = p2 - p1
    length = axis.length
    if length < 1e-6:
        return
    dir_vec = axis / length
    rot_q = Vector((0, 0, 1)).rotation_difference(dir_vec)
    rot_m = rot_q.to_matrix()
    
    segments = 4
    ring1 = []
    ring2 = []
    for s in range(segments):
        ang = s * 2 * math.pi / segments
        local_p = Vector((radius * math.cos(ang), radius * math.sin(ang), 0))
        v1 = bm.verts.new(p1 + rot_m @ local_p)
        v2 = bm.verts.new(p2 + rot_m @ local_p)
        ring1.append(v1)
        ring2.append(v2)
        
    for s in range(segments):
        s_next = (s + 1) % segments
        bm.faces.new((ring1[s], ring1[s_next], ring2[s_next], ring2[s]))

# Helper to get rotation matrix aligning +Z to direction
def get_rotation_matrix(direction):
    dir_norm = direction.normalized()
    rot_q = Vector((0, 0, 1)).rotation_difference(dir_norm)
    return rot_q.to_matrix().to_4x4()

# Build long arching stalk with rich panicled raceme
def build_flower_stalk():
    bm_stem = bmesh.new()
    bm_inflorescence = bmesh.new()
    
    num_pts = 50
    stem_points = []
    stem_radii = []

    # Main stalk graceful arching trajectory
    for i in range(num_pts):
        t = i / (num_pts - 1)
        # Prominent natural arching curve
        z = 1.32 * math.sin(t * math.pi * 0.52)
        x = 0.35 * (t ** 1.6)
        y = 0.22 * (t ** 1.8)
        
        # Slight drooping arch at very top panicle region
        if t > 0.75:
            s = (t - 0.75) / 0.25
            x += 0.06 * math.sin(s * math.pi)
            y += 0.04 * math.sin(s * math.pi)
            z -= 0.04 * (s ** 2)

        r = 0.013 * (1.0 - 0.75 * t)
        stem_points.append(Vector((x, y, z)))
        stem_radii.append(r)

    # Extrude main stem tube
    prev_ring = None
    segments = 10
    for i, pt in enumerate(stem_points):
        r = stem_radii[i]
        tangent = (stem_points[min(i+1, num_pts-1)] - stem_points[max(i-1, 0)]).normalized()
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

    # Prepare floret prototypes
    bm_floret_proto = create_floret_prototype()
    bm_bud_proto = create_bud_prototype()

    # Create panicle side branches along upper stem
    num_branches = 16
    for b in range(num_branches):
        tb = 0.32 + 0.56 * (b / (num_branches - 1))
        idx = int(tb * (num_pts - 1))
        attach_pt = stem_points[idx]

        branch_angle = b * 2.39996 + random.uniform(-0.1, 0.1)
        branch_len = (0.22 - (tb - 0.32) * 0.26) * random.uniform(0.9, 1.1)
        branch_len = max(0.04, branch_len)

        rad_dir = Vector((math.cos(branch_angle), math.sin(branch_angle), 0.35)).normalized()

        # Build side branch geometry
        br_segs = 12
        br_pts = []
        for k in range(br_segs):
            tk = k / (br_segs - 1)
            p_br = attach_pt + rad_dir * (tk * branch_len) + Vector((0, 0, -0.018 * (tk**2)))
            br_pts.append(p_br)

        # Extrude branch tube
        prev_br_ring = None
        for k, pt_b in enumerate(br_pts):
            r_b = 0.0035 * (1.0 - 0.6 * (k / (br_segs - 1)))
            tang = (br_pts[min(k+1, br_segs-1)] - br_pts[max(k-1, 0)]).normalized()
            rot_q_b = Vector((0,0,1)).rotation_difference(tang)

            ring = []
            for s in range(6):
                a_s = s * (2 * math.pi / 6)
                lp = Vector((r_b * math.cos(a_s), r_b * math.sin(a_s), 0))
                wp = pt_b + (rot_q_b @ lp)
                ring.append(bm_stem.verts.new(wp))

            if prev_br_ring:
                for s in range(6):
                    bm_stem.faces.new((prev_br_ring[s], prev_br_ring[(s+1)%6], ring[(s+1)%6], ring[s]))
            prev_br_ring = ring

        # Dense florets along this branch
        num_florets = int(12 + (1.0 - (tb - 0.32)/0.56) * 10)
        for f_i in range(num_florets):
            tf = (f_i + 0.5) / num_florets
            p_branch_fl = attach_pt + rad_dir * (tf * branch_len) + Vector((0, 0, -0.018 * (tf**2)))

            a_f = f_i * 2.4 + random.uniform(-0.2, 0.2)
            ped_dir = Vector((math.sin(a_f), math.cos(a_f), random.uniform(-0.3, 0.5))).normalized()
            ped_len = random.uniform(0.008, 0.016)

            fl_pos = p_branch_fl + ped_dir * ped_len

            # Pedicel tube
            add_pedicel_to_bmesh(bm_inflorescence, p_branch_fl, fl_pos, radius=0.0007)

            # Floret / bud
            is_bud = (tf > 0.82 and tb > 0.55) or (tb > 0.82)
            proto = bm_bud_proto if is_bud else bm_floret_proto

            rot_m = get_rotation_matrix(ped_dir) @ Matrix.Rotation(random.uniform(0, 6.28), 4, 'Z')
            scale_val = random.uniform(0.85, 1.15) * (1.0 - tf * 0.2)
            transform_m = Matrix.Translation(fl_pos) @ rot_m @ Matrix.Scale(scale_val, 4)

            transform_mesh_into_bmesh(proto, bm_inflorescence, transform_m)

    # Terminal main tip raceme florets directly around top stalk
    for i in range(int(num_pts * 0.80), num_pts):
        t_stem = i / (num_pts - 1)
        pt_stem = stem_points[i]

        for ring_i in range(4):
            a_f = ring_i * (math.pi / 2) + i * 1.3
            ped_dir = Vector((math.cos(a_f), math.sin(a_f), 0.25)).normalized()
            ped_len = random.uniform(0.006, 0.012)
            fl_pos = pt_stem + ped_dir * ped_len

            add_pedicel_to_bmesh(bm_inflorescence, pt_stem, fl_pos, radius=0.0007)

            is_bud = t_stem > 0.92
            proto = bm_bud_proto if is_bud else bm_floret_proto

            rot_m = get_rotation_matrix(ped_dir) @ Matrix.Rotation(random.uniform(0, 6.28), 4, 'Z')
            scale_val = random.uniform(0.7, 1.0)
            transform_m = Matrix.Translation(fl_pos) @ rot_m @ Matrix.Scale(scale_val, 4)

            transform_mesh_into_bmesh(proto, bm_inflorescence, transform_m)

    bm_floret_proto.free()
    bm_bud_proto.free()

    # Finalize Stem Object
    stem_mesh = bpy.data.meshes.new("FlowerStalkMesh")
    bm_stem.to_mesh(stem_mesh)
    bm_stem.free()
    stem_obj = bpy.data.objects.new("FlowerStalk", stem_mesh)
    stem_obj.data.materials.append(mat_stem)
    
    mod_sub_stem = stem_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub_stem.levels = 1

    # Finalize Inflorescence Object
    for f in bm_inflorescence.faces:
        f.smooth = True
    inflorescence_mesh = bpy.data.meshes.new("InflorescenceMesh")
    bm_inflorescence.to_mesh(inflorescence_mesh)
    bm_inflorescence.free()
    inflorescence_obj = bpy.data.objects.new("Inflorescence", inflorescence_mesh)
    inflorescence_obj.data.materials.append(mat_floret)

    return [stem_obj, inflorescence_obj]

# Assemble complete plant
collection = bpy.context.collection

# 1. Base Rosette
rosette_leaves = create_leafy_base()
for leaf in rosette_leaves:
    collection.objects.link(leaf)

# 2. Arching Stalk & Dense Raceme Inflorescence
stalk_objects = build_flower_stalk()
for elem in stalk_objects:
    collection.objects.link(elem)
