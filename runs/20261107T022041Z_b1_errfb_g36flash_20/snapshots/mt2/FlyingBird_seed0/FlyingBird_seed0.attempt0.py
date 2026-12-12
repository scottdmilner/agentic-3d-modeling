import bpy
import bmesh
import math
from mathutils import Vector

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# 1. MATERIALS SETUP
# ---------------------------------------------------------
def create_materials():
    mats = {}
    
    # White head
    m_head = bpy.data.materials.new(name="Mat_Head_White")
    m_head.use_nodes = True
    b0 = m_head.node_tree.nodes.get("Principled BSDF")
    if b0:
        b0.inputs["Base Color"].default_value = (0.94, 0.94, 0.91, 1.0)
        b0.inputs["Roughness"].default_value = 0.75
    mats['head'] = m_head

    # Hooked beak
    m_beak = bpy.data.materials.new(name="Mat_Beak_Yellow")
    m_beak.use_nodes = True
    b1 = m_beak.node_tree.nodes.get("Principled BSDF")
    if b1:
        b1.inputs["Base Color"].default_value = (0.95, 0.62, 0.05, 1.0)
        b1.inputs["Roughness"].default_value = 0.25
    mats['beak'] = m_beak

    # Eyes
    m_eye = bpy.data.materials.new(name="Mat_Eye_Black")
    m_eye.use_nodes = True
    b2 = m_eye.node_tree.nodes.get("Principled BSDF")
    if b2:
        b2.inputs["Base Color"].default_value = (0.02, 0.02, 0.02, 1.0)
        b2.inputs["Roughness"].default_value = 0.05
    mats['eye'] = m_eye

    # Fluffy gray-white chest
    m_chest = bpy.data.materials.new(name="Mat_Chest_White")
    m_chest.use_nodes = True
    b3 = m_chest.node_tree.nodes.get("Principled BSDF")
    if b3:
        b3.inputs["Base Color"].default_value = (0.84, 0.84, 0.81, 1.0)
        b3.inputs["Roughness"].default_value = 0.85
    mats['chest'] = m_chest

    # Body dark brown
    m_body = bpy.data.materials.new(name="Mat_Body_Dark")
    m_body.use_nodes = True
    b4 = m_body.node_tree.nodes.get("Principled BSDF")
    if b4:
        b4.inputs["Base Color"].default_value = (0.12, 0.07, 0.04, 1.0)
        b4.inputs["Roughness"].default_value = 0.7
    mats['body_dark'] = m_body

    # Wing feathers: Rich dark brown and reddish-brown
    m_feather = bpy.data.materials.new(name="Mat_Feather_Brown")
    m_feather.use_nodes = True
    b5 = m_feather.node_tree.nodes.get("Principled BSDF")
    if b5:
        b5.inputs["Base Color"].default_value = (0.18, 0.08, 0.04, 1.0)
        b5.inputs["Roughness"].default_value = 0.6
    mats['feather_brown'] = m_feather

    # Wingtips & outer primaries: Dark brown-black
    m_tip = bpy.data.materials.new(name="Mat_Feather_DarkTip")
    m_tip.use_nodes = True
    b6 = m_tip.node_tree.nodes.get("Principled BSDF")
    if b6:
        b6.inputs["Base Color"].default_value = (0.04, 0.03, 0.03, 1.0)
        b6.inputs["Roughness"].default_value = 0.55
    mats['feather_darktip'] = m_tip

    # Underwing white
    m_under = bpy.data.materials.new(name="Mat_Feather_UnderWhite")
    m_under.use_nodes = True
    b7 = m_under.node_tree.nodes.get("Principled BSDF")
    if b7:
        b7.inputs["Base Color"].default_value = (0.88, 0.88, 0.85, 1.0)
        b7.inputs["Roughness"].default_value = 0.8
    mats['feather_underwhite'] = m_under

    # Tail feathers
    m_tail = bpy.data.materials.new(name="Mat_Tail_White")
    m_tail.use_nodes = True
    b8 = m_tail.node_tree.nodes.get("Principled BSDF")
    if b8:
        b8.inputs["Base Color"].default_value = (0.92, 0.92, 0.89, 1.0)
        b8.inputs["Roughness"].default_value = 0.65
    mats['tail'] = m_tail

    # Legs & talons
    m_talon = bpy.data.materials.new(name="Mat_Talon_Yellow")
    m_talon.use_nodes = True
    b9 = m_talon.node_tree.nodes.get("Principled BSDF")
    if b9:
        b9.inputs["Base Color"].default_value = (0.85, 0.6, 0.08, 1.0)
        b9.inputs["Roughness"].default_value = 0.3
    mats['talon'] = m_talon

    return mats

