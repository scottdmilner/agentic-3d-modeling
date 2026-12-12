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

def create_leaf_mesh(length=1.3, max_width=0.25, max_thickness=0.085):
    """
    Procedurally creates a single fleshy agave leaf mesh with:
    - Deep 3D volume (concave top channel, convex bottom keel)
    - Realistic lanceolate width profile
    - Small, sharp marginal barbs along edges (not long sticks)
    - Short, sharp terminal spine tip
    """
    bm = bmesh.new()
    
    n_len = 32
    n_top = 7   # profile points across top surface
    n_bot = 7   # profile points across bottom surface
    
    # Palette for vertex color attributes (natural blue-green agave gradient)
    c_base  = (0.68, 0.76, 0.58, 1.0)  # Pale yellowish-green base
    c_body  = (0.16, 0.38, 0.27, 1.0)  # Deep sage / blue-green body
    c_edge  = (0.38, 0.54, 0.35, 1.0)  # Light green edge accent
    c_spine = (0.26, 0.09, 0.05, 1.0)  # Dark reddish-brown spine tip
    
    grid_verts = []
    grid_colors = []
    
    for i in range(n_len + 1):
        u = i / n_len  # normalized length from base (0.0) to tip (1.0)
        
        # Leaf width profile (narrow base, expanding mid-section, tapering tip)
        if u < 0.12:
            w_factor = 0.45 + 0.55 * (u / 0.12)
        elif u < 0.40:
            t_w = (u - 0.12) / 0.28
            w_factor = 1.0 - 0.08 * (1.0 - math.sin(t_w * math.pi * 0.5))
        elif u < 0.88:
            t_w = (u - 0.40) / 0.48
            w_factor = 1.0 - 0.75 * (t_w ** 1.3)
        else:
            t_w = (u - 0.88) / 0.12
            w_factor = 0.25 * (1.0 - t_w ** 1.5)
            
        w = max_width * w_factor
        
        # Thickness profile for 3D fleshy volume
        if u < 0.88:
            th_top = max_thickness * (1.0 - 0.45 * u)
            th_bot = max_thickness * (1.35 - 0.75 * u)
        else:
            t_w = (u - 0.88) / 0.12
            th_top = max_thickness * 0.55 * (1.0 - t_w)
            th_bot = max_thickness * 0.60 * (1.0 - t_w)
            
        # Natural axial bend
        y_pos = u * length
        z_arch = -0.10 * (u ** 1.8) + 0.025 * math.sin(math.pi * u)
        
        # Small marginal barbs (discrete small triangular teeth along the margin)
        tooth_dx = 0.0
        tooth_dy = 0.0
        if 0.15 < u < 0.86:
            teeth_freq = 15.0
            phase = (u - 0.15) / 0.71 * teeth_freq * math.pi * 2.0
            saw = math.sin(phase)
            if saw > 0.55:
                tooth_mag = ((saw - 0.55) / 0.45) ** 2
                tooth_dx = tooth_mag * 0.014 * max_width  # Very small barb protrusion
                tooth_dy = tooth_mag * 0.005 * length     # Slightly angled forward
                
        row_verts = []
        row_colors = []
        
        # 1. Top surface profile (concave channel)
        for j in range(n_top):
            s = (j / (n_top - 1)) * 2.0 - 1.0  # -1 (left edge) to +1 (right edge)
            
            is_edge = abs(abs(s) - 1.0) < 0.01
            x = s * w
            y = y_pos
            if is_edge:
                x += (tooth_dx if s > 0 else -tooth_dx)
                y += tooth_dy
                
            # Concave channel (depressed along central axis)
            channel = th_top * (s**2 - 0.45) * 0.65
            z = z_arch + channel
            
            v = bm.verts.new(Vector((x, y, z)))
            row_verts.append(v)
            
            # Vertex color assignment
            if u > 0.93:
                col = c_spine
            elif u < 0.12:
                f = u / 0.12
                col = [c_base[c]*(1-f) + c_body[c]*f for c in range(4)]
            else:
                edge_f = (abs(s) ** 2) * 0.45
                col = [c_body[c]*(1-edge_f) + c_edge[c]*edge_f for c in range(4)]
            row_colors.append(col)
            
        # 2. Bottom surface profile (convex rounded keel)
        for j in range(1, n_bot - 1):
            s = 1.0 - (j / (n_bot - 1)) * 2.0  # +1 down to -1
            
            x = s * w
            y = y_pos
            
            # Deep convex keel
            keel = th_bot * math.sqrt(max(0.0, 1.0 - (s * 0.95)**2))
            z = z_arch - keel
            
            v = bm.verts.new(Vector((x, y, z)))
            row_verts.append(v)
            
            if u > 0.93:
                col = c_spine
            elif u < 0.12:
                f = u / 0.12
                col = [c_base[c]*(1-f) + c_body[c]*f for c in range(4)]
            else:
                col = c_body
            row_colors.append(col)
            
        grid_verts.append(row_verts)
        grid_colors.append(row_colors)
        
    num_per_row = len(grid_verts[0])
    
    # Connect length grid faces
    for i in range(n_len):
        for j in range(num_per_row):
            j_next = (j + 1) % num_per_row
            v1 = grid_verts[i][j]
            v2 = grid_verts[i][j_next]
            v3 = grid_verts[i+1][j_next]
            v4 = grid_verts[i+1][j]
            bm.faces.new((v1, v2, v3, v4))
            
    # Cap the leaf base
    bm.faces.new(reversed(grid_verts[0]))
    
    # Sharp terminal spine tip vertex
    tip_v = bm.verts.new(Vector((0.0, length * 1.025, -0.10 + 0.025*math.sin(math.pi))))
    for j in range(num_per_row):
        j_next = (j + 1) % num_per_row
        v1 = grid_verts[n_len][j]
        v2 = grid_verts[n_len][j_next]
        bm.faces.new((v1, v2, tip_v))
        
    mesh = bpy.data.meshes.new("AgaveLeaf")
    bm.to_mesh(mesh)
    bm.free()
    
    # Store vertex colors
    color_layer = mesh.color_attributes.new(name="Color", type='FLOAT_COLOR', domain='POINT')
    idx = 0
    for i in range(n_len + 1):
        for j in range(num_per_row):
            color_layer.data[idx].color = grid_colors[i][j]
            idx += 1
    if idx < len(color_layer.data):
        color_layer.data[idx].color = c_spine
        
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
        bsdf_node.inputs['Subsurface Radius'].default_value = (0.25, 0.45, 0.12)
    elif 'Subsurface' in bsdf_node.inputs:
        bsdf_node.inputs['Subsurface'].default_value = 0.18
        
    if 'Coat Weight' in bsdf_node.inputs:
        bsdf_node.inputs['Coat Weight'].default_value = 0.15
        bsdf_node.inputs['Coat Roughness'].default_value = 0.25
        
    links.new(attr_node.outputs['Color'], bsdf_node.inputs['Base Color'])
    links.new(bsdf_node.outputs['BSDF'], output_node.inputs['Surface'])
    
    return mat

