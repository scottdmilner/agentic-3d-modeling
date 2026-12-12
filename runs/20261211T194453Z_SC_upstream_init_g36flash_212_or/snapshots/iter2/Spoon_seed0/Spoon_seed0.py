import math
import bmesh
import bpy


def clear_scene():
    """Clear existing scene meshes and materials."""
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)

    for block in list(bpy.data.meshes):
        bpy.data.meshes.remove(block)
    for block in list(bpy.data.materials):
        bpy.data.materials.remove(block)


def create_spoon_mesh():
    """Builds a quad mesh for a dining spoon with an oval bowl and smooth handle."""
    bm = bmesh.new()

    Ny_handle = 24
    Ny_bowl = 24
    Nx = 10  # Transverse resolution across width

    # Generate Y coordinates
    y_vals = []
    # Handle: y from -0.120 to 0.000
    for j in range(Ny_handle):
        y_vals.append(-0.120 + (j / (Ny_handle - 1)) * 0.120)
    # Bowl: y from 0.000 to 0.070 (exclude 0.000 duplicate)
    for j in range(1, Ny_bowl):
        y_vals.append((j / (Ny_bowl - 1)) * 0.070)

    grid = []
    for y in y_vals:
        if y < 0.0:
            # Handle region
            s = -y / 0.120  # 1.0 at handle tip, 0.0 at neck
            # Width widens at handle end
            w_base = 0.004 + 0.001 * s + 0.003 * (s**2)
            if s > 0.85:
                # Rounded handle end cap
                f = (s - 0.85) / 0.15
                w = w_base * math.sqrt(max(0.0, 1.0 - f**2))
            else:
                w = w_base

            # Handle vertical profile (ergonomic arch)
            z_center = 0.007 * (s**1.3)
            dish_depth = 0.0
        else:
            # Bowl region
            t = y / 0.070  # 0.0 at neck, 1.0 at bowl tip
            # Oval bowl contour with non-zero neck blend and smooth elliptical tip
            w_oval = 2.0 * 0.019 * math.sqrt(max(0.0, t * (1.0 - t)))
            w_neck = 0.004 * ((1.0 - t) ** 2)
            w_base = w_oval + w_neck

            if t > 0.85:
                f = (t - 0.85) / 0.15
                w = w_base * math.sqrt(max(0.0, 1.0 - f**2))
            else:
                w = w_base

            # Bowl vertical profile
            z_center = -0.006 * math.sin(math.pi * t) + 0.002 * (t**2)
            dish_depth = 0.011 * math.sin(math.pi * (t**0.75))

        row = []
        for i in range(Nx):
            u = -1.0 + 2.0 * i / (Nx - 1)  # -1 to +1 across width
            x = u * w

            if y < 0.0:
                # Slightly crowned top for handle
                z_trans = -0.0006 * (u**2)
            else:
                # Concave dish shape for spoon bowl head
                z_trans = -dish_depth * (1.0 - u**2)

            z = z_center + z_trans
            vert = bm.verts.new((x, y, z))
            row.append(vert)

        grid.append(row)

    # Construct quad grid faces
    for j in range(len(grid) - 1):
        for i in range(Nx - 1):
            v1 = grid[j][i]
            v2 = grid[j][i + 1]
            v3 = grid[j + 1][i + 1]
            v4 = grid[j + 1][i]
            bm.faces.new((v1, v2, v3, v4))

    # Weld tip and tail edge vertices for clean rounded caps
    bmesh.ops.remove_doubles(bm, verts=grid[0], dist=0.002)
    bmesh.ops.remove_doubles(bm, verts=grid[-1], dist=0.002)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("SpoonMesh")
    bm.to_mesh(mesh)
    bm.free()

    spoon_obj = bpy.data.objects.new("DiningSpoon", mesh)
    bpy.context.collection.objects.link(spoon_obj)
    bpy.context.view_layer.objects.active = spoon_obj
    spoon_obj.select_set(True)

    # Center origin
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    spoon_obj.location = (0, 0, 0)

    # Solidify for realistic metal thickness
    solid = spoon_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    solid.thickness = 0.0022
    solid.offset = -1.0
    solid.use_rim = True
    solid.use_even_offset = True

    # Subdivision surface for smooth profile
    subsurf = spoon_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.render_levels = 3
    subsurf.levels = 2

    # Smooth shading
    for poly in spoon_obj.data.polygons:
        poly.use_smooth = True

    return spoon_obj


def create_dark_blue_gray_material():
    """Creates a dark blue-gray satin finish material."""
    mat = bpy.data.materials.new(name="DarkBlueGraySpoonMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes

    for n in list(nodes):
        nodes.remove(n)

    output = nodes.new(type="ShaderNodeOutputMaterial")
    principled = nodes.new(type="ShaderNodeBsdfPrincipled")
    mat.node_tree.links.new(principled.outputs["BSDF"], output.inputs["Surface"])

    # Dark blue-gray base color
    principled.inputs["Base Color"].default_value = (0.03, 0.055, 0.085, 1.0)
    principled.inputs["Roughness"].default_value = 0.35
    principled.inputs["Metallic"].default_value = 0.15

    return mat


def main():
    clear_scene()
    spoon = create_spoon_mesh()
    mat = create_dark_blue_gray_material()
    spoon.data.materials.append(mat)


if __name__ == "__main__":
    main()