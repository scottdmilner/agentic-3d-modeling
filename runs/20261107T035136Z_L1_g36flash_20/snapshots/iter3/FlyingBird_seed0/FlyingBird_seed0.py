import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

# 1. Clear default scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# 2. Material Setup
def create_materials():
    mats = []
    
    # Mat 0: White (Head & Tail Rectrices)
    m_white = bpy.data.materials.new(name="Mat_White")
    m_white.use_nodes = True
    bsdf = m_white.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.92, 0.93, 0.95, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.45
    mats.append(m_white)

    # Mat 1: Gray-White Fluffy Chest
    m_chest = bpy.data.materials.new(name="Mat_Chest_Gray")
    m_chest.use_nodes = True
    bsdf = m_chest.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.80, 0.82, 0.85, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.65
    mats.append(m_chest)

    # Mat 2: Dark Brown Feathers & Back
    m_dbrown = bpy.data.materials.new(name="Mat_DarkBrown")
    m_dbrown.use_nodes = True
    bsdf = m_dbrown.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.12, 0.07, 0.04, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.40
    mats.append(m_dbrown)

    # Mat 3: Reddish-Brown Feathers
    m_rbrown = bpy.data.materials.new(name="Mat_RedBrown")
    m_rbrown.use_nodes = True
    bsdf = m_rbrown.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.24, 0.10, 0.04, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.40
    mats.append(m_rbrown)

    # Mat 4: Wingtip Black
    m_black = bpy.data.materials.new(name="Mat_WingtipBlack")
    m_black.use_nodes = True
    bsdf = m_black.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.04, 0.03, 0.03, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.35
    mats.append(m_black)

    # Mat 5: Yellow Beak & Feet
    m_beak = bpy.data.materials.new(name="Mat_BeakYellow")
    m_beak.use_nodes = True
    bsdf = m_beak.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.95, 0.65, 0.05, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.25
    mats.append(m_beak)

    # Mat 6: Eye
    m_eye = bpy.data.materials.new(name="Mat_Eye")
    m_eye.use_nodes = True
    bsdf = m_eye.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.02, 0.02, 0.02, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.10
    mats.append(m_eye)

    return mats

materials = create_materials()

# Material Indices
MAT_WHITE = 0
MAT_CHEST = 1
MAT_DARK_BROWN = 2
MAT_RED_BROWN = 3
MAT_BLACK = 4
MAT_YELLOW = 5
MAT_EYE = 6

