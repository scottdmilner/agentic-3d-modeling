import math
import bmesh
import bpy


def clear_scene():
    """Remove all existing objects from the scene."""
    if bpy.ops.object.select_all.poll():
        bpy.ops.object.select_all(action='SELECT')
        bpy.ops.object.delete()


def calc_ring_positions(x, y_top, y_bot, z_top, z_bot, blend, num_verts=24):
    """
    Generate num_verts vertices around a cross-section loop at position x.
    Interpolates smoothly between a rounded handle oval (blend=0)
    and a knife blade wedge shape (blend=1) with a sharp V-tapered cutting edge.
    """
    verts = []
    half_n = num_verts // 2
    H = y_top - y_bot
    y_mid = (y_top + y_bot) / 2.0
    y_rad = H / 2.0
    z_rad = z_top / 2.0

    for i in range(num_verts):
        if i <= half_n:
            idx = i
            side = 1.0
        else:
            idx = num_verts - i
            side = -1.0

        t = min(1.0, max(0.0, idx / float(half_n)))  # t in [0.0, 1.0]

        # 1. Oval profile (Handle)
        angle = t * math.pi
        y_oval = y_mid + y_rad * math.cos(angle)
        z_oval = z_rad * math.sin(angle) * side

        # 2. Wedge profile (Blade)
        y_wedge = y_top * (1.0 - t) + y_bot * t

        z_max = z_top / 2.0
        z_min_edge = z_bot / 2.0

        # Cross-section zoning: Spine cap -> Primary face bevel -> Sharp V cutting edge
        if t < 0.10:
            t_spine = max(0.0, min(1.0, t / 0.10))
            z_w = z_max * math.sin(t_spine * (math.pi / 2.0))
        elif t < 0.85:
            t_bev = max(0.0, min(1.0, (t - 0.10) / 0.75))
            z_bev_start = z_max
            z_bev_end = max(z_min_edge * 2.5, 0.0008)
            z_w = z_bev_start * (1.0 - t_bev) + z_bev_end * t_bev
        else:
            t_edge = max(0.0, min(1.0, (t - 0.85) / 0.15))
            z_edge_start = max(z_min_edge * 2.5, 0.0008)
            z_w = z_edge_start * (max(0.0, 1.0 - t_edge) ** 1.3)

        z_wedge = z_w * side

        # Blend between oval and wedge profiles
        blend_clamped = max(0.0, min(1.0, blend))
        y_final = (1.0 - blend_clamped) * y_oval + blend_clamped * y_wedge
        z_final = (1.0 - blend_clamped) * z_oval + blend_clamped * z_wedge

        verts.append((float(x), float(y_final), float(z_final)))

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
        # Handle butt & grip swell
        (-0.160,  0.0080, -0.0160, 0.0140, 0.0140, 0.00),
        (-0.140,  0.0100, -0.0190, 0.0180, 0.0180, 0.00),
        (-0.110,  0.0110, -0.0210, 0.0190, 0.0190, 0.00),
        (-0.075,  0.0120, -0.0200, 0.0170, 0.0170, 0.00),
        (-0.045,  0.0120, -0.0180, 0.0150, 0.0150, 0.02),
        
        # Bolster and choil transition into broad blade heel
        (-0.022,  0.0130, -0.0190, 0.0120, 0.0100, 0.15),
        (-0.008,  0.0140, -0.0320, 0.0080, 0.0040, 0.50),
        
        # Wide blade heel (base)
        ( 0.000,  0.0150, -0.0650, 0.0045, 0.0004, 1.00),
        ( 0.020,  0.0150, -0.0660, 0.0042, 0.0004, 1.00),
        ( 0.050,  0.0150, -0.0650, 0.0038, 0.0004, 1.00),
        ( 0.085,  0.0145, -0.0610, 0.0034, 0.0003, 1.00),
        
        # Curved belly sweeping up to the tip
        ( 0.120,  0.0140, -0.0530, 0.0030, 0.0003, 1.00),
        ( 0.150,  0.0130, -0.0410, 0.0025, 0.0003, 1.00),
        ( 0.175,  0.0110, -0.0270, 0.0020, 0.0002, 1.00),
        ( 0.195,  0.0080, -0.0120, 0.0015, 0.0002, 1.00),
        ( 0.210,  0.0050, -0.0020, 0.0010, 0.0001, 1.00),
        ( 0.218,  0.0030,  0.0015, 0.0005, 0.0001, 1.00),
    ]

    NUM_VERTS_PER_RING = 24
    BOTTOM_EDGE_IDX = NUM_VERTS_PER_RING // 2

    # Center the model along X axis
    x_offset = 0.029

    ring_verts = []
    for st in stations:
        x, y_top, y_bot, z_top, z_bot, blend = st
        pos_list = calc_ring_positions(x - x_offset, y_top, y_bot, z_top, z_bot, blend, num_verts=NUM_VERTS_PER_RING)
        current_ring = [bm.verts.new(pos) for pos in pos_list]
        ring_verts.append(current_ring)

    # End cap center vertices
    v_back = bm.verts.new((float(-0.163 - x_offset), -0.004, 0.0))
    v_front = bm.verts.new((float(0.220 - x_offset), 0.0025, 0.0))

    bm.verts.ensure_lookup_table()

    # Loft quad faces between adjacent cross-section rings
    for k in range(len(ring_verts) - 1):
        r1 = ring_verts[k]
        r2 = ring_verts[k + 1]
        for i in range(NUM_VERTS_PER_RING):
            i_next = (i + 1) % NUM_VERTS_PER_RING
            bm.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])

    # Close back handle cap
    r_first = ring_verts[0]
    for i in range(NUM_VERTS_PER_RING):
        i_next = (i + 1) % NUM_VERTS_PER_RING
        bm.faces.new([v_back, r_first[i_next], r_first[i]])

    # Close front blade tip cap
    r_last = ring_verts[-1]
    for i in range(NUM_VERTS_PER_RING):
        i_next = (i + 1) % NUM_VERTS_PER_RING
        bm.faces.new([v_front, r_last[i], r_last[i_next]])

    # Apply crease to bottom cutting edge line to keep a sharp V-edge under subdivision
    bm.edges.ensure_lookup_table()
    try:
        crease_layer = bm.edges.layers.crease.verify()
        for k in range(len(ring_verts) - 1):
            if stations[k][5] > 0.3 or stations[k + 1][5] > 0.3:
                v1 = ring_verts[k][BOTTOM_EDGE_IDX]
                v2 = ring_verts[k + 1][BOTTOM_EDGE_IDX]
                edge = bm.edges.get([v1, v2])
                if edge:
                    edge[crease_layer] = 0.85
    except Exception:
        pass

    # Recalculate normals to ensure uniform outward orientation
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    bm.to_mesh(mesh)
    bm.free()

    # Set smooth shading across polygons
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
        principled.inputs["Base Color"].default_value = (0.035, 0.065, 0.115, 1.0)
        principled.inputs["Roughness"].default_value = 0.25
        principled.inputs["Metallic"].default_value = 0.60

    obj.data.materials.append(mat)

    # Select object and set active
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


if __name__ == "__main__":
    create_monolithic_knife()