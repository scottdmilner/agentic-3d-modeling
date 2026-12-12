import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# ---------------------------------------------------------
# Scene Initialization
# ---------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.cursor.location = (0, 0, 0)

# ---------------------------------------------------------
# Helper Functions & Transformations
# ---------------------------------------------------------
def get_leaf_transform(pos, theta, tilt_angle_rad):
    """
    Computes 4x4 transformation matrix for placing a leaf/bract on the stem.
    - pos: Vector location at attachment point.
    - theta: Radial angle around central stalk.
    - tilt_angle_rad: Angle from vertical Z-axis (0 = upward, pi/2 = horizontal).
    """
    cos_t = math.cos(theta)
    sin_t = math.sin(theta)
    cos_a = math.cos(tilt_angle_rad)
    sin_a = math.sin(tilt_angle_rad)
    
    # Row vectors for transformation matrix (Right-handed frame)
    # Local X (Width) = (-sin_t, cos_t, 0)
    # Local Y (Forward/Length) = (cos_t * sin_a, sin_t * sin_a, cos_a)
    # Local Z (Normal) = (-cos_t * cos_a, -sin_t * cos_a, sin_a)
    row0 = (-sin_t, cos_t * sin_a, -cos_t * cos_a, pos.x)
    row1 = ( cos_t, sin_t * sin_a, -sin_t * cos_a, pos.y)
    row2 = (   0.0,         cos_a,          sin_a, pos.z)
    row3 = (   0.0,           0.0,            0.0,   1.0)
    
    return Matrix((row0, row1, row2, row3))

def merge_bmesh(target_bm, source_bm, matrix=None):
    """ Merges source_bm into target_bm with an optional transformation matrix. """
    if matrix:
        bmesh.ops.transform(source_bm, matrix=matrix)
    
    vert_map = {}
    for v in source_bm.verts:
        vert_map[v] = target_bm.verts.new(v.co)
        
    for f in source_bm.faces:
        new_verts = [vert_map[v] for v in f.verts]
        try:
            target_bm.faces.new(new_verts)
        except ValueError:
            pass
            
    source_bm.free()

# ---------------------------------------------------------
# Mesh Generators for Veratrum Anatomy
# ---------------------------------------------------------
def create_stem_bmesh(height=2.2, n_z=70, n_theta=20):
    """ Generates main ribbed central stalk tapering toward top. """
    bm = bmesh.new()
    verts_grid = []
    
    for i in range(n_z + 1):
        t = i / n_z
        z = t * height
        # Radius tapers from 0.042 to 0.006
        r = 0.042 * (1.0 - 0.85 * (t ** 0.85))
        
        # Organic subtle S-curve along height
        cx = 0.015 * math.sin(t * math.pi * 1.5)
        cy = 0.012 * (1.0 - math.cos(t * math.pi))
        
        ring = []
        for j in range(n_theta):
            angle = (j / n_theta) * 2.0 * math.pi
            # Fine stem ribs
            r_rib = r * (1.0 + 0.035 * math.sin(angle * 12))
            x = cx + r_rib * math.cos(angle)
            y = cy + r_rib * math.sin(angle)
            ring.append(bm.verts.new((x, y, z)))
        verts_grid.append(ring)
        
    for i in range(n_z):
        for j in range(n_theta):
            j_next = (j + 1) % n_theta
            bm.faces.new((verts_grid[i][j], verts_grid[i][j_next], verts_grid[i+1][j_next], verts_grid[i+1][j]))
            
    bm.faces.new(reversed(verts_grid[0]))  # Base cap
    bm.faces.new(verts_grid[-1])           # Tip cap
    return bm

