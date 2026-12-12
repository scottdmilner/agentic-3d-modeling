import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

# Set random seed for consistent procedural output
random.seed(42)

def clear_scene():
    """Remove default objects from the scene."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

def create_materials():
    """Create basic materials for leaves, stems, petals, and stamens."""
    # Leaf material
    mat_leaf = bpy.data.materials.new(name="Mat_Leaf")
    mat_leaf.use_nodes = True
    bsdf = mat_leaf.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.07, 0.25, 0.05, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.35

    # Stem material
    mat_stem = bpy.data.materials.new(name="Mat_Stem")
    mat_stem.use_nodes = True
    bsdf = mat_stem.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.12, 0.32, 0.08, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.4

    # Petal material
    mat_petal = bpy.data.materials.new(name="Mat_Petal")
    mat_petal.use_nodes = True
    bsdf = mat_petal.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.96, 0.96, 0.93, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.3

    # Stamen material
    mat_stamen = bpy.data.materials.new(name="Mat_Stamen")
    mat_stamen.use_nodes = True
    bsdf = mat_stamen.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.95, 0.75, 0.1, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.5

    return mat_leaf, mat_stem, mat_petal, mat_stamen

def create_leaf_mesh(name, length=0.6, max_width=0.22, arch=0.18, fold=0.06, wave=0.012, mat=None):
    """Procedurally generate a broad curved leaf mesh with a petiole stem."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()

    num_l = 16  # Length subdivisions
    num_w = 8   # Width subdivisions
    petiole_frac = 0.22  # Fraction of length that forms the stem/petiole

    grid_verts = []

    for i in range(num_l + 1):
        u = i / num_l
        row = []

        y = u * length
        z_arch = math.sin(u * math.pi) * arch * (1.1 - u * 0.4)

        if u < petiole_frac:
            # Petiole / leaf stem
            t_p = u / petiole_frac
            w_curr = 0.015 + 0.02 * (t_p ** 2)
            camber = 0.008
        else:
            # Broad leaf blade
            t_b = (u - petiole_frac) / (1.0 - petiole_frac)
            w_curr = max_width * math.sin(t_b * math.pi) ** 0.7
            camber = fold * math.sin(t_b * math.pi)

        for j in range(num_w + 1):
            v = (j / num_w) * 2.0 - 1.0
            x = v * w_curr * 0.5
            v_abs = abs(v)
            
            # V-shaped crease along midrib & gentle cupping
            z_fold = (v_abs ** 1.2) * camber
            edge_wave = math.sin(u * 14.0 + v * 2.5) * wave * (v_abs ** 2) if u >= petiole_frac else 0.0
            
            z = z_arch + z_fold + edge_wave
            row.append(bm.verts.new((x, y, z)))
            
        grid_verts.append(row)

    # Build faces
    for i in range(num_l):
        for j in range(num_w):
            v0 = grid_verts[i][j]
            v1 = grid_verts[i][j+1]
            v2 = grid_verts[i+1][j+1]
            v3 = grid_verts[i+1][j]
            bm.faces.new((v0, v1, v2, v3))

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    
    # Solidify modifier for leaf thickness
    sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    sol.thickness = 0.003
    
    # Subdivision modifier for smooth curved geometry
    sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 2
    sub.render_levels = 2
    
    if mat:
        obj.data.materials.append(mat)
        
    return obj

