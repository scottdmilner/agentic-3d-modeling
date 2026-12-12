import math
import bmesh
import bpy


def build_cabinet_door():
    # Clear existing objects in the scene
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    # Half-width profile specification (meters)
    # Defines the subtle vertical molding/bead/groove detail along the front face edges
    x_half = [
        0.000,
        0.150,
        0.165,
        0.170,
        0.173,
        0.178,
        0.183,
        0.188,
        0.193,
        0.198,
        0.205,
        0.210,
    ]
    dy_half = [
        0.0000,
        0.0000,
        0.0000,
        -0.0010,
        -0.0020,
        -0.0025,
        0.0005,
        0.0012,
        0.0000,
        0.0000,
        0.0000,
        -0.0015,
    ]

    # Full X profile across width (symmetric left and right)
    x_coords = [-x for x in reversed(x_half[1:])] + x_half
    dy_x = [d for d in reversed(dy_half[1:])] + dy_half

    # Z coordinates along door height (1.20m tall)
    z_coords = [
        -0.600,
        -0.598,
        -0.575,
        -0.555,
        -0.400,
        -0.200,
        0.000,
        0.200,
        0.400,
        0.555,
        0.575,
        0.598,
        0.600,
    ]

    def get_fz(z):
        # Smoothly fades out the edge detail near top and bottom margins (stop-moulding)
        abs_z = abs(z)
        if abs_z <= 0.555:
            return 1.0
        elif abs_z >= 0.575:
            return 0.0
        else:
            t = (0.575 - abs_z) / (0.575 - 0.555)
            return t * t * (3.0 - 2.0 * t)

    nx = len(x_coords)
    nz = len(z_coords)

    # Create new mesh and BMesh
    mesh = bpy.data.meshes.new("CabinetDoorMesh")
    bm = bmesh.new()

    v_front = []
    v_back = []

    # Create front and back structured vertex grids
    for iz, z in enumerate(z_coords):
        row_f = []
        row_b = []
        fz = get_fz(z)

        dz_chamfer = 0.0
        if abs(z) > 0.598:
            dz_chamfer = -0.0015 * ((abs(z) - 0.598) / 0.002)

        for ix, x in enumerate(x_coords):
            yf = 0.011 + (dy_x[ix] * fz) + dz_chamfer
            yb = -0.011 - dz_chamfer

            vf = bm.verts.new((x, yf, z))
            vb = bm.verts.new((x, yb, z))

            row_f.append(vf)
            row_b.append(vb)

        v_front.append(row_f)
        v_back.append(row_b)

    # Build Quad Faces for Front Surface (+Y)
    for iz in range(nz - 1):
        for ix in range(nx - 1):
            bm.faces.new(
                (
                    v_front[iz][ix],
                    v_front[iz + 1][ix],
                    v_front[iz + 1][ix + 1],
                    v_front[iz][ix + 1],
                )
            )

    # Build Quad Faces for Back Surface (-Y)
    for iz in range(nz - 1):
        for ix in range(nx - 1):
            bm.faces.new(
                (
                    v_back[iz][ix],
                    v_back[iz][ix + 1],
                    v_back[iz + 1][ix + 1],
                    v_back[iz + 1][ix],
                )
            )

    # Build Quad Faces for Left Side (-X)
    for iz in range(nz - 1):
        bm.faces.new(
            (
                v_front[iz][0],
                v_back[iz][0],
                v_back[iz + 1][0],
                v_front[iz + 1][0],
            )
        )

    # Build Quad Faces for Right Side (+X)
    for iz in range(nz - 1):
        bm.faces.new(
            (
                v_front[iz][nx - 1],
                v_front[iz + 1][nx - 1],
                v_back[iz + 1][nx - 1],
                v_back[iz][nx - 1],
            )
        )

    # Build Quad Faces for Bottom Side (-Z)
    for ix in range(nx - 1):
        bm.faces.new(
            (
                v_front[0][ix],
                v_front[0][ix + 1],
                v_back[0][ix + 1],
                v_back[0][ix],
            )
        )

    # Build Quad Faces for Top Side (+Z)
    for ix in range(nx - 1):
        bm.faces.new(
            (
                v_front[nz - 1][ix],
                v_back[nz - 1][ix],
                v_back[nz - 1][ix + 1],
                v_front[nz - 1][ix + 1],
            )
        )

    # Recalculate face normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Set smooth shading on all quads
    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    # Create Object and link to scene collection
    obj = bpy.data.objects.new("CabinetDoor", mesh)
    bpy.context.scene.collection.objects.link(obj)

    # Add Bevel modifier for crisp highlight edges
    bevel = obj.modifiers.new(name="Bevel", type="BEVEL")
    bevel.width = 0.0012
    bevel.segments = 3
    bevel.limit_method = "ANGLE"
    bevel.angle_limit = math.radians(25)

    # Orient object into three-quarter view
    obj.rotation_euler = (
        math.radians(5),
        math.radians(-22.5),
        math.radians(10),
    )


build_cabinet_door()