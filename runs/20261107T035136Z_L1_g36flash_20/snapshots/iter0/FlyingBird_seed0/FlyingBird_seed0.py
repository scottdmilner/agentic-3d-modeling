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
    mats = {}
    
    # White Head & Tail
    m_white = bpy.data.materials.new(name="Mat_White")
    m_white.use_nodes = True
    bsdf = m_white.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.92, 0.93, 0.95, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.45
    mats['white'] = m_white

    # Gray-White Fluffy Chest
    m_chest = bpy.data.materials.new(name="Mat_Chest_Gray")
    m_chest.use_nodes = True
    bsdf = m_chest.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.80, 0.82, 0.85, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.65
    mats['chest'] = m_chest

    # Dark Brown Wing Feathers
    m_dbrown = bpy.data.materials.new(name="Mat_DarkBrown")
    m_dbrown.use_nodes = True
    bsdf = m_dbrown.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.12, 0.07, 0.04, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.40
    mats['dark_brown'] = m_dbrown

    # Reddish-Brown Feathers
    m_rbrown = bpy.data.materials.new(name="Mat_RedBrown")
    m_rbrown.use_nodes = True
    bsdf = m_rbrown.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.24, 0.10, 0.04, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.40
    mats['red_brown'] = m_rbrown

    # Wingtip Black-Brown
    m_black = bpy.data.materials.new(name="Mat_WingtipBlack")
    m_black.use_nodes = True
    bsdf = m_black.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.04, 0.03, 0.03, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.35
    mats['wingtip_black'] = m_black

    # Yellow Beak & Feet
    m_beak = bpy.data.materials.new(name="Mat_BeakYellow")
    m_beak.use_nodes = True
    bsdf = m_beak.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.95, 0.65, 0.05, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.25
    mats['yellow'] = m_beak

    # Dark Eye
    m_eye = bpy.data.materials.new(name="Mat_Eye")
    m_eye.use_nodes = True
    bsdf = m_eye.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.02, 0.02, 0.02, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.10
    mats['eye'] = m_eye

    return mats

mats = create_materials()

