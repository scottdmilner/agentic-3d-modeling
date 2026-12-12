import bpy
import math

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

def eval_bezier(p0, p1, p2, p3, num_samples):
    pts = []
    for i in range(num_samples):
        t = i / (num_samples - 1)
        x = (1-t)**3 * p0[0] + 3*(1-t)**2 * t * p1[0] + 3*(1-t) * t**2 * p2[0] + t**3 * p3[0]
        z = (1-t)**3 * p0[1] + 3*(1-t)**2 * t * p1[1] + 3*(1-t) * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, z))
    return pts

def build_profile():
    segments = [
        # Segment 0: Base center to base outer edge (flat bottom)
        ((0.00, 0.00), (0.40, 0.00), (0.70, 0.00), (0.85, 0.02), 8),
        # Segment 1: Base outer edge curve to lower wall
        ((0.85, 0.02), (0.95, 0.04), (1.10, 0.15), (1.45, 0.45), 8),
        # Segment 2: Lower wall to upper wall curve
        ((1.45, 0.45), (1.85, 0.80), (2.30, 1.35), (2.70, 1.95), 12),
        # Segment 3: Upper wall to outer rim flare
        ((2.70, 1.95), (2.85, 2.18), (2.95, 2.30), (2.90, 2.42), 8),
        # Segment 4: Outer rim curve to Rim Crest (Material boundary)
        ((2.90, 2.42), (2.86, 2.47), (2.78, 2.49), (2.70, 2.46), 6),
        # Segment 5: Rim Crest to Inner Rim / Upper interior
        ((2.70, 2.46), (2.60, 2.42), (2.52, 2.30), (2.48, 2.10), 6),
        # Segment 6: Upper interior to middle interior cavity
        ((2.48, 2.10), (2.35, 1.60), (1.95, 1.05), (1.45, 0.60), 12),
        # Segment 7: Middle interior to inner floor center
        ((1.45, 0.60), (1.05, 0.32), (0.65, 0.22), (0.00, 0.20), 10),
    ]

    profile_pts = []
    crest_index = 0

    for seg_idx, (p0, p1, p2, p3, samples) in enumerate(segments):
        pts = eval_bezier(p0, p1, p2, p3, samples)
        if seg_idx == 0:
            profile_pts.extend(pts)
        else:
            profile_pts.extend(pts[1:])
        
        if seg_idx == 4:
            crest_index = len(profile_pts) - 1

    return profile_pts, crest_index

def create_material(name, color, roughness, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat

def create_serving_bowl():
    clear_scene()
    
    profile_pts, crest_index = build_profile()
    num_pts = len(profile_pts)
    radial_steps = 64

    verts = []
    faces = []
    face_mat_indices = []

    # 1. Generate Vertices
    # Bottom center vertex
    verts.append((0.0, 0.0, profile_pts[0][1]))

    # Middle profile rings
    for i in range(1, num_pts - 1):
        x, z = profile_pts[i]
        for j in range(radial_steps):
            angle = 2.0 * math.pi * j / radial_steps
            verts.append((x * math.cos(angle), x * math.sin(angle), z))

    # Top interior center vertex
    verts.append((0.0, 0.0, profile_pts[-1][1]))

    # 2. Generate Faces
    # Bottom center fan (Exterior)
    for j in range(radial_steps):
        j_next = (j + 1) % radial_steps
        faces.append((0, 1 + j_next, 1 + j))
        face_mat_indices.append(0)

    # Wall quads
    for i in range(1, num_pts - 2):
        r_curr = 1 + (i - 1) * radial_steps
        r_next = 1 + i * radial_steps
        mat_idx = 0 if i < crest_index else 1

        for j in range(radial_steps):
            j_next = (j + 1) % radial_steps
            v_curr_j = r_curr + j
            v_curr_jn = r_curr + j_next
            v_next_jn = r_next + j_next
            v_next_j = r_next + j
            faces.append((v_curr_j, v_curr_jn, v_next_jn, v_next_j))
            face_mat_indices.append(mat_idx)

    # Top interior center fan (Interior)
    v_top_center = len(verts) - 1
    r_last = 1 + (num_pts - 3) * radial_steps
    for j in range(radial_steps):
        j_next = (j + 1) % radial_steps
        faces.append((v_top_center, r_last + j, r_last + j_next))
        face_mat_indices.append(1)

    # 3. Create Mesh and Object
    mesh = bpy.data.meshes.new("DeepServingBowlMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    for poly, mat_idx in zip(mesh.polygons, face_mat_indices):
        poly.material_index = mat_idx
        poly.use_smooth = True

    obj = bpy.data.objects.new("DeepServingBowl", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # 4. Materials setup
    # Dark outer wall (Satin dark charcoal black)
    mat_outer = create_material("Dark_Outer_Wall", (0.04, 0.04, 0.05, 1.0), roughness=0.35)
    # Contrasting deep blue-gray interior (Glossy glazed finish)
    mat_inner = create_material("Deep_Blue_Gray_Interior", (0.05, 0.12, 0.20, 1.0), roughness=0.15)

    obj.data.materials.append(mat_outer)
    obj.data.materials.append(mat_inner)

    # 5. Subdivision Surface Modifier for high smooth quality
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

create_serving_bowl()