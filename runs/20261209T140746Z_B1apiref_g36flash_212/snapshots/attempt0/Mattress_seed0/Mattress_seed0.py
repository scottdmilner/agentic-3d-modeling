import bpy
import bmesh
import math
import numpy as np
from mathutils import Vector

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_mint_material():
    mat = bpy.data.materials.new(name="MintGreenFabric")
    nodes = mat.node_tree.nodes
    principled = None
    for n in nodes:
        if n.type == 'BSDF_PRINCIPLED':
            principled = n
            break
    if principled:
        # Light mint-green coloring
        principled.inputs["Base Color"].default_value = (0.68, 0.90, 0.82, 1.0)
        principled.inputs["Roughness"].default_value = 0.55
    return mat

def get_tuft_points(W, L, sx=0.22, sy=0.22):
    tuft_points = []
    max_tx = W / 2.0 - 0.16
    max_ty = L / 2.0 - 0.16
    ny_range = int(np.ceil(L / sy))
    nx_range = int(np.ceil(W / sx))
    
    for j in range(-ny_range, ny_range + 1):
        yt = j * sy
        if abs(yt) > max_ty:
            continue
        x_off = 0.5 * sx if (j % 2 != 0) else 0.0
        for i in range(-nx_range, nx_range + 1):
            xt = i * sx + x_off
            if abs(xt) <= max_tx:
                tuft_points.append((xt, yt))
    return np.array(tuft_points) if len(tuft_points) > 0 else np.zeros((0, 2))

def map_mattress_point(u, v, w, W, L, H, Rc, Rz, tuft_arr):
    x_raw = u * (W / 2.0)
    y_raw = v * (L / 2.0)
    z_raw = w * (H / 2.0)
    
    # 1. Corner rounding in XY plane
    W_in = W / 2.0 - Rc
    L_in = L / 2.0 - Rc
    cx = max(-W_in, min(W_in, x_raw))
    cy = max(-L_in, min(L_in, y_raw))
    ox = x_raw - cx
    oy = y_raw - cy
    dist = math.hypot(ox, oy)
    
    if dist > 1e-6:
        max_c = max(abs(ox), abs(oy))
        scale = max_c / dist
        x_base = cx + ox * scale
        y_base = cy + oy * scale
    else:
        x_base = x_raw
        y_base = y_raw
        
    # 2. Z edge rounding near outer edges
    d_border = min(W / 2.0 - abs(x_raw), L / 2.0 - abs(y_raw))
    z_base = z_raw
    if 0 <= d_border < Rz:
        tau = 1.0 - (d_border / Rz)
        dz_edge = Rz * (1.0 - math.sqrt(max(0.0, 1.0 - tau * tau)))
        if w > 0:
            z_base = (H / 2.0) - dz_edge * w
        elif w < 0:
            z_base = - (H / 2.0) + dz_edge * abs(w)
            
    # 3. Side wall subtle horizontal pillowing
    wall_factor = max(abs(u)**8, abs(v)**8)
    if wall_factor > 0.1 and abs(w) < 0.95:
        bulge = 0.007 * (math.sin(math.pi * (w + 1.0) / 2.0))**2
        norm_len = max(1e-5, math.hypot(x_base, y_base))
        x_base += (x_base / norm_len) * bulge * wall_factor
        y_base += (y_base / norm_len) * bulge * wall_factor
        
    # 4. Tufting deformation on Top and Bottom surfaces
    top_bot_weight = max(0.0, (abs(w) - 0.4) / 0.6)
    
    if len(tuft_arr) > 0 and top_bot_weight > 0:
        dxs = tuft_arr[:, 0] - x_base
        dys = tuft_arr[:, 1] - y_base
        dists_sq = dxs**2 + dys**2
        min_idx = int(np.argmin(dists_sq))
        d_tuft = float(math.sqrt(dists_sq[min_idx]))
        
        dip_depth = 0.034
        dip = -dip_depth * math.exp(- (d_tuft / 0.046)**2)
        
        puff_amp = 0.015
        puff = puff_amp * (math.sin(min(math.pi, math.pi * d_tuft / 0.16)))**2
        
        fade = max(0.0, min(1.0, (d_border - 0.05) / 0.12))
        total_disp = (dip + puff) * fade * top_bot_weight
        
        if w > 0:
            z_base += total_disp
        else:
            z_base -= total_disp
            
    return Vector((x_base, y_base, z_base))