def generate_leaf_bmesh(
    length=0.45,
    max_width=0.15,
    n_pleats=10,
    pleat_amp=0.010,
    cup_depth=0.018,
    bend_angle_deg=65.0,
    droop_deg=22.0,
    sheath_wrap=1.4,
    n_length=26,
    n_width=25
):
    """
    Generates a pleated, broad lanceolate Veratrum leaf/bract.
    Features accordion-like parallel longitudinal pleats, clasping sheath, and droop.
    """
    bm = bmesh.new()
    grid = []
    
    bend_rad = math.radians(bend_angle_deg)
    droop_rad = math.radians(droop_deg)
    
    # Generate leaf centerline trajectory
    pts = [Vector((0.0, 0.0, 0.0))]
    normals = [Vector((0.0, -1.0, 0.0))]
    binormals = [Vector((1.0, 0.0, 0.0))]
    
    curr_p = Vector((0.0, 0.0, 0.0))
    step_len = length / n_length
    
    for i in range(1, n_length + 1):
        t = i / n_length
        target_angle = bend_rad * (math.sin(t * math.pi * 0.5) ** 1.3)
        if t > 0.55:
            target_angle += droop_rad * ((t - 0.55) / 0.45) ** 1.8
            
        dir_y = math.sin(target_angle)
        dir_z = math.cos(target_angle)
        tangent = Vector((0.0, dir_y, dir_z)).normalized()
        curr_p = curr_p + tangent * step_len
        
        normal = Vector((0.0, -dir_z, dir_y)).normalized()
        binormal = Vector((1.0, 0.0, 0.0))
        
        pts.append(curr_p)
        normals.append(normal)
        binormals.append(binormal)
        
    for i in range(n_length + 1):
        t = i / n_length
        p_center = pts[i]
        norm = normals[i]
        binorm = binormals[i]
        
        # Width profile
        if t < 0.15:
            w_factor = 0.35 + 0.65 * (t / 0.15)
        else:
            t_blade = (t - 0.15) / 0.85
            w_factor = math.sin(math.pi * (1.0 - (t_blade ** 1.3)))
            
        w = max_width * max(0.005, w_factor)
        p_amp = pleat_amp * math.sin(t * math.pi)
        c_depth = cup_depth * math.sin(t * math.pi)
        
        ring = []
        for j in range(n_width):
            u = (j / (n_width - 1)) * 2.0 - 1.0 # [-1, 1]
            
            if t < 0.12:
                # Clasping sheath around stem base
                sheath_factor = 1.0 - (t / 0.12)
                angle = u * (sheath_wrap * 0.5) * (1.0 + sheath_factor * 0.4)
                x_offset = (max_width * 0.45) * math.sin(angle)
                z_offset = (max_width * 0.45) * (1.0 - math.cos(angle))
                z_offset += p_amp * math.cos(u * n_pleats * math.pi)
                pos = p_center + binorm * x_offset + norm * z_offset
            else:
                x_offset = u * (w * 0.5)
                # Accordion pleat formula across leaf width
                z_offset = -c_depth * (1.0 - u * u) + p_amp * math.cos(u * n_pleats * math.pi) * (1.0 - u * u * 0.2)
                pos = p_center + binorm * x_offset + norm * z_offset
                
            ring.append(bm.verts.new(pos))
        grid.append(ring)
        
    # Build quad mesh topology
    for i in range(n_length):
        for j in range(n_width - 1):
            bm.faces.new((grid[i][j], grid[i][j+1], grid[i+1][j+1], grid[i+1][j]))
            
    # Weld sharp tip point
    bmesh.ops.remove_doubles(bm, verts=grid[-1], dist=0.008)
    return bm

