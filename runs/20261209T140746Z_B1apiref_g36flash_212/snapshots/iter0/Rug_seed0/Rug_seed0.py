import bpy
import bmesh
import math

def create_minimalist_oval_rug():
    # Clear default scene objects
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    bpy.context.scene.cursor.location = (0, 0, 0)

    # Oval dimensions (in meters)
    rx = 1.5   # Semi-major radius (3.0 m wide)
    ry = 0.95  # Semi-minor radius (1.9 m deep)
    segments = 128  # High radial resolution for smooth curve

    # Cross-sectional profile from outer bottom edge to rug center
    # Defines bound edge rim, hem seam, recessed accent line, and central field
    profile = [
        (1.000, 0.0000),  # Bottom outer edge ring
        (1.000, 0.0020),  # Edge vertical rise
        (0.995, 0.0070),  # Outer chamfer transition
        (0.985, 0.0100),  # Bound rim edge top
        (0.955, 0.0120),  # Raised hem binding crown
        (0.935, 0.0090),  # Hem seam groove
        (0.930, 0.0110),  # Main carpet field outer edge
        (0.700, 0.0110),  # Accent groove outer edge
        (0.693, 0.0095),  # Accent groove bottom outer
        (0.685, 0.0095),  # Accent groove bottom inner
        (0.678, 0.0110),  # Accent groove inner edge
        (0.350, 0.0110),  # Inner carpet transition
        (0.000, 0.0110)   # Center point
    ]

    mesh = bpy.data.meshes.new("OvalRugMesh")
    obj = bpy.data.objects.new("OvalRug", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Generate concentric topological rings for the rug top surface
    ring_verts = []
    for r_factor, z in profile:
        if r_factor == 0.0:
            c_vert = bm.verts.new((0.0, 0.0, z))
            ring_verts.append([c_vert])
        else:
            ring = []
            for i in range(segments):
                angle = 2.0 * math.pi * i / segments
                x = r_factor * rx * math.cos(angle)
                y = r_factor * ry * math.sin(angle)
                v = bm.verts.new((x, y, z))
                ring.append(v)
            ring_verts.append(ring)

    # Generate flat bottom surface capping face (Z = 0)
    bottom_center = bm.verts.new((0.0, 0.0, 0.0))
    outer_bottom_ring = ring_verts[0]
    for i in range(segments):
        v1 = outer_bottom_ring[i]
        v2 = outer_bottom_ring[(i + 1) % segments]
        bm.faces.new([v2, v1, bottom_center])

    # Connect concentric top rings with quad faces (fan triangles at center)
    for r in range(len(ring_verts) - 1):
        curr_r = ring_verts[r]
        next_r = ring_verts[r + 1]
        if len(next_r) == 1:
            c_v = next_r[0]
            for i in range(segments):
                v1 = curr_r[i]
                v2 = curr_r[(i + 1) % segments]
                bm.faces.new([v1, v2, c_v])
        else:
            for i in range(segments):
                v1 = curr_r[i]
                v2 = curr_r[(i + 1) % segments]
                v3 = next_r[(i + 1) % segments]
                v4 = next_r[i]
                bm.faces.new([v1, v2, v3, v4])

    # Construct clean micro-stitching elements along the hem seam
    stitch_r = 0.935
    stitch_count = 160
    st_w = 0.0015  # Stitch width across seam
    st_l = 0.0060  # Stitch length along seam
    st_h = 0.0012  # Height above seam groove
    st_z = 0.0090 + st_h / 2.0

    for i in range(stitch_count):
        t = 2.0 * math.pi * i / stitch_count
        cx = stitch_r * rx * math.cos(t)
        cy = stitch_r * ry * math.sin(t)

        # Tangent vector along ellipse perimeter
        tx = -rx * math.sin(t)
        ty = ry * math.cos(t)
        t_len = math.hypot(tx, ty)
        tx /= t_len
        ty /= t_len

        # Normal vector perpendicular to perimeter
        nx = -ty
        ny = tx

        half_l = st_l / 2.0
        half_w = st_w / 2.0
        half_h = st_h / 2.0

        b_verts = []
        for dx_sign, dy_sign, dz_sign in [
            (-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
            (-1, -1, 1),  (1, -1, 1),  (1, 1, 1),  (-1, 1, 1)
        ]:
            l_off = dx_sign * half_l
            w_off = dy_sign * half_w
            z_off = dz_sign * half_h

            px = cx + l_off * tx + w_off * nx
            py = cy + l_off * ty + w_off * ny
            pz = st_z + z_off

            b_verts.append(bm.verts.new((px, py, pz)))

        # Stitch cuboid faces
        bm.faces.new([b_verts[0], b_verts[3], b_verts[2], b_verts[1]])
        bm.faces.new([b_verts[4], b_verts[5], b_verts[6], b_verts[7]])
        bm.faces.new([b_verts[0], b_verts[1], b_verts[5], b_verts[4]])
        bm.faces.new([b_verts[1], b_verts[2], b_verts[6], b_verts[5]])
        bm.faces.new([b_verts[2], b_verts[3], b_verts[7], b_verts[6]])
        bm.faces.new([b_verts[3], b_verts[0], b_verts[4], b_verts[7]])

    # Recalculate face normals and commit geometry
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(mesh)
    bm.free()

    # Make rug object active and smooth-shaded
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()

    # Add Bevel modifier for subtle micro-fillet on hard edges
    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0008
    bevel.segments = 2
    bevel.limit_method = 'ANGLE'
    bevel.angle_limit = math.radians(35.0)

    # Add Subdivision Surface modifier for smooth surface curvature
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

create_minimalist_oval_rug()
