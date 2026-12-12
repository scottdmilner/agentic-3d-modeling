import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    bpy.context.scene.cursor.location = Vector((0.0, 0.0, 0.0))

def generate_cubic_bezier(p0, p1, p2, p3, steps=10):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        b0 = (1.0 - t) ** 3
        b1 = 3.0 * ((1.0 - t) ** 2) * t
        b2 = 3.0 * (1.0 - t) * (t ** 2)
        b3 = t ** 3
        pt = p0 * b0 + p1 * b1 + p2 * b2 + p3 * b3
        pts.append(pt)
    return pts

def add_stem_geometry(target_bm, points, r_start, r_end, sides=8):
    if len(points) < 2:
        return
    
    prev_ring = None
    num_pts = len(points)
    
    for idx, p in enumerate(points):
        t = idx / (num_pts - 1)
        r = r_start * (1.0 - t) + r_end * t
        
        if idx == 0:
            tangent = (points[1] - points[0]).normalized()
        elif idx == num_pts - 1:
            tangent = (points[-1] - points[-2]).normalized()
        else:
            tangent = (points[idx + 1] - points[idx - 1]).normalized()
            
        up = Vector((0.0, 0.0, 1.0))
        if abs(tangent.dot(up)) > 0.88:
            up = Vector((1.0, 0.0, 0.0))
        right = tangent.cross(up).normalized()
        normal = right.cross(tangent).normalized()
        
        ring_verts = []
        for s in range(sides):
            angle = 2.0 * math.pi * s / sides
            offset = (right * math.cos(angle) + normal * math.sin(angle)) * r
            v = target_bm.verts.new(p + offset)
            ring_verts.append(v)
            
        if prev_ring is not None:
            for s in range(sides):
                s_next = (s + 1) % sides
                target_bm.faces.new((prev_ring[s], prev_ring[s_next], ring_verts[s_next], ring_verts[s]))
                
        prev_ring = ring_verts

def create_leaf_bmesh(length=0.16, width=0.075, curve_down=0.035):
    bm = bmesh.new()
    rows, cols = 10, 7
    verts_grid = []
    
    for i in range(rows):
        v_ratio = i / (rows - 1)
        
        # Leaf profile: narrow petiole base, broad middle, sharp tip
        if v_ratio < 0.15:
            w_factor = 0.12 + (v_ratio / 0.15) * 0.38
        else:
            w_factor = math.sin((v_ratio - 0.15) / 0.85 * math.pi) ** 0.65
            
        curr_w = width * w_factor
        
        row_verts = []
        for j in range(cols):
            u_ratio = (j / (cols - 1)) - 0.5
            x = u_ratio * curr_w
            y = v_ratio * length
            
            # Central crease (V-shape) + edge curl
            crease = -abs(u_ratio) * 0.012 * (1.0 - v_ratio * 0.8)
            edge_wave = math.sin(v_ratio * math.pi * 4.0) * 0.0015 * (abs(u_ratio) * 2.0)
            droop = -(v_ratio ** 1.8) * curve_down
            z = crease + edge_wave + droop
            
            v = bm.verts.new(Vector((x, y, z)))
            row_verts.append(v)
        verts_grid.append(row_verts)
        
    for i in range(rows - 1):
        for j in range(cols - 1):
            v1 = verts_grid[i][j]
            v2 = verts_grid[i][j + 1]
            v3 = verts_grid[i + 1][j + 1]
            v4 = verts_grid[i + 1][j]
            bm.faces.new((v1, v2, v3, v4))
            
    # Add petiole stem at leaf base
    petiole_pts = [
        Vector((0.0, -0.03, -0.005)),
        Vector((0.0, -0.015, -0.002)),
        Vector((0.0, 0.0, 0.0))
    ]
    add_stem_geometry(bm, petiole_pts, 0.0025, 0.002, sides=6)
    
    return bm

