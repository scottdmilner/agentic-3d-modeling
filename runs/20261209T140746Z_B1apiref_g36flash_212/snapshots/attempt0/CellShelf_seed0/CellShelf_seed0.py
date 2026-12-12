import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_box(bm, center, size):
    dx, dy, dz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    cx, cy, cz = center
    verts = [
        bm.verts.new((cx - dx, cy - dy, cz - dz)),
        bm.verts.new((cx + dx, cy - dy, cz - dz)),
        bm.verts.new((cx + dx, cy + dy, cz - dz)),
        bm.verts.new((cx - dx, cy + dy, cz - dz)),
        bm.verts.new((cx - dx, cy - dy, cz + dz)),
        bm.verts.new((cx + dx, cy - dy, cz + dz)),
        bm.verts.new((cx + dx, cy + dy, cz + dz)),
        bm.verts.new((cx - dx, cy + dy, cz + dz)),
    ]
    faces = [
        (verts[0], verts[3], verts[2], verts[1]),
        (verts[4], verts[5], verts[6], verts[7]),
        (verts[0], verts[1], verts[5], verts[4]),
        (verts[2], verts[3], verts[7], verts[6]),
        (verts[0], verts[4], verts[7], verts[3]),
        (verts[1], verts[2], verts[6], verts[5]),
    ]
    for f in faces:
        bm.faces.new(f)

def clip_polygon_2d(poly, p_point, p_normal):
    def is_inside(p):
        return (p[0] - p_point[0]) * p_normal[0] + (p[1] - p_point[1]) * p_normal[1] >= 0

    def intersect(p1, p2):
        d1 = (p1[0] - p_point[0]) * p_normal[0] + (p1[1] - p_point[1]) * p_normal[1]
        d2 = (p2[0] - p_point[0]) * p_normal[0] + (p2[1] - p_point[1]) * p_normal[1]
        denom = d1 - d2
        t = d1 / denom if abs(denom) > 1e-6 else 0.0
        return (p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1]))

    output = []
    if not poly:
        return output
    s = poly[-1]
    for e in poly:
        if is_inside(e):
            if is_inside(s):
                output.append(e)
            else:
                output.append(intersect(s, e))
                output.append(e)
        elif is_inside(s):
            output.append(intersect(s, e))
        s = e
    return output

def add_diagonal_divider(bm, center_x, center_z, cell_w, cell_h, depth, thick, angle_rad):
    L = math.sqrt(cell_w**2 + cell_h**2) + 0.2
    T2 = thick / 2.0
    rect = [(-L / 2.0, -T2), (L / 2.0, -T2), (L / 2.0, T2), (-L / 2.0, T2)]

    cos_a, sin_a = math.cos(angle_rad), math.sin(angle_rad)
    poly = [(x * cos_a - z * sin_a, x * sin_a + z * cos_a) for x, z in rect]

    W2, H2 = cell_w / 2.0, cell_h / 2.0
    poly = clip_polygon_2d(poly, (W2, 0), (-1, 0))
    poly = clip_polygon_2d(poly, (-W2, 0), (1, 0))
    poly = clip_polygon_2d(poly, (0, H2), (0, -1))
    poly = clip_polygon_2d(poly, (0, -H2), (0, 1))

    if len(poly) < 3:
        return

    front_y = depth / 2.0
    back_y = -depth / 2.0

    front_verts = [bm.verts.new((px + center_x, front_y, pz + center_z)) for px, pz in poly]
    back_verts = [bm.verts.new((px + center_x, back_y, pz + center_z)) for px, pz in poly]

    bm.faces.new(front_verts)
    bm.faces.new(list(reversed(back_verts)))

    N = len(poly)
    for i in range(N):
        i_next = (i + 1) % N
        bm.faces.new([front_verts[i], front_verts[i_next], back_verts[i_next], back_verts[i]])

