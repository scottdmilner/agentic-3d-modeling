import math
import bmesh
import bpy


def clear_scene():
    """Remove all existing objects from the scene."""
    if bpy.ops.object.select_all.poll():
        bpy.ops.object.select_all(action='SELECT')
        bpy.ops.object.delete()


def calc_ring_verts(x, y_top, y_bot, z_half, blend, num_pts=20):
    """
    Generate vertices around a cross-section loop at position x.
    Interpolates between an oval handle cross-section (blend=0)
    and a knife blade wedge shape (blend=1).
    """
    verts = []
    y_mid = (y_top + y_bot) / 2.0
    y_rad = (y_top - y_bot) / 2.0

    half = num_pts // 2

    for i in range(num_pts):
        angle = i * (2.0 * math.pi / num_pts)

        # 1. Oval profile (Handle)
        y_oval = y_mid + y_rad * math.cos(angle)
        z_oval = z_half * math.sin(angle)

        # 2. Wedge profile (Blade)
        if i <= half:
            t = i / float(half)  # 0 (top) to 1 (bottom)
            side_sign = 1.0
        else:
            t = (num_pts - i) / float(half)
            side_sign = -1.0

        y_wedge = y_top * (1.0 - t) + y_bot * t

        # Thickness distribution down the blade height
        if t < 0.10:
            # Curved spine top
            z_factor = math.sin((t / 0.10) * (math.pi / 2.0))
        elif t < 0.85:
            # Main blade taper
            t_rel = (t - 0.10) / 0.75
            z_factor = 1.0 - 0.65 * t_rel
        else:
            # Cutting edge bevel
            t_rel = (t - 0.85) / 0.15
            z_factor = 0.35 * (1.0 - t_rel) + 0.02 * t_rel

        z_wedge = side_sign * z_half * z_factor

        # Blend handle and blade profiles
        y_f = (1.0 - blend) * y_oval + blend * y_wedge
        z_f = (1.0 - blend) * z_oval + blend * z_wedge

        verts.append((x, y_f, z_f))

    return verts


def create_monolithic_knife():
    clear_scene()

    mesh = bpy.data.meshes.new("KnifeMesh")
    obj = bpy.data.objects.new("Knife", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Station parameters along the knife length (X axis):
    # (x, y_top, y_bot, z_half_thickness, blend_factor)
    stations = [
        # Handle butt and grip swell
        (-0.140,  0.0070, -0.0130, 0.0075, 0.00),
        (-0.125,  0.0090, -0.0150, 0.0090, 0.00),
        (-0.100,  0.0100, -0.0170, 0.0100, 0.00),
        (-0.075,  0.0105, -0.0170, 0.0098, 0.00),
        (-0.050,  0.0100, -0.0150, 0.0088, 0.00),
        (-0.030,  0.0095, -0.0140, 0.0072, 0.05),

        # Seamless transition / bolster
        (-0.015,  0.0095, -0.0160, 0.0050, 0.25),
        (-0.005,  0.0100, -0.0260, 0.0032, 0.65),

        # Blade heel — wide flat base
        ( 0.000,  0.0105, -0.0400, 0.0018, 1.00),
        ( 0.015,  0.0105, -0.0400, 0.0017, 1.00),
        ( 0.040,  0.0105, -0.0390, 0.0016, 1.00),
        ( 0.070,  0.0100, -0.0370, 0.0015, 1.00),
        ( 0.100,  0.0095, -0.0330, 0.0014, 1.00),

        # Belly curve tapering up to the pointed tip
        ( 0.130,  0.0088, -0.0270, 0.0013, 1.00),
        ( 0.155,  0.0078, -0.0180, 0.0011, 1.00),
        ( 0.175,  0.0065, -0.0090, 0.0009, 1.00),
        ( 0.190,  0.0052, -0.0020, 0.0007, 1.00),
        ( 0.202,  0.0040,  0.0015, 0.0005, 1.00),
        ( 0.210,  0.0030,  0.0022, 0.0003, 1.00),
        ( 0.216,  0.0022,  0.0020, 0.0002, 1.00),
    ]

    # Center knife along length
    x_center = sum(st[0] for st in stations) / len(stations)

    num_pts = 20
    ring_verts = []
    for st in stations:
        x, y_top, y_bot, z_half, blend = st
        pos_list = calc_ring_verts(x - x_center, y_top, y_bot, z_half, blend, num_pts)
        ring = [bm.verts.new(p) for p in pos_list]
        ring_verts.append(ring)

    # Tip and butt cap center points
    v_back = bm.verts.new((-0.143 - x_center, -0.003, 0.0))
    v_front = bm.verts.new((0.218 - x_center, 0.0021, 0.0))

    bm.verts.ensure_lookup_table()

    # Loft quad faces along cross-sections
    for k in range(len(ring_verts) - 1):
        r1 = ring_verts[k]
        r2 = ring_verts[k + 1]
        for i in range(num_pts):
            i_next = (i + 1) % num_pts
            bm.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])

    # Close back handle end cap
    r_first = ring_verts[0]
    for i in range(num_pts):
        i_next = (i + 1) % num_pts
        bm.faces.new([v_back, r_first[i_next], r_first[i]])

    # Close front blade tip end cap
    r_last = ring_verts[-1]
    for i in range(num_pts):
        i_next = (i + 1) % num_pts
        bm.faces.new([v_front, r_last[i], r_last[i_next]])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    # Set smooth shading across polygons
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Uniform deep navy blue-gray material
    mat = bpy.data.materials.new(name="DeepNavyBlueGray")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    principled = nodes.get("Principled BSDF")

    if principled:
        # Deep navy blue-gray color tuned to stay dark and rich under lighting
        principled.inputs["Base Color"].default_value = (0.015, 0.032, 0.068, 1.0)
        principled.inputs["Roughness"].default_value = 0.38
        principled.inputs["Metallic"].default_value = 0.08

    obj.data.materials.append(mat)

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


if __name__ == "__main__":
    create_monolithic_knife()