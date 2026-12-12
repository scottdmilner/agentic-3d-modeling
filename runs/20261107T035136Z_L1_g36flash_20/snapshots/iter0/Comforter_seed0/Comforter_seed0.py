import bpy
import bmesh
import math
from mathutils import Vector

def clear_scene():
    """Clear all objects, meshes, and materials from the current scene."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for curve in list(bpy.data.curves):
        bpy.data.curves.remove(curve, do_unlink=True)

def create_patch_material(name, base_color, pattern_type="solid", sec_color=(1, 1, 1, 1), scale=22.0, roughness=0.85):
    """Create a procedural fabric material with noise micro-bump and pattern variations."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_out.location = (400, 0)

    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (100, 0)
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = roughness

    if pattern_type == "solid":
        node_bsdf.inputs['Base Color'].default_value = base_color
    elif pattern_type in ("polka", "dots_grid"):
        tex_coord = nodes.new(type='ShaderNodeTexCoord')
        tex_coord.location = (-600, 0)

        voronoi = nodes.new(type='ShaderNodeTexVoronoi')
        voronoi.location = (-400, 0)
        voronoi.inputs['Scale'].default_value = scale
        links.new(tex_coord.outputs['Object'], voronoi.inputs['Vector'])

        ramp = nodes.new(type='ShaderNodeValToRGB')
        ramp.location = (-200, 0)

        if pattern_type == "polka":
            ramp.color_ramp.elements[0].position = 0.22
            ramp.color_ramp.elements[0].color = sec_color
            ramp.color_ramp.elements[1].position = 0.26
            ramp.color_ramp.elements[1].color = base_color
        else:
            ramp.color_ramp.elements[0].position = 0.16
            ramp.color_ramp.elements[0].color = sec_color
            ramp.color_ramp.elements[1].position = 0.19
            ramp.color_ramp.elements[1].color = base_color

        links.new(voronoi.outputs['Distance'], ramp.inputs['Fac'])
        links.new(ramp.outputs['Color'], node_bsdf.inputs['Base Color'])

    # Micro fabric weave noise
    noise = nodes.new(type='ShaderNodeTexNoise')
    noise.location = (-400, -300)
    noise.inputs['Scale'].default_value = 180.0

    bump = nodes.new(type='ShaderNodeBump')
    bump.location = (-200, -300)
    bump.inputs['Strength'].default_value = 0.035
    links.new(noise.outputs['Factor'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], node_bsdf.inputs['Normal'])

    return mat

def get_surface_point(x, y_flat, is_top, nx_patches=6, ny_patches=8):
    """
    Calculate 3D position for a point on the comforter.
    Evaluates flat puffy quilt deformation and applies a 180-degree fold along the top short end.
    """
    x_min, x_max = -0.9, 0.9
    y_min, y_max = -1.1, 1.14

    w_patch = (x_max - x_min) / nx_patches
    y_patch_max = 0.96
    h_patch = (y_patch_max - y_min) / ny_patches

    # Cell local coordinates
    u = ((x - x_min) % w_patch) / w_patch
    if y_flat <= y_patch_max:
        v = ((y_flat - y_min) % h_patch) / h_patch
    else:
        v = (y_flat - y_patch_max) / (y_max - y_patch_max)

    # Quilt pillow puffiness
    puff_u = math.sin(math.pi * max(0.0, min(1.0, u)))
    puff_v = math.sin(math.pi * max(0.0, min(1.0, v)))
    puff = (puff_u * puff_v) ** 0.65

    # Seam indentation
    du = min(u, 1.0 - u)
    dv = min(v, 1.0 - v) if y_flat <= y_patch_max else 0.5
    seam_dist = min(du * w_patch, dv * h_patch)
    seam_factor = math.tanh(seam_dist / 0.016)
    stitch_indent = 0.003 * math.exp(-(seam_dist / 0.003) ** 2)

    # Base thickness & organic cloth wrinkles
    base_thick = 0.045
    wrinkle1 = 0.0045 * math.sin(16 * x + 12 * y_flat)
    wrinkle2 = 0.0030 * math.cos(28 * x - 20 * y_flat)
    wrinkle3 = 0.0020 * math.sin(42 * x + 48 * y_flat)
    sag = -0.012 * (1.0 - (x / 0.9) ** 2) * (1.0 - (y_flat / 1.14) ** 2)

    total_wrinkle = wrinkle1 + wrinkle2 + wrinkle3 + sag

    if is_top:
        dz = (base_thick * 0.5 + 0.022 * puff * seam_factor - stitch_indent) + total_wrinkle
    else:
        dz = (-base_thick * 0.5 - 0.018 * puff * seam_factor + stitch_indent) + total_wrinkle * 0.6

    # Apply 180-degree turn-down fold along the top end
    y_fold = 0.58
    r_fold = 0.046

    if y_flat <= y_fold:
        X = x
        Y = y_flat
        Z = dz
    else:
        s = y_flat - y_fold
        l_arc = math.pi * r_fold

        if s <= l_arc:
            theta = s / r_fold
            nr_y = math.sin(theta)
            nr_z = math.cos(theta)
            cY = y_fold + r_fold * math.sin(theta)
            cZ = r_fold * (1.0 - math.cos(theta))

            X = x
            Y = cY + dz * nr_y
            Z = cZ + dz * nr_z
        else:
            d = s - l_arc
            gap = 0.006
            X = x
            Y = y_fold - d
            Z = 2.0 * r_fold + gap - dz

    return Vector((X, Y, Z))

