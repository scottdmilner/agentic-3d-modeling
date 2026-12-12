import bpy
import bmesh
import math

def clear_scene():
    """Clear existing mesh objects and materials from scene."""
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

def create_dot_material(name, bg_color, dot_color, scale=4.0):
    """Create a high-contrast procedural polka-dot pastel material."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    nodes.clear()
    
    out = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.8
        
    tc = nodes.new('ShaderNodeTexCoord')
    vor = nodes.new('ShaderNodeTexVoronoi')
    if hasattr(vor, 'voronoi_dimensions'):
        vor.voronoi_dimensions = '2D'
        
    if 'Scale' in vor.inputs:
        vor.inputs['Scale'].default_value = scale
        
    cr = nodes.new('ShaderNodeValToRGB')
    cr.color_ramp.interpolation = 'CONSTANT'
    cr.color_ramp.elements[0].position = 0.28
    cr.color_ramp.elements[0].color = bg_color
    cr.color_ramp.elements[1].position = 0.28
    cr.color_ramp.elements[1].color = dot_color
    
    nt.links.new(tc.outputs['UV'], vor.inputs['Vector'])
    dist = vor.outputs.get('Distance')
    if dist:
        nt.links.new(dist, cr.inputs['Fac'])
    nt.links.new(cr.outputs['Color'], bsdf.inputs['Base Color'])
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return mat

def create_solid_material(name, color_rgba, roughness=0.8):
    """Create rich pastel solid material."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color_rgba
        bsdf.inputs["Roughness"].default_value = roughness
    return mat

def create_patchwork_materials():
    """Create saturated pastel patchwork palette."""
    materials = []
    
    # 0: Peach Pink (Dominant)
    mat0 = create_solid_material("Mat_PeachPink", (0.94, 0.48, 0.45, 1.0))
    materials.append(mat0)
    
    # 1: Lavender Polka-Dot
    mat1 = create_dot_material("Mat_LavenderDot", 
                               bg_color=(0.68, 0.50, 0.82, 1.0), 
                               dot_color=(0.96, 0.92, 0.98, 1.0), 
                               scale=4.5)
    materials.append(mat1)
    
    # 2: Blue Dotted Block
    mat2 = create_dot_material("Mat_BlueDotted", 
                               bg_color=(0.38, 0.62, 0.85, 1.0), 
                               dot_color=(0.90, 0.95, 1.0, 1.0), 
                               scale=5.0)
    materials.append(mat2)
    
    # 3: Cream Square
    mat3 = create_solid_material("Mat_Cream", (0.95, 0.86, 0.65, 1.0))
    materials.append(mat3)
    
    # 4: Pale Pink Solid
    mat4 = create_solid_material("Mat_PalePink", (0.94, 0.58, 0.68, 1.0))
    materials.append(mat4)
    
    # 5: Border Strip (Folded Cuff Accent)
    mat5 = create_solid_material("Mat_BorderStrip", (0.96, 0.90, 0.78, 1.0), roughness=0.5)
    materials.append(mat5)
    
    return materials