def generate_flower_bmesh(scale=0.022, open_factor=0.85):
    """ Generates star-shaped Veratrum flower or compact bud. """
    bm = bmesh.new()
    
    if open_factor < 0.2:
        # Closed teardrop bud
        res = bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=scale * 0.45)
        for v in res['verts']:
            v.co.z = (v.co.z + scale * 0.45) * 1.4
            if v.co.z > scale * 0.45:
                f = 1.0 - 0.45 * ((v.co.z - scale * 0.45) / (scale * 0.45))
                v.co.x *= max(0.1, f)
                v.co.y *= max(0.1, f)
        return bm

    # Open 6-tepal star flower
    center_v = bm.verts.new((0, 0, 0))
    n_tepals = 6
    tepal_len = scale
    tepal_w = scale * 0.36
    
    for i in range(n_tepals):
        angle = (i / n_tepals) * math.pi * 2.0
        dir_x, dir_y = math.cos(angle), math.sin(angle)
        perp_x, perp_y = -dir_y, dir_x
        
        b_l = bm.verts.new((perp_x * tepal_w * 0.2, perp_y * tepal_w * 0.2, scale * 0.05))
        b_r = bm.verts.new((-perp_x * tepal_w * 0.2, -perp_y * tepal_w * 0.2, scale * 0.05))
        
        r_mid = tepal_len * 0.5 * open_factor
        z_mid = scale * 0.15 * (1.0 - open_factor) + scale * 0.08
        m_l = bm.verts.new((dir_x * r_mid + perp_x * tepal_w * 0.5, dir_y * r_mid + perp_y * tepal_w * 0.5, z_mid))
        m_r = bm.verts.new((dir_x * r_mid - perp_x * tepal_w * 0.5, dir_y * r_mid - perp_y * tepal_w * 0.5, z_mid))
        
        r_tip = tepal_len * open_factor
        z_tip = scale * 0.25 * (1.0 - open_factor) + scale * 0.12
        tip = bm.verts.new((dir_x * r_tip, dir_y * r_tip, z_tip))
        
        bm.faces.new((center_v, b_l, m_l, tip))
        bm.faces.new((center_v, tip, m_r, b_r))
        
    # Central stamens
    for i in range(n_tepals):
        angle = (i / n_tepals) * math.pi * 2.0 + (math.pi / n_tepals)
        stamen_r = scale * 0.28 * open_factor
        stamen_h = scale * 0.45
        sx, sy = math.cos(angle) * stamen_r, math.sin(angle) * stamen_r
        
        v_base = bm.verts.new((sx * 0.2, sy * 0.2, scale * 0.05))
        v_head = bm.verts.new((sx * 1.1, sy * 1.1, stamen_h + scale * 0.1))
        v_l = bm.verts.new((sx + perp_x * scale * 0.04, sy + perp_y * scale * 0.04, stamen_h * 0.6))
        v_r = bm.verts.new((sx - perp_x * scale * 0.04, sy - perp_y * scale * 0.04, stamen_h * 0.6))
        bm.faces.new((v_base, v_l, v_head, v_r))

    return bm

def create_panicle_branch_bmesh(length=0.32, base_r=0.010, tip_r=0.003, n_z=14):
    """ Generates ascending lateral panicle branches for upper inflorescence. """
    bm = bmesh.new()
    verts_grid = []
    n_theta = 10
    
    for i in range(n_z + 1):
        t = i / n_z
        z = t * length
        r = base_r * (1.0 - 0.7 * t)
        cy = 0.025 * (t ** 1.8)  # Gentle upward curve
        
        ring = []
        for j in range(n_theta):
            angle = (j / n_theta) * 2.0 * math.pi
            x = r * math.cos(angle)
            y = cy + r * math.sin(angle)
            ring.append(bm.verts.new((x, y, z)))
        verts_grid.append(ring)
        
    for i in range(n_z):
        for j in range(n_theta):
            j_next = (j + 1) % n_theta
            bm.faces.new((verts_grid[i][j], verts_grid[i][j_next], verts_grid[i+1][j_next], verts_grid[i+1][j]))
            
    bm.faces.new(verts_grid[-1])
    return bm

