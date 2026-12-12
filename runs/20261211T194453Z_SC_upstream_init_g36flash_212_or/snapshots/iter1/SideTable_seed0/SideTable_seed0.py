import math
import bmesh
import bpy

# Clear existing objects, meshes, and materials from scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)


def create_compact_side_table():
    # Dimensions (meters) centered at Z = 0 (Z ranges from -0.24 to +0.24)
    table_height = 0.48
    z_top = table_height / 2.0  # +0.24
    top_thickness = 0.022
    z_bot = z_top - top_thickness  # +0.218

    top_width = 0.44
    top_depth = 0.44
    corner_radius = 0.045

    leg_x_offset = 0.13
    leg_radius = 0.011
    base_radius = 0.085
    z_base_bottom = -table_height / 2.0  # -0.24
    flare_height = 0.042

    bm = bmesh.new()

    # 1. SQUARE TABLETOP WITH ROUNDED CORNERS
    cx = top_width / 2.0 - corner_radius
    cy = top_depth / 2.0 - corner_radius

    corner_centers = [
        (cx, cy, 0.0, math.pi / 2.0),
        (-cx, cy, math.pi / 2.0, math.pi),
        (-cx, -cy, math.pi, 3.0 * math.pi / 2.0),
        (cx, -cy, 3.0 * math.pi / 2.0, 2.0 * math.pi),
    ]

    segments_per_corner = 12
    perimeter_2d = []

    for center_x, center_y, a_start, a_end in corner_centers:
        for i in range(segments_per_corner):
            t = i / float(segments_per_corner)
            ang = a_start + t * (a_end - a_start)
            px = center_x + corner_radius * math.cos(ang)
            py = center_y + corner_radius * math.sin(ang)
            perimeter_2d.append((px, py))

    bot_verts = [bm.verts.new((x, y, z_bot)) for x, y in perimeter_2d]
    top_verts = [bm.verts.new((x, y, z_top)) for x, y in perimeter_2d]

    n_perim = len(perimeter_2d)

    # Vertical side faces
    for i in range(n_perim):
        ni = (i + 1) % n_perim
        bm.faces.new([bot_verts[i], bot_verts[ni], top_verts[ni], top_verts[i]])

    # Top and bottom cap faces
    bm.faces.new(bot_verts)
    bm.faces.new(list(reversed(top_verts)))

    # 2. CYLINDRICAL LEGS WITH FLARED BASES
    leg_profile = []
    leg_profile.append((base_radius, z_base_bottom))
    leg_profile.append((base_radius, z_base_bottom + 0.004))

    # Curved trumpet flare up to cylinder leg radius
    n_flare_steps = 16
    for i in range(1, n_flare_steps + 1):
        t = i / float(n_flare_steps)
        z = (z_base_bottom + 0.004) + t * (flare_height - 0.004)
        r = leg_radius + (base_radius - leg_radius) * ((1.0 - t) ** 3.0)
        leg_profile.append((r, z))

    # Cylinder shaft up to tabletop underside
    leg_profile.append((leg_radius, z_bot - 0.006))
    leg_profile.append((leg_radius * 2.2, z_bot - 0.002))
    leg_profile.append((leg_radius * 2.2, z_bot))

    n_circ = 32
    for x_pos in [-leg_x_offset, leg_x_offset]:
        rings = []
        for r, z in leg_profile:
            ring = []
            for j in range(n_circ):
                ang = 2.0 * math.pi * j / n_circ
                vx = x_pos + r * math.cos(ang)
                vy = r * math.sin(ang)
                ring.append(bm.verts.new((vx, vy, z)))
            rings.append(ring)

        # Connect profile rings
        for i in range(len(rings) - 1):
            r1 = rings[i]
            r2 = rings[i + 1]
            for j in range(n_circ):
                jn = (j + 1) % n_circ
                bm.faces.new([r1[j], r1[jn], r2[jn], r2[j]])

        # Base bottom cap
        v_bot_center = bm.verts.new((x_pos, 0.0, z_base_bottom))
        for j in range(n_circ):
            jn = (j + 1) % n_circ
            bm.faces.new([v_bot_center, rings[0][jn], rings[0][j]])

        # Top mounting flange cap
        v_top_center = bm.verts.new((x_pos, 0.0, z_bot))
        for j in range(n_circ):
            jn = (j + 1) % n_circ
            bm.faces.new([v_top_center, rings[-1][j], rings[-1][jn]])

    # 3. UNDERSIDE CROSSBAR
    bar_width = leg_x_offset * 2.0 + 0.04
    bar_depth = 0.024
    bar_height = 0.01
    bar_z = z_bot - bar_height / 2.0

    res = bmesh.ops.create_cube(bm, size=1.0)
    for v in res['verts']:
        v.co.x *= bar_width
        v.co.y *= bar_depth
        v.co.z *= bar_height
        v.co.z += bar_z

    bm.normal_update()

    # Create Object and Mesh
    mesh = bpy.data.meshes.new("CompactSideTableMesh")
    bm.to_mesh(mesh)
    bm.free()

    table_obj = bpy.data.objects.new("CompactSideTable", mesh)
    bpy.context.collection.objects.link(table_obj)

    # Enable smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Add Bevel modifier for realistic edge highlights
    bevel_mod = table_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.0025
    bevel_mod.segments = 3
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(35)

    # Assign sleek satin finish material
    mat = bpy.data.materials.new(name="SideTableSatin")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.18, 0.19, 0.21, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.35
        bsdf.inputs["Metallic"].default_value = 0.15

    table_obj.data.materials.append(mat)

    return table_obj


create_compact_side_table()