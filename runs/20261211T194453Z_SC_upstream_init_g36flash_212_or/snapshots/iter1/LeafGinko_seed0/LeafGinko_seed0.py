import math
import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def build_ginkgo_leaf():
    clear_scene()

    mesh = bpy.data.meshes.new("GinkgoLeafMesh")
    obj = bpy.data.objects.new("GinkgoLeaf", mesh)
    bpy.context.scene.collection.objects.link(obj)

    bm = bmesh.new()

    n_u = 36  # Radial grid steps
    n_v = 100  # Angular grid steps across fan

    phi_max = math.radians(56)  # ~112 degree fan spread
    r_max_base = 3.6

    grid_verts = []
    blade_verts = []

    for i in range(n_u + 1):
        u = i / n_u
        row = []
        for j in range(n_v + 1):
            v_norm = (j / n_v) * 2.0 - 1.0  # Range -1.0 to 1.0
            phi = v_norm * phi_max

            # Characteristic deep central notch dividing leaf into two lobes
            notch = 0.36 * math.exp(-((v_norm / 0.16) ** 2))

            # Fine wavy / scalloped outer edge
            scallop = 0.05 * math.sin(v_norm * math.pi * 8.0) + 0.02 * math.sin(
                v_norm * math.pi * 18.0
            )

            # Natural drop at side corners
            corner_drop = 0.12 * (v_norm**4)

            # Fan wedge shape tapering smoothly down to the stem
            r_outer = (
                r_max_base * (1.0 - notch - corner_drop) + scallop * (u**0.8)
            )

            # Radial position with wedge shaping near base
            r = u * r_outer

            x = r * math.sin(phi)
            y = r * math.cos(phi)

            # Organic 3D curvature: shallow cupping, wave, radial vein ridges
            z_cup = 0.25 * (u**1.8) * (1.0 - 0.3 * (v_norm**2))
            z_wave = 0.10 * (u**1.3) * math.sin(v_norm * math.pi * 2.0)
            vein_ridge = 0.02 * (u**0.6) * math.sin(v_norm * 44.0)

            z = z_cup + z_wave + vein_ridge

            if i == 0:
                # Stem attachment point
                stem_r = 0.07
                px = stem_r * v_norm * 0.7
                py = 0.0
                pz = 0.0
                vert = bm.verts.new((px, py, pz))
            else:
                vert = bm.verts.new((x, y, z))

            row.append(vert)
            blade_verts.append(vert)
        grid_verts.append(row)

    # Quad faces for leaf blade
    for i in range(n_u):
        for j in range(n_v):
            v1 = grid_verts[i][j]
            v2 = grid_verts[i + 1][j]
            v3 = grid_verts[i + 1][j + 1]
            v4 = grid_verts[i][j + 1]

            face_verts = []
            for v in (v1, v2, v3, v4):
                if v not in face_verts:
                    face_verts.append(v)

            if len(face_verts) >= 3:
                bm.faces.new(face_verts)

    # Long thin petiole stem extending downward/backward from base
    petiole_steps = 36
    petiole_sides = 12
    petiole_len = 4.8
    r_base = 0.07
    r_tip = 0.04

    petiole_rings = []
    for p in range(petiole_steps + 1):
        s = p / petiole_steps

        # Smooth curve downwards (-Z) and backwards (-Y)
        cx = 0.1 * math.sin(s * math.pi * 0.8)
        cy = -s * petiole_len * 0.85
        cz = -s * petiole_len * 0.4 - 0.35 * (s**2)

        center = Vector((cx, cy, cz))

        dcx = 0.1 * math.pi * 0.8 * math.cos(s * math.pi * 0.8)
        dcy = -petiole_len * 0.85
        dcz = -petiole_len * 0.4 - 0.7 * s
        tangent = Vector((dcx, dcy, dcz)).normalized()

        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.9:
            up = Vector((1, 0, 0))
        norm = tangent.cross(up).normalized()
        binorm = tangent.cross(norm).normalized()

        r_curr = r_base * (1.0 - s) + r_tip * s

        ring = []
        for k in range(petiole_sides):
            angle = (k / petiole_sides) * 2.0 * math.pi
            rx = r_curr * math.cos(angle)
            ry = r_curr * math.sin(angle)
            pos = center + norm * rx + binorm * ry
            vert = bm.verts.new(pos)
            ring.append(vert)

        petiole_rings.append(ring)

    for p in range(petiole_steps):
        for k in range(petiole_sides):
            k_next = (k + 1) % petiole_sides
            bm.faces.new(
                (
                    petiole_rings[p][k],
                    petiole_rings[p + 1][k],
                    petiole_rings[p + 1][k_next],
                    petiole_rings[p][k_next],
                )
            )

    bm.faces.new(reversed(petiole_rings[-1]))

    bm.verts.ensure_lookup_table()
    blade_indices = [v.index for v in blade_verts]

    bm.to_mesh(mesh)
    bm.free()

    # Assign blade group for thickness
    vgroup = obj.vertex_groups.new(name="BladeGroup")
    vgroup.add(blade_indices, 1.0, "REPLACE")

    # Modifiers
    mod_solid = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    mod_solid.thickness = 0.022
    mod_solid.offset = 0.0
    mod_solid.vertex_group = "BladeGroup"

    mod_sub = obj.modifiers.new(name="Subdivision", type="SUBSURF")
    mod_sub.levels = 2
    mod_sub.render_levels = 2

    for poly in mesh.polygons:
        poly.use_smooth = True

    # Vibrant pale yellow-green material
    mat = bpy.data.materials.new(name="GinkgoPaleYellowGreen")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")

    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.58, 0.78, 0.12, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.28
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.3
        if "Subsurface Color" in bsdf.inputs:
            bsdf.inputs["Subsurface Color"].default_value = (
                0.68,
                0.85,
                0.15,
                1.0,
            )

    obj.data.materials.append(mat)

    # Position and orient leaf for optimal three-quarter view framing
    obj.location = (0.0, 0.4, 0.6)
    obj.rotation_euler = (math.radians(28), math.radians(-12), math.radians(18))

    return obj


build_ginkgo_leaf()