def create_shared_flower_meshes():
    """Create reusable high-detail template meshes for petals, stamens, receptacles, and buds."""
    # 1. Petal Mesh
    petal_mesh = bpy.data.meshes.new("Shared_Petal_Mesh")
    bm = bmesh.new()
    n_u, n_v = 6, 4
    p_length = 0.07
    p_width = 0.04

    p_verts = []
    for i in range(n_u + 1):
        u = i / n_u
        row = []
        y = u * p_length
        w = p_width * math.sin(u * math.pi) ** 0.65
        z_cup = math.sin(u * math.pi) * 0.01 - (1.0 - math.cos(u * math.pi * 0.5)) * 0.008

        for j in range(n_v + 1):
            v = (j / n_v) * 2.0 - 1.0
            x = v * w * 0.5
            z = z_cup - (abs(v) ** 1.5) * 0.005
            row.append(bm.verts.new((x, y, z)))
        p_verts.append(row)

    for i in range(n_u):
        for j in range(n_v):
            bm.faces.new((p_verts[i][j], p_verts[i][j+1], p_verts[i+1][j+1], p_verts[i+1][j]))

    bm.to_mesh(petal_mesh)
    bm.free()

    # 2. Stamen Mesh
    bm_st = bmesh.new()
    bmesh.ops.create_cone(bm_st, cap_ends=True, radius1=0.0007, radius2=0.0007, depth=0.016)
    bmesh.ops.create_icosphere(bm_st, subdivisions=1, radius=0.0022, matrix=Matrix.Translation((0, 0, 0.008)))
    stamen_mesh = bpy.data.meshes.new("Shared_Stamen_Mesh")
    bm_st.to_mesh(stamen_mesh)
    bm_st.free()

    # 3. Center Receptacle Mesh
    bm_c = bmesh.new()
    bmesh.ops.create_icosphere(bm_c, subdivisions=2, radius=0.009)
    center_mesh = bpy.data.meshes.new("Shared_Center_Mesh")
    bm_c.to_mesh(center_mesh)
    bm_c.free()

    # 4. Calyx Mesh
    bm_cx = bmesh.new()
    bmesh.ops.create_cone(bm_cx, cap_ends=True, radius1=0.009, radius2=0.002, depth=0.01)
    calyx_mesh = bpy.data.meshes.new("Shared_Calyx_Mesh")
    bm_cx.to_mesh(calyx_mesh)
    bm_cx.free()

    # 5. Bud Mesh
    bm_b = bmesh.new()
    bmesh.ops.create_icosphere(bm_b, subdivisions=2, radius=0.016)
    for v in bm_b.verts:
        if v.co.z > 0:
            v.co.z *= 1.6
            v.co.x *= 0.75
            v.co.y *= 0.75
    bud_mesh = bpy.data.meshes.new("Shared_Bud_Mesh")
    bm_b.to_mesh(bud_mesh)
    bm_b.free()

    return petal_mesh, stamen_mesh, center_mesh, calyx_mesh, bud_mesh

def spawn_flower_instance(petal_mesh, stamen_mesh, center_mesh, calyx_mesh, 
                          mat_petal, mat_stamen, mat_stem):
    """Assemble a single white bloom object from shared component meshes."""
    flower_parent = bpy.data.objects.new("Flower", None)
    bpy.context.collection.objects.link(flower_parent)

    num_petals = random.choice([5, 6])
    for k in range(num_petals):
        p_obj = bpy.data.objects.new("Petal", petal_mesh)
        p_obj.data.materials.append(mat_petal)
        bpy.context.collection.objects.link(p_obj)
        p_obj.parent = flower_parent

        angle = k * (2.0 * math.pi / num_petals) + random.uniform(-0.04, 0.04)
        tilt = math.radians(random.uniform(22, 34))
        
        p_obj.rotation_euler = Euler((tilt, 0, angle), 'ZYX')
        p_obj.location = Vector((math.sin(angle)*0.004, math.cos(angle)*0.004, 0))

    # Center pistil/receptacle
    c_obj = bpy.data.objects.new("Center", center_mesh)
    c_obj.data.materials.append(mat_stamen)
    c_obj.location = Vector((0, 0, 0.003))
    c_obj.scale = (1, 1, 0.7)
    bpy.context.collection.objects.link(c_obj)
    c_obj.parent = flower_parent

    # Ring of stamens
    num_stamens = 8
    for s in range(num_stamens):
        st_obj = bpy.data.objects.new("Stamen", stamen_mesh)
        st_obj.data.materials.append(mat_stamen)
        bpy.context.collection.objects.link(st_obj)
        st_obj.parent = flower_parent
        
        s_angle = s * (2.0 * math.pi / num_stamens) + random.uniform(-0.1, 0.1)
        st_obj.location = Vector((math.cos(s_angle)*0.007, math.sin(s_angle)*0.007, 0.004))
        st_obj.rotation_euler = Euler((math.radians(random.uniform(5, 18)), 0, s_angle), 'ZYX')

    # Calyx
    cx_obj = bpy.data.objects.new("Calyx", calyx_mesh)
    cx_obj.data.materials.append(mat_stem)
    cx_obj.location = Vector((0, 0, -0.005))
    bpy.context.collection.objects.link(cx_obj)
    cx_obj.parent = flower_parent

    return flower_parent

