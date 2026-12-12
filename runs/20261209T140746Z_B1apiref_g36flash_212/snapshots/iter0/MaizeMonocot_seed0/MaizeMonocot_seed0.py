import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear existing scene objects completely
if bpy.context.object:
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Reset 3D cursor position
bpy.context.scene.cursor.location = (0, 0, 0)

# Set random seed for reproducible organic variation
random.seed(42)

def create_stalk(bm, height=2.2, num_nodes=10, base_radius=0.035):
    """Generates the central stalk with internodes and swelling at nodes."""
    node_heights = []
    for i in range(num_nodes + 1):
        t = i / num_nodes
        h = height * (t ** 0.92)
        node_heights.append(h)
    
    rings = []
    segments = 16
    for i, h in enumerate(node_heights):
        t = i / num_nodes
        subdivs = 3 if i < num_nodes else 1
        
        for s in range(subdivs):
            if i == num_nodes and s > 0:
                continue
            frac = s / subdivs
            if i < num_nodes:
                h_curr = h + (node_heights[i+1] - h) * frac
                t_curr = (i + frac) / num_nodes
                r_curr = base_radius * (1.0 - t_curr * 0.65)
                # Node ring swelling effect
                if frac < 0.15 and i > 0:
                    r_curr *= (1.18 - (frac / 0.15) * 0.18)
                elif frac > 0.85:
                    r_curr *= (1.0 + ((frac - 0.85) / 0.15) * 0.18)
                ox = math.sin(t_curr * math.pi * 1.5) * 0.04 * t_curr
                oy = math.cos(t_curr * math.pi * 0.8) * 0.02 * t_curr
            else:
                h_curr = h
                r_curr = base_radius * 0.35
                ox = math.sin(t * math.pi * 1.5) * 0.04 * t
                oy = math.cos(t * math.pi * 0.8) * 0.02 * t
                
            ring_verts = []
            for seg in range(segments):
                angle = seg * 2 * math.pi / segments
                x = ox + r_curr * math.cos(angle)
                y = oy + r_curr * math.sin(angle)
                z = h_curr
                ring_verts.append(bm.verts.new((x, y, z)))
            rings.append(ring_verts)

    # Bridge rings with quad faces
    for r in range(len(rings) - 1):
        r1 = rings[r]
        r2 = rings[r+1]
        for seg in range(segments):
            seg_next = (seg + 1) % segments
            bm.faces.new([r1[seg], r1[seg_next], r2[seg_next], r2[seg]])

    bm.faces.new(rings[0][::-1])  # Base cap
    bm.faces.new(rings[-1])        # Top cap
    return node_heights

def create_prop_roots(bm, base_radius=0.035):
    """Adds adventitious prop/brace roots at the base of the stalk."""
    root_levels = [
        (0.04, 8, 0.14, 0.0075),
        (0.10, 10, 0.20, 0.0060)
    ]
    for h_start, count, outer_r, r_root in root_levels:
        for i in range(count):
            angle = i * (2 * math.pi / count) + random.uniform(-0.12, 0.12)
            p0 = Vector((base_radius * 0.8 * math.cos(angle), base_radius * 0.8 * math.sin(angle), h_start))
            p2 = Vector((outer_r * math.cos(angle), outer_r * math.sin(angle), 0.0))
            p1 = (p0 + p2) * 0.5 + Vector((0, 0, 0.045))
            
            num_pts = 7
            curve_pts = []
            for step in range(num_pts):
                t = step / (num_pts - 1)
                pt = ((1-t)**2) * p0 + (2*(1-t)*t) * p1 + (t**2) * p2
                curve_pts.append(pt)
            
            prev_ring = None
            tube_segs = 6
            for step, pt in enumerate(curve_pts):
                t = step / (num_pts - 1)
                curr_r = r_root * (1.0 - t * 0.45)
                
                if step < num_pts - 1:
                    tangent = (curve_pts[step+1] - pt).normalized()
                else:
                    tangent = (pt - curve_pts[step-1]).normalized()
                
                up = Vector((0, 0, 1))
                if abs(tangent.dot(up)) > 0.9:
                    up = Vector((1, 0, 0))
                normal = tangent.cross(up).normalized()
                binormal = tangent.cross(normal).normalized()
                
                ring = []
                for s in range(tube_segs):
                    a = s * 2 * math.pi / tube_segs
                    v_co = pt + (math.cos(a) * normal + math.sin(a) * binormal) * curr_r
                    ring.append(bm.verts.new(v_co))
                
                if prev_ring:
                    for s in range(tube_segs):
                        s_next = (s + 1) % tube_segs
                        bm.faces.new([prev_ring[s], prev_ring[s_next], ring[s_next], ring[s]])
                else:
                    bm.faces.new(ring[::-1])
                prev_ring = ring
            if prev_ring:
                bm.faces.new(prev_ring)