# 3. Procedural Feather Pair Generator (Exact Symmetry)
def add_feather_pair(bm, M_left, length, width, notch=False, camber=0.03, mat_idx=MAT_DARK_BROWN):
    """
    Constructs 3D feather geometry in BM, creating both left and right symmetric feathers.
    M_left is the transformation matrix for the left feather (located at +X).
    The right feather is constructed by mirroring X coordinates with reversed face winding.
    """
    segments = 8
    thickness = 0.003
    
    top_l = []
    bot_l = []
    
    for i in range(segments + 1):
        t = i / segments
        y = t * length
        
        # Feather profile curve along length
        if t < 0.1:
            w = width * (t / 0.1)
        elif t > 0.75:
            w = width * math.sin((1.0 - t) / 0.25 * (math.pi / 2))
        else:
            w = width

        w_left = w * 0.48
        w_right = w * 0.52

        # Primary feather notch (emargination) on outer vane
        if notch and t > 0.45:
            factor = (t - 0.45) / 0.55
            w_right *= (1.0 - factor * 0.60)

        z_center = camber * math.sin(t * math.pi)
        z_edge = z_center - camber * 0.4 * math.sin(t * math.pi)

        p_ct = Vector((0, y, z_center + thickness))
        p_lt = Vector((-w_left, y - w*0.08, z_edge + thickness))
        p_rt = Vector((w_right, y - w*0.08, z_edge + thickness))

        p_cb = Vector((0, y, z_center - thickness))
        p_lb = Vector((-w_left, y - w*0.08, z_edge - thickness))
        p_rb = Vector((w_right, y - w*0.08, z_edge - thickness))

        v_lt = bm.verts.new(M_left @ p_lt)
        v_ct = bm.verts.new(M_left @ p_ct)
        v_rt = bm.verts.new(M_left @ p_rt)

        v_lb = bm.verts.new(M_left @ p_lb)
        v_cb = bm.verts.new(M_left @ p_cb)
        v_rb = bm.verts.new(M_left @ p_rb)

        top_l.append((v_lt, v_ct, v_rt))
        bot_l.append((v_lb, v_cb, v_rb))

    # Mirror vertices for right wing (negated X coordinate)
    top_r = []
    bot_r = []
    for i in range(segments + 1):
        lt_l, ct_l, rt_l = top_l[i]
        lb_l, cb_l, rb_l = bot_l[i]

        lt_r = bm.verts.new((-lt_l.co.x, lt_l.co.y, lt_l.co.z))
        ct_r = bm.verts.new((-ct_l.co.x, ct_l.co.y, ct_l.co.z))
        rt_r = bm.verts.new((-rt_l.co.x, rt_l.co.y, rt_l.co.z))

        lb_r = bm.verts.new((-lb_l.co.x, lb_l.co.y, lb_l.co.z))
        cb_r = bm.verts.new((-cb_l.co.x, cb_l.co.y, cb_l.co.z))
        rb_r = bm.verts.new((-rb_l.co.x, rb_l.co.y, rb_l.co.z))

        top_r.append((lt_r, ct_r, rt_r))
        bot_r.append((lb_r, cb_r, rb_r))

    # Construct solid quad faces for Left Feather
    for i in range(segments):
        lt1, ct1, rt1 = top_l[i]
        lt2, ct2, rt2 = top_l[i+1]
        lb1, cb1, rb1 = bot_l[i]
        lb2, cb2, rb2 = bot_l[i+1]

        f1 = bm.faces.new([lt1, ct1, ct2, lt2])
        f2 = bm.faces.new([ct1, rt1, rt2, ct2])
        f3 = bm.faces.new([lb2, cb2, cb1, lb1])
        f4 = bm.faces.new([cb2, rb2, rb1, cb1])
        f5 = bm.faces.new([lt1, lt2, lb2, lb1])
        f6 = bm.faces.new([rt2, rt1, rb1, rb2])

        for f in (f1, f2, f3, f4, f5, f6):
            f.material_index = mat_idx

    # Construct solid quad faces for Right Feather (reversed winding for correct normals)
    for i in range(segments):
        lt1, ct1, rt1 = top_r[i]
        lt2, ct2, rt2 = top_r[i+1]
        lb1, cb1, rb1 = bot_r[i]
        lb2, cb2, rb2 = bot_r[i+1]

        f1 = bm.faces.new([lt2, ct2, ct1, lt1])
        f2 = bm.faces.new([ct2, rt2, rt1, ct1])
        f3 = bm.faces.new([lb1, cb1, cb2, lb2])
        f4 = bm.faces.new([cb1, rb1, rb2, cb2])
        f5 = bm.faces.new([lb1, lb2, lt2, lt1])
        f6 = bm.faces.new([rb2, rb1, rt1, rt2])

        for f in (f1, f2, f3, f4, f5, f6):
            f.material_index = mat_idx

def make_transform(pos, rot_deg):
    loc = Vector(pos)
    rot = Euler((math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(rot_deg[2])))
    return Matrix.Translation(loc) @ rot.to_matrix().to_4x4()

