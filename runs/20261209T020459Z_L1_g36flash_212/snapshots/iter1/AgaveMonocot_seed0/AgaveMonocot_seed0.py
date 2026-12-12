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

def create_leaf_mesh(length=2.2, width=0.35, thickness=0.08, curl=0.3, cup=0.12, teeth_count=14):
    """
    Procedurally builds a detailed 3D Agave leaf mesh with concavity, 
    marginal teeth, a sharp terminal spine, and vertex color attributes.
    """
    bm = bmesh.new()
    
    # Grid steps along length and cross-section
    n_length = 28
    n_cross = 8  # 8 points around profile
    
    verts_grid = []
    colors_grid = []
    
    # Base palette colors (RGBA)
    c_base = (0.72, 0.78, 0.62, 1.0)       # Pale yellowish-green base
    c_body = (0.16, 0.38, 0.28, 1.0)       # Deep sage / blue-green body
    c_edge = (0.42, 0.58, 0.35, 1.0)       # Light yellowish-green margins
    c_spine = (0.28, 0.08, 0.04, 1.0)      # Dark reddish-brown tip spine
    
    for i in range(n_length + 1):
        u = i / n_length  # 0 to 1 along leaf length
        
        # Profile shape parameters along length
        # Width: narrow at base, expands, tapers to point at tip
        if u < 0.15:
            w = width * (0.4 + 0.6 * (u / 0.15))
        else:
            w = width * math.sin(math.pi * ((u - 0.15) / 0.85) ** 0.55) * (1.0 - 0.95 * u**2)
            
        # Terminal spine (last 6% of leaf length)
        is_spine = u > 0.94
        if is_spine:
            spine_t = (u - 0.94) / 0.06
            w = width * 0.08 * (1.0 - spine_t)
            
        # Thickness profile
        th = thickness * (1.0 - 0.85 * u**0.7)
        if is_spine:
            th = thickness * 0.05 * (1.0 - spine_t)
            
        # Longitudinal arch (bending outwards/downwards)
        z_arch = -curl * (u ** 2.1)
        y_pos = u * length
        
        # Marginal teeth displacement calculation
        tooth_factor = 0.0
        if 0.15 < u < 0.90 and teeth_count > 0:
            phase = (u - 0.15) / 0.75 * teeth_count * math.pi * 2.0
            # Sawtooth-like protrusion
            saw = (math.sin(phase) + 0.5 * math.sin(2 * phase))
            if saw > 0.4:
                tooth_factor = (saw - 0.4) * 0.08 * width
                
        row_verts = []
        row_colors = []
        
        # Build cross-section points (closed loop of 2 * n_cross vertices)
        # Top surface: indices 0 to n_cross
        # Bottom surface: indices n_cross to 2*n_cross - 1
        for j in range(n_cross + 1):
            v_frac = (j / n_cross) * 2.0 - 1.0  # -1 (left edge) to +1 (right edge)
            
            # Cross section coordinates
            x = v_frac * (w + (tooth_factor if abs(v_frac) > 0.8 else 0.0))
            
            # Top surface: concave channel in middle
            channel = cup * (1.0 - v_frac**2) * (1.0 - u * 0.7)
            z_top = z_arch + th * 0.5 * (1.0 - 0.5 * v_frac**2) - channel
            
            p = Vector((x, y_pos, z_top))
            row_verts.append(bm.verts.new(p))
            
            # Calculate vertex color gradient
            if is_spine:
                col = c_spine
            elif u < 0.12:
                t_c = u / 0.12
                col = [c_base[c]*(1-t_c) + c_body[c]*t_c for c in range(4)]
            else:
                edge_t = abs(v_frac)**2
                col = [c_body[c]*(1-edge_t*0.5) + c_edge[c]*(edge_t*0.5) for c in range(4)]
            row_colors.append(col)
            
        for j in range(1, n_cross):
            v_frac = 1.0 - (j / n_cross) * 2.0  # +1 (right edge) to -1 (left edge)
            
            x = v_frac * (w + (tooth_factor if abs(v_frac) > 0.8 else 0.0))
            # Bottom surface: convex keel
            keel = th * (1.0 - v_frac**2)**0.8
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
        
    # Construct quad faces along the grid
    num_per_row = len(verts_grid[0])
    for i in range(n_length):
        for j in range(num_per_row):
            j_next = (j + 1) % num_per_row
            v1 = verts_grid[i][j]
            v2 = verts_grid[i][j_next]
            v3 = verts_grid[i+1][j_next]
            v4 = verts_grid[i+1][j]
            bm.faces.new((v1, v2, v3, v4))
            
    # Cap the base (i = 0)
    bm.faces.new(reversed(verts_grid[0]))
    
    # Convert bmesh to mesh object
    mesh = bpy.data.meshes.new("AgaveLeaf")
    bm.to_mesh(mesh)
    bm.free()
    
    # Assign vertex colors to color attribute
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
    
    # Clear default nodes
    nodes.clear()
    
    # Material nodes setup
    output_node = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf_node = nodes.new(type='ShaderNodeBsdfPrincipled')
    attr_node = nodes.new(type='ShaderNodeAttribute')
    attr_node.attribute_name = "Color"
    
    # Subsurface & Waxy specular parameters
    bsdf_node.inputs['Roughness'].default_value = 0.35
    if 'Subsurface Weight' in bsdf_node.inputs:
        bsdf_node.inputs['Subsurface Weight'].default_value = 0.15
        bsdf_node.inputs['Subsurface Radius'].default_value = (0.2, 0.4, 0.1)
    elif 'Subsurface' in bsdf_node.inputs:
        bsdf_node.inputs['Subsurface'].default_value = 0.15
        
    if 'Coat Weight' in bsdf_node.inputs:
        bsdf_node.inputs['Coat Weight'].default_value = 0.12
        bsdf_node.inputs['Coat Roughness'].default_value = 0.2
        
    # Connect nodes
    links.new(attr_node.outputs['Color'], bsdf_node.inputs['Base Color'])
    links.new(bsdf_node.outputs['BSDF'], output_node.inputs['Surface'])
    
    return mat

