import bpy
import bmesh
import math

def clear_scene():
    """Clear all existing objects and materials from the scene."""
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)

def create_patchwork_materials():
    """Create procedural materials for pastel patchwork pattern and border trim."""
    materials = []
    
    # 0: Peach Pink (Dominant Background)
    mat0 = bpy.data.materials.new(name="Mat_PeachPink")
    mat0.use_nodes = True
    bsdf0 = mat0.node_tree.nodes.get("Principled BSDF")
    bsdf0.inputs["Base Color"].default_value = (0.97, 0.74, 0.70, 1.0)
    bsdf0.inputs["Roughness"].default_value = 0.85
    materials.append(mat0)
    
    # 1: Lavender Polka-Dot Print
    mat1 = bpy.data.materials.new(name="Mat_LavenderDot")
    mat1.use_nodes = True
    nt1 = mat1.node_tree
    n1 = nt1.nodes
    n1.clear()
    
    out1 = n1.new('ShaderNodeOutputMaterial')
    bsdf1 = n1.new('ShaderNodeBsdfPrincipled')
    bsdf1.inputs['Roughness'].default_value = 0.85
    
    tc1 = n1.new('ShaderNodeTexCoord')
    vor1 = n1.new('ShaderNodeTexVoronoi')
    vor1.voronoi_dimensions = '2D'
    vor1.feature = 'F1'
    vor1.inputs['Scale'].default_value = 55.0
    
    cr1 = n1.new('ShaderNodeValToRGB')
    cr1.color_ramp.interpolation = 'CONSTANT'
    cr1.color_ramp.elements[0].position = 0.32
    cr1.color_ramp.elements[0].color = (0.83, 0.75, 0.90, 1.0) # Lavender background
    cr1.color_ramp.elements[1].position = 0.32
    cr1.color_ramp.elements[1].color = (0.98, 0.96, 0.98, 1.0) # White polka dots
    
    nt1.links.new(tc1.outputs['UV'], vor1.inputs['Vector'])
    nt1.links.new(vor1.outputs['Distance'], cr1.inputs['Fac'])
    nt1.links.new(cr1.outputs['Color'], bsdf1.inputs['Base Color'])
    nt1.links.new(bsdf1.outputs['BSDF'], out1.inputs['Surface'])
    materials.append(mat1)
    
    # 2: Blue Dotted Block
    mat2 = bpy.data.materials.new(name="Mat_BlueDotted")
    mat2.use_nodes = True
    nt2 = mat2.node_tree
    n2 = nt2.nodes
    n2.clear()
    
    out2 = n2.new('ShaderNodeOutputMaterial')
    bsdf2 = n2.new('ShaderNodeBsdfPrincipled')
    bsdf2.inputs['Roughness'].default_value = 0.85
    
    tc2 = n2.new('ShaderNodeTexCoord')
    vor2 = n2.new('ShaderNodeTexVoronoi')
    vor2.voronoi_dimensions = '2D'
    vor2.feature = 'F1'
    vor2.inputs['Scale'].default_value = 60.0
    
    cr2 = n2.new('ShaderNodeValToRGB')
    cr2.color_ramp.interpolation = 'CONSTANT'
    cr2.color_ramp.elements[0].position = 0.28
    cr2.color_ramp.elements[0].color = (0.69, 0.83, 0.92, 1.0) # Soft pastel blue
    cr2.color_ramp.elements[1].position = 0.28
    cr2.color_ramp.elements[1].color = (0.95, 0.97, 1.0, 1.0) # Pale dots
    
    nt2.links.new(tc2.outputs['UV'], vor2.inputs['Vector'])
    nt2.links.new(vor2.outputs['Distance'], cr2.inputs['Fac'])
    nt2.links.new(cr2.outputs['Color'], bsdf2.inputs['Base Color'])
    nt2.links.new(bsdf2.outputs['BSDF'], out2.inputs['Surface'])
    materials.append(mat2)
    
    # 3: Cream Square
    mat3 = bpy.data.materials.new(name="Mat_Cream")
    mat3.use_nodes = True
    bsdf3 = mat3.node_tree.nodes.get("Principled BSDF")
    bsdf3.inputs["Base Color"].default_value = (0.97, 0.94, 0.87, 1.0)
    bsdf3.inputs["Roughness"].default_value = 0.85
    materials.append(mat3)
    
    # 4: Pale Pink Solid
    mat4 = bpy.data.materials.new(name="Mat_PalePink")
    mat4.use_nodes = True
    bsdf4 = mat4.node_tree.nodes.get("Principled BSDF")
    bsdf4.inputs["Base Color"].default_value = (0.98, 0.86, 0.89, 1.0)
    bsdf4.inputs["Roughness"].default_value = 0.85
    materials.append(mat4)
    
    # 5: Border Strip (Cream Accent Cuff & Piping)
    mat5 = bpy.data.materials.new(name="Mat_BorderStrip")
    mat5.use_nodes = True
    bsdf5 = mat5.node_tree.nodes.get("Principled BSDF")
    bsdf5.inputs["Base Color"].default_value = (0.95, 0.92, 0.86, 1.0)
    bsdf5.inputs["Roughness"].default_value = 0.6
    materials.append(mat5)
    
    return materials

