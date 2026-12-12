import math
import bmesh
import bpy


def clear_scene():
    """Clear default objects and data from the scene."""
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)

    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)


def get_spoon_coords(u_norm, v_frac):
    """Calculates top and bottom 3D positions for a parametric surface grid.

    u_norm: -1.0 (left rim) to +1.0 (right rim)
    v_frac: 0.0 (handle tail) to 1.0 (bowl tip)
    """
    # Span along spoon length
    y_raw = -0.1185 + v_frac * (0.0735 - (-0.1185))

    # --- 1. Base Centerline Elevation Z_base ---
    if y_raw <= 0:
        t = (y_raw + 0.120) / 0.120
        t = max(0.0, min(1.0, t))
        z_base = -0.0015 * (1.0 - t) + 0.0045 * math.sin(math.pi * t) - 0.001 * t
    else:
        t = y_raw / 0.075
        t = max(0.0, min(1.0, t))
        z_base = -0.001 * (1.0 - t) + 0.002 * (t**2)

    # --- 2. Half-Width W(y) ---
    if y_raw < -0.108:
        t = (y_raw - (-0.120)) / 0.012
        t = max(0.08, min(1.0, t))
        w = 0.0078 * math.sqrt(max(0.0, 2.0 * t - t**2))
    elif y_raw <= 0.005:
        t = (y_raw - (-0.108)) / 0.113
        t = max(0.0, min(1.0, t))
        w = 0.0078 * ((1.0 - t) ** 1.3) + 0.0033 * (1.0 - (1.0 - t) ** 1.3)
    else:
        y_start = 0.005
        y_end = 0.075
        t = (y_raw - y_start) / (y_end - y_start)
        t = max(0.0, min(0.98, t))

        oval = math.sin(math.pi * (t**0.85)) ** 0.68
        w_bowl = 0.0215 * oval

        if t < 0.15:
            tb = t / 0.15
            w = 0.0033 * (1.0 - tb) + w_bowl * tb
        else:
            w = w_bowl

    # --- 3. Bowl Dish Depth D_max(y) ---
    if 0.005 < y_raw < 0.073:
        t = (y_raw - 0.005) / (0.073 - 0.005)
        d_max = 0.0102 * (math.sin(math.pi * (t**0.88)) ** 1.35)
    else:
        d_max = 0.0

    # --- 4. Section Thickness T(y) ---
    if y_raw < -0.020:
        t = (y_raw + 0.120) / 0.100
        thick = 0.0025 + 0.0007 * math.sin(math.pi * max(0.0, min(1.0, t)))
    elif y_raw <= 0.005:
        thick = 0.0031
    else:
        t = (y_raw - 0.005) / 0.070
        thick = 0.00135 * (1.0 - 0.3 * t)

    # Compute X, Y
    x = u_norm * w
    y = y_raw + 0.0225

    # --- 5. Elevation Z offsets for top and bottom surfaces ---
    k = max(0.0, min(1.0, (y_raw - 0.000) / 0.010))
    p = max(0.0, 1.0 - u_norm**2)
    s = p**0.75

    # Handle section heights
    z_handle_top = (thick * 0.30) + (thick * 0.20) * (s**0.85)
    z_handle_bot = -(thick * 0.30) - (thick * 0.20) * (s**0.85)

    # Bowl section heights
    z_bowl_top = (thick * 0.25) + (thick * 0.25) * s - d_max * (s**1.8)
    z_bowl_bot = -(thick * 0.25) - (thick * 0.25) * s - d_max * (s**1.8)

    # Blended Z elevation offsets
    z_top_offset = (1.0 - k) * z_handle_top + k * z_bowl_top
    z_bot_offset = (1.0 - k) * z_handle_bot + k * z_bowl_bot

    z_top = z_base + z_top_offset
    z_bot = z_base + z_bot_offset

    return (x, y, z_top), (x, y, z_bot)


