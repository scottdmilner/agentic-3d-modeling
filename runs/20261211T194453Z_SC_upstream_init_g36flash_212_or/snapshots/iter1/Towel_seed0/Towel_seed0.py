import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing scene
bpy.ops.wm.read_factory_settings(use_empty=True)

def create_towel_materials():
    # Linear RGB values for realistic non-blown-out rendering
    # Sky blue main fabric
    mat_sky = bpy.data.materials.new(name="SkyBlue_Terry")
    mat_sky.use_nodes = True
    nodes = mat_sky.node_tree.nodes
    links = mat_sky.node_tree.links
    nodes.clear()
    
    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    
    # Rich sky blue in linear float space
    bsdf.inputs['Base Color'].default_value = (0.12, 0.42, 0.72, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.90
    
    # Micro terry cloth bump texture
    tex_noise = nodes.new(type='ShaderNodeTexNoise')
    tex_noise.inputs['Scale'].default_value = 250.0
    tex_noise.inputs['Detail'].default_value = 5.0
    tex_noise.inputs['Roughness'].default_value = 0.8
    
    bump = nodes.new(type='ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.6
    bump.inputs['Distance'].default_value = 0.003
    
    links.new(tex_noise.outputs['Factor'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    links.new(bsdf.outputs['BSDF'], node_out.inputs['Surface'])

    # Teal Stripe material
    mat_teal = bpy.data.materials.new(name="Teal_Stripe")
    mat_teal.use_nodes = True
    bsdf_t = mat_teal.node_tree.nodes.get("Principled BSDF")
    if bsdf_t:
        bsdf_t.inputs['Base Color'].default_value = (0.01, 0.25, 0.22, 1.0)
        bsdf_t.inputs['Roughness'].default_value = 0.70

    # Green Stripe material
    mat_green = bpy.data.materials.new(name="Green_Stripe")
    mat_green.use_nodes = True
    bsdf_g = mat_green.node_tree.nodes.get("Principled BSDF")
    if bsdf_g:
        bsdf_g.inputs['Base Color'].default_value = (0.02, 0.35, 0.12, 1.0)
        bsdf_g.inputs['Roughness'].default_value = 0.70

    # Lighter blue accent/inner
    mat_light = bpy.data.materials.new(name="LighterBlue_Terry")
    mat_light.use_nodes = True
    bsdf_l = mat_light.node_tree.nodes.get("Principled BSDF")
    if bsdf_l:
        bsdf_l.inputs['Base Color'].default_value = (0.22, 0.58, 0.85, 1.0)
        bsdf_l.inputs['Roughness'].default_value = 0.90

    return [mat_sky, mat_teal, mat_green, mat_light]

def generate_towel_path():
    """ 2D path in (Y, Z) representing 4 thick folded layers """
    points = []
    
    # Layer 0 (Bottom)
    n_l0 = 30
    for i in range(n_l0):
        t = i / (n_l0 - 1)
        y = -0.13 + t * 0.26
        z = 0.012 + 0.003 * math.sin(t * math.pi)
        points.append((Vector((y, z)), 0))
        
    # Fold 0 (Front fold turn)
    n_f0 = 14
    r0 = 0.020
    cy0, cz0 = 0.13, 0.032
    for i in range(1, n_f0):
        ang = -math.pi/2 + (i / n_f0) * math.pi
        y = cy0 + r0 * math.cos(ang)
        z = cz0 + r0 * math.sin(ang)
        points.append((Vector((y, z)), 0))
        
    # Layer 1
    n_l1 = 30
    for i in range(n_l1):
        t = i / (n_l1 - 1)
        y = 0.13 - t * 0.25
        z = 0.052 - 0.003 * math.sin(t * math.pi)
        points.append((Vector((y, z)), 0))
        
    # Fold 1 (Back fold turn)
    n_f1 = 14
    r1 = 0.020
    cy1, cz1 = -0.12, 0.072
    for i in range(1, n_f1):
        ang = math.pi/2 + (i / n_f1) * math.pi
        y = cy1 + r1 * math.cos(ang)
        z = cz1 + r1 * math.sin(ang)
        points.append((Vector((y, z)), 0))
        
    # Layer 2
    n_l2 = 30
    for i in range(n_l2):
        t = i / (n_l2 - 1)
        y = -0.12 + t * 0.25
        z = 0.092 + 0.004 * math.sin(t * math.pi)
        points.append((Vector((y, z)), 0))
        
    # Fold 2 (Front top fold turn)
    n_f2 = 14
    r2 = 0.022
    cy2, cz2 = 0.13, 0.114
    for i in range(1, n_f2):
        ang = -math.pi/2 + (i / n_f2) * math.pi
        y = cy2 + r2 * math.cos(ang)
        z = cz2 + r2 * math.sin(ang)
        # Mark near top fold with stripe indicator
        is_stripe = 1 if i in [3, 4, 7, 8] else 0
        points.append((Vector((y, z)), is_stripe))
        
    # Layer 3 (Top fluff layer)
    n_l3 = 30
    for i in range(n_l3):
        t = i / (n_l3 - 1)
        y = 0.13 - t * 0.24
        z = 0.136 + 0.012 * math.sin(t * math.pi)
        # End hem has woven stripes
        is_stripe = 0
        if 0.08 <= t <= 0.12:
            is_stripe = 1  # Teal
        elif 0.14 <= t <= 0.18:
            is_stripe = 2  # Green
        elif 0.20 <= t <= 0.24:
            is_stripe = 1  # Teal
        points.append((Vector((y, z)), is_stripe))
        
    return points

def build_folded_towel():
    bm = bmesh.new()
    path_data = generate_towel_path()
    num_pts = len(path_data)
    num_x = 40
    width = 0.36
    
    grid_verts = []
    
    for i, (p_vec, stripe_code) in enumerate(path_data):
        row = []
        s_norm = i / (num_pts - 1)
        
        # Soft side bulge along width
        bulge = 1.0 + 0.04 * math.sin(s_norm * math.pi * 3)
        
        for j in range(num_x):
            u_x = j / (num_x - 1)
            x = (u_x - 0.5) * width * bulge
            
            # Subtle edge drop for thick soft fabric look
            edge_dist = abs(u_x - 0.5) * 2.0
            droop = -0.005 * (edge_dist ** 3) if edge_dist > 0.7 else 0.0
            
            # Surface fluff noise profile
            fluff = 0.0025 * (
                math.sin(x * 120.0 + p_vec.x * 80.0) * 
                math.cos(p_vec.y * 100.0)
            )
            
            vx = x
            vy = p_vec.x
            vz = p_vec.y + droop + fluff
            
            v = bm.verts.new((vx, vy, vz))
            row.append((v, stripe_code))
            
        grid_verts.append(row)

    # Build quad faces and assign materials
    for i in range(num_pts - 1):
        for j in range(num_x - 1):
            v1, code1 = grid_verts[i][j]
            v2, code2 = grid_verts[i+1][j]
            v3, code3 = grid_verts[i+1][j+1]
            v4, code4 = grid_verts[i][j+1]
            
            face = bm.faces.new((v1, v2, v3, v4))
            
            # Material logic: assign stripe colors based on layer code
            max_code = max(code1, code2, code3, code4)
            if max_code == 1:
                face.material_index = 1 # Teal Stripe
            elif max_code == 2:
                face.material_index = 2 # Green Stripe
            else:
                face.material_index = 0 # Sky Blue
                
            face.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("TowelMesh")
    bm.to_mesh(mesh)
    bm.free()

    towel_obj = bpy.data.objects.new("Folded_Bath_Towel", mesh)
    bpy.context.collection.objects.link(towel_obj)
    
    # Assign materials
    materials = create_towel_materials()
    for mat in materials:
        towel_obj.data.materials.append(mat)
        
    # Solidify modifier for realistic fabric sheet thickness
    mod_solid = towel_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.012
    mod_solid.offset = 0.0
    mod_solid.use_rim = True

    # Subdivision modifier for soft rounded folds
    mod_sub = towel_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2

    # Displacement modifier for fluffy terry cloth surface texture
    displace_tex = bpy.data.textures.new(name="TerryNoise", type='CLOUDS')
    displace_tex.noise_scale = 0.012
    displace_tex.noise_depth = 3
    
    mod_disp = towel_obj.modifiers.new(name="TerryDisplace", type='DISPLACE')
    mod_disp.texture = displace_tex
    mod_disp.strength = 0.003
    mod_disp.mid_level = 0.5

    # Center and sit on ground plane Z = 0
    bpy.context.view_layer.update()
    min_z = min((towel_obj.matrix_world @ Vector(corner)).z for corner in towel_obj.bound_box)
    towel_obj.location.z -= min_z

    return towel_obj

# Create model
towel = build_folded_towel()
bpy.context.view_layer.objects.active = towel
towel.select_set(True)