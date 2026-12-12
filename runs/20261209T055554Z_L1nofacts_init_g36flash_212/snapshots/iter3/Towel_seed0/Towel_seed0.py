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
        bsdf.inputs['Base Color'].default_value = (0.38, 0.68, 0.88, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.85
        if 'Subsurface Weight' in bsdf.inputs:
            bsdf.inputs['Subsurface Weight'].default_value = 0.20
        if 'Subsurface Color' in bsdf.inputs:
            bsdf.inputs['Subsurface Color'].default_value = (0.55, 0.82, 0.96, 1.0)
            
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
    Generates a continuous, tightly-folded 2D (Y, Z) serpentine path for 6 stacked layers.
    Adjacent layers rest directly on top of each other with zero air gaps, connected by rounded U-bends.
    """
    points = []
    
    # Layer vertical pitch matching fabric thickness for a compact, solid stack
    dz = 0.0068
    r = dz / 2.0  # Tight U-turn radius connecting consecutive layers
    z0 = 0.0035   # Starting centerline height for bottom layer
    
    # 6 continuous layers with alternating fold directions
    y_extents = [
        (-0.150,  0.152),  # Layer 0: Bottom layer (L -> R)
        ( 0.152, -0.148),  # Layer 1: R -> L
        (-0.148,  0.148),  # Layer 2: L -> R
        ( 0.148, -0.144),  # Layer 3: R -> L
        (-0.144,  0.144),  # Layer 4: L -> R
        ( 0.144, -0.110),  # Layer 5: Top sheet (R -> L)
    ]
    
    num_layers = len(y_extents)
    pts_per_layer = 35
    pts_per_fold = 16
    
    for k in range(num_layers):
        y_start, y_end = y_extents[k]
        zk = z0 + k * dz
        
        # Layer k points (skip first index if continuing from preceding fold)
        start_idx = 1 if k > 0 else 0
        for i in range(start_idx, pts_per_layer + 1):
            t = i / pts_per_layer
            y = y_start + t * (y_end - y_start)
            
            # Subtle natural sagging / crowning profile
            if k == num_layers - 1:
                sag = 0.0012 * math.sin(t * math.pi)  # Soft convex crown on top
            elif k == 0:
                sag = 0.0  # Flat base resting on surface
            else:
                sag = -0.0004 * math.sin(t * math.pi) # Slight middle weight compression
                
            z = zk + sag
            points.append(Vector((y, z)))
            
        # Fold k (U-bend connecting Layer k to Layer k+1)
        if k < num_layers - 1:
            is_right = (y_end > y_start)
            sign = 1.0 if is_right else -1.0
            
            # Arc phi goes from -pi/2 to +pi/2, curving smoothly upward to next layer height
            for i in range(1, pts_per_fold + 1):
                phi = -math.pi / 2.0 + (i / pts_per_fold) * math.pi
                
                cy = y_end
                cz = zk + r
                
                fy = cy + sign * r * math.cos(phi)
                fz = cz + r * math.sin(phi)
                points.append(Vector((fy, fz)))
                
    return points

def build_folded_towel_mesh():
    bm = bmesh.new()
    path_pts = generate_towel_path()
    num_pts = len(path_pts)
    num_x = 45
    width = 0.28
    
    grid_verts = []
    
    for i, p_vec in enumerate(path_pts):
        row = []
        s_len = i / (num_pts - 1)  # Normalized continuous length along towel sheet
        
        # Slight side-bulge for realistic organic softness in stacked towel
        bulge = 1.0 + 0.018 * math.sin(s_len * math.pi * 5)
        
        for j in range(num_x):
            u_x = j / (num_x - 1)
            x = (u_x - 0.5) * width * bulge
            
            # Curved side hem droop for soft natural drape
            edge_dist = abs(u_x - 0.5) * 2.0
            droop = 0.0
            if edge_dist > 0.70:
                factor = (edge_dist - 0.70) / 0.30
                droop = -0.0028 * (factor ** 2)
                
            # Fluffy terry surface noise
            fluff = 0.0008 * (
                math.sin(x * 140.0 + p_vec.x * 110.0) * 
                math.cos(p_vec.y * 130.0 + s_len * 50.0)
            ) + 0.0005 * math.sin(x * 250.0 + p_vec.y * 210.0)
            
            # Dobby stripe zones have flatter woven texture
            is_stripe_zone = (0.035 <= s_len <= 0.145) or (0.855 <= s_len <= 0.965)
            if is_stripe_zone:
                fluff *= 0.20
                
            vx = x
            vy = p_vec.x
            vz = p_vec.y + droop + fluff
            
            v = bm.verts.new((vx, vy, vz))
            row.append(v)
            
        grid_verts.append(row)

    # Material assignment helper for decorative woven accent stripes near towel ends
    def get_stripe_mat(s):
        teal_ranges = [(0.04, 0.055), (0.125, 0.14), (0.86, 0.875), (0.945, 0.96)]
        green_ranges = [(0.06, 0.12), (0.88, 0.94)]
        border_ranges = [(0.035, 0.145), (0.855, 0.965)]

        for r in teal_ranges:
            if r[0] <= s <= r[1]:
                return 2  # Teal Stripe
        for r in green_ranges:
            if r[0] <= s <= r[1]:
                return 3  # Green Stripe
        for r in border_ranges:
            if r[0] <= s <= r[1]:
                return 4  # Border Weave
        return 0  # Sky Blue Terry

    # Construct single continuous quad mesh grid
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
        
    # Solidify modifier for realistic fabric sheet thickness
    mod_solid = towel_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.0062
    mod_solid.offset = 0.0
    mod_solid.use_rim = True

    # Subdivision Surface modifier for soft organic curves
    mod_sub = towel_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 3

    # Procedural Displace modifier for tactile terry cloth pile depth
    displace_tex = bpy.data.textures.new(name="TerryFluffNoise", type='CLOUDS')
    displace_tex.noise_scale = 0.012
    displace_tex.noise_depth = 4
    
    mod_disp = towel_obj.modifiers.new(name="TerryDisplace", type='DISPLACE')
    mod_disp.texture = displace_tex
    mod_disp.strength = 0.0018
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
