import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

# Set random seed for reproducibility
random.seed(42)

# Clear default scene
if bpy.context.object:
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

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

# Prototype floret mesh
def build_floret_prototype():
    bm = bmesh.new()
    
    # 6 star tepals
    num_tepals = 6
    for i in range(num_tepals):
        angle = i * (2 * math.pi / num_tepals)
        rot_m = Matrix.Rotation(angle, 3, 'Z')
        
        p0 = rot_m @ Vector((0, 0, 0))
        p1 = rot_m @ Vector((0.0025, 0.005, 0.0015))
        p2 = rot_m @ Vector((0.0, 0.012, 0.001))
        p3 = rot_m @ Vector((-0.0025, 0.005, 0.0015))

        v0 = bm.verts.new(p0)
        v1 = bm.verts.new(p1)
        v2 = bm.verts.new(p2)
        v3 = bm.verts.new(p3)

        bm.faces.new((v0, v1, v2, v3))

    # Center ovary
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_triangles=False,
        segments=6,
        radius1=0.0018,
        radius2=0.0004,
        depth=0.004,
        matrix=Matrix.Translation((0, 0, 0.002))
    )

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("FloretProto")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("FloretProto", mesh)
    obj.data.materials.append(mat_floret)
    return obj

# Prototype bud mesh
def build_bud_prototype():
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.0025)
    for v in bm.verts:
        v.co.z *= 1.6
        if v.co.z > 0:
            v.co.x *= (1.0 - v.co.z * 10.0)
            v.co.y *= (1.0 - v.co.z * 10.0)

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("BudProto")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("BudProto", mesh)
    obj.data.materials.append(mat_floret)
    return obj

# Build long arching stalk with raceme/panicle florets
def build_flower_stalk():
    bm_stem = bmesh.new()
    
    num_pts = 45
    stem_height = 1.30
    drift_x = 0.22
    drift_y = 0.15

    points = []
    radii = []
    for i in range(num_pts):
        t = i / (num_pts - 1)
        z = t * stem_height
        x = drift_x * (t ** 2.1)
        y = drift_y * (t ** 1.9)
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

    floret_proto = build_floret_prototype()
    bud_proto = build_bud_prototype()

    stalk_elements = [stem_obj]

    # Side raceme branches in upper half
    num_branches = 10
    for b in range(num_branches):
        tb = 0.45 + 0.48 * (b / num_branches)
        idx = int(tb * (num_pts - 1))
        attach_pt = points[idx]

        branch_angle = b * 2.39996 + random.uniform(-0.15, 0.15)
        branch_len = (0.15 - (tb - 0.45) * 0.16) * random.uniform(0.85, 1.15)
        branch_len = max(0.035, branch_len)

        dir_vec = Vector((math.cos(branch_angle), math.sin(branch_angle), 0.40)).normalized()

        bm_br = bmesh.new()
        br_pts = []
        br_segs = 10
        for k in range(br_segs):
            tk = k / (br_segs - 1)
            p_br = attach_pt + dir_vec * (tk * branch_len) + Vector((0, 0, -0.015 * (tk**2)))
            br_pts.append(p_br)

            if k > 1:
                inst_proto = floret_proto if tk < 0.75 else bud_proto
                fl_inst = bpy.data.objects.new("Floret", inst_proto.data)
                fl_inst.location = p_br + Vector((random.uniform(-0.002, 0.002), random.uniform(-0.002, 0.002), random.uniform(-0.002, 0.002)))
                fl_inst.rotation_euler = Euler((random.uniform(-0.4, 0.4), random.uniform(-0.4, 0.4), branch_angle + random.uniform(-0.7, 0.7)))
                sc = random.uniform(0.75, 1.05) * (1.0 - tk * 0.25)
                fl_inst.scale = Vector((sc, sc, sc))
                stalk_elements.append(fl_inst)

        # Build branch tube
        prev_br_ring = None
        for k, pt_b in enumerate(br_pts):
            r_b = 0.003 * (1.0 - 0.55 * (k / (br_segs - 1)))
            tang = (br_pts[min(k+1, br_segs-1)] - br_pts[max(k-1, 0)]).normalized()
            rot_q_b = Vector((0,0,1)).rotation_difference(tang)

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

    # Terminal raceme tip florets
    for i in range(int(num_pts * 0.70), num_pts):
        pt_main = points[i]
        inst_proto = bud_proto if i > num_pts - 6 else floret_proto
        fl_inst = bpy.data.objects.new("Floret_Tip", inst_proto.data)
        fl_inst.location = pt_main + Vector((random.uniform(-0.004, 0.004), random.uniform(-0.004, 0.004), random.uniform(-0.002, 0.002)))
        fl_inst.rotation_euler = Euler((random.uniform(-0.8, 0.8), random.uniform(-0.8, 0.8), random.uniform(0, 6.28)))
        sc = random.uniform(0.65, 0.95)
        fl_inst.scale = Vector((sc, sc, sc))
        stalk_elements.append(fl_inst)

    # Cleanup prototypes from memory after instantiation
    bpy.data.objects.remove(floret_proto, do_unlink=True)
    bpy.data.objects.remove(bud_proto, do_unlink=True)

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
