import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# ---------------------------------------------------------
# Scene Initialization & Cleanup
# ---------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

bpy.context.scene.cursor.location = (0, 0, 0)

if "Collection" not in bpy.data.collections:
    coll = bpy.data.collections.new("Collection")
    bpy.context.scene.collection.children.link(coll)

# ---------------------------------------------------------
# Leaf Prototype Geometry
# ---------------------------------------------------------
def create_leaf_prototype():
    mesh = bpy.data.meshes.new("LeafProtoMesh")
    obj = bpy.data.objects.new("LeafProto", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    
    # Construct an organic broadleaf mesh with midrib cupping
    v_stem  = bm.verts.new((0.0, -0.02, 0.0))
    v_base_l = bm.verts.new((-0.04, 0.03, 0.008))
    v_base_r = bm.verts.new((0.04, 0.03, 0.008))
    v_mid_l  = bm.verts.new((-0.07, 0.10, 0.015))
    v_mid_c  = bm.verts.new((0.0, 0.10, -0.008)) # midrib drop
    v_mid_r  = bm.verts.new((0.07, 0.10, 0.015))
    v_tip_l  = bm.verts.new((-0.04, 0.17, 0.008))
    v_tip_r  = bm.verts.new((0.04, 0.17, 0.008))
    v_tip    = bm.verts.new((0.0, 0.22, -0.012)) # tip downward curve

    bm.faces.new([v_stem, v_base_l, v_mid_c])
    bm.faces.new([v_stem, v_mid_c, v_base_r])
    bm.faces.new([v_base_l, v_mid_l, v_mid_c])
    bm.faces.new([v_base_r, v_mid_c, v_mid_r])
    bm.faces.new([v_mid_l, v_tip_l, v_mid_c])
    bm.faces.new([v_mid_r, v_mid_c, v_tip_r])
    bm.faces.new([v_tip_l, v_tip, v_mid_c])
    bm.faces.new([v_tip_r, v_mid_c, v_tip])

    bm.to_mesh(mesh)
    bm.free()

    mat = bpy.data.materials.new(name="LeafMaterial")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.13, 0.45, 0.10, 1.0) # Lush green
        bsdf.inputs["Roughness"].default_value = 0.38
    mesh.materials.append(mat)

    return obj

# ---------------------------------------------------------
# Pink Flower Cluster Prototype Geometry
# ---------------------------------------------------------
def create_flower_cluster_prototype():
    mesh = bpy.data.meshes.new("FlowerProtoMesh")
    obj = bpy.data.objects.new("FlowerProto", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    petal_mat = bpy.data.materials.new(name="FlowerPetalMaterial")
    petal_mat.use_nodes = True
    bsdf = petal_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.94, 0.38, 0.62, 1.0) # Vibrant pink
        bsdf.inputs["Roughness"].default_value = 0.45
    mesh.materials.append(petal_mat)

    floret_offsets = [
        Vector((0, 0, 0.02)),
        Vector((0.035, 0.02, 0.005)),
        Vector((-0.035, 0.015, 0.01)),
        Vector((0.01, -0.035, 0.005)),
        Vector((-0.02, -0.025, -0.005))
    ]

    for center in floret_offsets:
        v_center = bm.verts.new(center)
        n_petals = 5
        r_petal = 0.03
        for i in range(n_petals):
            a1 = (i / n_petals) * 2 * math.pi
            a2 = ((i + 0.5) / n_petals) * 2 * math.pi
            a3 = ((i + 1) / n_petals) * 2 * math.pi

            p1 = center + Vector((math.cos(a1)*r_petal*0.3, math.sin(a1)*r_petal*0.3, 0.004))
            p2 = center + Vector((math.cos(a2)*r_petal, math.sin(a2)*r_petal, 0.012))
            p3 = center + Vector((math.cos(a3)*r_petal*0.3, math.sin(a3)*r_petal*0.3, 0.004))

            vp1 = bm.verts.new(p1)
            vp2 = bm.verts.new(p2)
            vp3 = bm.verts.new(p3)

            bm.faces.new([v_center, vp1, vp2, vp3])

    bm.to_mesh(mesh)
    bm.free()

    return obj

