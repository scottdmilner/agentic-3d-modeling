import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    """Removes all existing objects, meshes, and materials from the scene."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

def create_material(name, color, roughness=0.3, metallic=0.0, transmission=0.0, ior=1.52):
    """Creates a Principled BSDF material compatible with Blender 5.0."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        
        if transmission > 0:
            if "Transmission Weight" in bsdf.inputs:
                bsdf.inputs["Transmission Weight"].default_value = transmission
            elif "Transmission" in bsdf.inputs:
                bsdf.inputs["Transmission"].default_value = transmission
            if "IOR" in bsdf.inputs:
                bsdf.inputs["IOR"].default_value = ior
    return mat

def add_box(bm, x_min, x_max, y_min, y_max, z_min, z_max):
    """Adds a box mesh with 6 quad faces to bmesh."""
    coords = [
        Vector((x_min, y_min, z_min)),
        Vector((x_max, y_min, z_min)),
        Vector((x_max, y_max, z_min)),
        Vector((x_min, y_max, z_min)),
        Vector((x_min, y_min, z_max)),
        Vector((x_max, y_min, z_max)),
        Vector((x_max, y_max, z_max)),
        Vector((x_min, y_max, z_max)),
    ]
    verts = [bm.verts.new(c) for c in coords]
    
    faces = [
        bm.faces.new((verts[0], verts[3], verts[2], verts[1])), # Bottom (-Z)
        bm.faces.new((verts[4], verts[5], verts[6], verts[7])), # Top (+Z)
        bm.faces.new((verts[0], verts[1], verts[5], verts[4])), # Front (-Y)
        bm.faces.new((verts[2], verts[3], verts[7], verts[6])), # Back (+Y)
        bm.faces.new((verts[0], verts[4], verts[7], verts[3])), # Left (-X)
        bm.faces.new((verts[1], verts[2], verts[6], verts[5])), # Right (+X)
    ]
    return verts, faces

def add_cylinder(bm, radius, height, segments=8, center=Vector((0,0,0)), axis='X'):
    """Adds a cylinder aligned along specified axis with quad caps."""
    half_h = height / 2.0
    bot_verts = []
    top_verts = []
    
    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        ca, sa = math.cos(angle), math.sin(angle)
        
        if axis == 'X':
            p1 = Vector((-half_h, radius * ca, radius * sa)) + center
            p2 = Vector((half_h, radius * ca, radius * sa)) + center
        elif axis == 'Y':
            p1 = Vector((radius * ca, -half_h, radius * sa)) + center
            p2 = Vector((radius * ca, half_h, radius * sa)) + center
        else: # 'Z'
            p1 = Vector((radius * ca, radius * sa, -half_h)) + center
            p2 = Vector((radius * ca, radius * sa, half_h)) + center
            
        bot_verts.append(bm.verts.new(p1))
        top_verts.append(bm.verts.new(p2))
        
    # Side quad faces
    for i in range(segments):
        i_next = (i + 1) % segments
        bm.faces.new([bot_verts[i], bot_verts[i_next], top_verts[i_next], top_verts[i]])
        
    # Quad grid cap fill for 8-segment cylinders
    if segments == 8:
        # Bottom cap
        bm.faces.new([bot_verts[0], bot_verts[7], bot_verts[2], bot_verts[1]])
        bm.faces.new([bot_verts[7], bot_verts[6], bot_verts[3], bot_verts[2]])
        bm.faces.new([bot_verts[6], bot_verts[5], bot_verts[4], bot_verts[3]])
        
        # Top cap
        bm.faces.new([top_verts[0], top_verts[1], top_verts[2], top_verts[7]])
        bm.faces.new([top_verts[7], top_verts[2], top_verts[3], top_verts[6]])
        bm.faces.new([top_verts[6], top_verts[3], top_verts[4], top_verts[5]])
    else:
        bm.faces.new(bot_verts[::-1])
        bm.faces.new(top_verts)

