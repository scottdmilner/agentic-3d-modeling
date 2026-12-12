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
    """ 
    Generates a continuous (Y, Z) path for a 6-layer tightly folded towel stack.
    Z spacing equals fabric thickness to eliminate air gaps between layers.
    """
    points = []
    
    t_thick = 0.012  # Fabric thickness
    r_fold = t_thick / 2.0  # 0.006 radius fold loops
    
    # Alternating y-bounds for a continuous serpentine fold stack
    y_bounds = [
        (-0.15, 0.15),   # Layer 0 (Bottom resting flat)
        (0.15, -0.14),   # Layer 1
        (-0.14, 0.14),   # Layer 2
        (0.14, -0.13),   # Layer 3
        (-0.13, 0.13),   # Layer 4
        (0.13, -0.10),   # Layer 5 (Top crown layer)
    ]
    
    num_layers = len(y_bounds)
    num_pts_per_layer = 35
    num_pts_per_fold = 16
    
    current_z = r_fold
    
    for l in range(num_layers):
        y_start, y_end = y_bounds[l]
        z_layer = current_z
        
        # Layer straight run
        for i in range(num_pts_per_layer):
            if l > 0 and i == 0:
                continue  # Skip duplicate starting vertex at fold junction
            t = i / (num_pts_per_layer - 1)
            y = y_start + t * (y_end - y_start)
            
            # Subtle sag / arch in the center of layers for plush natural drape
            sag = -0.0005 * math.sin(t * math.pi) if l < num_layers - 1 else 0.002 * math.sin(t * math.pi)
            z = z_layer + sag
            points.append(Vector((y, z)))
            
        # Smooth rounded U-turn fold loop to next layer
        if l < num_layers - 1:
            next_z = current_z + t_thick
            cy = y_end
            cz = (z_layer + next_z) / 2.0
            
            if y_end > y_start:
                # Fold on right side (+Y bulge)
                for i in range(1, num_pts_per_fold):
                    angle = -math.pi/2 + (i / num_pts_per_fold) * math.pi
                    y = cy + r_fold * math.cos(angle)
                    z = cz + r_fold * math.sin(angle)
                    points.append(Vector((y, z)))
            else:
                # Fold on left side (-Y bulge)
                for i in range(1, num_pts_per_fold):
                    angle = -math.pi/2 - (i / num_pts_per_fold) * math.pi
                    y = cy + r_fold * math.cos(angle)
                    z = cz + r_fold * math.sin(angle)
                    points.append(Vector((y, z)))
                    
            current_z = next_z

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
        s_len = i / (num_pts - 1)  # Normalized path position
        
        # Organic side expansion on middle layers
        bulge = 1.0 + 0.02 * math.sin(s_len * math.pi * 3)
        
        for j in range(num_x):
            u_x = j / (num_x - 1)
            x = (u_x - 0.5) * width * bulge
            
            # Side edge slight droop
            edge_dist = abs(u_x - 0.5) * 2.0
            droop = 0.0
            if edge_dist > 0.85:
                factor = (edge_dist - 0.85) / 0.15
                droop = -0.003 * (factor ** 2)
                
            # Terry surface noise displacement
            fluff = 0.0015 * (
                math.sin(x * 120.0 + p_vec.x * 90.0) * 
                math.cos(p_vec.y * 110.0 + s_len * 40.0)
            ) + 0.0010 * math.sin(x * 220.0 + p_vec.y * 200.0)
            
            # Flat woven texture in stripe zones
            is_stripe_zone = (0.82 <= s_len <= 0.90) or (0.10 <= s_len <= 0.18)
            if is_stripe_zone:
                fluff *= 0.2
                
            vx = x
            vy = p_vec.x
            vz = p_vec.y + droop + fluff
            
            v = bm.verts.new((vx, vy, vz))
            row.append(v)
            
        grid_verts.append(row)

    # Material assignment helper for woven stripe accents
    def get_stripe_mat(s):
        s1_teal = [(0.83, 0.842), (0.878, 0.89)]
        s1_green = [(0.848, 0.865)]
        
        s2_teal = [(0.11, 0.122), (0.158, 0.17)]
        s2_green = [(0.128, 0.145)]
        
        for r in s1_teal + s2_teal:
            if r[0] <= s <= r[1]:
                return 2  # Teal Stripe
        for r in s1_green + s2_green:
            if r[0] <= s <= r[1]:
                return 3  # Green Stripe
        if (0.82 <= s <= 0.90) or (0.10 <= s <= 0.18):
            return 4  # Border Weave
        return 0  # Sky Blue Terry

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

    # Instantiate mesh object
    mesh = bpy.data.meshes.new("FoldedTowelMesh")
    bm.to_mesh(mesh)
    bm.free()

    towel_obj = bpy.data.objects.new("Folded_Bath_Towel", mesh)
    bpy.context.collection.objects.link(towel_obj)
    
    # Assign materials
    materials = create_towel_materials()
    for mat in materials:
        towel_obj.data.materials.append(mat)
        
    # Solidify Modifier for realistic fabric sheet thickness
    mod_solid = towel_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.012
    mod_solid.offset = 0.0
    mod_solid.use_rim = True

    # Subdivision Surface Modifier for smooth organic contours
    mod_sub = towel_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 3

    # Procedural Displace Modifier for plush terry pile texture
    displace_tex = bpy.data.textures.new(name="TerryFluffNoise", type='CLOUDS')
    displace_tex.noise_scale = 0.012
    displace_tex.noise_depth = 4
    
    mod_disp = towel_obj.modifiers.new(name="TerryDisplace", type='DISPLACE')
    mod_disp.texture = displace_tex
    mod_disp.strength = 0.0022
    mod_disp.mid_level = 0.5

    # Align bottom flat at Z = 0.0
    bpy.context.view_layer.update()
    min_z = min((towel_obj.matrix_world @ Vector(corner)).z for corner in towel_obj.bound_box)
    towel_obj.location.z -= min_z

    return towel_obj

# Execute towel construction
folded_towel = build_folded_towel_mesh()
bpy.context.view_layer.objects.active = folded_towel
folded_towel.select_set(True)
