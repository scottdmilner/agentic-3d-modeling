import bpy
import bmesh
import math
import mathutils
import numpy as np
from mathutils import Vector

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def get_cover_profiles():
    x_top = [0.082, 0.070, 0.067, 0.064, 0.061, -0.037, -0.040, -0.043, -0.046, -0.057, -0.061, -0.066]
    
    z_to = 0.0380
    z_ti = 0.0352
    z_bo = 0.0000
    z_bi = 0.0028
    
    outer_pts = []
    inner_pts = []
    
    for x in x_top:
        z_o = z_to
        z_i = z_ti
        meta = {'type': 'top'}
        if abs(x - (-0.061)) < 1e-4:
            z_o = z_to - 0.0015
            meta['type'] = 'hinge'
        elif x in (0.067, 0.064, -0.040, -0.043):
            meta['type'] = 'emboss_x'
        outer_pts.append((x, z_o, meta))
        inner_pts.append((x, z_i, {'type': 'inner'}))
        
    n_spine = 12
    xc, zc = -0.066, 0.019
    rx_out, rz_out = 0.019, 0.019
    rx_in, rz_in = 0.0162, 0.0162
    
    for i in range(1, n_spine):
        ang = math.pi / 2.0 - i * (math.pi / n_spine)
        px_o = xc - rx_out * math.cos(ang)
        pz_o = zc + rz_out * math.sin(ang)
        px_i = xc - rx_in * math.cos(ang)
        pz_i = zc + rz_in * math.sin(ang)
        
        outer_pts.append((px_o, pz_o, {'type': 'spine_outer', 'ang': ang}))
        inner_pts.append((px_i, pz_i, {'type': 'spine_inner'}))
        
    x_bot = [-0.066, -0.061, -0.057, -0.046, -0.043, -0.040, -0.037, 0.061, 0.064, 0.067, 0.070, 0.082]
    for x in x_bot:
        z_o = z_bo
        z_i = z_bi
        meta = {'type': 'bot'}
        if abs(x - (-0.061)) < 1e-4:
            z_o = z_bo + 0.0015
            meta['type'] = 'hinge'
        outer_pts.append((x, z_o, meta))
        inner_pts.append((x, z_i, {'type': 'inner'}))
        
    return outer_pts, inner_pts

def create_book_cover_bmesh():
    bm = bmesh.new()
    outer_pts, inner_pts = get_cover_profiles()
    
    y_min, y_max = -0.124, 0.124
    y_base = np.linspace(y_min, y_max, 65)
    
    y_hubs = [-0.085, -0.042, 0.0, 0.042, 0.085]
    hub_w = 0.005
    
    y_panel_min, y_panel_max = -0.098, 0.098
    y_panel_g1_min, y_panel_g1_max = -0.098, -0.092
    y_panel_g2_min, y_panel_g2_max = 0.092, 0.098
    
    extra_ys = []
    for yh in y_hubs:
        extra_ys.extend([yh - hub_w, yh, yh + hub_w])
    extra_ys.extend([-0.121, 0.121, y_panel_min, y_panel_max, y_panel_g1_min, y_panel_g1_max, y_panel_g2_min, y_panel_g2_max])
    
    all_ys = sorted(list(set(np.round(np.concatenate([y_base, extra_ys]), 5))))
    
    z_to = 0.0380
    grid_outer = []
    grid_inner = []
    
    for y in all_ys:
        row_out = []
        row_in = []
        in_hub = False
        hub_factor = 0.0
        for yh in y_hubs:
            if abs(y - yh) <= hub_w:
                in_hub = True
                hub_factor = math.cos((y - yh) / hub_w * (math.pi / 2.0))
                break
                
        in_panel_y_groove = (y_panel_g1_min <= y <= y_panel_g1_max) or (y_panel_g2_min <= y <= y_panel_g2_max)
        in_panel_y_span = (y_panel_min <= y <= y_panel_max)
        
        for (px, pz, meta) in outer_pts:
            x_final, z_final = px, pz
            p_type = meta.get('type', '')
            
            if p_type == 'spine_outer' and in_hub:
                ang = meta['ang']
                rib_disp = 0.0018 * hub_factor
                x_final -= rib_disp * math.cos(ang)
                z_final += rib_disp * math.sin(ang)
                
            if p_type == 'emboss_x' and in_panel_y_span:
                z_final = z_to - 0.0008
            elif p_type == 'top' and in_panel_y_groove and (-0.046 <= px <= 0.070):
                z_final = z_to - 0.0008
                
            v = bm.verts.new((x_final, y, z_final))
            row_out.append(v)
            
        for (px, pz, meta) in inner_pts:
            v = bm.verts.new((px, y, pz))
            row_in.append(v)
            
        grid_outer.append(row_out)
        grid_inner.append(row_in)
        
    bm.verts.ensure_lookup_table()
    
    n_y = len(all_ys)
    n_pts = len(outer_pts)
    
    for yi in range(n_y - 1):
        for i in range(n_pts - 1):
            v1_o = grid_outer[yi][i]
            v2_o = grid_outer[yi + 1][i]
            v3_o = grid_outer[yi + 1][i + 1]
            v4_o = grid_outer[yi][i + 1]
            bm.faces.new((v1_o, v2_o, v3_o, v4_o))
            
            v1_i = grid_inner[yi][i]
            v2_i = grid_inner[yi + 1][i]
            v3_i = grid_inner[yi + 1][i + 1]
            v4_i = grid_inner[yi][i + 1]
            bm.faces.new((v4_i, v3_i, v2_i, v1_i))
            
        v1_to = grid_outer[yi][0]
        v2_to = grid_outer[yi + 1][0]
        v1_ti = grid_inner[yi][0]
        v2_ti = grid_inner[yi + 1][0]
        bm.faces.new((v1_ti, v2_ti, v2_to, v1_to))
        
        v1_bo = grid_outer[yi][-1]
        v2_bo = grid_outer[yi + 1][-1]
        v1_bi = grid_inner[yi][-1]
        v2_bi = grid_inner[yi + 1][-1]
        bm.faces.new((v1_bo, v2_bo, v2_bi, v1_bi))

    for i in range(n_pts - 1):
        v1_o = grid_outer[0][i]
        v2_o = grid_outer[0][i + 1]
        v1_i = grid_inner[0][i]
        v2_i = grid_inner[0][i + 1]
        bm.faces.new((v1_o, v1_i, v2_i, v2_o))
        
    for i in range(n_pts - 1):
        v1_o = grid_outer[-1][i]
        v2_o = grid_outer[-1][i + 1]
        v1_i = grid_inner[-1][i]
        v2_i = grid_inner[-1][i + 1]
        bm.faces.new((v2_o, v2_i, v1_i, v1_o))
        
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