def generate_spoon_mesh():
    """Constructs the dining spoon using a 100% pure quad box-grid topology."""
    bm = bmesh.new()

    Nu = 14  # Transverse resolution (across spoon width)
    Nv = 64  # Longitudinal resolution (along spoon length)

    verts_top = []
    verts_bot = []

    # Create top and bottom vertex grids
    for j in range(Nv):
        v_frac = j / (Nv - 1)
        ring_top = []
        ring_bot = []
        for i in range(Nu):
            u_frac = i / (Nu - 1)
            u_norm = -1.0 + 2.0 * u_frac

            p_top, p_bot = get_spoon_coords(u_norm, v_frac)

            vt = bm.verts.new(p_top)
            vb = bm.verts.new(p_bot)

            ring_top.append(vt)
            ring_bot.append(vb)

        verts_top.append(ring_top)
        verts_bot.append(ring_bot)

    # 1. Top surface quad faces
    for j in range(Nv - 1):
        for i in range(Nu - 1):
            v1 = verts_top[j][i]
            v2 = verts_top[j][i + 1]
            v3 = verts_top[j + 1][i + 1]
            v4 = verts_top[j + 1][i]
            bm.faces.new((v1, v2, v3, v4))

    # 2. Bottom surface quad faces (reversed winding for outward normals)
    for j in range(Nv - 1):
        for i in range(Nu - 1):
            v1 = verts_bot[j][i]
            v2 = verts_bot[j + 1][i]
            v3 = verts_bot[j + 1][i + 1]
            v4 = verts_bot[j][i + 1]
            bm.faces.new((v1, v2, v3, v4))

    # 3. Left and right side perimeter wall quads
    for j in range(Nv - 1):
        # Left edge (i = 0)
        v1 = verts_top[j][0]
        v2 = verts_top[j + 1][0]
        v3 = verts_bot[j + 1][0]
        v4 = verts_bot[j][0]
        bm.faces.new((v1, v2, v3, v4))

        # Right edge (i = Nu - 1)
        v1 = verts_top[j + 1][Nu - 1]
        v2 = verts_top[j][Nu - 1]
        v3 = verts_bot[j][Nu - 1]
        v4 = verts_bot[j + 1][Nu - 1]
        bm.faces.new((v1, v2, v3, v4))

    # 4. Tail and tip perimeter end quads
    for i in range(Nu - 1):
        # Tail end (j = 0)
        v1 = verts_top[0][i + 1]
        v2 = verts_top[0][i]
        v3 = verts_bot[0][i]
        v4 = verts_bot[0][i + 1]
        bm.faces.new((v1, v2, v3, v4))

        # Tip end (j = Nv - 1)
        v1 = verts_top[Nv - 1][i]
        v2 = verts_top[Nv - 1][i + 1]
        v3 = verts_bot[Nv - 1][i + 1]
        v4 = verts_bot[Nv - 1][i]
        bm.faces.new((v1, v2, v3, v4))

    # Ensure smooth normals
    bm.normal_update()
    for face in bm.faces:
        face.smooth = True

    # Finalize mesh object
    mesh = bpy.data.meshes.new("DiningSpoonMesh")
    bm.to_mesh(mesh)
    bm.free()

    spoon_obj = bpy.data.objects.new("DiningSpoon", mesh)
    bpy.context.collection.objects.link(spoon_obj)
    bpy.context.view_layer.objects.active = spoon_obj
    spoon_obj.select_set(True)

    # Add Subdivision Surface Modifier for pristine smoothness
    subsurf = spoon_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.render_levels = 3
    subsurf.levels = 2

    for poly in spoon_obj.data.polygons:
        poly.use_smooth = True

    return spoon_obj


def create_dark_blue_gray_material():
    """Creates a dark blue-gray material with smooth satin sheen."""
    mat = bpy.data.materials.new(name="DarkBlueGraySpoonMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    principled = nodes.get("Principled BSDF")

    if principled:
        principled.inputs["Base Color"].default_value = (
            0.038,
            0.058,
            0.088,
            1.0,
        )
        principled.inputs["Roughness"].default_value = 0.22
        principled.inputs["Metallic"].default_value = 0.12

    return mat


def main():
    clear_scene()
    spoon_obj = generate_spoon_mesh()
    mat = create_dark_blue_gray_material()
    spoon_obj.data.materials.append(mat)


if __name__ == "__main__":
    main()