def build_mattress_body(bm, W, L, H, Rc, Rz, tuft_arr, Nx=65, Ny=81, Nz=17):
    grid = {}
    for i in range(Nx):
        u = -1.0 + 2.0 * i / (Nx - 1)
        for j in range(Ny):
            v = -1.0 + 2.0 * j / (Ny - 1)
            for k in range(Nz):
                w = -1.0 + 2.0 * k / (Nz - 1)
                if i == 0 or i == Nx - 1 or j == 0 or j == Ny - 1 or k == 0 or k == Nz - 1:
                    pos = map_mattress_point(u, v, w, W, L, H, Rc, Rz, tuft_arr)
                    grid[(i, j, k)] = bm.verts.new(pos)

    # Top face
    k = Nz - 1
    for i in range(Nx - 1):
        for j in range(Ny - 1):
            v0, v1 = grid[(i, j, k)], grid[(i + 1, j, k)]
            v2, v3 = grid[(i + 1, j + 1, k)], grid[(i, j + 1, k)]
            bm.faces.new((v0, v1, v2, v3))

    # Bottom face
    k = 0
    for i in range(Nx - 1):
        for j in range(Ny - 1):
            v0, v1 = grid[(i, j, k)], grid[(i, j + 1, k)]
            v2, v3 = grid[(i + 1, j + 1, k)], grid[(i + 1, j, k)]
            bm.faces.new((v0, v1, v2, v3))

    # Front face
    j = 0
    for i in range(Nx - 1):
        for k in range(Nz - 1):
            v0, v1 = grid[(i, j, k)], grid[(i + 1, j, k)]
            v2, v3 = grid[(i + 1, j, k + 1)], grid[(i, j, k + 1)]
            bm.faces.new((v0, v1, v2, v3))

    # Back face
    j = Ny - 1
    for i in range(Nx - 1):
        for k in range(Nz - 1):
            v0, v1 = grid[(i, j, k)], grid[(i, j, k + 1)]
            v2, v3 = grid[(i + 1, j, k + 1)], grid[(i + 1, j, k)]
            bm.faces.new((v0, v1, v2, v3))

    # Left face
    i = 0
    for j in range(Ny - 1):
        for k in range(Nz - 1):
            v0, v1 = grid[(i, j, k)], grid[(i, j, k + 1)]
            v2, v3 = grid[(i, j + 1, k + 1)], grid[(i, j + 1, k)]
            bm.faces.new((v0, v1, v2, v3))

    # Right face
    i = Nx - 1
    for j in range(Ny - 1):
        for k in range(Nz - 1):
            v0, v1 = grid[(i, j, k)], grid[(i, j + 1, k)]
            v2, v3 = grid[(i, j + 1, k + 1)], grid[(i, j, k + 1)]
            bm.faces.new((v0, v1, v2, v3))

def get_rounded_rect_path_point(s_norm, W, L, Rc):
    W_in = W / 2.0 - Rc
    L_in = L / 2.0 - Rc
    L_str_x = W - 2.0 * Rc
    L_str_y = L - 2.0 * Rc
    L_arc = (math.pi / 2.0) * Rc
    P = 2.0 * L_str_x + 2.0 * L_str_y + 4.0 * L_arc
    
    s = s_norm * P
    s1 = L_str_x
    s2 = s1 + L_arc
    s3 = s2 + L_str_y
    s4 = s3 + L_arc
    s5 = s4 + L_str_x
    s6 = s5 + L_arc
    s7 = s6 + L_str_y
    
    if s <= s1:
        d = s
        return Vector((W_in - d, L / 2.0))
    elif s <= s2:
        d = s - s1
        ang = (math.pi / 2.0) + (d / Rc)
        return Vector((-W_in + Rc * math.cos(ang), L_in + Rc * math.sin(ang)))
    elif s <= s3:
        d = s - s2
        return Vector((-W / 2.0, L_in - d))
    elif s <= s4:
        d = s - s3
        ang = math.pi + (d / Rc)
        return Vector((-W_in + Rc * math.cos(ang), -L_in + Rc * math.sin(ang)))
    elif s <= s5:
        d = s - s4
        return Vector((-W_in + d, -L / 2.0))
    elif s <= s6:
        d = s - s5
        ang = (1.5 * math.pi) + (d / Rc)
        return Vector((W_in + Rc * math.cos(ang), -L_in + Rc * math.sin(ang)))
    elif s <= s7:
        d = s - s6
        return Vector((W / 2.0, -L_in + d))
    else:
        d = s - s7
        ang = d / Rc
        return Vector((W_in + Rc * math.cos(ang), L_in + Rc * math.sin(ang)))