def create_page_block_bmesh():
    bm = bmesh.new()
    
    x_start = -0.062
    x_end_base = 0.077
    y_start = -0.118
    y_end = 0.118
    z_start = 0.0035
    z_end = 0.0345
    z_mid = 0.019
    z_half = (z_end - z_start) / 2.0
    
    def fore_edge_x(z):
        zn = (z - z_mid) / z_half
        return x_end_base - 0.003 * (1.0 - zn * zn)
        
    def page_ripple(z):
        return 0.00025 * math.sin((z - z_start) * 700.0)

    bmesh.ops.create_cube(bm, size=1.0)
    
    for v in bm.verts:
        x_norm = v.co.x + 0.5
        y_norm = v.co.y + 0.5
        z_norm = v.co.z + 0.5
        
        z = z_start + z_norm * (z_end - z_start)
        y = y_start + y_norm * (y_end - y_start)
        fe_x = fore_edge_x(z)
        x = x_start + x_norm * (fe_x - x_start)
        
        v.co = Vector((x, y, z))

    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=6, use_grid_fill=True)
    
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        fe_x = fore_edge_x(z)
        
        if abs(x - fe_x) < 0.005:
            v.co.x = fe_x + page_ripple(z)
        elif (abs(y - y_end) < 0.002 or abs(y - y_start) < 0.002) and x > (x_start + 0.005):
            ripple = page_ripple(z)
            if y > 0:
                v.co.y = y_end + ripple
            else:
                v.co.y = y_start - ripple

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

def create_headbands_bmesh():
    bm = bmesh.new()
    for y_sign in [1.0, -1.0]:
        y_pos = y_sign * 0.1182
        thickness = 0.0016
        xc, zc = -0.061, 0.019
        r = 0.015
        n_segs = 12
        
        arch_verts_inner = []
        arch_verts_outer = []
        
        for i in range(n_segs + 1):
            ang = math.pi / 2.0 - i * (math.pi / n_segs)
            px = xc - r * math.cos(ang)
            pz = zc + r * math.sin(ang)
            
            y_in = y_pos
            y_out = y_pos + y_sign * thickness
            
            v_in = bm.verts.new((px, y_in, pz))
            v_out = bm.verts.new((px, y_out, pz))
            arch_verts_inner.append(v_in)
            arch_verts_outer.append(v_out)
            
        for i in range(n_segs):
            v1 = arch_verts_inner[i]
            v2 = arch_verts_inner[i + 1]
            v3 = arch_verts_outer[i + 1]
            v4 = arch_verts_outer[i]
            if y_sign > 0:
                bm.faces.new((v1, v2, v3, v4))
            else:
                bm.faces.new((v4, v3, v2, v1))
                
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

