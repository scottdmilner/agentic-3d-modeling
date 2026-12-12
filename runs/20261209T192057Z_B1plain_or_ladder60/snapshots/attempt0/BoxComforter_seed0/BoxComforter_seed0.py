import bpy
import bmesh
import math
import mathutils
from mathutils import Vector, Matrix

def clear_scene():
    """Clear default scene objects and materials."""
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_dot_material(name, bg_color, dot_color, scale=35.0):
    """Create a procedural polka-dot fabric material."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_tex = nodes.new(type='ShaderNodeTexVoronoi')
    node_ramp = nodes.new(type='ShaderNodeValToRGB')
    node_coord = nodes.new(type='ShaderNodeTexCoord')
    
    node_tex.inputs['Scale'].default_value = scale
    
    ramp = node_ramp.color_ramp
    ramp.elements[0].position = 0.26
    ramp.elements[0].color = dot_color
    ramp.elements[1].position = 0.29
    ramp.elements[1].color = bg_color
    
    links.new(node_coord.outputs['Object'], node_tex.inputs['Vector'])
    links.new(node_tex.outputs['Distance'], node_ramp.inputs['Fac'])
    links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    
    node_bsdf.inputs['Roughness'].default_value = 0.80
    return mat

def create_solid_material(name, base_color, roughness=0.75):
    """Create a standard soft fabric material."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = base_color
        bsdf.inputs["Roughness"].default_value = roughness
    return mat

def setup_materials():
    """Setup all materials for the patchwork comforter."""
    materials = {}
    
    # 1. Peach-Pink Dominant Background
    materials["peach"] = create_solid_material(
        "Mat_PeachPink", (0.95, 0.62, 0.58, 1.0), roughness=0.75
    )
    
    # 2. Cream Square Blocks
    materials["cream"] = create_solid_material(
        "Mat_Cream", (0.96, 0.93, 0.83, 1.0), roughness=0.75
    )
    
    # 3. Lavender Polka Dots
    materials["lavender_dot"] = create_dot_material(
        "Mat_LavenderDot", 
        bg_color=(0.84, 0.78, 0.90, 1.0), 
        dot_color=(0.96, 0.94, 0.98, 1.0), 
        scale=35.0
    )
    
    # 4. Pale Blue Polka Dots
    materials["blue_dot"] = create_dot_material(
        "Mat_PaleBlueDot", 
        bg_color=(0.72, 0.85, 0.92, 1.0), 
        dot_color=(0.42, 0.62, 0.82, 1.0), 
        scale=35.0
    )
    
    # 5. Folded Lavender Border Strip
    materials["border"] = create_solid_material(
        "Mat_LavenderBorder", (0.76, 0.66, 0.86, 1.0), roughness=0.70
    )
    
    # 6. Seam Stitching Thread
    materials["thread"] = create_solid_material(
        "Mat_StitchThread", (0.98, 0.97, 0.95, 1.0), roughness=0.50
    )
    
    return materials

