import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

# Set random seed
random.seed(42)

# Clear default scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

# Create materials in muted green tones
def create_materials():
    # Leaf: Deep muted olive green
    mat_leaf = bpy.data.materials.new(name="Mat_Veratrum_Leaf")
    mat_leaf.use_nodes = True
    bsdf_leaf = mat_leaf.node_tree.nodes.get("Principled BSDF")
    if bsdf_leaf:
        bsdf_leaf.inputs["Base Color"].default_value = (0.07, 0.15, 0.05, 1.0)
        bsdf_leaf.inputs["Roughness"].default_value = 0.35

    # Stem: Slightly lighter olive stem
    mat_stem = bpy.data.materials.new(name="Mat_Veratrum_Stem")
    mat_stem.use_nodes = True
    bsdf_stem = mat_stem.node_tree.nodes.get("Principled BSDF")
    if bsdf_stem:
        bsdf_stem.inputs["Base Color"].default_value = (0.12, 0.22, 0.08, 1.0)
        bsdf_stem.inputs["Roughness"].default_value = 0.40

    # Floret: Bright muted yellow-green for contrast
    mat_floret = bpy.data.materials.new(name="Mat_Veratrum_Floret")
    mat_floret.use_nodes = True
    bsdf_floret = mat_floret.node_tree.nodes.get("Principled BSDF")
    if bsdf_floret:
        bsdf_floret.inputs["Base Color"].default_value = (0.25, 0.36, 0.12, 1.0)
        bsdf_floret.inputs["Roughness"].default_value = 0.45

    return mat_leaf, mat_stem, mat_floret

mat_leaf, mat_stem, mat_floret = create_materials()

# Leaf generation with prominent longitudinal pleats (Veratrum pleated leaf structure)
def build_leaf(name, length=0.70, max_width=0.22, pleat_count=7, arch_amount=0.30):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bm = bmesh.new()

    rows = 28
    cols = pleat_count * 2 + 1

    grid = []
    for r in range(rows):
        u = r / (rows - 1)
        w_env = math.sin(u * math.pi) ** 0.65 if u > 0.04 else u / 0.04
        w_env = max(0.01, w_env)

        y = u * length
        z_arch = -arch_amount * (u ** 2) + 0.04 * math.sin(u * math.pi)

        row_verts = []
        for c in range(cols):
            v = (c / (cols - 1)) - 0.5
            x = v * max_width * w_env

            pleat = math.cos(c * math.pi) * 0.020 * w_env
            center_fold = -0.012 * (1.0 - abs(v) * 2) * w_env

            pos = Vector((x, y, z_arch + pleat + center_fold))
            vert = bm.verts.new(pos)
            row_verts.append(vert)
        grid.append(row_verts)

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

    mod_sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.002
    
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 1

    return obj

# Leafy base rosette
def create_leafy_base():
    base_group = []
    num_leaves = 15
    golden_angle = 2.39996

    for i in range(num_leaves):
        t = i / (num_leaves - 1)
        length = 0.72 - t * 0.26
        width = 0.24 - t * 0.08
        arch = 0.36 - t * 0.16

        leaf_obj = build_leaf(f"Leaf_{i}", length=length, max_width=width, pleat_count=7, arch_amount=arch)
        
        angle = i * golden_angle + random.uniform(-0.05, 0.05)
        tilt = math.radians(78.0 - t * 52.0)
        z_pos = t * 0.16

        leaf_obj.location = Vector((0, 0, z_pos))
        leaf_obj.rotation_mode = 'XYZ'
        leaf_obj.rotation_euler = Euler((tilt, 0, angle), 'ZXY')

        base_group.append(leaf_obj)

    return base_group

