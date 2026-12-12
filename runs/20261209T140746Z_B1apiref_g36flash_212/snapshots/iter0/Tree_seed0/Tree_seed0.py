import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

# ---------------------------------------------------------
# Scene Cleanup & Initialization
# ---------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

bpy.context.scene.cursor.location = (0, 0, 0)

# ---------------------------------------------------------
# Material Creation
# ---------------------------------------------------------
# Bark Material
bark_mat = bpy.data.materials.new(name="BarkMaterial")
bsdf_bark = bark_mat.node_tree.nodes.get("Principled BSDF")
if bsdf_bark:
    bsdf_bark.inputs["Base Color"].default_value = (0.22, 0.12, 0.05, 1.0)
    bsdf_bark.inputs["Roughness"].default_value = 0.9

# Leaf Material
leaf_mat = bpy.data.materials.new(name="LeafMaterial")
bsdf_leaf = leaf_mat.node_tree.nodes.get("Principled BSDF")
if bsdf_leaf:
    bsdf_leaf.inputs["Base Color"].default_value = (0.11, 0.42, 0.08, 1.0)
    bsdf_leaf.inputs["Roughness"].default_value = 0.38

# Pink Flower Material
flower_mat = bpy.data.materials.new(name="FlowerMaterial")
bsdf_flower = flower_mat.node_tree.nodes.get("Principled BSDF")
if bsdf_flower:
    bsdf_flower.inputs["Base Color"].default_value = (0.94, 0.36, 0.62, 1.0)
    bsdf_flower.inputs["Roughness"].default_value = 0.45

# ---------------------------------------------------------
# Leaf & Flower Prototype Vertices & Faces
# ---------------------------------------------------------
def get_leaf_verts_faces():
    """Returns local vertices and face indices for a cupped broadleaf mesh."""
    verts = [
        Vector((0.0, 0.0, 0.0)),        # 0: stem base
        Vector((-0.03, 0.04, 0.01)),   # 1: base left
        Vector((0.03, 0.04, 0.01)),    # 2: base right
        Vector((-0.05, 0.09, 0.015)),  # 3: mid left
        Vector((0.0, 0.09, -0.006)),   # 4: mid rib (cupped)
        Vector((0.05, 0.09, 0.015)),   # 5: mid right
        Vector((-0.03, 0.14, 0.01)),   # 6: tip left
        Vector((0.03, 0.14, 0.01)),    # 7: tip right
        Vector((0.0, 0.18, -0.01))     # 8: leaf tip
    ]
    faces = [
        [0, 1, 4], [0, 4, 2],
        [1, 3, 4], [2, 4, 5],
        [3, 6, 4], [5, 4, 7],
        [6, 8, 4], [7, 4, 8]
    ]
    return verts, faces

def get_floret_verts_faces():
    """Returns local vertices and face indices for a cluster of 5-petaled pink blossoms."""
    verts = []
    faces = []
    floret_centers = [
        Vector((0, 0, 0.025)),
        Vector((0.03, 0.018, 0.012)),
        Vector((-0.03, 0.012, 0.015)),
        Vector((0.012, -0.03, 0.01)),
        Vector((-0.018, -0.025, 0.006))
    ]
    for fc in floret_centers:
        c_idx = len(verts)
        verts.append(fc)
        n_petals = 5
        r_outer = 0.032
        r_inner = 0.01
        for i in range(n_petals):
            a_mid = (i / n_petals) * 2 * math.pi
            a_left = a_mid - (math.pi / n_petals) * 0.65
            a_right = a_mid + (math.pi / n_petals) * 0.65
            
            p_tip = fc + Vector((math.cos(a_mid)*r_outer, math.sin(a_mid)*r_outer, 0.008))
            p_l = fc + Vector((math.cos(a_left)*r_inner, math.sin(a_left)*r_inner, 0.002))
            p_r = fc + Vector((math.cos(a_right)*r_inner, math.sin(a_right)*r_inner, 0.002))
            
            idx_tip = len(verts)
            verts.append(p_tip)
            idx_l = len(verts)
            verts.append(p_l)
            idx_r = len(verts)
            verts.append(p_r)
            
            faces.append([c_idx, idx_l, idx_tip, idx_r])
            
    return verts, faces

