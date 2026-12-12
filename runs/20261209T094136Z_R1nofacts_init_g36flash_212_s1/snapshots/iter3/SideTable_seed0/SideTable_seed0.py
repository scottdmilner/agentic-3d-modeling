import math
import bmesh
import bpy

# Clear existing objects and meshes from scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)


def create_side_table():
    # Proportions & Dimensions (meters)
    top_width = 0.44
    top_depth = 0.44
    top_thickness = 0.022
    corner_radius = 0.045
    table_height = 0.50

    leg_x_offset = 0.135
    leg_radius = 0.011
    base_radius = 0.085
    flare_height = 0.038

    bm = bmesh.new()

    # -------------------------------------------------------------
    # 1. SQUARE TABLETOP WITH ROUNDED CORNERS
    # -------------------------------------------------------------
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

    z_bot = table_height - top_thickness
    z_top = table_height

    bot_verts = [bm.verts.new((x, y, z_bot)) for x, y in perimeter_2d]
    top_verts = [bm.verts.new((x, y, z_top)) for x, y in perimeter_2d]

    n_perim = len(perimeter_2d)

    # Tabletop vertical sides
    for i in range(n_perim):
        ni = (i + 1) % n_perim
        bm.faces.new([bot_verts[i], bot_verts[ni], top_verts[ni], top_verts[i]])

    # Bottom and top face caps
    bm.faces.new(bot_verts)
    bm.faces.new(list(reversed(top_verts)))

    # -------------------------------------------------------------
    # 2. TWO CYLINDRICAL LEGS WITH FLARED BASES
    # -------------------------------------------------------------
    n_flare_pts = 16
    leg_profile = [(base_radius, 0.0), (base_radius, 0.003)]

    # Smooth exponential trumpet flare transition
    for i in range(1, n_flare_pts + 1):
        t = i / float(n_flare_pts)
        z = 0.003 + t * (flare_height - 0.003)
        r = leg_radius + (base_radius - leg_radius) * ((1.0 - t) ** 3.5)
        leg_profile.append((r, z))

    # Shaft up to tabletop bottom
    leg_profile.append((leg_radius, z_bot - 0.008))
    # Mounting flange collar
    leg_profile.append((leg_radius * 2.2, z_bot - 0.003))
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
        v_bot_center = bm.verts.new((x_pos, 0.0, 0.0))
        for j in range(n_circ):
            jn = (j + 1) % n_circ
            bm.faces.new([v_bot_center, rings[0][jn], rings[0][j]])

        # Top mounting cap
        v_top_center = bm.verts.new((x_pos, 0.0, z_bot))
        for j in range(n_circ):
            jn = (j + 1) % n_circ
            bm.faces.new([v_top_center, rings[-1][j], rings[-1][jn]])

    # -------------------------------------------------------------
    # 3. UNDERSIDE SUPPORT CROSSBAR
    # -------------------------------------------------------------
    bar_width = leg_x_offset * 2.0 + 0.05
    bar_depth = 0.024
    bar_height = 0.012
    bar_z = z_bot - bar_height / 2.0

    res = bmesh.ops.create_cube(bm, size=1.0)
    for v in res['verts']:
        v.co.x *= bar_width
        v.co.y *= bar_depth
        v.co.z *= bar_height
        v.co.z += bar_z

    # Recompute geometry normals
    bm.normal_update()

    # Create Object and Mesh
    mesh = bpy.data.meshes.new("CompactSideTableMesh")
    bm.to_mesh(mesh)
    bm.free()

    table_obj = bpy.data.objects.new("CompactSideTable", mesh)
    bpy.context.collection.objects.link(table_obj)

    # Enable smooth shading on faces
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Add subtle bevel modifier for realistic edge highlights
    bevel_mod = table_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.002
    bevel_mod.segments = 3
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(40)

    return table_obj


create_side_table()
