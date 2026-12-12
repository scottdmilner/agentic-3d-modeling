import bpy
import bmesh
import math

def clear_scene():
    """Clear all existing objects and data blocks from the scene."""
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    
    for collection in [bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.curves]:
        for item in list(collection):
            collection.remove(item)

def create_pillow_mesh(width=0.62, length=0.44, height=0.18):
    """Generates a plump rectangular pillow cushion with an integrated seamless piping edge and natural cloth creases."""
    mesh = bpy.data.meshes.new("PillowMesh")
    pillow_obj = bpy.data.objects.new("LavenderPillow", mesh)
    bpy.context.collection.objects.link(pillow_obj)
    
    bm = bmesh.new()
    
    # Base cube centered at origin [-1, 1]
    bmesh.ops.create_cube(bm, size=2.0)
    
    # Subdivide cube to create high resolution uniform quad grid
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=34, use_grid_fill=True)
    
    half_w = width / 2.0
    half_l = length / 2.0
    half_h = height / 2.0
    
    corners = [(1.0, 1.0), (-1.0, 1.0), (1.0, -1.0), (-1.0, -1.0)]
    
    for v in bm.verts:
        u = v.co.x   # in [-1, 1]
        v_y = v.co.y # in [-1, 1]
        w = v.co.z   # in [-1, 1]
        
        # Smooth continuous radial normal vector for side offsets
        r = math.sqrt(u * u + v_y * v_y) + 1e-6
        nx = u / r
        ny = v_y / r
        
        # Plump cushion volume envelope (cosine dome)
        puff_x = math.cos(u * math.pi * 0.47)
        puff_y = math.cos(v_y * math.pi * 0.47)
        puff = max(0.0, puff_x * puff_y)
        
        # Organic corner pinch (pillow structural tension)
        corner_dist_sq = (abs(u)**3.2 + abs(v_y)**3.2) / 2.0
        corner_pinch = 1.0 - 0.07 * corner_dist_sq
        
        # Base position mapping
        x = u * half_w * corner_pinch
        y = v_y * half_l * corner_pinch
        
        # Height deformation based on distance from equator (w=0)
        abs_w = abs(w)
        z_factor = (abs_w ** 0.55) * 0.12 + (puff ** 0.72) * 0.88
        
        # Flatten bottom slightly for resting weight sags
        base_h = half_h if w >= 0 else half_h * 0.80
        z_base = w * base_h * z_factor
        
        # --- Multi-layered realistic organic fabric wrinkles ---
        
        # 1. Corner tension wrinkles radiating inward along force lines
        wrinkle_corner = 0.0
        for cx, cy in corners:
            du = u - cx
            dv = v_y - cy
            dist = math.sqrt(du * du + dv * dv) + 1e-5
            angle = math.atan2(dv, du)
            
            wave = (
                math.sin(angle * 5.0 + dist * 15.0) * math.exp(-dist * 2.6) * 0.0035 +
                math.cos(angle * 9.0 - dist * 24.0) * math.exp(-dist * 3.8) * 0.0018
            )
            wrinkle_corner += wave
            
        # 2. Directional diagonal compression folds across body
        u_d1 = (u + v_y) * 0.7071
        u_d2 = (-u + v_y) * 0.7071
        diag_creases = (
            math.sin(u_d1 * 16.0 + math.sin(u_d2 * 8.0)) * math.cos(u_d2 * 10.0) * 0.0030 * puff +
            math.cos(u_d2 * 21.0 + math.cos(u_d1 * 12.0)) * 0.0020 * puff
        )
        
        # 3. Asymmetric non-periodic surface cloth sags
        organic_sags = (
            math.sin(u * 12.7 + v_y * 8.4 + 0.8) * math.cos(u * 6.8 - v_y * 15.1) * 0.0032 +
            math.sin(u * 22.4 - v_y * 17.6 + 1.9) * 0.0018 +
            math.cos(u * 28.5 + v_y * 24.1) * 0.0012
        ) * puff
        
        # 4. Continuous perimeter edge irregularities
        edge_dist = max(abs(u), abs(v_y))
        edge_factor = max(0.0, (edge_dist - 0.45) / 0.55)
        edge_wobble_z = math.cos(u * 17.0 + v_y * 13.0) * 0.0022 * edge_factor
        edge_wobble_xy = math.sin(u * 14.0 - v_y * 12.0) * 0.0025 * edge_factor
        
        # Apply smooth XY wobble along continuous outward normal
        x += nx * edge_wobble_xy
        y += ny * edge_wobble_xy
        
        # Apply total Z wrinkle offset
        total_wrinkles = wrinkle_corner + diag_creases + organic_sags + edge_wobble_z
        z = z_base + total_wrinkles * (0.2 + 0.8 * abs_w)
        
        # --- Integrated Piping Seam Profile ---
        # Seamlessly bulge out around the equator (|w| < 0.12) to form piping
        if abs_w < 0.12:
            piping_factor = math.cos((w / 0.12) * (math.pi / 2.0)) ** 2
            piping_bulge = 0.0048 * piping_factor
            
            # Tuck in slightly above and below seam for stitched fabric tension
            seam_tuck = 0.0015 * math.sin((abs_w / 0.12) * math.pi)
            
            x += nx * (piping_bulge - seam_tuck)
            y += ny * (piping_bulge - seam_tuck)
            
        v.co.x = x
        v.co.y = y
        v.co.z = z
        
    bm.to_mesh(mesh)
    bm.free()
    
    return pillow_obj