def assemble_agave_plant():
    """Generates the full agave rosette with fibonacci arrangement."""
    clear_scene()
    
    # Base master leaf mesh template
    master_leaf_mesh = create_leaf_mesh()
    material = create_agave_material()
    
    # Create main object collection container
    agave_obj_list = []
    
    # Rosette generation parameters
    num_leaves = 68
    golden_angle = 137.50776 * (math.pi / 180.0)
    
    random.seed(42)  # Deterministic natural variation
    
    for k in range(num_leaves):
        t = k / float(num_leaves)  # 0 at central core, 1 at outer perimeter
        
        # Leaf transformation parameters based on age/ring position
        angle = k * golden_angle + random.uniform(-0.05, 0.05)
        
        # Radial distance from center stalk
        r = 0.04 + 0.38 * (t ** 0.85)
        
        # Lean tilt angle: inner leaves are upright (10°), outer leaves arch down (75°)
        tilt_deg = 10.0 + 68.0 * (t ** 0.75) + random.uniform(-2.0, 2.0)
        tilt_rad = math.radians(tilt_deg)
        
        # Size scaling along layers
        if t < 0.15:
            # Inner spear/bud leaves
            scale_len = 0.35 + (t / 0.15) * 0.55
            scale_width = 0.4 + (t / 0.15) * 0.5
        elif t < 0.8:
            # Full mature leaves
            scale_len = 0.9 + 0.25 * math.sin((t - 0.15) / 0.65 * math.pi)
            scale_width = 0.9 + 0.15 * (t - 0.15)
        else:
            # Outer older leaves slightly shorter
            scale_len = 1.15 - 0.25 * ((t - 0.8) / 0.2)
            scale_width = 1.05 - 0.1 * ((t - 0.8) / 0.2)
            
        # Create leaf object instance
        leaf_obj = bpy.data.objects.new(f"AgaveLeaf_{k:02d}", master_leaf_mesh)
        leaf_obj.data.materials.append(material)
        
        # Positional offsets
        x_pos = r * math.cos(angle)
        y_pos = r * math.sin(angle)
        z_pos = -0.15 * (t ** 1.2)  # Outer leaves originate slightly lower
        
        leaf_obj.location = (x_pos, y_pos, z_pos)
        
        # Rotation sequence: tilt outward from central axis, then rotate around rosette center
        rot_tilt = Euler((tilt_rad, 0.0, 0.0), 'XYZ')
        rot_yaw = Euler((0.0, 0.0, angle - math.pi / 2.0), 'XYZ')
        
        # Combine rotations
        mat_rot = rot_yaw.to_matrix() @ rot_tilt.to_matrix()
        leaf_obj.rotation_euler = mat_rot.to_euler()
        
        # Apply scaling
        leaf_obj.scale = (scale_width, scale_len, scale_width * 0.9)
        
        # Link object to current collection
        bpy.context.collection.objects.link(leaf_obj)
        agave_obj_list.append(leaf_obj)
        
    # Remove the unlinked master reference mesh object if created separately
    # Join all leaves into a single unified object for neat scene organization
    bpy.ops.object.select_all(action='DESELECT')
    for obj in agave_obj_list:
        obj.select_set(True)
        
    bpy.context.view_layer.objects.active = agave_obj_list[0]
    bpy.ops.object.join()
    
    agave_main = bpy.context.active_object
    agave_main.name = "Agave_Plant"
    
    # Enable smooth shading on final combined object
    for poly in agave_main.data.polygons:
        poly.use_smooth = True
        
    # Center object origin at base bottom
    bpy.ops.object.origin_set(type='ORIGIN_CURSOR', center='MEDIAN')
    agave_main.location = (0.0, 0.0, 0.0)

# Run procedural construction
assemble_agave_plant()
