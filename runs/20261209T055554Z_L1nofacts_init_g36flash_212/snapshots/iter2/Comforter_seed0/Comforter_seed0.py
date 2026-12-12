import bpy
import bmesh
import math

def clear_scene():
    """Clear all existing objects and materials from the scene."""
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

def create_dot_material(name, bg_color, dot_color, scale=50.0):
    """Create a procedural polka dot material using texture nodes."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    nodes.clear()
    
    out = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.85
    
    tc = nodes.new('ShaderNodeTexCoord')
    vor = nodes.new('ShaderNodeTexVoronoi')
    
    if hasattr(vor, 'voronoi_dimensions'):
        vor.voronoi_dimensions = '2D'
    elif hasattr(vor, 'dimensions'):
        vor.dimensions = '2D'
        
    if 'Scale' in vor.inputs:
        vor.inputs['Scale'].default_value = scale
        
    cr = nodes.new('ShaderNodeValToRGB')
    cr.color_ramp.interpolation = 'CONSTANT'
    cr.color_ramp.elements[0].position = 0.30
    cr.color_ramp.elements[0].color = bg_color
    cr.color_ramp.elements[1].position = 0.30
    cr.color_ramp.elements[1].color = dot_color
    
    nt.links.new(tc.outputs['UV'], vor.inputs['Vector'])
    
    dist_socket = vor.outputs.get('Distance')
    if dist_socket:
        nt.links.new(dist_socket, cr.inputs['Fac'])
        
    nt.links.new(cr.outputs['Color'], bsdf.inputs['Base Color'])
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return mat

def create_solid_material(name, color_rgba, roughness=0.85):
    """Create a standard solid pastel material."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color_rgba
        bsdf.inputs["Roughness"].default_value = roughness
    return mat

def create_patchwork_materials():
    """Create procedural materials for pastel patchwork pattern and border trim."""
    materials = []
    
    # 0: Peach Pink (Dominant Background)
    mat0 = create_solid_material("Mat_PeachPink", (0.97, 0.74, 0.70, 1.0))
    materials.append(mat0)
    
    # 1: Lavender Polka-Dot Print
    mat1 = create_dot_material("Mat_LavenderDot", 
                               bg_color=(0.83, 0.75, 0.90, 1.0), 
                               dot_color=(0.98, 0.96, 0.98, 1.0), 
                               scale=55.0)
    materials.append(mat1)
    
    # 2: Blue Dotted Block
    mat2 = create_dot_material("Mat_BlueDotted", 
                               bg_color=(0.69, 0.83, 0.92, 1.0), 
                               dot_color=(0.95, 0.97, 1.0, 1.0), 
                               scale=60.0)
    materials.append(mat2)
    
    # 3: Cream Square
    mat3 = create_solid_material("Mat_Cream", (0.97, 0.94, 0.87, 1.0))
    materials.append(mat3)
    
    # 4: Pale Pink Solid
    mat4 = create_solid_material("Mat_PalePink", (0.98, 0.86, 0.89, 1.0))
    materials.append(mat4)
    
    # 5: Border Strip (Cream Accent Cuff)
    mat5 = create_solid_material("Mat_BorderStrip", (0.95, 0.92, 0.86, 1.0), roughness=0.6)
    materials.append(mat5)
    
    return materials