def create_leaf(bm, origin_pos, azimuth_angle, leaf_length=0.75, max_width=0.08, is_upper=False):
    """Generates an arching maize leaf with sheath, midrib, and undulating margins."""
    length_steps = 22
    width_steps = 7  # Center index 3 is the midrib
    
    dir_vec = Vector((math.cos(azimuth_angle), math.sin(azimuth_angle), 0.0))
    side_vec = Vector((-math.sin(azimuth_angle), math.cos(azimuth_angle), 0.0))
    
    up_reach = (0.35 if is_upper else 0.22) * leaf_length
    droop = (0.15 if is_upper else 0.38) * leaf_length
    out_reach = 0.68 * leaf_length
    
    p0 = origin_pos
    p1 = origin_pos + dir_vec * (out_reach * 0.35) + Vector((0, 0, up_reach))
    p2 = origin_pos + dir_vec * (out_reach * 0.85) + Vector((0, 0, up_reach * 0.7 - droop * 0.4))
    p3 = origin_pos + dir_vec * (out_reach * 1.05) + Vector((0, 0, -droop))
    
    grid_verts = []
    
    for i in range(length_steps + 1):
        u = i / length_steps
        pos_mid = ((1-u)**3)*p0 + (3*(1-u)**2*u)*p1 + (3*(1-u)*u**2)*p2 + (u**3)*p3
        tangent = (3*(1-u)**2*(p1-p0) + 6*(1-u)*u*(p2-p1) + 3*u**2*(p3-p2)).normalized()
        
        leaf_normal = tangent.cross(side_vec).normalized()
        width_dir = leaf_normal.cross(tangent).normalized()
        
        if u < 0.35:
            w = max_width * (0.25 + 0.75 * math.sin((u / 0.35) * (math.pi / 2)))
        else:
            w = max_width * math.cos(((u - 0.35) / 0.65) * (math.pi / 2))
        
        v_depth = 0.012 * (1.0 - u)
        ripple = math.sin(u * math.pi * 9.0 + azimuth_angle) * 0.007 * (u * (1.0 - u * 0.5))
        
        row_verts = []
        for j in range(width_steps):
            v_frac = (j - (width_steps - 1) / 2) / ((width_steps - 1) / 2)
            dist_from_center = abs(v_frac)
            
            v_offset = v_depth * (dist_from_center ** 1.4)
            edge_offset = ripple * (dist_from_center ** 2)
            
            offset_vec = width_dir * (v_frac * w / 2.0) + leaf_normal * (v_offset + edge_offset)
            pt = pos_mid + offset_vec
            row_verts.append(bm.verts.new(pt))
        
        grid_verts.append(row_verts)

    # Leaf blade quads
    for i in range(length_steps):
        for j in range(width_steps - 1):
            v1 = grid_verts[i][j]
            v2 = grid_verts[i][j+1]
            v3 = grid_verts[i+1][j+1]
            v4 = grid_verts[i+1][j]
            bm.faces.new([v1, v2, v3, v4])

    # Leaf sheath wrapping stalk node
    sheath_height = 0.11
    sheath_segs = 5
    sheath_rings = []
    sheath_r = 0.036
    for s in range(sheath_segs):
        su = s / (sheath_segs - 1)
        sz = origin_pos.z - su * sheath_height
        s_ring = []
        for j in range(width_steps):
            v_frac = (j - (width_steps - 1) / 2) / ((width_steps - 1) / 2)
            wrap_angle = azimuth_angle + v_frac * (math.pi * 0.75)
            sx = origin_pos.x + math.cos(wrap_angle) * sheath_r
            sy = origin_pos.y + math.sin(wrap_angle) * sheath_r
            s_ring.append(bm.verts.new((sx, sy, sz)))
        sheath_rings.append(s_ring)
        
    for s in range(sheath_segs - 1):
        for j in range(width_steps - 1):
            bm.faces.new([
                sheath_rings[s][j],
                sheath_rings[s][j+1],
                sheath_rings[s+1][j+1],
                sheath_rings[s+1][j]
            ])

