import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Quaternion

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def create_materials():
    # 1. Drupelet Material (glossy, deep dark purple-black with subsurface sheen)
    mat_drupelet = bpy.data.materials.new(name="Blackberry_Drupelet")
    mat_drupelet.use_nodes = True
    nodes = mat_drupelet.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.008, 0.002, 0.012, 1.0)
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = 0.07
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.3
        elif "Subsurface" in bsdf.inputs:
            bsdf.inputs["Subsurface"].default_value = 0.3
        if "Subsurface Color" in bsdf.inputs:
            bsdf.inputs["Subsurface Color"].default_value = (0.25, 0.01, 0.05, 1.0)
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.8
        if "Coat Roughness" in bsdf.inputs:
            bsdf.inputs["Coat Roughness"].default_value = 0.03
        if "IOR" in bsdf.inputs:
            bsdf.inputs["IOR"].default_value = 1.48

    # 2. Stem & Sepal Material (pale organic green)
    mat_stem = bpy.data.materials.new(name="Blackberry_Stem")
    mat_stem.use_nodes = True
    nodes_s = mat_stem.node_tree.nodes
    bsdf_s = nodes_s.get("Principled BSDF")
    if bsdf_s:
        bsdf_s.inputs["Base Color"].default_value = (0.12, 0.22, 0.06, 1.0)
        if "Roughness" in bsdf_s.inputs:
            bsdf_s.inputs["Roughness"].default_value = 0.45

    # 3. Style / Hair Material (fine reddish-brown dried carpel hair)
    mat_hair = bpy.data.materials.new(name="Blackberry_Hair")
    mat_hair.use_nodes = True
    nodes_h = mat_hair.node_tree.nodes
    bsdf_h = nodes_h.get("Principled BSDF")
    if bsdf_h:
        bsdf_h.inputs["Base Color"].default_value = (0.22, 0.10, 0.06, 1.0)
        if "Roughness" in bsdf_h.inputs:
            bsdf_h.inputs["Roughness"].default_value = 0.65

    return mat_drupelet, mat_stem, mat_hair