mats_dict = create_materials()

# Index mapping for object material slots
# 0: Head, 1: Beak, 2: Eye, 3: Chest, 4: Body Dark,
# 5: Feather Brown, 6: Feather DarkTip, 7: Underwing White, 8: Tail, 9: Talon
mat_keys = ['head', 'beak', 'eye', 'chest', 'body_dark', 'feather_brown', 'feather_darktip', 'feather_underwhite', 'tail', 'talon']

# ---------------------------------------------------------
# 2. BMESH GEOMETRY BUILDER
# ---------------------------------------------------------
bm = bmesh.new()

# Helper: Add parametric feather
def add_feather(bm, pos, dir_vec, up_vec, length, width, mat_idx, notch=False, side_sign=1, curve=0.06):
    dir_v = dir_vec.normalized()
    up_v = up_vec.normalized()
    side_v = dir_v.cross(up_v).normalized()
    
    rows = 8
    cols = 5
    verts_grid = []
    
    for r in range(rows):
        t = r / (rows - 1)
        # Profile width along feather shaft
        if t < 0.15:
            w_factor = t / 0.15 * 0.5 + 0.1
        elif t < 0.7:
            w_factor = 0.6 + 0.4 * math.sin((t - 0.15) / 0.55 * (math.pi / 2))
        else:
            w_factor = math.cos((t - 0.7) / 0.3 * (math.pi / 2))
            
        row_verts = []
        for c in range(cols):
            c_factor = (c - 2) / 2.0  # -1 to 1
            
            w_local = width * w_factor
            # Apply emargination/notch to outer primary feather edge
            if notch and t > 0.5:
                if (side_sign > 0 and c_factor < 0) or (side_sign < 0 and c_factor > 0):
                    w_local *= 0.55
                
            offset_side = side_v * (c_factor * w_local * 0.5)
            offset_dir = dir_v * (t * length)
            
            camber = (0.015 * (1.0 - c_factor**2)) if c != 2 else 0.025
            drop = -curve * (t ** 1.7)
            offset_up = up_v * (drop + camber)
            
            v_pos = pos + offset_dir + offset_side + offset_up
            v = bm.verts.new(v_pos)
            row_verts.append(v)
        verts_grid.append(row_verts)
        
    for r in range(rows - 1):
        for c in range(cols - 1):
            v1 = verts_grid[r][c]
            v2 = verts_grid[r][c+1]
            v3 = verts_grid[r+1][c+1]
            v4 = verts_grid[r+1][c]
            f = bm.faces.new((v1, v2, v3, v4))
            f.material_index = mat_idx

# ---------------------------------------------------------
# 3. HEAD, BEAK & EYES
# ---------------------------------------------------------
# Head Sphere
head_center = Vector((0.0, 1.25, 0.22))
head_mesh = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.34)
for v in head_mesh['verts']:
    # Shape into an aquiline head
    rel = v.co - Vector((0, 0, 0))
    v.co.x *= 0.85
    v.co.y *= 1.18
    v.co.z *= 0.92
    v.co += head_center
for f in head_mesh['verts'][0].link_faces:
    f.material_index = 0