def build_comforter():
    clear_scene()

    # Define Patchwork Material Palette (Soft Pastels)
    mat_peach = create_patch_material("Mat_Peach", (0.96, 0.65, 0.58, 1.0), "solid")
    mat_lavender = create_patch_material("Mat_Lavender_Dots", (0.76, 0.66, 0.84, 1.0), "polka", (0.98, 0.96, 0.95, 1.0), scale=24.0)
    mat_blue = create_patch_material("Mat_Blue_Dots", (0.55, 0.73, 0.86, 1.0), "dots_grid", (0.98, 0.96, 0.95, 1.0), scale=28.0)
    mat_cream = create_patch_material("Mat_Cream", (0.96, 0.92, 0.83, 1.0), "solid")
    mat_pink = create_patch_material("Mat_PalePink", (0.96, 0.76, 0.79, 1.0), "solid")
    mat_border = create_patch_material("Mat_Border", (0.95, 0.89, 0.82, 1.0), "solid", roughness=0.45)
    mat_piping = create_patch_material("Mat_Piping", (0.94, 0.88, 0.80, 1.0), "solid", roughness=0.5)

    materials = [mat_peach, mat_lavender, mat_blue, mat_cream, mat_pink, mat_border, mat_piping]

    # Patch Distribution Matrix (6 cols x 8 rows) - Peach dominant
    PATCH_MAP = [
        [0, 1, 0, 3, 0, 2],
        [3, 0, 2, 0, 4, 0],
        [0, 4, 0, 1, 0, 3],
        [2, 0, 3, 0, 1, 0],
        [0, 1, 0, 4, 0, 2],
        [4, 0, 2, 0, 3, 0],
        [0, 3, 0, 1, 0, 4],
        [1, 0, 4, 0, 2, 0],
    ]

    nx_div = 60
    ny_div = 84

    x_min, x_max = -0.9, 0.9
    y_min, y_max = -1.1, 1.14

    bm = bmesh.new()

    v_top = [[None for _ in range(ny_div + 1)] for _ in range(nx_div + 1)]
    v_bot = [[None for _ in range(ny_div + 1)] for _ in range(nx_div + 1)]

    # Generate Mesh Vertices
    for i in range(nx_div + 1):
        x = x_min + (i / nx_div) * (x_max - x_min)
        for j in range(ny_div + 1):
            y_flat = y_min + (j / ny_div) * (y_max - y_min)
            pt_top = get_surface_point(x, y_flat, is_top=True)
            pt_bot = get_surface_point(x, y_flat, is_top=False)
            v_top[i][j] = bm.verts.new(pt_top)
            v_bot[i][j] = bm.verts.new(pt_bot)

    # Top Surface Faces
    for i in range(nx_div):
        x_mid = x_min + ((i + 0.5) / nx_div) * (x_max - x_min)
        for j in range(ny_div):
            y_mid = y_min + ((j + 0.5) / ny_div) * (y_max - y_min)

            face = bm.faces.new((v_top[i][j], v_top[i + 1][j], v_top[i + 1][j + 1], v_top[i][j + 1]))

            if y_mid >= 0.96:
                face.material_index = 5  # Folded border strip
            else:
                col = max(0, min(5, int((x_mid - x_min) / 0.3)))
                row = max(0, min(7, int((y_mid - y_min) / 0.2575)))
                face.material_index = PATCH_MAP[row][col]

    # Bottom Surface Faces
    for i in range(nx_div):
        for j in range(ny_div):
            face = bm.faces.new((v_bot[i][j], v_bot[i][j + 1], v_bot[i + 1][j + 1], v_bot[i + 1][j]))
            face.material_index = 3  # Cream lining

    # Side Wall Faces (Connecting rim)
    for i in range(nx_div):
        f1 = bm.faces.new((v_top[i][0], v_top[i + 1][0], v_bot[i + 1][0], v_bot[i][0]))
        f1.material_index = 5
        f2 = bm.faces.new((v_top[i + 1][ny_div], v_top[i][ny_div], v_bot[i][ny_div], v_bot[i + 1][ny_div]))
        f2.material_index = 5

    for j in range(ny_div):
        f3 = bm.faces.new((v_top[0][j + 1], v_top[0][j], v_bot[0][j], v_bot[0][j + 1]))
        f3.material_index = 5
        f4 = bm.faces.new((v_top[nx_div][j], v_top[nx_div][j + 1], v_bot[nx_div][j + 1], v_bot[nx_div][j]))
        f4.material_index = 5

    # Generate Perimeter Piping Cord
    boundary_pts = []
    for i in range(nx_div):
        x = x_min + (i / nx_div) * (x_max - x_min)
        boundary_pts.append((x, y_min))
    for j in range(ny_div):
        y = y_min + (j / ny_div) * (y_max - y_min)
        boundary_pts.append((x_max, y))
    for i in range(nx_div, 0, -1):
        x = x_min + (i / nx_div) * (x_max - x_min)
        boundary_pts.append((x, y_max))
    for j in range(ny_div, 0, -1):
        y = y_min + (j / ny_div) * (y_max - y_min)
        boundary_pts.append((x_min, y))

    K = len(boundary_pts)
    pipe_radius = 0.007
    pipe_rings = []

    for k in range(K):
        x, yf = boundary_pts[k]
        p_mid = get_surface_point(x, yf, is_top=True) * 0.5 + get_surface_point(x, yf, is_top=False) * 0.5

        prev_x, prev_yf = boundary_pts[(k - 1) % K]
        next_x, next_yf = boundary_pts[(k + 1) % K]
        p_prev = get_surface_point(prev_x, prev_yf, is_top=True) * 0.5 + get_surface_point(prev_x, prev_yf, is_top=False) * 0.5
        p_next = get_surface_point(next_x, next_yf, is_top=True) * 0.5 + get_surface_point(next_x, next_yf, is_top=False) * 0.5

        tangent = (p_next - p_prev).normalized()
        up = Vector((0, 0, 1)) if abs(tangent.z) < 0.85 else Vector((1, 0, 0))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()

        ring_verts = []
        for m in range(6):
            phi = 2.0 * math.pi * m / 6.0
            offset = pipe_radius * (math.cos(phi) * normal + math.sin(phi) * binormal)
            v = bm.verts.new(p_mid + offset)
            ring_verts.append(v)
        pipe_rings.append(ring_verts)

    for k in range(K):
        k_next = (k + 1) % K
        for m in range(6):
            m_next = (m + 1) % 6
            pf = bm.faces.new((
                pipe_rings[k][m],
                pipe_rings[k_next][m],
                pipe_rings[k_next][m_next],
                pipe_rings[k][m_next]
            ))
            pf.material_index = 6  # Piping material

    bm.normal_update()

    # Create Object & Mesh
    mesh_data = bpy.data.meshes.new("ComforterMesh")
    bm.to_mesh(mesh_data)
    bm.free()

    for mat in materials:
        mesh_data.materials.append(mat)

    # Enable Smooth Shading
    for poly in mesh_data.polygons:
        poly.use_smooth = True

    comforter_obj = bpy.data.objects.new("PatchworkComforter", mesh_data)
    bpy.context.collection.objects.link(comforter_obj)

    # Add Subdivision Surface Modifier for Soft Fabric Curves
    subsurf = comforter_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Center Mesh at Origin
    comforter_obj.select_set(True)
    bpy.context.view_layer.objects.active = comforter_obj
    comforter_obj.location = (0, 0.18, 0)

build_comforter()