# ---------------------------------------------------------
# Short, Thick & Gnarled Trunk + Branches
# ---------------------------------------------------------
def create_tree_trunk_and_branches():
    curve_data = bpy.data.curves.new('TrunkCurveData', type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.fill_mode = 'FULL'
    curve_data.bevel_depth = 0.48
    curve_data.bevel_resolution = 6

    # 1. Main thick trunk spline (short & sturdy)
    trunk_spline = curve_data.splines.new('BEZIER')
    trunk_pts = [
        (Vector((0.0, 0.0, 0.0)), 1.55),     # Flared base
        (Vector((0.12, -0.08, 0.5)), 1.1),
        (Vector((-0.06, 0.09, 1.1)), 0.95),
        (Vector((0.0, 0.0, 1.5)), 0.82)      # Crown split point
    ]
    trunk_spline.bezier_points.add(len(trunk_pts) - 1)
    for i, (co, r) in enumerate(trunk_pts):
        bp = trunk_spline.bezier_points[i]
        bp.co = co
        bp.radius = r
        bp.handle_left_type = 'AUTO'
        bp.handle_right_type = 'AUTO'

    # 2. Main spreading branches radiating outwards for broad canopy
    random.seed(42)
    num_limbs = 6
    branch_tips = []

    for i in range(num_limbs):
        base_angle = (i / num_limbs) * 2 * math.pi + random.uniform(-0.15, 0.15)
        dist1 = random.uniform(1.5, 2.0)
        z1 = random.uniform(1.9, 2.4)

        p_start = Vector((0.0, 0.0, 1.45)) + Vector((math.cos(base_angle)*0.25, math.sin(base_angle)*0.25, random.uniform(-0.05, 0.05)))
        p_mid   = Vector((math.cos(base_angle)*dist1*0.5, math.sin(base_angle)*dist1*0.5, z1*0.8))
        p_end   = Vector((math.cos(base_angle)*dist1, math.sin(base_angle)*dist1, z1))

        spline = curve_data.splines.new('BEZIER')
        pts = [(p_start, 0.68), (p_mid, 0.45), (p_end, 0.28)]
        spline.bezier_points.add(len(pts) - 1)
        for j, (co, r) in enumerate(pts):
            bp = spline.bezier_points[j]
            bp.co = co
            bp.radius = r
            bp.handle_left_type = 'AUTO'
            bp.handle_right_type = 'AUTO'

        # Sub-branches
        for k in range(2):
            sub_angle = base_angle + (0.45 if k == 0 else -0.45) + random.uniform(-0.2, 0.2)
            sub_dist  = dist1 + random.uniform(1.1, 1.7)
            sub_z     = z1 + random.uniform(0.3, 0.7)

            p_sub_mid = p_end + Vector((math.cos(sub_angle)*0.6, math.sin(sub_angle)*0.6, random.uniform(0.1, 0.25)))
            p_sub_end = Vector((math.cos(sub_angle)*sub_dist, math.sin(sub_angle)*sub_dist, sub_z))

            sub_spline = curve_data.splines.new('BEZIER')
            sub_pts = [(p_end, 0.25), (p_sub_mid, 0.16), (p_sub_end, 0.06)]
            sub_spline.bezier_points.add(len(sub_pts) - 1)
            for m, (co, r) in enumerate(sub_pts):
                bp = sub_spline.bezier_points[m]
                bp.co = co
                bp.radius = r
                bp.handle_left_type = 'AUTO'
                bp.handle_right_type = 'AUTO'

            branch_tips.append(p_sub_end)

    curve_obj = bpy.data.objects.new('TrunkCurveObj', curve_data)
    bpy.context.collection.objects.link(curve_obj)

    # Convert curve to mesh object safely via evaluated depsgraph
    dg = bpy.context.evaluated_depsgraph_get()
    trunk_mesh_eval = bpy.data.meshes.new_from_object(curve_obj.evaluated_get(dg))
    trunk_obj = bpy.data.objects.new("TrunkMesh", trunk_mesh_eval)
    bpy.context.collection.objects.link(trunk_obj)
    bpy.data.objects.remove(curve_obj, do_unlink=True)

    # Bark Material
    bark_mat = bpy.data.materials.new(name="BarkMaterial")
    bark_mat.use_nodes = True
    bsdf = bark_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.24, 0.13, 0.06, 1.0) # Warm bark brown
        bsdf.inputs["Roughness"].default_value = 0.88
    trunk_obj.data.materials.append(bark_mat)

    for poly in trunk_obj.data.polygons:
        poly.use_smooth = True

    return trunk_obj, branch_tips