def add_wrinkle_modifiers(pillow_obj):
    """Applies multi-layered noise displacement and subdivision modifiers for natural fabric appearance."""
    # Structural soft fabric folds displacement
    texture_folds = bpy.data.textures.new("ClothFoldsTexture", type='CLOUDS')
    texture_folds.noise_scale = 0.18
    texture_folds.noise_depth = 4
    
    mod_folds = pillow_obj.modifiers.new(name="ClothFolds", type='DISPLACE')
    mod_folds.texture = texture_folds
    mod_folds.strength = 0.0035
    mod_folds.mid_level = 0.5
    
    # Micro surface wrinkle texture displacement
    texture_micro = bpy.data.textures.new("MicroWrinklesTexture", type='CLOUDS')
    texture_micro.noise_scale = 0.04
    texture_micro.noise_depth = 3
    
    mod_micro = pillow_obj.modifiers.new(name="MicroWrinkles", type='DISPLACE')
    mod_micro.texture = texture_micro
    mod_micro.strength = 0.0012
    mod_micro.mid_level = 0.5
    
    # Smooth subdivision surface
    subsurf = pillow_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

def create_lavender_material():
    """Builds a soft light lavender fabric shader with sheen and subtle bump mapping."""
    mat = bpy.data.materials.new(name="LightLavenderFabric")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    
    nodes.clear()
    
    node_output = nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])
    
    lavender_color = (0.71, 0.65, 0.83, 1.0)
    
    def set_inp(name, val):
        if name in node_bsdf.inputs:
            node_bsdf.inputs[name].default_value = val

    set_inp('Base Color', lavender_color)
    set_inp('Roughness', 0.80)
    
    # Translucency for soft cloth feel
    set_inp('Subsurface Weight', 0.18)
    set_inp('Subsurface Radius', (0.8, 0.7, 0.9))
    set_inp('Subsurface Color', (0.76, 0.70, 0.87, 1.0))
    
    # Micro-fuzz fabric sheen
    set_inp('Sheen Weight', 0.70)
    set_inp('Sheen Tint', (0.9, 0.85, 1.0, 1.0))
    
    # Procedural woven texture bump
    tex_noise = nodes.new(type='ShaderNodeTexNoise')
    tex_noise.inputs['Scale'].default_value = 160.0
    tex_noise.inputs['Detail'].default_value = 3.0
    
    node_bump = nodes.new(type='ShaderNodeBump')
    node_bump.inputs['Strength'].default_value = 0.025
    node_bump.inputs['Distance'].default_value = 0.001
    
    fac_output = tex_noise.outputs.get('Fac') or tex_noise.outputs.get('Factor') or tex_noise.outputs[0]
    links.new(fac_output, node_bump.inputs['Height'])
    links.new(node_bump.outputs['Normal'], node_bsdf.inputs['Normal'])
    
    return mat

def main():
    clear_scene()
    
    width, length, height = 0.62, 0.44, 0.18
    
    # 1. Generate cushion mesh with integrated seam and cloth folds
    pillow = create_pillow_mesh(width=width, length=length, height=height)
    
    # 2. Smooth shading
    bpy.ops.object.select_all(action='DESELECT')
    pillow.select_set(True)
    bpy.context.view_layer.objects.active = pillow
    bpy.ops.object.shade_smooth()
    
    # 3. Modifiers for surface folds and subdivision
    add_wrinkle_modifiers(pillow)
    
    # 4. Lavender fabric material
    lavender_mat = create_lavender_material()
    if len(pillow.data.materials) == 0:
        pillow.data.materials.append(lavender_mat)
    else:
        pillow.data.materials[0] = lavender_mat

    # 5. Position flat at origin (Z = 0)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bbox = pillow.bound_box
    min_z = min(corner[2] for corner in bbox)
    pillow.location.z -= min_z

if __name__ == "__main__":
    main()
