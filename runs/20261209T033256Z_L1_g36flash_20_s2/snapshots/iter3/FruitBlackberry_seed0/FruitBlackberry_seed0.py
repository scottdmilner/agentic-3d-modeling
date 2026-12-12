import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Quaternion

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def get_profile_radius(u):
    """Returns profile radius at normalized height u in [0, 1]."""
    # Smooth organic egg/oval profile, tapered top and rounded base
    base_shape = math.sin(math.pi * (0.08 + 0.84 * u))
    return 0.88 * base_shape * (0.85 + 0.3 * u - 0.15 * u * u)

def build_blackberry():
    clear_scene()
    random.seed(42)

    main_bm = bmesh.new()

    # --- Berry Parameters ---
    N_DRUPELETS = 175
    BERRY_HEIGHT = 2.4
    GOLDEN_ANGLE = math.pi * (3.0 - math.sqrt(5.0))

    # --- 1. Generate Drupelets and Micro-Hairs ---
    for i in range(N_DRUPELETS):
        u = (i + 0.5) / N_DRUPELETS
        z_pos = (u - 0.5) * BERRY_HEIGHT
        
        r_pos = get_profile_radius(u)
        theta = i * GOLDEN_ANGLE

        pos = Vector((r_pos * math.cos(theta), r_pos * math.sin(theta), z_pos))

        # Approximate surface normal using finite difference
        du = 0.001
        u1 = max(0.0, u - du)
        u2 = min(1.0, u + du)
        dr_du = (get_profile_radius(u2) - get_profile_radius(u1)) / (u2 - u1)

        nx = BERRY_HEIGHT * math.cos(theta)
        ny = BERRY_HEIGHT * math.sin(theta)
        nz = -dr_du
        normal = Vector((nx, ny, nz)).normalized()

        # Scale factor (drupelets smaller near base/top)
        scale = (math.sin(u * math.pi) ** 0.35) * 0.4 + 0.65
        scale *= random.uniform(0.94, 1.06)

        # Create drupelet icosphere directly in main_bm
        ret = bmesh.ops.create_icosphere(main_bm, subdivisions=2, radius=0.175 * scale)
        drupelet_verts = ret['verts']

        # Construct rotation matrix aligning local +Z with normal + random tilt
        rot_quat = Vector((0, 0, 1)).rotation_difference(normal)
        rand_axis = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))).normalized()
        rand_rot = Quaternion(rand_axis, random.uniform(-0.12, 0.12))
        transform_mat = Matrix.Translation(pos) @ (rand_rot @ rot_quat).to_matrix().to_4x4()

        # Apply drupelet deformation and world transformation
        for v in drupelet_verts:
            co = v.co.copy()
            # Stretch Z slightly
            co.z *= 1.15
            # Flatten base (-Z)
            if co.z < -0.04 * scale:
                co.z *= 0.65
            # Dimple top (+Z)
            if co.z > 0.06 * scale:
                r_xy = math.hypot(co.x, co.y)
                co.z -= 0.03 * scale * (1.0 - min(1.0, r_xy / (0.12 * scale)))

            v.co = transform_mat @ co

        # Micro-hairs / pistil remnants protruding from drupelet center (50% probability, short & thin)
        if random.random() < 0.50:
            hair_base = pos + normal * (0.16 * scale)
            bend = Vector((random.uniform(-0.25, 0.25), random.uniform(-0.25, 0.25), random.uniform(-0.1, 0.25)))
            hair_dir = (normal + bend).normalized()
            length = random.uniform(0.04, 0.075)

            p0 = hair_base
            p1 = hair_base + hair_dir * (length * 0.5) + Vector((random.uniform(-0.004, 0.004), random.uniform(-0.004, 0.004), random.uniform(-0.004, 0.004)))
            p2 = hair_base + hair_dir * length + Vector((random.uniform(-0.006, 0.006), random.uniform(-0.006, 0.006), random.uniform(-0.006, 0.006)))

            rings = []
            points_radii = [(p0, 0.0025), (p1, 0.0015), (p2, 0.0005)]
            for pt, r_hair in points_radii:
                ring_v = []
                up_v = Vector((0, 0, 1)) if abs(hair_dir.z) < 0.9 else Vector((1, 0, 0))
                side1 = hair_dir.cross(up_v).normalized()
                side2 = hair_dir.cross(side1).normalized()
                for k in range(4):
                    ang = k * math.pi * 0.5
                    v_pos = pt + (side1 * math.cos(ang) + side2 * math.sin(ang)) * r_hair
                    ring_v.append(main_bm.verts.new(v_pos))
                rings.append(ring_v)

            for r_idx in range(len(rings) - 1):
                r1 = rings[r_idx]
                r2 = rings[r_idx + 1]
                for k in range(4):
                    k_next = (k + 1) % 4
                    main_bm.faces.new([r1[k], r1[k_next], r2[k_next], r2[k]])

    # --- 2. Generate Calyx Sepals ---
    top_z = BERRY_HEIGHT * 0.5 - 0.08
    N_SEPALS = 5

    for s in range(N_SEPALS):
        angle = s * (2.0 * math.pi / N_SEPALS) + random.uniform(-0.05, 0.05)
        rad_dir = Vector((math.cos(angle), math.sin(angle), 0))
        tan_dir = Vector((-math.sin(angle), math.cos(angle), 0))

        rows = 6
        cols = 3
        grid = []

        for r in range(rows):
            v_frac = r / (rows - 1)
            width = math.sin(v_frac * math.pi) * 0.14 + (1.0 - v_frac) * 0.04
            if r == rows - 1:
                width = 0.005

            dist = 0.04 + v_frac * 0.55
            z_offset = top_z + math.sin(v_frac * math.pi * 0.8) * 0.08 - (v_frac ** 1.8) * 0.35

            row_verts = []
            center_pos = rad_dir * dist + Vector((0, 0, z_offset))

            for c in range(cols):
                c_frac = (c / (cols - 1)) - 0.5
                pos = center_pos + tan_dir * (c_frac * width)
                if c == 1:
                    pos.z += 0.012 * (1.0 - v_frac)
                v_elem = main_bm.verts.new(pos)
                row_verts.append(v_elem)
            grid.append(row_verts)

        for r in range(rows - 1):
            for c in range(cols - 1):
                main_bm.faces.new([
                    grid[r][c], grid[r][c+1],
                    grid[r+1][c+1], grid[r+1][c]
                ])

    # --- 3. Generate Curved Stem ---
    stem_segments = 14
    stem_sides = 10
    stem_len = 0.85

    prev_ring = None
    for i in range(stem_segments + 1):
        t = i / stem_segments
        sz = top_z + t * stem_len
        sx = math.sin(t * 1.5) * 0.12
        sy = (1.0 - math.cos(t * 1.5)) * 0.08
        s_center = Vector((sx, sy, sz))

        s_rad = 0.065 * (1.0 - t * 0.25)
        if t < 0.2:
            s_rad += (0.2 - t) * 0.25

        tangent = Vector((
            0.12 * 1.5 * math.cos(t * 1.5),
            0.08 * 1.5 * math.sin(t * 1.5),
            stem_len
        )).normalized()

        up_v = Vector((1, 0, 0)) if abs(tangent.x) < 0.9 else Vector((0, 1, 0))
        side1 = tangent.cross(up_v).normalized()
        side2 = tangent.cross(side1).normalized()

        ring = []
        for r_idx in range(stem_sides):
            ang = r_idx * (2.0 * math.pi / stem_sides)
            r_var = s_rad * (1.0 + random.uniform(-0.04, 0.04))
            v_off = (side1 * math.cos(ang) + side2 * math.sin(ang)) * r_var
            v_elem = main_bm.verts.new(s_center + v_off)
            ring.append(v_elem)

        if prev_ring:
            for r_idx in range(stem_sides):
                r_next = (r_idx + 1) % stem_sides
                main_bm.faces.new([
                    prev_ring[r_idx], prev_ring[r_next],
                    ring[r_next], ring[r_idx]
                ])

        prev_ring = ring

    main_bm.faces.new(list(reversed(prev_ring)))

    # Set all faces smooth
    for f in main_bm.faces:
        f.smooth = True

    # --- 4. Finalize Mesh and Object ---
    mesh = bpy.data.meshes.new("Blackberry_Mesh")
    main_bm.to_mesh(mesh)
    main_bm.free()

    obj = bpy.data.objects.new("Blackberry", mesh)
    bpy.context.collection.objects.link(obj)

    # Set smooth shading on polygons
    for p in mesh.polygons:
        p.use_smooth = True

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
    obj.location = (0, 0, 0)

build_blackberry()