# ---------------------------------------------------------
# Gnarled Trunk & Branch Structure
# ---------------------------------------------------------
def create_tree_trunk():
    curve_data = bpy.data.curves.new('TrunkCurveData', type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.fill_mode = 'FULL'
    curve_data.bevel_depth = 0.52
    curve_data.bevel_resolution = 6

    random.seed(101)

    # 1. Main thick trunk spline
    trunk_spline = curve_data.splines.new('BEZIER')
    trunk_pts = [
        (Vector((0.0, 0.0, 0.0)), 1.35),      # Flared root base
        (Vector((0.08, -0.05, 0.4)), 0.98),
        (Vector((-0.05, 0.08, 0.8)), 0.82),
        (Vector((0.0, 0.0, 1.2)), 0.72)       # Crown split node
    ]
    trunk_spline.bezier_points.add(len(trunk_pts) - 1)
    for i, (co, r) in enumerate(trunk_pts):
        bp = trunk_spline.bezier_points[i]
        bp.co = co
        bp.radius = r
        bp.handle_left_type = 'AUTO'
        bp.handle_right_type = 'AUTO'

    # 2. Radiating gnarled limbs
    num_limbs = 6
    canopy_anchors = []

    for i in range(num_limbs):
        angle = (i / num_limbs) * 2 * math.pi + random.uniform(-0.15, 0.15)
        dist1 = random.uniform(1.4, 2.0)
        z1 = random.uniform(1.6, 2.2)

        p_start = Vector((0.0, 0.0, 1.15)) + Vector((math.cos(angle)*0.22, math.sin(angle)*0.22, random.uniform(-0.05, 0.05)))
        p_mid = Vector((math.cos(angle)*dist1*0.5, math.sin(angle)*dist1*0.5, z1*0.75)) + Vector((random.uniform(-0.18, 0.18), random.uniform(-0.18, 0.18), 0))
        p_end = Vector((math.cos(angle)*dist1, math.sin(angle)*dist1, z1))

        spline = curve_data.splines.new('BEZIER')
        pts = [(p_start, 0.65), (p_mid, 0.45), (p_end, 0.3)]
        spline.bezier_points.add(len(pts) - 1)
        for j, (co, r) in enumerate(pts):
            bp = spline.bezier_points[j]
            bp.co = co
            bp.radius = r
            bp.handle_left_type = 'AUTO'
            bp.handle_right_type = 'AUTO'

        canopy_anchors.append(p_end)

        # Secondary sub-branches
        for k in range(3):
            sub_angle = angle + (0.52 if k == 0 else (-0.52 if k == 1 else random.uniform(-0.35, 0.35)))
            sub_dist = dist1 + random.uniform(0.85, 1.45)
            sub_z = z1 + random.uniform(0.3, 0.7)

            p_sub_mid = p_end + Vector((math.cos(sub_angle)*0.5, math.sin(sub_angle)*0.5, random.uniform(0.1, 0.3)))
            p_sub_end = Vector((math.cos(sub_angle)*sub_dist, math.sin(sub_angle)*sub_dist, sub_z))

            sub_spline = curve_data.splines.new('BEZIER')
            sub_pts = [(p_end, 0.28), (p_sub_mid, 0.18), (p_sub_end, 0.08)]
            sub_spline.bezier_points.add(len(sub_pts) - 1)
            for m, (co, r) in enumerate(sub_pts):
                bp = sub_spline.bezier_points[m]
                bp.co = co
                bp.radius = r
                bp.handle_left_type = 'AUTO'
                bp.handle_right_type = 'AUTO'

            canopy_anchors.append(p_sub_end)
            canopy_anchors.append((p_end + p_sub_end) * 0.5)

    curve_obj = bpy.data.objects.new('TrunkCurveObj', curve_data)
    bpy.context.collection.objects.link(curve_obj)

    # Convert curve to mesh via evaluated depsgraph
    dg = bpy.context.evaluated_depsgraph_get()
    trunk_mesh = bpy.data.meshes.new_from_object(curve_obj.evaluated_get(dg))
    trunk_obj = bpy.data.objects.new("TreeTrunk", trunk_mesh)
    bpy.context.collection.objects.link(trunk_obj)
    bpy.data.objects.remove(curve_obj, do_unlink=True)

    trunk_mesh.materials.append(bark_mat)

    for p in trunk_mesh.polygons:
        p.use_smooth = True

    return trunk_obj, canopy_anchors

# ---------------------------------------------------------
# Foliage Canopy (Leaves & Pink Flower Clusters)
# ---------------------------------------------------------
def generate_foliage_and_flowers(canopy_anchors):
    random.seed(2025)

    base_leaf_v, base_leaf_f = get_leaf_verts_faces()
    base_floret_v, base_floret_f = get_floret_verts_faces()

    leaf_bm = bmesh.new()
    flower_bm = bmesh.new()

    # Add central crown anchors to form a dense canopy
    crown_anchors = [
        Vector((0, 0, 2.3)), Vector((0.4, 0.3, 2.65)), Vector((-0.4, -0.3, 2.55)),
        Vector((0.55, -0.4, 2.5)), Vector((-0.5, 0.45, 2.6)), Vector((0.0, 0.0, 2.85))
    ]
    all_anchors = canopy_anchors + crown_anchors

    for anchor in all_anchors:
        # Cluster of leaves
        n_leaves = random.randint(20, 32)
        for _ in range(n_leaves):
            offset = Vector((
                random.gauss(0, 0.48),
                random.gauss(0, 0.48),
                random.gauss(0, 0.28)
            ))
            pos = anchor + offset

            rot = Euler((
                random.uniform(-0.45, 0.45),
                random.uniform(-0.45, 0.45),
                random.uniform(0, math.pi * 2)
            ), 'XYZ').to_matrix()

            scale = random.uniform(1.1, 1.65)

            vert_map = []
            for lv in base_leaf_v:
                transformed_v = pos + (rot @ (lv * scale))
                vert_map.append(leaf_bm.verts.new(transformed_v))

            for lf in base_leaf_f:
                leaf_bm.faces.new([vert_map[idx] for idx in lf])

        # Scattered pink flower clusters near upper surface
        if random.random() < 0.75:
            n_flowers = random.randint(1, 3)
            for _ in range(n_flowers):
                fl_offset = Vector((
                    random.uniform(-0.4, 0.4),
                    random.uniform(-0.4, 0.4),
                    random.uniform(0.12, 0.38)
                ))
                fl_pos = anchor + fl_offset

                fl_rot = Euler((
                    random.uniform(-0.25, 0.25),
                    random.uniform(-0.25, 0.25),
                    random.uniform(0, math.pi * 2)
                ), 'XYZ').to_matrix()

                fl_scale = random.uniform(1.2, 1.85)

                vert_map = []
                for fv in base_floret_v:
                    transformed_v = fl_pos + (fl_rot @ (fv * fl_scale))
                    vert_map.append(flower_bm.verts.new(transformed_v))

                for ff in base_floret_f:
                    flower_bm.faces.new([vert_map[idx] for idx in ff])

    # Finalize Leaf Mesh Object
    leaf_mesh = bpy.data.meshes.new("TreeLeavesMesh")
    leaf_bm.to_mesh(leaf_mesh)
    leaf_bm.free()
    leaf_mesh.materials.append(leaf_mat)
    for p in leaf_mesh.polygons:
        p.use_smooth = True
    leaf_obj = bpy.data.objects.new("TreeLeaves", leaf_mesh)
    bpy.context.collection.objects.link(leaf_obj)

    # Finalize Flower Mesh Object
    flower_mesh = bpy.data.meshes.new("TreeFlowersMesh")
    flower_bm.to_mesh(flower_mesh)
    flower_bm.free()
    flower_mesh.materials.append(flower_mat)
    for p in flower_mesh.polygons:
        p.use_smooth = True
    flower_obj = bpy.data.objects.new("TreeFlowers", flower_mesh)
    bpy.context.collection.objects.link(flower_obj)

    return leaf_obj, flower_obj

# ---------------------------------------------------------
# Execute Tree Generation
# ---------------------------------------------------------
trunk_obj, canopy_anchors = create_tree_trunk()
leaf_obj, flower_obj = generate_foliage_and_flowers(canopy_anchors)