# Hooked Beak
beak_rings = 8
beak_ring_verts = []
for r in range(beak_rings):
    t = r / (beak_rings - 1)
    y = 1.48 + t * 0.42
    z = 0.22 - (t ** 2.1) * 0.35
    rx = 0.14 * (1.0 - t ** 1.3) + 0.005
    rz = 0.18 * (1.0 - t ** 1.1) + 0.005
    
    ring = []
    num_pts = 10
    for i in range(num_pts):
        angle = i / num_pts * 2 * math.pi
        px = math.cos(angle) * rx
        pz = math.sin(angle) * rz
        v = bm.verts.new((px, y, z + pz))
        ring.append(v)
    beak_ring_verts.append(ring)

for r in range(beak_rings - 1):
    for i in range(num_pts):
        v1 = beak_ring_verts[r][i]
        v2 = beak_ring_verts[r][(i+1)%num_pts]
        v3 = beak_ring_verts[r+1][(i+1)%num_pts]
        v4 = beak_ring_verts[r+1][i]
        f = bm.faces.new((v1, v2, v3, v4))
        f.material_index = 1

# Beak tip seal
tip_v = bm.verts.new((0.0, 1.90, -0.13))
for i in range(num_pts):
    v1 = beak_ring_verts[-1][i]
    v2 = beak_ring_verts[-1][(i+1)%num_pts]
    f = bm.faces.new((v1, v2, tip_v))
    f.material_index = 1

# Eyes
for eye_side in [-1, 1]:
    eye_pos = Vector((eye_side * 0.22, 1.36, 0.28))
    eye_mesh = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.06)
    for v in eye_mesh['verts']:
        v.co += eye_pos
        for f in v.link_faces:
            f.material_index = 2

# ---------------------------------------------------------
# 4. TORSO / BODY
# ---------------------------------------------------------
body_rings = 14
pts_per_ring = 12
body_ring_verts = []

for r in range(body_rings):
    t = r / (body_rings - 1)
    y = 1.15 - t * 2.3  # Y from +1.15 to -1.15
    
    # Body radius profile (compact aerodynamic raptor shape)
    if t < 0.3:
        rad_factor = math.sin((t / 0.3) * (math.pi / 2))
    else:
        rad_factor = math.cos(((t - 0.3) / 0.7) * (math.pi / 2))
        
    rx = (0.2 + 0.32 * rad_factor)
    rz = (0.18 + 0.30 * rad_factor)
    
    # Fluffy chest bulge on underside
    z_shift = 0.08
    if 0.15 < t < 0.6:
        chest_bulge = math.sin((t - 0.15) / 0.45 * math.pi) * 0.18
        rz += chest_bulge * 0.5
        z_shift -= chest_bulge * 0.5
        
    ring = []
    for i in range(pts_per_ring):
        angle = i / pts_per_ring * 2 * math.pi
        px = math.cos(angle) * rx
        pz = math.sin(angle) * rz + z_shift
        v = bm.verts.new((px, y, pz))
        ring.append(v)
    body_ring_verts.append(ring)

for r in range(body_rings - 1):
    for i in range(pts_per_ring):
        v1 = body_ring_verts[r][i]
        v2 = body_ring_verts[r][(i+1)%pts_per_ring]
        v3 = body_ring_verts[r+1][(i+1)%pts_per_ring]
        v4 = body_ring_verts[r+1][i]
        f = bm.faces.new((v1, v2, v3, v4))
        
        # Color distribution: Gray-white fluffy chest underneath, Dark brown on top/back
        avg_z = (v1.co.z + v2.co.z + v3.co.z + v4.co.z) / 4.0
        avg_y = (v1.co.y + v2.co.y + v3.co.y + v4.co.y) / 4.0
        if avg_z < 0.05 and avg_y > -0.4:
            f.material_index = 3 # Gray-white chest
        else:
            f.material_index = 4 # Dark brown body