# ---------------------------------------------------------
# Broad, Irregular Canopy Hull Base
# ---------------------------------------------------------
def create_canopy_base(branch_tips):
    canopy_mesh = bpy.data.meshes.new("CanopyBaseMesh")
    canopy_obj = bpy.data.objects.new("CanopyBase", canopy_mesh)
    bpy.context.collection.objects.link(canopy_obj)

    bm = bmesh.new()

    # Place overlapping spherical lobes along branch tips + central crown
    center_locs = [
        Vector((0, 0, 2.5)),
        Vector((0.6, 0.4, 2.9)),
        Vector((-0.5, -0.6, 2.8)),
        Vector((0.3, -0.7, 2.7)),
        Vector((-0.6, 0.5, 2.6))
    ]
    all_locs = list(branch_tips) + center_locs

    random.seed(99)
    for loc in all_locs:
        r = random.uniform(1.4, 1.9)
        matrix = Matrix.Translation(loc)
        bmesh.ops.create_uvsphere(
            bm,
            u_segments=16,
            v_segments=12,
            radius=r,
            matrix=matrix
        )

    bm.to_mesh(canopy_mesh)
    bm.free()

    # Deform canopy hull to give organic cloud-like irregularities
    for v in canopy_mesh.vertices:
        p = v.co
        disp = math.sin(p.x * 1.4) * math.cos(p.y * 1.4) * math.sin(p.z * 1.4) * 0.40
        disp += math.sin(p.x * 3.1 + 0.8) * 0.18
        v.co += v.co.normalized() * disp

    inner_mat = bpy.data.materials.new(name="InnerCanopyMaterial")
    inner_mat.use_nodes = True
    bsdf = inner_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.09, 0.24, 0.06, 1.0) # Deep shadow green
        bsdf.inputs["Roughness"].default_value = 0.9
    canopy_mesh.materials.append(inner_mat)

    for poly in canopy_mesh.polygons:
        poly.use_smooth = True

    return canopy_obj

