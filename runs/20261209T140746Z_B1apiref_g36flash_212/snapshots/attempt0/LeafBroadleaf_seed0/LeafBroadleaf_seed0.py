import math
import bpy
import bmesh
from mathutils import Vector


def create_ovate_leaf():
    # 1. Clear existing scene completely
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)

    # 2. Create Object and Mesh
    mesh = bpy.data.meshes.new("BroadOvateLeaf")
    obj = bpy.data.objects.new("BroadOvateLeaf", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Leaf dimensions and resolution parameters
    Nu = 72  # Grid resolution along length
    Nv = 36  # Grid resolution across width
    L = 2.4  # Leaf blade length
    W = 1.65  # Maximum leaf blade width
    center_offset_x = -0.7  # Shift so the leaf center sits near the origin

    # Secondary lateral veins configuration (7 pairs along length)
    vein_nodes = [0.10, 0.22, 0.36, 0.50, 0.64, 0.77, 0.88]

    # --- A. BUILD LEAF BLADE GRID ---
    grid_verts = []

    for i in range(Nu + 1):
        u = i / Nu

        # Broad ovate envelope: wide lower-middle section, smooth rounded contour, tapering tip
        w_factor = math.sin(math.pi * (u**0.55)) * (1.0 - 0.24 * u)
        w = max(0.001, W * w_factor)

        # Longitudinal arch (gentle curve along main stem-to-tip axis)
        z_long = 0.22 * math.sin(math.pi * u) - 0.09 * u

        row = []
        for j in range(Nv + 1):
            v = -1.0 + 2.0 * (j / Nv)  # Normalized across width (-1 to 1)
            v_abs = abs(v)

            x = u * L + center_offset_x
            y = v * (w / 2.0)

            # Transverse cupping (cupped, shallow spoon shape)
            z_cup = -0.16 * (v**2) * math.sin(math.pi * (u**0.65))

            # Midrib indentation along the top surface
            z_midrib = -0.035 * math.exp(-32.0 * (v**2)) * (1.0 - 0.75 * u)

            # Subtle raised lateral branching veins
            z_vein = 0.0
            for u_v in vein_nodes:
                # Vein curves arch toward the tip as they reach the outer margin
                u_target = u_v + 0.26 * (v_abs**1.15)
                dist = abs(u - u_target)
                if dist < 0.075:
                    intensity = (
                        math.exp(-((dist / 0.024) ** 2))
                        * (1.0 - 0.55 * u)
                        * (v_abs**0.4)
                    )
                    z_vein += 0.011 * intensity

            z = z_long + z_cup + z_midrib + z_vein
            vert = bm.verts.new(Vector((x, y, z)))
            row.append(vert)

        grid_verts.append(row)

    # Connect blade grid faces
    for i in range(Nu):
        for j in range(Nv):
            v1 = grid_verts[i][j]
            v2 = grid_verts[i + 1][j]
            v3 = grid_verts[i + 1][j + 1]
            v4 = grid_verts[i][j + 1]
            bm.faces.new((v1, v2, v3, v4))

    # --- B. BUILD PETIOLE (STEM) ---
    pet_segments = 24
    pet_rings = 14
    pet_len = 0.8
    pet_r_base = 0.048
    pet_r_top = 0.038

    pet_verts = []

    for pi in range(pet_segments + 1):
        pt = pi / pet_segments  # 0 at petiole base, 1 at blade junction
        px = (-pet_len * (1.0 - pt)) + center_offset_x

        # Smooth downward curve for the petiole stem
        pz = -0.15 * ((1.0 - pt) ** 1.4) + (grid_verts[0][Nv // 2].co.z * pt)
        py = 0.0

        # Tapering radius towards junction
        r = pet_r_base * (1.0 - 0.25 * pt)

        ring = []
        for pj in range(pet_rings):
            angle = 2.0 * math.pi * (pj / pet_rings)
            # D-shaped cross section (flatter on top, rounded below)
            r_shape = (
                r * (0.88 + 0.12 * math.sin(angle))
                if math.sin(angle) > 0
                else r
            )
            rx = px
            ry = py + r_shape * math.cos(angle)
            rz = pz + r_shape * math.sin(angle)
            ring.append(bm.verts.new(Vector((rx, ry, rz))))
        pet_verts.append(ring)

    # Connect petiole faces
    for pi in range(pet_segments):
        for pj in range(pet_rings):
            pj_next = (pj + 1) % pet_rings
            pv1 = pet_verts[pi][pj]
            pv2 = pet_verts[pi + 1][pj]
            pv3 = pet_verts[pi + 1][pj_next]
            pv4 = pet_verts[pi][pj_next]
            bm.faces.new((pv1, pv2, pv3, pv4))

    # Cap base of petiole
    bm.faces.new(reversed(pet_verts[0]))

    # --- C. BUILD MAIN CENTRAL MIDRIB (UNDERSIDE VEIN RIDGE) ---
    mr_segments = 48
    mr_rings = 8
    mr_verts = []

    for mi in range(mr_segments + 1):
        mu = mi / mr_segments
        mx = (mu * L * 0.90) + center_offset_x

        # Calculate Z along leaf center
        grid_i = min(int(mu * Nu), Nu)
        center_z = grid_verts[grid_i][Nv // 2].co.z

        # Tapering half-cylinder radius
        mr_r = (0.042 * ((1.0 - mu) ** 0.65)) + 0.006

        ring = []
        for mj in range(mr_rings + 1):
            # Half-circle extending below the underside
            angle = -math.pi * 0.5 + math.pi * (mj / mr_rings)
            my = mr_r * math.sin(angle) * 0.75
            mz = center_z - mr_r * math.cos(angle)
            ring.append(bm.verts.new(Vector((mx, my, mz))))
        mr_verts.append(ring)

    # Connect midrib faces
    for mi in range(mr_segments):
        for mj in range(mr_rings):
            mv1 = mr_verts[mi][mj]
            mv2 = mr_verts[mi + 1][mj]
            mv3 = mr_verts[mi + 1][mj + 1]
            mv4 = mr_verts[mi][mj + 1]
            bm.faces.new((mv1, mv2, mv3, mv4))

    # --- D. CLEANUP AND MODIFIERS ---
    # Weld collapsed apex vertices and seamlessly connect adjacent components
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.014)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    bm.to_mesh(mesh)
    bm.free()

    # Set context and object activation
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Add Solidify Modifier to give realistic organic thickness
    sol_mod = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    sol_mod.thickness = 0.007
    sol_mod.offset = 0.0

    # Add Subdivision Surface Modifier for smooth contour curvature
    sub_mod = obj.modifiers.new(name="Subdivision", type="SUBSURF")
    sub_mod.levels = 2
    sub_mod.render_levels = 2

    # Smooth shading
    bpy.ops.object.shade_smooth()


create_ovate_leaf()