def build_comforter(materials):
    """Build the box-stitched quilted comforter geometry."""
    nx, ny = 6, 8
    sub_x, sub_y = 8, 8
    total_vx = nx * sub_x + 1
    total_vy = ny * sub_y + 1
    
    width = 1.8
    length = 2.2
    half_w = width / 2.0
    half_l = length / 2.0
    
    # Patchwork assignment map (col, row) -> material key
    patch_map = {
        # Cream blocks
        (1, 1): "cream", (4, 1): "cream", (0, 3): "cream", 
        (3, 4): "cream", (5, 5): "cream", (2, 6): "cream",
        
        # Lavender polka dots
        (0, 0): "lavender_dot", (3, 1): "lavender_dot", (5, 2): "lavender_dot", 
        (1, 4): "lavender_dot", (4, 5): "lavender_dot", (0, 6): "lavender_dot",
        
        # Pale blue dots
        (4, 0): "blue_dot", (2, 2): "blue_dot", (1, 3): "blue_dot", 
        (5, 3): "blue_dot", (2, 5): "blue_dot", (4, 6): "blue_dot",
    }
    
    mesh = bpy.data.meshes.new("ComforterMesh")
    obj = bpy.data.objects.new("Comforter", mesh)
    bpy.context.collection.objects.link(obj)
    
    mat_keys = ["peach", "cream", "lavender_dot", "blue_dot", "border"]
    mat_index_map = {}
    for i, key in enumerate(mat_keys):
        obj.data.materials.append(materials[key])
        mat_index_map[key] = i
        
    bm = bmesh.new()
    grid_verts = []
    
    y_fold_base = half_l - 0.32
    
    for j in range(total_vy):
        row_verts = []
        v_glob = j / (total_vy - 1)
        y_raw = -half_l + v_glob * length
        
        by = min(int(j / sub_y), ny - 1)
        v_local = (j - by * sub_y) / sub_y
        
        for i in range(total_vx):
            u_glob = i / (total_vx - 1)
            x_raw = -half_w + u_glob * width
            
            bx = min(int(i / sub_x), nx - 1)
            u_local = (i - bx * sub_x) / sub_x
            
            # Quilted puff shape (box dome)
            puff_x = math.sin(u_local * math.pi)
            puff_y = math.sin(v_local * math.pi)
            puff = (puff_x * puff_y) ** 0.60
            z_puff = puff * 0.045 # 4.5cm puff thickness
            
            # Deep seam crease
            seam_dist_u = min(u_local, 1.0 - u_local)
            seam_dist_v = min(v_local, 1.0 - v_local)
            min_seam = min(seam_dist_u, seam_dist_v)
            if min_seam < 0.12:
                factor = min_seam / 0.12
                z_puff *= (0.15 + 0.85 * factor)
                z_puff -= (1.0 - factor) * 0.006
                
            # Organic cloth wrinkles
            w1 = 0.007 * math.sin(x_raw * 5.0 + y_raw * 3.8)
            w2 = 0.004 * math.cos(x_raw * 9.5 - y_raw * 7.2 + 0.6)
            w3 = 0.003 * math.sin(x_raw * 17.0 + y_raw * 15.0)
            
            # Subtle edge sag
            edge_dist_x = abs(x_raw) / half_w
            edge_dist_y = abs(y_raw) / half_l
            droop = 0.0
            if edge_dist_x > 0.82 or edge_dist_y > 0.82:
                droop = -0.012 * max(0.0, edge_dist_x - 0.82)**2 - 0.012 * max(0.0, edge_dist_y - 0.82)**2
                
            x_final = x_raw
            y_final = y_raw
            z_final = z_puff + w1 + w2 + w3 + droop
            
            # Folded Lavender Border at top end (180 degree fold-back)
            if y_raw > y_fold_base:
                s = y_raw - y_fold_base
                r = 0.035 # fold radius
                arc_len = math.pi * r
                
                if s <= arc_len:
                    theta = s / r
                    y_final = y_fold_base + r * math.sin(theta)
                    z_final = z_puff + r * (1.0 - math.cos(theta)) + w1
                else:
                    s_rem = s - arc_len
                    y_final = y_fold_base - s_rem * 0.82
                    z_final = z_puff + 2.0 * r - s_rem * 0.035 + 0.003 * math.sin(s_rem * 30.0)
                    
            vert = bm.verts.new((x_final, y_final, z_final))
            row_verts.append(vert)
            
        grid_verts.append(row_verts)
        
    bm.verts.ensure_lookup_table()
    
    # Build faces and assign materials
    for j in range(total_vy - 1):
        by = min(int(j / sub_y), ny - 1)
        for i in range(total_vx - 1):
            bx = min(int(i / sub_x), nx - 1)
            
            v1 = grid_verts[j][i]
            v2 = grid_verts[j][i+1]
            v3 = grid_verts[j+1][i+1]
            v4 = grid_verts[j+1][i]
            
            face = bm.faces.new((v1, v2, v3, v4))
            
            # Row 7 or top fold region gets the Lavender Border material
            if by == ny - 1 or grid_verts[j][i].co.y > half_l - 0.35:
                mat_key = "border"
            else:
                mat_key = patch_map.get((bx, by), "peach")
                
            face.material_index = mat_index_map[mat_key]
            
    bm.to_mesh(mesh)
    bm.free()
    
    # Apply Modifiers
    mod_sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.036
    mod_sol.offset = -1.0
    mod_sol.use_rim = True
    
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    return obj

def build_stitch_lines(materials):
    """Generate physical seam stitching details along box grid boundaries."""
    bm = bmesh.new()
    
    nx, ny = 6, 8
    width, length = 1.8, 2.2
    half_w, half_l = width / 2.0, length / 2.0
    
    # Vertical seam lines
    for bx in range(1, nx):
        x = -half_w + bx * (width / nx)
        y_start = -half_l + 0.04
        y_end = half_l - 0.36
        
        y = y_start
        while y < y_end:
            w1 = 0.007 * math.sin(x * 5.0 + y * 3.8)
            w2 = 0.004 * math.cos(x * 9.5 - y * 7.2 + 0.6)
            z = 0.003 + w1 + w2
            
            trans_mat = Matrix.Translation((x, y, z))
            bmesh.ops.create_cone(
                bm,
                cap_ends=True,
                radius1=0.0012,
                radius2=0.0012,
                depth=0.008,
                segments=6,
                matrix=trans_mat
            )
            y += 0.016
            
    # Horizontal seam lines
    for by in range(1, ny - 1):
        y = -half_l + by * (length / ny)
        x_start = -half_w + 0.04
        x_end = half_w - 0.04
        
        x = x_start
        while x < x_end:
            w1 = 0.007 * math.sin(x * 5.0 + y * 3.8)
            w2 = 0.004 * math.cos(x * 9.5 - y * 7.2 + 0.6)
            z = 0.003 + w1 + w2
            
            rot_mat = Matrix.Rotation(math.radians(90), 4, 'Y')
            trans_mat = Matrix.Translation((x, y, z))
            bmesh.ops.create_cone(
                bm,
                cap_ends=True,
                radius1=0.0012,
                radius2=0.0012,
                depth=0.008,
                segments=6,
                matrix=trans_mat @ rot_mat
            )
            x += 0.016
            
    mesh_stitches = bpy.data.meshes.new("StitchesMesh")
    bm.to_mesh(mesh_stitches)
    bm.free()
    
    obj_stitches = bpy.data.objects.new("Stitches", mesh_stitches)
    obj_stitches.data.materials.append(materials["thread"])
    bpy.context.collection.objects.link(obj_stitches)
    return obj_stitches

def main():
    clear_scene()
    materials = setup_materials()
    comforter = build_comforter(materials)
    stitches = build_stitch_lines(materials)

if __name__ == "__main__":
    main()
