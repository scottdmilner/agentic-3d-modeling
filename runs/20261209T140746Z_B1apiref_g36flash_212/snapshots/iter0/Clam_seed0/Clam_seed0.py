import math
import bmesh
import bpy
import mathutils

# Clear existing objects in scene
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

# Reset 3D cursor position
bpy.context.scene.cursor.location = (0, 0, 0)


def build_valve_bmesh(Nu=64, Nv=64):
    """Generates a closed, solid BMesh of a single clam shell valve with

    outer growth rings, radial ribs, scalloped edge, and smooth inner cavity

    with muscle scars.
    """
    bm = bmesh.new()

    outer_verts = []
    inner_verts = []

    N_ribs = 22

    for i in range(Nu + 1):
        u = 0.02 + 0.98 * (i / Nu)
        outer_row = []
        inner_row = []

        # Width profile along radial length u
        w = 0.54 * (math.sin(math.pi * (u**0.68))) ** 0.75 * (
            1.0 + 0.15 * u - 0.22 * (u**3)
        )

        # Base Y profile (umbo near Y=-0.52, margin near Y=+0.53)
        y_beak = -0.035 * ((1.0 - u / 0.18) ** 2) if u < 0.18 else 0.0
        y_base = -0.52 + 1.05 * (u**0.94) + y_beak

        # Base Z arch
        z_beak = 0.065 * ((1.0 - u / 0.18) ** 2) if u < 0.18 else 0.0

        # Concentric growth ring pattern (fine, medium, and major growth bands)
        p1 = u * 36.0
        s1 = p1 - math.floor(p1)
        step1 = ((s1**0.5) - 0.5 * s1) * 0.0035 * (u**0.7)

        p2 = u * 13.0
        s2 = p2 - math.floor(p2)
        step2 = ((s2**0.4) - 0.6 * s2) * 0.0075 * (u**0.8)

        band3 = (math.sin(math.pi * u * 4.0) ** 6) * 0.011 * u
        dz_ring = step1 + step2 + band3

        # Wall thickness profile (thicker near hinge)
        thick = 0.018 + 0.015 * ((1.0 - u) ** 2)

        for j in range(Nv + 1):
            v = -1.0 + 2.0 * (j / Nv)

            # Base X coordinate
            x_base = v * w

            # Base Z arch
            v_factor = max(0.0, 1.0 - v * v)
            z_arch = (
                0.27 * (math.sin(math.pi * (u**0.65))) ** 0.75 * (v_factor**0.6)
            )
            z_base = z_arch + z_beak

            # Radial ribs and edge scalloping
            phi = v * (math.pi / 2.0) * N_ribs
            rib_profile = math.cos(phi) + 0.22 * math.cos(2.0 * phi)
            rib_amp = 0.014 * (u**1.2) * (1.0 - 0.15 * v * v)

            dz_rib = rib_amp * rib_profile
            dy_rib = 0.01 * (u**2) * math.cos(phi)
            dx_rib = 0.007 * (u**2) * math.sin(phi)

            # Outer surface vertex
            xo = x_base + dx_rib
            yo = y_base + dy_rib
            zo = z_base + dz_ring + dz_rib

            vo = bm.verts.new((xo, yo, zo))
            outer_row.append(vo)

            # Inner surface feature details (adductor muscle scars and pallial line)
            da = math.sqrt((u - 0.35) ** 2 + ((v + 0.65) ** 2) * 0.3)
            indent_a = (
                0.005 * (math.cos(math.pi * da / 0.24) ** 2)
                if da < 0.12
                else 0.0
            )

            dp = math.sqrt((u - 0.35) ** 2 + ((v - 0.65) ** 2) * 0.3)
            indent_p = (
                0.005 * (math.cos(math.pi * dp / 0.24) ** 2)
                if dp < 0.12
                else 0.0
            )

            u_pal = 0.72 - 0.15 * v * v
            d_pal = abs(u - u_pal)
            indent_pal = (
                0.003 * (math.cos(math.pi * d_pal / 0.08) ** 2)
                if (d_pal < 0.04 and abs(v) < 0.65)
                else 0.0
            )

            scar_indent = indent_a + indent_p + indent_pal

            # Inner surface vertex (smooth nacre cavity)
            xi = v * max(0.001, w - thick)
            yi = y_base
            zi = z_base - thick + 0.12 * dz_rib - scar_indent

            vi = bm.verts.new((xi, yi, zi))
            inner_row.append(vi)

        outer_verts.append(outer_row)
        inner_verts.append(inner_row)

    # 1. Outer surface quad faces
    for i in range(Nu):
        for j in range(Nv):
            bm.faces.new(
                (
                    outer_verts[i][j],
                    outer_verts[i + 1][j],
                    outer_verts[i + 1][j + 1],
                    outer_verts[i][j + 1],
                )
            )

    # 2. Inner surface quad faces
    for i in range(Nu):
        for j in range(Nv):
            bm.faces.new(
                (
                    inner_verts[i][j],
                    inner_verts[i][j + 1],
                    inner_verts[i + 1][j + 1],
                    inner_verts[i + 1][j],
                )
            )

    # 3. Boundary rim faces closing the solid mesh
    # Front margin (i = Nu)
    for j in range(Nv):
        bm.faces.new(
            (
                outer_verts[Nu][j],
                outer_verts[Nu][j + 1],
                inner_verts[Nu][j + 1],
                inner_verts[Nu][j],
            )
        )

    # Hinge margin (i = 0)
    for j in range(Nv):
        bm.faces.new(
            (
                outer_verts[0][j],
                inner_verts[0][j],
                inner_verts[0][j + 1],
                outer_verts[0][j + 1],
            )
        )

    # Left edge (j = 0)
    for i in range(Nu):
        bm.faces.new(
            (
                outer_verts[i][0],
                inner_verts[i][0],
                inner_verts[i + 1][0],
                outer_verts[i + 1][0],
            )
        )

    # Right edge (j = Nv)
    for i in range(Nu):
        bm.faces.new(
            (
                outer_verts[i][Nv],
                outer_verts[i + 1][Nv],
                inner_verts[i + 1][Nv],
                inner_verts[i][Nv],
            )
        )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def create_hinge_ligament():
    """Creates the dark elastic hinge ligament pad connecting the shell halves."""
    mesh = bpy.data.meshes.new("HingeLigament")
    obj = bpy.data.objects.new("HingeLigament", mesh)
    bm = bmesh.new()

    bmesh.ops.create_uvsphere(
        bm, u_segments=16, v_segments=16, radius=0.035, calc_uvs=True
    )
    for v in bm.verts:
        v.co.x *= 3.8
        v.co.y *= 0.55
        v.co.z *= 0.65
        v.co.y -= 0.525

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return obj