def add_piping_bead(bm, W, L, Rc, z_height, r_pipe=0.011, num_path=160, num_circle=10):
    circle_rings = []
    
    for i in range(num_path):
        s_mid = i / num_path
        s_prev = (i - 0.5) / num_path
        s_next = (i + 0.5) / num_path
        
        p_mid = get_rounded_rect_path_point(s_mid, W, L, Rc)
        p_prev = get_rounded_rect_path_point(s_prev, W, L, Rc)
        p_next = get_rounded_rect_path_point(s_next, W, L, Rc)
        
        tangent_2d = (p_next - p_prev).normalized()
        normal_2d = Vector((-tangent_2d.y, tangent_2d.x))
        
        center = Vector((p_mid.x, p_mid.y, z_height))
        N = Vector((normal_2d.x, normal_2d.y, 0.0))
        B = Vector((0.0, 0.0, 1.0))
        
        ring = []
        for k in range(num_circle):
            ang = 2.0 * math.pi * k / num_circle
            v_pos = center + r_pipe * (math.cos(ang) * N + math.sin(ang) * B)
            ring.append(bm.verts.new(v_pos))
        circle_rings.append(ring)
        
    for i in range(num_path):
        i_next = (i + 1) % num_path
        r1 = circle_rings[i]
        r2 = circle_rings[i_next]
        for k in range(num_circle):
            k_next = (k + 1) % num_circle
            bm.faces.new((r1[k], r1[k_next], r2[k_next], r2[k]))

def add_tuft_buttons(bm, tuft_arr, W, L, H, Rc, Rz, radius=0.013, height=0.006, segments=12):
    for pt in tuft_arr:
        xt, yt = float(pt[0]), float(pt[1])
        
        # Top button
        pos_top = map_mattress_point(xt / (W / 2.0), yt / (L / 2.0), 1.0, W, L, H, Rc, Rz, tuft_arr)
        add_single_button(bm, pos_top, Vector((0, 0, 1)), radius, height, segments)
        
        # Bottom button
        pos_bot = map_mattress_point(xt / (W / 2.0), yt / (L / 2.0), -1.0, W, L, H, Rc, Rz, tuft_arr)
        add_single_button(bm, pos_bot, Vector((0, 0, -1)), radius, height, segments)

def add_single_button(bm, pos, up_dir, radius, height, segments):
    up = up_dir.normalized()
    ref = Vector((1, 0, 0)) if abs(up.z) < 0.9 else Vector((0, 1, 0))
    tangent = up.cross(ref).normalized()
    binormal = up.cross(tangent).normalized()
    
    base_verts = []
    top_verts = []
    
    for i in range(segments):
        ang = 2.0 * math.pi * i / segments
        ca, sa = math.cos(ang), math.sin(ang)
        dir_vec = ca * tangent + sa * binormal
        
        p_base = pos + dir_vec * radius
        base_verts.append(bm.verts.new(p_base))
        
        p_top = pos + dir_vec * (radius * 0.8) + up * height
        top_verts.append(bm.verts.new(p_top))
        
    v_center = bm.verts.new(pos + up * (height * 0.4))
    
    for i in range(segments):
        i_next = (i + 1) % segments
        bm.faces.new((base_verts[i], base_verts[i_next], top_verts[i_next], top_verts[i]))
        bm.faces.new((top_verts[i], top_verts[i_next], v_center))

