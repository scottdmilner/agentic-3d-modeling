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


def get_spoon_point(u_theta, y_raw):
    """Calculates 3D position (x, y, z) of a point on the spoon surface.

    y_raw ranges from -0.120 (handle tip) to +0.075 (bowl tip).
    u_theta is the angle around the tubular cross-section [0, 2*pi].
    """
    # --- 1. Base Centerline Elevation Z (Ergonomic Arch & Profile) ---
    if y_raw <= 0:
        t = (y_raw + 0.120) / 0.120
        t = max(0.0, min(1.0, t))
        # Subtle ergonomic S-curve arch in handle
        z_base = -0.0015 * (1.0 - t) + 0.0045 * math.sin(math.pi * t) - 0.001 * t
    else:
        t = y_raw / 0.075
        t = max(0.0, min(1.0, t))
        # Bowl rim elevation dipping slightly then turning up at tip
        z_base = -0.001 * (1.0 - t) + 0.002 * (t**2)

    # --- 2. Half-Width W(y) ---
    if y_raw < -0.108:
        # Rounded handle tail tip
        t = (y_raw - (-0.120)) / 0.012
        t = max(0.0001, min(1.0, t))
        w = 0.0078 * math.sqrt(max(0.0, 2.0 * t - t**2))
    elif y_raw <= 0.005:
        # Handle body tapering down to slender neck
        t = (y_raw - (-0.108)) / 0.113
        t = max(0.0, min(1.0, t))
        # Smooth polynomial taper from tail width to neck width
        w = 0.0078 * ((1.0 - t) ** 1.3) + 0.0033 * (1.0 - (1.0 - t) ** 1.3)
    else:
        # Bowl region: oval flare
        y_start = 0.005
        y_end = 0.075
        t = (y_raw - y_start) / (y_end - y_start)
        t = max(0.0, min(1.0, t))

        # Flared oval spoon head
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
        # Deepest region near center of bowl
        d_max = 0.0102 * (math.sin(math.pi * (t**0.88)) ** 1.35)
    else:
        d_max = 0.0

    # --- 4. Section Thickness T(y) ---
    if y_raw < -0.020:
        t = (y_raw + 0.120) / 0.100
        thick = 0.0025 + 0.0007 * math.sin(math.pi * max(0.0, min(1.0, t)))
    elif y_raw <= 0.005:
        thick = 0.0031  # Sturdier neck
    else:
        t = (y_raw - 0.005) / 0.070
        thick = 0.00135 * (1.0 - 0.3 * t)  # Thin rim tapering towards front tip

    # --- Compute 3D Position for angle u_theta ---
    cos_t = math.cos(u_theta)
    sin_t = math.sin(u_theta)

    x = w * cos_t

    # Transition blend factor between handle cross-section and bowl cross-section
    k = max(0.0, min(1.0, (y_raw - 0.000) / 0.010))

    # Handle cross section (slightly flattened top/bottom for comfort)
    if sin_t >= 0:
        z_handle = (thick / 2.0) * (sin_t**0.85)
    else:
        z_handle = -(thick / 2.0) * ((-sin_t) ** 0.85)

    # Bowl cross section (dish concave depression)
    z_bowl = (thick / 2.0) * sin_t - d_max * (sin_t**2)

    # Blended elevation
    z_offset = (1.0 - k) * z_handle + k * z_bowl
    z = z_base + z_offset

    # Shift Y so spoon is centered at Origin (0,0,0)
    y = y_raw + 0.0225

    return x, y, z


def generate_spoon_mesh():
    """Constructs the high-fidelity spoon bmesh grid and converts to Blender object."""
    bm = bmesh.new()

    Ny = 72  # Longitudinal sections
    Ntheta = 24  # Radial resolution around cross section

    grid_verts = []

    # Generate vertex grid
    for j in range(Ny):
        v_frac = j / (Ny - 1)
        y_raw = -0.120 + v_frac * 0.195  # Total span: 19.5 cm

        ring = []
        for i in range(Ntheta):
            u_theta = (2.0 * math.pi * i) / Ntheta
            x, y, z = get_spoon_point(u_theta, y_raw)
            vert = bm.verts.new((x, y, z))
            ring.append(vert)

        grid_verts.append(ring)

    # Build quad faces along longitudinal tube
    for j in range(Ny - 1):
        for i in range(Ntheta):
            i_next = (i + 1) % Ntheta
            v1 = grid_verts[j][i]
            v2 = grid_verts[j][i_next]
            v3 = grid_verts[j + 1][i_next]
            v4 = grid_verts[j + 1][i]
            bm.faces.new((v1, v2, v3, v4))

    # Weld zero-width end rings into solid pole vertices at tips
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0003)

    # Set smooth normals on all faces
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

    # Enable smooth shading on object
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
        # Dark blue-gray hex #28323E equivalent in linear RGB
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
