import math
import bmesh
import bpy
from mathutils import Vector

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# ------------------------------------------------------------------------------
# Parametric Pointed Conch Shell Generation
# ------------------------------------------------------------------------------

def generate_conch_mesh():
    mesh = bpy.data.meshes.new("ConchShellMesh")
    obj = bpy.data.objects.new("ConchShell", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    turns = 5.0
    theta_max = turns * 2.0 * math.pi

    Nu = 220  # Steps along spiral length
    Nv = 52   # Steps around cross-section

    k = 0.088        # Exponential growth rate
    r_scale = 0.048  # Tube radius scale

    grid = []

    for i in range(Nu):
        u = i / (Nu - 1)
        theta = u * theta_max
        g = math.exp(k * theta)  # Exponential growth factor

        # Spire vertical position Z and spiral center radius R
        # High starting Z tapering down creates a pointed cone spire
        R_center = 0.052 * g
        Z_center = 1.6 - 0.20 * (g - 1.0) - 0.06 * theta

        # Sharp taper at spire apex tip (u < 0.06)
        if u < 0.06:
            taper = (u / 0.06) ** 0.75
            R_center *= taper
        else:
            taper = 1.0

        cx = R_center * math.cos(theta)
        cy = R_center * math.sin(theta)
        cz = Z_center
        center = Vector((cx, cy, cz))

        # Tangent vector T along spiral path
        dcx = R_center * (k * math.cos(theta) - math.sin(theta))
        dcy = R_center * (k * math.sin(theta) + math.cos(theta))
        dcz = -0.20 * k * g - 0.06
        T = Vector((dcx, dcy, dcz)).normalized()

        # Radial orientation vector pointing outward from central Z-axis
        N_rad = Vector((math.cos(theta), math.sin(theta), -0.25)).normalized()

        # Local coordinate frame (N, B) perpendicular to path tangent T
        N = (N_rad - N_rad.dot(T) * T).normalized()
        B = T.cross(N).normalized()

        r_base = r_scale * g * (0.15 + 0.85 * taper)

        row = []
        for j in range(Nv):
            v = (j / Nv) * 2.0 * math.pi

            # 1. Base asymmetric shell tube cross-section shape
            a_v = 1.0 + 0.16 * math.cos(v - 0.35) - 0.07 * math.sin(2.0 * v)

            # 2. Fine spiral cords / ridges around cross-section
            spiral_cords = 1.0 + 0.042 * math.sin(24.0 * v) + 0.018 * math.cos(48.0 * v)

            # 3. Longitudinal / axial wavy ridges across body whorl and spire
            axial_ribs = 1.0 + 0.065 * math.sin(18.0 * theta + 1.2 * v)

            r = r_base * a_v * spiral_cords * axial_ribs

            # 4. Prominent Shoulder Knobs / Spines along spire and body whorl
            v_shoulder = 0.82
            v_diff = math.atan2(math.sin(v - v_shoulder), math.cos(v - v_shoulder))
            w_shoulder = math.exp(-((v_diff / 0.34) ** 2))
            knob_signal = max(0.0, math.cos(6.0 * theta - 0.4)) ** 2.8
            knob_amp = r_base * (0.18 + 0.75 * (u ** 0.85))
            r += knob_amp * knob_signal * w_shoulder

            # 5. Wide Flared Outer Lip (Aperture) on the main body whorl
            if u > 0.60:
                u_flare = (u - 0.60) / 0.40
                f_flare = math.sin(u_flare * math.pi * 0.5) ** 1.5

                v_lip_diff = math.atan2(math.sin(v - 0.15), math.cos(v - 0.15))
                w_lip = math.exp(-((v_lip_diff / 0.85) ** 2))

                r += f_flare * r_base * 2.1 * w_lip

            # Base offset vector
            offset = r * (math.cos(v) * N + math.sin(v) * B)

            # 6. Extended Siphonal Canal at shell base
            if u > 0.82:
                u_canal = (u - 0.82) / 0.18
                f_canal = u_canal ** 1.8
                canal_offset = Vector((0.14 * math.cos(theta), 0.14 * math.sin(theta), -0.50 * g * r_scale))
                offset += canal_offset * f_canal

            pos = center + offset
            vert = bm.verts.new(pos)
            row.append(vert)

        grid.append(row)

    # Apex tip vertex at top of pointed spire cone (u = 0)
    apex_pos = Vector((0.0, 0.0, 1.62))
    apex_vert = bm.verts.new(apex_pos)

    # Top cap connecting apex to first ring
    for j in range(Nv):
        j_next = (j + 1) % Nv
        bm.faces.new((apex_vert, grid[0][j_next], grid[0][j]))

    # Connect spiral tube quads
    for i in range(len(grid) - 1):
        for j in range(Nv):
            j_next = (j + 1) % Nv
            v1 = grid[i][j]
            v2 = grid[i][j_next]
            v3 = grid[i + 1][j_next]
            v4 = grid[i + 1][j]
            bm.faces.new((v1, v2, v3, v4))

    bm.to_mesh(mesh)
    bm.free()

    # Recalculate normals & set smooth shading
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')

    for poly in mesh.polygons:
        poly.use_smooth = True

    # Center object geometry at origin
    local_verts = [v.co for v in mesh.vertices]
    center_pos = sum(local_verts, Vector((0, 0, 0))) / len(local_verts)
    for v in mesh.vertices:
        v.co -= center_pos

    # Solidify modifier for realistic shell wall thickness
    mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.035
    mod_solid.offset = -0.5
    mod_solid.use_rim = True

    # Subdivision modifier for smooth organic surface
    mod_subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    mod_subsurf.levels = 2
    mod_subsurf.render_levels = 2

    # Rotate to a 3/4 perspective displaying spire tip, body whorl, ridges, and flared aperture
    obj.rotation_euler = (math.radians(45), math.radians(-25), math.radians(50))

    return obj

generate_conch_mesh()