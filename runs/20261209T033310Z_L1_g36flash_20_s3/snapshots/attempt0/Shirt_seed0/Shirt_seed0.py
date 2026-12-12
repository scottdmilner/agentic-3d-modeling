import bpy
import bmesh
import math
from mathutils import Vector

# Clear default scene objects
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(ignore_global=False)

def create_garment_materials():
    # Primary Blush Pink Fabric
    mat_fabric = bpy.data.materials.new(name="BlushFabric")
    mat_fabric.use_nodes = True
    nodes_f = mat_fabric.node_tree.nodes
    bsdf_f = nodes_f.get("Principled BSDF")
    if bsdf_f:
        bsdf_f.inputs["Base Color"].default_value = (0.91, 0.72, 0.74, 1.0)
        bsdf_f.inputs["Roughness"].default_value = 0.65
        if "Subsurface Weight" in bsdf_f.inputs:
            bsdf_f.inputs["Subsurface Weight"].default_value = 0.12
            if "Subsurface Color" in bsdf_f.inputs:
                bsdf_f.inputs["Subsurface Color"].default_value = (0.95, 0.75, 0.77, 1.0)

    # Dark Patterned Trim Material
    mat_trim = bpy.data.materials.new(name="DarkTrim")
    mat_trim.use_nodes = True
    nodes_t = mat_trim.node_tree.nodes
    bsdf_t = nodes_t.get("Principled BSDF")
    if bsdf_t:
        bsdf_t.inputs["Base Color"].default_value = (0.12, 0.13, 0.18, 1.0)
        bsdf_t.inputs["Roughness"].default_value = 0.45

    # Trim Accent Stripe
    mat_accent = bpy.data.materials.new(name="TrimAccent")
    mat_accent.use_nodes = True
    nodes_a = mat_accent.node_tree.nodes
    bsdf_a = nodes_a.get("Principled BSDF")
    if bsdf_a:
        bsdf_a.inputs["Base Color"].default_value = (0.82, 0.55, 0.58, 1.0)
        bsdf_a.inputs["Roughness"].default_value = 0.50

    return mat_fabric, mat_trim, mat_accent