# ---------------------------------------------------------
# Geometry Nodes Setup: Foliage Leaves & Pink Flower Clusters
# ---------------------------------------------------------
def setup_canopy_geonodes(canopy_obj, leaf_obj, flower_obj):
    gn_mod = canopy_obj.modifiers.new(name="CanopyGeoNodes", type='NODES')
    ng = bpy.data.node_groups.new(name="CanopyGNTree", type='GeometryNodeTree')
    gn_mod.node_group = ng

    in_sock = ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    out_sock = ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    ng.interface.move(in_sock, 0)

    nodes = ng.nodes

    in_node = nodes.new('NodeGroupInput')
    out_node = nodes.new('NodeGroupOutput')
    in_node.location = (-700, 0)
    out_node.location = (800, 0)

    # Leaf Distribution
    dist_leaves = nodes.new('GeometryNodeDistributePointsOnFaces')
    dist_leaves.location = (-400, 250)
    dist_leaves.dist_mode = 'POISSON'
    dist_leaves.inputs['Distance Min'].default_value = 0.085
    dist_leaves.inputs['Density Max'].default_value = 200.0

    leaf_info = nodes.new('GeometryNodeObjectInfo')
    leaf_info.location = (-400, 0)
    leaf_info.inputs['Object'].default_value = leaf_obj

    rand_rot_leaf = nodes.new('FunctionNodeRandomValue')
    rand_rot_leaf.location = (-400, -200)
    rand_rot_leaf.data_type = 'FLOAT_VECTOR'
    rand_rot_leaf.inputs['Min'].default_value = (-0.6, -0.6, -3.14159)
    rand_rot_leaf.inputs['Max'].default_value = (0.6, 0.6, 3.14159)

    rand_scale_leaf = nodes.new('FunctionNodeRandomValue')
    rand_scale_leaf.location = (-400, -400)
    rand_scale_leaf.data_type = 'FLOAT'
    rand_scale_leaf.inputs['Min'].default_value = 0.85
    rand_scale_leaf.inputs['Max'].default_value = 1.35

    inst_leaves = nodes.new('GeometryNodeInstanceOnPoints')
    inst_leaves.location = (100, 200)

    # Flower Cluster Distribution
    dist_flowers = nodes.new('GeometryNodeDistributePointsOnFaces')
    dist_flowers.location = (-400, -650)
    dist_flowers.dist_mode = 'POISSON'
    dist_flowers.inputs['Distance Min'].default_value = 0.32
    dist_flowers.inputs['Density Max'].default_value = 14.0

    flower_info = nodes.new('GeometryNodeObjectInfo')
    flower_info.location = (-400, -900)
    flower_info.inputs['Object'].default_value = flower_obj

    rand_rot_flower = nodes.new('FunctionNodeRandomValue')
    rand_rot_flower.location = (-400, -1100)
    rand_rot_flower.data_type = 'FLOAT_VECTOR'
    rand_rot_flower.inputs['Min'].default_value = (-0.3, -0.3, -3.14159)
    rand_rot_flower.inputs['Max'].default_value = (0.3, 0.3, 3.14159)

    inst_flowers = nodes.new('GeometryNodeInstanceOnPoints')
    inst_flowers.location = (100, -650)

    # Combine & Realize
    join_node = nodes.new('GeometryNodeJoinGeometry')
    join_node.location = (400, 0)

    realize_node = nodes.new('GeometryNodeRealizeInstances')
    realize_node.location = (600, 0)

    links = ng.links

    # Leaves wiring
    links.new(in_node.outputs['Geometry'], dist_leaves.inputs['Mesh'])
    links.new(dist_leaves.outputs['Points'], inst_leaves.inputs['Points'])
    links.new(leaf_info.outputs['Geometry'], inst_leaves.inputs['Instance'])
    links.new(rand_rot_leaf.outputs['Value'], inst_leaves.inputs['Rotation'])
    links.new(rand_scale_leaf.outputs['Value'], inst_leaves.inputs['Scale'])

    # Flowers wiring
    links.new(in_node.outputs['Geometry'], dist_flowers.inputs['Mesh'])
    links.new(dist_flowers.outputs['Points'], inst_flowers.inputs['Points'])
    links.new(flower_info.outputs['Geometry'], inst_flowers.inputs['Instance'])
    links.new(rand_rot_flower.outputs['Value'], inst_flowers.inputs['Rotation'])

    # Join inner hull volume + leaves + flowers
    links.new(in_node.outputs['Geometry'], join_node.inputs['Geometry'])
    links.new(inst_leaves.outputs['Instances'], join_node.inputs['Geometry'])
    links.new(inst_flowers.outputs['Instances'], join_node.inputs['Geometry'])

    links.new(join_node.outputs['Geometry'], realize_node.inputs['Geometry'])
    links.new(realize_node.outputs['Geometry'], out_node.inputs['Geometry'])

# ---------------------------------------------------------
# Main Generation Execution
# ---------------------------------------------------------
leaf_proto = create_leaf_prototype()
flower_proto = create_flower_cluster_prototype()

trunk_obj, branch_tips = create_tree_trunk_and_branches()
canopy_base_obj = create_canopy_base(branch_tips)

setup_canopy_geonodes(canopy_base_obj, leaf_proto, flower_proto)

# Bake GeoNodes geometry into final mesh object
dg = bpy.context.evaluated_depsgraph_get()
canopy_final_mesh = bpy.data.meshes.new_from_object(canopy_base_obj.evaluated_get(dg))
canopy_final_obj = bpy.data.objects.new("BroadleafCanopy", canopy_final_mesh)
bpy.context.collection.objects.link(canopy_final_obj)

# Cleanup helper objects
bpy.data.objects.remove(canopy_base_obj, do_unlink=True)
bpy.data.objects.remove(leaf_proto, do_unlink=True)
bpy.data.objects.remove(flower_proto, do_unlink=True)