def create_flowering_stalk(name, height, shared_meshes, mat_stem, mat_petal, mat_stamen):
    """Generate a tall branching stem with pedicels, white blooms, and buds."""
    petal_mesh, stamen_mesh, center_mesh, calyx_mesh, bud_mesh = shared_meshes

    stalk_root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(stalk_root)

    # Main stalk spline path simulation
    num_points = 18
    points = []
    sway_phase = random.uniform(0, math.pi * 2)
    sway_amount = random.uniform(0.04, 0.09)
    tilt_angle = random.uniform(0.08, 0.22)
    tilt_dir = random.uniform(0, math.pi * 2)

    for i in range(num_points):
        t = i / (num_points - 1)
        z = t * height
        offset_r = math.sin(t * math.pi * 1.3 + sway_phase) * sway_amount * t
        x = math.cos(tilt_dir) * (z * math.tan(tilt_angle)) + math.cos(tilt_dir + 1.57) * offset_r
        y = math.sin(tilt_dir) * (z * math.tan(tilt_angle)) + math.sin(tilt_dir + 1.57) * offset_r
        points.append(Vector((x, y, z)))

    # Construct main stem tube mesh
    bm_stem = bmesh.new()
    stem_verts = []
    base_radius = random.uniform(0.009, 0.012)
    tip_radius = 0.0025
    segments_radial = 8

    for i, pt in enumerate(points):
        t = i / (num_points - 1)
        r = base_radius * (1.0 - t) + tip_radius * t
        
        if i < num_points - 1:
            tangent = (points[i+1] - pt).normalized()
        else:
            tangent = (pt - points[i-1]).normalized()
            
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.9:
            up = Vector((1, 0, 0))
        side = tangent.cross(up).normalized()
        norm = side.cross(tangent).normalized()

        ring = []
        for j in range(segments_radial):
            a = j * (2.0 * math.pi / segments_radial)
            v_pos = pt + (side * math.cos(a) + norm * math.sin(a)) * r
            ring.append(bm_stem.verts.new(v_pos))
        stem_verts.append(ring)

    for i in range(num_points - 1):
        for j in range(segments_radial):
            j_next = (j + 1) % segments_radial
            bm_stem.faces.new((stem_verts[i][j], stem_verts[i][j_next], stem_verts[i+1][j_next], stem_verts[i+1][j]))

    stem_mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm_stem.to_mesh(stem_mesh)
    bm_stem.free()

    stem_main_obj = bpy.data.objects.new(f"{name}_Main", stem_mesh)
    stem_main_obj.data.materials.append(mat_stem)
    bpy.context.collection.objects.link(stem_main_obj)
    stem_main_obj.parent = stalk_root

    sub = stem_main_obj.modifiers.new("Subsurf", 'SUBSURF')
    sub.levels = 1

    # Attach pedicels & flowers/buds along upper section of stalk
    start_t = 0.38
    num_flowers = random.randint(8, 12)

    for f_idx in range(num_flowers):
        t = start_t + (1.0 - start_t) * (f_idx / num_flowers)
        pt_idx = int(t * (num_points - 1))
        attach_pt = points[pt_idx]

        spiral_angle = f_idx * 2.3 + random.uniform(-0.25, 0.25)
        pedicel_dir = Vector((math.cos(spiral_angle), math.sin(spiral_angle), random.uniform(0.2, 0.55))).normalized()
        pedicel_len = random.uniform(0.035, 0.075) * (1.2 - t * 0.5)
        pedicel_end = attach_pt + pedicel_dir * pedicel_len

        # Construct pedicel mesh
        bm_p = bmesh.new()
        p_rad = 0.002
        p_tangent = (pedicel_end - attach_pt).normalized()
        p_up = Vector((0, 0, 1))
        if abs(p_tangent.dot(p_up)) > 0.9:
            p_up = Vector((1, 0, 0))
        p_side = p_tangent.cross(p_up).normalized()
        p_norm = p_side.cross(p_tangent).normalized()

        p_rings = []
        for step in [0.0, 1.0]:
            p_curr = attach_pt + (pedicel_end - attach_pt) * step
            ring = []
            for j in range(6):
                a = j * (2.0 * math.pi / 6)
                v_pos = p_curr + (p_side * math.cos(a) + p_norm * math.sin(a)) * p_rad
                ring.append(bm_p.verts.new(v_pos))
            p_rings.append(ring)

        for j in range(6):
            j_next = (j + 1) % 6
            bm_p.faces.new((p_rings[0][j], p_rings[0][j_next], p_rings[1][j_next], p_rings[1][j]))

        p_mesh = bpy.data.meshes.new(f"{name}_Pedicel_{f_idx}_Mesh")
        bm_p.to_mesh(p_mesh)
        bm_p.free()

        p_obj = bpy.data.objects.new(f"{name}_Pedicel_{f_idx}", p_mesh)
        p_obj.data.materials.append(mat_stem)
        bpy.context.collection.objects.link(p_obj)
        p_obj.parent = stalk_root

        # Decide flower vs bud (topmost nodes are unopened buds)
        is_bud = (t > 0.88) or (random.random() < 0.18)

        if is_bud:
            bud_obj = bpy.data.objects.new("Bud", bud_mesh)
            bud_obj.data.materials.append(mat_stem)
            bpy.context.collection.objects.link(bud_obj)
            bud_obj.parent = stalk_root
            bud_obj.location = pedicel_end
            
            rot_quat = pedicel_dir.to_track_quat('Z', 'Y')
            bud_obj.rotation_euler = rot_quat.to_euler()
            sc = random.uniform(0.65, 0.9)
            bud_obj.scale = (sc, sc, sc)
        else:
            flower_inst = spawn_flower_instance(petal_mesh, stamen_mesh, center_mesh, calyx_mesh, 
                                                mat_petal, mat_stamen, mat_stem)
            flower_inst.parent = stalk_root
            flower_inst.location = pedicel_end
            
            flower_dir = (pedicel_dir + Vector((0, 0, 0.25))).normalized()
            rot_quat = flower_dir.to_track_quat('Z', 'Y')
            flower_inst.rotation_euler = rot_quat.to_euler()
            flower_inst.rotation_euler.rotate(Euler((random.uniform(-0.15, 0.15), random.uniform(-0.15, 0.15), random.uniform(0, 3.14))))
            
            f_sc = random.uniform(0.8, 1.1)
            flower_inst.scale = (f_sc, f_sc, f_sc)

    return stalk_root

