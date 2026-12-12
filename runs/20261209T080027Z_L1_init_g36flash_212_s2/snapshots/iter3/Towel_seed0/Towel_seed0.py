import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing scene completely
bpy.ops.wm.read_factory_settings(use_empty=True)

def create_towel_materials():
    # 1. Sky Blue Terry (Main towel fabric)
    mat_sky = bpy.data.materials.new(name="SkyBlue_Terry")
    mat_sky.use_nodes = True
    nodes = mat_sky.node_tree.nodes
    links = mat_sky.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.42, 0.72, 0.92, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.85
        if 'Subsurface Weight' in bsdf.inputs:
            bsdf.inputs['Subsurface Weight'].default_value = 0.20
        if 'Subsurface Color' in bsdf.inputs:
            bsdf.inputs['Subsurface Color'].default_value = (0.55, 0.82, 0.96, 1.0)
            
        # Micro terry bump texture
        tex_noise = nodes.new(type='ShaderNodeTexNoise')
        tex_noise.inputs['Scale'].default_value = 180.0
        tex_noise.inputs['Detail'].default_value = 4.0
        tex_noise.inputs['Roughness'].default_value = 0.7
        
        bump = nodes.new(type='ShaderNodeBump')
        bump.inputs['Strength'].default_value = 0.35
        bump.inputs['Distance'].default_value = 0.002
        
        links.new(tex_noise.outputs['Factor'], bump.inputs['Height'])
        links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    # 2. Lighter Blue Terry (Highlight / Inner fold)
    mat_light = bpy.data.materials.new(name="LighterBlue_Terry")
    mat_light.use_nodes = True
    bsdf_l = mat_light.node_tree.nodes.get("Principled BSDF")
    if bsdf_l:
        bsdf_l.inputs['Base Color'].default_value = (0.58, 0.84, 0.96, 1.0)
        bsdf_l.inputs['Roughness'].default_value = 0.85

    # 3. Accent Teal Stripe
    mat_teal = bpy.data.materials.new(name="Teal_Stripe")
    mat_teal.use_nodes = True
    bsdf_t = mat_teal.node_tree.nodes.get("Principled BSDF")
    if bsdf_t:
        bsdf_t.inputs['Base Color'].default_value = (0.04, 0.44, 0.42, 1.0)
        bsdf_t.inputs['Roughness'].default_value = 0.45

    # 4. Accent Green Stripe
    mat_green = bpy.data.materials.new(name="Green_Stripe")
    mat_green.use_nodes = True
    bsdf_g = mat_green.node_tree.nodes.get("Principled BSDF")
    if bsdf_g:
        bsdf_g.inputs['Base Color'].default_value = (0.10, 0.58, 0.44, 1.0)
        bsdf_g.inputs['Roughness'].default_value = 0.45

    # 5. Dobby Border Weave Background
    mat_border = bpy.data.materials.new(name="Border_Weave")
    mat_border.use_nodes = True
    bsdf_b = mat_border.node_tree.nodes.get("Principled BSDF")
    if bsdf_b:
        bsdf_b.inputs['Base Color'].default_value = (0.45, 0.75, 0.92, 1.0)
        bsdf_b.inputs['Roughness'].default_value = 0.55

    return [mat_sky, mat_light, mat_teal, mat_green, mat_border]

def generate_towel_path():
    """ Generates 2D (Y, Z) path of a tightly folded continuous towel stack with no air gaps """
    points = []
    
    r = 0.0075  # Radius of fold bend closely matching fabric thickness step
    
    # Layer 0 (Bottom layer, resting flat)
    num_l0 = 35
    z0 = 0.006
    for i in range(num_l0):
        t = i / (num_l0 - 1)
        y = -0.12 + t * 0.24
        z = z0 + 0.001 * math.sin(t * math.pi)
        points.append(Vector((y, z)))
        
    # Fold 0 (Front U-turn curve)
    num_f0 = 16
    cy0, cz0 = 0.12, z0 + r
    z1_start = z0 + 2 * r
    for i in range(1, num_f0):
        angle = -math.pi/2 + (i / num_f0) * math.pi
        y = cy0 + r * math.cos(angle)
        z = cz0 + r * math.sin(angle)
        points.append(Vector((y, z)))
        
    # Layer 1 (Rests directly on Layer 0)
    num_l1 = 35
    z1 = z1_start
    for i in range(num_l1):
        t = i / (num_l1 - 1)
        y = 0.12 - t * 0.23
        z = z1 - 0.0015 * math.sin(t * math.pi)  # Slight center weight compression
        points.append(Vector((y, z)))
        
    # Fold 1 (Back U-turn curve)
    num_f1 = 16
    cy1, cz1 = -0.11, z1 + r
    z2_start = z1 + 2 * r
    for i in range(1, num_f1):
        angle = math.pi/2 + (i / num_f1) * math.pi
        y = cy1 + r * math.cos(angle)
        z = cz1 + r * math.sin(angle)
        points.append(Vector((y, z)))
        
    # Layer 2 (Rests directly on Layer 1)
    num_l2 = 35
    z2 = z2_start
    for i in range(num_l2):
        t = i / (num_l2 - 1)
        y = -0.11 + t * 0.23
        z = z2 + 0.001 * math.sin(t * math.pi)
        points.append(Vector((y, z)))
        
    # Fold 2 (Front U-turn curve)
    num_f2 = 16
    cy2, cz2 = 0.12, z2 + r
    z3_start = z2 + 2 * r
    for i in range(1, num_f2):
        angle = -math.pi/2 + (i / num_f2) * math.pi
        y = cy2 + r * math.cos(angle)
        z = cz2 + r * math.sin(angle)
        points.append(Vector((y, z)))
        
    # Layer 3 (Top layer, soft fluffy crown resting on Layer 2)
    num_l3 = 35
    z3 = z3_start
    for i in range(num_l3):
        t = i / (num_l3 - 1)
        y = 0.12 - t * 0.21
        z = z3 + 0.004 * math.sin(t * math.pi)
        points.append(Vector((y, z)))
        
    return points