# 4. Smooth Body & Head Trunk Construction
def build_smooth_body_trunk(bm):
    """Generates a smooth, continuous 3D body trunk with organic transitions from beak to tail."""
    stations = [
        # (y, center_z, rx, rz_top, rz_bot, mat_idx)
        (1.15, -0.06, 0.015, 0.015, 0.015, MAT_YELLOW),   # Beak tip hook
        (1.08, -0.01, 0.040, 0.040, 0.045, MAT_YELLOW),   # Beak curve
        (0.96,  0.03, 0.075, 0.070, 0.065, MAT_YELLOW),   # Cere / Beak base
        (0.85,  0.07, 0.150, 0.140, 0.130, MAT_WHITE),    # Head front
        (0.72,  0.09, 0.190, 0.175, 0.150, MAT_WHITE),    # Crown / Eyes
        (0.55,  0.06, 0.180, 0.170, 0.170, MAT_WHITE),    # Neck / Nape
        (0.38,  0.02, 0.250, 0.210, 0.240, MAT_CHEST),    # Upper Chest / Shoulders
        (0.18, -0.02, 0.320, 0.230, 0.300, MAT_CHEST),    # Mid Chest (broad raptor keel)
        (-0.05,-0.04, 0.300, 0.220, 0.280, MAT_CHEST),    # Lower Chest / Abdomen
        (-0.25,-0.04, 0.260, 0.200, 0.240, MAT_CHEST),    # Belly
        (-0.45,-0.03, 0.190, 0.170, 0.180, MAT_DARK_BROWN),# Rump / Flanks
        (-0.62,-0.02, 0.110, 0.110, 0.110, MAT_DARK_BROWN) # Tail base
    ]

    # Interpolate stations for smooth surface along Y
    n_sub = 28
    ring_verts = []
    radial_segs = 24

    for r in range(n_sub):
        t_global = r / (n_sub - 1)
        # Find station interval
        st_idx = int(t_global * (len(stations) - 1))
        st_idx = min(st_idx, len(stations) - 2)
        st0 = stations[st_idx]
        st1 = stations[st_idx + 1]
        
        t_local = (t_global * (len(stations) - 1)) - st_idx
        # Smooth step interpolation
        t_smooth = t_local * t_local * (3.0 - 2.0 * t_local)

        y = st0[0] + (st1[0] - st0[0]) * t_smooth
        cz = st0[1] + (st1[1] - st0[1]) * t_smooth
        rx = st0[2] + (st1[2] - st0[2]) * t_smooth
        rz_top = st0[3] + (st1[3] - st0[3]) * t_smooth
        rz_bot = st0[4] + (st1[4] - st0[4]) * t_smooth
        mat_idx = st0[5] if t_local < 0.5 else st1[5]

        ring = []
        for s in range(radial_segs):
            angle = (s / radial_segs) * 2.0 * math.pi
            sin_a = math.sin(angle)
            cos_a = math.cos(angle)

            vx = rx * sin_a
            vz = cz + (rz_top * cos_a if cos_a >= 0 else rz_bot * cos_a)
            vy = y

            v = bm.verts.new((vx, vy, vz))
            ring.append((v, cos_a, mat_idx))

        ring_verts.append(ring)

    # Build quad faces between adjacent rings
    for r in range(n_sub - 1):
        ring1 = ring_verts[r]
        ring2 = ring_verts[r+1]

        for s in range(radial_segs):
            s_next = (s + 1) % radial_segs
            
            v1, cos1, m1 = ring1[s]
            v2, _, _     = ring1[s_next]
            v3, _, _     = ring2[s_next]
            v4, _, m2    = ring2[s]

            face = bm.faces.new([v1, v2, v3, v4])
            
            # Determine face material based on position (Chest vs Back)
            y_pos = (v1.co.y + v4.co.y) * 0.5
            z_pos = (v1.co.z + v4.co.z) * 0.5
            
            if y_pos >= 0.88:
                face.material_index = MAT_YELLOW # Beak
            elif y_pos >= 0.52:
                face.material_index = MAT_WHITE # Head / Neck
            elif z_pos < 0.0:
                face.material_index = MAT_CHEST # Fluffy Chest / Belly
            else:
                face.material_index = MAT_DARK_BROWN # Back / Mantle

# 5. Eyes and Brow Ridge
def build_head_details(bm):
    # Brow Ridges
    for side in [-1, 1]:
        M_brow = make_transform((side * 0.12, 0.78, 0.16), (-12, side * 15, side * 10))
        for i in range(4):
            t = i / 3.0
            p = M_brow @ Vector((0, t * 0.12, 0))
            v = bm.verts.new(p)

    # Eye Spheres
    for side in [-1, 1]:
        eye_center = Vector((side * 0.135, 0.72, 0.10))
        radius = 0.038
        
        # Simple geodesic octahedron for smooth eye shape
        eye_verts = []
        for angle_deg in range(0, 360, 45):
            rad = math.radians(angle_deg)
            for z_deg in [-45, 0, 45]:
                z_rad = math.radians(z_deg)
                x = eye_center.x + radius * math.cos(rad) * math.cos(z_rad)
                y = eye_center.y + radius * math.sin(rad) * math.cos(z_rad)
                z = eye_center.z + radius * math.sin(z_rad)
                v = bm.verts.new((x, y, z))
                eye_verts.append(v)

# 6. Tail Assembly (Symmetric Fanned Rectrices)
def build_tail_assembly(bm):
    num_pairs = 6
    fan_angle_max = 32.0 # Total 64 deg fan spread

    for i in range(num_pairs):
        t = i / (num_pairs - 1)
        angle_deg = 2.0 + t * (fan_angle_max - 2.0)
        length = 0.96 - 0.08 * (t ** 1.5)
        
        # Left side feather of pair
        pos = Vector((0.03 + t * 0.06, -0.58, -0.02 + t * 0.01))
        M = make_transform(pos, (4.0, -t * 4.0, 180.0 + angle_deg))
        
        add_feather_pair(bm, M, length=length, width=0.17, camber=0.02, mat_idx=MAT_WHITE)

    # Upper Tail Coverts
    for i in range(4):
        t = i / 3.0
        pos = Vector((0.02 + t * 0.08, -0.55, 0.02))
        M = make_transform(pos, (-5.0, 0, 180.0 + t * 18.0))
        add_feather_pair(bm, M, length=0.42, width=0.14, camber=0.01, mat_idx=MAT_DARK_BROWN)

