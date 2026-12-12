import bpy
import bmesh
import math

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_rounded_rect_contour(width, depth, radius, n_points_per_corner=16):
    pts = []
    max_r = min(width / 2.0 - 0.001, depth / 2.0 - 0.001)
    radius = max(0.001, min(radius, max_r))
    
    w2 = width / 2.0 - radius
    d2 = depth / 2.0 - radius
    
    centers = [
        (w2, d2, 0.0),                  # Top Right arc (0 to pi/2)
        (-w2, d2, math.pi / 2.0),       # Top Left arc (pi/2 to pi)
        (-w2, -d2, math.pi),            # Bottom Left arc (pi to 3pi/2)
        (w2, -d2, 3.0 * math.pi / 2.0)  # Bottom Right arc (3pi/2 to 2pi)
    ]
    
    for cx, cy, start_angle in centers:
        for i in range(n_points_per_corner):
            angle = start_angle + (math.pi / 2.0) * (i / (n_points_per_corner - 1))
            x = cx + radius * math.cos(angle)
            y = cy + radius * math.sin(angle)
            if not pts or (abs(pts[-1][0] - x) > 1e-6 or abs(pts[-1][1] - y) > 1e-6):
                pts.append((x, y))
                
    if len(pts) > 1 and abs(pts[0][0] - pts[-1][0]) < 1e-6 and abs(pts[0][1] - pts[-1][1]) < 1e-6:
        pts.pop()
        
    return pts

def add_board_to_bmesh(bm, width, depth, thickness, corner_radius, center_pos=(0, 0, 0), is_top=True):
    cx, cy, cz = center_pos
    t_half = thickness / 2.0
    
    if is_top:
        # Table top profile: subtle undercut chamfer on bottom portion, smooth rounded top
        taper_h = thickness * 0.38
        inset_amt = 0.012
        
        contour_full = create_rounded_rect_contour(width, depth, corner_radius, n_points_per_corner=16)
        contour_inset = create_rounded_rect_contour(width - 2 * inset_amt, depth - 2 * inset_amt, corner_radius - inset_amt, n_points_per_corner=16)
        
        v_bot = [bm.verts.new((x + cx, y + cy, cz - t_half)) for x, y in contour_inset]
        v_mid = [bm.verts.new((x + cx, y + cy, cz - t_half + taper_h)) for x, y in contour_full]
        v_top = [bm.verts.new((x + cx, y + cy, cz + t_half)) for x, y in contour_full]
        
        n = len(contour_full)
        
        # Bottom face
        bm.faces.new(v_bot)
        
        # Lower chamfered sides
        for i in range(n):
            i_next = (i + 1) % n
            bm.faces.new((v_bot[i], v_bot[i_next], v_mid[i_next], v_mid[i]))
            
        # Upper vertical sides
        for i in range(n):
            i_next = (i + 1) % n
            bm.faces.new((v_mid[i], v_mid[i_next], v_top[i_next], v_top[i]))
            
        # Top face
        bm.faces.new(reversed(v_top))
        
        # Bevel top edge perimeter loop
        top_edges = []
        for i in range(n):
            i_next = (i + 1) % n
            e = bm.edges.get((v_top[i], v_top[i_next]))
            if e:
                top_edges.append(e)
                
        if top_edges:
            bmesh.ops.bevel(
                bm,
                geom=top_edges,
                offset=0.005,
                segments=4,
                affect='EDGES',
                clamp_overlap=True
            )
            
    else:
        # Bottom shelf: clean rounded rectangular slab with chamfered edges
        contour = create_rounded_rect_contour(width, depth, corner_radius, n_points_per_corner=16)
        n = len(contour)
        
        v_bot = [bm.verts.new((x + cx, y + cy, cz - t_half)) for x, y in contour]
        v_top = [bm.verts.new((x + cx, y + cy, cz + t_half)) for x, y in contour]
        
        bm.faces.new(v_bot)
        for i in range(n):
            i_next = (i + 1) % n
            bm.faces.new((v_bot[i], v_bot[i_next], v_top[i_next], v_top[i]))
        bm.faces.new(reversed(v_top))
        
        horiz_edges = []
        for i in range(n):
            i_next = (i + 1) % n
            e_bot = bm.edges.get((v_bot[i], v_bot[i_next]))
            e_top = bm.edges.get((v_top[i], v_top[i_next]))
            if e_bot: horiz_edges.append(e_bot)
            if e_top: horiz_edges.append(e_top)
            
        if horiz_edges:
            bmesh.ops.bevel(
                bm,
                geom=horiz_edges,
                offset=0.003,
                segments=3,
                affect='EDGES',
                clamp_overlap=True
            )

