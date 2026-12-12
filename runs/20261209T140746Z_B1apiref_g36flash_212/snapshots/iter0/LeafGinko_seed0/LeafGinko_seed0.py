import math
import bmesh
import bpy


def clear_scene():
    """Clear default scene objects and reset cursor."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)


def create_ginkgo_leaf():
    clear_scene()

    # -------------------------------------------------------------
    # 1. CREATE LEAF BLADE MESH
    # -------------------------------------------------------------
    bm_blade = bmesh.new()

    Nu = 48  # Radial rings
    Nv = 140  # Angular resolution across fan

    theta_max = math.radians(67.0)  # Fan half-angle (~134 degrees total)
    R_max = 1.20  # Primary radius of leaf blade

    blade_verts = []

    for i in range(Nu + 1):
        row = []
        u = i / Nu  # 0.0 to 1.0

        # Non-linear radial spacing (denser towards outer edge for finer details)
        u_curve = math.pow(u, 0.92)

        for j in range(Nv + 1):
            v = -1.0 + 2.0 * j / Nv  # Angular parameter from -1.0 (left edge) to +1.0 (right edge)
            theta = v * theta_max

            # Iconic central V-notch dividing the leaf into two primary lobes
            notch_width = 0.18
            notch_depth = 0.34
            notch = notch_depth * math.exp(-((v / notch_width) ** 2))

            # Smooth tapering near lateral basal edges
            edge_taper = math.pow(math.cos(v * math.pi * 0.46), 0.14)

            # Wavy / scalloped outer margin variations
            scallop = 0.026 * math.sin(v * math.pi * 16.0) + 0.014 * math.cos(v * math.pi * 30.0)
            scallop *= u_curve * u_curve  # Amplitude grows toward outer margin

            # Calculate radial distance at angle theta
            r_outer = R_max * (1.0 - notch) * edge_taper + scallop
            r_outer = max(r_outer, 0.04)

            # Interpolate from petiole base (r_base) to outer margin
            r_base = 0.035
            r = r_base + u_curve * (r_outer - r_base)

            # Base 2D fan position
            x = r * math.sin(theta)
            y = r * math.cos(theta) - r_base

            # 3D Curvature, cupping, and fine vein geometry:
            # - Parabolic cupping / funnel curvature (leaf is slightly concave)
            z_cup = 0.15 * math.pow(r, 1.35) * (1.0 - 0.35 * v * v)

            # - Natural organic twist along blade axis
            z_twist = -0.05 * (r**2) * math.sin(theta * 1.5)

            # - Vertical undulating margin flutter / ruffle
            z_ruffle = 0.042 * math.pow(u_curve, 2.2) * math.sin(v * math.pi * 12.0 + 0.4)

            # - Dichotomous radiating vein ridges extending from petiole base to edge
            vein_freq = 52.0
            z_veins = 0.0035 * u_curve * math.sin(v * math.pi * vein_freq)

            z = z_cup + z_twist + z_ruffle + z_veins

            vert = bm_blade.verts.new((x, y, z))
            row.append(vert)
        blade_verts.append(row)

    # Construct quad faces for the blade grid
    for i in range(Nu):
        for j in range(Nv):
            v1 = blade_verts[i][j]
            v2 = blade_verts[i + 1][j]
            v3 = blade_verts[i + 1][j + 1]
            v4 = blade_verts[i][j + 1]
            bm_blade.faces.new((v1, v2, v3, v4))

    bm_blade.normal_update()

    mesh_blade = bpy.data.meshes.new("GinkgoBladeMesh")
    bm_blade.to_mesh(mesh_blade)
    bm_blade.free()

    obj_blade = bpy.data.objects.new("GinkgoBlade", mesh_blade)
    bpy.context.collection.objects.link(obj_blade)

    # Solidify blade surface for realistic leaf thickness
    mod_sol = obj_blade.modifiers.new(name="Solidify", type="SOLIDIFY")
    mod_sol.thickness = 0.013
    mod_sol.offset = 0.0
    mod_sol.use_rim = True

    # Apply Solidify modifier
    bpy.context.view_layer.objects.active = obj_blade
    obj_blade.select_set(True)
    bpy.ops.object.modifier_apply(modifier="Solidify")

    # -------------------------------------------------------------
    # 2. CREATE PETIOLE (LONG THIN STEM) MESH
    # -------------------------------------------------------------
    bm_stem = bmesh.new()

    N_rings = 40
    N_seg = 16
    stem_len = 1.85

    stem_rings = []
    for i in range(N_rings + 1):
        t = i / N_rings  # 0 at blade insertion, 1 at bottom end of stem

        # Natural arching path for petiole stem
        sx = 0.045 * math.sin(t * math.pi * 1.1)
        sy = -0.40 * t - 0.30 * (t**2)
        sz = -stem_len * t + 0.09 * math.sin(t * math.pi)

        # Tapering radius profile (flares at blade attachment and slightly at base)
        r_stem = 0.033 * (1.0 - 0.48 * t + 0.28 * math.pow(t, 2.5) + 0.35 * math.pow(1.0 - t, 4.0))

        # Calculate tangent along path for smooth ring orientation
        dt = 0.01
        t2 = min(t + dt, 1.0)
        sx2 = 0.045 * math.sin(t2 * math.pi * 1.1)
        sy2 = -0.40 * t2 - 0.30 * (t2**2)
        sz2 = -stem_len * t2 + 0.09 * math.sin(t2 * math.pi)

        tangent = (sx2 - sx, sy2 - sy, sz2 - sz)
        t_len = math.sqrt(sum(c * c for c in tangent))
        if t_len > 0:
            tx, ty, tz = [c / t_len for c in tangent]
        else:
            tx, ty, tz = 0, 0, -1

        # Local coordinate frame (Normal & Binormal)
        nx, ny, nz = -ty, tx, 0
        n_len = math.sqrt(nx * nx + ny * ny + nz * nz)
        if n_len > 0:
            nx, ny, nz = nx / n_len, ny / n_len, nz / n_len
        else:
            nx, ny, nz = 1, 0, 0

        bx = ty * nz - tz * ny
        by = tz * nx - tx * nz
        bz = tx * ny - ty * nx

        ring_verts = []
        for j in range(N_seg):
            phi = 2.0 * math.pi * j / N_seg
            rx = r_stem * math.cos(phi)
            ry = r_stem * 0.88 * math.sin(phi)  # Slight cross-sectional flattening

            vx = sx + rx * nx + ry * bx
            vy = sy + rx * ny + ry * by
            vz = sz + rx * nz + ry * bz

            vert = bm_stem.verts.new((vx, vy, vz))
            ring_verts.append(vert)
        stem_rings.append(ring_verts)

    # Connect stem rings into cylindrical quads
    for i in range(N_rings):
        r1 = stem_rings[i]
        r2 = stem_rings[i + 1]
        for j in range(N_seg):
            j_next = (j + 1) % N_seg
            bm_stem.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))

    # Cap stem ends
    bm_stem.faces.new(reversed(stem_rings[-1]))
    bm_stem.faces.new(stem_rings[0])

    bm_stem.normal_update()

    mesh_stem = bpy.data.meshes.new("GinkgoStemMesh")
    bm_stem.to_mesh(mesh_stem)
    bm_stem.free()

    obj_stem = bpy.data.objects.new("GinkgoStem", mesh_stem)
    bpy.context.collection.objects.link(obj_stem)

    # -------------------------------------------------------------
    # 3. JOIN BLADE AND STEM & APPLY SHADING & ORIENTATION
    # -------------------------------------------------------------
    bpy.ops.object.select_all(action="DESELECT")
    obj_blade.select_set(True)
    obj_stem.select_set(True)
    bpy.context.view_layer.objects.active = obj_blade

    bpy.ops.object.join()
    ginkgo_obj = obj_blade
    ginkgo_obj.name = "GinkgoLeaf"

    # Smooth shading
    bpy.ops.object.shade_smooth()

    # Subdivision surface for organic continuity
    mod_sub = ginkgo_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    mod_sub.levels = 2
    mod_sub.render_levels = 2

    # Orient leaf for an aesthetic three-quarter perspective presentation
    ginkgo_obj.rotation_euler = (
        math.radians(28.0),
        math.radians(-16.0),
        math.radians(38.0),
    )

    return ginkgo_obj


create_ginkgo_leaf()