# ---------------------------------------------------------
# 5. LEGS & TALONS
# ---------------------------------------------------------
for side in [-1, 1]:
    thigh_base = Vector((side * 0.2, -0.65, -0.15))
    thigh_mesh = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.12)
    for v in thigh_mesh['verts']:
        v.co.y *= 1.4
        v.co += thigh_base
        for f in v.link_faces:
            f.material_index = 3
            
    # Tucked talons
    talon_base = thigh_base + Vector((0, -0.2, -0.08))
    talon_mesh = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.07)
    for v in talon_mesh['verts']:
        v.co += talon_base
        for f in v.link_faces:
            f.material_index = 9

# ---------------------------------------------------------
# 6. WINGS (EXTENDED HORIZONTAL SOARING POSE)
# ---------------------------------------------------------
# Both left (-X) and right (+X) wings
for side in [-1, 1]:
    p_shoulder = Vector((side * 0.35, 0.25, 0.08))
    p_elbow    = Vector((side * 1.45, 0.12, 0.12))
    p_wrist    = Vector((side * 2.75, -0.05, 0.16))
    p_tip      = Vector((side * 4.40, -0.45, 0.22))

    # --- Structural Wing Arm Core ---
    arm_pts = [p_shoulder, p_elbow, p_wrist, p_tip]
    arm_rings = []
    for k, pt in enumerate(arm_pts):
        rad = 0.14 * (1.0 - k / 3.5)
        ring = []
        for i in range(8):
            ang = i / 8.0 * 2 * math.pi
            v = bm.verts.new((pt.x + math.sin(ang)*rad*0.5, pt.y + math.cos(ang)*rad, pt.z + math.sin(ang)*rad*0.4))
            ring.append(v)
        arm_rings.append(ring)
        
    for k in range(len(arm_pts) - 1):
        for i in range(8):
            v1 = arm_rings[k][i]
            v2 = arm_rings[k][(i+1)%8]
            v3 = arm_rings[k+1][(i+1)%8]
            v4 = arm_rings[k+1][i]
            f = bm.faces.new((v1, v2, v3, v4))
            f.material_index = 4

    # --- 1. Primary Feathers (P1 to P10 at wingtips) ---
    num_primaries = 10
    for i in range(num_primaries):
        t = i / (num_primaries - 1)
        pos = p_wrist.lerp(p_tip, t)
        
        # Splaying finger effect at outer wingtip
        if i >= 5:
            # Outer primaries fan out dynamically
            fan_factor = (i - 4) / 5.0
            dir_x = side * (0.15 + 0.65 * fan_factor)
            dir_y = -(1.0 - 0.4 * fan_factor)
            dir_z = -0.05 + 0.08 * fan_factor
            dir_vec = Vector((dir_x, dir_y, dir_z))
            length = 1.45 + 0.35 * math.sin(fan_factor * math.pi / 2)
            notch = True
            mat_idx = 6 # Dark brown-black tip
        else:
            dir_vec = Vector((side * 0.1, -0.98, -0.04))
            length = 1.25 + 0.2 * t
            notch = False
            mat_idx = 5 # Rich dark brown
            
        up_vec = Vector((0, 0, 1))
        
        # Upper surface primary
        add_feather(bm, pos, dir_vec, up_vec, length, 0.24, mat_idx, notch=notch, side_sign=side)
        
        # Lower surface primary (Underwing gradient to dark tips)
        under_pos = pos - Vector((0, 0, 0.03))
        under_mat = 6 if abs(pos.x) > 3.0 else (5 if abs(pos.x) > 1.9 else 7)
        add_feather(bm, under_pos, dir_vec, Vector((0, 0, -1)), length * 0.96, 0.23, under_mat, notch=notch, side_sign=side)

    # --- 2. Secondary Feathers (S1 to S14 along forearm) ---
    num_secondaries = 14
    for j in range(num_secondaries):
        t = j / (num_secondaries - 1)
        pos = p_elbow.lerp(p_wrist, t)
        dir_vec = Vector((side * 0.06, -0.99, -0.03))
        up_vec = Vector((0, 0, 1))
        length = 1.15 + 0.15 * math.sin(t * math.pi)
        
        # Upper secondary
        add_feather(bm, pos, dir_vec, up_vec, length, 0.25, 5, side_sign=side)
        
        # Underwing secondary
        under_pos = pos - Vector((0, 0, 0.03))
        under_mat = 7 if abs(pos.x) < 1.9 else 5
        add_feather(bm, under_pos, dir_vec, Vector((0, 0, -1)), length * 0.95, 0.24, under_mat, side_sign=side)

    # --- 3. Tertial Feathers (Inner arm near body) ---
    num_tertials = 6
    for k in range(num_tertials):
        t = k / (num_tertials - 1)
        pos = p_shoulder.lerp(p_elbow, t)
        dir_vec = Vector((-side * 0.12, -0.98, -0.02))
        length = 1.0 + 0.2 * (1.0 - t)
        add_feather(bm, pos, dir_vec, Vector((0, 0, 1)), length, 0.24, 5, side_sign=side)

    # --- 4. Upper Wing Coverts (Layered rows of smaller feathers) ---
    # Greater Coverts
    for j in range(16):
        t = j / 15.0
        pos = p_shoulder.lerp(p_tip, t * 0.85) + Vector((0, 0.12, 0.03))
        dir_vec = Vector((side * 0.08, -0.96, -0.02))
        add_feather(bm, pos, dir_vec, Vector((0, 0, 1)), 0.7, 0.20, 5, side_sign=side)

    # Medium & Lesser Coverts
    for row in range(2):
        y_off = 0.18 + row * 0.10
        z_off = 0.04 + row * 0.02
        for j in range(18):
            t = j / 17.0
            pos = p_shoulder.lerp(p_wrist, t) + Vector((0, y_off, z_off))
            dir_vec = Vector((side * 0.05, -0.95, 0.01))
            add_feather(bm, pos, dir_vec, Vector((0, 0, 1)), 0.45 - row * 0.1, 0.18, 5, side_sign=side)

    # --- 5. Underwing Coverts (White near body -> Brown -> Dark Brown-Black at tips) ---
    for j in range(20):
        t = j / 19.0
        pos = p_shoulder.lerp(p_tip, t * 0.88) + Vector((0, 0.10, -0.04))
        dir_vec = Vector((side * 0.08, -0.95, -0.05))
        
        abs_x = abs(pos.x)
        if abs_x < 1.8:
            uw_mat = 7 # White underwing near body
        elif abs_x < 2.8:
            uw_mat = 5 # Brown transition
        else:
            uw_mat = 6 # Dark brown-black wingtip
            
        add_feather(bm, pos, dir_vec, Vector((0, 0, -1)), 0.65, 0.21, uw_mat, side_sign=side)

