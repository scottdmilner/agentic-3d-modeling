import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def setup_materials():
    # Wood Material for Tabletop
    wood_mat = bpy.data.materials.new(name="Wood_Top_Material")
    wood_mat.use_nodes = True
    nodes = wood_mat.node_tree.nodes
    links = wood_mat.node_tree.links
    
    # Clear default nodes
    nodes.clear()
    
    # Material Output
    output_node = nodes.new(type='ShaderNodeOutputMaterial')
    output_node.location = (400, 0)
    
    # Principled BSDF
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.location = (100, 0)
    links.new(bsdf.outputs['BSDF'], output_node.inputs['Surface'])
    
    # Wood Color & Texture setup
    tex_coord = nodes.new(type='ShaderNodeTexCoord')
    tex_coord.location = (-800, 0)
    
    mapping = nodes.new(type='ShaderNodeMapping')
    mapping.location = (-600, 0)
    mapping.inputs['Scale'].default_value = (1.0, 4.0, 1.0)
    links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])
    
    noise = nodes.new(type='ShaderNodeTexNoise')
    noise.location = (-400, 100)
    noise.inputs['Scale'].default_value = 18.0
    noise.inputs['Detail'].default_value = 4.0
    noise.inputs['Distortion'].default_value = 1.2
    links.new(mapping.outputs['Vector'], noise.inputs['Vector'])
    
    color_ramp = nodes.new(type='ShaderNodeValToRGB')
    color_ramp.location = (-150, 100)
    color_ramp.color_ramp.elements[0].position = 0.3
    color_ramp.color_ramp.elements[0].color = (0.28, 0.14, 0.05, 1.0) # Medium warm wood
    color_ramp.color_ramp.elements[1].position = 0.8
    color_ramp.color_ramp.elements[1].color = (0.45, 0.25, 0.10, 1.0) # Lighter warm wood
    links.new(noise.outputs['Factor'], color_ramp.inputs['Factor'])
    
    links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.35

    # Dark Material for Legs and Shelf
    dark_mat = bpy.data.materials.new(name="Dark_Legs_Material")
    dark_mat.use_nodes = True
    d_nodes = dark_mat.node_tree.nodes
    d_links = dark_mat.node_tree.links
    d_nodes.clear()
    
    d_output = d_nodes.new(type='ShaderNodeOutputMaterial')
    d_output.location = (400, 0)
    
    d_bsdf = d_nodes.new(type='ShaderNodeBsdfPrincipled')
    d_bsdf.location = (100, 0)
    d_links.new(d_bsdf.outputs['BSDF'], d_output.inputs['Surface'])
    
    # Dark charcoal satin finish
    d_bsdf.inputs['Base Color'].default_value = (0.04, 0.04, 0.045, 1.0)
    d_bsdf.inputs['Roughness'].default_value = 0.45
    
    return wood_mat, dark_mat

def create_tabletop(wood_mat):
    # Tabletop dimensions
    width = 0.48
    depth = 0.48
    thickness = 0.024
    top_z = 0.54
    bevel_radius = 0.015
    
    # Create mesh via BMesh
    bm = bmesh.new()
    
    # Create rounded box using bmesh
    # Create a base grid/face and extrude
    half_w = width / 2.0 - bevel_radius
    half_d = depth / 2.0 - bevel_radius
    
    # Generate 2D profile for rounded rectangle
    segments = 8
    points_2d = []
    corners = [(half_w, half_d), (-half_w, half_d), (-half_w, -half_d), (half_w, -half_d)]
    
    for i, (cx, cy) in enumerate(corners):
        start_angle = i * (math.pi / 2.0)
        for s in range(segments + 1):
            angle = start_angle + (s / segments) * (math.pi / 2.0)
            x = cx + math.cos(angle) * bevel_radius
            y = cy + math.sin(angle) * bevel_radius
            points_2d.append((x, y))
            
    # Remove duplicates close to corner joints
    cleaned_points = []
    for p in points_2d:
        if not cleaned_points or (Vector(p) - Vector(cleaned_points[-1])).length > 1e-5:
            cleaned_points.append(p)
            
    # Bottom face vertices
    bottom_verts = [bm.verts.new((p[0], p[1], top_z - thickness)) for p in cleaned_points]
    bottom_face = bm.faces.new(bottom_verts)
    
    # Extrude up to form top face
    res = bmesh.ops.extrude_face_region(bm, geom=[bottom_face])
    top_verts = [elem for elem in res['geom'] if isinstance(elem, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, 0, thickness), verts=top_verts)
    
    bm.normal_update()
    
    # Create Object
    mesh = bpy.data.meshes.new("Tabletop")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Tabletop", mesh)
    bpy.context.collection.objects.link(obj)
    
    # Add Bevel Modifier for subtle edge chamfer
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.002
    bev.segments = 3
    bev.limit_method = 'ANGLE'
    
    obj.data.materials.append(wood_mat)
    return obj

