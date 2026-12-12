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

def create_leaf_mesh(length=1.3, width=0.42, thickness=0.16, curl=0.25, cup=0.08, teeth_count=12):
    """
    Procedurally builds a detailed 3D Agave leaf mesh with concavity, broad fleshy lanceolate shape,
    marginal teeth, a sharp terminal tip, and vertex color attributes.
    """
    bm = bmesh.new()
    
    n_length = 24
    n_cross = 6
    
    verts_grid = []
    colors_grid = []
    
    # Base palette colors (RGBA)
    c_base = (0.75, 0.82, 0.65, 1.0)       # Pale base
    c_body = (0.20, 0.42, 0.30, 1.0)       # Deep sage blue-green body
    c_edge = (0.50, 0.65, 0.38, 1.0)       # Light green margin
    c_spine = (0.32, 0.10, 0.05, 1.0)      # Reddish brown tip spine
    
    for i in range(n_length + 1):
        u = i / n_length  # 0 to 1 along leaf length
        
        # Broad lanceolate leaf width profile (thick attachment base, broad middle, tapered tip)
        if u < 0.25:
            w_factor = 0.4 + 0.6 * (u / 0.25)**0.8
        elif u < 0.8:
            w_factor = 1.0 - 0.35 * ((u - 0.25) / 0.55)**1.2
        else:
            w_factor = 0.65 * (1.0 - (u - 0.8) / 0.2)**0.7
            
        w = max(0.005, width * w_factor)
        
        # Fleshy thickness profile along length
        th_factor = 1.1 - 0.7 * (u**0.8)
        th = max(0.005, thickness * th_factor)
        
        # Concave channel on top surface
        cup_val = cup * math.sin(math.pi * min(1.0, u / 0.85))
        
        # Natural outward curving arch
        z_arch = -curl * (u**1.8)
        y_pos = u * length
        
        # Marginal teeth displacement
        tooth_val = 0.0
        if 0.12 < u < 0.85 and teeth_count > 0:
            phase = (u - 0.12) / 0.73 * teeth_count * math.pi * 2.0
            saw = math.sin(phase)
            if saw > 0.3:
                tooth_val = (saw - 0.3) * 0.05 * width
                
        is_spine = u > 0.95
        
        row_verts = []
        row_colors = []
        
        # Top surface cross section (indices 0 to n_cross)
        for j in range(n_cross + 1):
            v_frac = (j / n_cross) * 2.0 - 1.0  # -1 (left edge) to +1 (right edge)
            
            x = v_frac * (w + (tooth_val if abs(v_frac) > 0.85 else 0.0))
            
            profile_factor = 1.0 - v_frac**2
            z_top = z_arch + th * 0.5 * profile_factor - cup_val * profile_factor
            
            p = Vector((x, y_pos, z_top))
            row_verts.append(bm.verts.new(p))
            
            # Vertex color gradient calculation
            if is_spine:
                col = c_spine
            elif u < 0.15:
                t_c = u / 0.15
                col = [c_base[c]*(1-t_c) + c_body[c]*t_c for c in range(4)]
            else:
                edge_t = abs(v_frac)**2
                col = [c_body[c]*(1-edge_t*0.4) + c_edge[c]*(edge_t*0.4) for c in range(4)]
            row_colors.append(col)
            
        # Bottom surface cross section (indices n_cross+1 to 2*n_cross-1)
        for j in range(1, n_cross):
            v_frac = 1.0 - (j / n_cross) * 2.0  # +1 (right edge) to -1 (left edge)
            
            x = v_frac * (w + (tooth_val if abs(v_frac) > 0.85 else 0.0))
            
            profile_factor = (1.0 - v_frac**2)**0.7
            z_bot = z_arch - th * 0.5 * profile_factor
            
            p = Vector((x, y_pos, z_bot))
            row_verts.append(bm.verts.new(p))
            
            if is_spine:
                col = c_spine
            elif u < 0.15:
                t_c = u / 0.15
                col = [c_base[c]*(1-t_c) + c_body[c]*t_c for c in range(4)]
            else:
                col = c_body
            row_colors.append(col)
            
        verts_grid.append(row_verts)
        colors_grid.append(row_colors)
        
    # Construct quads along length and profile
    num_per_row = len(verts_grid[0])
    for i in range(n_length):
        for j in range(num_per_row):
            j_next = (j + 1) % num_per_row
            v1 = verts_grid[i][j]
            v2 = verts_grid[i][j_next]
            v3 = verts_grid[i+1][j_next]
            v4 = verts_grid[i+1][j]
            bm.faces.new((v1, v2, v3, v4))
            
    # Cap base and tip
    bm.faces.new(reversed(verts_grid[0]))
    bm.faces.new(verts_grid[n_length])
    
    mesh = bpy.data.meshes.new("AgaveLeaf")
    bm.to_mesh(mesh)
    bm.free()
    
    # Store vertex colors
    color_layer = mesh.color_attributes.new(name="Color", type='FLOAT_COLOR', domain='POINT')
    idx = 0
    for i in range(n_length + 1):
        for j in range(num_per_row):
            color_layer.data[idx].color = colors_grid[i][j]
            idx += 1
            
    mesh.update()
    return mesh