def build_folded_towel_mesh():
    bm = bmesh.new()
    path_pts = generate_towel_path()
    num_pts = len(path_pts)
    num_x = 45
    width = 0.34
    
    grid_verts = []
    
    for i, p_vec in enumerate(path_pts):
        row = []
        s_len = i / (num_pts - 1) # Normalized path position
        
        # Slight stack side-bulge for realistic organic softness
        bulge = 1.0 + 0.02 * math.sin(s_len * math.pi * 3)
        
        for j in range(num_x):
            u_x = j / (num_x - 1)
            x = (u_x - 0.5) * width * bulge
            
            # Curved side hem droop
            edge_dist = abs(u_x - 0.5) * 2.0
            droop = 0.0
            if edge_dist > 0.85:
                factor = (edge_dist - 0.85) / 0.15
                droop = -0.003 * (factor ** 2)
                
            # Fluffy terry surface displacement noise
            fluff = 0.0015 * (
                math.sin(x * 130.0 + p_vec.x * 95.0) * 
                math.cos(p_vec.y * 115.0 + s_len * 45.0)
            ) + 0.0010 * math.sin(x * 240.0 + p_vec.y * 220.0)
            
            # Stripe zones have flatter woven texture
            is_stripe_zone = (0.83 <= s_len <= 0.91) or (0.09 <= s_len <= 0.17)
            if is_stripe_zone:
                fluff *= 0.2
                
            vx = x
            vy = p_vec.x
            vz = p_vec.y + droop + fluff
            
            v = bm.verts.new((vx, vy, vz))
            row.append(v)
            
        grid_verts.append(row)

    # Material assignment helper for woven accent stripes
    def get_stripe_mat(s):
        # Accent stripes near top layer fold
        s1_teal = [(0.84, 0.852), (0.888, 0.90)]
        s1_green = [(0.858, 0.875)]
        
        # Accent stripes near bottom/inner fold
        s2_teal = [(0.10, 0.112), (0.148, 0.16)]
        s2_green = [(0.118, 0.135)]
        
        for r in s1_teal + s2_teal:
            if r[0] <= s <= r[1]:
                return 2 # Teal Stripe
        for r in s1_green + s2_green:
            if r[0] <= s <= r[1]:
                return 3 # Green Stripe
        if (0.83 <= s <= 0.91) or (0.09 <= s <= 0.17):
            return 4 # Border Weave
        return 0 # Sky Blue Terry

    # Create grid faces
    for i in range(num_pts - 1):
        s_len = i / (num_pts - 1)
        mat_idx = get_stripe_mat(s_len)
        
        for j in range(num_x - 1):
            v1 = grid_verts[i][j]
            v2 = grid_verts[i+1][j]
            v3 = grid_verts[i+1][j+1]
            v4 = grid_verts[i][j+1]
            
            face = bm.faces.new((v1, v2, v3, v4))
            face.material_index = mat_idx
            face.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Instantiate mesh
    mesh = bpy.data.meshes.new("FoldedTowelMesh")
    bm.to_mesh(mesh)
    bm.free()

    towel_obj = bpy.data.objects.new("Folded_Bath_Towel", mesh)
    bpy.context.collection.objects.link(towel_obj)
    
    # Assign materials
    materials = create_towel_materials()
    for mat in materials:
        towel_obj.data.materials.append(mat)
        
    # Add Solidify Modifier for realistic fabric sheet thickness
    mod_solid = towel_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.0075
    mod_solid.offset = 0.0
    mod_solid.use_rim = True

    # Add Subdivision Surface for fluffy organic contours
    mod_sub = towel_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 3

    # Add Procedural Displace Modifier for terry cloth pile density
    displace_tex = bpy.data.textures.new(name="TerryFluffNoise", type='CLOUDS')
    displace_tex.noise_scale = 0.014
    displace_tex.noise_depth = 4
    
    mod_disp = towel_obj.modifiers.new(name="TerryDisplace", type='DISPLACE')
    mod_disp.texture = displace_tex
    mod_disp.strength = 0.0020
    mod_disp.mid_level = 0.5

    # Align object bottom flat at Z = 0.0
    bpy.context.view_layer.update()
    min_z = min((towel_obj.matrix_world @ Vector(corner)).z for corner in towel_obj.bound_box)
    towel_obj.location.z -= min_z

    return towel_obj

# Execute towel construction
folded_towel = build_folded_towel_mesh()
bpy.context.view_layer.objects.active = folded_towel
folded_towel.select_set(True)