# Build multi-floret cluster mesh for rich, dense racemes
def build_floret_cluster_mesh(mat):
    bm = bmesh.new()
    
    # Create 6 star-like florets bundled into a cluster
    cluster_count = 6
    for cl in range(cluster_count):
        cl_offset = Vector((
            random.uniform(-0.018, 0.018),
            random.uniform(-0.018, 0.018),
            random.uniform(-0.010, 0.010)
        ))
        
        num_tepals = 6
        for i in range(num_tepals):
            angle = i * (2 * math.pi / num_tepals) + random.uniform(-0.1, 0.1)
            rot_m = Matrix.Rotation(angle, 3, 'Z')
            
            p0 = cl_offset + rot_m @ Vector((0, 0, 0))
            p1 = cl_offset + rot_m @ Vector((0.005, 0.010, 0.003))
            p2 = cl_offset + rot_m @ Vector((0.0, 0.022, 0.002))
            p3 = cl_offset + rot_m @ Vector((-0.005, 0.010, 0.003))

            v0 = bm.verts.new(p0)
            v1 = bm.verts.new(p1)
            v2 = bm.verts.new(p2)
            v3 = bm.verts.new(p3)

            bm.faces.new((v0, v1, v2, v3))

        # Central pistil/stamen hub
        bmesh.ops.create_icosphere(
            bm, 
            subdivisions=1, 
            radius=0.005, 
            matrix=Matrix.Translation(cl_offset + Vector((0, 0, 0.003)))
        )

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("FloretClusterMesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    return mesh

# Build arching flower stalk with dense racemes
def build_flower_stalk():
    bm_stem = bmesh.new()
    
    num_pts = 45
    stem_height = 1.25
    
    # Arc trajectory extending outward in X/Y and bending gracefully
    points = []
    radii = []
    for i in range(num_pts):
        t = i / (num_pts - 1)
        z = t * stem_height
        x = 0.40 * (t ** 1.7)
        y = 0.22 * (t ** 1.5)
        r = 0.018 * (1.0 - 0.65 * t)
        points.append(Vector((x, y, z)))
        radii.append(r)

    # Main stalk tube geometry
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
                bm_stem.faces.new((prev_ring[s], prev_ring[(s + 1) % segments], ring_verts[(s + 1) % segments], ring_verts[s]))
        prev_ring = ring_verts

    for f in bm_stem.faces:
        f.smooth = True

    stem_mesh = bpy.data.meshes.new("FlowerStalk")
    bm_stem.to_mesh(stem_mesh)
    bm_stem.free()

    stem_obj = bpy.data.objects.new("FlowerStalk", stem_mesh)
    stem_obj.data.materials.append(mat_stem)

    floret_cluster_mesh = build_floret_cluster_mesh(mat_floret)
    stalk_elements = [stem_obj]

    # Lateral raceme branches in upper 65% of stalk
    num_branches = 14
    for b in range(num_branches):
        tb = 0.35 + 0.60 * (b / num_branches)
        idx = int(tb * (num_pts - 1))
        attach_pt = points[idx]

        branch_angle = b * 2.39996 + random.uniform(-0.2, 0.2)
        branch_len = (0.24 - (tb - 0.35) * 0.18) * random.uniform(0.85, 1.15)
        branch_len = max(0.07, branch_len)

        dir_vec = Vector((math.cos(branch_angle), math.sin(branch_angle), 0.30)).normalized()

        bm_br = bmesh.new()
        br_pts = []
        br_segs = 10
        for k in range(br_segs):
            tk = k / (br_segs - 1)
            p_br = attach_pt + dir_vec * (tk * branch_len) + Vector((0, 0, -0.025 * (tk**2)))
            br_pts.append(p_br)

            # Place floret clusters densely along each branch
            if k >= 1:
                fl_inst = bpy.data.objects.new("FloretCluster", floret_cluster_mesh)
                fl_inst.location = p_br
                fl_inst.rotation_euler = Euler((
                    random.uniform(-0.5, 0.5), 
                    random.uniform(-0.5, 0.5), 
                    random.uniform(0, 6.28)
                ))
                sc = random.uniform(0.95, 1.35) * (1.0 - tk * 0.35)
                fl_inst.scale = Vector((sc, sc, sc))
                stalk_elements.append(fl_inst)

        # Branch stem tube
        prev_br_ring = None
        for k, pt_b in enumerate(br_pts):
            r_b = 0.006 * (1.0 - 0.5 * (k / (br_segs - 1)))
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

    # Terminal spike floret clusters along central upper stalk
    for i in range(int(num_pts * 0.38), num_pts):
        pt_main = points[i]
        fl_inst = bpy.data.objects.new("FloretCluster_Main", floret_cluster_mesh)
        fl_inst.location = pt_main + Vector((
            random.uniform(-0.012, 0.012), 
            random.uniform(-0.012, 0.012), 
            0
        ))
        fl_inst.rotation_euler = Euler((
            random.uniform(-0.5, 0.5), 
            random.uniform(-0.5, 0.5), 
            random.uniform(0, 6.28)
        ))
        sc = random.uniform(1.0, 1.4) * (1.0 - (i / num_pts) * 0.35)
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