def create_legs_and_frame(dark_mat):
    # Dimensions
    top_z = 0.54 - 0.024
    bot_z = 0.0
    
    # Splay offsets: leg top starts inward, angle outwards toward floor
    top_inset = 0.055
    bot_inset = 0.025
    
    top_size = 0.028 # Leg thickness at top
    bot_size = 0.018 # Tapered thickness at bottom
    
    half_top_span = 0.48 / 2.0 - top_inset
    half_bot_span = 0.48 / 2.0 - bot_inset
    
    bm = bmesh.new()
    
    # Create 4 tapered legs
    signs = [(1, 1), (-1, 1), (-1, -1), (1, -1)]
    
    for sx, sy in signs:
        t_center = Vector((sx * half_top_span, sy * half_top_span, top_z))
        b_center = Vector((sx * half_bot_span, sy * half_bot_span, bot_z))
        
        # Build leg loft vertices
        v_bot = []
        v_top = []
        
        for dx, dy in [(1, 1), (-1, 1), (-1, -1), (1, -1)]:
            # Bottom face corner
            bx = b_center.x + dx * bot_size / 2.0
            by = b_center.y + dy * bot_size / 2.0
            v_bot.append(bm.verts.new((bx, by, b_center.z)))
            
            # Top face corner
            tx = t_center.x + dx * top_size / 2.0
            ty = t_center.y + dy * top_size / 2.0
            v_top.append(bm.verts.new((tx, ty, t_center.z)))
            
        # Faces
        f_bot = bm.faces.new(v_bot)
        f_top = bm.faces.new(reversed(v_top))
        
        for i in range(4):
            ni = (i + 1) % 4
            bm.faces.new([v_bot[i], v_bot[ni], v_top[ni], v_top[i]])
            
    # Add apron frame underneath top connecting legs
    apron_height = 0.035
    apron_thick = 0.014
    apron_top_z = top_z
    apron_bot_z = top_z - apron_height
    
    for i in range(4):
        sx1, sy1 = signs[i]
        sx2, sy2 = signs[(i + 1) % 4]
        
        # Outer face along table edge
        c1 = Vector((sx1 * half_top_span, sy1 * half_top_span, 0))
        c2 = Vector((sx2 * half_top_span, sy2 * half_top_span, 0))
        
        # Direction vector along side
        side_dir = (c2 - c1).normalized()
        inward_dir = Vector((-side_dir.y, side_dir.x, 0))
        if inward_dir.dot(c1) > 0:
            inward_dir = -inward_dir
            
        # Create rectangular bar connecting the legs
        p1_out = c1 + side_dir * (top_size * 0.4)
        p2_out = c2 - side_dir * (top_size * 0.4)
        p1_in = p1_out + inward_dir * apron_thick
        p2_in = p2_out + inward_dir * apron_thick
        
        # Add 3D box for apron rail
        v1 = bm.verts.new((p1_out.x, p1_out.y, apron_bot_z))
        v2 = bm.verts.new((p2_out.x, p2_out.y, apron_bot_z))
        v3 = bm.verts.new((p2_in.x, p2_in.y, apron_bot_z))
        v4 = bm.verts.new((p1_in.x, p1_in.y, apron_bot_z))
        
        v5 = bm.verts.new((p1_out.x, p1_out.y, apron_top_z))
        v6 = bm.verts.new((p2_out.x, p2_out.y, apron_top_z))
        v7 = bm.verts.new((p2_in.x, p2_in.y, apron_top_z))
        v8 = bm.verts.new((p1_in.x, p1_in.y, apron_top_z))
        
        bm.faces.new([v1, v2, v3, v4])
        bm.faces.new([v8, v7, v6, v5])
        bm.faces.new([v1, v5, v6, v2])
        bm.faces.new([v2, v6, v7, v3])
        bm.faces.new([v3, v7, v8, v4])
        bm.faces.new([v4, v8, v5, v1])

    bm.normal_update()
    
    mesh = bpy.data.meshes.new("LegsAndFrame")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("LegsAndFrame", mesh)
    bpy.context.collection.objects.link(obj)
    
    # Bevel modifier for realistic soft edges
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.0015
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    
    obj.data.materials.append(dark_mat)
    return obj

