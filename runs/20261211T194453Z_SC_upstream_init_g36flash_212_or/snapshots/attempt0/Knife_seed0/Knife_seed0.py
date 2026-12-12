import math
import bmesh
import bpy


def clear_scene():
    """Remove all existing objects from the scene."""
    if bpy.ops.object.select_all.poll():
        bpy.ops.object.select_all(action='SELECT')
        bpy.ops.object.delete()


def calc_ring_positions(x, y_top, y_bot, z_top, z_bot, blend):
    """
    Generate 16 vertices around a cross-section loop at position x.
    Interpolates smoothly between a rounded handle oval (blend=0)
    and a knife blade wedge shape (blend=1).
    """
    verts = []
    H = y_top - y_bot
    y_mid = (y_top + y_bot) / 2.0
    y_rad = H / 2.0
    z_rad = z_top / 2.0

    for i in range(16):
        # 1. Oval profile (Handle)
        angle = i * (2.0 * math.pi / 16.0)
        y_oval = y_mid + y_rad * math.cos(angle)
        z_oval = z_rad * math.sin(angle)

        # 2. Wedge profile (Blade)
        if i <= 8:
            t = i / 8.0
            y_wedge = y_top * (1.0 - t) + y_bot * t
            if t < 0.15:
                # Rounded spine top
                z_w = (z_top / 2.0) * math.sin((t / 0.15) * (math.pi / 2.0))
            elif t < 0.95:
                # Main blade face bevel
                t_bev = (t - 0.15) / 0.80
                z_w = (z_top / 2.0) * (1.0 - t_bev) + (z_bot / 2.0) * t_bev
            else:
                # Sharp cutting edge convergence to centerline
                t_edge = (t - 0.95) / 0.05
                z_w = (z_bot / 2.0) * (1.0 - t_edge)
            z_wedge = z_w
        else:
            t = (16 - i) / 8.0
            y_wedge = y_top * (1.0 - t) + y_bot * t
            if t < 0.15:
                z_w = (z_top / 2.0) * math.sin((t / 0.15) * (math.pi / 2.0))
            elif t < 0.95:
                t_bev = (t - 0.15) / 0.80
                z_w = (z_top / 2.0) * (1.0 - t_bev) + (z_bot / 2.0) * t_bev
            else:
                t_edge = (t - 0.95) / 0.05
                z_w = (z_bot / 2.0) * (1.0 - t_edge)
            z_wedge = -z_w

        # Blend between oval and wedge profiles
        y_final = (1.0 - blend) * y_oval + blend * y_wedge
        z_final = (1.0 - blend) * z_oval + blend * z_wedge

        verts.append((x, y_final, z_final))

    return verts


def create_monolithic_knife():
    clear_scene()

    mesh = bpy.data.meshes.new("KnifeMesh")
    obj = bpy.data.objects.new("Knife", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Station parameters along the length of the knife (X axis):
    # (x, y_top, y_bot, z_top, z_bot, blend_factor)
    stations = [
        # Handle end & grip swell
        (-0.140,  0.0060, -0.0140, 0.0120, 0.0120, 0.00),
        (-0.130,  0.0080, -0.0170, 0.0150, 0.0150, 0.00),
        (-0.110,  0.0095, -0.0190, 0.0170, 0.0170, 0.00),
        (-0.085,  0.0105, -0.0195, 0.0175, 0.0175, 0.00),
        (-0.060,  0.0110, -0.0180, 0.0160, 0.0160, 0.00),
        (-0.035,  0.0115, -0.0160, 0.0135, 0.0135, 0.02),
        
        # Smooth seamless transition into bolster and choil
        (-0.018,  0.0120, -0.0160, 0.0110, 0.0090, 0.15),
        (-0.008,  0.0125, -0.0210, 0.0075, 0.0030, 0.50),
        
        # Blade heel (wide base)
        ( 0.000,  0.0130, -0.0310, 0.0048, 0.0006, 1.00),
        ( 0.015,  0.0130, -0.0300, 0.0042, 0.0005, 1.00),
        ( 0.040,  0.0128, -0.0285, 0.0037, 0.0005, 1.00),
        ( 0.070,  0.0124, -0.0260, 0.0033, 0.0004, 1.00),
        ( 0.100,  0.0118, -0.0225, 0.0029, 0.0004, 1.00),
        
        # Belly curve tapering up to the pointed tip
        ( 0.130,  0.0108, -0.0175, 0.0024, 0.0004, 1.00),
        ( 0.155,  0.0092, -0.0115, 0.0019, 0.0003, 1.00),
        ( 0.175,  0.0075, -0.0045, 0.0015, 0.0003, 1.00),
        ( 0.190,  0.0058,  0.0005, 0.0011, 0.00025, 1.00),
        ( 0.200,  0.0042,  0.0022, 0.0007, 0.0002, 1.00),
        ( 0.206,  0.0032,  0.0028, 0.0004, 0.0002, 1.00),
    ]

    # Center the model along X
    x_offset = 0.033

    ring_verts = []
    for st in stations:
        x, y_top, y_bot, z_top, z_bot, blend = st
        pos_list = calc_ring_positions(x - x_offset, y_top, y_bot, z_top, z_bot, blend)
        current_ring = [bm.verts.new(pos) for pos in pos_list]
        ring_verts.append(current_ring)

    # End cap vertices
    v_back = bm.verts.new((-0.143 - x_offset, -0.004, 0.0))
    v_front = bm.verts.new((0.208 - x_offset, 0.003, 0.0))

    bm.verts.ensure_lookup_table()

    # Loft quad faces between adjacent cross-section rings
    for k in range(len(ring_verts) - 1):
        r1 = ring_verts[k]
        r2 = ring_verts[k + 1]
        for i in range(16):
            i_next = (i + 1) % 16
            bm.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])

    # Close back handle cap
    r_first = ring_verts[0]
    for i in range(16):
        i_next = (i + 1) % 16
        bm.faces.new([v_back, r_first[i_next], r_first[i]])

    # Close front blade tip cap
    r_last = ring_verts[-1]
    for i in range(16):
        i_next = (i + 1) % 16
        bm.faces.new([v_front, r_last[i], r_last[i_next]])

    # Recalculate normals to ensure uniform outward orientation
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    bm.to_mesh(mesh)
    bm.free()

    # Set smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Add Subdivision Surface modifier for smooth geometry
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.render_levels = 3
    subsurf.levels = 2

    # Create uniform deep navy blue-gray material across the entire piece
    mat = bpy.data.materials.new(name="DeepNavyBlueGray")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    principled = nodes.get("Principled BSDF")

    if principled:
        # Uniform deep navy blue-gray color profile
        principled.inputs["Base Color"].default_value = (0.035, 0.065, 0.115, 1.0)
        principled.inputs["Roughness"].default_value = 0.25
        principled.inputs["Metallic"].default_value = 0.60

    obj.data.materials.append(mat)

    # Select object and set active
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


if __name__ == "__main__":
    create_monolithic_knife()