def build_tread_mesh():
    """Creates a detailed cantilever tread with recessed under-lighting strip and top inlay."""
    bm = bmesh.new()
    
    w = 1.15  # Span width (X)
    d = 0.28  # Depth (Y)
    h = 0.075 # Thickness (Z)
    
    # Main floating tread block
    add_box(bm, 0.0, w, -d/2.0, d/2.0, -h/2.0, h/2.0)
    
    # Recessed LED light channel under the tread
    led_w_min, led_w_max = 0.10, w - 0.08
    led_d_min, led_d_max = -d/2.0 + 0.04, d/2.0 - 0.04
    led_z_min, led_z_max = -h/2.0, -h/2.0 + 0.012
    
    add_box(bm, led_w_min, led_w_max, led_d_min, led_d_max, led_z_min, led_z_max)
    
    # Top inlay trim outline for modern architectural detail
    inlay_margin = 0.02
    inlay_h = 0.003
    add_box(bm, inlay_margin, w - inlay_margin, 
            -d/2.0 + inlay_margin, d/2.0 - inlay_margin, 
            h/2.0 - inlay_h, h/2.0)
            
    mesh = bpy.data.meshes.new("TreadMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_mount_hardware_mesh():
    """Creates wall mounting plate bracket and embedded structural anchor studs."""
    bm = bmesh.new()
    
    plate_th = 0.02
    plate_d = 0.24
    plate_h = 0.14
    
    # Steel wall plate attached to the wall side of the tread
    add_box(bm, -plate_th, 0.0, -plate_d/2.0, plate_d/2.0, -plate_h/2.0, plate_h/2.0)
    
    # 4 mounting studs/bolts
    bolt_radius = 0.012
    bolt_len = 0.025
    bolt_offsets = [
        (-plate_d/2.0 + 0.04, -plate_h/2.0 + 0.03),
        ( plate_d/2.0 - 0.04, -plate_h/2.0 + 0.03),
        (-plate_d/2.0 + 0.04,  plate_h/2.0 - 0.03),
        ( plate_d/2.0 - 0.04,  plate_h/2.0 - 0.03),
    ]
    
    for y_off, z_off in bolt_offsets:
        center = Vector((-plate_th - bolt_len/2.0, y_off, z_off))
        add_cylinder(bm, bolt_radius, bolt_len, segments=8, center=center, axis='X')
        
    mesh = bpy.data.meshes.new("MountPlateMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_standoff_mesh():
    """Creates stainless steel glass standoff mounting pin."""
    bm = bmesh.new()
    
    # Main standoff barrel connecting tread edge to glass panel
    barrel_radius = 0.018
    barrel_len = 0.045
    add_cylinder(bm, barrel_radius, barrel_len, segments=8, center=Vector((barrel_len/2.0, 0, 0)), axis='X')
    
    # Outer cap clamping glass
    cap_radius = 0.025
    cap_thick = 0.010
    cap_center = Vector((barrel_len + cap_thick/2.0, 0, 0))
    add_cylinder(bm, cap_radius, cap_thick, segments=8, center=cap_center, axis='X')
    
    mesh = bpy.data.meshes.new("StandoffMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_stringer_mesh(num_steps, tread_run, riser_height):
    """Creates main diagonal wall stringer beam running along the anchored side."""
    bm = bmesh.new()
    
    p_start = Vector((-0.06, -tread_run * 0.6, -riser_height * 0.8))
    p_end = Vector((-0.06, (num_steps - 1) * tread_run + tread_run * 0.8, (num_steps - 1) * riser_height + riser_height * 0.8))
    
    diff = p_end - p_start
    length = diff.length
    center = (p_start + p_end) / 2.0
    
    w_beam, h_beam = 0.08, 0.22
    add_box(bm, -w_beam/2.0, w_beam/2.0, -length/2.0, length/2.0, -h_beam/2.0, h_beam/2.0)
    
    angle = math.atan2(diff.z, diff.y)
    rot = Matrix.Rotation(angle, 4, 'X')
    
    bmesh.ops.transform(bm, matrix=rot, verts=bm.verts)
    bmesh.ops.translate(bm, vec=center, verts=bm.verts)
    
    mesh = bpy.data.meshes.new("StringerBeamMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_glass_guardrail_mesh(num_steps, tread_run, riser_height, glass_x):
    """Creates continuous structural glass panel along the cantilevered side."""
    bm = bmesh.new()
    
    th = 0.015
    rail_height = 0.95
    
    y_start = -tread_run * 0.4
    y_end = (num_steps - 1) * tread_run + tread_run * 0.8
    
    z_start_bot = -0.12
    z_end_bot = (num_steps - 1) * riser_height - 0.02
    z_start_top = rail_height
    z_end_top = (num_steps - 1) * riser_height + rail_height
    
    x0 = glass_x
    x1 = glass_x + th
    
    # Inner face
    v0 = bm.verts.new(Vector((x0, y_start, z_start_bot)))
    v1 = bm.verts.new(Vector((x0, y_end, z_end_bot)))
    v2 = bm.verts.new(Vector((x0, y_end, z_end_top)))
    v3 = bm.verts.new(Vector((x0, y_start, z_start_top)))
    
    # Outer face
    v4 = bm.verts.new(Vector((x1, y_start, z_start_bot)))
    v5 = bm.verts.new(Vector((x1, y_end, z_end_bot)))
    v6 = bm.verts.new(Vector((x1, y_end, z_end_top)))
    v7 = bm.verts.new(Vector((x1, y_start, z_start_top)))
    
    # 6 Quad faces
    bm.faces.new([v0, v3, v2, v1]) # Inner
    bm.faces.new([v4, v5, v6, v7]) # Outer
    bm.faces.new([v0, v1, v5, v4]) # Bottom
    bm.faces.new([v3, v7, v6, v2]) # Top
    bm.faces.new([v0, v4, v7, v3]) # Front
    bm.faces.new([v1, v2, v6, v5]) # Back
    
    mesh = bpy.data.meshes.new("GlassGuardrailMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_handrail_mesh(num_steps, tread_run, riser_height, glass_x):
    """Creates sleek top cap handrail mounted on top of the glass rail."""
    bm = bmesh.new()
    
    rail_height = 0.95
    y_start = -tread_run * 0.4
    y_end = (num_steps - 1) * tread_run + tread_run * 0.8
    z_start = rail_height + 0.015
    z_end = (num_steps - 1) * riser_height + rail_height + 0.015
    
    p_start = Vector((glass_x + 0.0075, y_start, z_start))
    p_end = Vector((glass_x + 0.0075, y_end, z_end))
    diff = p_end - p_start
    length = diff.length
    center = (p_start + p_end) / 2.0
    
    w_rail, h_rail = 0.04, 0.025
    add_box(bm, -w_rail/2.0, w_rail/2.0, -length/2.0, length/2.0, -h_rail/2.0, h_rail/2.0)
    
    angle = math.atan2(diff.z, diff.y)
    rot = Matrix.Rotation(angle, 4, 'X')
    
    bmesh.ops.transform(bm, matrix=rot, verts=bm.verts)
    bmesh.ops.translate(bm, vec=center, verts=bm.verts)
    
    mesh = bpy.data.meshes.new("HandrailMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_cantilever_staircase():
    clear_scene()
    
    main_obj = bpy.data.objects.new("Cantilever_Staircase_Assembly", None)
    bpy.context.scene.collection.objects.link(main_obj)

    # ---------------------------------------------------------
    # Materials Setup
    # ---------------------------------------------------------
    mat_navy_tread = create_material("Navy_Blue_Tread", (0.012, 0.032, 0.085, 1.0), roughness=0.22, metallic=0.0)
    mat_gunmetal   = create_material("Gunmetal_Steel",  (0.08, 0.09, 0.10, 1.0),   roughness=0.30, metallic=0.85)
    mat_stainless  = create_material("Brushed_Stainless", (0.75, 0.77, 0.80, 1.0), roughness=0.18, metallic=0.95)
    mat_glass      = create_material("Clear_Glass",     (0.92, 0.96, 0.98, 1.0),   roughness=0.02, transmission=0.95, ior=1.52)

    # Staircase Parameters
    num_steps = 13
    step_width = 1.15     # Floating span width (X)
    step_depth = 0.28     # Tread depth (Y)
    riser_height = 0.175   # Step vertical increment (Z)
    tread_run = 0.26      # Step horizontal increment (Y)

    # Create Shared Base Meshes
    tread_mesh = build_tread_mesh()
    mount_mesh = build_mount_hardware_mesh()
    standoff_mesh = build_standoff_mesh()

    # ---------------------------------------------------------
    # Instantiate Steps and Hardware
    # ---------------------------------------------------------
    for i in range(num_steps):
        step_pos = Vector((0.0, i * tread_run, i * riser_height))

        # Dark Navy Blue Step Tread
        tread_obj = bpy.data.objects.new(f"Tread_{i+1:02d}", tread_mesh)
        tread_obj.location = step_pos
        tread_obj.data.materials.append(mat_navy_tread)
        
        bev = tread_obj.modifiers.new(name="Bevel", type='BEVEL')
        bev.width = 0.004
        bev.segments = 2
        bev.limit_method = 'ANGLE'
        
        bpy.context.scene.collection.objects.link(tread_obj)
        tread_obj.parent = main_obj

        # Wall Mounting Anchor Plate
        mount_obj = bpy.data.objects.new(f"Mount_Plate_{i+1:02d}", mount_mesh)
        mount_obj.location = step_pos
        mount_obj.data.materials.append(mat_gunmetal)
        
        bpy.context.scene.collection.objects.link(mount_obj)
        mount_obj.parent = main_obj

        # Floating Side Standoff Pins (Connecting Tread to Glass)
        standoff_x = step_width + 0.005
        for s_idx, y_offset in enumerate([-step_depth * 0.28, step_depth * 0.28]):
            standoff_obj = bpy.data.objects.new(f"Standoff_{i+1:02d}_{s_idx+1}", standoff_mesh)
            standoff_obj.location = step_pos + Vector((standoff_x, y_offset, 0))
            standoff_obj.data.materials.append(mat_stainless)
            
            bpy.context.scene.collection.objects.link(standoff_obj)
            standoff_obj.parent = main_obj

    # ---------------------------------------------------------
    # Wall Spine Stringer Beam
    # ---------------------------------------------------------
    stringer_mesh = build_stringer_mesh(num_steps, tread_run, riser_height)
    stringer_obj = bpy.data.objects.new("Wall_Stringer_Spine", stringer_mesh)
    stringer_obj.data.materials.append(mat_gunmetal)
    bpy.context.scene.collection.objects.link(stringer_obj)
    stringer_obj.parent = main_obj

    # ---------------------------------------------------------
    # Floating Glass Guardrail Panel
    # ---------------------------------------------------------
    glass_x = step_width + 0.05
    glass_mesh = build_glass_guardrail_mesh(num_steps, tread_run, riser_height, glass_x)
    glass_obj = bpy.data.objects.new("Glass_Guardrail_Panel", glass_mesh)
    glass_obj.data.materials.append(mat_glass)
    
    bev_g = glass_obj.modifiers.new(name="Bevel", type='BEVEL')
    bev_g.width = 0.002
    bev_g.segments = 2
    
    bpy.context.scene.collection.objects.link(glass_obj)
    glass_obj.parent = main_obj

    # ---------------------------------------------------------
    # Top Stainless Steel Handrail
    # ---------------------------------------------------------
    rail_mesh = build_handrail_mesh(num_steps, tread_run, riser_height, glass_x)
    rail_obj = bpy.data.objects.new("Top_Handrail", rail_mesh)
    rail_obj.data.materials.append(mat_stainless)
    
    bev_r = rail_obj.modifiers.new(name="Bevel", type='BEVEL')
    bev_r.width = 0.003
    bev_r.segments = 2
    
    bpy.context.scene.collection.objects.link(rail_obj)
    rail_obj.parent = main_obj

build_cantilever_staircase()
