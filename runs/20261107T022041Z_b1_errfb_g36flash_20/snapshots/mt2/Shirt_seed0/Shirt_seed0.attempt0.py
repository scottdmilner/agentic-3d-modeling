import math
import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)


def create_materials():
    # Light Pink / Blush body fabric
    mat_pink = bpy.data.materials.new(name="Blush_Fabric")
    mat_pink.use_nodes = True
    bsdf = mat_pink.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.92, 0.68, 0.72, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.75
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.05
            bsdf.inputs["Subsurface Radius"].default_value = (
                0.92,
                0.68,
                0.72,
            )

    # Dark Trim material with subtle contrast
    mat_trim = bpy.data.materials.new(name="Dark_Trim")
    mat_trim.use_nodes = True
    bsdf_trim = mat_trim.node_tree.nodes.get("Principled BSDF")
    if bsdf_trim:
        bsdf_trim.inputs["Base Color"].default_value = (0.12, 0.13, 0.16, 1.0)
        bsdf_trim.inputs["Roughness"].default_value = 0.45

    return mat_pink, mat_trim


def build_garment():
    clear_scene()
    mat_pink, mat_trim = create_materials()

    # Create Mesh and Object
    mesh = bpy.data.meshes.new("GarmentMesh")
    obj = bpy.data.objects.new("Shirt_Garment", mesh)
    bpy.context.collection.objects.link(obj)

    # Assign Materials to object
    obj.data.materials.append(mat_pink)  # Index 0: Pink Body
    obj.data.materials.append(mat_trim)  # Index 1: Dark Trim

    bm = bmesh.new()

    # --- 1. TORSO GEOMETRY ---
    y_num = 50
    x_num = 36

    def get_body_width(y):
        if y < -0.78 or y > 0.73:
            return 0.0
        elif y <= -0.2:
            t = (y - (-0.78)) / (0.58)
            return 0.54 - 0.03 * math.sin(t * math.pi)
        elif y <= 0.25:
            t = (y - (-0.2)) / 0.45
            return 0.51 + 0.08 * t
        elif y <= 0.55:
            t = (y - 0.25) / 0.30
            return 0.59 + 0.23 * math.sin(t * math.pi * 0.5)
        else:
            t = (y - 0.55) / 0.18
            return 0.82 - 0.58 * (t**0.85)

    def in_neck_hole(x, y):
        dx = x / 0.22
        dy = (y - 0.60) / 0.13
        return (dx * dx + dy * dy) < 1.0

    grid_verts = {}

    y_coords = [
        -0.78 + (0.73 - (-0.78)) * i / (y_num - 1) for i in range(y_num)
    ]

    for iy, y in enumerate(y_coords):
        width = get_body_width(y)
        if width <= 0.02:
            continue
        for ix in range(x_num):
            u = ix / (x_num - 1)
            x = -width + 2 * width * u

            if in_neck_hole(x, y):
                continue

            # Procedural cloth draping and wrinkles
            rel_x = x / width
            center_bulge = (
                0.032
                * math.cos(rel_x * (math.pi / 2))
                * math.exp(-((y - 0.05) ** 2) / 0.25)
            )
            wrinkle1 = 0.007 * math.sin(x * 14.0 + y * 9.0)
            wrinkle2 = 0.005 * math.cos(x * 22.0 - y * 16.0)
            fold_sag = 0.012 * math.sin(y * 11.0) * (1.0 - rel_x**2)

            z_front = 0.045 + center_bulge + wrinkle1 + wrinkle2 + fold_sag
            z_back = 0.006 + 0.4 * wrinkle1

            # Hem slope towards edges
            if y < -0.70:
                hem_t = (y - (-0.78)) / 0.08
                z_front *= 0.5 + 0.5 * hem_t
                z_back *= 0.5 + 0.5 * hem_t

            v_front = bm.verts.new((x, y, z_front))
            v_back = bm.verts.new((x, y, z_back))

            grid_verts[(iy, ix, "front")] = v_front
            grid_verts[(iy, ix, "back")] = v_back

    # Front & back faces for torso
    for iy in range(y_num - 1):
        for ix in range(x_num - 1):
            vf0 = grid_verts.get((iy, ix, "front"))
            vf1 = grid_verts.get((iy, ix + 1, "front"))
            vf2 = grid_verts.get((iy + 1, ix + 1, "front"))
            vf3 = grid_verts.get((iy + 1, ix, "front"))

            if vf0 and vf1 and vf2 and vf3:
                f = bm.faces.new((vf0, vf1, vf2, vf3))
                f.material_index = 0

            vb0 = grid_verts.get((iy, ix, "back"))
            vb1 = grid_verts.get((iy, ix + 1, "back"))
            vb2 = grid_verts.get((iy + 1, ix + 1, "back"))
            vb3 = grid_verts.get((iy + 1, ix, "back"))

            if vb0 and vb1 and vb2 and vb3:
                f = bm.faces.new((vb3, vb2, vb1, vb0))
                f.material_index = 0

    # Side seam connections
    for iy in range(y_num - 1):
        vf_l0 = grid_verts.get((iy, 0, "front"))
        vb_l0 = grid_verts.get((iy, 0, "back"))
        vf_l1 = grid_verts.get((iy + 1, 0, "front"))
        vb_l1 = grid_verts.get((iy + 1, 0, "back"))
        if vf_l0 and vb_l0 and vf_l1 and vb_l1:
            f = bm.faces.new((vf_l0, vf_l1, vb_l1, vb_l0))
            f.material_index = 0

        vf_r0 = grid_verts.get((iy, x_num - 1, "front"))
        vb_r0 = grid_verts.get((iy, x_num - 1, "back"))
        vf_r1 = grid_verts.get((iy + 1, x_num - 1, "front"))
        vb_r1 = grid_verts.get((iy + 1, x_num - 1, "back"))
        if vf_r0 and vb_r0 and vf_r1 and vb_r1:
            f = bm.faces.new((vf_r0, vb_r0, vb_r1, vf_r1))
            f.material_index = 0

    # --- 2. BOTTOM HEM TRIM (Dark Patterned Border) ---
    hem_y_end = -0.83
    for ix in range(x_num - 1):
        vf_bottom0 = grid_verts.get((0, ix, "front"))
        vf_bottom1 = grid_verts.get((0, ix + 1, "front"))
        vb_bottom0 = grid_verts.get((0, ix, "back"))
        vb_bottom1 = grid_verts.get((0, ix + 1, "back"))

        if vf_bottom0 and vf_bottom1 and vb_bottom0 and vb_bottom1:
            x0 = vf_bottom0.co.x
            x1 = vf_bottom1.co.x

            vt0_f = bm.verts.new((x0, hem_y_end, 0.02))
            vt1_f = bm.verts.new((x1, hem_y_end, 0.02))
            vt0_b = bm.verts.new((x0, hem_y_end, 0.003))
            vt1_b = bm.verts.new((x1, hem_y_end, 0.003))

            f_front = bm.faces.new((vf_bottom0, vf_bottom1, vt1_f, vt0_f))
            f_back = bm.faces.new((vb_bottom1, vb_bottom0, vt0_b, vt1_b))
            f_bottom = bm.faces.new((vt0_f, vt1_f, vt1_b, vt0_b))

            f_front.material_index = 1
            f_back.material_index = 1
            f_bottom.material_index = 1

    # --- 3. SLEEVES GEOMETRY (RAISED FROM BODY SURFACE) ---
    def build_sleeve(side):
        num_len = 28
        num_rad = 18

        # Origin overlapping shoulder, extending outward and slightly raised in Z
        p_start = Vector((0.55 * side, 0.46, 0.075))
        p_end = Vector((1.55 * side, 0.12, 0.11))

        dir_vec = (p_end - p_start).normalized()
        perp_vec = Vector((-dir_vec.y, dir_vec.x, 0.0)).normalized()
        up_vec = Vector((0.0, 0.0, 1.0))

        sleeve_grid = []

        for i in range(num_len):
            t = i / (num_len - 1)
            pos = p_start.lerp(p_end, t)

            # Arc up slightly along arm length for natural flat-lay layering
            pos.z += 0.035 * math.sin(t * math.pi)

            rx = 0.16 - 0.05 * t
            rz = 0.055 - 0.015 * t

            w1 = 0.009 * math.sin(t * 22.0) * math.sin(t * math.pi)
            w2 = 0.006 * math.cos(t * 35.0)

            ring = []
            for j in range(num_rad):
                angle = 2.0 * math.pi * j / num_rad
                ca = math.cos(angle)
                sa = math.sin(angle)

                curr_rx = rx + w1 * ca
                curr_rz = rz + (w1 + w2) * sa

                offset = perp_vec * (ca * curr_rx) + up_vec * (sa * curr_rz)
                v_pos = pos + offset

                if v_pos.z < 0.02:
                    v_pos.z = 0.02

                v = bm.verts.new(v_pos)
                ring.append(v)
            sleeve_grid.append(ring)

        # Build sleeve tube faces
        for i in range(num_len - 1):
            is_cuff = i >= (num_len - 4)  # Wrist cuff trim
            mat_idx = 1 if is_cuff else 0

            for j in range(num_rad):
                jn = (j + 1) % num_rad
                v0 = sleeve_grid[i][j]
                v1 = sleeve_grid[i][jn]
                v2 = sleeve_grid[i + 1][jn]
                v3 = sleeve_grid[i + 1][j]

                if side > 0:
                    f = bm.faces.new((v0, v3, v2, v1))
                else:
                    f = bm.faces.new((v0, v1, v2, v3))
                f.material_index = mat_idx

        # Close the wrist cuff end opening with dark trim cap
        cuff_ring = sleeve_grid[-1]
        cuff_center_pos = p_end + Vector((0, 0, 0.01))
        v_center = bm.verts.new(cuff_center_pos)
        for j in range(num_rad):
            jn = (j + 1) % num_rad
            if side > 0:
                f = bm.faces.new((cuff_ring[j], cuff_ring[jn], v_center))
            else:
                f = bm.faces.new((cuff_ring[j], v_center, cuff_ring[jn]))
            f.material_index = 1

    build_sleeve(1.0)  # Right sleeve
    build_sleeve(-1.0)  # Left sleeve

    # --- 4. NECK COLLAR TRIM (DARK RIBBED BAND) ---
    collar_segments = 40
    collar_width = 0.04
    collar_height = 0.025

    inner_ring = []
    outer_ring = []

    for i in range(collar_segments):
        angle = 2.0 * math.pi * i / collar_segments
        ca = math.cos(angle)
        sa = math.sin(angle)

        x_in = 0.205 * ca
        y_in = 0.60 + 0.125 * sa
        z_in = 0.045 + 0.005 * sa

        x_out = (0.205 + collar_width) * ca
        y_out = 0.60 + (0.125 + collar_width) * sa
        z_out = z_in + collar_height

        v_in = bm.verts.new((x_in, y_in, z_in))
        v_out = bm.verts.new((x_out, y_out, z_out))

        inner_ring.append(v_in)
        outer_ring.append(v_out)

    for i in range(collar_segments):
        inext = (i + 1) % collar_segments
        v_in0 = inner_ring[i]
        v_in1 = inner_ring[inext]
        v_out0 = outer_ring[i]
        v_out1 = outer_ring[inext]

        f_top = bm.faces.new((v_in0, v_in1, v_out1, v_out0))
        f_top.material_index = 1

        v_in0_down = bm.verts.new((v_in0.co.x, v_in0.co.y, v_in0.co.z - 0.02))
        v_in1_down = bm.verts.new((v_in1.co.x, v_in1.co.y, v_in1.co.z - 0.02))
        f_inner = bm.faces.new((v_in0, v_in0_down, v_in1_down, v_in1))
        f_inner.material_index = 1

    # --- 5. SHOULDER PIPING / TRIM STRIPS ---
    for side in [1.0, -1.0]:
        piping_verts_top = []
        piping_verts_bot = []
        steps = 12

        p1 = Vector((0.21 * side, 0.68, 0.052))
        p2 = Vector((0.72 * side, 0.52, 0.075))

        for k in range(steps):
            t = k / (steps - 1)
            pt = p1.lerp(p2, t)
            pt.z += 0.005 * math.sin(t * math.pi)

            vt = bm.verts.new(pt + Vector((0, 0.012, 0.006)))
            vb = bm.verts.new(pt - Vector((0, 0.012, -0.006)))

            piping_verts_top.append(vt)
            piping_verts_bot.append(vb)

        for k in range(steps - 1):
            f_pipe = bm.faces.new(
                (
                    piping_verts_top[k],
                    piping_verts_top[k + 1],
                    piping_verts_bot[k + 1],
                    piping_verts_bot[k],
                )
            )
            f_pipe.material_index = 1

    # Finalize BMesh
    bm.to_mesh(mesh)
    bm.free()

    # Apply smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision & Solidify modifiers for realistic smooth cloth texture
    subd = obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subd.render_levels = 2
    subd.levels = 2

    sol = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    sol.thickness = 0.003
    sol.offset = 0

    return obj


# Generate garment model
garment_obj = build_garment()