def create_lower_shelf(dark_mat):
    # Shelf parameters
    shelf_z = 0.14 # Height from floor
    thickness = 0.016
    shelf_w = 0.395 # Width of shelf
    bevel_r = 0.008
    
    bm = bmesh.new()
    
    half_w = shelf_w / 2.0
    corner_cut = 0.032 # Cut out corners so shelf fits flush around the angled legs
    
    # Create 2D profile with notched corners
    profile = [
        # Top-right corner notch
        (half_w - corner_cut, half_w),
        (-half_w + corner_cut, half_w),
        # Top-left corner notch
        (-half_w, half_w - corner_cut),
        (-half_w, -half_w + corner_cut),
        # Bottom-left corner notch
        (-half_w + corner_cut, -half_w),
        (half_w - corner_cut, -half_w),
        # Bottom-right corner notch
        (half_w, -half_w + corner_cut),
        (half_w, half_w - corner_cut)
    ]
    
    # Bottom face
    bot_verts = [bm.verts.new((x, y, shelf_z)) for x, y in profile]
    bot_face = bm.faces.new(bot_verts)
    
    # Extrude upwards
    res = bmesh.ops.extrude_face_region(bm, geom=[bot_face])
    top_verts = [elem for elem in res['geom'] if isinstance(elem, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, 0, thickness), verts=top_verts)
    
    # Add 4 small support rails / cross-bars underneath shelf attaching to legs
    rail_w = 0.014
    rail_h = 0.014
    rail_top_z = shelf_z
    rail_bot_z = shelf_z - rail_h
    
    signs = [(1, 1), (-1, 1), (-1, -1), (1, -1)]
    for i in range(4):
        sx1, sy1 = signs[i]
        sx2, sy2 = signs[(i + 1) % 4]
        
        # Position rail slightly inset under shelf edge
        r_span = half_w - corner_cut * 0.8
        p1 = Vector((sx1 * r_span, sy1 * r_span, 0))
        p2 = Vector((sx2 * r_span, sy2 * r_span, 0))
        
        if sx1 == sx2: # Vertical rail
            rx = sx1 * (half_w - rail_w / 2.0)
            ry_min = min(sy1 * r_span, sy2 * r_span)
            ry_max = max(sy1 * r_span, sy2 * r_span)
            
            v1 = bm.verts.new((rx - rail_w/2, ry_min, rail_bot_z))
            v2 = bm.verts.new((rx + rail_w/2, ry_min, rail_bot_z))
            v3 = bm.verts.new((rx + rail_w/2, ry_max, rail_bot_z))
            v4 = bm.verts.new((rx - rail_w/2, ry_max, rail_bot_z))
            
            v5 = bm.verts.new((rx - rail_w/2, ry_min, rail_top_z))
            v6 = bm.verts.new((rx + rail_w/2, ry_min, rail_top_z))
            v7 = bm.verts.new((rx + rail_w/2, ry_max, rail_top_z))
            v8 = bm.verts.new((rx - rail_w/2, ry_max, rail_top_z))
        else: # Horizontal rail
            ry = sy1 * (half_w - rail_w / 2.0)
            rx_min = min(sx1 * r_span, sx2 * r_span)
            rx_max = max(sx1 * r_span, sx2 * r_span)
            
            v1 = bm.verts.new((rx_min, ry - rail_w/2, rail_bot_z))
            v2 = bm.verts.new((rx_max, ry - rail_w/2, rail_bot_z))
            v3 = bm.verts.new((rx_max, ry + rail_w/2, rail_bot_z))
            v4 = bm.verts.new((rx_min, ry + rail_w/2, rail_bot_z))
            
            v5 = bm.verts.new((rx_min, ry - rail_w/2, rail_top_z))
            v6 = bm.verts.new((rx_max, ry - rail_w/2, rail_top_z))
            v7 = bm.verts.new((rx_max, ry + rail_w/2, rail_top_z))
            v8 = bm.verts.new((rx_min, ry + rail_w/2, rail_top_z))
            
        bm.faces.new([v1, v2, v3, v4])
        bm.faces.new([v8, v7, v6, v5])
        bm.faces.new([v1, v5, v6, v2])
        bm.faces.new([v2, v6, v7, v3])
        bm.faces.new([v3, v7, v8, v4])
        bm.faces.new([v4, v8, v5, v1])

    bm.normal_update()
    
    mesh = bpy.data.meshes.new("LowerShelf")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("LowerShelf", mesh)
    bpy.context.collection.objects.link(obj)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.0015
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    
    obj.data.materials.append(dark_mat)
    return obj

def build_side_table():
    # Clear existing objects in scene
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
        
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    
    # Create Materials
    wood_mat, dark_mat = setup_materials()
    
    # Build components
    top_obj = create_tabletop(wood_mat)
    legs_obj = create_legs_and_frame(dark_mat)
    shelf_obj = create_lower_shelf(dark_mat)
    
    # Join all parts into one cohesive model object
    bpy.ops.object.select_all(action='DESELECT')
    top_obj.select_set(True)
    legs_obj.select_set(True)
    shelf_obj.select_set(True)
    
    bpy.context.view_layer.objects.active = top_obj
    bpy.ops.object.join()
    
    final_table = bpy.context.active_object
    final_table.name = "SideTable"
    
    # Smooth shading
    for poly in final_table.data.polygons:
        poly.use_smooth = True
        
    # Enable Auto Smooth (in Blender 5.0 / modern API handled via sharp edge angle or modifier)
    final_table.data.use_auto_smooth = True
    final_table.data.auto_smooth_angle = math.radians(35)
    
    # Ensure final object sits nicely at origin
    final_table.location = (0, 0, 0)

build_side_table()