# ---------------------------------------------------------
# Master Assembly Function
# ---------------------------------------------------------
def assemble_veratrum_branch():
    master_bm = bmesh.new()
    golden_angle = math.radians(137.50776)
    
    # 1. Main Central Stalk
    stem_bm = create_stem_bmesh(height=2.2, n_z=70, n_theta=20)
    merge_bmesh(master_bm, stem_bm)
    
    # Stem trajectory helper
    def get_stem_pos(z):
        t = z / 2.2
        r = 0.042 * (1.0 - 0.85 * (t ** 0.85))
        cx = 0.015 * math.sin(t * math.pi * 1.5)
        cy = 0.012 * (1.0 - math.cos(t * math.pi))
        return Vector((cx, cy, z)), r

    # 2. Lower Large Leaves (Basal region: z = 0.06 to 0.48)
    n_base_leaves = 9
    for i in range(n_base_leaves):
        t = i / (n_base_leaves - 1)
        z = 0.06 + 0.42 * (t ** 0.85)
        pos, r_stem = get_stem_pos(z)
        theta = i * golden_angle
        
        l_len = 0.52 - 0.20 * t
        l_width = 0.17 - 0.07 * t
        tilt = math.radians(72.0 - 20.0 * t)
        droop = 26.0 - 8.0 * t
        pleats = 10 if i < 5 else 8
        
        leaf_bm = generate_leaf_bmesh(
            length=l_len,
            max_width=l_width,
            n_pleats=pleats,
            pleat_amp=0.011 - 0.003 * t,
            cup_depth=0.020 - 0.006 * t,
            bend_angle_deg=math.degrees(tilt),
            droop_deg=droop,
            sheath_wrap=1.5 - 0.3 * t,
            n_length=26,
            n_width=25
        )
        
        # Shift attachment origin slightly into stem center
        pos_attach = pos + Vector((r_stem * 0.4 * math.cos(theta), r_stem * 0.4 * math.sin(theta), 0.0))
        mat = get_leaf_transform(pos_attach, theta, tilt)
        merge_bmesh(master_bm, leaf_bm, matrix=mat)

    # 3. Middle Transitional Leaves / Lower Floral Bracts (z = 0.48 to 1.15)
    n_mid_leaves = 16
    for i in range(n_mid_leaves):
        t = i / (n_mid_leaves - 1)
        z = 0.48 + 0.67 * t
        pos, r_stem = get_stem_pos(z)
        theta = (n_base_leaves + i) * golden_angle
        
        l_len = 0.30 - 0.16 * t
        l_width = 0.095 - 0.06 * t
        tilt = math.radians(50.0 - 22.0 * t)
        droop = 16.0 - 10.0 * t
        
        leaf_bm = generate_leaf_bmesh(
            length=l_len,
            max_width=l_width,
            n_pleats=6,
            pleat_amp=0.007 - 0.003 * t,
            cup_depth=0.012 - 0.005 * t,
            bend_angle_deg=math.degrees(tilt),
            droop_deg=droop,
            sheath_wrap=1.1 - 0.3 * t,
            n_length=20,
            n_width=19
        )
        
        pos_attach = pos + Vector((r_stem * 0.5 * math.cos(theta), r_stem * 0.5 * math.sin(theta), 0.0))
        mat = get_leaf_transform(pos_attach, theta, tilt)
        merge_bmesh(master_bm, leaf_bm, matrix=mat)

    # 4. Lateral Panicle Branches (Upper Inflorescence: z = 1.05 to 1.55)
    n_branches = 5
    for i in range(n_branches):
        t_b = i / (n_branches - 1)
        z_b = 1.05 + 0.50 * t_b
        pos_b, r_stem = get_stem_pos(z_b)
        theta_b = i * (2.0 * math.pi / n_branches) + 0.4
        
        br_len = 0.35 - 0.10 * t_b
        branch_bm = create_panicle_branch_bmesh(length=br_len, base_r=r_stem * 0.7, tip_r=0.003, n_z=14)
        
        br_tilt = math.radians(40.0 - 10.0 * t_b)
        mat_br = get_leaf_transform(pos_b, theta_b, br_tilt)
        
        # Attach small bracts and flowers along each lateral branch
        n_br_bracts = 10
        for j in range(n_br_bracts):
            tb = (j + 1) / (n_br_bracts + 1)
            z_loc = tb * br_len
            theta_loc = j * golden_angle
            
            # Small lateral bract
            bract_bm = generate_leaf_bmesh(
                length=0.045 * (1.0 - 0.5 * tb),
                max_width=0.014 * (1.0 - 0.5 * tb),
                n_pleats=4,
                pleat_amp=0.002,
                cup_depth=0.003,
                bend_angle_deg=30.0,
                droop_deg=5.0,
                sheath_wrap=0.8,
                n_length=12,
                n_width=11
            )
            pos_sub = Vector((0.0, 0.0, z_loc))
            mat_sub = get_leaf_transform(pos_sub, theta_loc, math.radians(35.0))
            merge_bmesh(branch_bm, bract_bm, matrix=mat_sub)
            
            # Flower/bud in bract axil
            fl_open = 0.9 if tb < 0.7 else 0.15
            fl_bm = generate_flower_bmesh(scale=0.018 * (1.0 - 0.4 * tb), open_factor=fl_open)
            pos_fl = Vector((0.0, 0.0, z_loc + 0.005))
            mat_fl = get_leaf_transform(pos_fl, theta_loc + 0.2, math.radians(45.0))
            merge_bmesh(branch_bm, fl_bm, matrix=mat_fl)
            
        merge_bmesh(master_bm, branch_bm, matrix=mat_br)

    # 5. Upper Central Inflorescence (Terminal Bracts & Flowers: z = 1.15 to 2.18)
    n_upper_bracts = 45
    for i in range(n_upper_bracts):
        t = i / (n_upper_bracts - 1)
        z = 1.15 + 1.03 * (t ** 0.95)
        pos, r_stem = get_stem_pos(z)
        theta = (n_base_leaves + n_mid_leaves + i) * golden_angle
        
        b_len = 0.11 * (1.0 - 0.78 * t)
        b_width = 0.035 * (1.0 - 0.78 * t)
        tilt = math.radians(35.0 - 18.0 * t)
        
        bract_bm = generate_leaf_bmesh(
            length=b_len,
            max_width=b_width,
            n_pleats=4,
            pleat_amp=0.003 * (1.0 - 0.5 * t),
            cup_depth=0.005 * (1.0 - 0.5 * t),
            bend_angle_deg=math.degrees(tilt),
            droop_deg=8.0 * (1.0 - t),
            sheath_wrap=0.9,
            n_length=14,
            n_width=13
        )
        
        pos_attach = pos + Vector((r_stem * 0.6 * math.cos(theta), r_stem * 0.6 * math.sin(theta), 0.0))
        mat = get_leaf_transform(pos_attach, theta, tilt)
        merge_bmesh(master_bm, bract_bm, matrix=mat)
        
        # Add flower or tight bud in axil
        open_f = 0.85 if t < 0.65 else (0.1 if t > 0.88 else 0.4)
        flower_bm = generate_flower_bmesh(scale=0.022 * (1.0 - 0.5 * t), open_factor=open_f)
        pos_fl = pos_attach + Vector((0.003 * math.cos(theta), 0.003 * math.sin(theta), 0.006))
        mat_fl = get_leaf_transform(pos_fl, theta, tilt + math.radians(15.0))
        merge_bmesh(master_bm, flower_bm, matrix=mat_fl)

    # Enable smooth shading for all faces
    for f in master_bm.faces:
        f.smooth = True

    # 6. Convert Master BMesh into Blender Object
    mesh = bpy.data.meshes.new("Veratrum_Branch_Mesh")
    master_bm.to_mesh(mesh)
    master_bm.free()
    
    obj = bpy.data.objects.new("Veratrum_Branch", mesh)
    bpy.context.collection.objects.link(obj)
    
    # Set active object and transform
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    obj.location = (0, 0, 0)
    
    # Update normals
    mesh.update()
    
    return obj

# Execute procedural generation
veratrum_obj = assemble_veratrum_branch()