def build_comforter():
    clear_scene()
    materials = create_patchwork_materials()
    
    # 6 columns x 7 rows patch layout
    patch_matrix = [
        [0, 1, 0, 3, 0, 2],  # Bottom
        [2, 0, 4, 0, 1, 0],
        [0, 3, 0, 2, 0, 4],
        [1, 0, 0, 0, 3, 0],
        [0, 4, 2, 1, 0, 0],
        [3, 0, 0, 0, 4, 1],  # Under fold
        [5, 5, 5, 5, 5, 5]   # Top fold border cuff
    ]
    
    num_u = 61  # X resolution
    num_v = 81  # Y resolution
    
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new()
    
    grid_verts = []
    
    # Geometry parameters
    width = 1.5
    length_main = 1.4
    fold_radius = 0.04
    fold_back_len = 0.35
    
    for j in range(num_v):
        v = j / (num_v - 1)
        row_verts = []
        
        # Parametrization along quilt length (Y) with 180-degree top turn
        v_turn_start = 0.75
        v_turn_end = 0.85
        
        if v < v_turn_start:
            # Main flat duvet body
            frac = v / v_turn_start
            y_pos = -0.9 + frac * length_main
            z_pos = 0.0
            ny, nz = 0.0, 1.0
        elif v <= v_turn_end:
            # Smooth 180-degree roll curve at top end
            frac = (v - v_turn_start) / (v_turn_end - v_turn_start)
            angle = frac * math.pi
            y_pos = (-0.9 + length_main) + fold_radius * math.sin(angle)
            z_pos = fold_radius * (1.0 - math.cos(angle))
            ny, nz = math.sin(angle), math.cos(angle)
        else:
            # Turn-over section lying back flat over top
            frac = (v - v_turn_end) / (1.0 - v_turn_end)
            y_pos = (-0.9 + length_main) - frac * fold_back_len
            z_pos = 2.0 * fold_radius + 0.005  # Rest slightly above top surface
            ny, nz = 0.0, 1.0
            
        for i in range(num_u):
            u = i / (num_u - 1)
            x_pos = (u - 0.5) * width
            
            # Quilted Pillow Puffing (6 cols x 7 rows)
            u_cell = (u * 6.0) % 1.0
            v_cell = (v * 7.0) % 1.0
            
            puff = math.sin(u_cell * math.pi) * math.sin(v_cell * math.pi)
            puff_disp = (puff ** 0.7) * 0.022
            
            # Seam indents near grid boundaries
            dist_edge = min(u_cell, 1.0 - u_cell, v_cell, 1.0 - v_cell)
            if dist_edge < 0.06:
                seam = -0.008 * ((0.06 - dist_edge) / 0.06) ** 1.2
            else:
                seam = 0.0
                
            # Organic cloth drape wrinkles
            wrinkle = 0.003 * math.sin(u * 18.0 + v * 12.0) + 0.002 * math.cos(u * 25.0 - v * 15.0)
            
            total_disp = puff_disp + seam + wrinkle
            
            # Apply displacement along normal
            x_final = x_pos
            y_final = y_pos + ny * total_disp
            z_final = z_pos + nz * total_disp
            
            vert = bm.verts.new((x_final, y_final, z_final))
            row_verts.append((vert, u, v, u_cell, v_cell))
            
        grid_verts.append(row_verts)
        
    # Build faces and set UVs & Materials
    for j in range(num_v - 1):
        for i in range(num_u - 1):
            t0 = grid_verts[j][i]
            t1 = grid_verts[j][i+1]
            t2 = grid_verts[j+1][i+1]
            t3 = grid_verts[j+1][i]
            
            v0, u0, v0_c, uc0, vc0 = t0
            v1, u1, _, uc1, _ = t1
            v2, u2, v1_c, uc2, vc1 = t2
            v3, u3, _, uc3, _ = t3
            
            face = bm.faces.new((v0, v1, v2, v3))
            face.smooth = True
            
            u_mid = (u0 + u1) * 0.5
            v_mid = (v0_c + v1_c) * 0.5
            
            col = min(int(u_mid * 6), 5)
            row = min(int(v_mid * 7), 6)
            
            # Assign material
            face.material_index = patch_matrix[row][col]
            
            # Map UV inside individual patch square (0 to 1) for dot patterns
            loop_uvs = {
                v0: (uc0, vc0),
                v1: (uc1 if uc1 > uc0 else 1.0, vc0),
                v2: (uc2 if uc2 > uc3 else 1.0, vc1 if vc1 > vc0 else 1.0),
                v3: (uc3, vc1 if vc1 > vc0 else 1.0)
            }
            for loop in face.loops:
                if loop.vert in loop_uvs:
                    loop[uv_layer].uv = loop_uvs[loop.vert]

    # Convert to object
    mesh = bpy.data.meshes.new("ComforterMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Comforter", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    for mat in materials:
        obj.data.materials.append(mat)
        
    # Solidify modifier for realistic padded duvet volume
    solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid.thickness = 0.028
    solid.offset = -1.0
    solid.use_rim = True
    
    # Subsurf modifier for soft organic curves
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    
    mesh.update()

build_comforter()