def create_ribbon_bmesh():
    bm = bmesh.new()
    
    ctrl_pts = [
        Vector((0.010, -0.040, 0.0190)),
        Vector((0.010, -0.090, 0.0190)),
        Vector((0.011, -0.118, 0.0175)),
        Vector((0.014, -0.130, 0.0110)),
        Vector((0.020, -0.142, 0.0040)),
        Vector((0.032, -0.155, 0.0006)),
        Vector((0.050, -0.170, 0.0005)),
        Vector((0.075, -0.185, 0.0005))
    ]
    
    n_ctrl = len(ctrl_pts)
    samples_per_seg = 6
    path = []
    
    for i in range(n_ctrl - 1):
        p0 = ctrl_pts[max(0, i - 1)]
        p1 = ctrl_pts[i]
        p2 = ctrl_pts[i + 1]
        p3 = ctrl_pts[min(n_ctrl - 1, i + 2)]
        
        for s in range(samples_per_seg):
            t = s / float(samples_per_seg)
            t2 = t * t
            t3 = t2 * t
            p = 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)
            path.append(p)
    path.append(ctrl_pts[-1])
    
    n_pts = len(path)
    tangents = []
    for i in range(n_pts):
        if i < n_pts - 1:
            t_vec = (path[i + 1] - path[i]).normalized()
        else:
            t_vec = (path[i] - path[i - 1]).normalized()
        tangents.append(t_vec)
        
    normals = [Vector((0, 0, 1))]
    for i in range(1, n_pts):
        t_prev = tangents[i - 1]
        t_curr = tangents[i]
        v = t_prev.cross(t_curr)
        c = t_prev.dot(t_curr)
        n_prev = normals[-1]
        if v.length > 1e-5:
            axis = v.normalized()
            angle = math.atan2(v.length, c)
            q = mathutils.Quaternion(axis, angle)
            n_curr = q @ n_prev
        else:
            n_curr = n_prev.copy()
        n_curr.normalize()
        normals.append(n_curr)
        
    width = 0.007
    half_w = width / 2.0
    
    verts_left = []
    verts_mid = []
    verts_right = []
    
    for i in range(n_pts):
        p = path[i]
        t_vec = tangents[i]
        n_vec = normals[i]
        b_vec = t_vec.cross(n_vec).normalized()
        
        p_mid = p.copy()
        if i == n_pts - 1:
            p_mid -= t_vec * (width * 0.6)
            
        vl = p - b_vec * half_w
        vr = p + b_vec * half_w
        
        vl.z = max(0.0003, vl.z)
        vr.z = max(0.0003, vr.z)
        p_mid.z = max(0.0003, p_mid.z)
        
        verts_left.append(bm.verts.new(vl))
        verts_mid.append(bm.verts.new(p_mid))
        verts_right.append(bm.verts.new(vr))
        
    for i in range(n_pts - 1):
        bm.faces.new((verts_left[i], verts_mid[i], verts_mid[i + 1], verts_left[i + 1]))
        bm.faces.new((verts_mid[i], verts_right[i], verts_right[i + 1], verts_mid[i + 1]))
        
    bmesh.ops.solidify(bm, geom=bm.faces, thickness=0.0004)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

def main():
    clear_scene()
    
    bm_cover = create_book_cover_bmesh()
    mesh_cover = bpy.data.meshes.new("Cover_Mesh")
    bm_cover.to_mesh(mesh_cover)
    bm_cover.free()
    
    bm_pages = create_page_block_bmesh()
    mesh_pages = bpy.data.meshes.new("Pages_Mesh")
    bm_pages.to_mesh(mesh_pages)
    bm_pages.free()
    
    bm_hb = create_headbands_bmesh()
    mesh_hb = bpy.data.meshes.new("HB_Mesh")
    bm_hb.to_mesh(mesh_hb)
    bm_hb.free()
    
    bm_ribbon = create_ribbon_bmesh()
    mesh_ribbon = bpy.data.meshes.new("Ribbon_Mesh")
    bm_ribbon.to_mesh(mesh_ribbon)
    bm_ribbon.free()
    
    bm_final = bmesh.new()
    for m in [mesh_cover, mesh_pages, mesh_hb, mesh_ribbon]:
        bm_final.from_mesh(m)
        bpy.data.meshes.remove(m)
        
    final_mesh = bpy.data.meshes.new("Book_Mesh")
    bm_final.to_mesh(final_mesh)
    bm_final.free()
    
    book_obj = bpy.data.objects.new("Closed_Book", final_mesh)
    bpy.context.collection.objects.link(book_obj)
    
    bpy.context.view_layer.objects.active = book_obj
    book_obj.select_set(True)
    
    for poly in final_mesh.polygons:
        poly.use_smooth = True
        
    bevel_mod = book_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.0006
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(40)

if __name__ == "__main__":
    main()
