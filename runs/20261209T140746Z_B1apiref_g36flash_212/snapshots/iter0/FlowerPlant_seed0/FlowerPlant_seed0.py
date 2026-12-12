import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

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

def add_tube(bm, points, r_start, r_end, sides=8):
    if len(points) < 2:
        return
    num_pts = len(points)
    rings = []
    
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
        if abs(tangent.dot(up)) > 0.85:
            up = Vector((1.0, 0.0, 0.0))
        right = tangent.cross(up).normalized()
        normal = right.cross(tangent).normalized()
        
        ring = []
        for s in range(sides):
            angle = 2.0 * math.pi * s / sides
            offset = (right * math.cos(angle) + normal * math.sin(angle)) * r
            v = bm.verts.new(p + offset)
            ring.append(v)
        rings.append(ring)
        
    for idx in range(num_pts - 1):
        r1 = rings[idx]
        r2 = rings[idx + 1]
        for s in range(sides):
            s_next = (s + 1) % sides
            bm.faces.new((r1[s], r1[s_next], r2[s_next], r2[s]))

def add_leaf(bm, mat, length=0.17, width=0.078, curve_down=0.038):
    rows, cols = 10, 7
    verts_grid = []
    
    for i in range(rows):
        v_ratio = i / (rows - 1)
        
        if v_ratio < 0.15:
            w_factor = 0.15 + (v_ratio / 0.15) * 0.45
        else:
            w_factor = math.sin((v_ratio - 0.15) / 0.85 * math.pi) ** 0.6
            
        curr_w = width * w_factor
        
        row_verts = []
        for j in range(cols):
            u_ratio = (j / (cols - 1)) - 0.5
            x = u_ratio * curr_w
            y = v_ratio * length
            
            crease = -abs(u_ratio) * 0.014 * (1.0 - v_ratio * 0.7)
            edge_wave = math.sin(v_ratio * math.pi * 3.5) * 0.0018 * (abs(u_ratio) * 2.0)
            droop = -(v_ratio ** 1.7) * curve_down
            z = crease + edge_wave + droop
            
            local_pos = Vector((x, y, z))
            world_pos = mat @ local_pos
            v = bm.verts.new(world_pos)
            row_verts.append(v)
        verts_grid.append(row_verts)
        
    for i in range(rows - 1):
        for j in range(cols - 1):
            v1 = verts_grid[i][j]
            v2 = verts_grid[i][j + 1]
            v3 = verts_grid[i + 1][j + 1]
            v4 = verts_grid[i + 1][j]
            bm.faces.new((v1, v2, v3, v4))

    # Add leaf petiole stem
    p0 = mat @ Vector((0.0, -0.035, -0.008))
    p1 = mat @ Vector((0.0, -0.015, -0.003))
    p2 = mat @ Vector((0.0, 0.0, 0.0))
    add_tube(bm, [p0, p1, p2], 0.0028, 0.002, sides=6)

def add_flower(bm, mat, num_petals=5, radius=0.022):
    # Petals
    for p in range(num_petals):
        angle = (2.0 * math.pi * p / num_petals) + random.uniform(-0.04, 0.04)
        rot_z = Matrix.Rotation(angle, 4, 'Z')
        
        rows, cols = 5, 5
        petal_grid = []
        p_len = radius
        p_wid = radius * 0.46
        
        for i in range(rows):
            v_r = i / (rows - 1)
            w_fac = math.sin(v_r * math.pi) ** 0.65
            curr_w = p_wid * w_fac
            
            p_row = []
            for j in range(cols):
                u_r = (j / (cols - 1)) - 0.5
                x = u_r * curr_w
                y = v_r * p_len
                z = (v_r ** 1.4) * 0.0045 - (abs(u_r) ** 2) * 0.0025
                
                local_pt = rot_z @ Vector((x, y, z))
                world_pt = mat @ local_pt
                v = bm.verts.new(world_pt)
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

    # Center stamens
    num_stamens = 7
    for s in range(num_stamens):
        st_angle = 2.0 * math.pi * s / num_stamens
        r_dist = random.uniform(0.0015, 0.0032)
        sx = math.cos(st_angle) * r_dist
        sy = math.sin(st_angle) * r_dist
        
        s_base = mat @ Vector((sx, sy, 0.001))
        s_tip = mat @ Vector((sx * 1.1, sy * 1.1, 0.006 + random.uniform(0.0, 0.002)))
        add_tube(bm, [s_base, s_tip], 0.0004, 0.0003, sides=4)
        
        # Anther sphere
        ico = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.0008)
        for v in ico['verts']:
            v.co = s_tip + v.co

    # Calyx receptacle stem
    c0 = mat @ Vector((0, 0, -0.012))
    c1 = mat @ Vector((0, 0, -0.005))
    c2 = mat @ Vector((0, 0, 0))
    add_tube(bm, [c0, c1, c2], 0.0018, 0.0028, sides=6)
    
    # Sepals (green teeth)
    for s in range(num_petals):
        s_angle = 2.0 * math.pi * (s + 0.5) / num_petals
        rot_s = Matrix.Rotation(s_angle, 4, 'Z')
        p0 = mat @ (rot_s @ Vector((0, 0, -0.004)))
        p1 = mat @ (rot_s @ Vector((0.0035, 0.001, -0.002)))
        p2 = mat @ (rot_s @ Vector((0, 0.0045, -0.001)))
        bm.faces.new((bm.verts.new(p0), bm.verts.new(p1), bm.verts.new(p2)))