def build_shirt_model():
    mat_fabric, mat_trim, mat_accent = create_garment_materials()

    mesh = bpy.data.meshes.new("ShirtMesh")
    obj = bpy.data.objects.new("Shirt", mesh)
    bpy.context.collection.objects.link(obj)

    obj.data.materials.append(mat_fabric) # Index 0
    obj.data.materials.append(mat_trim)   # Index 1
    obj.data.materials.append(mat_accent) # Index 2

    bm = bmesh.new()

    # -------------------------------------------------------------
    # 1. Torso Geometry Construction
    # -------------------------------------------------------------
    nx, ny = 40, 48
    y_min, y_max = -0.36, 0.32

    def width_at_y(y):
        t = (y - y_min) / (y_max - y_min)
        if t < 0.15:
            return 0.28 + 0.01 * math.sin(t / 0.15 * math.pi)
        elif t < 0.5:
            factor = (t - 0.15) / 0.35
            return 0.28 - 0.018 * math.sin(factor * math.pi)
        elif t < 0.8:
            factor = (t - 0.5) / 0.3
            return 0.262 + 0.068 * factor
        else:
            factor = (t - 0.8) / 0.2
            return 0.33 + 0.038 * math.sin(factor * math.pi * 0.5)

    def is_in_neck(x, y):
        if y < 0.16:
            return False
        cx = x / 0.115
        cy = (y - 0.32) / 0.155
        return (cx * cx + cy * cy) < 1.0

    def is_in_armhole(x, y):
        if y < 0.12 or y > 0.27:
            return False
        abs_x = abs(x)
        w = width_at_y(y)
        notch = 0.032 * math.sin((y - 0.12) / 0.15 * math.pi)
        return abs_x > (w - notch)

    def get_z_fold(x, y, is_top=True):
        z_base = 0.016 if is_top else 0.003
        rel_x = x / 0.32
        body_curve = (1.0 - rel_x * rel_x) * 0.014
        
        # Soft fabric drapery folds across torso
        f1 = 0.005 * math.sin(14 * x + 10 * y) * math.exp(-((y - 0.02) ** 2) / 0.04)
        f2 = 0.004 * math.cos(20 * x - 15 * y) * math.exp(-((y + 0.20) ** 2) / 0.03)
        f3 = 0.003 * math.sin(26 * x) * max(0.0, (y_min + 0.08 - y) / 0.08)
        
        z = z_base + body_curve + f1 + f2 + f3
        return z if is_top else z * 0.4

    # Front (Top Layer) Grid
    grid_verts_top = {}
    for j in range(ny + 1):
        v_ratio = j / ny
        y = y_min + v_ratio * (y_max - y_min)
        w = width_at_y(y)

        for i in range(nx + 1):
            u_ratio = i / nx
            x = (u_ratio - 0.5) * 2.0 * w

            if is_in_neck(x, y) or is_in_armhole(x, y):
                continue

            z = get_z_fold(x, y, is_top=True)
            grid_verts_top[(i, j)] = bm.verts.new((x, y, z))

    for j in range(ny):
        for i in range(nx):
            v00 = grid_verts_top.get((i, j))
            v10 = grid_verts_top.get((i + 1, j))
            v11 = grid_verts_top.get((i + 1, j + 1))
            v01 = grid_verts_top.get((i, j + 1))

            if v00 and v10 and v11 and v01:
                f = bm.faces.new((v00, v10, v11, v01))
                f.material_index = 0

    # Back (Bottom Layer) Grid
    grid_verts_bot = {}
    for j in range(ny + 1):
        v_ratio = j / ny
        y = y_min + v_ratio * (y_max - y_min)
        w = width_at_y(y)

        for i in range(nx + 1):
            u_ratio = i / nx
            x = (u_ratio - 0.5) * 2.0 * w

            is_back_neck = (y > 0.24) and (((x / 0.115) ** 2 + ((y - 0.32) / 0.09) ** 2) < 1.0)
            if is_back_neck or is_in_armhole(x, y):
                continue

            z = get_z_fold(x, y, is_top=False)
            grid_verts_bot[(i, j)] = bm.verts.new((x, y, z))

    for j in range(ny):
        for i in range(nx):
            v00 = grid_verts_bot.get((i, j))
            v10 = grid_verts_bot.get((i + 1, j))
            v11 = grid_verts_bot.get((i + 1, j + 1))
            v01 = grid_verts_bot.get((i, j + 1))

            if v00 and v10 and v11 and v01:
                f = bm.faces.new((v00, v01, v11, v10))
                f.material_index = 0

    # -------------------------------------------------------------
    # 2. Raised Arms / Sleeves Construction
    # -------------------------------------------------------------
    def build_sleeve(side_sign):
        num_rings = 26
        ring_segments = 16

        # Key control points along sleeve centerline
        # Note higher Z value at mid-sleeve (p1) raising arms off the surface
        p0 = Vector((side_sign * 0.31, 0.20, 0.022)) # Shoulder join
        p1 = Vector((side_sign * 0.56, 0.16, 0.055)) # Mid-sleeve (RAISED)
        p2 = Vector((side_sign * 0.82, 0.10, 0.038)) # Wrist / Cuff end

        def get_spine_pt(t):
            return (1.0 - t)**2 * p0 + 2.0 * (1.0 - t) * t * p1 + t**2 * p2

        def get_spine_tangent(t):
            tangent = 2.0 * (1.0 - t) * (p1 - p0) + 2.0 * t * (p2 - p1)
            return tangent.normalized()

        ring_verts_grid = []

        for r in range(num_rings + 1):
            t = r / num_rings
            pt = get_spine_pt(t)
            tangent = get_spine_tangent(t)

            up = Vector((0, 0, 1))
            normal = tangent.cross(up).normalized()
            binormal = tangent.cross(normal).normalized()

            rad_x = 0.086 - t * 0.030
            rad_z = 0.048 - t * 0.016

            elbow_fold = 0.005 * math.sin(t * math.pi * 7.5) * math.exp(-((t - 0.55) ** 2) / 0.03)

            current_ring = []
            is_cuff = (t >= 0.86)

            for s in range(ring_segments):
                angle = 2.0 * math.pi * s / ring_segments
                
                dx = math.cos(angle) * (rad_x + elbow_fold)
                dz = math.sin(angle) * (rad_z + elbow_fold * 0.5)

                ripple = 0.002 * math.sin(angle * 3.0 + t * 12.0)
                dx += ripple * math.cos(angle)
                dz += ripple * math.sin(angle)

                v_pos = pt + normal * dx + binormal * dz
                v = bm.verts.new(v_pos)
                current_ring.append((v, is_cuff))

            ring_verts_grid.append(current_ring)

        for r in range(num_rings):
            r_curr = ring_verts_grid[r]
            r_next = ring_verts_grid[r + 1]

            for s in range(ring_segments):
                s_next = (s + 1) % ring_segments

                v00, cuff0 = r_curr[s]
                v10, cuff1 = r_curr[s_next]
                v11, cuff2 = r_next[s_next]
                v01, cuff3 = r_next[s]

                f = bm.faces.new((v00, v10, v11, v01))
                if cuff0 and cuff1 and cuff2 and cuff3:
                    f.material_index = 1 # DarkTrim for sleeve cuff
                else:
                    f.material_index = 0 # BlushFabric

    build_sleeve(-1.0) # Left Sleeve
    build_sleeve(1.0)  # Right Sleeve

    # -------------------------------------------------------------
    # 3. Dark Patterned Trim Along Edges (Collar & Bottom Hem)
    # -------------------------------------------------------------
    # Neck Collar Trim Ring
    num_neck_pts = 36
    collar_outer = []
    collar_inner = []
    collar_accent = []

    for i in range(num_neck_pts):
        angle = 2.0 * math.pi * i / num_neck_pts
        cx, cy = 0.0, 0.31

        rx_out, ry_out = 0.125, 0.150
        rx_mid, ry_mid = 0.114, 0.138
        rx_in, ry_in   = 0.102, 0.125

        dip = math.sin(angle) * 0.03 if math.sin(angle) < 0 else 0.0

        xo = cx + math.cos(angle) * rx_out
        yo = cy + math.sin(angle) * ry_out + 0.02 + dip

        xm = cx + math.cos(angle) * rx_mid
        ym = cy + math.sin(angle) * ry_mid + 0.02 + dip

        xi = cx + math.cos(angle) * rx_in
        yi = cy + math.sin(angle) * ry_in + 0.02 + dip

        rib = 0.0018 * math.sin(angle * 48.0)
        zo = 0.024 + rib
        zm = 0.025 + rib
        zi = 0.021 + rib

        collar_outer.append(bm.verts.new((xo, yo, zo)))
        collar_accent.append(bm.verts.new((xm, ym, zm)))
        collar_inner.append(bm.verts.new((xi, yi, zi)))

    for i in range(num_neck_pts):
        i_next = (i + 1) % num_neck_pts

        # Outer band (Dark Trim)
        f1 = bm.faces.new((collar_outer[i], collar_outer[i_next], collar_accent[i_next], collar_accent[i]))
        f1.material_index = 1

        # Inner band (Accent Stripe)
        f2 = bm.faces.new((collar_accent[i], collar_accent[i_next], collar_inner[i_next], collar_inner[i]))
        f2.material_index = 2

    # Bottom Hem Trim Band
    hem_pts = 32
    hem_w = 0.282
    y_hem_top = y_min + 0.035
    y_hem_bot = y_min

    hem_top_verts = []
    hem_bot_verts = []

    for i in range(hem_pts + 1):
        u = i / hem_pts
        x = (u - 0.5) * 2.0 * hem_w
        rib = 0.0015 * math.sin(u * math.pi * 60.0)

        z_top = get_z_fold(x, y_hem_top, True) + 0.002 + rib
        z_bot = get_z_fold(x, y_hem_bot, True) + 0.002 + rib

        hem_top_verts.append(bm.verts.new((x, y_hem_top, z_top)))
        hem_bot_verts.append(bm.verts.new((x, y_hem_bot, z_bot)))

    for i in range(hem_pts):
        vt0 = hem_top_verts[i]
        vt1 = hem_top_verts[i + 1]
        vb1 = hem_bot_verts[i + 1]
        vb0 = hem_bot_verts[i]

        f = bm.faces.new((vt0, vt1, vb1, vb0))
        f.material_index = 1 # DarkTrim

    # Finalize BMesh
    bm.to_mesh(mesh)
    bm.free()

    # Smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Modifiers for fabric thickness and smooth cloth curvature
    mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.003
    mod_solid.offset = -1.0

    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2

    # Orientation: Laid flat on surface, viewed from above at a slight angle
    obj.location = (0, 0, 0)
    obj.rotation_euler = (math.radians(14), math.radians(-4), math.radians(2))

    return obj

shirt = build_shirt_model()