def create_flower_bmesh(num_petals=5, flower_radius=0.024):
    bm = bmesh.new()
    
    # 1. Petals
    for p in range(num_petals):
        angle = (2.0 * math.pi * p / num_petals) + random.uniform(-0.05, 0.05)
        rot_mat = Matrix.Rotation(angle, 4, 'Z')
        
        rows, cols = 6, 5
        petal_grid = []
        p_len = flower_radius
        p_wid = flower_radius * 0.45
        
        for i in range(rows):
            v_r = i / (rows - 1)
            w_fac = math.sin(v_r * math.pi) ** 0.7
            curr_w = p_wid * w_fac
            
            p_row = []
            for j in range(cols):
                u_r = (j / (cols - 1)) - 0.5
                x = u_r * curr_w
                y = v_r * p_len
                # Slight cupping upwards at tips
                z = (v_r ** 1.5) * 0.005 - (abs(u_r) ** 2) * 0.003
                
                pt = Vector((x, y, z))
                pt = rot_mat @ pt
                v = bm.verts.new(pt)
                p_row.append(v)
            petal_grid.append(p_row)
            
        for i in range(rows - 1):
            for j in range(cols - 1):
                bm.faces.new((
                    petal_grid[i][j],
                    petal_grid[i][j + 1],
                    petal_grid[i + 1][j + 1],
                    petal_grid[i + 1][j]
                ))

    # 2. Central Stamens
    num_stamens = 8
    for s in range(num_stamens):
        stamen_angle = 2.0 * math.pi * s / num_stamens
        r_dist = random.uniform(0.0015, 0.0035)
        sx = math.cos(stamen_angle) * r_dist
        sy = math.sin(stamen_angle) * r_dist
        
        s_base = Vector((sx, sy, 0.001))
        s_tip = Vector((sx * 1.2, sy * 1.2, 0.007 + random.uniform(0.0, 0.002)))
        add_stem_geometry(bm, [s_base, s_tip], 0.0004, 0.0003, sides=4)
        
        # Anther ball
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.0008, matrix=Matrix.Translation(s_tip))

    # 3. Calyx / Receptacle base
    calyx_pts = [Vector((0, 0, -0.012)), Vector((0, 0, -0.006)), Vector((0, 0, 0))]
    add_stem_geometry(bm, calyx_pts, 0.0018, 0.003, sides=6)
    
    # Sepal teeth
    for s in range(num_petals):
        s_angle = (2.0 * math.pi * (s + 0.5) / num_petals)
        rot_s = Matrix.Rotation(s_angle, 4, 'Z')
        v0 = bm.verts.new(rot_s @ Vector((0, 0, -0.004)))
        v1 = bm.verts.new(rot_s @ Vector((0.004, 0.001, -0.002)))
        v2 = bm.verts.new(rot_s @ Vector((0, 0.005, -0.001)))
        bm.faces.new((v0, v1, v2))

    return bm

def create_bud_bmesh():
    bm = bmesh.new()
    # Teardrop shaped unopened flower bud
    res_lat, res_lon = 6, 8
    radius = 0.0045
    height = 0.01
    
    verts_grid = []
    for i in range(res_lat + 1):
        v_r = i / res_lat
        z = (v_r - 0.2) * height
        r = math.sin(v_r * math.pi) * radius * (1.2 - 0.4 * v_r)
        
        lat_row = []
        for j in range(res_lon):
            u_r = j / res_lon
            angle = u_r * math.pi * 2.0
            x = math.cos(angle) * r
            y = math.sin(angle) * r
            lat_row.append(bm.verts.new(Vector((x, y, z))))
        verts_grid.append(lat_row)
        
    for i in range(res_lat):
        for j in range(res_lon):
            j_next = (j + 1) % res_lon
            bm.faces.new((
                verts_grid[i][j],
                verts_grid[i][j_next],
                verts_grid[i + 1][j_next],
                verts_grid[i + 1][j]
            ))
            
    # Bud pedicel stalk
    bud_stem = [Vector((0, 0, -0.012)), Vector((0, 0, -0.002))]
    add_stem_geometry(bm, bud_stem, 0.0012, 0.0015, sides=5)
    
    return bm

