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

def create_leaf_mesh(length=1.8, max_width=0.45, max_thickness=0.14, curl=0.25, cup=0.18):
    """
    Creates a fleshy, broad lanceolate Agave leaf mesh with subtle concavity, 
    small marginal serrations, and a sharp integrated terminal spine.
    """
    bm = bmesh.new()
    
    n_length = 24
    n_cross = 6
    
    verts_grid = []
    colors_grid = []
    
    # Palette colors (RGBA)
    c_base = (0.75, 0.82, 0.65, 1.0)       # Pale yellowish-green base
    c_body = (0.18, 0.42, 0.32, 1.0)       # Rich blue-green/sage body
    c_edge = (0.45, 0.62, 0.38, 1.0)       # Lighter yellowish margin
    c_spine = (0.35, 0.12, 0.08, 1.0)      # Reddish-brown tip spine
    
    for i in range(n_length + 1):
        u = i / n_length  # 0 to 1 along length
        
        # Broad lanceolate shape profile: narrow base, wide middle, tapering to point
        if u < 0.2:
            w = max_width * (0.3 + 0.7 * (u / 0.2))
        else:
            w = max_width * math.sin(math.pi * ((1.0 - u) ** 0.8))
            
        # Terminal spine (only last 3% of leaf)
        is_spine = u > 0.97
        if is_spine:
            spine_t = (u - 0.97) / 0.03
            w = max_width * 0.08 * (1.0 - spine_t)
            
        # Thickness profile: thickest near base/mid, tapering near tip
        th = max_thickness * (1.0 - 0.85 * (u ** 1.2))
        if is_spine:
            th = max_thickness * 0.08 * (1.0 - spine_t)
            
        # Curved arch outward
        z_arch = -curl * (u ** 1.8)
        y_pos = u * length
        
        # Subtle marginal teeth along edges
        tooth = 0.0
        if 0.2 < u < 0.92:
            tooth = 0.015 * max_width * math.sin(u * math.pi * 32.0)
            if tooth < 0:
                tooth = 0.0
                
        row_verts = []
        row_colors = []
        
        # Build cross section profile
        # Top surface (indices 0 to n_cross)
        for j in range(n_cross + 1):
            v_frac = (j / n_cross) * 2.0 - 1.0  # -1 to +1
            
            x = v_frac * (w + (tooth if abs(v_frac) > 0.85 else 0.0))
            
            # Concave top surface (boat/channel shape)
            channel = cup * (1.0 - v_frac**2) * (1.0 - u * 0.8)
            z_top = z_arch + th * 0.5 * (1.0 - 0.3 * v_frac**2) - channel
            
            p = Vector((x, y_pos, z_top))
            row_verts.append(bm.verts.new(p))
            
            # Colors gradient
            if u > 0.94:
                col = c_spine
            elif u < 0.15:
                t_c = u / 0.15
                col = [c_base[c]*(1-t_c) + c_body[c]*t_c for c in range(4)]
            else:
                edge_t = abs(v_frac)**3
                col = [c_body[c]*(1-edge_t*0.4) + c_edge[c]*(edge_t*0.4) for c in range(4)]
            row_colors.append(col)
            
        # Bottom surface (indices n_cross + 1 to 2 * n_cross - 1)
        for j in range(1, n_cross):
            v_frac = 1.0 - (j / n_cross) * 2.0
            
            x = v_frac * (w + (tooth if abs(v_frac) > 0.85 else 0.0))
            
            # Convex keel bottom
            keel = th * (1.0 - v_frac**2)**0.7
            z_bot = z_arch - keel
            
            p = Vector((x, y_pos, z_bot))
            row_verts.append(bm.verts.new(p))
            
            if u > 0.94:
                col = c_spine
            elif u < 0.15:
                t_c = u / 0.15
                col = [c_base[c]*(1-t_c) + c_body[c]*t_c for c in range(4)]
            else:
                col = c_body
            row_colors.append(col)
            
        verts_grid.append(row_verts)
        colors_grid.append(row_colors)
        
    # Build quad mesh
    num_per_row = len(verts_grid[0])
    for i in range(n_length):
        for j in range(num_per_row):
            j_next = (j + 1) % num_per_row
            v1 = verts_grid[i][j]
            v2 = verts_grid[i][j_next]
            v3 = verts_grid[i+1][j_next]
            v4 = verts_grid[i+1][j]
            bm.faces.new((v1, v2, v3, v4))
            
    # Cap bottom base face
    bm.faces.new(reversed(verts_grid[0]))
    
    mesh = bpy.data.meshes.new("AgaveLeaf")
    bm.to_mesh(mesh)
    bm.free()
    
    # Vertex color layer
    color_layer = mesh.color_attributes.new(name="Color", type='FLOAT_COLOR', domain='POINT')
    idx = 0
    for i in range(n_length + 1):
        for j in range(num_per_row):
            color_layer.data[idx].color = colors_grid[i][j]
            idx += 1
            
    mesh.update()
    return mesh

def create_agave_material():
    """Creates a realistic waxy succulent material."""
    mat = bpy.data.materials.new(name="AgaveMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    output_node = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf_node = nodes.new(type='ShaderNodeBsdfPrincipled')
    attr_node = nodes.new(type='ShaderNodeAttribute')
    attr_node.attribute_name = "Color"
    
    bsdf_node.inputs['Roughness'].default_value = 0.3
    if 'Subsurface Weight' in bsdf_node.inputs:
        bsdf_node.inputs['Subsurface Weight'].default_value = 0.2
        bsdf_node.inputs['Subsurface Radius'].default_value = (0.2, 0.35, 0.15)
    elif 'Subsurface' in bsdf_node.inputs:
        bsdf_node.inputs['Subsurface'].default_value = 0.2
        
    if 'Coat Weight' in bsdf_node.inputs:
        bsdf_node.inputs['Coat Weight'].default_value = 0.25
        bsdf_node.inputs['Coat Roughness'].default_value = 0.15
        
    links.new(attr_node.outputs['Color'], bsdf_node.inputs['Base Color'])
    links.new(bsdf_node.outputs['BSDF'], output_node.inputs['Surface'])
    
    return mat

def assemble_agave_plant():
    """Generates the agave rosette with dense broad fleshy leaves."""
    clear_scene()
    
    master_leaf_mesh = create_leaf_mesh()
    material = create_agave_material()
    
    agave_obj_list = []
    num_leaves = 42
    golden_angle = 137.50776 * (math.pi / 180.0)
    
    random.seed(101)
    
    for k in range(num_leaves):
        t = k / float(num_leaves)
        
        angle = k * golden_angle + random.uniform(-0.04, 0.04)
        r = 0.03 + 0.32 * (t ** 0.8)
        
        # Tilt angle: center leaves erect (~12 deg), outer leaves spread open (~65 deg)
        tilt_deg = 12.0 + 53.0 * (t ** 0.75) + random.uniform(-1.5, 1.5)
        tilt_rad = math.radians(tilt_deg)
        
        # Scale leaves along rosette depth
        if t < 0.2:
            scale_len = 0.45 + (t / 0.2) * 0.45
            scale_width = 0.6 + (t / 0.2) * 0.35
        else:
            scale_len = 0.9 + 0.2 * math.sin((t - 0.2) / 0.8 * math.pi)
            scale_width = 0.95 + 0.1 * (t - 0.2)
            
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
        
        leaf_obj.scale = (scale_width, scale_len, scale_width * 0.95)
        
        bpy.context.collection.objects.link(leaf_obj)
        agave_obj_list.append(leaf_obj)
        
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