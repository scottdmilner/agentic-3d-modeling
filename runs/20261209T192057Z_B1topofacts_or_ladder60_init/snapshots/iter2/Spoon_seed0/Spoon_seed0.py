import math
import bmesh
import bpy
import mathutils


def clear_scene():
    """Clear default objects and data from the scene."""
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)

    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)


def get_spoon_tube_point(phi, y_raw):
    """Calculates 3D position (x, y, z) of a point on the spoon surface tube.

    phi: angle from 0 to 2*pi around the cross section.
      phi = 0: top centerline (+Z)
      phi = pi/2: right edge (+X)
      phi = pi: bottom centerline (-Z)
      phi = 3*pi/2: left edge (-X)
    y_raw: ranges from -0.120 (handle tip) to +0.075 (bowl tip).
    """
    u = math.sin(phi)
    v = math.cos(phi)

    # 1. Base Centerline Elevation Z
    if y_raw <= 0:
        t = max(0.0, min(1.0, (y_raw + 0.120) / 0.120))
        z_base = -0.0015 * (1.0 - t) + 0.0045 * math.sin(math.pi * t) - 0.001 * t
    else:
        t = max(0.0, min(1.0, y_raw / 0.075))
        z_base = -0.001 * (1.0 - t) + 0.0025 * (t**2)

    # 2. Half-Width W(y)
    if y_raw < -0.108:
        t = max(0.0, min(1.0, (y_raw - (-0.120)) / 0.012))
        w = 0.0078 * math.sqrt(max(0.01, 2.0 * t - t**2))
    elif y_raw <= 0.005:
        t = max(0.0, min(1.0, (y_raw - (-0.108)) / 0.113))
        w = 0.0078 * ((1.0 - t) ** 1.3) + 0.0033 * (1.0 - (1.0 - t) ** 1.3)
    else:
        t = max(0.0, min(1.0, (y_raw - 0.005) / 0.070))
        oval = math.sin(math.pi * (t**0.85)) ** 0.68
        w_bowl = 0.0215 * oval
        if t < 0.15:
            tb = t / 0.15
            w = 0.0033 * (1.0 - tb) + w_bowl * tb
        else:
            w = w_bowl

        if t > 0.88:
            tt = (t - 0.88) / 0.12
            w *= math.sqrt(max(0.01, 1.0 - tt**2))

    # 3. Bowl Dish Depth D_max(y)
    if 0.005 < y_raw < 0.073:
        t = (y_raw - 0.005) / (0.073 - 0.005)
        d_max = 0.0102 * (math.sin(math.pi * (t**0.88)) ** 1.35)
    else:
        d_max = 0.0

    # 4. Section Thickness T(y)
    if y_raw < -0.020:
        t = max(0.0, min(1.0, (y_raw + 0.120) / 0.100))
        thick = 0.0025 + 0.0007 * math.sin(math.pi * t)
    elif y_raw <= 0.005:
        thick = 0.0031
    else:
        t = (y_raw - 0.005) / 0.070
        thick = 0.00135 * (1.0 - 0.3 * t)

    # 5. Compute 3D Coordinates
    x = u * w
    u_sq_clamp = max(0.0, min(1.0, 1.0 - u**2))

    if v >= 0:
        # Top half
        d_dish = d_max * (u_sq_clamp**1.5) * v
        z_offset = (thick / 2.0) * v * (1.0 - 0.15 * u**2) - d_dish
    else:
        # Bottom half
        v_bot = -v
        d_dish = d_max * 0.88 * (u_sq_clamp**1.5) * v_bot
        z_offset = -(thick / 2.0) * v_bot * (1.0 - 0.15 * u**2) - d_dish

    z = z_base + z_offset
    y = y_raw + 0.0225

    return x, y, z


def build_quad_cap(bm, boundary_verts, reverse_normal):
    """Caps a 16-vertex boundary loop with a clean 4x4 quad grid.

    boundary_verts: list of 16 bmesh vertices ordered around perimeter.
    """
    grid = [[None for _ in range(5)] for _ in range(5)]

    # Map perimeter vertices along grid boundary
    for c in range(5):
        grid[0][c] = boundary_verts[c]
    for r in range(1, 5):
        grid[r][4] = boundary_verts[4 + r]
    for c in range(3, -1, -1):
        grid[4][c] = boundary_verts[12 - c]
    for r in range(3, 0, -1):
        grid[r][0] = boundary_verts[16 - r]

    def get_co(v):
        return mathutils.Vector(v.co)

    b0 = get_co(boundary_verts[0])
    b4 = get_co(boundary_verts[4])
    b8 = get_co(boundary_verts[8])
    b12 = get_co(boundary_verts[12])

    # Fill interior 3x3 vertices using Transfinite Interpolation (Coons patch)
    for r in range(1, 4):
        v_param = r / 4.0
        p_left = get_co(grid[r][0])
        p_right = get_co(grid[r][4])

        for c in range(1, 4):
            u_param = c / 4.0
            p_bot = get_co(grid[0][c])
            p_top = get_co(grid[4][c])

            co = (
                (1.0 - v_param) * p_bot
                + v_param * p_top
                + (1.0 - u_param) * p_left
                + u_param * p_right
                - (
                    (1.0 - u_param) * (1.0 - v_param) * b0
                    + u_param * (1.0 - v_param) * b4
                    + u_param * v_param * b8
                    + (1.0 - u_param) * v_param * b12
                )
            )

            grid[r][c] = bm.verts.new(co)

    # Create 16 quad faces for cap
    for r in range(4):
        for c in range(4):
            v1 = grid[r][c]
            v2 = grid[r][c + 1]
            v3 = grid[r + 1][c + 1]
            v4 = grid[r + 1][c]

            if reverse_normal:
                bm.faces.new((v1, v2, v3, v4))
            else:
                bm.faces.new((v1, v4, v3, v2))


def generate_spoon_mesh():
    """Constructs a clean, continuous quad-tube solid mesh for the dining spoon."""
    bm = bmesh.new()

    N_theta = 16  # Circumferential resolution (16 quads around perimeter)
    Ny = 65  # Length resolution (64 quad rows along length)

    ring_verts = []

    # 1. Create cross-section tube rings along length
    for j in range(Ny):
        v_frac = j / (Ny - 1)
        y_raw = -0.120 + v_frac * 0.195

        ring = []
        for k in range(N_theta):
            phi = (k / N_theta) * 2.0 * math.pi
            x, y, z = get_spoon_tube_point(phi, y_raw)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        ring_verts.append(ring)

    # 2. Build quad faces along tube body
    for j in range(Ny - 1):
        for k in range(N_theta):
            k_next = (k + 1) % N_theta
            v1 = ring_verts[j][k]
            v2 = ring_verts[j][k_next]
            v3 = ring_verts[j + 1][k_next]
            v4 = ring_verts[j + 1][k]
            bm.faces.new((v1, v2, v3, v4))

    # 3. Cap bottom end (handle tip, j=0) with quad grid cap
    build_quad_cap(bm, ring_verts[0], reverse_normal=True)

    # 4. Cap top end (bowl tip, j=Ny-1) with quad grid cap
    build_quad_cap(bm, ring_verts[Ny - 1], reverse_normal=False)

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