def build_comforter():
    """Generate the quilted, padded comforter geometry with a turned-over top fold."""
    clear_scene()
    materials = create_patchwork_materials()
    
    # Patchwork grid configuration (6 columns x 8 rows)
    # 0: Peach Pink (Dominant), 1: Lavender Dot, 2: Blue Dotted, 3: Cream, 4: Pale Pink
    patch_matrix = [
        [0, 1, 0, 3, 0, 2],  # Row 0 (Bottom)
        [2, 0, 4, 0, 1, 0],  # Row 1
        [0, 3, 0, 2, 0, 4],  # Row 2
        [1, 0, 0, 0, 3, 0],  # Row 3
        [0, 4, 2, 1, 0, 0],  # Row 4
        [3, 0, 0, 0, 4, 1],  # Row 5
        [0, 2, 1, 4, 0, 3],  # Row 6
        [4, 0, 3, 0, 2, 0]   # Row 7 (Top - Under/Inside Fold)
    ]
    
    num_u = 73  # Resolution across X (width)
    num_v = 97  # Resolution along length (Y)
    
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new()
    
    grid_verts = []
    
    # Parametric generation of surface vertices
    v_fold_start = 0.77  # Point along V where the top cuff begins folding back
    
    for j in range(num_v):
        v = j / (num_v - 1)
        row_verts = []
        
        for i in range(num_u):
            u = i / (num_u - 1)
            
            # Base width: 1.6m (-0.8 to +0.8)
            x_raw = -0.8 + u * 1.6
            # Gentle side flare/slack
            x_base = x_raw * (1.0 + 0.015 * math.sin(v * math.pi))
            
            # Surface profile curve (Flat main body -> Soft rolled top fold)
            if v <= v_fold_start:
                v_norm = v / v_fold_start
                y_base = -1.05 + v_norm * 1.65
                z_base = 0.0
                ny, nz = 0.0, 1.0
            else:
                t = (v - v_fold_start) / (1.0 - v_fold_start)  # 0.0 to 1.0
                angle = t * math.pi * 1.05  # Loop ~180 degrees over top
                r = 0.085
                
                y_base = (-1.05 + 1.65) + r * math.sin(angle) - (t ** 1.15) * 0.40
                z_base = r * (1.0 - math.cos(angle)) * 0.85 + (t ** 1.35) * 0.065
                
                # Tangent and outward normal vector calculation
                dy = r * math.cos(angle) * math.pi * 1.05 - 0.40 * 1.15 * (t ** 0.15)
                dz = r * math.sin(angle) * math.pi * 1.05 * 0.85 + 0.065 * 1.35 * (t ** 0.35)
                length = math.hypot(dy, dz)
                if length > 1e-5:
                    ny, nz = -dz / length, dy / length
                else:
                    ny, nz = 0.0, 1.0
            
            # Quilted Pillow Puffing & Stitch Seams
            col_idx = min(int(u * 6), 5)
            row_idx = min(int(v * 8), 7)
            
            u_cell = (u * 6) - col_idx
            v_cell = (v * 8) - row_idx
            
            # Pillow puff profile
            puff_x = math.sin(u_cell * math.pi)
            puff_y = math.sin(v_cell * math.pi)
            puff_mag = 0.025  # 2.5cm height displacement for padded quilt look
            puff = ((puff_x * puff_y) ** 0.65) * puff_mag
            
            # Quilt seam indentations
            edge_dist = min(u_cell, 1.0 - u_cell, v_cell, 1.0 - v_cell)
            if edge_dist < 0.08:
                seam_indent = -0.007 * ((0.08 - edge_dist) / 0.08) ** 1.5
            else:
                seam_indent = 0.0
            
            # Organic soft fabric ripples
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
            v0, u0, v_coord0 = grid_verts[j][i]
            v1, u1, v_coord0 = grid_verts[j][i+1]
            v2, u2, v_coord1 = grid_verts[j+1][i+1]
            v3, u3, v_coord1 = grid_verts[j+1][i]
            
            face = bm.faces.new((v0, v1, v2, v3))
            face.smooth = True
            
            # Midpoint coordinates for patch determination
            u_mid = (u0 + u1) * 0.5
            v_mid = (v_coord0 + v_coord1) * 0.5
            
            col = min(int(u_mid * 6), 5)
            row = min(int(v_mid * 8), 7)
            
            # Assign material based on quilt matrix or border cuff end
            if v_mid >= 0.925:
                face.material_index = 5  # Folded border strip along short end
            else:
                face.material_index = patch_matrix[row][col]
            
            # UV Coordinates for patterns
            for loop in face.loops:
                # Find matching u, v for each vert
                for vert, u_val, v_val in (grid_verts[j][i], grid_verts[j][i+1], grid_verts[j+1][i+1], grid_verts[j+1][i]):
                    if loop.vert == vert:
                        loop[uv_layer].uv = (u_val * 6.0, v_val * 8.0)
                        break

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
        
    # Solidify Modifier to give thick padded duvet volume
    solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid.thickness = 0.038
    solid.offset = -1.0
    solid.use_rim = True
    solid.material_offset_rim = 5  # Trim piping gets border strip material
    
    # Subdivision Surface Modifier for smooth organic curves
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    
    # Positioning comforter centered nicely at origin
    obj.location = (0, 0, 0)
    
    # Ensure smooth normals display
    mesh.calc_normals()

build_comforter()
