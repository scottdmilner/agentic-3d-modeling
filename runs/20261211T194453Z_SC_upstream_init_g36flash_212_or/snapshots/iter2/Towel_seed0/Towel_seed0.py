import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing scene
bpy.ops.wm.read_factory_settings(use_empty=True)

def setup_towel_materials():
    # Base sky blue material
    mat_sky = bpy.data.materials.new(name="SkyBlue_Terry")
    mat_sky.use_nodes = True
    nodes = mat_sky.node_tree.nodes
    links = mat_sky.node_tree.links
    nodes.clear()
    
    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    
    # Sky blue in linear color space (darker base to prevent lighting blow-out)
    bsdf.inputs['Base Color'].default_value = (0.05, 0.25, 0.52, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.95
    if 'Specular IOR Level' in bsdf.inputs:
        bsdf.inputs['Specular IOR Level'].default_value = 0.05
    elif 'Specular' in bsdf.inputs:
        bsdf.inputs['Specular'].default_value = 0.05
        
    # Terry cloth noise bump
    tex_noise = nodes.new(type='ShaderNodeTexNoise')
    tex_noise.inputs['Scale'].default_value = 300.0
    tex_noise.inputs['Detail'].default_value = 6.0
    tex_noise.inputs['Roughness'].default_value = 0.85
    
    bump = nodes.new(type='ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.5
    bump.inputs['Distance'].default_value = 0.002
    
    links.new(tex_noise.outputs['Factor'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    links.new(bsdf.outputs['BSDF'], node_out.inputs['Surface'])

    # Teal Stripe material
    mat_teal = bpy.data.materials.new(name="Teal_Stripe")
    mat_teal.use_nodes = True
    bsdf_t = mat_teal.node_tree.nodes.get("Principled BSDF")
    if bsdf_t:
        bsdf_t.inputs['Base Color'].default_value = (0.005, 0.15, 0.14, 1.0)
        bsdf_t.inputs['Roughness'].default_value = 0.85
        if 'Specular IOR Level' in bsdf_t.inputs:
            bsdf_t.inputs['Specular IOR Level'].default_value = 0.05

    # Green Stripe material
    mat_green = bpy.data.materials.new(name="Green_Stripe")
    mat_green.use_nodes = True
    bsdf_g = mat_green.node_tree.nodes.get("Principled BSDF")
    if bsdf_g:
        bsdf_g.inputs['Base Color'].default_value = (0.01, 0.22, 0.05, 1.0)
        bsdf_g.inputs['Roughness'].default_value = 0.85
        if 'Specular IOR Level' in bsdf_g.inputs:
            bsdf_g.inputs['Specular IOR Level'].default_value = 0.05

    # Light blue accent layer material
    mat_light = bpy.data.materials.new(name="LightBlue_Terry")
    mat_light.use_nodes = True
    bsdf_l = mat_light.node_tree.nodes.get("Principled BSDF")
    if bsdf_l:
        bsdf_l.inputs['Base Color'].default_value = (0.10, 0.38, 0.65, 1.0)
        bsdf_l.inputs['Roughness'].default_value = 0.95
        if 'Specular IOR Level' in bsdf_l.inputs:
            bsdf_l.inputs['Specular IOR Level'].default_value = 0.05

    return [mat_sky, mat_teal, mat_green, mat_light]

def generate_folded_path():
    """ Continuous compact baseline path for a 4-layer folded bath towel stack """
    points = []
    
    # Parameters for tight resting stack
    t_layer = 0.018  # Spacing between layers
    y_min, y_max = -0.14, 0.14
    
    # Layer 0 (Bottom)
    n_pts = 25
    for i in range(n_pts):
        u = i / (n_pts - 1)
        y = y_min + u * (y_max - y_min)
        z = 0.008 + 0.002 * math.sin(u * math.pi)
        points.append((Vector((y, z)), 0))
        
    # Fold 0 (Front bend)
    n_bend = 10
    r0 = t_layer / 2.0
    cy0, cz0 = y_max, 0.008 + r0
    for i in range(1, n_bend):
        ang = -math.pi/2 + (i / n_bend) * math.pi
        y = cy0 + r0 * math.cos(ang)
        z = cz0 + r0 * math.sin(ang)
        points.append((Vector((y, z)), 0))
        
    # Layer 1
    for i in range(n_pts):
        u = i / (n_pts - 1)
        y = y_max - u * (y_max - y_min)
        z = 0.008 + t_layer - 0.001 * math.sin(u * math.pi)
        points.append((Vector((y, z)), 0))
        
    # Fold 1 (Back bend)
    r1 = t_layer / 2.0
    cy1, cz1 = y_min, 0.008 + t_layer + r1
    for i in range(1, n_bend):
        ang = math.pi/2 + (i / n_bend) * math.pi
        y = cy1 + r1 * math.cos(ang)
        z = cz1 + r1 * math.sin(ang)
        points.append((Vector((y, z)), 0))
        
    # Layer 2
    for i in range(n_pts):
        u = i / (n_pts - 1)
        y = y_min + u * (y_max - y_min)
        z = 0.008 + 2 * t_layer + 0.002 * math.sin(u * math.pi)
        # Add stripe accent tags near top visible folds
        mat_tag = 0
        if 0.75 <= u <= 0.82:
            mat_tag = 1  # Teal
        elif 0.85 <= u <= 0.92:
            mat_tag = 2  # Green
        points.append((Vector((y, z)), mat_tag))
        
    # Fold 2 (Front top bend)
    r2 = t_layer / 2.0
    cy2, cz2 = y_max, 0.008 + 2 * t_layer + r2
    for i in range(1, n_bend):
        ang = -math.pi/2 + (i / n_bend) * math.pi
        y = cy2 + r2 * math.cos(ang)
        z = cz2 + r2 * math.sin(ang)
        points.append((Vector((y, z)), 1 if i % 2 == 0 else 2))
        
    # Layer 3 (Top fluff layer)
    for i in range(n_pts):
        u = i / (n_pts - 1)
        y = y_max - u * (y_max - y_min * 0.8)
        z = 0.008 + 3 * t_layer + 0.006 * math.sin(u * math.pi)
        
        # End hem woven stripes on top visible surface
        mat_tag = 0
        if 0.12 <= u <= 0.18:
            mat_tag = 1  # Teal stripe accent
        elif 0.22 <= u <= 0.28:
            mat_tag = 2  # Green stripe accent
        elif 0.32 <= u <= 0.38:
            mat_tag = 1  # Teal stripe accent
        elif u > 0.85:
            mat_tag = 3  # Lighter blue accent edge
            
        points.append((Vector((y, z)), mat_tag))
        
    return points

def create_towel_mesh():
    bm = bmesh.new()
    path_data = generate_folded_path()
    num_pts = len(path_data)
    num_x = 36
    width = 0.34
    
    grid_verts = []
    
    for i, (p_vec, mat_code) in enumerate(path_data):
        row = []
        u_path = i / (num_pts - 1)
        
        # Rounded side contours for fluffy towel stack
        side_rounding = 1.0 + 0.03 * math.sin(u_path * math.pi * 4)
        
        for j in range(num_x):
            u_x = j / (num_x - 1)
            x = (u_x - 0.5) * width * side_rounding
            
            # Natural soft pillowing/sagging on towel surface
            edge_dist = abs(u_x - 0.5) * 2.0
            droop = -0.004 * (edge_dist ** 3)
            
            # Surface micro fluffy variation
            fluff = 0.002 * (
                math.sin(x * 150.0 + p_vec.x * 90.0) * 
                math.cos(p_vec.y * 110.0)
            )
            
            vx = x
            vy = p_vec.x
            vz = p_vec.y + droop + fluff
            
            v = bm.verts.new((vx, vy, vz))
            row.append((v, mat_code))
            
        grid_verts.append(row)

    # Build mesh grid faces and map material indices
    for i in range(num_pts - 1):
        for j in range(num_x - 1):
            v1, c1 = grid_verts[i][j]
            v2, c2 = grid_verts[i+1][j]
            v3, c3 = grid_verts[i+1][j+1]
            v4, c4 = grid_verts[i][j+1]
            
            face = bm.faces.new((v1, v2, v3, v4))
            
            # Material assignment
            mat_idx = max(c1, c2, c3, c4)
            face.material_index = mat_idx
            face.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("TowelMesh")
    bm.to_mesh(mesh)
    bm.free()

    towel_obj = bpy.data.objects.new("Folded_Bath_Towel", mesh)
    bpy.context.collection.objects.link(towel_obj)
    
    # Assign materials
    materials = setup_towel_materials()
    for mat in materials:
        towel_obj.data.materials.append(mat)
        
    # Solidify modifier for towel thickness
    mod_solid = towel_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.014
    mod_solid.offset = 0.0
    mod_solid.use_rim = True

    # Subdivision modifier for rounded fluffy folds
    mod_sub = towel_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2

    # Displacement modifier for rich terry cloth surface texture
    displace_tex = bpy.data.textures.new(name="TerryNoise", type='CLOUDS')
    displace_tex.noise_scale = 0.01
    displace_tex.noise_depth = 4
    
    mod_disp = towel_obj.modifiers.new(name="TerryDisplace", type='DISPLACE')
    mod_disp.texture = displace_tex
    mod_disp.strength = 0.0025
    mod_disp.mid_level = 0.5

    # Align object bottom precisely to Z = 0
    bpy.context.view_layer.update()
    min_z = min((towel_obj.matrix_world @ Vector(corner)).z for corner in towel_obj.bound_box)
    towel_obj.location.z -= min_z

    return towel_obj

# Execute model creation
towel = create_towel_mesh()
bpy.context.view_layer.objects.active = towel
towel.select_set(True)