import math
import bmesh
import bpy


def create_globular_cactus():
    # Clear all existing objects in the scene
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    # Parametric resolution and dimensions
    N_ribs = 14
    verts_per_rib = 4  # Total circumferential resolution = 14 * 4 = 56 verts
    N_theta = N_ribs * verts_per_rib
    k = N_theta // 4  # Side length for 100% quad-grid caps (14)
    N_z = 48  # Vertical ring count

    R_max = 1.25  # Maximum radius
    H = 2.4  # Total height

    bm = bmesh.new()

    # Matrix to store vertex references for the body [z_index][theta_index]
    body_grid = []

    for j in range(N_z + 1):
        t = j / N_z  # Normalized height parameter [0.0, 1.0]
        z_norm = 2.0 * t - 1.0  # Normalized [-1.0, 1.0]

        # Latitude angle mapping from -81 degrees to +81 degrees
        phi = z_norm * (math.pi / 2.0) * 0.90

        # Base elevation with top apical depression (cactus crown dip)
        z_base = (H / 2.0) * math.sin(phi)
        if z_norm > 0.4:
            dip_factor = math.pow((z_norm - 0.4) / 0.6, 2.5)
            z_base -= 0.16 * dip_factor

        # Ovoid globular envelope radius
        r_envelope = R_max * math.pow(math.cos(phi), 0.55)

        # Smooth organic helical twist along vertical axis
        twist_angle = 0.42 * math.sin(math.pi * t)

        ring_verts = []
        for i in range(N_theta):
            theta = (i / N_theta) * 2.0 * math.pi
            theta_eff = theta + twist_angle

            # Primary rib profile function
            rib_val = math.cos(N_ribs * theta_eff)
            # Shape the rib cross-section: broad rounded crests with defined troughs
            shaped_rib = math.copysign(math.pow(abs(rib_val), 0.62), rib_val)

            # Secondary lobed undulation (areole swells) along vertical rib crests
            vertical_wave = math.cos(24.0 * math.pi * t)
            crest_mask = max(0.0, rib_val)
            lobed_factor = 1.0 + 0.05 * crest_mask * vertical_wave

            # Smoothly taper rib prominence near apical and basal caps
            taper = 1.0 - math.pow(abs(z_norm), 4.5)
            rib_amplitude = 0.20 * r_envelope * max(0.0, taper)

            r = (r_envelope + rib_amplitude * shaped_rib) * lobed_factor

            x = r * math.cos(theta)
            y = r * math.sin(theta)

            v = bm.verts.new((x, y, z_base))
            ring_verts.append(v)

        body_grid.append(ring_verts)

    bm.verts.ensure_lookup_table()

    # Construct quad face loops for the main globular body
    for j in range(N_z):
        for i in range(N_theta):
            i_next = (i + 1) % N_theta
            v1 = body_grid[j][i]
            v2 = body_grid[j][i_next]
            v3 = body_grid[j + 1][i_next]
            v4 = body_grid[j + 1][i]
            bm.faces.new((v1, v2, v3, v4))

    # Helper function to generate clean, pure-quad grid caps at top and bottom poles
    def fill_quad_cap(boundary_ring, is_top):
        cap_grid = [[None for _ in range(k + 1)] for _ in range(k + 1)]

        # Map perimeter vertices along the 4 edges of the k x k grid
        perimeter = []
        for x in range(k):
            perimeter.append((x, 0))
        for y in range(k):
            perimeter.append((k, y))
        for x in range(k, 0, -1):
            perimeter.append((x, k))
        for y in range(k, 0, -1):
            perimeter.append((0, y))

        # Assign boundary ring vertices based on winding direction
        for idx, (gx, gy) in enumerate(perimeter):
            ring_idx = idx if is_top else (N_theta - idx) % N_theta
            cap_grid[gx][gy] = boundary_ring[ring_idx]

        # Calculate average Z level and average radius of cap boundary
        avg_z = sum(v.co.z for v in boundary_ring) / len(boundary_ring)
        avg_r = sum(
            math.sqrt(v.co.x**2 + v.co.y**2) for v in boundary_ring
        ) / len(boundary_ring)

        # Build interior quad grid vertices using disk-mapping math
        for x in range(1, k):
            for y in range(1, k):
                u = 2.0 * (x / k) - 1.0
                v = 2.0 * (y / k) - 1.0

                # Square to circle coordinate transform
                px = u * math.sqrt(max(0.0, 1.0 - (v * v) / 2.0))
                py = v * math.sqrt(max(0.0, 1.0 - (u * u) / 2.0))

                radius_scale = 0.88
                dome_offset = (1.0 - (u * u + v * v) * 0.5) * (
                    -0.04 if is_top else 0.03
                )

                nx = px * avg_r * radius_scale
                ny = py * avg_r * radius_scale
                nz = avg_z + dome_offset

                cap_grid[x][y] = bm.verts.new((nx, ny, nz))

        # Construct quad faces across cap grid
        for x in range(k):
            for y in range(k):
                v0 = cap_grid[x][y]
                v1 = cap_grid[x + 1][y]
                v2 = cap_grid[x + 1][y + 1]
                v3 = cap_grid[x][y + 1]

                if is_top:
                    bm.faces.new((v0, v1, v2, v3))
                else:
                    bm.faces.new((v0, v3, v2, v1))

    # Apply quad caps to top apex and bottom base
    fill_quad_cap(body_grid[N_z], is_top=True)
    fill_quad_cap(body_grid[0], is_top=False)

    # Reorient normals and finalize mesh topology
    bmesh.ops.reorient_faces(bm, faces=bm.faces)
    bm.normal_update()

    # Create object and attach mesh
    mesh = bpy.data.meshes.new("GlobularCactusMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("GlobularCactus", mesh)
    bpy.context.scene.collection.objects.link(obj)

    # Enable smooth shading on all polygons
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Apply Subdivision Surface modifier for ultra-smooth organic form
    subsurf = obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Assign plain untextured white material
    mat = bpy.data.materials.new(name="PlainWhiteCactusMat")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.92, 0.92, 0.92, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.38
    obj.data.materials.append(mat)


create_globular_cactus()