# Generate Top Valve
top_bm = build_valve_bmesh(Nu=64, Nv=64)
top_mesh = bpy.data.meshes.new("TopValveMesh")
top_bm.to_mesh(top_mesh)
top_bm.free()
top_mesh.update()
top_valve = bpy.data.objects.new("TopValve", top_mesh)
bpy.context.collection.objects.link(top_valve)

# Generate Bottom Valve (mirrored counterpart)
bot_bm = build_valve_bmesh(Nu=64, Nv=64)
bot_mesh = bpy.data.meshes.new("BottomValveMesh")
bot_bm.to_mesh(bot_mesh)
bot_bm.free()
bot_mesh.update()
bot_valve = bpy.data.objects.new("BottomValve", bot_mesh)
bpy.context.collection.objects.link(bot_valve)

# Orient Bottom Valve opposite to Top Valve
bot_valve.rotation_euler.y = math.pi
bpy.context.view_layer.objects.active = bot_valve
bot_valve.select_set(True)
bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
bot_valve.select_set(False)

# Hinge axis pivot
hinge_pivot = mathutils.Vector((0.0, -0.525, 0.0))
open_angle = math.radians(18.0)

# Rotate Top Valve around hinge line
top_valve.location -= hinge_pivot
top_valve.rotation_euler.x = open_angle
top_valve.location = (
    mathutils.Euler((open_angle, 0, 0)).to_matrix() @ top_valve.location
    + hinge_pivot
)

# Rotate Bottom Valve around hinge line (partially open clam)
bot_valve.location -= hinge_pivot
bot_valve.rotation_euler.x = -open_angle
bot_valve.location = (
    mathutils.Euler((-open_angle, 0, 0)).to_matrix() @ bot_valve.location
    + hinge_pivot
)

# Generate Hinge Ligament Pad
ligament = create_hinge_ligament()
bpy.context.collection.objects.link(ligament)

# Combine into single coherent Clam Shell assembly
bpy.ops.object.select_all(action="DESELECT")
top_valve.select_set(True)
bot_valve.select_set(True)
ligament.select_set(True)

bpy.context.view_layer.objects.active = top_valve
bpy.ops.object.join()

clam_shell = top_valve
clam_shell.name = "ClamShell"

# Add Subdivision Surface modifier for smooth geometric contours
subsurf = clam_shell.modifiers.new(name="Subsurf", type="SUBSURF")
subsurf.levels = 1
subsurf.render_levels = 2

# Apply smooth shading
bpy.ops.object.shade_smooth()

# Ensure object is active and centered
clam_shell.location = (0, 0, 0)
bpy.context.view_layer.objects.active = clam_shell
clam_shell.select_set(True)