def build_cell_shelf_unit():
    clear_scene()

    cols = 5
    rows = 3
    unit_w = 2.40
    unit_h = 1.20
    unit_d = 0.36

    plinth_h = 0.08
    plinth_recess_x = 0.04
    plinth_recess_y = 0.03

    t_outer = 0.035
    t_grid = 0.020
    t_cross = 0.015
    cross_recess = 0.010

    inner_w = unit_w - 2.0 * t_outer
    inner_h = unit_h - 2.0 * t_outer

    cell_w = (inner_w - (cols - 1) * t_grid) / cols
    cell_h = (inner_h - (rows - 1) * t_grid) / rows

    bm = bmesh.new()

    # 1. Base Plinth
    plinth_center = (0.0, 0.0, plinth_h / 2.0)
    plinth_size = (unit_w - 2.0 * plinth_recess_x, unit_d - 2.0 * plinth_recess_y, plinth_h)
    create_box(bm, plinth_center, plinth_size)

    # 2. Main Outer Cabinet Box
    cab_bottom_z = plinth_h
    cab_center_z = cab_bottom_z + unit_h / 2.0

    # Bottom board
    create_box(bm, (0.0, 0.0, cab_bottom_z + t_outer / 2.0), (unit_w, unit_d, t_outer))
    # Top board
    create_box(bm, (0.0, 0.0, cab_bottom_z + unit_h - t_outer / 2.0), (unit_w, unit_d, t_outer))
    # Left side board
    side_h = unit_h - 2.0 * t_outer
    create_box(bm, (-unit_w / 2.0 + t_outer / 2.0, 0.0, cab_center_z), (t_outer, unit_d, side_h))
    # Right side board
    create_box(bm, (unit_w / 2.0 - t_outer / 2.0, 0.0, cab_center_z), (t_outer, unit_d, side_h))

    # 3. Horizontal Grid Shelves
    inner_x_min = -unit_w / 2.0 + t_outer
    inner_z_min = cab_bottom_z + t_outer

    for r in range(1, rows):
        shelf_z = inner_z_min + r * cell_h + (r - 0.5) * t_grid
        create_box(bm, (0.0, 0.0, shelf_z), (inner_w, unit_d, t_grid))

    # 4. Vertical Grid Dividers
    for r in range(rows):
        row_z_center = inner_z_min + r * (cell_h + t_grid) + cell_h / 2.0
        for c in range(1, cols):
            div_x = inner_x_min + c * cell_w + (c - 0.5) * t_grid
            create_box(bm, (div_x, 0.0, row_z_center), (t_grid, unit_d, cell_h))

    # 5. Diagonal Cross Dividers (X inside each cell)
    diag_angle = math.atan2(cell_h, cell_w)
    cross_depth = unit_d - 2.0 * cross_recess

    for r in range(rows):
        cell_z_center = inner_z_min + r * (cell_h + t_grid) + cell_h / 2.0
        for c in range(cols):
            cell_x_center = inner_x_min + c * (cell_w + t_grid) + cell_w / 2.0

            add_diagonal_divider(
                bm, cell_x_center, cell_z_center,
                cell_w, cell_h, cross_depth, t_cross, diag_angle
            )
            add_diagonal_divider(
                bm, cell_x_center, cell_z_center,
                cell_w, cell_h, cross_depth, t_cross, -diag_angle
            )

    mesh = bpy.data.meshes.new("CellShelfMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("CellShelfUnit", mesh)
    bpy.context.collection.objects.link(obj)

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0025
    bevel.segments = 2
    bevel.limit_method = 'ANGLE'
    bevel.angle_limit = math.radians(35.0)

    # Light wood material setup
    mat = bpy.data.materials.new(name="LightWoodMaterial")
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new('ShaderNodeOutputMaterial')
    node_bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    node_bsdf.inputs['Base Color'].default_value = (0.78, 0.64, 0.48, 1.0)
    node_bsdf.inputs['Roughness'].default_value = 0.35

    node_noise = nodes.new('ShaderNodeTexNoise')
    node_noise.inputs['Scale'].default_value = 14.0
    node_noise.inputs['Detail'].default_value = 3.0

    node_ramp = nodes.new('ShaderNodeValToRGB')
    node_ramp.color_ramp.elements[0].position = 0.35
    node_ramp.color_ramp.elements[0].color = (0.70, 0.56, 0.40, 1.0)
    node_ramp.color_ramp.elements[1].position = 0.65
    node_ramp.color_ramp.elements[1].color = (0.84, 0.70, 0.54, 1.0)

    links.new(node_noise.outputs['Factor'], node_ramp.inputs['Fac'])
    links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

    obj.data.materials.append(mat)

build_cell_shelf_unit()
