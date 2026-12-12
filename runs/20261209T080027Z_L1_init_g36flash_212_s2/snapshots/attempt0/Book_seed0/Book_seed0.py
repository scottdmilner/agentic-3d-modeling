import bpy
import bmesh
import math
import numpy as np
from mathutils import Vector

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_book_cover_bmesh():
    bm = bmesh.new()
    
    xc, zc = -0.066, 0.019
    rx_out, rz_out = 0.019, 0.019
    rx_in, rz_in = 0.0162, 0.0162
    
    z_bo = 0.0000
    z_bi = 0.0028
    z_ti = 0.0352
    z_to = 0.0380
    
    x_panel_outer_r = 0.070
    x_panel_groove_r2 = 0.067
    x_panel_groove_r1 = 0.064
    x_panel_inner_r = 0.061
    
    x_panel_inner_l = -0.037
    x_panel_groove_l1 = -0.040
    x_panel_groove_l2 = -0.043
    x_panel_outer_l = -0.046
    
    x_hinge_start = -0.057
    x_hinge_bot = -0.061
    x_spine_shoulder = -0.066
    
    pts_top_outer = [
        (0.082, z_to, {'type': 'top_outer'}),
        (x_panel_outer_r, z_to, {'type': 'top_outer'}),
        (x_panel_groove_r2, z_to, {'type': 'emboss_x'}),
        (x_panel_groove_r1, z_to, {'type': 'emboss_x'}),
        (x_panel_inner_r, z_to, {'type': 'top_outer'}),
        (x_panel_inner_l, z_to, {'type': 'top_outer'}),
        (x_panel_groove_l1, z_to, {'type': 'emboss_x'}),
        (x_panel_groove_l2, z_to, {'type': 'emboss_x'}),
        (x_panel_outer_l, z_to, {'type': 'top_outer'}),
        (x_hinge_start, z_to, {'type': 'top_outer'}),
        (x_hinge_bot, z_to - 0.0015, {'type': 'hinge'}),
        (x_spine_shoulder, z_to, {'type': 'top_outer'})
    ]
    
    n_spine_segs = 12
    pts_spine_outer = []
    for i in range(1, n_spine_segs):
        ang = math.pi / 2.0 - i * (math.pi / n_spine_segs)
        px = xc - rx_out * math.cos(ang)
        pz = zc + rz_out * math.sin(ang)
        pts_spine_outer.append((px, pz, {'type': 'spine_outer', 'ang': ang}))
        
    pts_bot_outer = [
        (x_spine_shoulder, z_bo, {'type': 'bot_outer'}),
        (x_hinge_bot, z_bo + 0.0015, {'type': 'hinge'}),
        (x_hinge_start, z_bo, {'type': 'bot_outer'}),
        (0.082, z_bo, {'type': 'bot_outer'})
    ]
    
    pts_inner = [
        (0.082, z_bi, {'type': 'bot_inner'}),
        (x_spine_shoulder, z_bi, {'type': 'bot_inner'})
    ]
    
    pts_spine_inner = []
    for i in range(1, n_spine_segs):
        ang = -math.pi / 2.0 + i * (math.pi / n_spine_segs)
        px = xc - rx_in * math.cos(ang)
        pz = zc + rz_in * math.sin(ang)
        pts_spine_inner.append((px, pz, {'type': 'spine_inner'}))
        
    pts_top_inner = [
        (x_spine_shoulder, z_ti, {'type': 'top_inner'}),
        (0.082, z_ti, {'type': 'top_inner'})
    ]
    
    full_profile = pts_top_outer + pts_spine_outer + pts_bot_outer + pts_inner + pts_spine_inner + pts_top_inner
    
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
    
    grid_verts = []
    for y in all_ys:
        row = []
        in_hub = False
        hub_factor = 0.0
        for yh in y_hubs:
            if abs(y - yh) <= hub_w:
                in_hub = True
                hub_factor = math.cos((y - yh) / hub_w * (math.pi / 2.0))
                break
                
        in_panel_y_groove = (y_panel_g1_min <= y <= y_panel_g1_max) or (y_panel_g2_min <= y <= y_panel_g2_max)
        in_panel_y_span = (y_panel_min <= y <= y_panel_max)
        
        for (px, pz, meta) in full_profile:
            x_final, z_final = px, pz
            p_type = meta.get('type', '')
            
            if p_type == 'spine_outer' and in_hub:
                ang = meta['ang']
                rib_disp = 0.0018 * hub_factor
                x_final -= rib_disp * math.cos(ang)
                z_final += rib_disp * math.sin(ang)
                
            if p_type == 'emboss_x' and in_panel_y_span:
                z_final = z_to - 0.0008
            elif p_type == 'top_outer' and in_panel_y_groove and (x_panel_outer_l <= px <= x_panel_outer_r):
                z_final = z_to - 0.0008
                
            v = bm.verts.new((x_final, y, z_final))
            row.append(v)
        grid_verts.append(row)
        
    bm.verts.ensure_lookup_table()
    
    n_y = len(all_ys)
    n_p = len(full_profile)
    
    for yi in range(n_y - 1):
        for pi in range(n_p):
            p_next = (pi + 1) % n_p
            v1 = grid_verts[yi][pi]
            v2 = grid_verts[yi + 1][pi]
            v3 = grid_verts[yi + 1][p_next]
            v4 = grid_verts[yi][p_next]
            bm.faces.new((v1, v2, v3, v4))
            
    bm.faces.new(reversed(grid_verts[0]))
    bm.faces.new(grid_verts[-1])
    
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

    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=4, use_grid_fill=True)
    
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
        y_pos = y_sign * 0.1185
        r = 0.0025
        xc = -0.061
        z_start, z_end = 0.004, 0.034
        
        z_pts = np.linspace(z_start, z_end, 16)
        for i in range(len(z_pts) - 1):
            z1, z2 = z_pts[i], z_pts[i + 1]
            stripe = 0.0004 * ((i % 2) - 0.5)
            
            v1 = bm.verts.new((xc - r, y_pos + stripe, z1))
            v2 = bm.verts.new((xc, y_pos + y_sign * 0.002 + stripe, z1))
            v3 = bm.verts.new((xc, y_pos + y_sign * 0.002 + stripe, z2))
            v4 = bm.verts.new((xc - r, y_pos + stripe, z2))
            bm.faces.new((v1, v2, v3, v4))
            
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