def create_corn_silk_ribbons(bm, top_cob_pos, rot_mat_3x3, silk_count=32):
    """Adds fine corn silk strands emerging from husk tip."""
    silk_dir = (rot_mat_3x3 @ Vector((0, 0, 1))).normalized()
    for s in range(silk_count):
        s_rand_a = random.uniform(0, 2 * math.pi)
        s_rand_r = random.uniform(0.002, 0.016)
        start_pt = top_cob_pos + (rot_mat_3x3 @ Vector((math.cos(s_rand_a)*s_rand_r, math.sin(s_rand_a)*s_rand_r, 0)))
        
        silk_len = random.uniform(0.14, 0.22)
        droop_vec = Vector((random.uniform(-0.04, 0.04), random.uniform(-0.04, 0.04), -random.uniform(0.07, 0.13)))
        
        p0 = start_pt
        p1 = start_pt + silk_dir * (silk_len * 0.5)
        p2 = start_pt + silk_dir * silk_len + droop_vec
        
        silk_pts = 6
        w_vec = Vector((math.cos(s_rand_a + math.pi/2), math.sin(s_rand_a + math.pi/2), 0)) * 0.001
        
        prev_pair = None
        for step in range(silk_pts):
            st = step / (silk_pts - 1)
            s_co = ((1-st)**2)*p0 + (2*(1-st)*st)*p1 + (st**2)*p2
            
            v1 = bm.verts.new(s_co - w_vec)
            v2 = bm.verts.new(s_co + w_vec)
            
            if prev_pair:
                bm.faces.new([prev_pair[0], prev_pair[1], v2, v1])
            prev_pair = (v1, v2)

def create_corn_ear(bm, attach_pos, angle_deg=35, facing_angle=0.5):
    """Generates an ear of corn (cob, rows of kernels, husk leaves, silk)."""
    rot_matrix = Matrix.Rotation(math.radians(angle_deg), 4, 'X') @ Matrix.Rotation(facing_angle, 4, 'Z')
    rot_3x3 = rot_matrix.to_3x3()
    
    def to_world(local_pt):
        return attach_pos + (rot_3x3 @ local_pt)

    shank_len = 0.06
    cob_len = 0.21
    cob_r = 0.027
    
    # Rows of individual kernels on cob
    rows = 14
    k_height_count = 18
    kernel_size_r = 0.0055
    kernel_size_z = 0.0095
    
    for h_i in range(k_height_count):
        zh = (h_i / (k_height_count - 1))
        z_pos = shank_len + zh * cob_len
        
        if zh < 0.12:
            r_curr = cob_r * (0.7 + 0.3 * (zh / 0.12))
        elif zh > 0.8:
            r_curr = cob_r * math.cos(((zh - 0.8) / 0.2) * (math.pi / 2.0))
        else:
            r_curr = cob_r
            
        if r_curr < 0.005:
            continue
            
        for r_j in range(rows):
            angle = (r_j + (0.5 if h_i % 2 == 1 else 0.0)) * (2 * math.pi / rows)
            
            kx = math.cos(angle) * r_curr
            ky = math.sin(angle) * r_curr
            kz = z_pos
            
            center_world = to_world(Vector((kx, ky, kz)))
            out_dir_local = Vector((math.cos(angle), math.sin(angle), 0.0)).normalized()
            out_dir = (rot_3x3 @ out_dir_local).normalized()
            up_dir = (rot_3x3 @ Vector((0, 0, 1.0))).normalized()
            side_dir = out_dir.cross(up_dir).normalized()
            
            kw = kernel_size_r * 0.95
            kh = kernel_size_z * 0.90
            kd = 0.0065
            
            k_base = center_world
            k_tip = center_world + out_dir * kd
            
            c0 = k_base - side_dir * kw - up_dir * kh
            c1 = k_base + side_dir * kw - up_dir * kh
            c2 = k_base + side_dir * kw + up_dir * kh
            c3 = k_base - side_dir * kw + up_dir * kh
            
            t0 = k_tip - side_dir * (kw * 0.8) - up_dir * (kh * 0.8)
            t1 = k_tip + side_dir * (kw * 0.8) - up_dir * (kh * 0.8)
            t2 = k_tip + side_dir * (kw * 0.8) + up_dir * (kh * 0.8)
            t3 = k_tip - side_dir * (kw * 0.8) + up_dir * (kh * 0.8)
            
            v_c0 = bm.verts.new(c0)
            v_c1 = bm.verts.new(c1)
            v_c2 = bm.verts.new(c2)
            v_c3 = bm.verts.new(c3)
            v_t0 = bm.verts.new(t0)
            v_t1 = bm.verts.new(t1)
            v_t2 = bm.verts.new(t2)
            v_t3 = bm.verts.new(t3)
            
            bm.faces.new([v_t0, v_t1, v_t2, v_t3])
            bm.faces.new([v_c0, v_c1, v_t1, v_t0])
            bm.faces.new([v_c1, v_c2, v_t2, v_t1])
            bm.faces.new([v_c2, v_c3, v_t3, v_t2])
            bm.faces.new([v_c3, v_c0, v_t0, v_t3])
            
    # Husk Leaves
    num_husks = 8
    for i in range(num_husks):
        h_angle = i * (2 * math.pi / num_husks) + random.uniform(-0.1, 0.1)
        husk_len = cob_len * random.uniform(1.15, 1.35)
        
        husk_steps = 10
        husk_grid = []
        for hs in range(husk_steps + 1):
            ht = hs / husk_steps
            hz = ht * husk_len
            
            if ht > 0.75:
                hr_mod = 1.0 + (ht - 0.75) * 1.5
                flare_out = (ht - 0.75) * 0.04
            else:
                hr_mod = 1.0
                flare_out = 0.0
                
            hr = (cob_r + 0.008 + (i % 2) * 0.003) * hr_mod
            
            row = []
            for hw in range(5):
                w_t = (hw - 2) / 2.0
                cur_a = h_angle + w_t * 0.5
                hx = math.cos(cur_a) * hr + math.cos(h_angle) * flare_out
                hy = math.sin(cur_a) * hr + math.sin(h_angle) * flare_out
                pt = to_world(Vector((hx, hy, hz)))
                row.append(bm.verts.new(pt))
            husk_grid.append(row)
            
        for hs in range(husk_steps):
            for hw in range(4):
                bm.faces.new([
                    husk_grid[hs][hw],
                    husk_grid[hs][hw+1],
                    husk_grid[hs+1][hw+1],
                    husk_grid[hs+1][hw]
                ])

    # Corn Silk threads
    top_cob_pos = to_world(Vector((0, 0, cob_len * 1.05)))
    create_corn_silk_ribbons(bm, top_cob_pos, rot_3x3, silk_count=35)