def add_bud(bm, mat, radius=0.0045, height=0.010):
    res_lat, res_lon = 5, 7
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
            world_pt = mat @ Vector((x, y, z))
            lat_row.append(bm.verts.new(world_pt))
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

    b0 = mat @ Vector((0, 0, -0.010))
    b1 = mat @ Vector((0, 0, -0.002))
    add_tube(bm, [b0, b1], 0.0012, 0.0015, sides=5)

def build_plant():
    clear_scene()
    random.seed(42)
    
    master_bm = bmesh.new()
    
    # Base trunk
    base_pts = generate_cubic_bezier(
        Vector((0, 0, 0)),
        Vector((0, 0, 0.06)),
        Vector((0.005, -0.005, 0.12)),
        Vector((0.0, 0.0, 0.18)),
        steps=8
    )
    add_tube(master_bm, base_pts, 0.012, 0.008, sides=10)
    
    # Primary stalks rising up
    stalks = [
        (Vector((0.0, 0.0, 0.16)), Vector((0.03, 0.04, 0.28)), Vector((0.09, 0.07, 0.40)), Vector((0.14, 0.09, 0.52)), 0.007, 0.0024),
        (Vector((0.0, 0.0, 0.15)), Vector((-0.04, 0.03, 0.27)), Vector((-0.11, 0.05, 0.38)), Vector((-0.16, 0.03, 0.49)), 0.007, 0.0024),
        (Vector((0.0, 0.0, 0.17)), Vector((0.02, -0.05, 0.29)), Vector((0.05, -0.12, 0.41)), Vector((0.06, -0.17, 0.53)), 0.0068, 0.0022),
        (Vector((0.0, 0.0, 0.18)), Vector((-0.03, -0.04, 0.30)), Vector((-0.08, -0.10, 0.42)), Vector((-0.12, -0.14, 0.50)), 0.0065, 0.0022),
        (Vector((0.0, 0.0, 0.17)), Vector((0.0, 0.02, 0.30)), Vector((0.01, 0.02, 0.44)), Vector((0.0, 0.03, 0.57)), 0.0072, 0.0025),
    ]
    
    branch_tips = []
    
    for p0, p1, p2, p3, r1, r2 in stalks:
        pts = generate_cubic_bezier(p0, p1, p2, p3, steps=12)
        add_tube(master_bm, pts, r1, r2, sides=8)
        tip_dir = (p3 - p2).normalized()
        branch_tips.append((pts[-1], tip_dir))
        
        # Sub-branch pedicels near tip
        for sub in range(3):
            t_val = 0.65 + sub * 0.11
            idx = int(t_val * (len(pts) - 1))
            sub_p0 = pts[idx]
            dir_out = (sub_p0 - Vector((0, 0, sub_p0.z))).normalized()
            sub_p1 = sub_p0 + dir_out * 0.035 + Vector((random.uniform(-0.015, 0.015), random.uniform(-0.015, 0.015), 0.035))
            sub_p2 = sub_p1 + dir_out * 0.03 + Vector((random.uniform(-0.02, 0.02), random.uniform(-0.02, 0.02), 0.045))
            sub_pts = generate_cubic_bezier(sub_p0, sub_p0 + (sub_p1 - sub_p0) * 0.5, sub_p1, sub_p2, steps=6)
            add_tube(master_bm, sub_pts, r1 * 0.55, 0.0016, sides=5)
            branch_tips.append((sub_pts[-1], (sub_p2 - sub_p1).normalized()))

    # --- LEAVES ---
    # 1. Basal rosette leaves (broad lower crown)
    num_basal = 14
    for i in range(num_basal):
        angle = (i * 2.39996) + random.uniform(-0.15, 0.15)
        h_z = 0.02 + (i / num_basal) * 0.08
        rad_dist = 0.006 + (i / num_basal) * 0.008
        
        pos = Vector((math.cos(angle) * rad_dist, math.sin(angle) * rad_dist, h_z))
        pitch = math.radians(random.uniform(25.0, 55.0))
        roll = math.radians(random.uniform(-10.0, 10.0))
        scale = random.uniform(1.0, 1.35)
        
        mat_trans = (
            Matrix.Translation(pos)
            @ Matrix.Rotation(angle, 4, 'Z')
            @ Matrix.Rotation(-pitch, 4, 'X')
            @ Matrix.Rotation(roll, 4, 'Y')
            @ Matrix.Scale(scale, 4)
        )
        add_leaf(master_bm, mat_trans, length=0.18, width=0.085, curve_down=0.045)

    # 2. Cauline (stalk) leaves higher up
    num_stem_leaves = 16
    for i in range(num_stem_leaves):
        t_fac = i / num_stem_leaves
        h_z = 0.10 + t_fac * 0.26
        angle = (i * 2.39996 + 1.2) + random.uniform(-0.2, 0.2)
        rad_dist = 0.012 + h_z * 0.06
        
        pos = Vector((math.cos(angle) * rad_dist, math.sin(angle) * rad_dist, h_z))
        pitch = math.radians(random.uniform(15.0, 35.0))
        roll = math.radians(random.uniform(-12.0, 12.0))
        scale = (1.0 - t_fac * 0.45) * random.uniform(0.85, 1.1)
        
        mat_trans = (
            Matrix.Translation(pos)
            @ Matrix.Rotation(angle, 4, 'Z')
            @ Matrix.Rotation(-pitch, 4, 'X')
            @ Matrix.Rotation(roll, 4, 'Y')
            @ Matrix.Scale(scale, 4)
        )
        add_leaf(master_bm, mat_trans, length=0.15, width=0.07, curve_down=0.032)

    # --- FLOWERS & BUDS ---
    for tip_pos, tip_dir in branch_tips:
        cluster_count = random.randint(3, 5)
        for c in range(cluster_count):
            offset = Vector((
                random.uniform(-0.03, 0.03),
                random.uniform(-0.03, 0.03),
                random.uniform(-0.01, 0.035)
            ))
            flower_pos = tip_pos + offset
            
            # Pedicel link
            pedicel = [tip_pos, tip_pos + offset * 0.5, flower_pos]
            add_tube(master_bm, pedicel, 0.0014, 0.0010, sides=4)
            
            rot_z = Matrix.Rotation(random.uniform(0, math.pi * 2), 4, 'Z')
            rot_x = Matrix.Rotation(random.uniform(-0.4, 0.4), 4, 'X')
            rot_y = Matrix.Rotation(random.uniform(-0.4, 0.4), 4, 'Y')
            scale = random.uniform(0.85, 1.15)
            
            mat_flower = Matrix.Translation(flower_pos) @ rot_z @ rot_x @ rot_y @ Matrix.Scale(scale, 4)
            
            if random.random() < 0.25:
                add_bud(master_bm, mat_flower, radius=0.0045, height=0.010)
            else:
                add_flower(master_bm, mat_flower, num_petals=5, radius=0.022)

    # Clean up mesh topological redundancies
    bmesh.ops.remove_doubles(master_bm, verts=master_bm.verts[:], dist=0.0001)
    bmesh.ops.recalc_face_normals(master_bm, faces=master_bm.faces[:])

    # Convert BMesh to Blender Mesh Object
    final_mesh = bpy.data.meshes.new("FloweringPlantMesh")
    master_bm.to_mesh(final_mesh)
    master_bm.free()

    plant_obj = bpy.data.objects.new("FloweringPlant", final_mesh)
    bpy.context.collection.objects.link(plant_obj)
    bpy.context.view_layer.objects.active = plant_obj
    plant_obj.select_set(True)

    # Set smooth shading on polygons
    for poly in final_mesh.polygons:
        poly.use_smooth = True

    return plant_obj

build_plant()