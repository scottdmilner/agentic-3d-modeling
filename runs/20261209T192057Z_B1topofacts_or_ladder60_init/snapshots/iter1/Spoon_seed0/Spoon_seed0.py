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


def get_spoon_point(u_linear, y_raw, layer):
    """Calculates 3D position (x, y, z) of a point on the spoon surface.

    u_linear ranges from -1.0 to +1.0 across width.
    y_raw ranges from -0.120 (handle tip) to +0.075 (bowl tip).
    layer: 0 for top surface, 1 for bottom surface.
    """
    u_linear = max(-1.0, min(1.0, u_linear))

    # --- 1. Base Centerline Elevation Z ---
    if y_raw <= 0:
        t = (y_raw + 0.120) / 0.120
        t = max(0.0, min(1.0, t))
        z_base = -0.0015 * (1.0 - t) + 0.0045 * math.sin(math.pi * t) - 0.001 * t
    else:
        t = y_raw / 0.075
        t = max(0.0, min(1.0, t))
        z_base = -0.001 * (1.0 - t) + 0.0025 * (t**2)

    # --- 2. Half-Width W(y) ---
    if y_raw < -0.108:
        t = (y_raw - (-0.120)) / 0.012
        t = max(0.0, min(1.0, t))
        w = 0.0078 * math.sqrt(max(0.08, 2.0 * t - t**2))
    elif y_raw <= 0.005:
        t = (y_raw - (-0.108)) / 0.113
        t = max(0.0, min(1.0, t))
        w = 0.0078 * ((1.0 - t) ** 1.3) + 0.0033 * (1.0 - (1.0 - t) ** 1.3)
    else:
        t = (y_raw - 0.005) / 0.070
        t = max(0.0, min(1.0, t))
        oval = math.sin(math.pi * (t**0.85)) ** 0.68
        w_bowl = 0.0215 * oval
        if t < 0.15:
            tb = t / 0.15
            w = 0.0033 * (1.0 - tb) + w_bowl * tb
        else:
            w = w_bowl

        if t > 0.88:
            tt = (t - 0.88) / 0.12
            w *= math.sqrt(max(0.08, 1.0 - tt**2))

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

    # --- Compute 3D Coordinates ---
    x = u_linear * w
    d_dish = d_max * ((1.0 - u_linear**2) ** 1.5)

    if layer == 0:
        # Top surface
        z_offset = (thick / 2.0) * (1.0 - 0.15 * u_linear**2) - d_dish
    else:
        # Bottom surface
        z_offset = -(thick / 2.0) * (1.0 - 0.15 * u_linear**2) - d_dish * 0.88

    z = z_base + z_offset
    y = y_raw + 0.0225

    return x, y, z


def generate_spoon_mesh():
    """Constructs a clean quad-grid solid mesh for the dining spoon."""
    bm = bmesh.new()

    Nx = 9  # Grid width resolution (8 quad columns)
    Ny = 65  # Grid length resolution (64 quad rows)

    top_verts = []
    bot_verts = []

    # 1. Create top and bottom vertex grids
    for j in range(Ny):
        v_frac = j / (Ny - 1)
        y_raw = -0.120 + v_frac * 0.195

        top_row = []
        bot_row = []

        for i in range(Nx):
            u_linear = (i / (Nx - 1)) * 2.0 - 1.0

            x_top, y_top, z_top = get_spoon_point(u_linear, y_raw, layer=0)
            v_top = bm.verts.new((x_top, y_top, z_top))
            top_row.append(v_top)

            x_bot, y_bot, z_bot = get_spoon_point(u_linear, y_raw, layer=1)
            v_bot = bm.verts.new((x_bot, y_bot, z_bot))
            bot_row.append(v_bot)

        top_verts.append(top_row)
        bot_verts.append(bot_row)

    # 2. Build top quad faces (facing +Z)
    for j in range(Ny - 1):
        for i in range(Nx - 1):
            v1 = top_verts[j][i]
            v2 = top_verts[j + 1][i]
            v3 = top_verts[j + 1][i + 1]
            v4 = top_verts[j][i + 1]
            bm.faces.new((v1, v2, v3, v4))

    # 3. Build bottom quad faces (facing -Z)
    for j in range(Ny - 1):
        for i in range(Nx - 1):
            v1 = bot_verts[j][i]
            v2 = bot_verts[j][i + 1]
            v3 = bot_verts[j + 1][i + 1]
            v4 = bot_verts[j + 1][i]
            bm.faces.new((v1, v2, v3, v4))

    # 4. Build side quad faces connecting top and bottom perimeters
    # Bottom end (j = 0)
    for i in range(Nx - 1):
        v1 = top_verts[0][i]
        v2 = top_verts[0][i + 1]
        v3 = bot_verts[0][i + 1]
        v4 = bot_verts[0][i]
        bm.faces.new((v1, v2, v3, v4))

    # Right side (i = Nx - 1)
    for j in range(Ny - 1):
        v1 = top_verts[j][Nx - 1]
        v2 = top_verts[j + 1][Nx - 1]
        v3 = bot_verts[j + 1][Nx - 1]
        v4 = bot_verts[j][Nx - 1]
        bm.faces.new((v1, v2, v3, v4))

    # Top end (j = Ny - 1)
    for i in range(Nx - 1, 0, -1):
        v1 = top_verts[Ny - 1][i]
        v2 = top_verts[Ny - 1][i - 1]
        v3 = bot_verts[Ny - 1][i - 1]
        v4 = bot_verts[Ny - 1][i]
        bm.faces.new((v1, v2, v3, v4))

    # Left side (i = 0)
    for j in range(Ny - 1, 0, -1):
        v1 = top_verts[j][0]
        v2 = top_verts[j - 1][0]
        v3 = bot_verts[j - 1][0]
        v4 = bot_verts[j][0]
        bm.faces.new((v1, v2, v3, v4))

    # Update normals and set smooth shading on bmesh faces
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

    # Add Subdivision Surface Modifier for smooth profile
    subsurf = spoon_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.render_levels = 3
    subsurf.levels = 2

    # Enable smooth shading on object polygons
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
