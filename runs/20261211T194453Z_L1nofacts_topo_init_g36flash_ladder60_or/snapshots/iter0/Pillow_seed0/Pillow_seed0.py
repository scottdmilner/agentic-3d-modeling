import bpy
import bmesh
import math

def clear_scene():
    """Clear all objects and existing data blocks from the scene."""
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    
    for collection in [bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.curves]:
        for item in list(collection):
            collection.remove(item)

def create_pillow_mesh(width=0.62, length=0.42, height=0.18):
    """Generates a plump pillow cushion mesh with corner tension wrinkles and organic edge deformation."""
    mesh = bpy.data.meshes.new("PillowMesh")
    pillow_obj = bpy.data.objects.new("LavenderPillow", mesh)
    bpy.context.collection.objects.link(pillow_obj)
    
    bm = bmesh.new()
    
    # Create base cube from -1 to 1 on all axes
    bmesh.ops.create_cube(bm, size=2.0)
    
    # Subdivide edges to get high detail density for procedural deformation
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=28, use_grid_fill=True)
    
    half_w = width / 2.0
    half_l = length / 2.0
    half_h = height / 2.0
    
    # Transform vertices to create plush pillow shape with folds
    for v in bm.verts:
        u = v.co.x  # in [-1, 1]
        v_y = v.co.y  # in [-1, 1]
        w = v.co.z  # in [-1, 1]
        
        # Plumpness envelope profile
        puff_x = math.cos(u * math.pi * 0.46)
        puff_y = math.cos(v_y * math.pi * 0.46)
        puff = max(0.0, puff_x * puff_y)
        
        height_factor = puff ** 0.82
        
        # Pinch corners inward slightly
        corner_pinch = 1.0 - 0.11 * (abs(u * v_y) ** 1.4)
        
        x = u * half_w * corner_pinch
        y = v_y * half_l * corner_pinch
        
        z_sign = 1.0 if w >= 0 else -1.0
        z_base = w * half_h * (0.18 + 0.82 * height_factor)
        
        # Flatten bottom slightly for resting weight look
        if w < 0:
            z_base *= 0.78
            
        # Radiating tension wrinkles originating from the 4 corners
        corners = [(1.0, 1.0), (-1.0, 1.0), (1.0, -1.0), (-1.0, -1.0)]
        wrinkle_z = 0.0
        for cx, cy in corners:
            du = u - cx
            dv = v_y - cy
            dist = math.sqrt(du * du + dv * dv) + 1e-5
            angle = math.atan2(dv, du)
            
            wave = math.sin(angle * 4.0 + dist * 15.0) * math.exp(-dist * 2.8)
            wrinkle_z += wave * 0.0038
            
        # Transverse belly folds across the central mass
        belly_crease = (
            math.sin(u * 11.0 + v_y * 7.5) * math.cos(u * 6.5 - v_y * 8.5) * 0.0032 * puff
        )
        
        # Organic edge irregularities
        edge_dist = max(abs(u), abs(v_y))
        edge_wobble_z = 0.0
        edge_wobble_xy = 0.0
        if edge_dist > 0.55:
            ew_factor = (edge_dist - 0.55) / 0.45
            edge_wobble_z = math.sin(u * 22.0 + v_y * 17.0) * 0.0028 * ew_factor
            edge_wobble_xy = math.cos(u * 19.0 - v_y * 21.0) * 0.0035 * ew_factor
            
        x += edge_wobble_xy * (1.0 if u >= 0 else -1.0)
        y += edge_wobble_xy * (1.0 if v_y >= 0 else -1.0)
        z = z_base + (wrinkle_z + belly_crease + edge_wobble_z) * z_sign
        
        v.co.x = x
        v.co.y = y
        v.co.z = z
        
    bm.to_mesh(mesh)
    bm.free()
    
    return pillow_obj