def build_herbaceous_plant():
    """Main entry point to assemble the complete flowering plant model."""
    clear_scene()

    mat_leaf, mat_stem, mat_petal, mat_stamen = create_materials()
    shared_flower_meshes = create_shared_flower_meshes()

    # Root container object
    plant_root = bpy.data.objects.new("Flowering_Herbaceous_Plant", None)
    bpy.context.collection.objects.link(plant_root)

    # 1. Broad Foliage Bush (Layered Rosette)
    num_leaves = 18
    for i in range(num_leaves):
        layer = i / num_leaves
        angle = i * (math.pi * 2 / 7.2) + random.uniform(-0.18, 0.18)

        if layer < 0.6:  # Outer mature broad leaves
            length = random.uniform(0.55, 0.72)
            max_width = random.uniform(0.20, 0.27)
            arch = random.uniform(0.16, 0.24)
            tilt = math.radians(random.uniform(48, 68))
            z_offset = random.uniform(0.0, 0.025)
            dist_from_center = random.uniform(0.02, 0.045)
        else:  # Inner younger leaves
            length = random.uniform(0.32, 0.50)
            max_width = random.uniform(0.12, 0.18)
            arch = random.uniform(0.09, 0.15)
            tilt = math.radians(random.uniform(22, 45))
            z_offset = random.uniform(0.025, 0.06)
            dist_from_center = random.uniform(0.008, 0.02)

        leaf_obj = create_leaf_mesh(
            name=f"Leaf_{i}",
            length=length,
            max_width=max_width,
            arch=arch,
            fold=random.uniform(0.04, 0.07),
            wave=random.uniform(0.008, 0.016),
            mat=mat_leaf
        )
        bpy.context.collection.objects.link(leaf_obj)
        leaf_obj.parent = plant_root

        x_pos = math.cos(angle) * dist_from_center
        y_pos = math.sin(angle) * dist_from_center
        leaf_obj.location = Vector((x_pos, y_pos, z_offset))

        rot = Euler((tilt, 0, angle - math.pi / 2), 'ZYX')
        leaf_obj.rotation_euler = rot

    # 2. Flowering Stalks rising high above the broad leaves
    num_stalks = 6
    for s in range(num_stalks):
        s_angle = s * (math.pi * 2 / num_stalks) + random.uniform(-0.25, 0.25)
        s_dist = random.uniform(0.01, 0.03)
        stalk_height = random.uniform(0.72, 0.92)

        stalk_obj = create_flowering_stalk(
            name=f"FlowerStalk_{s}",
            height=stalk_height,
            shared_meshes=shared_flower_meshes,
            mat_stem=mat_stem,
            mat_petal=mat_petal,
            mat_stamen=mat_stamen
        )
        stalk_obj.parent = plant_root
        stalk_obj.location = Vector((math.cos(s_angle) * s_dist, math.sin(s_angle) * s_dist, random.uniform(0.01, 0.03)))
        stalk_obj.rotation_euler = Euler((random.uniform(-0.08, 0.08), random.uniform(-0.08, 0.08), s_angle))

    # 3. Base Crown / Root Hub Mesh
    bm_crown = bmesh.new()
    bmesh.ops.create_cone(bm_crown, cap_ends=True, radius1=0.035, radius2=0.012, depth=0.06)
    crown_mesh = bpy.data.meshes.new("Plant_Crown_Mesh")
    bm_crown.to_mesh(crown_mesh)
    bm_crown.free()

    crown_obj = bpy.data.objects.new("Plant_Crown", crown_mesh)
    crown_obj.data.materials.append(mat_stem)
    crown_obj.location = Vector((0, 0, 0.02))
    bpy.context.collection.objects.link(crown_obj)
    crown_obj.parent = plant_root

    # Ensure all objects are refreshed
    bpy.context.view_layer.update()

# Run script to generate 3D plant model
build_herbaceous_plant()