def build_plant():
    clear_scene()
    random.seed(42)
    
    master_bm = bmesh.new()
    
    # --- STEM STRUCTURE ---
    # Central lower stem
    base_pts = generate_cubic_bezier(
        Vector((0, 0, 0)),
        Vector((0, 0, 0.08)),
        Vector((0.01, -0.01, 0.14)),
        Vector((0.0, 0.0, 0.22)),
        steps=10
    )
    add_stem_geometry(master_bm, base_pts, 0.011, 0.0075, sides=10)
    
    # Main upper branches defining the herbaceous crown
    branches = [
        # (p0, p1, p2, p3, start_r, end_r)
        (Vector((0.0, 0.0, 0.20)), Vector((0.02, 0.03, 0.32)), Vector((0.08, 0.06, 0.42)), Vector((0.14, 0.08, 0.52)), 0.007, 0.0025),
        (Vector((0.0, 0.0, 0.18)), Vector((-0.03, 0.02, 0.30)), Vector((-0.10, 0.04, 0.40)), Vector((-0.16, 0.02, 0.49)), 0.0075, 0.0025),
        (Vector((0.0, 0.0, 0.22)), Vector((0.01, -0.04, 0.33)), Vector((0.04, -0.11, 0.43)), Vector((0.05, -0.16, 0.54)), 0.007, 0.0022),
        (Vector((0.0, 0.0, 0.24)), Vector((-0.02, -0.03, 0.35)), Vector((-0.07, -0.09, 0.44)), Vector((-0.11, -0.13, 0.51)), 0.0065, 0.0022),
        (Vector((0.0, 0.0, 0.22)), Vector((0.0, 0.01, 0.34)), Vector((0.01, 0.01, 0.46)), Vector((0.0, 0.02, 0.58)), 0.007, 0.002),
    ]
    
    branch_tips = []
    for p0, p1, p2, p3, r1, r2 in branches:
        pts = generate_cubic_bezier(p0, p1, p2, p3, steps=12)
        add_stem_geometry(master_bm, pts, r1, r2, sides=8)
        branch_tips.append((pts[-1], (p3 - p2).normalized()))
        
        # Sub-branches near top for dense flower clusters
        for sub in range(2):
            t_val = 0.65 + sub * 0.2
            idx = int(t_val * (len(pts) - 1))
            sub_p0 = pts[idx]
            dir_out = (sub_p0 - Vector((0, 0, sub_p0.z))).normalized()
            sub_p1 = sub_p0 + dir_out * 0.04 + Vector((0, 0, 0.04))
            sub_p2 = sub_p1 + dir_out * 0.04 + Vector((random.uniform(-0.02, 0.02), random.uniform(-0.02, 0.02), 0.05))
            sub_pts = generate_cubic_bezier(sub_p0, sub_p0 + (sub_p1 - sub_p0) * 0.5, sub_p1, sub_p2, steps=8)
            add_stem_geometry(master_bm, sub_pts, r1 * 0.6, 0.0018, sides=6)
            branch_tips.append((sub_pts[-1], (sub_p2 - sub_p1).normalized()))

    # --- LEAF PLACEMENT ---
    leaf_template = create_leaf_bmesh(length=0.17, width=0.082, curve_down=0.04)
    
    num_leaves = 22
    for i in range(num_leaves):
        # Position along lower stem / main branches
        t_factor = i / num_leaves
        height_z = 0.04 + t_factor * 0.32
        
        # Spiral pattern (golden ratio angle)
        angle = i * 2.39996 + random.uniform(-0.2, 0.2)
        radial_dist = 0.008 + height_z * 0.12
        
        pos_x = math.cos(angle) * radial_dist
        pos_y = math.sin(angle) * radial_dist
        leaf_pos = Vector((pos_x, pos_y, height_z))
        
        # Leaf sizing (larger at bottom/middle, smaller towards top)
        scale_fac = (1.0 - (height_z / 0.42) * 0.55) * random.uniform(0.85, 1.15)
        if height_z < 0.12:
            scale_fac *= 1.2  # Lush base leaves
            
        out_dir = Vector((pos_x, pos_y, 0.0)).normalized()
        pitch_angle = math.radians(random.uniform(15.0, 45.0))
        roll_angle = math.radians(random.uniform(-15.0, 15.0))
        
        # Build orientation matrix
        z_axis = Vector((0, 0, 1))
        rot_align = z_axis.rotation_difference(out_dir).to_matrix().to_4x4()
        rot_pitch = Matrix.Rotation(-pitch_angle, 4, 'X')
        rot_roll = Matrix.Rotation(roll_angle, 4, 'Y')
        rot_yaw = Matrix.Rotation(angle, 4, 'Z')
        
        mat_transform = Matrix.Translation(leaf_pos) @ rot_yaw @ rot_pitch @ rot_roll @ Matrix.Scale(scale_fac, 4)
        
        # Merge leaf mesh
        master_bm.from_mesh(leaf_template.to_mesh())
        # Transform newly added vertices
        new_verts = master_bm.verts[-len(leaf_template.verts):]
        for v in new_verts:
            v.co = mat_transform @ v.co

    leaf_template.free()

    # --- FLOWER & BUD BLOOM CLUSTERS ---
    flower_template = create_flower_bmesh(num_petals=5, flower_radius=0.022)
    bud_template = create_bud_bmesh()
    
    flower_mesh_data = flower_template.to_mesh()
    bud_mesh_data = bud_template.to_mesh()
    
    for tip_pos, tip_dir in branch_tips:
        # Create a cluster around each branch tip
        cluster_count = random.randint(4, 7)
        for f in range(cluster_count):
            offset = Vector((
                random.uniform(-0.035, 0.035),
                random.uniform(-0.035, 0.035),
                random.uniform(-0.01, 0.045)
            ))
            f_pos = tip_pos + offset
            
            # Pedicel connecting flower to branch tip
            pedicel_pts = [tip_pos, tip_pos + offset * 0.5, f_pos]
            add_stem_geometry(master_bm, pedicel_pts, 0.0015, 0.001, sides=4)
            
            # Random flower tilt
            rot_z = Matrix.Rotation(random.uniform(0, math.pi * 2), 4, 'Z')
            rot_x = Matrix.Rotation(random.uniform(-0.5, 0.5), 4, 'X')
            rot_y = Matrix.Rotation(random.uniform(-0.5, 0.5), 4, 'Y')
            scale = random.uniform(0.8, 1.15)
            
            f_trans = Matrix.Translation(f_pos) @ rot_z @ rot_x @ rot_y @ Matrix.Scale(scale, 4)
            
            # Decimate or choose between fully open bloom and bud
            is_bud = random.random() < 0.28
            chosen_mesh = bud_mesh_data if is_bud else flower_mesh_data
            vert_count = len(chosen_mesh.vertices)
            
            master_bm.from_mesh(chosen_mesh)
            for v in master_bm.verts[-vert_count:]:
                v.co = f_trans @ v.co

    flower_template.free()
    bud_template.free()

    # Clean up and finalize master mesh
    bmesh.ops.remove_doubles(master_bm, verts=master_bm.verts[:], dist=0.0001)
    bmesh.ops.recalc_face_normals(master_bm, faces=master_bm.faces[:])

    final_mesh = bpy.data.meshes.new("FloweringPlantMesh")
    master_bm.to_mesh(final_mesh)
    master_bm.free()

    plant_obj = bpy.data.objects.new("Flowering_Plant", final_mesh)
    bpy.context.collection.objects.link(plant_obj)
    bpy.context.view_layer.objects.active = plant_obj
    plant_obj.select_set(True)

    # Apply smooth shading across all faces
    for poly in final_mesh.polygons:
        poly.use_smooth = True

    return plant_obj

build_plant()