# 3. Parametric Feather Generator (Solid 3D Geometry)
def build_feather_mesh(name, length=1.0, width=0.2, notch=False, camber=0.03):
    """Generates 3D feather geometry with camber curve and slotted wingtip notch."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()

    segments = 8
    v_top = []
    v_bot = []
    thickness = 0.003

    for i in range(segments + 1):
        t = i / segments
        y = t * length
        
        # Feather width profile along length
        if t < 0.1:
            w = width * (t / 0.1)
        elif t > 0.75:
            w = width * math.sin((1.0 - t) / 0.25 * (math.pi / 2))
        else:
            w = width

        w_left = w * 0.48
        w_right = w * 0.52

        # Primary feather notch (emargination) on outer vane
        if notch and t > 0.5:
            factor = (t - 0.5) / 0.5
            w_right *= (1.0 - factor * 0.55)

        z_center = camber * math.sin(t * math.pi)
        z_edge = z_center - camber * 0.5 * math.sin(t * math.pi)

        # Top layer
        vc_t = bm.verts.new((0, y, z_center + thickness))
        vl_t = bm.verts.new((-w_left, y - w*0.1, z_edge + thickness))
        vr_t = bm.verts.new((w_right, y - w*0.1, z_edge + thickness))

        # Bottom layer
        vc_b = bm.verts.new((0, y, z_center - thickness))
        vl_b = bm.verts.new((-w_left, y - w*0.1, z_edge - thickness))
        vr_b = bm.verts.new((w_right, y - w*0.1, z_edge - thickness))

        v_top.append((vl_t, vc_t, vr_t))
        v_bot.append((vl_b, cb := vc_b, vr_b))

    # Construct quad mesh faces for solid volume
    for i in range(segments):
        lt1, ct1, rt1 = v_top[i]
        lt2, ct2, rt2 = v_top[i+1]
        lb1, cb1, rb1 = v_bot[i]
        lb2, cb2, rb2 = v_bot[i+1]

        # Top surfaces
        bm.faces.new([lt1, ct1, ct2, lt2])
        bm.faces.new([ct1, rt1, rt2, ct2])

        # Bottom surfaces
        bm.faces.new([lb2, cb2, cb1, lb1])
        bm.faces.new([cb2, rb2, rb1, cb1])

        # Outer edge caps
        bm.faces.new([lt1, lt2, lb2, lb1])
        bm.faces.new([rt2, rt1, rb1, rb2])

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    return obj

# 4. Body, Head & Beak Construction
def create_body_and_head(mats):
    objs = []

    # Main Torso
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=1.0, location=(0, 0, 0))
    torso = bpy.context.active_object
    torso.name = "Torso"
    torso.scale = (0.35, 0.75, 0.28)
    bpy.ops.object.transform_apply(scale=True)
    
    torso.data.materials.append(mats['chest'])
    torso.data.materials.append(mats['dark_brown'])
    
    bm = bmesh.new()
    bm.from_mesh(torso.data)
    for f in bm.faces:
        center = f.calc_center_median()
        if center.z > 0.05 and center.y < 0.2:
            f.material_index = 1 # Back dark brown
        else:
            f.material_index = 0 # Chest gray-white
    bm.to_mesh(torso.data)
    bm.free()
    objs.append(torso)

    # Fluffy Chest Feather Tufts
    for i in range(16):
        cy = 0.12 + (i % 5) * 0.10
        cx = (i - 7.5) * 0.038
        cz = -0.16 - abs(cx) * 0.3
        bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=0.045, depth=0.14, location=(cx, cy, cz))
        tuft = bpy.context.active_object
        tuft.rotation_euler = (math.radians(42), 0, math.radians((i % 3 - 1) * 15))
        tuft.data.materials.append(mats['chest'])
        objs.append(tuft)

    # White Head
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=16, radius=1.0, location=(0, 0.72, 0.08))
    head = bpy.context.active_object
    head.name = "Head"
    head.scale = (0.20, 0.26, 0.20)
    bpy.ops.object.transform_apply(scale=True)
    head.data.materials.append(mats['white'])
    objs.append(head)

    # Eagle Brow Ridge
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.82, 0.18))
    brow = bpy.context.active_object
    brow.scale = (0.22, 0.12, 0.04)
    brow.rotation_euler = (math.radians(-15), 0, 0)
    bpy.ops.object.transform_apply(scale=True)
    brow.data.materials.append(mats['white'])
    objs.append(brow)

    # Hooked Upper Beak
    bm = bmesh.new()
    v0 = bm.verts.new((0, 0.96, 0.12))
    v1 = bm.verts.new((-0.07, 0.96, 0.04))
    v2 = bm.verts.new((0.07, 0.96, 0.04))
    v3 = bm.verts.new((0, 0.96, -0.04))
    v4 = bm.verts.new((0, 1.16, 0.06))
    v5 = bm.verts.new((-0.04, 1.14, 0.02))
    v6 = bm.verts.new((0.04, 1.14, 0.02))
    v7 = bm.verts.new((0, 1.25, -0.10)) # Sharp curved tip

    bm.faces.new([v0, v1, v5, v4])
    bm.faces.new([v0, v4, v6, v2])
    bm.faces.new([v1, v3, v5])
    bm.faces.new([v2, v6, v3])
    bm.faces.new([v4, v5, v7])
    bm.faces.new([v4, v7, v6])
    bm.faces.new([v5, v3, v7])
    bm.faces.new([v6, v7, v3])

    bm.normal_update()
    beak_mesh = bpy.data.meshes.new("UpperBeak")
    bm.to_mesh(beak_mesh)
    bm.free()

    beak_obj = bpy.data.objects.new("UpperBeak", beak_mesh)
    beak_obj.data.materials.append(mats['yellow'])
    bpy.context.collection.objects.link(beak_obj)
    objs.append(beak_obj)

    # Cere (Beak Base)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.075, depth=0.06, location=(0, 0.96, 0.06))
    cere = bpy.context.active_object
    cere.rotation_euler = (math.radians(90), 0, 0)
    cere.data.materials.append(mats['yellow'])
    objs.append(cere)

    # Eyes
    for side in [-1, 1]:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=12, radius=0.035, location=(side * 0.14, 0.84, 0.10))
        eye = bpy.context.active_object
        eye.data.materials.append(mats['eye'])
        objs.append(eye)

    # Tucked Legs / Talons
    for side in [-1, 1]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.03, depth=0.22, location=(side * 0.1, -0.45, -0.12))
        leg = bpy.context.active_object
        leg.rotation_euler = (math.radians(65), 0, side * math.radians(10))
        leg.data.materials.append(mats['yellow'])
        objs.append(leg)

    return objs

# 5. Tail Assembly (Fanned Rectrices)
def create_tail(mats):
    objs = []
    num_feathers = 12
    fan_angle_total = math.radians(62)

    for i in range(num_feathers):
        t = i / (num_feathers - 1)
        angle = (t - 0.5) * fan_angle_total
        length = 0.96 - 0.1 * abs(t - 0.5)
        
        f_obj = build_feather_mesh(f"Tail_Feather_{i}", length=length, width=0.17, camber=0.02)
        bpy.context.collection.objects.link(f_obj)
        f_obj.location = (0, -0.60, -0.02)
        f_obj.rotation_euler = (math.radians(4), math.radians((t-0.5)*10), math.radians(180) + angle)
        
        f_obj.data.materials.append(mats['white'])
        objs.append(f_obj)

    # Tail Covert Base
    for side in [-1, 1]:
        bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.18, depth=0.35, location=(side*0.08, -0.65, 0.02))
        t_cov = bpy.context.active_object
        t_cov.rotation_euler = (math.radians(-80), 0, 0)
        t_cov.data.materials.append(mats['dark_brown'])
        objs.append(t_cov)

    return objs

# 6. Wing Assembly (Left Wing)
def create_wing_assembly(mats):
    objs = []

    # Internal Wing Structural Flesh
    bpy.ops.mesh.primitive_cylinder_add(radius=0.07, depth=1.4, location=(0.9, 0.12, 0.03))
    arm1 = bpy.context.active_object
    arm1.rotation_euler = (0, math.radians(85), math.radians(-3))
    arm1.data.materials.append(mats['dark_brown'])
    objs.append(arm1)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.05, depth=1.0, location=(1.95, -0.02, 0.07))
    arm2 = bpy.context.active_object
    arm2.rotation_euler = (0, math.radians(80), math.radians(-15))
    arm2.data.materials.append(mats['dark_brown'])
    objs.append(arm2)

    # --- SECONDARIES (Trailing Edge, Forearm) ---
    num_sec = 14
    for i in range(num_sec):
        t = i / (num_sec - 1)
        x = 0.28 + t * (1.52 - 0.28)
        y = 0.14 - t * 0.08
        z = 0.01 + t * 0.04
        
        rot_z = math.radians(-96 + t * 12)
        length = 0.82 + 0.08 * math.sin(t * math.pi)
        
        f_obj = build_feather_mesh(f"Secondary_{i}", length=length, width=0.15, camber=0.03)
        bpy.context.collection.objects.link(f_obj)
        f_obj.location = (x, y, z)
        f_obj.rotation_euler = (math.radians(4), math.radians(-3), rot_z)

        # Alternating dark brown and rich reddish-brown
        mat = mats['red_brown'] if (i % 2 == 0) else mats['dark_brown']
        f_obj.data.materials.append(mat)
        objs.append(f_obj)

    # --- PRIMARIES (Outer Trailing Edge & Wingtips) ---
    num_prim = 10
    for i in range(num_prim):
        t = i / (num_prim - 1)
        x = 1.55 + t * (2.42 - 1.55)
        y = 0.06 - t * 0.22
        z = 0.05 + t * 0.06

        rot_z = math.radians(-82 + t * (-38))
        notch = (i >= 5) # Outer slotted primaries
        length = 0.88 + t * 0.48 - (0.15 * t**2)
        
        f_obj = build_feather_mesh(f"Primary_{i}", length=length, width=0.16 - t*0.02, notch=notch, camber=0.04)
        bpy.context.collection.objects.link(f_obj)
        f_obj.location = (x, y, z)
        f_obj.rotation_euler = (math.radians(6), math.radians(-5), rot_z)

        # Gradient: Red-brown -> Dark Brown -> Black wingtips
        if i >= 6:
            mat = mats['wingtip_black']
        elif i >= 3:
            mat = mats['dark_brown']
        else:
            mat = mats['red_brown']
        
        f_obj.data.materials.append(mat)
        objs.append(f_obj)

    # --- UPPER WING COVERTS ---
    for i in range(18):
        t = i / 17.0
        x = 0.30 + t * (2.10 - 0.30)
        y = 0.15 - t * 0.12 + 0.04
        z = 0.03 + t * 0.05

        rot_z = math.radians(-92 + t * (-25))
        length = 0.42 - t * 0.08
        
        f_obj = build_feather_mesh(f"GreaterCovert_{i}", length=length, width=0.12, camber=0.02)
        bpy.context.collection.objects.link(f_obj)
        f_obj.location = (x, y, z)
        f_obj.rotation_euler = (math.radians(5), math.radians(-3), rot_z)
        
        mat = mats['red_brown'] if t < 0.6 else mats['dark_brown']
        f_obj.data.materials.append(mat)
        objs.append(f_obj)

    for row in range(2):
        y_off = 0.08 + row * 0.06
        z_off = 0.04 + row * 0.02
        for i in range(14):
            t = i / 13.0
            x = 0.28 + t * (1.80 - 0.28)
            y = 0.15 - t * 0.10 + y_off
            z = 0.02 + z_off

            rot_z = math.radians(-90 + t * (-20))
            length = 0.28 - row * 0.06
            
            f_obj = build_feather_mesh(f"LesserCovert_{row}_{i}", length=length, width=0.10, camber=0.01)
            bpy.context.collection.objects.link(f_obj)
            f_obj.location = (x, y, z)
            f_obj.rotation_euler = (math.radians(6), 0, rot_z)
            
            f_obj.data.materials.append(mats['dark_brown'])
            objs.append(f_obj)

    # --- UNDERWING COVERTS (White near body -> dark brown-black at wingtips) ---
    for i in range(14):
        t = i / 13.0
        x = 0.26 + t * (1.75 - 0.26)
        y = 0.14 - t * 0.08 + 0.03
        z = -0.03

        rot_z = math.radians(-94 + t * (-15))
        length = 0.38 - t * 0.05
        
        f_obj = build_feather_mesh(f"UnderwingCovert_{i}", length=length, width=0.12, camber=-0.02)
        bpy.context.collection.objects.link(f_obj)
        f_obj.location = (x, y, z)
        f_obj.rotation_euler = (math.radians(-5), 0, rot_z)

        if t < 0.30:
            mat = mats['chest'] # Fluffy gray-white underwing root
        elif t < 0.65:
            mat = mats['red_brown']
        else:
            mat = mats['dark_brown']

        f_obj.data.materials.append(mat)
        objs.append(f_obj)

    return objs

# 7. Assemble Full Bird
left_wing_objs = create_wing_assembly(mats)

# Join Left Wing into single object
bpy.ops.object.select_all(action='DESELECT')
for obj in left_wing_objs:
    obj.select_set(True)
bpy.context.view_layer.objects.active = left_wing_objs[0]
bpy.ops.object.join()
left_wing = bpy.context.active_object
left_wing.name = "Wing_Left"

# Create Right Wing by duplicating and mirroring X axis
bpy.ops.object.select_all(action='DESELECT')
left_wing.select_set(True)
bpy.ops.object.duplicate()
right_wing = bpy.context.active_object
right_wing.name = "Wing_Right"
right_wing.data = left_wing.data.copy()
right_wing.scale.x = -1.0
bpy.ops.object.transform_apply(scale=True)

# Re-orient flipped face normals on mirrored wing
bm = bmesh.new()
bm.from_mesh(right_wing.data)
bmesh.ops.reverse_faces(bm, faces=bm.faces)
bm.to_mesh(right_wing.data)
bm.free()

# Build body and tail components
body_objs = create_body_and_head(mats)
tail_objs = create_tail(mats)

# Consolidate all parts into final single object
all_objs = body_objs + tail_objs + [left_wing, right_wing]

bpy.ops.object.select_all(action='DESELECT')
for obj in all_objs:
    obj.select_set(True)

bpy.context.view_layer.objects.active = all_objs[0]
bpy.ops.object.join()

bird_obj = bpy.context.active_object
bird_obj.name = "Soaring_Raptor"

# Set smooth shading
for poly in bird_obj.data.polygons:
    poly.use_smooth = True

# Center model at origin
bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
bird_obj.location = (0, 0, 0)
