import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

def clear_scene():
    """Clear default objects from the scene."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.images):
        for item in block:
            block.remove(item)

def create_leaf_mesh(length=2.0, width=0.38, thickness=0.22, curl=0.22, cup=0.16, teeth_count=12):
    """
    Procedurally builds a thick, fleshy Agave leaf mesh with concavity, 
    small subtle triangular marginal teeth, a sharp terminal spine tip, 
    and vertex color attributes.
    """
    bm = bmesh.new()
    
    n_length = 36
    n_cross = 8  # 8 upper + 8 lower cross-section points
    
    verts_grid = []
    colors_grid = []
    
    # Palette colors (RGBA)
    c_base = (0.75, 0.82, 0.65, 1.0)       # Pale yellowish-white base
    c_body = (0.18, 0.38, 0.28, 1.0)       # Deep sage / blue-green body
    c_edge = (0.45, 0.60, 0.35, 1.0)       # Muted yellow-green edge
    c_spine = (0.32, 0.12, 0.05, 1.0)      # Dark reddish-brown tip spine
    
    for i in range(n_length + 1):
        u = i / n_length  # 0 to 1 along leaf length
        
        # Width profile: narrow base, wide middle body, smooth taper to tip
        if u < 0.15:
            w = width * (0.5 + 0.5 * (u / 0.15))
        elif u < 0.82:
            w = width * (1.0 - 0.22 * ((u - 0.15) / 0.67)**1.2)
        else:
            w = width * 0.78 * math.pow(max(0.0, (1.0 - u) / 0.18), 0.85)
            
        # Terminal spine zone (last 5% of leaf)
        is_spine = u > 0.95
        if is_spine:
            spine_t = (u - 0.95) / 0.05
            w = max(0.004, w * (1.0 - 0.7 * spine_t))
            
        # Succulent thickness profile (thick fleshy base tapering smoothly)
        th = thickness * (1.0 - 0.75 * (u**0.8))
        if is_spine:
            th = max(0.004, th * (1.0 - 0.5 * ( (u - 0.95) / 0.05 )))
            
        # Arching curvature along length
        z_arch = -curl * (u ** 2.0)
        y_pos = u * length
        
        # Small, subtle triangular teeth along leaf margins
        tooth_factor = 0.0
        if 0.15 <= u <= 0.85 and teeth_count > 0:
            u_rel = (u - 0.15) / 0.70
            phase = u_rel * teeth_count * math.pi * 2.0
            saw = math.sin(phase)
            if saw > 0.5:
                # Tiny, sharp triangular protrusion
                tooth_factor = math.pow((saw - 0.5) / 0.5, 1.5) * 0.018 * width
                
        row_verts = []
        row_colors = []
        
        # Upper surface cross-section (indices 0 to n_cross)
        for j in range(n_cross + 1):
            v_frac = (j / n_cross) * 2.0 - 1.0  # -1 (left edge) to +1 (right edge)
            abs_v = abs(v_frac)
            
            # Teeth offset applied only near extreme edges
            edge_offset = tooth_factor if abs_v > 0.88 else 0.0
            x = v_frac * (w + edge_offset)
            
            # Concave inner surface (cupped channel)
            cup_channel = cup * (1.0 - v_frac**2) * math.sin(min(1.0, u * 1.1) * math.pi * 0.9)
            z_top = z_arch + th * 0.38 * (1.0 - 0.25 * v_frac**2) - cup_channel
            
            p = Vector((x, y_pos, z_top))
            row_verts.append(bm.verts.new(p))
            
            # Color gradient
            if is_spine:
                col = c_spine
            elif u < 0.12:
                t_c = u / 0.12
                col = [c_base[c]*(1-t_c) + c_body[c]*t_c for c in range(4)]
            else:
                edge_t = abs_v**3.0
                col = [c_body[c]*(1-edge_t*0.35) + c_edge[c]*(edge_t*0.35) for c in range(4)]
            row_colors.append(col)
            
        # Lower surface cross-section (indices n_cross + 1 to 2 * n_cross - 1)
        for j in range(1, n_cross):
            v_frac = 1.0 - (j / n_cross) * 2.0  # +1 (right edge) to -1 (left edge)
            abs_v = abs(v_frac)
            
            edge_offset = tooth_factor if abs_v > 0.88 else 0.0
            x = v_frac * (w + edge_offset)
            
            # Thick convex outer surface (keeled back)
            keel = th * 0.62 * math.pow(max(0.0, 1.0 - v_frac**2), 0.75)
            z_bot = z_arch - keel
            
            p = Vector((x, y_pos, z_bot))
            row_verts.append(bm.verts.new(p))
            
            if is_spine:
                col = c_spine
            elif u < 0.12:
                t_c = u / 0.12
                col = [c_base[c]*(1-t_c) + c_body[c]*t_c for c in range(4)]
            else:
                col = c_body
            row_colors.append(col)
            
        verts_grid.append(row_verts)
        colors_grid.append(row_colors)
        
    # Build quad mesh faces
    num_per_row = len(verts_grid[0])
    for i in range(n_length):
        for j in range(num_per_row):
            j_next = (j + 1) % num_per_row
            v1 = verts_grid[i][j]
            v2 = verts_grid[i][j_next]
            v3 = verts_grid[i+1][j_next]
            v4 = verts_grid[i+1][j]
            bm.faces.new((v1, v2, v3, v4))
            
    # Cap the base
    bm.faces.new(reversed(verts_grid[0]))
    
    # Convert bmesh to Blender mesh
    mesh = bpy.data.meshes.new("AgaveLeaf")
    bm.to_mesh(mesh)
    bm.free()
    
    # Store vertex color attributes
    color_layer = mesh.color_attributes.new(name="Color", type='FLOAT_COLOR', domain='POINT')
    idx = 0
    for i in range(n_length + 1):
        for j in range(num_per_row):
            color_layer.data[idx].color = colors_grid[i][j]
            idx += 1
            
    mesh.update()
    return mesh

def create_agave_material():
    """Creates a waxy succulent material utilizing vertex color attributes."""
    mat = bpy.data.materials.new(name="AgaveMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    output_node = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf_node = nodes.new(type='ShaderNodeBsdfPrincipled')
    attr_node = nodes.new(type='ShaderNodeAttribute')
    attr_node.attribute_name = "Color"
    
    bsdf_node.inputs['Roughness'].default_value = 0.32
    if 'Subsurface Weight' in bsdf_node.inputs:
        bsdf_node.inputs['Subsurface Weight'].default_value = 0.18
        bsdf_node.inputs['Subsurface Radius'].default_value = (0.2, 0.45, 0.12)
    elif 'Subsurface' in bsdf_node.inputs:
        bsdf_node.inputs['Subsurface'].default_value = 0.18
        
    if 'Coat Weight' in bsdf_node.inputs:
        bsdf_node.inputs['Coat Weight'].default_value = 0.15
        bsdf_node.inputs['Coat Roughness'].default_value = 0.25
        
    links.new(attr_node.outputs['Color'], bsdf_node.inputs['Base Color'])
    links.new(bsdf_node.outputs['BSDF'], output_node.inputs['Surface'])
    
    return mat

def assemble_agave_plant():
    """Generates the full agave rosette with fibonacci arrangement."""
    clear_scene()
    
    master_leaf_mesh = create_leaf_mesh()
    material = create_agave_material()
    
    agave_obj_list = []
    num_leaves = 60
    golden_angle = 137.50776 * (math.pi / 180.0)
    
    random.seed(42)
    
    for k in range(num_leaves):
        t = k / float(num_leaves)  # 0 at central core, 1 at outer perimeter
        
        angle = k * golden_angle + random.uniform(-0.04, 0.04)
        r = 0.03 + 0.35 * (t ** 0.85)
        
        # Upright center leaves (12°), outward spreading outer leaves (70°)
        tilt_deg = 12.0 + 64.0 * (t ** 0.75) + random.uniform(-1.5, 1.5)
        tilt_rad = math.radians(tilt_deg)
        
        # Scaling layers
        if t < 0.15:
            scale_len = 0.38 + (t / 0.15) * 0.52
            scale_width = 0.45 + (t / 0.15) * 0.45
        elif t < 0.8:
            scale_len = 0.90 + 0.22 * math.sin((t - 0.15) / 0.65 * math.pi)
            scale_width = 0.90 + 0.12 * (t - 0.15)
        else:
            scale_len = 1.12 - 0.22 * ((t - 0.8) / 0.2)
            scale_width = 1.02 - 0.08 * ((t - 0.8) / 0.2)
            
        leaf_obj = bpy.data.objects.new(f"AgaveLeaf_{k:02d}", master_leaf_mesh)
        leaf_obj.data.materials.append(material)
        
        x_pos = r * math.cos(angle)
        y_pos = r * math.sin(angle)
        z_pos = -0.12 * (t ** 1.2)
        
        leaf_obj.location = (x_pos, y_pos, z_pos)
        
        rot_tilt = Euler((tilt_rad, 0.0, 0.0), 'XYZ')
        rot_yaw = Euler((0.0, 0.0, angle - math.pi / 2.0), 'XYZ')
        
        mat_rot = rot_yaw.to_matrix() @ rot_tilt.to_matrix()
        leaf_obj.rotation_euler = mat_rot.to_euler()
        
        # Preserve thick succulent proportions when scaling
        leaf_obj.scale = (scale_width, scale_len, scale_width * 0.95)
        
        bpy.context.collection.objects.link(leaf_obj)
        agave_obj_list.append(leaf_obj)
        
    # Join into a single object
    bpy.ops.object.select_all(action='DESELECT')
    for obj in agave_obj_list:
        obj.select_set(True)
        
    bpy.context.view_layer.objects.active = agave_obj_list[0]
    bpy.ops.object.join()
    
    agave_main = bpy.context.active_object
    agave_main.name = "Agave_Plant"
    
    # Enable smooth shading
    for poly in agave_main.data.polygons:
        poly.use_smooth = True
        
    # Center origin
    bpy.ops.object.origin_set(type='ORIGIN_CURSOR', center='MEDIAN')
    agave_main.location = (0.0, 0.0, 0.0)

assemble_agave_plant()
