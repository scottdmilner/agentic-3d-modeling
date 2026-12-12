import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Quaternion

def create_drupelet_material():
    mat = bpy.data.materials.new(name="Drupelet_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.008, 0.002, 0.012, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.05
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.18
        elif "Subsurface" in bsdf.inputs:
            bsdf.inputs["Subsurface"].default_value = 0.18
        if "Subsurface Color" in bsdf.inputs:
            bsdf.inputs["Subsurface Color"].default_value = (0.15, 0.005, 0.03, 1.0)
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.5
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.75
    return mat

def create_stem_material():
    mat = bpy.data.materials.new(name="Stem_Material")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.08, 0.15, 0.04, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.45
    return mat

def create_hair_material():
    mat = bpy.data.materials.new(name="Hair_Material")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.22, 0.14, 0.08, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.35
    return mat

def add_hair_to_bmesh(bm_target, origin, outward_dir, length=0.06, mat_idx=2):
    """Constructs a tiny, realistic pistil remnant hair embedded into the target mesh."""
    bm_h = bmesh.new()
    steps = 4
    radius_start = 0.0018
    
    side = outward_dir.cross(Vector((0, 0, 1)))
    if side.length < 0.01:
        side = Vector((1, 0, 0))
    side.normalize()
    up = outward_dir.cross(side).normalized()
    
    curl_angle = random.uniform(0, 2 * math.pi)
    curl_vec = (side * math.cos(curl_angle) + up * math.sin(curl_angle)) * 0.45
    
    pts = []
    curr_p = origin.copy()
    curr_dir = outward_dir.normalized()
    
    step_len = length / steps
    for s in range(steps + 1):
        pts.append(curr_p.copy())
        t = s / steps
        bend_dir = (curr_dir + curl_vec * (t ** 1.2)).normalized()
        curr_p += bend_dir * step_len
    
    rings = []
    segments = 4
    for idx, p in enumerate(pts):
        t = idx / steps
        r = max(0.0004, radius_start * (1.0 - 0.75 * t))
        
        ring = []
        for sg in range(segments):
            ang = sg * (2 * math.pi / segments)
            offset = side * (math.cos(ang) * r) + up * (math.sin(ang) * r)
            ring.append(bm_h.verts.new(p + offset))
        rings.append(ring)

    for s in range(steps):
        for sg in range(segments):
            sg_next = (sg + 1) % segments
            v1 = rings[s][sg]
            v2 = rings[s][sg_next]
            v3 = rings[s+1][sg_next]
            v4 = rings[s+1][sg]
            bm_h.faces.new([v1, v2, v3, v4])

    for f in bm_h.faces:
        f.material_index = mat_idx
        f.smooth = True

    temp_m = bpy.data.meshes.new("temp_hair")
    bm_h.to_mesh(temp_m)
    bm_target.from_mesh(temp_m)
    bpy.data.meshes.remove(temp_m)
    bm_h.free()

def build_blackberry():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    mat_drupelet = create_drupelet_material()
    mat_stem = create_stem_material()
    mat_hair = create_hair_material()

    main_mesh = bpy.data.meshes.new("Blackberry_Geometry")
    main_object = bpy.data.objects.new("Blackberry", main_mesh)
    bpy.context.collection.objects.link(main_object)

    main_object.data.materials.append(mat_drupelet) # index 0
    main_object.data.materials.append(mat_stem)     # index 1
    main_object.data.materials.append(mat_hair)     # index 2

    bm_main = bmesh.new()

    random.seed(101)

    N = 135
    z_bottom = -1.2
    z_top = 0.8
    total_height = z_top - z_bottom

    drupelet_centers = []

    # -------------------------------------------------------------
    # 1. DRUPELETS (FIBONACCI SPIRAL ENVELOPE)
    # -------------------------------------------------------------
    for i in range(N):
        t = i / (N - 1)
        z = z_bottom + t * total_height
        
        if t < 0.35:
            r = 0.85 * math.sin((t / 0.35) * (math.pi / 2)) ** 0.75
        else:
            rel = (t - 0.35) / 0.65
            r = 0.85 * math.cos(rel * (math.pi * 0.44))
        
        r = max(0.12, r)

        golden_angle = 2.3999632297286533
        angle = i * golden_angle
        
        x = r * math.cos(angle)
        y = r * math.sin(angle)
        pos = Vector((x, y, z))

        delta_t = 0.005
        t2 = min(1.0, t + delta_t)
        if t2 < 0.35:
            r2 = 0.85 * math.sin((t2 / 0.35) * (math.pi / 2)) ** 0.75
        else:
            rel2 = (t2 - 0.35) / 0.65
            r2 = 0.85 * math.cos(rel2 * (math.pi * 0.44))
        drdz = (r2 - r) / (delta_t * total_height)

        radial = Vector((x, y, 0.0)).normalized() if (x*x + y*y) > 1e-4 else Vector((1, 0, 0))
        normal = (radial - Vector((0, 0, drdz))).normalized()

        drupelet_centers.append((pos, normal, r))

        bm_d = bmesh.new()
        bmesh.ops.create_uvsphere(
            bm_d,
            u_segments=12,
            v_segments=8,
            radius=1.0
        )

        r_scale = 0.17 + 0.03 * (1.0 - abs(t - 0.35))
        scale_x = r_scale * random.uniform(0.95, 1.05)
        scale_y = r_scale * random.uniform(0.95, 1.05)
        scale_z = r_scale * random.uniform(1.10, 1.20)

        for v in bm_d.verts:
            vx, vy, vz = v.co.x, v.co.y, v.co.z
            if vz > 0.4:
                d_factor = (vz - 0.4) / 0.6
                vz -= 0.15 * (d_factor ** 2)
            v.co = Vector((vx * scale_x, vy * scale_y, vz * scale_z))

        for f in bm_d.faces:
            f.material_index = 0
            f.smooth = True

        rot_align = Vector((0, 0, 1)).rotation_difference(normal)
        spin = Quaternion(normal, random.uniform(0, 2 * math.pi))
        total_rot = spin @ rot_align

        transform = Matrix.Translation(pos) @ total_rot.to_matrix().to_4x4()
        bm_d.transform(transform)

        # Hair origin anchored INSIDE the drupelet to prevent floating
        if random.random() < 0.70:
            hair_origin = pos + normal * (scale_z * 0.5)
            add_hair_to_bmesh(bm_main, hair_origin, normal, length=random.uniform(0.04, 0.08), mat_idx=2)

        bm_d.to_mesh(main_mesh)
        bm_main.from_mesh(main_mesh)
        bm_d.free()

    # -------------------------------------------------------------
    # 2. INTER-DRUPELET FINE HAIRS
    # -------------------------------------------------------------
    for i in range(len(drupelet_centers) - 1):
        if random.random() < 0.45:
            p1, n1, _ = drupelet_centers[i]
            p2, n2, _ = drupelet_centers[i+1]
            mid_p = (p1 + p2) * 0.5
            mid_n = (n1 + n2).normalized()
            hair_origin = mid_p - mid_n * 0.03
            add_hair_to_bmesh(bm_main, hair_origin, mid_n, length=random.uniform(0.03, 0.06), mat_idx=2)

    # -------------------------------------------------------------
    # 3. RECEPTACLE CORE & CALYX (SEPALS)
    # -------------------------------------------------------------
    bm_core = bmesh.new()
    bmesh.ops.create_cone(
        bm_core,
        cap_ends=True,
        cap_tris=False,
        segments=16,
        radius1=0.42,
        radius2=0.14,
        depth=0.55,
        matrix=Matrix.Translation((0, 0, z_top - 0.1))
    )
    for f in bm_core.faces:
        f.material_index = 1
        f.smooth = True
    bm_core.to_mesh(main_mesh)
    bm_main.from_mesh(main_mesh)
    bm_core.free()

    # Calyx sepals (star shape wrapping over top fruit)
    num_sepals = 5
    sepal_base_z = z_top - 0.1
    for s in range(num_sepals):
        sepal_angle = s * (2 * math.pi / num_sepals) + random.uniform(-0.05, 0.05)
        bm_sep = bmesh.new()
        
        rows = 7
        cols = 3
        grid_verts = []
        sepal_len = random.uniform(0.48, 0.58)
        
        for r_i in range(rows):
            row_t = r_i / (rows - 1)
            rad = row_t * sepal_len
            z_offset = sepal_base_z - (row_t ** 1.3) * 0.28
            
            w = 0.16 * math.sin(row_t * math.pi)
            if r_i == 0:
                w = 0.04
            
            row_nodes = []
            for c_i in range(cols):
                c_t = (c_i / (cols - 1)) - 0.5
                tangent_angle = sepal_angle + c_t * (w / (rad + 0.05))
                x_s = rad * math.cos(tangent_angle)
                y_s = rad * math.sin(tangent_angle)
                arch = (0.25 - c_t**2) * 0.05
                
                vert = bm_sep.verts.new((x_s, y_s, z_offset + arch))
                row_nodes.append(vert)
            grid_verts.append(row_nodes)

        for r_i in range(rows - 1):
            for c_i in range(cols - 1):
                v1 = grid_verts[r_i][c_i]
                v2 = grid_verts[r_i][c_i+1]
                v3 = grid_verts[r_i+1][c_i+1]
                v4 = grid_verts[r_i+1][c_i]
                bm_sep.faces.new([v1, v2, v3, v4])

        for f in bm_sep.faces:
            f.material_index = 1
            f.smooth = True

        bm_sep.to_mesh(main_mesh)
        bm_main.from_mesh(main_mesh)
        bm_sep.free()

    # -------------------------------------------------------------
    # 4. PALE GREEN STEM (PEDICEL WITH FLARED BASE)
    # -------------------------------------------------------------
    bm_stem = bmesh.new()
    stem_steps = 16
    stem_height = 1.3
    stem_start_z = z_top - 0.15
    
    stem_rings = []
    dir_x = random.uniform(-0.15, 0.15)
    dir_y = random.uniform(-0.15, 0.15)
    
    for st in range(stem_steps):
        st_t = st / (stem_steps - 1)
        curr_z = stem_start_z + st_t * stem_height
        curr_x = (st_t ** 1.3) * dir_x
        curr_y = (st_t ** 1.3) * dir_y
        center = Vector((curr_x, curr_y, curr_z))
        
        # Flared junction at base to connect smoothly to receptacle core
        if st_t < 0.15:
            rad = 0.15 - st_t * 0.4
        else:
            rad = 0.075 * (1.0 - 0.2 * (st_t - 0.15) + 0.1 * ((st_t - 0.15) ** 3))
        
        ring_verts = []
        seg_count = 10
        for sg in range(seg_count):
            ang = sg * (2 * math.pi / seg_count)
            bump = 1.0 + 0.02 * math.sin(sg * 3) + random.uniform(-0.01, 0.01)
            vx = center.x + math.cos(ang) * rad * bump
            vy = center.y + math.sin(ang) * rad * bump
            vz = center.z
            ring_verts.append(bm_stem.verts.new((vx, vy, vz)))
        stem_rings.append(ring_verts)

    for st in range(stem_steps - 1):
        for sg in range(seg_count):
            sg_next = (sg + 1) % seg_count
            v1 = stem_rings[st][sg]
            v2 = stem_rings[st][sg_next]
            v3 = stem_rings[st+1][sg_next]
            v4 = stem_rings[st+1][sg]
            bm_stem.faces.new([v1, v2, v3, v4])

    top_ring = stem_rings[-1]
    bm_stem.faces.new(top_ring)

    for f in bm_stem.faces:
        f.material_index = 1
        f.smooth = True

    bm_stem.to_mesh(main_mesh)
    bm_main.from_mesh(main_mesh)
    bm_stem.free()

    # Finalize main mesh
    bm_main.to_mesh(main_mesh)
    bm_main.free()

    # Subdivision surface modifier for smooth, realistic organic surfaces
    subd = main_object.modifiers.new(name="Subdivision", type='SUBSURF')
    subd.levels = 1
    subd.render_levels = 2

build_blackberry()