def create_agave_material():
    """Creates a waxy succulent material using vertex attributes."""
    mat = bpy.data.materials.new(name="AgaveMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    
    nodes.clear()
    
    output_node = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf_node = nodes.new(type='ShaderNodeBsdfPrincipled')
    attr_node = nodes.new(type='ShaderNodeAttribute')
    attr_node.attribute_name = "Color"
    
    bsdf_node.inputs['Roughness'].default_value = 0.35
    if 'Subsurface Weight' in bsdf_node.inputs:
        bsdf_node.inputs['Subsurface Weight'].default_value = 0.15
        bsdf_node.inputs['Subsurface Radius'].default_value = (0.2, 0.4, 0.1)
    elif 'Subsurface' in bsdf_node.inputs:
        bsdf_node.inputs['Subsurface'].default_value = 0.15
        
    links.new(attr_node.outputs['Color'], bsdf_node.inputs['Base Color'])
    links.new(bsdf_node.outputs['BSDF'], output_node.inputs['Surface'])
    
    return mat

def assemble_agave_plant():
    """Assembles the broad, fleshy agave leaves into a compact rosette arrangement."""
    clear_scene()
    
    master_leaf_mesh = create_leaf_mesh()
    material = create_agave_material()
    
    agave_obj_list = []
    num_leaves = 48
    golden_angle = 137.50776 * (math.pi / 180.0)
    
    random.seed(42)
    
    for k in range(num_leaves):
        t = k / float(num_leaves - 1) if num_leaves > 1 else 0.0
        
        angle = k * golden_angle + random.uniform(-0.03, 0.03)
        
        # Spiral position from center
        r = 0.03 + 0.28 * (t ** 0.8)
        
        # Tilt angle: central leaves upright (6°), outer leaves arching outward (72°)
        tilt_deg = 6.0 + 66.0 * (t ** 0.8) + random.uniform(-1.5, 1.5)
        tilt_rad = math.radians(tilt_deg)
        
        # Scaling across concentric rosette layers
        if t < 0.15:
            # Young inner spear leaves
            s_len = 0.4 + (t / 0.15) * 0.45
            s_width = 0.5 + (t / 0.15) * 0.4
        elif t < 0.8:
            # Full mature leaves
            t_mid = (t - 0.15) / 0.65
            s_len = 0.85 + 0.25 * math.sin(t_mid * math.pi)
            s_width = 0.9 + 0.15 * t_mid
        else:
            # Outer perimeter leaves (broad and sturdy)
            t_out = (t - 0.8) / 0.2
            s_len = 1.1 - 0.2 * t_out
            s_width = 1.05 - 0.05 * t_out
            
        leaf_obj = bpy.data.objects.new(f"AgaveLeaf_{k:02d}", master_leaf_mesh)
        leaf_obj.data.materials.append(material)
        
        x_pos = r * math.cos(angle)
        y_pos = r * math.sin(angle)
        z_pos = -0.12 * (t ** 1.3)
        
        leaf_obj.location = (x_pos, y_pos, z_pos)
        
        rot_tilt = Euler((tilt_rad, 0.0, 0.0), 'XYZ')
        rot_yaw = Euler((0.0, 0.0, angle - math.pi / 2.0), 'XYZ')
        mat_rot = rot_yaw.to_matrix() @ rot_tilt.to_matrix()
        leaf_obj.rotation_euler = mat_rot.to_euler()
        
        leaf_obj.scale = (s_width, s_len, s_width * 0.85)
        
        bpy.context.collection.objects.link(leaf_obj)
        agave_obj_list.append(leaf_obj)
        
    # Combine all leaves into a single unified object
    bpy.ops.object.select_all(action='DESELECT')
    for obj in agave_obj_list:
        obj.select_set(True)
        
    bpy.context.view_layer.objects.active = agave_obj_list[0]
    bpy.ops.object.join()
    
    agave_main = bpy.context.active_object
    agave_main.name = "Agave_Plant"
    
    for poly in agave_main.data.polygons:
        poly.use_smooth = True
        
    bpy.ops.object.origin_set(type='ORIGIN_CURSOR', center='MEDIAN')
    agave_main.location = (0.0, 0.0, 0.0)

assemble_agave_plant()