# 7. Wing Assembly (Symmetric Left & Right Wings)
def build_wing_assembly(bm):
    # --- SECONDARIES (Trailing edge, forearm) ---
    num_sec = 14
    for i in range(num_sec):
        t = i / (num_sec - 1)
        x = 0.28 + t * (1.45 - 0.28)
        y = 0.14 - t * 0.08
        z = 0.01 + t * 0.04
        
        rot_z = -96.0 + t * 14.0
        length = 0.82 + 0.08 * math.sin(t * math.pi)
        
        M = make_transform((x, y, z), (4.0, -3.0, rot_z))
        mat = MAT_RED_BROWN if (i % 2 == 0) else MAT_DARK_BROWN
        
        add_feather_pair(bm, M, length=length, width=0.155, camber=0.03, mat_idx=mat)

    # --- PRIMARIES (Outer trailing edge & slotted wingtips) ---
    num_prim = 10
    for i in range(num_prim):
        t = i / (num_prim - 1)
        x = 1.48 + t * (2.42 - 1.48)
        y = 0.06 - t * 0.24
        z = 0.05 + t * 0.07

        rot_z = -82.0 + t * (-42.0)
        notch = (i >= 4) # Outer slotted primaries characteristic of raptors
        length = 0.88 + t * 0.46 - (0.16 * (t ** 2))
        
        M = make_transform((x, y, z), (6.0, -5.0, rot_z))
        
        # Color gradient: Red-brown -> Dark brown -> Black wingtips
        if i >= 6:
            mat = MAT_BLACK
        elif i >= 3:
            mat = MAT_DARK_BROWN
        else:
            mat = MAT_RED_BROWN
        
        add_feather_pair(bm, M, length=length, width=0.16 - t*0.02, notch=notch, camber=0.04, mat_idx=mat)

    # --- GREATER UPPER COVERTS ---
    for i in range(16):
        t = i / 15.0
        x = 0.30 + t * (2.15 - 0.30)
        y = 0.15 - t * 0.13 + 0.04
        z = 0.03 + t * 0.05

        rot_z = -92.0 + t * (-26.0)
        length = 0.44 - t * 0.09
        
        M = make_transform((x, y, z), (5.0, -3.0, rot_z))
        mat = MAT_RED_BROWN if t < 0.6 else MAT_DARK_BROWN
        
        add_feather_pair(bm, M, length=length, width=0.125, camber=0.02, mat_idx=mat)

    # --- LESSER UPPER COVERTS (2 Rows) ---
    for row in range(2):
        y_off = 0.08 + row * 0.06
        z_off = 0.04 + row * 0.02
        for i in range(14):
            t = i / 13.0
            x = 0.28 + t * (1.85 - 0.28)
            y = 0.15 - t * 0.10 + y_off
            z = 0.02 + z_off

            rot_z = -90.0 + t * (-22.0)
            length = 0.28 - row * 0.06
            
            M = make_transform((x, y, z), (6.0, 0, rot_z))
            
            add_feather_pair(bm, M, length=length, width=0.105, camber=0.01, mat_idx=MAT_DARK_BROWN)

    # --- UNDERWING COVERTS (White near body -> dark brown-black at wingtips) ---
    for i in range(15):
        t = i / 14.0
        x = 0.26 + t * (2.10 - 0.26)
        y = 0.14 - t * 0.10 + 0.03
        z = -0.035

        rot_z = -94.0 + t * (-24.0)
        length = 0.40 - t * 0.06
        
        M = make_transform((x, y, z), (-6.0, 0, rot_z))

        # Color transition under wing: White/Chest -> Red-Brown -> Dark Brown -> Black
        if t < 0.28:
            mat = MAT_CHEST
        elif t < 0.58:
            mat = MAT_RED_BROWN
        elif t < 0.82:
            mat = MAT_DARK_BROWN
        else:
            mat = MAT_BLACK

        add_feather_pair(bm, M, length=length, width=0.12, camber=-0.02, mat_idx=mat)

# 8. Main Mesh Construction Sequence
bm_final = bmesh.new()

# Construct all components directly into single BMesh
build_smooth_body_trunk(bm_final)
build_head_details(bm_final)
build_tail_assembly(bm_final)
build_wing_assembly(bm_final)

# Create Object and Mesh
bird_mesh = bpy.data.meshes.new("Soaring_Raptor_Mesh")
bm_final.to_mesh(bird_mesh)
bm_final.free()

bird_obj = bpy.data.objects.new("Soaring_Raptor", bird_mesh)
bpy.context.collection.objects.link(bird_obj)

# Assign Materials
for mat in materials:
    bird_obj.data.materials.append(mat)

# Enable Smooth Shading across all polygons
for poly in bird_obj.data.polygons:
    poly.use_smooth = True

# Center Object Geometry to Origin
bpy.ops.object.select_all(action='DESELECT')
bird_obj.select_set(True)
bpy.context.view_layer.objects.active = bird_obj
bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
bird_obj.location = (0, 0, 0)
