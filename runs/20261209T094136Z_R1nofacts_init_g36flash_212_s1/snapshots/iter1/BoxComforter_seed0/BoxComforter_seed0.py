import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_fabric_bump_node(nodes, links, output_socket, strength=0.015, scale=120.0):
    """Creates a subtle procedural fabric weave bump map."""
    tex_noise = nodes.new(type='ShaderNodeTexNoise')
    tex_noise.inputs['Scale'].default_value = scale
    tex_noise.inputs['Detail'].default_value = 5.0
    tex_noise.inputs['Roughness'].default_value = 0.8

    bump = nodes.new(type='ShaderNodeBump')
    bump.inputs['Strength'].default_value = strength
    
    links.new(tex_noise.outputs['Factor'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], output_socket)

def set_bsdf_prop(bsdf, prop_name, val):
    if prop_name in bsdf.inputs:
        bsdf.inputs[prop_name].default_value = val

def build_materials():
    materials = {}

    # 1. Peach-Pink Dominant
    mat_peach = bpy.data.materials.new(name="Mat_PeachPink")
    mat_peach.use_nodes = True
    nodes = mat_peach.node_tree.nodes
    links = mat_peach.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    set_bsdf_prop(bsdf, 'Base Color', (0.95, 0.62, 0.58, 1.0))
    set_bsdf_prop(bsdf, 'Roughness', 0.7)
    set_bsdf_prop(bsdf, 'Sheen Weight', 0.6)
    create_fabric_bump_node(nodes, links, bsdf.inputs['Normal'], strength=0.012)
    materials['P'] = mat_peach

    # 2. Lavender Polka Dot
    mat_lav_dot = bpy.data.materials.new(name="Mat_LavenderDot")
    mat_lav_dot.use_nodes = True
    nodes = mat_lav_dot.node_tree.nodes
    links = mat_lav_dot.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    set_bsdf_prop(bsdf, 'Roughness', 0.68)
    set_bsdf_prop(bsdf, 'Sheen Weight', 0.5)

    tex_coord = nodes.new(type='ShaderNodeTexCoord')
    voronoi = nodes.new(type='ShaderNodeTexVoronoi')
    voronoi.feature = 'F1'
    voronoi.inputs['Scale'].default_value = 45.0
    
    ramp = nodes.new(type='ShaderNodeValToRGB')
    ramp.color_ramp.interpolation = 'CONSTANT'
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[0].color = (0.75, 0.64, 0.82, 1.0)  # Lavender base
    ramp.color_ramp.elements[1].position = 0.29
    ramp.color_ramp.elements[1].color = (0.98, 0.95, 0.92, 1.0)  # Cream dots

    links.new(tex_coord.outputs['UV'], voronoi.inputs['Vector'])
    links.new(voronoi.outputs['Distance'], ramp.inputs['Factor'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    create_fabric_bump_node(nodes, links, bsdf.inputs['Normal'], strength=0.01)
    materials['L'] = mat_lav_dot

    # 3. Cream Square Block
    mat_cream = bpy.data.materials.new(name="Mat_CreamBlock")
    mat_cream.use_nodes = True
    nodes = mat_cream.node_tree.nodes
    links = mat_cream.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    set_bsdf_prop(bsdf, 'Base Color', (0.96, 0.93, 0.85, 1.0))
    set_bsdf_prop(bsdf, 'Roughness', 0.72)
    set_bsdf_prop(bsdf, 'Sheen Weight', 0.4)
    create_fabric_bump_node(nodes, links, bsdf.inputs['Normal'], strength=0.015)
    materials['C'] = mat_cream

    # 4. Pale Blue Dotted
    mat_blue = bpy.data.materials.new(name="Mat_BlueDot")
    mat_blue.use_nodes = True
    nodes = mat_blue.node_tree.nodes
    links = mat_blue.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    set_bsdf_prop(bsdf, 'Roughness', 0.65)
    set_bsdf_prop(bsdf, 'Sheen Weight', 0.5)

    tex_coord = nodes.new(type='ShaderNodeTexCoord')
    voronoi = nodes.new(type='ShaderNodeTexVoronoi')
    voronoi.feature = 'F1'
    voronoi.inputs['Scale'].default_value = 55.0

    ramp = nodes.new(type='ShaderNodeValToRGB')
    ramp.color_ramp.interpolation = 'CONSTANT'
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.65, 0.82, 0.88, 1.0)  # Pale blue base
    ramp.color_ramp.elements[1].position = 0.26
    ramp.color_ramp.elements[1].color = (0.35, 0.55, 0.68, 1.0)  # Darker blue dots

    links.new(tex_coord.outputs['UV'], voronoi.inputs['Vector'])
    links.new(voronoi.outputs['Distance'], ramp.inputs['Factor'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    create_fabric_bump_node(nodes, links, bsdf.inputs['Normal'], strength=0.01)
    materials['B'] = mat_blue

    # 5. Folded Lavender Border Strip
    mat_border = bpy.data.materials.new(name="Mat_LavenderBorder")
    mat_border.use_nodes = True
    nodes = mat_border.node_tree.nodes
    links = mat_border.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    set_bsdf_prop(bsdf, 'Base Color', (0.68, 0.55, 0.78, 1.0))
    set_bsdf_prop(bsdf, 'Roughness', 0.6)
    set_bsdf_prop(bsdf, 'Sheen Weight', 0.7)
    create_fabric_bump_node(nodes, links, bsdf.inputs['Normal'], strength=0.015)
    materials['BORDER'] = mat_border

    return materials

def generate_comforter():
    clear_scene()

    # Dimensions & Quilting Grid Config
    width = 1.8
    length = 2.2
    cols = 6
    rows = 8
    sub_x = 8  # resolution per cell
    sub_y = 8

    # Patchwork Layout Matrix (cols x rows)
    # P: Peach, L: Lavender Dot, C: Cream, B: Blue Dot
    patchwork_map = [
        ['P', 'L', 'P', 'C', 'P', 'B'], # row 0 (bottom)
        ['C', 'P', 'B', 'P', 'L', 'P'],
        ['P', 'B', 'P', 'L', 'P', 'C'],
        ['L', 'P', 'C', 'P', 'B', 'P'],
        ['B', 'C', 'P', 'P', 'B', 'P'],
        ['P', 'P', 'L', 'P', 'P', 'C'],
        ['C', 'P', 'B', 'P', 'L', 'P'],
        ['P', 'L', 'P', 'C', 'P', 'B'], # row 7 (top)
    ]

    materials = build_materials()
    mat_keys = ['P', 'L', 'C', 'B', 'BORDER']

    # Total grid dimensions in vertices
    total_verts_x = cols * sub_x + 1
    total_verts_y = rows * sub_y + 1

    dx = width / cols
    dy = length / rows

    bm = bmesh.new()

    # Store vertex references for top and bottom surfaces
    top_verts = {}
    bot_verts = {}

    # Procedural deformation parameters
    puff_height = 0.042
    base_thickness = 0.012

    def get_z_offsets(x, y, cx, cy, u, v):
        # Local cell puff factor (0 at edges, 1 at center)
        puff_x = math.sin(math.pi * u)
        puff_y = math.sin(math.pi * v)
        cell_puff = math.pow(puff_x * puff_y, 0.65)

        # Macro organic folds / wrinkles
        wave1 = 0.014 * math.sin(2.2 * x + 1.5 * y)
        wave2 = 0.008 * math.cos(4.5 * x - 3.2 * y)
        wave3 = 0.005 * math.sin(9.0 * x + 7.0 * y)
        macro_z = wave1 + wave2 + wave3

        # Edge relaxation (droop at outer boundaries)
        edge_dist_x = abs(x) / (width * 0.5)
        edge_dist_y = abs(y) / (length * 0.5)
        droop = -0.02 * (math.pow(edge_dist_x, 4) + math.pow(edge_dist_y, 4))

        z_center = macro_z + droop
        z_top = z_center + base_thickness * 0.5 + puff_height * cell_puff
        z_bot = z_center - base_thickness * 0.5 - puff_height * cell_puff * 0.65

        return z_top, z_bot

    # Create Vertices
    for ix in range(total_verts_x):
        cx = min(ix // sub_x, cols - 1)
        u = (ix % sub_x) / float(sub_x)
        if ix == total_verts_x - 1:
            u = 1.0
        x = -width / 2.0 + (cx + u) * dx

        for iy in range(total_verts_y):
            cy = min(iy // sub_y, rows - 1)
            v = (iy % sub_y) / float(sub_y)
            if iy == total_verts_y - 1:
                v = 1.0
            y = -length / 2.0 + (cy + v) * dy

            z_top, z_bot = get_z_offsets(x, y, cx, cy, u, v)

            top_verts[(ix, iy)] = bm.verts.new((x, y, z_top))
            bot_verts[(ix, iy)] = bm.verts.new((x, y, z_bot))

    bm.verts.ensure_lookup_table()

    # Create Faces & Assign Patchwork Material Slots
    for cx in range(cols):
        for cy in range(rows):
            mat_code = patchwork_map[cy][cx]
            mat_idx = mat_keys.index(mat_code)

            for sx in range(sub_x):
                ix = cx * sub_x + sx
                for sy in range(sub_y):
                    iy = cy * sub_y + sy

                    # Top Face (facing +Z)
                    v_t0 = top_verts[(ix, iy)]
                    v_t1 = top_verts[(ix + 1, iy)]
                    v_t2 = top_verts[(ix + 1, iy + 1)]
                    v_t3 = top_verts[(ix, iy + 1)]
                    f_top = bm.faces.new((v_t0, v_t1, v_t2, v_t3))
                    f_top.material_index = mat_idx

                    # Bottom Face (facing -Z)
                    v_b0 = bot_verts[(ix, iy)]
                    v_b1 = bot_verts[(ix + 1, iy)]
                    v_b2 = bot_verts[(ix + 1, iy + 1)]
                    v_b3 = bot_verts[(ix, iy + 1)]
                    f_bot = bm.faces.new((v_b0, v_b3, v_b2, v_b1))
                    f_bot.material_index = mat_idx

    # Side Border Seams (connect perimeter top to bottom)
    # Bottom (-Y) and Top (+Y) edges
    for ix in range(total_verts_x - 1):
        # -Y edge
        f = bm.faces.new((top_verts[(ix, 0)], top_verts[(ix + 1, 0)], bot_verts[(ix + 1, 0)], bot_verts[(ix, 0)]))
        f.material_index = 0
        # +Y edge
        f = bm.faces.new((top_verts[(ix + 1, total_verts_y - 1)], top_verts[(ix, total_verts_y - 1)], bot_verts[(ix, total_verts_y - 1)], bot_verts[(ix + 1, total_verts_y - 1)]))
        f.material_index = 0

    # Left (-X) and Right (+X) edges
    for iy in range(total_verts_y - 1):
        # -X edge
        f = bm.faces.new((top_verts[(0, iy + 1)], top_verts[(0, iy)], bot_verts[(0, iy)], bot_verts[(0, iy + 1)]))
        f.material_index = 0
        # +X edge
        f = bm.faces.new((top_verts[(total_verts_x - 1, iy)], top_verts[(total_verts_x - 1, iy + 1)], bot_verts[(total_verts_x - 1, iy + 1)], bot_verts[(total_verts_x - 1, iy)]))
        f.material_index = 0

    # Generate UVs for procedural textures
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for face in bm.faces:
        for loop in face.loops:
            vert = loop.vert
            u_coord = (vert.co.x + width / 2.0) / width
            v_coord = (vert.co.y + length / 2.0) / length
            loop[uv_layer].uv = (u_coord, v_coord)

    bm.normal_update()
    
    # Mesh Object creation
    mesh_data = bpy.data.meshes.new("Comforter_Mesh")
    bm.to_mesh(mesh_data)
    bm.free()

    comforter_obj = bpy.data.objects.new("BoxStitched_Comforter", mesh_data)
    bpy.context.collection.objects.link(comforter_obj)

    # Attach Materials to Comforter Object
    for mk in mat_keys:
        comforter_obj.data.materials.append(materials[mk])

    # Enable Smooth Shading
    for poly in comforter_obj.data.polygons:
        poly.use_smooth = True

    # Subdivision Surface Modifier for plush smoothness
    subsurf = comforter_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.render_levels = 2
    subsurf.levels = 2

    # --- FOLDED LAVENDER BORDER STRIP (Top Short End) ---
    # Create a decorative lavender hem/binding strip folded over the top end (+Y)
    border_bm = bmesh.new()

    border_width = width + 0.04
    border_len = 0.28  # how far back the fold extends
    b_res_x = 32
    b_res_y = 20

    y_top_edge = length * 0.5
    y_start = y_top_edge - border_len

    border_verts = {}
    border_mat_idx = mat_keys.index('BORDER')

    for ix in range(b_res_x + 1):
        u = ix / float(b_res_x)
        bx = -border_width / 2.0 + u * border_width

        for iy in range(b_res_y + 1):
            v = iy / float(b_res_y)  # 0 at start, 1 at folded tip
            by = y_start + v * (border_len + 0.04)

            # Match top comforter profile height plus slight offset
            cell_u = ((bx + width / 2.0) / dx) % 1.0
            cell_v = ((min(by, y_top_edge) + length / 2.0) / dy) % 1.0
            cell_puff = math.pow(math.sin(math.pi * cell_u) * math.sin(math.pi * cell_v), 0.65)
            
            macro_z = 0.014 * math.sin(2.2 * bx + 1.5 * by) + 0.008 * math.cos(4.5 * bx - 3.2 * by)
            base_z = macro_z + base_thickness * 0.5 + puff_height * cell_puff

            # Fold curve profile wrapping back over the top
            if by > y_top_edge:
                # Arc curve wrapping around the short end edge
                angle = (by - y_top_edge) / 0.04 * math.pi
                bz = base_z + 0.012 * math.sin(angle) - 0.01 * (1.0 - math.cos(angle))
            else:
                # Resting on top surface of comforter
                bz = base_z + 0.006 + 0.003 * math.sin(v * math.pi * 2)

            border_verts[(ix, iy)] = border_bm.verts.new((bx, by, bz))

    border_bm.verts.ensure_lookup_table()

    # Create Border Faces (Top layer & Solid Thickness Layer)
    for ix in range(b_res_x):
        for iy in range(b_res_y):
            v0 = border_verts[(ix, iy)]
            v1 = border_verts[(ix + 1, iy)]
            v2 = border_verts[(ix + 1, iy + 1)]
            v3 = border_verts[(ix, iy + 1)]
            f_b = border_bm.faces.new((v0, v1, v2, v3))
            f_b.material_index = border_mat_idx

    # Extrude small thickness for the border fabric hem
    border_bm.normal_update()
    bmesh.ops.solidify(border_bm, geom=border_bm.faces, thickness=0.006)

    # UV Map for border
    b_uv_layer = border_bm.loops.layers.uv.new("UVMap")
    for face in border_bm.faces:
        for loop in face.loops:
            vert = loop.vert
            loop[b_uv_layer].uv = ((vert.co.x + border_width / 2.0) / border_width, (vert.co.y - y_start) / border_len)

    border_mesh = bpy.data.meshes.new("Border_Mesh")
    border_bm.to_mesh(border_mesh)
    border_bm.free()

    border_obj = bpy.data.objects.new("Lavender_Border_Strip", border_mesh)
    bpy.context.collection.objects.link(border_obj)

    for mk in mat_keys:
        border_obj.data.materials.append(materials[mk])

    for poly in border_obj.data.polygons:
        poly.use_smooth = True

    border_sub = border_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    border_sub.render_levels = 2
    border_sub.levels = 2

    # Parent border to main comforter object
    border_obj.parent = comforter_obj

    # Slightly tilt the entire comforter assembly for realistic top-down viewing presentation
    comforter_obj.rotation_euler = (math.radians(12.0), math.radians(-8.0), math.radians(15.0))

if __name__ == "__main__":
    generate_comforter()