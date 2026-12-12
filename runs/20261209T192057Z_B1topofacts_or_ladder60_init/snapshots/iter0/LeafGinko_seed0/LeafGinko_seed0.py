import math
import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    """Remove all existing objects, meshes, and materials from the scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def build_ginkgo_leaf():
    clear_scene()

    mesh = bpy.data.meshes.new("GinkgoLeafMesh")
    obj = bpy.data.objects.new("GinkgoLeaf", mesh)
    bpy.context.scene.collection.objects.link(obj)

    bm = bmesh.new()

    # Parametric grid density for leaf blade
    n_r = 36
    n_phi = 120

    phi_max = 1.30  # ~74 degrees fan spread on each side (~148 degrees total)
    r_max_base = 4.2

    blade_verts = []
    verts_grid = []

    for i in range(n_r + 1):
        r_frac = i / n_r
        row = []
        for j in range(n_phi + 1):
            t = j / n_phi
            phi = -phi_max + t * (2.0 * phi_max)

            # Central notch characteristic of Ginkgo biloba (divides fan into two lobes)
            notch = 0.38 * math.exp(-((phi / 0.14) ** 2))

            # Wavy / scalloped outer margin
            scallop = (
                0.12 * math.sin(16.0 * phi)
                + 0.05 * math.sin(34.0 * phi)
                + 0.02 * math.sin(58.0 * phi)
            )

            # Natural lateral tapering
            side_taper = math.cos(phi * 0.68) ** 0.5

            r_outer = r_max_base * (1.0 - notch) * side_taper + scallop * (r_frac**0.85)
            r = r_frac * r_outer

            # Flat coordinates
            x = r * math.sin(phi)
            y = r * math.cos(phi)

            # Organic 3D cupping curvature & subtle wave
            z_cup = 0.35 * (r_frac**2.1) * (1.0 - 0.4 * (phi / phi_max) ** 2)
            z_wave = 0.14 * math.sin(3.0 * phi) * (r_frac**1.5)

            # Dichotomous radial vein ridges
            vein_freq = 48.0 * (1.0 + 0.2 * r_frac)
            vein_ridge = 0.02 * math.sin(phi * vein_freq) * (r_frac**0.6)

            z = z_cup + z_wave + vein_ridge

            if i == 0:
                # Base attachment point pinched towards petiole
                petiole_r = 0.09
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

    # Create quads for blade surface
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

    # Build Petiole stem (long, thin, downward curved)
    petiole_steps = 40
    petiole_sides = 14
    petiole_len = 6.5
    petiole_r_base = 0.09
    petiole_r_tip = 0.05

    petiole_rings = []
    for p in range(petiole_steps + 1):
        s = p / petiole_steps

        # Curve stem down and slightly backward
        curve_y = -s * petiole_len * 0.78
        curve_z = -s * petiole_len * 0.42 - 0.55 * (s**2)
        curve_x = 0.15 * math.sin(s * math.pi * 0.8)

        center = Vector((curve_x, curve_y, curve_z))

        # Curve tangent vector
        dy = -petiole_len * 0.78
        dz = -petiole_len * 0.42 - 1.1 * s
        dx = 0.15 * math.pi * 0.8 * math.cos(s * math.pi * 0.8)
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

            # Subtle upper groove along petiole
            channel = 1.0 - 0.14 * sin_t if sin_t > 0 else 1.0

            rx = r_curr * cos_t
            ry = r_curr * sin_t * channel

            pos = center + normal * rx + binormal * ry
            v = bm.verts.new(pos)
            ring.append(v)

        petiole_rings.append(ring)

    # Connect petiole rings
    for p in range(petiole_steps):
        for k in range(petiole_sides):
            k_next = (k + 1) % petiole_sides
            v1 = petiole_rings[p][k]
            v2 = petiole_rings[p + 1][k]
            v3 = petiole_rings[p + 1][k_next]
            v4 = petiole_rings[p][k_next]
            bm.faces.new((v1, v2, v3, v4))

    # Cap bottom end of petiole stem
    bm.faces.new(reversed(petiole_rings[-1]))

    # Ensure lookup table is updated before querying vertex indices
    bm.verts.ensure_lookup_table()
    blade_indices = [v.index for v in blade_verts]

    # Push BMesh to Mesh object and clean up BMesh
    bm.to_mesh(mesh)
    bm.free()

    # Assign vertex group for selective solidify of leaf blade
    vgroup = obj.vertex_groups.new(name="BladeGroup")
    vgroup.add(blade_indices, 1.0, "REPLACE")

    # Apply Solidify modifier to give blade natural leaf thickness
    mod_solid = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    mod_solid.thickness = 0.03
    mod_solid.offset = 0.0
    mod_solid.vertex_group = "BladeGroup"

    # Apply Subdivision Surface modifier for smooth geometry
    mod_sub = obj.modifiers.new(name="Subdivision", type="SUBSURF")
    mod_sub.levels = 2
    mod_sub.render_levels = 2

    # Set smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Assign pale yellow-green material
    mat = bpy.data.materials.new(name="GinkgoPaleYellowGreen")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")

    if bsdf:
        # Pale yellow-green color
        bsdf.inputs["Base Color"].default_value = (0.72, 0.83, 0.22, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.35
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.25

    obj.data.materials.append(mat)

    # Rotate object slightly to enhance three-quarter angle view
    obj.rotation_euler = (math.radians(-15), math.radians(20), math.radians(25))

    return obj


build_ginkgo_leaf()
