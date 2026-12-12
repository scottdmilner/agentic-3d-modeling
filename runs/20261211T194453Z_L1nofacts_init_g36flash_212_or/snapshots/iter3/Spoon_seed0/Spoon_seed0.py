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
    u_theta is the angle around the cross-section ring [0, 2*pi].
    """
    # --- 1. Base Centerline Elevation Z (Flattened handle tip resting profile) ---
    if y_raw <= 0:
        t = (y_raw + 0.120) / 0.120
        t = max(0.0, min(1.0, t))
        # Gentle, subtle arch in handle body, keeping tip flat and level
        z_base = 0.0015 * math.sin(math.pi * t)
    else:
        t = y_raw / 0.075
        t = max(0.0, min(1.0, t))
        z_base = 0.0005 * t

    # --- 2. Half-Width W(y) ---
    if y_raw < -0.108:
        # Rounded handle tail tip
        t = (y_raw - (-0.120)) / 0.012
        t = max(0.0001, min(1.0, t))
        w = 0.0075 * math.sqrt(max(0.0, 2.0 * t - t**2))
    elif y_raw <= 0.005:
        # Handle body tapering down smoothly to neck
        t = (y_raw - (-0.108)) / 0.113
        t = max(0.0, min(1.0, t))
        w = 0.0075 * (1.0 - 0.6 * t)
    else:
        # Bowl region: oval flare
        y_start = 0.005
        y_end = 0.075
        t = (y_raw - y_start) / (y_end - y_start)
        t = max(0.0, min(1.0, t))

        oval = math.sin(math.pi * (t**0.75)) ** 0.60
        w_bowl = 0.022 * oval

        if t < 0.12:
            tb = t / 0.12
            w = (0.0075 * 0.4) * (1.0 - tb) + w_bowl * tb
        else:
            w = w_bowl

    # --- 3. Bowl Dish Depth D_max(y) ---
    if 0.005 < y_raw < 0.075:
        t = (y_raw - 0.005) / (0.075 - 0.005)
        # Deepest concave dish region near center of bowl
        d_max = 0.0095 * (math.sin(math.pi * (t**0.80)) ** 1.3)
    else:
        d_max = 0.0

    # --- 4. Section Thickness T(y) ---
    if y_raw < -0.020:
        t = (y_raw + 0.120) / 0.100
        thick = 0.0022 + 0.0005 * math.sin(math.pi * max(0.0, min(1.0, t)))
    elif y_raw <= 0.005:
        thick = 0.0025  # Sturdier neck
    else:
        t = (y_raw - 0.005) / 0.070
        thick = 0.0015 * (1.0 - 0.3 * t)  # Smooth shell tapering to front rim

    # --- Compute 3D Position for angle u_theta ---
    cos_t = math.cos(u_theta)
    sin_t = math.sin(u_theta)

    x = w * cos_t

    # Handle cross section (flattened tube profile)
    if sin_t >= 0:
        z_handle = (thick / 2.0) * (sin_t**0.85)
    else:
        z_handle = -(thick / 2.0) * ((-sin_t) ** 0.85)

    # Bowl cross section: top surface dips down to form concave cavity; bottom surface forms convex outer shell
    if sin_t >= 0:
        z_bowl = (thick / 2.0) * (sin_t**0.85) - d_max * (sin_t**1.5)
    else:
        z_bowl = -(thick / 2.0) * ((-sin_t) ** 0.85) - d_max * ((-sin_t) ** 1.5)

    # Transition blend factor between handle and bowl
    k = max(0.0, min(1.0, (y_raw - 0.000) / 0.012))

    z_offset = (1.0 - k) * z_handle + k * z_bowl
    z = z_base + z_offset

    # Shift Y so spoon is centered at Origin (0,0,0)
    y = y_raw + 0.0225

    return x, y, z


def generate_spoon_mesh():
    """Constructs the high-fidelity spoon bmesh grid and converts to Blender object."""
    bm = bmesh.new()

    Ny = 80  # Longitudinal resolution
    Ntheta = 32  # Radial cross-section resolution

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

    # Build quad faces along longitudinal surface tube
    for j in range(Ny - 1):
        for i in range(Ntheta):
            i_next = (i + 1) % Ntheta
            v1 = grid_verts[j][i]
            v2 = grid_verts[j][i_next]
            v3 = grid_verts[j + 1][i_next]
            v4 = grid_verts[j + 1][i]
            bm.faces.new((v1, v2, v3, v4))

    # Weld zero-width end rings at tips into solid single pole vertices
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0002)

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

    # Add Subdivision Surface Modifier for smooth curve rendering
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