def create_tassel(bm, top_stalk_pos, tassel_height=0.35):
    """Generates the male tassel inflorescence at the top of the stalk."""
    branch_count = 9
    branches = []
    
    # Central main spike
    branches.append({
        'angle': 0.0,
        'spread': 0.0,
        'length': tassel_height,
        'start_z': 0.0,
        'curve_out': 0.0
    })
    
    # Spreading side branches
    for i in range(branch_count):
        a = i * (2 * math.pi / branch_count) + random.uniform(-0.1, 0.1)
        spread_angle = random.uniform(0.35, 0.70)
        b_len = tassel_height * random.uniform(0.65, 0.85)
        start_h = random.uniform(0.0, 0.08)
        branches.append({
            'angle': a,
            'spread': spread_angle,
            'length': b_len,
            'start_z': start_h,
            'curve_out': random.uniform(0.02, 0.05)
        })

    for b in branches:
        ang = b['angle']
        spr = b['spread']
        blen = b['length']
        sz = b['start_z']
        
        b_base = top_stalk_pos + Vector((0, 0, sz))
        
        dir_x = math.sin(spr) * math.cos(ang)
        dir_y = math.sin(spr) * math.sin(ang)
        dir_z = math.cos(spr)
        b_dir = Vector((dir_x, dir_y, dir_z)).normalized()
        
        num_steps = 10
        prev_v_pair = None
        
        for step in range(num_steps):
            t = step / (num_steps - 1)
            droop_z = -0.04 * (t ** 2) if spr > 0 else 0.0
            pt = b_base + b_dir * (blen * t) + Vector((b['curve_out'] * (t**1.5) * math.cos(ang), b['curve_out'] * (t**1.5) * math.sin(ang), droop_z))
            
            stem_r = 0.0022 * (1.0 - t * 0.5)
            side_v = Vector((-math.sin(ang), math.cos(ang), 0.0)) * stem_r
            v1 = bm.verts.new(pt - side_v)
            v2 = bm.verts.new(pt + side_v)
            if prev_v_pair:
                bm.faces.new([prev_v_pair[0], prev_v_pair[1], v2, v1])
            prev_v_pair = (v1, v2)
            
            # Tiny spikelet clusters along tassel branches
            if 1 < step < num_steps - 1:
                for sp in range(2):
                    sp_angle = ang + (math.pi / 2.0 if sp == 0 else -math.pi / 2.0)
                    sp_dir = Vector((math.cos(sp_angle), math.sin(sp_angle), random.uniform(-0.2, 0.1))).normalized()
                    sp_center = pt + sp_dir * 0.004
                    
                    sp_size = 0.003
                    v_top = bm.verts.new(sp_center + sp_dir * sp_size + Vector((0, 0, 0.003)))
                    v_bot = bm.verts.new(sp_center - sp_dir * sp_size - Vector((0, 0, 0.002)))
                    v_l = bm.verts.new(sp_center + Vector((0.002, 0, 0)))
                    v_r = bm.verts.new(sp_center + Vector((-0.002, 0, 0)))
                    
                    bm.faces.new([v_bot, v_l, v_top])
                    bm.faces.new([v_bot, v_r, v_top])
                    bm.faces.new([v_l, v_r, v_top])