def create_piping_seam(width=0.62, length=0.42, num_points=180):
    """Creates a continuous tubular piping border seam along the outer perimeter."""
    half_w = width * 0.488
    half_l = length * 0.488
    
    curve_data = bpy.data.curves.new(name="PipingCurve", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = 0.0042
    curve_data.bevel_resolution = 4
    
    spline = curve_data.splines.new('POLY')
    spline.use_cyclic_u = True
    spline.points.add(num_points - 1)
    
    n = 3.2  # Superellipse factor for rounded rectangular border
    for i in range(num_points):
        t = (i / num_points) * 2.0 * math.pi
        cos_t = math.cos(t)
        sin_t = math.sin(t)
        
        sgn_x = 1.0 if cos_t >= 0 else -1.0
        sgn_y = 1.0 if sin_t >= 0 else -1.0
        
        px = sgn_x * (abs(cos_t) ** (2.0 / n)) * half_w
        py = sgn_y * (abs(sin_t) ** (2.0 / n)) * half_l
        
        # Subtle organic undulating variation in height along piping
        pz = math.sin(t * 7.0) * 0.0022 + math.cos(t * 4.0) * 0.0016
        
        spline.points[i].co = (px, py, pz, 1.0)
        
    piping_obj = bpy.data.objects.new("PipingSeam", curve_data)
    bpy.context.collection.objects.link(piping_obj)
    
    # Convert curve path into mesh
    bpy.context.view_layer.objects.active = piping_obj
    piping_obj.select_set(True)
    bpy.ops.object.convert(target='MESH')
    
    return piping_obj

def add_wrinkle_modifiers(pillow_obj):
    """Applies displacement modifiers for multi-layered organic fabric wrinkles and subsurf."""
    # Major structural fabric folds
    texture_folds = bpy.data.textures.new("ClothFoldsTexture", type='CLOUDS')
    texture_folds.noise_scale = 0.14
    texture_folds.noise_depth = 3
    
    mod_folds = pillow_obj.modifiers.new(name="ClothFolds", type='DISPLACE')
    mod_folds.texture = texture_folds
    mod_folds.strength = 0.0038
    mod_folds.mid_level = 0.5
    
    # Fine micro surface wrinkles
    texture_micro = bpy.data.textures.new("MicroWrinklesTexture", type='CLOUDS')
    texture_micro.noise_scale = 0.035
    texture_micro.noise_depth = 4
    
    mod_micro = pillow_obj.modifiers.new(name="MicroWrinkles", type='DISPLACE')
    mod_micro.texture = texture_micro
    mod_micro.strength = 0.0014
    mod_micro.mid_level = 0.5
    
    # Final smooth subdivision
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
    
    # Light pastel lavender color
    lavender_color = (0.71, 0.65, 0.83, 1.0)
    
    def set_inp(name, val):
        if name in node_bsdf.inputs:
            node_bsdf.inputs[name].default_value = val

    set_inp('Base Color', lavender_color)
    set_inp('Roughness', 0.80)
    
    # Soft subsurface glow for realistic fabric translucency
    set_inp('Subsurface Weight', 0.18)
    set_inp('Subsurface Radius', (0.8, 0.7, 0.9))
    set_inp('Subsurface Color', (0.76, 0.70, 0.87, 1.0))
    
    # Sheen highlights for fabric micro-fuzz
    set_inp('Sheen Weight', 0.70)
    set_inp('Sheen Tint', (0.9, 0.85, 1.0, 1.0))
    
    # Fine procedural woven bump texture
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
    
    width, length, height = 0.62, 0.42, 0.17
    
    # 1. Generate base cushion mesh
    pillow = create_pillow_mesh(width=width, length=length, height=height)
    
    # 2. Generate outer edge piping seam
    piping = create_piping_seam(width=width, length=length)
    
    # 3. Join piping seam into cushion object
    bpy.ops.object.select_all(action='DESELECT')
    piping.select_set(True)
    pillow.select_set(True)
    bpy.context.view_layer.objects.active = pillow
    bpy.ops.object.join()
    
    # 4. Apply smooth shading
    bpy.ops.object.shade_smooth()
    
    # 5. Add organic wrinkle displacement & subdivision modifiers
    add_wrinkle_modifiers(pillow)
    
    # 6. Apply light lavender material shader
    lavender_mat = create_lavender_material()
    if len(pillow.data.materials) == 0:
        pillow.data.materials.append(lavender_mat)
    else:
        pillow.data.materials[0] = lavender_mat

    # 7. Rest pillow flat at ground level (Z = 0)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bbox = pillow.bound_box
    min_z = min(corner[2] for corner in bbox)
    pillow.location.z -= min_z

if __name__ == "__main__":
    main()
