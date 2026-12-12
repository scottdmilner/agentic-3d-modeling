import math
import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    """Remove default scene objects and data."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)


def build_ginkgo_leaf():
    clear_scene()

    mesh = bpy.data.meshes.new("GinkgoLeafMesh")
    obj = bpy.data.objects.new("GinkgoLeaf", mesh)
    bpy.context.scene.collection.objects.link(obj)

    bm = bmesh.new()

    # Parametric resolution for the fan blade
    n_r = 40
    n_phi = 140

    phi_max = 1.25  # ~71.6 degrees on each side (total ~143 degree fan)
    r_max_base = 4.5

    blade_verts = []
    verts_grid = []

    for i in range(n_r + 1):
        r_frac = i / n_r
        row = []
        for j in range(n_phi + 1):
            t = j / n_phi
            phi = -phi_max + t * (2.0 * phi_max)

            # Central notch characteristic of Ginkgo biloba
            notch = 0.38 * math.exp(-((phi / 0.12) ** 2))

            # Scalloped outer margin variations
            scallop = (
                0.14 * math.sin(14.0 * phi)
                + 0.07 * math.sin(31.0 * phi)
                + 0.03 * math.sin(53.0 * phi)
            )

            # Fan outline tapering at extreme lateral sides
            side_taper = math.cos(phi * 0.72) ** 0.55

            r_outer = r_max_base * (1.0 - notch) * side_taper + scallop * (r_frac**0.8)
            r = r_frac * r_outer

            # Coordinates in plane
            x = r * math.sin(phi)
            y = r * math.cos(phi)

            # Organic 3D cupping curvature
            z_cup = 0.32 * (r_frac**2.0) * (1.0 - 0.45 * (phi / phi_max) ** 2)
            z_wave = 0.16 * math.sin(3.2 * phi) * (r_frac**1.5)

            # Fine radial dichotomous vein ridges
            vein_freq = 46.0 * (1.0 + 0.25 * r_frac)
            vein_ridge = 0.022 * math.sin(phi * vein_freq) * (r_frac**0.6)

            z = z_cup + z_wave + vein_ridge

            if i == 0:
                # Pinch base to smooth attachment point with petiole
                petiole_r = 0.10
                angle = (t - 0.5) * math.pi
                px = petiole_r * math.sin(angle)
                py = petiole_r * math.cos(angle) * 0.4
                pz = 0.0
                v = bm.verts.new((px, py, pz))
            else:
                v = bm.verts.new((x, y, z))

            row.append(v)
            blade_verts.append(v)

        verts_grid.append(row)

    # Generate grid faces for the leaf blade
    for i in range(n_r):
        for j in range(n_phi):
            v1 = verts_grid[i][j]
            v2 = verts_grid[i + 1][j]
            v3 = verts_grid[i + 1][j + 1]
            v4 = verts_grid[i][j + 1]

            face_verts = []
            for v in (v1, v2, v3, v4):
                if v not in face_verts:
                    face_verts.append(v)

            if len(face_verts) >= 3:
                bm.faces.new(face_verts)

    # Build Petiole (Long thin curved stem)
    petiole_steps = 36
    petiole_sides = 16
    petiole_len = 6.2
    petiole_r_base = 0.10
    petiole_r_tip = 0.055

    petiole_rings = []
    for p in range(petiole_steps + 1):
        s = p / petiole_steps  # 0 at blade attachment, 1 at bottom tip

        # Gentle curved path downwards and slightly back
        curve_y = -s * petiole_len * 0.75
        curve_z = -s * petiole_len * 0.45 - 0.6 * (s**2)
        curve_x = 0.18 * math.sin(s * math.pi * 0.85)

        center = Vector((curve_x, curve_y, curve_z))

        # Path derivative for frame orientation
        dy = -petiole_len * 0.75
        dz = -petiole_len * 0.45 - 1.2 * s
        dx = 0.18 * math.pi * 0.85 * math.cos(s * math.pi * 0.85)
        tangent = Vector((dx, dy, dz)).normalized()

        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.9:
            up = Vector((1, 0, 0))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()

        r_curr = petiole_r_base * (1.0 - s) + petiole_r_tip * s

        ring = []
        for k in range(petiole_sides):
            theta = (k / petiole_sides) * 2.0 * math.pi
            cos_t = math.cos(theta)
            sin_t = math.sin(theta)

            # Slightly flattened channel on upper side of petiole
            channel = 1.0 - 0.15 * sin_t if sin_t > 0 else 1.0

            rx = r_curr * cos_t
            ry = r_curr * sin_t * channel

            pos = center + normal * rx + binormal * ry
            v = bm.verts.new(pos)
            ring.append(v)

        petiole_rings.append(ring)

    # Connect petiole rings into tube faces
    for p in range(petiole_steps):
        for k in range(petiole_sides):
            k_next = (k + 1) % petiole_sides
            v1 = petiole_rings[p][k]
            v2 = petiole_rings[p + 1][k]
            v3 = petiole_rings[p + 1][k_next]
            v4 = petiole_rings[p][k_next]
            bm.faces.new((v1, v2, v3, v4))

    # End cap for petiole stem
    bm.faces.new(reversed(petiole_rings[-1]))

    bm.to_mesh(mesh)
    bm.free()

    # Assign blade vertex group for selective solidify
    vgroup = obj.vertex_groups.new(name="BladeGroup")
    blade_indices = [v.index for v in blade_verts]
    vgroup.add(blade_indices, 1.0, "REPLACE")

    # Modifiers
    mod_solid = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    mod_solid.thickness = 0.035
    mod_solid.offset = 0.0
    mod_solid.vertex_group = "BladeGroup"

    mod_sub = obj.modifiers.new(name="Subdivision", type="SUBSURF")
    mod_sub.levels = 2
    mod_sub.render_levels = 2

    # Smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Pale yellow-green material setup
    mat = bpy.data.materials.new(name="GinkgoYellowGreen")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")

    if bsdf:
        # Characteristic pale yellow-green color
        bsdf.inputs["Base Color"].default_value = (0.74, 0.82, 0.24, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.38
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.20
            bsdf.inputs["Subsurface Radius"].default_value = (0.7, 0.85, 0.25)

    obj.data.materials.append(mat)

    # Orient leaf to present nicely from three-quarter perspective
    obj.rotation_euler = (math.radians(-22), math.radians(18), math.radians(35))

    return obj


build_ginkgo_leaf()
