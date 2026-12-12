import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def reset_scene():
    """Clear all default objects from the scene."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

def create_minimalist_oval_rug():
    reset_scene()

    # Rug dimensions
    radius_x = 1.4      # Semi-major axis (meters)
    radius_y = 0.9      # Semi-minor axis (meters)
    thickness = 0.012   # Base rug thickness (1.2 cm)
    grid_res = 70       # Grid resolution for high quality topology

    # Create main rug mesh
    mesh = bpy.data.meshes.new("OvalRugMesh")
    obj = bpy.data.objects.new("OvalRug", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Generate a square grid and map it to an ellipse using square-to-disk mapping
    # This yields clean quad topology across the entire oval without pole artifacts.
    grid_verts = []
    
    for i in range(grid_res + 1):
        u = -1.0 + 2.0 * (i / grid_res)
        row = []
        for j in range(grid_res + 1):
            v = -1.0 + 2.0 * (j / grid_res)

            # Square to disk mapping
            x_unit = u * math.sqrt(max(0.0, 1.0 - (v * v) / 2.0))
            y_unit = v * math.sqrt(max(0.0, 1.0 - (u * u) / 2.0))

            # Scale to oval dimensions
            x = x_unit * radius_x
            y = y_unit * radius_y

            # Normalized radial distance from center (0 to 1)
            r = math.sqrt(x_unit * x_unit + y_unit * y_unit)

            # Minimalist relief grooves (subtle concentric indentations)
            groove_1 = -0.002 * math.exp(-((r - 0.62) / 0.035) ** 2)
            groove_2 = -0.002 * math.exp(-((r - 0.82) / 0.035) ** 2)
            
            # Gentle overall crown/cushion toward center
            crown = 0.003 * (1.0 - r * r)

            # Smooth edge roll-off near perimeter
            edge_factor = 1.0
            if r > 0.9:
                edge_factor = math.cos((r - 0.9) / 0.1 * (math.pi / 2.0))

            z_top = (thickness + crown + groove_1 + groove_2) * edge_factor

            v_top = bm.verts.new((x, y, max(0.001, z_top)))
            v_bot = bm.verts.new((x, y, 0.0))

            row.append((v_top, v_bot))
        grid_verts.append(row)

    # Construct top and bottom faces
    for i in range(grid_res):
        for j in range(grid_res):
            v0_top, v0_bot = grid_verts[i][j]
            v1_top, v1_bot = grid_verts[i + 1][j]
            v2_top, v2_bot = grid_verts[i + 1][j + 1]
            v3_top, v3_bot = grid_verts[i][j + 1]

            # Top quad face
            bm.faces.new((v0_top, v1_top, v2_top, v3_top))
            # Bottom quad face (inverted winding for correct normals)
            bm.faces.new((v3_bot, v2_bot, v1_bot, v0_bot))

    # Construct side rim faces along the perimeter
    boundary_top = []
    boundary_bot = []

    # Collect boundary vertices along the grid edges
    for i in range(grid_res):
        boundary_top.append(grid_verts[i][0][0])
        boundary_bot.append(grid_verts[i][0][1])
    for j in range(grid_res):
        boundary_top.append(grid_verts[grid_res][j][0])
        boundary_bot.append(grid_verts[grid_res][j][1])
    for i in range(grid_res, 0, -1):
        boundary_top.append(grid_verts[i][grid_res][0])
        boundary_bot.append(grid_verts[i][grid_res][1])
    for j in range(grid_res, 0, -1):
        boundary_top.append(grid_verts[0][j][0])
        boundary_bot.append(grid_verts[0][j][1])

    num_b = len(boundary_top)
    for k in range(num_b):
        k_next = (k + 1) % num_b
        t1 = boundary_top[k]
        t2 = boundary_top[k_next]
        b1 = boundary_bot[k]
        b2 = boundary_bot[k_next]
        bm.faces.new((t1, b1, b2, t2))

    # Clean up and smooth
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    
    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    # Add outer binding trim / stitched edge fabric tape
    create_edge_binding(radius_x, radius_y, thickness)

    # Set object origin and active selection
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    # Add Subdivision Surface for pristine smooth minimalist curves
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.render_levels = 2
    subsurf.levels = 1

    # Add subtle bevel to keep crisp minimalist edges
    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.002
    bevel.segments = 2
    bevel.limit_method = 'ANGLE'

def create_edge_binding(radius_x, radius_y, thickness):
    """Creates a smooth fabric rim tape/piping around the perimeter of the rug."""
    curve_data = bpy.data.curves.new('EdgeBindingCurve', type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.fill_mode = 'FULL'
    curve_data.bevel_depth = 0.006  # Piping thickness
    curve_data.bevel_resolution = 4

    spline = curve_data.splines.new('BEZIER')
    spline.use_cyclic_u = True

    num_points = 32
    spline.bezier_points.add(num_points - 1)

    for i in range(num_points):
        theta = (2.0 * math.pi * i) / num_points
        x = math.cos(theta) * (radius_x + 0.002)
        y = math.sin(theta) * (radius_y + 0.002)
        z = thickness * 0.45

        pt = spline.bezier_points[i]
        pt.co = (x, y, z)

        # Tangent for smooth handle positioning
        dx = -math.sin(theta) * radius_x * (2.0 * math.pi / num_points) / 3.0
        dy = math.cos(theta) * radius_y * (2.0 * math.pi / num_points) / 3.0

        pt.handle_left = (x - dx, y - dy, z)
        pt.handle_right = (x + dx, y + dy, z)
        pt.handle_left_type = 'ALIGNED'
        pt.handle_right_type = 'ALIGNED'

    binding_obj = bpy.data.objects.new("RugEdgeBinding", curve_data)
    bpy.context.collection.objects.link(binding_obj)

    # Convert curve to mesh and smooth it
    bpy.context.view_layer.objects.active = binding_obj
    binding_obj.select_set(True)
    bpy.ops.object.convert(target='MESH')
    
    mesh = binding_obj.data
    for p in mesh.polygons:
        p.use_smooth = True

if __name__ == "__main__":
    create_minimalist_oval_rug()