import bpy
import bmesh
import math

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for collection in (bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.images):
        for item in list(collection):
            collection.remove(item)

def get_torso_z(x, y):
    # Fabric volume laid on surface
    r_sq = (x / 0.25)**2 + ((y + 0.1) / 0.38)**2
    z = max(0.002, 0.016 * (1.0 - min(1.0, r_sq)))
    # Cloth drape folds and natural wrinkles
    z += 0.0035 * math.sin(x * 22.0 + y * 14.0)
    z += 0.0025 * math.cos(x * 36.0 - y * 20.0)
    z += 0.0020 * math.sin(y * 26.0)
    return z

def create_garment():
    clear_scene()

    bm = bmesh.new()

    # Grid parameters for main torso mesh
    cols = 24
    rows = 32
    armpit_row = 14

    y_bottom = -0.42
    y_armpit = 0.02
    y_top = 0.24

    neck_cx, neck_cy = 0.0, 0.13
    neck_rx, neck_ry = 0.088, 0.062

    torso_verts = [[None for _ in range(rows + 1)] for _ in range(cols + 1)]

    # --- 1. TORSO VERTICES ---
    for i in range(cols + 1):
        u = i / cols  # 0 to 1 across width
        
        for j in range(rows + 1):
            if j <= armpit_row:
                t_low = j / armpit_row
                y = y_bottom + t_low * (y_armpit - y_bottom)
                # Tailored body shape: waist taper
                x_half = 0.22 - 0.015 * math.sin(t_low * math.pi)
            else:
                t_up = (j - armpit_row) / (rows - armpit_row)
                y = y_armpit + t_up * (y_top - y_armpit)
                # Armhole tailored contour expanding out to shoulders
                x_half = 0.21 + 0.065 * (t_up**1.3)
                # Natural downward shoulder slope toward arm sockets
                shoulder_drop = 0.06 * (t_up**1.5) * ((2.0 * abs(u - 0.5))**2)
                y -= shoulder_drop

            x = (u - 0.5) * 2.0 * x_half

            # Smooth neck opening cutout boundary processing
            neck_val = ((x - neck_cx) / neck_rx)**2 + ((y - neck_cy) / neck_ry)**2
            if neck_val < 0.82:
                # Fully inside neck hole
                continue
            elif neck_val < 1.25:
                # Project edge vertices smoothly onto the neck ellipse boundary
                ang = math.atan2(y - neck_cy, x - neck_cx)
                x_proj = neck_cx + neck_rx * math.cos(ang)
                y_proj = neck_cy + neck_ry * math.sin(ang)
                factor = (neck_val - 0.82) / 0.43
                x = x_proj * (1.0 - factor) + x * factor
                y = y_proj * (1.0 - factor) + y * factor

            z = get_torso_z(x, y)
            torso_verts[i][j] = bm.verts.new((x, y, z))

    # --- 2. TORSO FACES ---
    for i in range(cols):
        for j in range(rows):
            v00 = torso_verts[i][j]
            v10 = torso_verts[i+1][j]
            v11 = torso_verts[i+1][j+1]
            v01 = torso_verts[i][j+1]

            if v00 and v10 and v11 and v01:
                f = bm.faces.new((v00, v10, v11, v01))
                f.smooth = True
            elif v00 or v10 or v11 or v01:
                # Fill edge transition triangles along neck opening curve
                valid = [v for v in (v00, v10, v11, v01) if v is not None]
                if len(valid) == 3:
                    f = bm.faces.new(valid)
                    f.smooth = True

    # --- 3. SLEEVES (CONTINUOUSLY ATTACHED TO TORSO ARMHOLES) ---
    s_cols = 16
    s_rows = rows - armpit_row

    def build_sleeve(side_sign):
        # Grid sharing armhole seam vertices directly with torso
        slv_verts = [[None for _ in range(s_rows + 1)] for _ in range(s_cols + 1)]

        # Attach sleeve root directly to outer edge of torso grid at armhole
        seam_col = 0 if side_sign < 0 else cols
        for j_slv in range(s_rows + 1):
            j_torso = armpit_row + j_slv
            slv_verts[0][j_slv] = torso_verts[seam_col][j_torso]

        # Extend sleeve outward to cuff
        for k in range(1, s_cols + 1):
            t = k / s_cols  # 0 at shoulder seam, 1 at cuff
            
            cuff_x = side_sign * 0.63
            cuff_y_mid = -0.06
            cuff_half_w = 0.115

            for j_slv in range(s_rows + 1):
                v_slv = j_slv / s_rows
                
                # Get root point on shoulder seam
                root_v = slv_verts[0][j_slv]
                rx_p, ry_p, rz_p = root_v.co.x, root_v.co.y, root_v.co.z

                # Target cuff point
                cx_p = cuff_x
                cy_p = cuff_y_mid + (v_slv - 0.5) * 2.0 * cuff_half_w
                cz_p = 0.012

                # Interpolated sleeve path
                x = rx_p + t * (cx_p - rx_p)
                y = ry_p + t * (cy_p - ry_p)

                # Arms raised from surface: smooth vertical lift profile along sleeve
                lift = 0.042 * math.sin(t * math.pi)
                arch = 0.014 * math.sin(v_slv * math.pi)
                sleeve_wrinkle = 0.003 * math.sin(t * 26.0 + v_slv * 10.0) + 0.002 * math.cos(t * 40.0)

                z = rz_p + t * (cz_p - rz_p) + lift + arch + sleeve_wrinkle
                slv_verts[k][j_slv] = bm.verts.new((x, y, z))

        # Build quad mesh for sleeve
        for k in range(s_cols):
            for j_slv in range(s_rows):
                v00 = slv_verts[k][j_slv]
                v10 = slv_verts[k+1][j_slv]
                v11 = slv_verts[k+1][j_slv+1]
                v01 = slv_verts[k][j_slv+1]

                if v00 and v10 and v11 and v01:
                    if side_sign < 0:
                        f = bm.faces.new((v00, v01, v11, v10))
                    else:
                        f = bm.faces.new((v00, v10, v11, v01))
                    f.smooth = True

    build_sleeve(-1.0)
    build_sleeve(1.0)

    # --- 4. RAISED RIBBED COLLAR TRIM ---
    collar_segs = 36
    c_w = 0.018
    v_inner = []
    v_outer = []

    for k in range(collar_segs):
        ang = (k / collar_segs) * 2.0 * math.pi
        ca, sa = math.cos(ang), math.sin(ang)

        xi = neck_cx + (neck_rx - 0.004) * ca
        yi = neck_cy + (neck_ry - 0.004) * sa
        zi = get_torso_z(xi, yi) + 0.006

        xo = neck_cx + (neck_rx + c_w) * ca
        yo = neck_cy + (neck_ry + c_w) * sa
        zo = get_torso_z(xo, yo) + 0.004

        v_inner.append(bm.verts.new((xi, yi, zi)))
        v_outer.append(bm.verts.new((xo, yo, zo)))

    for k in range(collar_segs):
        kn = (k + 1) % collar_segs
        vi0, vi1 = v_inner[k], v_inner[kn]
        vo0, vo1 = v_outer[k], v_outer[kn]
        f = bm.faces.new((vi0, vi1, vo1, vo0))
        f.smooth = True

    # Weld touch points and re-orient face normals cleanly
    bmesh.ops.find_doubles(bm, verts=bm.verts, dist=0.006)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Garment_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Shirt_Garment", mesh)
    bpy.context.collection.objects.link(obj)

    # Solidify modifier for realistic fabric thickness
    mod_sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.003
    mod_sol.offset = -1.0

    # Subsurf modifier for soft continuous curve contours
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2

    obj.location = (0, 0, 0)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

if __name__ == "__main__":
    create_garment()