def create_ribbon_bmesh():
    bm = bmesh.new()
    
    path = [
        Vector((-0.030,  0.060, 0.0200)),
        Vector((-0.025, -0.040, 0.0190)),
        Vector((-0.015, -0.118, 0.0120)),
        Vector((-0.005, -0.130, 0.0040)),
        Vector(( 0.012, -0.145, 0.0003)),
        Vector(( 0.040, -0.162, 0.0003)),
        Vector(( 0.075, -0.182, 0.0003)),
        Vector(( 0.100, -0.200, 0.0003))
    ]
    
    n_samples = 40
    t_vals = np.linspace(0, len(path) - 1, n_samples)
    
    smooth_path = []
    for t in t_vals:
        idx = int(t)
        frac = t - idx
        if idx >= len(path) - 1:
            p = path[-1]
        else:
            p0 = path[max(0, idx - 1)]
            p1 = path[idx]
            p2 = path[min(len(path) - 1, idx + 1)]
            p3 = path[min(len(path) - 1, idx + 2)]
            p = 0.5 * ((2 * p1) + (-p0 + p2) * frac + (2 * p0 - 5 * p1 + 4 * p2 - p3) * (frac ** 2) + (-p0 + 3 * p1 - 3 * p2 + p3) * (frac ** 3))
        smooth_path.append(p)
        
    width = 0.006
    half_w = width / 2.0
    
    ribbon_verts_left = []
    ribbon_verts_right = []
    
    for i in range(len(smooth_path)):
        p = smooth_path[i]
        if i < len(smooth_path) - 1:
            tangent = (smooth_path[i + 1] - p).normalized()
        else:
            tangent = (p - smooth_path[i - 1]).normalized()
            
        up = Vector((0, 0, 1))
        side = tangent.cross(up)
        if side.length < 0.001:
            side = Vector((1, 0, 0))
        else:
            side.normalize()
            
        v_left = p - side * half_w
        v_right = p + side * half_w
        
        if p.z < 0.001:
            v_left.z = max(0.0001, v_left.z)
            v_right.z = max(0.0001, v_right.z)
            
        ribbon_verts_left.append(bm.verts.new(v_left))
        ribbon_verts_right.append(bm.verts.new(v_right))
        
    p_last = smooth_path[-1]
    tangent_last = (smooth_path[-1] - smooth_path[-2]).normalized()
    notch_p = p_last - tangent_last * 0.005
    v_notch = bm.verts.new(notch_p)
    
    for i in range(len(smooth_path) - 1):
        if i == len(smooth_path) - 2:
            v1 = ribbon_verts_left[i]
            v2 = ribbon_verts_right[i]
            v3 = ribbon_verts_right[i + 1]
            v4 = ribbon_verts_left[i + 1]
            bm.faces.new((v1, v2, v3, v4))
            bm.faces.new((ribbon_verts_left[i + 1], v_notch, ribbon_verts_right[i + 1]))
        else:
            v1 = ribbon_verts_left[i]
            v2 = ribbon_verts_right[i]
            v3 = ribbon_verts_right[i + 1]
            v4 = ribbon_verts_left[i + 1]
            bm.faces.new((v1, v2, v3, v4))
            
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