def build_blackberry():
    clear_scene()
    random.seed(42)

    mat_drupelet, mat_stem, mat_hair = create_materials()

    main_bm = bmesh.new()

    # Material index map
    MAT_DRUPELET = 0
    MAT_STEM = 1
    MAT_HAIR = 2

    # --- Parameters for Berry Core Shape ---
    N_DRUPELETS = 155
    BERRY_HEIGHT = 2.3
    R_MAX = 0.85

    def get_profile_radius(u):
        """Returns normalized radius at normalized height u in [0, 1]."""
        if u < 0.0 or u > 1.0:
            return 0.0
        # Smooth organic egg/oval profile, slightly wider near upper-mid section
        shape = math.sin(math.pi * (u ** 0.75)) ** 0.5 * (0.82 + 0.38 * u - 0.25 * u * u)
        return shape * R_MAX

    # --- 1. Generate Base Drupelet Geometry Mesh ---
    def create_single_drupelet_mesh():
        d_bm = bmesh.new()
        bmesh.ops.create_icosphere(d_bm, subdivisions=2, radius=0.175)
        
        # Deform template sphere into a realistic drupelet shape (slight teardrop with top dimple)
        for v in d_bm.verts:
            z = v.co.z
            # Slight Z elongation
            v.co.z *= 1.15
            # Dimple at tip (+Z)
            if z > 0.08:
                factor = (z - 0.08) / 0.1
                v.co.z -= factor * 0.04
                v.co.x *= (1.0 - factor * 0.15)
                v.co.y *= (1.0 - factor * 0.15)
            # Flatten base (-Z)
            if z < -0.05:
                v.co.z *= 0.85
                
        return d_bm

    proto_drupelet_bm = create_single_drupelet_mesh()

    # Golden Angle for phyllotaxis distribution
    GOLDEN_ANGLE = math.pi * (3.0 - math.sqrt(5.0))

    # --- 2. Place Drupelets & Fine Hairs ---
    for i in range(N_DRUPELETS):
        u = (i + 0.5) / N_DRUPELETS
        z_pos = (u - 0.5) * BERRY_HEIGHT
        
        r_pos = get_profile_radius(u)
        theta = i * GOLDEN_ANGLE

        x_pos = r_pos * math.cos(theta)
        y_pos = r_pos * math.sin(theta)

        # Estimate surface normal
        du = 0.001
        u2 = min(1.0, u + du)
        r2 = get_profile_radius(u2)
        dz = du * BERRY_HEIGHT
        dr = r2 - r_pos
        
        # Tangent vector along surface in upward radial direction
        nr = 1.0
        nz = -dr / (dz + 1e-6)
        n_len = math.sqrt(nr * nr + nz * nz)
        
        nx = (nr / n_len) * math.cos(theta)
        ny = (nr / n_len) * math.sin(theta)
        nz = nz / n_len

        normal = Vector((nx, ny, nz)).normalized()
        pos = Vector((x_pos, y_pos, z_pos))

        # Scale variation (smaller at ends, larger in middle)
        size_factor = (math.sin(u * math.pi) ** 0.4) * 0.45 + 0.65
        scale_val = size_factor * random.uniform(0.93, 1.07)
        scale_matrix = Matrix.Scale(scale_val, 4)

        # Rotation matrix to align drupelet +Z axis with surface normal
        rot_quat = Vector((0, 0, 1)).rotation_difference(normal)
        # Random slight tilt and twist
        tilt_axis = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))).normalized()
        tilt_angle = random.uniform(-0.15, 0.15)
        rot_quat = Quaternion(tilt_axis, tilt_angle) @ rot_quat
        
        rot_matrix = rot_quat.to_matrix().to_4x4()
        trans_matrix = Matrix.Translation(pos)

        transform_mat = trans_matrix @ rot_matrix @ scale_matrix

        # Copy prototype drupelet into main bmesh
        temp_bm = proto_drupelet_bm.copy()
        temp_bm.transform(transform_mat)
        
        for f in temp_bm.faces:
            f.material_index = MAT_DRUPELET
            f.smooth = True
            
        temp_bm.to_mesh(bpy.data.meshes.new("temp"))
        main_bm.from_mesh(bpy.data.meshes.new("temp"))
        temp_bm.free()

        # Add fine hair-like style protruding from drupelet tip (75% probability)
        if random.random() < 0.75:
            tip_pos = pos + normal * (0.175 * scale_val * 1.05)
            
            # Hair direction: generally outward with random curve
            hair_dir = (normal + Vector((
                random.uniform(-0.4, 0.4),
                random.uniform(-0.4, 0.4),
                random.uniform(-0.3, 0.3)
            ))).normalized()

            hair_len = random.uniform(0.14, 0.26)
            mid_pos = tip_pos + hair_dir * (hair_len * 0.5) + Vector((random.uniform(-0.03, 0.03), random.uniform(-0.03, 0.03), random.uniform(-0.03, 0.03)))
            end_pos = tip_pos + hair_dir * hair_len + Vector((random.uniform(-0.05, 0.05), random.uniform(-0.05, 0.05), random.uniform(-0.05, 0.05)))

            # Build thin ribbon/tube hair
            h_pts = [tip_pos, mid_pos, end_pos]
            h_rads = [0.006, 0.004, 0.0015]

            hair_bm = bmesh.new()
            prev_verts = None

            for k, h_p in enumerate(h_pts):
                rad = h_rads[k]
                # Cross section ring (4 sides for efficiency)
                ring_verts = []
                for r_idx in range(4):
                    ang = r_idx * math.pi * 0.5
                    # Ring plane perpendicular to hair direction
                    up_v = Vector((0, 0, 1)) if abs(hair_dir.z) < 0.9 else Vector((1, 0, 0))
                    side1 = hair_dir.cross(up_v).normalized()
                    side2 = hair_dir.cross(side1).normalized()
                    
                    v_offset = (side1 * math.cos(ang) + side2 * math.sin(ang)) * rad
                    v_elem = hair_bm.verts.new(h_p + v_offset)
                    ring_verts.append(v_elem)

                if prev_verts:
                    for r_idx in range(4):
                        r_next = (r_idx + 1) % 4
                        face = hair_bm.faces.new([
                            prev_verts[r_idx], prev_verts[r_next],
                            ring_verts[r_next], ring_verts[r_idx]
                        ])
                        face.material_index = MAT_HAIR
                        face.smooth = True

                prev_verts = ring_verts

            hair_bm.to_mesh(bpy.data.meshes.new("temp_h"))
            main_bm.from_mesh(bpy.data.meshes.new("temp_h"))
            hair_bm.free()

    proto_drupelet_bm.free()

    # --- 3. Generate Top Calyx (Sepals) & Stem ---
    top_z = BERRY_HEIGHT * 0.5 - 0.12

    # Calyx Sepals (5 pale green leaves fanning out over the top)
    N_SEPALS = 5
    for s in range(N_SEPALS):
        angle = s * (2.0 * math.pi / N_SEPALS) + 0.2
        sepal_bm = bmesh.new()

        # Grid verts for curved leaf blade
        rows, cols = 5, 3
        grid = []
        for r in range(rows):
            row_verts = []
            v_frac = r / (rows - 1)
            # Width tapers at tip
            w = (1.0 - v_frac * 0.85) * 0.12 if r > 0 else 0.05
            
            # Radial distance from stem center
            dist = 0.05 + v_frac * 0.55
            # Curve downward then slightly outward at tip
            z_drop = -math.sin(v_frac * math.pi * 0.7) * 0.25 + (v_frac ** 2) * 0.05
            
            radial_dir = Vector((math.cos(angle), math.sin(angle), 0))
            tangent_dir = Vector((-math.sin(angle), math.cos(angle), 0))

            base_pos = Vector((0, 0, top_z + 0.05)) + radial_dir * dist + Vector((0, 0, z_drop))

            for c in range(cols):
                c_frac = (c / (cols - 1)) - 0.5
                pos = base_pos + tangent_dir * (c_frac * w * 2.0)
                # Arch in middle of leaf cross section
                if c == 1:
                    pos.z += 0.015 * (1.0 - v_frac)
                v_elem = sepal_bm.verts.new(pos)
                row_verts.append(v_elem)
            grid.append(row_verts)

        for r in range(rows - 1):
            for c in range(cols - 1):
                f = sepal_bm.faces.new([
                    grid[r][c], grid[r][c+1],
                    grid[r+1][c+1], grid[r+1][c]
                ])
                f.material_index = MAT_STEM
                f.smooth = True

        sepal_bm.to_mesh(bpy.data.meshes.new("temp_s"))
        main_bm.from_mesh(bpy.data.meshes.new("temp_s"))
        sepal_bm.free()

    # Stem (Curved cylinder protruding from top center)
    stem_bm = bmesh.new()
    stem_segments = 12
    stem_ring_verts = 8
    stem_length = 0.75

    prev_ring = None
    for i in range(stem_segments + 1):
        t = i / stem_segments
        # Slight organic curve path
        sz = top_z + t * stem_length
        sx = math.sin(t * 1.2) * 0.08
        sy = (1.0 - math.cos(t * 1.2)) * 0.06
        s_center = Vector((sx, sy, sz))

        # Radius tapers slightly along stem length
        s_rad = 0.075 * (1.0 - t * 0.3)

        # Tangent for ring alignment
        s_tangent = Vector((0.08 * math.cos(t * 1.2), 0.06 * math.sin(t * 1.2), stem_length)).normalized()
        up_v = Vector((1, 0, 0))
        side1 = s_tangent.cross(up_v).normalized()
        side2 = s_tangent.cross(side1).normalized()

        ring = []
        for r_idx in range(stem_ring_verts):
            ang = r_idx * (2.0 * math.pi / stem_ring_verts)
            v_off = (side1 * math.cos(ang) + side2 * math.sin(ang)) * s_rad
            v_elem = stem_bm.verts.new(s_center + v_off)
            ring.append(v_elem)

        if prev_ring:
            for r_idx in range(stem_ring_verts):
                r_next = (r_idx + 1) % stem_ring_verts
                f = stem_bm.faces.new([
                    prev_ring[r_idx], prev_ring[r_next],
                    ring[r_next], ring[r_idx]
                ])
                f.material_index = MAT_STEM
                f.smooth = True

        prev_ring = ring

    # Cap top of stem
    cap_face = stem_bm.faces.new(list(reversed(prev_ring)))
    cap_face.material_index = MAT_STEM
    cap_face.smooth = True

    stem_bm.to_mesh(bpy.data.meshes.new("temp_st"))
    main_bm.from_mesh(bpy.data.meshes.new("temp_st"))
    stem_bm.free()

    # --- 4. Final Object Creation & Clean Up ---
    blackberry_mesh = bpy.data.meshes.new("Blackberry_Mesh")
    main_bm.to_mesh(blackberry_mesh)
    main_bm.free()

    blackberry_obj = bpy.data.objects.new("Blackberry", blackberry_mesh)
    bpy.context.collection.objects.link(blackberry_obj)

    # Assign materials to object slots
    blackberry_obj.data.materials.append(mat_drupelet)
    blackberry_obj.data.materials.append(mat_stem)
    blackberry_obj.data.materials.append(mat_hair)

    # Center object origin nicely
    bpy.context.view_layer.objects.active = blackberry_obj
    blackberry_obj.select_set(True)
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
    blackberry_obj.location = (0, 0, 0)

build_blackberry()