def assemble_agave_plant():
    """Assembles a compact, dense rosette of thick agave leaves using phyllotaxis."""
    clear_scene()
    
    master_leaf_mesh = create_leaf_mesh(length=1.3, max_width=0.25, max_thickness=0.085)
    material = create_agave_material()
    
    agave_obj_list = []
    num_leaves = 56
    golden_angle = math.radians(137.50776)
    
    random.seed(42)
    
    for k in range(num_leaves):
        t = k / float(num_leaves - 1)  # 0 at central core, 1 at outer base
        
        angle = k * golden_angle + random.uniform(-0.03, 0.03)
        
        # Radial stem offset
        r = 0.02 + 0.32 * (t ** 0.8)
        
        # Tilt angle: inner leaves stand upright (~82°), outer leaves spread open (~20°)
        tilt_deg = 82.0 - 62.0 * (t ** 0.75) + random.uniform(-1.5, 1.5)
        tilt_rad = math.radians(tilt_deg)
        
        # Leaf scaling across layers
        if t < 0.15:
            # Inner spear leaves
            scale_len = 0.40 + (t / 0.15) * 0.45
            scale_width = 0.45 + (t / 0.15) * 0.45
            scale_thick = 0.50 + (t / 0.15) * 0.45
        elif t < 0.75:
            # Mature middle leaves
            t_mid = (t - 0.15) / 0.60
            scale_len = 0.85 + 0.25 * math.sin(t_mid * math.pi)
            scale_width = 0.90 + 0.15 * t_mid
            scale_thick = 0.95 + 0.10 * t_mid
        else:
            # Outer mature leaves
            t_outer = (t - 0.75) / 0.25
            scale_len = 1.10 - 0.15 * t_outer
            scale_width = 1.05 - 0.05 * t_outer
            scale_thick = 1.05 - 0.10 * t_outer
            
        leaf_obj = bpy.data.objects.new(f"AgaveLeaf_{k:02d}", master_leaf_mesh)
        leaf_obj.data.materials.append(material)
        
        # Positional offsets
        x_pos = r * math.cos(angle)
        y_pos = r * math.sin(angle)
        z_pos = -0.12 * (t ** 1.3)
        
        leaf_obj.location = (x_pos, y_pos, z_pos)
        
        # Orientation: tilt away from center axis and rotate around rosette center
        rot_tilt = Euler((tilt_rad, 0.0, 0.0), 'XYZ')
        rot_yaw = Euler((0.0, 0.0, angle - math.pi / 2.0), 'XYZ')
        
        mat_rot = rot_yaw.to_matrix() @ rot_tilt.to_matrix()
        leaf_obj.rotation_euler = mat_rot.to_euler()
        
        leaf_obj.scale = (scale_width, scale_len, scale_thick)
        
        bpy.context.collection.objects.link(leaf_obj)
        agave_obj_list.append(leaf_obj)
        
    # Join all leaves into a single unified object
    bpy.ops.object.select_all(action='DESELECT')
    for obj in agave_obj_list:
        obj.select_set(True)
        
    bpy.context.view_layer.objects.active = agave_obj_list[0]
    bpy.ops.object.join()
    
    agave_main = bpy.context.active_object
    agave_main.name = "Agave_Plant"
    
    for poly in agave_main.data.polygons:
        poly.use_smooth = True
        
    # Center origin at the bottom base
    bpy.ops.object.origin_set(type='ORIGIN_CURSOR', center='MEDIAN')
    agave_main.location = (0.0, 0.0, 0.0)

assemble_agave_plant()