def build_maize_plant():
    """Assembles all components into a single coherent mesh object."""
    bm = bmesh.new()
    
    stalk_height = 2.15
    num_nodes = 11
    node_heights = create_stalk(bm, height=stalk_height, num_nodes=num_nodes, base_radius=0.032)
    
    create_prop_roots(bm, base_radius=0.032)
    
    base_azimuth = random.uniform(0, math.pi * 2)
    
    # Generate leaves at stalk nodes
    for i in range(1, num_nodes):
        t = i / num_nodes
        z_node = node_heights[i]
        
        ox = math.sin(t * math.pi * 1.5) * 0.04 * t
        oy = math.cos(t * math.pi * 0.8) * 0.02 * t
        node_pos = Vector((ox, oy, z_node))
        
        azimuth = base_azimuth + (i * math.pi * 0.92) + random.uniform(-0.12, 0.12)
        
        if t < 0.5:
            leaf_len = 0.75 + t * 0.3
            max_w = 0.07 + t * 0.025
            is_up = False
        else:
            leaf_len = 0.90 - (t - 0.5) * 0.65
            max_w = 0.082 - (t - 0.5) * 0.055
            is_up = True if t > 0.72 else False
            
        create_leaf(bm, node_pos, azimuth, leaf_length=leaf_len, max_width=max_w, is_upper=is_up)
        
    # Primary Corn Ear at node 4
    ear1_t = 4 / num_nodes
    ear1_z = node_heights[4]
    ear1_ox = math.sin(ear1_t * math.pi * 1.5) * 0.04 * ear1_t
    ear1_oy = math.cos(ear1_t * math.pi * 0.8) * 0.02 * ear1_t
    ear1_pos = Vector((ear1_ox, ear1_oy, ear1_z))
    ear1_azimuth = base_azimuth + (4 * math.pi * 0.92) + 0.35
    create_corn_ear(bm, ear1_pos, angle_deg=35, facing_angle=ear1_azimuth)
    
    # Secondary Corn Ear at node 5
    ear2_t = 5 / num_nodes
    ear2_z = node_heights[5]
    ear2_ox = math.sin(ear2_t * math.pi * 1.5) * 0.04 * ear2_t
    ear2_oy = math.cos(ear2_t * math.pi * 0.8) * 0.02 * ear2_t
    ear2_pos = Vector((ear2_ox, ear2_oy, ear2_z))
    ear2_azimuth = base_azimuth + (5 * math.pi * 0.92) - 0.45
    create_corn_ear(bm, ear2_pos, angle_deg=30, facing_angle=ear2_azimuth)

    # Top Tassel
    top_z = node_heights[-1]
    top_t = 1.0
    top_ox = math.sin(top_t * math.pi * 1.5) * 0.04 * top_t
    top_oy = math.cos(top_t * math.pi * 0.8) * 0.02 * top_t
    top_pos = Vector((top_ox, top_oy, top_z))
    create_tassel(bm, top_pos, tassel_height=0.35)
    
    # Recalculate face normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    # Finalize Mesh and Object creation
    mesh_data = bpy.data.meshes.new("Maize_Plant_Mesh")
    bm.to_mesh(mesh_data)
    bm.free()
    
    obj = bpy.data.objects.new("Maize_Plant", mesh_data)
    bpy.context.collection.objects.link(obj)
    
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    # Enable smooth shading for all faces
    for poly in obj.data.polygons:
        poly.use_smooth = True

build_maize_plant()