def generate_pedestal_profile(z_top=0.402, shelf_bot=0.127, shelf_top=0.153):
    pts = []
    
    # Floor contact / foot pad base
    pts.append((0.0, 0.0))
    pts.append((0.170, 0.0))
    pts.append((0.170, 0.004))
    
    # Flared outer base rim lip
    pts.append((0.180, 0.004))
    pts.append((0.180, 0.012))
    pts.append((0.175, 0.016))
    
    # Flared trumpet curve up to lower stem
    steps = 18
    for i in range(1, steps + 1):
        t = i / steps
        w = math.pow(1.0 - t, 2.6)
        r = 0.046 + (0.175 - 0.046) * w
        z = 0.016 + (0.080 - 0.016) * t
        pts.append((r, z))
        
    # Lower stem to shelf collar
    pts.append((0.046, 0.112))
    
    # Lower support collar under shelf
    c_steps = 8
    for i in range(c_steps + 1):
        t = i / c_steps
        ang = t * math.pi
        r = 0.046 + 0.012 * math.sin(ang)
        z = 0.112 + (shelf_bot - 0.112) * t
        pts.append((r, z))
        
    # Passage through shelf
    pts.append((0.047, shelf_bot))
    pts.append((0.047, shelf_top))
    
    # Upper support collar above shelf
    z_collar_top = shelf_top + 0.015
    for i in range(c_steps + 1):
        t = i / c_steps
        ang = t * math.pi
        r = 0.046 + 0.012 * math.sin(ang)
        z = shelf_top + (z_collar_top - shelf_top) * t
        pts.append((r, z))
        
    # Upper stem
    z_top_flare = z_top - 0.055
    pts.append((0.046, z_top_flare))
    
    # Upper flared mounting flange attached to table underside
    f_steps = 12
    for i in range(1, f_steps + 1):
        t = i / f_steps
        w = math.pow(t, 2.2)
        r = 0.046 + (0.092 - 0.046) * w
        z = z_top_flare + (z_top - z_top_flare) * t
        pts.append((r, z))
        
    # Center top cap
    pts.append((0.0, z_top))
    
    return pts

def add_pedestal_to_bmesh(bm, profile_pts, segments=48, center_pos=(0, 0, 0)):
    cx, cy, cz = center_pos
    ring_verts = []
    
    for r, z in profile_pts:
        world_z = z + cz
        if abs(r) < 1e-5:
            v = bm.verts.new((cx, cy, world_z))
            ring_verts.append([v])
        else:
            ring = []
            for i in range(segments):
                angle = 2.0 * math.pi * i / segments
                x = cx + r * math.cos(angle)
                y = cy + r * math.sin(angle)
                v = bm.verts.new((x, y, world_z))
                ring.append(v)
            ring_verts.append(ring)
            
    for i in range(len(ring_verts) - 1):
        r1 = ring_verts[i]
        r2 = ring_verts[i + 1]
        
        if len(r1) == 1 and len(r2) > 1:
            center_v = r1[0]
            for j in range(segments):
                v_curr = r2[j]
                v_next = r2[(j + 1) % segments]
                bm.faces.new((center_v, v_curr, v_next))
                
        elif len(r1) > 1 and len(r2) == 1:
            center_v = r2[0]
            for j in range(segments):
                v_curr = r1[j]
                v_next = r1[(j + 1) % segments]
                bm.faces.new((center_v, v_next, v_curr))
                
        elif len(r1) > 1 and len(r2) > 1:
            for j in range(segments):
                v1_curr = r1[j]
                v1_next = r1[(j + 1) % segments]
                v2_curr = r2[j]
                v2_next = r2[(j + 1) % segments]
                bm.faces.new((v1_curr, v1_next, v2_curr))
                bm.faces.new((v1_next, v2_next, v2_curr))

def build_coffee_table():
    clear_scene()
    
    master_bm = bmesh.new()
    
    # Table dimensions
    top_w, top_d, top_h = 1.40, 0.72, 0.036
    shelf_w, shelf_d, shelf_h = 1.26, 0.62, 0.026
    
    top_z_center = 0.420
    shelf_z_center = 0.140
    
    top_z_bottom = top_z_center - top_h / 2.0
    shelf_z_bottom = shelf_z_center - shelf_h / 2.0
    shelf_z_top = shelf_z_center + shelf_h / 2.0
    
    leg_x_offset = 0.38
    
    # 1. Main Tabletop
    add_board_to_bmesh(
        master_bm,
        width=top_w,
        depth=top_d,
        thickness=top_h,
        corner_radius=0.12,
        center_pos=(0, 0, top_z_center),
        is_top=True
    )
    
    # 2. Bottom Shelf
    add_board_to_bmesh(
        master_bm,
        width=shelf_w,
        depth=shelf_d,
        thickness=shelf_h,
        corner_radius=0.10,
        center_pos=(0, 0, shelf_z_center),
        is_top=False
    )
    
    # 3. Flared Pedestal Legs
    profile_pts = generate_pedestal_profile(
        z_top=top_z_bottom,
        shelf_bot=shelf_z_bottom,
        shelf_top=shelf_z_top
    )
    
    add_pedestal_to_bmesh(
        master_bm,
        profile_pts,
        segments=48,
        center_pos=(-leg_x_offset, 0, 0)
    )
    
    add_pedestal_to_bmesh(
        master_bm,
        profile_pts,
        segments=48,
        center_pos=(leg_x_offset, 0, 0)
    )
    
    # Set smooth shading for all faces
    for f in master_bm.faces:
        f.smooth = True
        
    bmesh.ops.recalc_face_normals(master_bm, faces=master_bm.faces)
    
    # Convert bmesh to mesh object
    mesh = bpy.data.meshes.new("CoffeeTable_Mesh")
    master_bm.to_mesh(mesh)
    master_bm.free()
    
    table_obj = bpy.data.objects.new("LowProfileCoffeeTable", mesh)
    bpy.context.collection.objects.link(table_obj)
    
    # Make active and set shade smooth
    bpy.context.view_layer.objects.active = table_obj
    table_obj.select_set(True)
    bpy.ops.object.shade_smooth()
    
    return table_obj

if __name__ == "__main__":
    build_coffee_table()
