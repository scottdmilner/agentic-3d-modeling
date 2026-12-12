import math
import bmesh
import bpy


def clear_scene():
    """Clear default objects and materials from scene."""
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)

    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)


def create_spoon_mesh():
    """Builds a pristine quad-grid base mesh for the spoon profile."""
    bm = bmesh.new()

    Ny = 40  # Longitudinal resolution
    Nx = 8   # Transverse resolution across width

    # Generate top surface grid
    grid = []
    for j in range(Ny):
        v = j / (Ny - 1)
        # Total length: 20 cm (-12 cm handle tip to +8 cm bowl tip)
        y = -0.120 + v * 0.200

        # Calculate width W(y)
        if y < 0.0:
            # Handle region: y in [-0.120, 0.0]
            t = (y - (-0.120)) / 0.120
            # Handle broad end tapering smoothly to slender neck
            w = 0.0075 * (1.0 - 0.55 * t) + 0.0015 * math.sin(math.pi * t)
        else:
            # Bowl region: y in [0.0, 0.080]
            t = y / 0.080
            w_neck = 0.003375
            # Smooth flared oval head returning to zero at tip
            w_oval = 0.0210 * math.sin(math.pi * (t ** 0.65)) * math.sqrt(max(0.0, 1.0 - t ** 1.8))
            w = w_neck * (1.0 - t) + w_oval

        # Calculate Z elevation (base profile + cross-section dish depth)
        if y < 0.0:
            t = (y - (-0.120)) / 0.120
            # Ergonomic curve along handle
            z_center = 0.004 * math.sin(math.pi * t) - 0.001 * t
            dish_depth = 0.0
        else:
            t = y / 0.080
            # Rim elevation dipping then curving slightly up at tip
            z_center = -0.001 * (1.0 - t) + 0.004 * (t ** 2)
            # Bowl dish depth profile (deepest in middle)
            dish_depth = 0.0095 * math.sin(math.pi * (t ** 0.75))

        row = []
        for i in range(Nx):
            u = i / (Nx - 1)  # 0 to 1 across width
            x_norm = (u - 0.5) * 2.0  # -1 to 1

            x = x_norm * w

            # Transverse curvature
            if y < 0.0:
                # Flat handle top with subtle edge drop
                z_trans = -0.0006 * (x_norm ** 2)
            else:
                # Concave dish profile for spoon bowl
                z_trans = -dish_depth * (1.0 - x_norm ** 2)

            z = z_center + z_trans
            vert = bm.verts.new((x, y, z))
            row.append(vert)

        grid.append(row)

    # Build quads along the grid
    for j in range(Ny - 1):
        for i in range(Nx - 1):
            v1 = grid[j][i]
            v2 = grid[j][i + 1]
            v3 = grid[j + 1][i + 1]
            v4 = grid[j + 1][i]
            bm.faces.new((v1, v2, v3, v4))

    # Weld tip and tail edge vertices to ensure clean rounded caps
    bmesh.ops.remove_doubles(bm, verts=grid[0], dist=0.001)
    bmesh.ops.remove_doubles(bm, verts=grid[-1], dist=0.001)

    bm.normal_update()

    mesh = bpy.data.meshes.new("SpoonBaseMesh")
    bm.to_mesh(mesh)
    bm.free()

    spoon_obj = bpy.data.objects.new("DiningSpoon", mesh)
    bpy.context.collection.objects.link(spoon_obj)
    bpy.context.view_layer.objects.active = spoon_obj
    spoon_obj.select_set(True)

    # Center object origin along length
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    spoon_obj.location = (0, 0, 0)

    # Add Solidify Modifier to give uniform thickness
    solid = spoon_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    solid.thickness = 0.0022
    solid.offset = -1.0  # Extrude downward
    solid.use_rim = True
    solid.use_even_offset = True

    # Add Subdivision Surface Modifier for smooth continuous shape
    subsurf = spoon_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.render_levels = 3
    subsurf.levels = 2

    # Enable smooth shading
    for poly in spoon_obj.data.polygons:
        poly.use_smooth = True

    return spoon_obj


def create_dark_blue_gray_material():
    """Creates a dark blue-gray material with satin sheen, preventing over-reflection."""
    mat = bpy.data.materials.new(name="DarkBlueGraySpoonMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    principled = nodes.get("Principled BSDF")

    if principled:
        # Elegant dark blue-gray (sRGB ~ #2B3A4A converted to Linear RGB)
        principled.inputs["Base Color"].default_value = (
            0.025,
            0.045,
            0.075,
            1.0,
        )
        principled.inputs["Roughness"].default_value = 0.40
        principled.inputs["Metallic"].default_value = 0.05
        if "Specular IOR Level" in principled.inputs:
            principled.inputs["Specular IOR Level"].default_value = 0.35

    return mat


def main():
    clear_scene()
    spoon = create_spoon_mesh()
    mat = create_dark_blue_gray_material()
    spoon.data.materials.append(mat)


if __name__ == "__main__":
    main()