def build_comforter():
    """Generate the quilted, padded comforter geometry with a turned-over top fold resting on the duvet surface."""
    clear_scene()
    materials = create_patchwork_materials()
    
    # Patchwork grid layout (6 columns x 8 rows)
    patch_matrix = [
        [0, 1, 0, 3, 0, 2],  # Row 0 (Bottom)
        [2, 0, 4, 0, 1, 0],  # Row 1
        [0, 3, 0, 2, 0, 4],  # Row 2
        [1, 0, 0, 0, 3, 0],  # Row 3
        [0, 4, 2, 1, 0, 0],  # Row 4
        [3, 0, 0, 0, 4, 1],  # Row 5
        [0, 2, 1, 4, 0, 3],  # Row 6
        [4, 0, 3, 0, 2, 0]   # Row 7 (Top - Under Fold)
    ]
    
    num_u = 73  # Resolution across X (width)
    num_v = 97  # Resolution along length (Y)
    
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new()
    
    grid_verts = []
    v_fold_start = 0.75  # End of flat main body
    v_roll_end = 0.83    # End of turn-around curve bend
    
    for j in range(num_v):
        v = j / (num_v - 1)
        row_verts = []
        
        for i in range(num_u):
            u = i / (num_u - 1)
            
            # Base width: 1.6m (-0.8 to +0.8)
            x_raw = -0.8 + u * 1.6
            x_base = x_raw * (1.0 + 0.015 * math.sin(v * math.pi))
            
            # Surface profile curve: Flat main body -> Soft turn-around bend -> Flap resting flat on duvet
            if v <= v_fold_start:
                v_norm = v / v_fold_start
                y_base = -1.05 + v_norm * 1.60
                z_base = 0.0
                ny, nz = 0.0, 1.0
            elif v <= v_roll_end:
                t_roll = (v - v_fold_start) / (v_roll_end - v_fold_start)  # 0.0 to 1.0
                angle = t_roll * math.pi  # 0 to 180 degrees bend
                r = 0.030
                
                y_base = 0.55 + r * math.sin(angle)
                z_base = r * (1.0 - math.cos(angle))
                
                ny = math.sin(angle)
                nz = math.cos(angle)
            else:
                t_flap = (v - v_roll_end) / (1.0 - v_roll_end)  # 0.0 to 1.0
                flap_len = 0.30
                
                y_base = 0.55 - t_flap * flap_len
                # z_base smoothly lowers from roll height (0.060) to sit snugly on top of main duvet surface (~0.025)
                z_base = 0.060 - (0.060 - 0.025) * (t_flap ** 0.7)
                
                ny = 0.0
                nz = -1.0
            
            # Quilted Pillow Puffing & Stitch Seam Indentations
            col_idx = min(int(u * 6), 5)
            row_idx = min(int(v * 8), 7)
            
            u_cell = (u * 6) - col_idx
            v_cell = (v * 8) - row_idx
            
            # Pillow puff profile shape
            puff_x = math.sin(u_cell * math.pi)
            puff_y = math.sin(v_cell * math.pi)
            puff_mag = 0.022  # Padded height
            puff = ((puff_x * puff_y) ** 0.65) * puff_mag
            
            # Seam line indentations
            edge_dist = min(u_cell, 1.0 - u_cell, v_cell, 1.0 - v_cell)
            if edge_dist < 0.08:
                seam_indent = -0.007 * ((0.08 - edge_dist) / 0.08) ** 1.5
            else:
                seam_indent = 0.0
            
            # Soft organic fabric wrinkles
            w1 = 0.004 * math.sin(u * 14.0 + v * 10.0)
            w2 = 0.003 * math.cos(u * 20.0 - v * 16.0)
            w3 = 0.002 * math.sin(u * 5.0) * math.cos(v * 4.0)
            
            total_disp = puff + seam_indent + w1 + w2 + w3
            
            x_final = x_base
            y_final = y_base + ny * total_disp
            z_final = z_base + nz * total_disp
            
            vert = bm.verts.new((x_final, y_final, z_final))
            row_verts.append((vert, u, v))
            
        grid_verts.append(row_verts)
    
    # Construct Quad Faces & Assign Patchwork Materials + UVs
    for j in range(num_v - 1):
        for i in range(num_u - 1):
            v0_tuple = grid_verts[j][i]
            v1_tuple = grid_verts[j][i+1]
            v2_tuple = grid_verts[j+1][i+1]
            v3_tuple = grid_verts[j+1][i]
            
            v0, u0, v_coord0 = v0_tuple
            v1, u1, _ = v1_tuple
            v2, u2, v_coord1 = v2_tuple
            v3, u3, _ = v3_tuple
            
            face = bm.faces.new((v0, v1, v2, v3))
            face.smooth = True
            
            # Midpoint coordinates for patch determination
            u_mid = (u0 + u1) * 0.5
            v_mid = (v_coord0 + v_coord1) * 0.5
            
            col = min(int(u_mid * 6), 5)
            row = min(int(v_mid * 8), 7)
            
            # Assign material based on quilt matrix or border cuff end
            if v_mid >= 0.88:
                face.material_index = 5  # Folded border strip cuff
            else:
                face.material_index = patch_matrix[row][col]
            
            # Set UV coordinates per loop vertex
            tuple_map = {
                v0: (u0, v_coord0),
                v1: (u1, v_coord0),
                v2: (u2, v_coord1),
                v3: (u3, v_coord1)
            }
            for loop in face.loops:
                if loop.vert in tuple_map:
                    u_val, v_val = tuple_map[loop.vert]
                    loop[uv_layer].uv = (u_val * 6.0, v_val * 8.0)

    # Create mesh object
    mesh = bpy.data.meshes.new("ComforterMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Comforter", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    # Append materials to object
    for mat in materials:
        obj.data.materials.append(mat)
        
    # Solidify Modifier for padded duvet volume
    solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid.thickness = 0.038
    solid.offset = -1.0
    solid.use_rim = True
    solid.material_offset_rim = 5  # Trim piping gets border strip material
    
    # Subdivision Surface Modifier for smooth organic curves
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    
    # Update mesh geometry structure
    mesh.update()

build_comforter()