def add_side_handles(bm, W, L, H):
    handle_y_centers = [-0.45, 0.45]
    side_signs = [-1.0, 1.0]
    
    for sign in side_signs:
        x_base = sign * (W / 2.0)
        for yc in handle_y_centers:
            # End patches (stitching tabs)
            for y_patch in [yc - 0.09, yc + 0.09]:
                add_box_patch(bm, center=Vector((x_base + sign * 0.002, y_patch, 0.0)),
                              size=Vector((0.006, 0.045, 0.055)))
                
            # Curved handle strap
            n_y, n_z = 14, 4
            strap_grid = []
            for j in range(n_z):
                z_val = -0.02 + 0.04 * j / (n_z - 1)
                row = []
                for i in range(n_y):
                    t_y = i / (n_y - 1)
                    y_val = (yc - 0.09) + 0.18 * t_y
                    loop_out = 0.032 * (math.sin(math.pi * t_y))**2
                    x_val = x_base + sign * (0.004 + loop_out)
                    row.append(bm.verts.new(Vector((x_val, y_val, z_val))))
                strap_grid.append(row)
                
            for j in range(n_z - 1):
                for i in range(n_y - 1):
                    v0 = strap_grid[j][i]
                    v1 = strap_grid[j][i + 1]
                    v2 = strap_grid[j + 1][i + 1]
                    v3 = strap_grid[j + 1][i]
                    bm.faces.new((v0, v1, v2, v3))

def add_box_patch(bm, center, size):
    hx, hy, hz = size.x / 2.0, size.y / 2.0, size.z / 2.0
    v0 = bm.verts.new(center + Vector((-hx, -hy, -hz)))
    v1 = bm.verts.new(center + Vector((hx, -hy, -hz)))
    v2 = bm.verts.new(center + Vector((hx, hy, -hz)))
    v3 = bm.verts.new(center + Vector((-hx, hy, -hz)))
    v4 = bm.verts.new(center + Vector((-hx, -hy, hz)))
    v5 = bm.verts.new(center + Vector((hx, -hy, hz)))
    v6 = bm.verts.new(center + Vector((hx, hy, hz)))
    v7 = bm.verts.new(center + Vector((-hx, hy, hz)))
    
    bm.faces.new((v0, v3, v2, v1)) # bottom
    bm.faces.new((v4, v5, v6, v7)) # top
    bm.faces.new((v0, v1, v5, v4)) # front
    bm.faces.new((v2, v3, v7, v6)) # back
    bm.faces.new((v0, v4, v7, v3)) # left
    bm.faces.new((v1, v2, v6, v5)) # right

def generate_mattress():
    clear_scene()
    
    # Dimensions
    W, L, H = 1.6, 2.0, 0.32
    Rc, Rz = 0.14, 0.04
    
    tuft_arr = get_tuft_points(W, L, sx=0.22, sy=0.22)
    
    bm = bmesh.new()
    
    # 1. Main Tufted Mattress Slab
    build_mattress_body(bm, W, L, H, Rc, Rz, tuft_arr, Nx=65, Ny=81, Nz=17)
    
    # 2. Top & Bottom Perimeter Piping Beads
    add_piping_bead(bm, W, L, Rc, z_height=(H / 2.0 - 0.012), r_pipe=0.011, num_path=160, num_circle=10)
    add_piping_bead(bm, W, L, Rc, z_height=(-H / 2.0 + 0.012), r_pipe=0.011, num_path=160, num_circle=10)
    
    # 3. Mid-side Accent Tape / Seam Cord
    add_piping_bead(bm, W, L, Rc, z_height=0.0, r_pipe=0.007, num_path=160, num_circle=8)
    
    # 4. Tufting Buttons
    add_tuft_buttons(bm, tuft_arr, W, L, H, Rc, Rz, radius=0.013, height=0.006, segments=12)
    
    # 5. Side Fabric Handles
    add_side_handles(bm, W, L, H)
    
    # Smooth shading across all faces
    for f in bm.faces:
        f.smooth = True
        
    mesh = bpy.data.meshes.new("MattressMesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    
    obj = bpy.data.objects.new("Mattress", mesh)
    bpy.context.collection.objects.link(obj)
    
    mat = create_mint_material()
    obj.data.materials.append(mat)
    
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

generate_mattress()