# ---------------------------------------------------------
# 7. TAIL FEATHERS (RECTRICES)
# ---------------------------------------------------------
tail_origin = Vector((0.0, -1.15, 0.04))
num_tail_feathers = 12

for i in range(num_tail_feathers):
    t = i / (num_tail_feathers - 1)
    angle_deg = -30.0 + t * 60.0  # Wide fan shape
    rad = math.radians(angle_deg)
    
    dir_vec = Vector((math.sin(rad), -math.cos(rad), -0.03))
    up_vec = Vector((0, 0, 1))
    length = 1.55 - 0.1 * abs(t - 0.5)
    
    add_feather(bm, tail_origin, dir_vec, up_vec, length, 0.26, 8, curve=0.04)

# ---------------------------------------------------------
# 8. CONVERT TO BLENDER OBJECT & APPLY MATERIALS
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("Eagle_Mesh")
bm.to_mesh(mesh)
bm.free()

eagle_obj = bpy.data.objects.new("Eagle_In_Flight", mesh)
bpy.context.scene.collection.objects.link(eagle_obj)

# Add all material slots
for key in mat_keys:
    eagle_obj.data.materials.append(mats_dict[key])

# Smooth shading across all faces
for poly in eagle_obj.data.polygons:
    poly.use_smooth = True

# Center object in scene
eagle_obj.location = Vector((0, 0, 0))
bpy.context.view_layer.objects.active = eagle_obj
eagle_obj.select_set(True)
