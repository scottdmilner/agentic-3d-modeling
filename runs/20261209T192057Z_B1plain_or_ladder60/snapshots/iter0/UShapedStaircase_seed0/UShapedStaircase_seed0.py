import bpy
import math
import mathutils

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def set_bsdf_prop(bsdf, prop_names, value):
    for name in prop_names:
        if name in bsdf.inputs:
            bsdf.inputs[name].default_value = value
            return

def create_materials():
    # Frame Material: Dark Navy/Purple Metallic
    mat_frame = bpy.data.materials.new(name="NavyPurpleFrame")
    mat_frame.use_nodes = True
    bsdf = mat_frame.node_tree.nodes.get("Principled BSDF")
    set_bsdf_prop(bsdf, ["Base Color"], (0.04, 0.03, 0.12, 1.0))
    set_bsdf_prop(bsdf, ["Metallic"], 0.85)
    set_bsdf_prop(bsdf, ["Roughness"], 0.22)
    
    # Glass Material: Semi-transparent Brownish-tinted Glass
    mat_glass = bpy.data.materials.new(name="BrownTintedGlass")
    mat_glass.use_nodes = True
    bsdf = mat_glass.node_tree.nodes.get("Principled BSDF")
    set_bsdf_prop(bsdf, ["Base Color"], (0.38, 0.22, 0.10, 1.0))
    set_bsdf_prop(bsdf, ["Transmission Weight", "Transmission"], 0.85)
    set_bsdf_prop(bsdf, ["Roughness"], 0.05)
    set_bsdf_prop(bsdf, ["IOR"], 1.52)
    set_bsdf_prop(bsdf, ["Alpha"], 0.55)
    mat_glass.blend_method = 'BLEND'
    
    # Tread Material: Charcoal Composite / Dark Slate
    mat_tread = bpy.data.materials.new(name="DarkTread")
    mat_tread.use_nodes = True
    bsdf = mat_tread.node_tree.nodes.get("Principled BSDF")
    set_bsdf_prop(bsdf, ["Base Color"], (0.08, 0.07, 0.08, 1.0))
    set_bsdf_prop(bsdf, ["Roughness"], 0.30)
    set_bsdf_prop(bsdf, ["Metallic"], 0.10)
    
    # Accent Material: Warm Brass/Gold Clamps & Fittings
    mat_accent = bpy.data.materials.new(name="BrassAccent")
    mat_accent.use_nodes = True
    bsdf = mat_accent.node_tree.nodes.get("Principled BSDF")
    set_bsdf_prop(bsdf, ["Base Color"], (0.75, 0.55, 0.20, 1.0))
    set_bsdf_prop(bsdf, ["Metallic"], 0.95)
    set_bsdf_prop(bsdf, ["Roughness"], 0.20)
    
    return mat_frame, mat_glass, mat_tread, mat_accent

def add_bevel(obj, width=0.003, segments=2):
    mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    mod.width = width
    mod.segments = segments

def create_beam(p1, p2, width, thickness, material=None, name="Beam"):
    p1 = mathutils.Vector(p1)
    p2 = mathutils.Vector(p2)
    v = p2 - p1
    length = v.length
    if length < 1e-6:
        return None
    
    mid = (p1 + p2) / 2.0
    dir_v = v.normalized()
    
    bpy.ops.mesh.primitive_cube_add(size=1.0)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (width, thickness, length)
    
    rot_quat = mathutils.Vector((0, 0, 1)).rotation_difference(dir_v)
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = rot_quat
    obj.location = mid
    
    bpy.ops.object.transform_apply(scale=True, rotation=True)
    if material:
        obj.data.materials.append(material)
    return obj

