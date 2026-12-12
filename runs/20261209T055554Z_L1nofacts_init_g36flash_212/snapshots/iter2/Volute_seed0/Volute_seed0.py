import math
import bmesh
import bpy
from mathutils import Vector

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)
collection = bpy.context.scene.collection


def create_volute_shell():
    mesh = bpy.data.meshes.new("VoluteShellMesh")
    obj = bpy.data.objects.new("VoluteShell", mesh)
    collection.objects.link(obj)

    bm = bmesh.new()

    Nu = 160  # Steps along spiral path
    Nv = 44   # Steps across cross-section profile

    grid = []

    # Spiral parameters
    turns = 3.6
    total_angle = turns * 2.0 * math.pi

    for i in range(Nu + 1):
        u = i / Nu  # 0.0 (apex) to 1.0 (aperture lip)
        theta = u * total_angle

        # Trajectory of center axis: low spire, large inflated body whorl
        r_c = 0.012 + 0.10 * u + 0.38 * (u ** 2.2)
        z_c = 0.75 - 0.40 * u - 0.75 * (u ** 1.7)

        # Cross-section radii
        rx = 0.018 + 0.08 * u + 0.34 * (u ** 1.9)
        rz = 0.022 + 0.12 * u + 0.44 * (u ** 1.8)

        # Local coordinate axes for cross-section plane
        cos_t = math.cos(theta)
        sin_t = math.sin(theta)

        # Radial vector (outward from Z axis)
        rad_x = cos_t
        rad_y = sin_t

        # Tangent vector (along spiral growth direction)
        tan_x = -sin_t
        tan_y = cos_t

        # Spiral center location
        cx = r_c * cos_t
        cy = r_c * sin_t
        cz = z_c

        # Aperture modulation factor for last 25% of spiral (u > 0.75)
        u_ap = max(0.0, (u - 0.75) / 0.25)

        row = []
        for j in range(Nv):
            v = j / (Nv - 1)  # 0.0 to 1.0 across cross-section profile

            # Profile angle psi: from inner columella (-pi/2) to top suture (1.35*pi)
            psi = -0.5 * math.pi + v * 1.85 * math.pi
            cos_p = math.cos(psi)
            sin_p = math.sin(psi)

            # Base elliptical cross section
            dx = rx * cos_p
            dz = rz * sin_p
            dt = 0.0

            # 1. Shoulder definition near top of whorl (v ~ 0.72)
            shoulder = 1.0 + 0.14 * math.exp(-(((v - 0.72) / 0.16) ** 2)) * (u ** 0.8)
            dx *= shoulder
            dz *= shoulder

            # 2. Outer lip flaring & 3D sweeping lip curve (u > 0.75, mid profile)
            if u > 0.75 and 0.08 < v < 0.92:
                v_weight = math.sin(math.pi * (v - 0.08) / 0.84)

                # Outward flare
                flare_rad = 0.22 * (u_ap ** 1.5) * (v_weight ** 2) * rx
                dx += flare_rad

                # Tangential forward sweep (curves outer lip smoothly in 3D)
                forward_sweep = 0.35 * (u_ap ** 1.3) * (v_weight ** 1.5) * rx
                dt += forward_sweep

            # 3. Siphonal canal extension at lower aperture base (u > 0.6, v < 0.35)
            if u > 0.6 and v < 0.35:
                siphon_weight = (u ** 2.0) * math.exp(-(((v - 0.12) / 0.18) ** 2))
                dz -= 0.30 * siphon_weight * rz
                dx -= 0.06 * siphon_weight * rx

            # 4. Integrated columellar folds (plicae) on inner wall (v < 0.25, u > 0.45)
            if u > 0.45 and v < 0.25:
                fold_phase = 20.0 * u + 5.0 * v
                fold_wave = max(0.0, math.sin(fold_phase)) ** 3.5
                fold_mask = math.exp(-(((v - 0.10) / 0.09) ** 2)) * min(1.0, (u - 0.45) / 0.3)
                fold_h = 0.04 * fold_wave * fold_mask * rx
                dx += fold_h * cos_p
                dz += fold_h * sin_p

            # 5. Growth line undulations along whorl length
            ripple = 0.004 * (u ** 1.2) * math.sin(36.0 * math.pi * u) * rx
            dx += ripple

            # Final 3D position computation
            px = cx + dx * rad_x + dt * tan_x
            py = cy + dx * rad_y + dt * tan_y
            pz = cz + dz

            vert = bm.verts.new((px, py, pz))
            row.append(vert)

        grid.append(row)

    # Build Quad Mesh faces
    for i in range(Nu):
        for j in range(Nv - 1):
            v1 = grid[i][j]
            v2 = grid[i + 1][j]
            v3 = grid[i + 1][j + 1]
            v4 = grid[i][j + 1]
            try:
                bm.faces.new((v1, v2, v3, v4))
            except ValueError:
                pass

    # Cap protoconch apex tip seamlessly at initial ring (i = 0)
    g0_x = sum(v.co.x for v in grid[0]) / Nv
    g0_y = sum(v.co.y for v in grid[0]) / Nv
    g0_z = sum(v.co.z for v in grid[0]) / Nv
    apex_pt = Vector((g0_x, g0_y, g0_z + 0.015))
    v_apex = bm.verts.new(apex_pt)

    for j in range(Nv - 1):
        v1 = v_apex
        v2 = grid[0][j]
        v3 = grid[0][j + 1]
        try:
            bm.faces.new((v1, v3, v2))
        except ValueError:
            pass

    bm.to_mesh(mesh)
    bm.free()

    # Modifiers: Solidify for physical shell thickness & hollow interior, Subsurf for smooth organic curves
    mod_solid = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    mod_solid.thickness = 0.018
    mod_solid.offset = -1.0
    mod_solid.use_rim = True
    mod_solid.use_even_offset = True

    mod_sub = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    mod_sub.levels = 2
    mod_sub.render_levels = 2

    # Smooth shading across shell surface
    for poly in mesh.polygons:
        poly.use_smooth = True

    return obj


# Instantiate geometry
shell_obj = create_volute_shell()

# Position and orient in three-quarter perspective view
shell_obj.rotation_euler = (math.radians(15), math.radians(-10), math.radians(45))
shell_obj.location = (0.0, 0.0, 0.0)