def create_vertical_panel(p_start, p_end, height, thickness, material=None, name="GlassPanel"):
    p1 = mathutils.Vector(p_start)
    p2 = mathutils.Vector(p_end)
    
    d = (p2 - p1).xy
    if d.length < 1e-6:
        return None
    
    normal_2d = mathutils.Vector((-d.y, d.x)).normalized() * (thickness / 2.0)
    n = mathutils.Vector((normal_2d.x, normal_2d.y, 0))
    up = mathutils.Vector((0, 0, height))
    
    v0 = p1 - n
    v1 = p1 + n
    v2 = p2 + n
    v3 = p2 - n
    
    v4 = v0 + up
    v5 = v1 + up
    v6 = v2 + up
    v7 = v3 + up
    
    verts = [v0, v1, v2, v3, v4, v5, v6, v7]
    faces = [
        (0, 1, 2, 3), # Bottom
        (4, 7, 6, 5), # Top
        (0, 4, 5, 1), # Start cap
        (1, 5, 6, 2), # Side 1
        (2, 6, 7, 3), # End cap
        (3, 7, 4, 0)  # Side 2
    ]
    
    mesh = bpy.data.meshes.new(name + "_mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    if material:
        obj.data.materials.append(material)
    return obj

def build_staircase():
    clear_scene()
    mat_frame, mat_glass, mat_tread, mat_accent = create_materials()
    
    num_steps = 10
    step_w = 1.10
    step_d = 0.28
    step_h = 0.175
    nosing = 0.03
    tread_thick = 0.04
    
    # ----------------------------------------------------
    # 1. TREADS & LANDING
    # ----------------------------------------------------
    # Flight 1 Treads (Ascending along +Y)
    for i in range(num_steps):
        z = (i + 1) * step_h
        y = i * step_d
        cx = step_w / 2.0
        cy = y + (step_d + nosing) / 2.0
        cz = z - tread_thick / 2.0
        
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, cy, cz))
        tread = bpy.context.active_object
        tread.name = f"Tread_F1_{i+1}"
        tread.scale = (step_w, step_d + nosing, tread_thick)
        bpy.ops.object.transform_apply(scale=True)
        tread.data.materials.append(mat_tread)
        add_bevel(tread, width=0.003, segments=2)
        
        # Steel mounting plate under tread
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, y + step_d / 2.0, z - tread_thick - 0.015))
        bracket = bpy.context.active_object
        bracket.name = f"Bracket_F1_{i+1}"
        bracket.scale = (step_w - 0.06, step_d - 0.04, 0.03)
        bpy.ops.object.transform_apply(scale=True)
        bracket.data.materials.append(mat_frame)

    # Landing Platform
    land_w = 2.50
    land_d = 1.30
    land_thick = 0.05
    land_cx = -0.05 + land_w / 2.0  # 1.20
    land_cy = 2.80 + land_d / 2.0   # 3.45
    land_cz = 1.75 - land_thick / 2.0
    
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(land_cx, land_cy, land_cz))
    landing = bpy.context.active_object
    landing.name = "Landing_Platform"
    landing.scale = (land_w, land_d, land_thick)
    bpy.ops.object.transform_apply(scale=True)
    landing.data.materials.append(mat_tread)
    add_bevel(landing, width=0.004, segments=2)
    
    # Structural Sub-frame under Landing
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(land_cx, land_cy, 1.75 - land_thick - 0.05))
    landing_sub = bpy.context.active_object
    landing_sub.name = "Landing_SubFrame"
    landing_sub.scale = (land_w - 0.02, land_d - 0.02, 0.10)
    bpy.ops.object.transform_apply(scale=True)
    landing_sub.data.materials.append(mat_frame)

    # Flight 2 Treads (Ascending along -Y)
    for i in range(num_steps):
        z = 1.75 + (i + 1) * step_h
        y = 2.80 - i * step_d
        cx = 1.30 + step_w / 2.0
        cy = y - (step_d + nosing) / 2.0
        cz = z - tread_thick / 2.0
        
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, cy, cz))
        tread = bpy.context.active_object
        tread.name = f"Tread_F2_{i+1}"
        tread.scale = (step_w, step_d + nosing, tread_thick)
        bpy.ops.object.transform_apply(scale=True)
        tread.data.materials.append(mat_tread)
        add_bevel(tread, width=0.003, segments=2)
        
        # Steel mounting plate
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, y - step_d / 2.0, z - tread_thick - 0.015))
        bracket = bpy.context.active_object
        bracket.name = f"Bracket_F2_{i+1}"
        bracket.scale = (step_w - 0.06, step_d - 0.04, 0.03)
        bpy.ops.object.transform_apply(scale=True)
        bracket.data.materials.append(mat_frame)

    # ----------------------------------------------------
    # 2. STRUCTURAL FRAMING & SUPPORT COLUMNS
    # ----------------------------------------------------
    # Landing Support Columns
    col_positions = [
        (-0.02, 2.82),
        (2.42, 2.82),
        (-0.02, 4.08),
        (2.42, 4.08),
    ]
    col_size = 0.08
    col_h = 1.60
    for idx, (cx, cy) in enumerate(col_positions):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, cy, col_h / 2.0))
        col = bpy.context.active_object
        col.name = f"Support_Column_{idx+1}"
        col.scale = (col_size, col_size, col_h)
        bpy.ops.object.transform_apply(scale=True)
        col.data.materials.append(mat_frame)
        add_bevel(col, width=0.004, segments=2)
        
        # Column base plate
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, cy, 0.015))
        base = bpy.context.active_object
        base.scale = (col_size + 0.06, col_size + 0.06, 0.03)
        bpy.ops.object.transform_apply(scale=True)
        base.data.materials.append(mat_accent)

    # Angled Stringers (Main side supporting beams)
    create_beam((-0.04, -0.10, -0.06), (-0.04, 2.80, 1.69), 0.06, 0.22, mat_frame, "Stringer_F1_Outer")
    create_beam((1.14, -0.10, -0.06), (1.14, 2.80, 1.69), 0.06, 0.22, mat_frame, "Stringer_F1_Inner")
    create_beam((2.44, 2.80, 1.69), (2.44, -0.10, 3.44), 0.06, 0.22, mat_frame, "Stringer_F2_Outer")
    create_beam((1.26, 2.80, 1.69), (1.26, -0.10, 3.44), 0.06, 0.22, mat_frame, "Stringer_F2_Inner")

    # Mid-flight support posts connecting stringers to ground
    create_beam((-0.04, 1.40, 0.40), (-0.04, 1.40, 0.0), 0.06, 0.06, mat_frame, "Support_Post_F1")
    create_beam((2.44, 1.40, 2.15), (2.44, 1.40, 0.0), 0.06, 0.06, mat_frame, "Support_Post_F2")

    # ----------------------------------------------------
    # 3. BALUSTRADES & GLASS PANELS
    # ----------------------------------------------------
    glass_h = 0.95
    glass_thick = 0.012
    shoe_h = 0.08
    shoe_w = 0.04
    rail_h = 0.04
    rail_w = 0.05

    balustrade_paths = [
        ("F1_Outer",  (-0.05, 0.00, 0.175), (-0.05, 2.80, 1.750)),
        ("F1_Inner",  ( 1.12, 0.00, 0.175), ( 1.12, 2.80, 1.750)),
        ("Land_Left", (-0.05, 2.80, 1.750), (-0.05, 4.10, 1.750)),
        ("Land_Back", (-0.05, 4.10, 1.750), ( 2.45, 4.10, 1.750)),
        ("Land_Right",( 2.45, 4.10, 1.750), ( 2.45, 2.80, 1.750)),
        ("Land_Inner",( 1.12, 2.80, 1.750), ( 1.28, 2.80, 1.750)),
        ("F2_Inner",  ( 1.28, 2.80, 1.750), ( 1.28, 0.00, 3.500)),
        ("F2_Outer",  ( 2.45, 2.80, 1.750), ( 2.45, 0.00, 3.500)),
    ]

    for tag, p_start, p_end in balustrade_paths:
        # Glass Panel
        p_g_start = (p_start[0], p_start[1], p_start[2] + shoe_h * 0.5)
        p_g_end = (p_end[0], p_end[1], p_end[2] + shoe_h * 0.5)
        create_vertical_panel(
            p_g_start, p_g_end, 
            height=glass_h - shoe_h * 0.5, 
            thickness=glass_thick, 
            material=mat_glass, 
            name=f"Glass_{tag}"
        )
        
        # Dark Shoe Channel at Base
        create_vertical_panel(
            p_start, p_end, 
            height=shoe_h, 
            thickness=shoe_w, 
            material=mat_frame, 
            name=f"Shoe_{tag}"
        )
        
        # Dark Handrail Cap
        p_r_start = (p_start[0], p_start[1], p_start[2] + glass_h)
        p_r_end = (p_end[0], p_end[1], p_end[2] + glass_h)
        create_vertical_panel(
            p_r_start, p_r_end, 
            height=rail_h, 
            thickness=rail_w, 
            material=mat_frame, 
            name=f"Handrail_{tag}"
        )
        
        # Brass Accent Clamps along shoe channel
        p1 = mathutils.Vector(p_start)
        p2 = mathutils.Vector(p_end)
        seg_len = (p2 - p1).length
        num_clamps = max(2, int(seg_len / 0.65))
        for c in range(num_clamps):
            t = (c + 0.5) / num_clamps
            clamp_pos = p1.lerp(p2, t)
            clamp_pos.z += shoe_h * 0.5
            
            bpy.ops.mesh.primitive_cylinder_add(
                radius=0.016, depth=shoe_w + 0.012, location=clamp_pos
            )
            clamp = bpy.context.active_object
            clamp.name = f"Clamp_{tag}_{c+1}"
            
            d = (p2 - p1).xy
            if d.length > 1e-5:
                normal_angle = math.atan2(d.x, -d.y)
                clamp.rotation_euler = (0, math.pi / 2.0, normal_angle)
                bpy.ops.object.transform_apply(rotation=True)
            clamp.data.materials.append(mat_accent)

    # ----------------------------------------------------
    # 4. CENTER STAIRCASE AT ORIGIN
    # ----------------------------------------------------
    offset = mathutils.Vector((-1.20, -2.00, 0.0))
    for obj in bpy.data.objects:
        if obj.type in {'MESH', 'CURVE', 'EMPTY'}:
            obj.location += offset

build_staircase()
