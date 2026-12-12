import bpy
import bmesh
import math
from mathutils import Vector

# Clear default scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# Helper function to create standard materials (untextured solid colors)
def create_material(name, color_rgba, roughness=0.5):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color_rgba
        bsdf.inputs['Roughness'].default_value = roughness
    return mat

# Materials
mat_wood = create_material("WoodFrame", (0.32, 0.18, 0.10, 1.0), roughness=0.35)
mat_green = create_material("MattressGreen", (0.22, 0.42, 0.28, 1.0), roughness=0.65)
mat_white = create_material("PillowWhite", (0.95, 0.94, 0.92, 1.0), roughness=0.5)
mat_pink = create_material("BlanketPink", (0.88, 0.62, 0.66, 1.0), roughness=0.7)
mat_cream = create_material("ComforterCream", (0.92, 0.89, 0.83, 1.0), roughness=0.6)
mat_accent = create_material("AccentPillow", (0.75, 0.48, 0.52, 1.0), roughness=0.55)

def set_smooth(obj):
    for poly in obj.data.polygons:
        poly.use_smooth = True

# Helper to construct quad boxes
def create_box(bm, x_min, x_max, y_min, y_max, z_min, z_max, segments_x=1, segments_y=1, segments_z=1):
    dx = (x_max - x_min) / segments_x
    dy = (y_max - y_min) / segments_y
    dz = (z_max - z_min) / segments_z
    
    grid = []
    for iz in range(segments_z + 1):
        layer = []
        z = z_min + iz * dz
        for iy in range(segments_y + 1):
            row = []
            y = y_min + iy * dy
            for ix in range(segments_x + 1):
                x = x_min + ix * dx
                row.append(bm.verts.new((x, y, z)))
            layer.append(row)
        grid.append(layer)
        
    for iy in range(segments_y):
        for ix in range(segments_x):
            bm.faces.new([grid[0][iy][ix], grid[0][iy+1][ix], grid[0][iy+1][ix+1], grid[0][iy][ix+1]])
            bm.faces.new([grid[segments_z][iy][ix], grid[segments_z][iy][ix+1], grid[segments_z][iy+1][ix+1], grid[segments_z][iy+1][ix]])
            
    for iz in range(segments_z):
        for ix in range(segments_x):
            bm.faces.new([grid[iz][0][ix], grid[iz][0][ix+1], grid[iz+1][0][ix+1], grid[iz+1][0][ix]])
            bm.faces.new([grid[iz][segments_y][ix], grid[iz+1][segments_y][ix], grid[iz+1][segments_y][ix+1], grid[iz][segments_y][ix+1]])
            
    for iz in range(segments_z):
        for iy in range(segments_y):
            bm.faces.new([grid[iz][iy][0], grid[iz+1][iy][0], grid[iz+1][iy+1][0], grid[iz][iy+1][0]])
            bm.faces.new([grid[iz][iy][segments_x], grid[iz][iy+1][segments_x], grid[iz+1][iy+1][segments_x], grid[iz+1][iy][segments_x]])

# Helper for tapered leg and post
def build_leg_and_post(bm, center_x, center_y, z_bottom, z_taper, z_top, is_tall=True):
    w_bot = 0.038
    w_mid = 0.065
    
    v_bot = [
        bm.verts.new((center_x - w_bot/2, center_y - w_bot/2, z_bottom)),
        bm.verts.new((center_x + w_bot/2, center_y - w_bot/2, z_bottom)),
        bm.verts.new((center_x + w_bot/2, center_y + w_bot/2, z_bottom)),
        bm.verts.new((center_x - w_bot/2, center_y + w_bot/2, z_bottom)),
    ]
    bm.faces.new(v_bot)
    
    v_mid = [
        bm.verts.new((center_x - w_mid/2, center_y - w_mid/2, z_taper)),
        bm.verts.new((center_x + w_mid/2, center_y - w_mid/2, z_taper)),
        bm.verts.new((center_x + w_mid/2, center_y + w_mid/2, z_taper)),
        bm.verts.new((center_x - w_mid/2, center_y + w_mid/2, z_taper)),
    ]
    
    for i in range(4):
        bm.faces.new([v_bot[i], v_bot[(i+1)%4], v_mid[(i+1)%4], v_mid[i]])
        
    v_top = [
        bm.verts.new((center_x - w_mid/2, center_y - w_mid/2, z_top)),
        bm.verts.new((center_x + w_mid/2, center_y - w_mid/2, z_top)),
        bm.verts.new((center_x + w_mid/2, center_y + w_mid/2, z_top)),
        bm.verts.new((center_x - w_mid/2, center_y + w_mid/2, z_top)),
    ]
    
    for i in range(4):
        bm.faces.new([v_mid[i], v_mid[(i+1)%4], v_top[(i+1)%4], v_top[i]])
        
    if is_tall:
        z_c1 = z_top + 0.015
        w_c1 = w_mid * 1.15
        v_c1 = [
            bm.verts.new((center_x - w_c1/2, center_y - w_c1/2, z_c1)),
            bm.verts.new((center_x + w_c1/2, center_y - w_c1/2, z_c1)),
            bm.verts.new((center_x + w_c1/2, center_y + w_c1/2, z_c1)),
            bm.verts.new((center_x - w_c1/2, center_y + w_c1/2, z_c1)),
        ]
        for i in range(4):
            bm.faces.new([v_top[i], v_top[(i+1)%4], v_c1[(i+1)%4], v_c1[i]])
            
        z_c2 = z_c1 + 0.02
        w_c2 = w_mid * 0.8
        v_c2 = [
            bm.verts.new((center_x - w_c2/2, center_y - w_c2/2, z_c2)),
            bm.verts.new((center_x + w_c2/2, center_y - w_c2/2, z_c2)),
            bm.verts.new((center_x + w_c2/2, center_y + w_c2/2, z_c2)),
            bm.verts.new((center_x - w_c2/2, center_y + w_c2/2, z_c2)),
        ]
        for i in range(4):
            bm.faces.new([v_c1[i], v_c1[(i+1)%4], v_c2[(i+1)%4], v_c2[i]])
            
        z_tip = z_c2 + 0.03
        v_tip = bm.verts.new((center_x, center_y, z_tip))
        for i in range(4):
            bm.faces.new([v_c2[i], v_c2[(i+1)%4], v_tip])
    else:
        z_c1 = z_top + 0.01
        w_c1 = w_mid * 1.1
        v_c1 = [
            bm.verts.new((center_x - w_c1/2, center_y - w_c1/2, z_c1)),
            bm.verts.new((center_x + w_c1/2, center_y - w_c1/2, z_c1)),
            bm.verts.new((center_x + w_c1/2, center_y + w_c1/2, z_c1)),
            bm.verts.new((center_x - w_c1/2, center_y + w_c1/2, z_c1)),
        ]
        for i in range(4):
            bm.faces.new([v_top[i], v_top[(i+1)%4], v_c1[(i+1)%4], v_c1[i]])
            
        z_c2 = z_c1 + 0.01
        w_c2 = w_mid * 0.95
        v_c2 = [
            bm.verts.new((center_x - w_c2/2, center_y - w_c2/2, z_c2)),
            bm.verts.new((center_x + w_c2/2, center_y - w_c2/2, z_c2)),
            bm.verts.new((center_x + w_c2/2, center_y + w_c2/2, z_c2)),
            bm.verts.new((center_x - w_c2/2, center_y + w_c2/2, z_c2)),
        ]
        for i in range(4):
            bm.faces.new([v_c1[i], v_c1[(i+1)%4], v_c2[(i+1)%4], v_c2[i]])
        bm.faces.new(v_c2)

def create_arched_rail(bm, x_min, x_max, y_min, y_max, z_bottom, z_top_base, arch_height, num_segments=16):
    dx = (x_max - x_min) / num_segments
    bot_front, bot_back = [], []
    top_front, top_back = [], []
    
    for i in range(num_segments + 1):
        x = x_min + i * dx
        norm_x = (x - (x_min + x_max)/2.0) / ((x_max - x_min)/2.0)
        arch_offset = arch_height * (1.0 - norm_x**2)
        
        zb = z_bottom + arch_offset * 0.3
        zt = z_top_base + arch_offset
        
        bot_front.append(bm.verts.new((x, y_min, zb)))
        bot_back.append(bm.verts.new((x, y_max, zb)))
        top_front.append(bm.verts.new((x, y_min, zt)))
        top_back.append(bm.verts.new((x, y_max, zt)))
        
    for i in range(num_segments):
        bm.faces.new([bot_front[i], bot_back[i], bot_back[i+1], bot_front[i+1]])
        bm.faces.new([top_front[i], top_front[i+1], top_back[i+1], top_back[i]])
        bm.faces.new([bot_front[i], bot_front[i+1], top_front[i+1], top_front[i]])
        bm.faces.new([bot_back[i], top_back[i], top_back[i+1], bot_back[i+1]])
        
    bm.faces.new([bot_front[0], top_front[0], top_back[0], bot_back[0]])
    bm.faces.new([bot_front[-1], bot_back[-1], top_back[-1], top_front[-1]])

# 1. Build Bed Frame
def build_bed_frame():
    mesh = bpy.data.meshes.new("FrameMesh")
    obj = bpy.data.objects.new("BedFrame", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    # Legs & Posts
    build_leg_and_post(bm, center_x=-0.77, center_y=0.995, z_bottom=0.0, z_taper=0.25, z_top=1.12, is_tall=True)
    build_leg_and_post(bm, center_x=0.77, center_y=0.995, z_bottom=0.0, z_taper=0.25, z_top=1.12, is_tall=True)
    build_leg_and_post(bm, center_x=-0.77, center_y=-0.995, z_bottom=0.0, z_taper=0.25, z_top=0.55, is_tall=False)
    build_leg_and_post(bm, center_x=0.77, center_y=-0.995, z_bottom=0.0, z_taper=0.25, z_top=0.55, is_tall=False)
    
    # Side Rails
    create_box(bm, x_min=-0.79, x_max=-0.74, y_min=-0.96, y_max=0.96, z_min=0.25, z_max=0.40)
    create_box(bm, x_min=0.74, x_max=0.79, y_min=-0.96, y_max=0.96, z_min=0.25, z_max=0.40)
    
    # Headboard
    create_box(bm, x_min=-0.74, x_max=0.74, y_min=0.98, y_max=1.01, z_min=0.38, z_max=0.46)
    create_arched_rail(bm, x_min=-0.74, x_max=0.74, y_min=0.98, y_max=1.01, z_bottom=1.00, z_top_base=1.08, arch_height=0.10, num_segments=20)
    
    num_slats = 7
    slat_w = 0.05
    slat_depth = 0.02
    x_span_min, x_span_max = -0.65, 0.65
    step_x = (x_span_max - x_span_min) / (num_slats - 1)
    
    for i in range(num_slats):
        sx = x_span_min + i * step_x
        norm_x = sx / 0.74
        arch_offset = 0.10 * (1.0 - norm_x**2)
        z_slat_top = 1.02 + arch_offset * 0.3
        create_box(bm, x_min=sx - slat_w/2, x_max=sx + slat_w/2, 
                   y_min=0.99, y_max=0.99 + slat_depth, 
                   z_min=0.46, z_max=z_slat_top)
                   
    # Footboard
    create_box(bm, x_min=-0.74, x_max=0.74, y_min=-1.01, y_max=-0.98, z_min=0.25, z_max=0.33)
    create_box(bm, x_min=-0.74, x_max=0.74, y_min=-1.01, y_max=-0.98, z_min=0.48, z_max=0.54)
    for i in range(num_slats):
        sx = x_span_min + i * step_x
        create_box(bm, x_min=sx - slat_w/2, x_max=sx + slat_w/2, 
                   y_min=-1.00 - slat_depth/2, y_max=-1.00 + slat_depth/2, 
                   z_min=0.33, z_max=0.48)
                   
    # Support Slats
    num_support = 8
    step_y = (0.88 - (-0.88)) / (num_support - 1)
    for i in range(num_support):
        sy = -0.88 + i * step_y
        create_box(bm, x_min=-0.74, x_max=0.74, y_min=sy - 0.04, y_max=sy + 0.04, z_min=0.27, z_max=0.29)
        
    bm.to_mesh(mesh)
    bm.free()
    
    bev = obj.modifiers.new("Bevel", 'BEVEL')
    bev.width = 0.003
    bev.segments = 2
    
    obj.data.materials.append(mat_wood)
    set_smooth(obj)
    return obj

# 2. Build Green Mattress
def build_mattress():
    mesh = bpy.data.meshes.new("MattressMesh")
    obj = bpy.data.objects.new("Mattress", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    nx, ny, nz = 16, 24, 6
    x_min, x_max = -0.73, 0.73
    y_min, y_max = -0.94, 0.94
    z_min, z_max = 0.29, 0.51
    
    dx = (x_max - x_min) / nx
    dy = (y_max - y_min) / ny
    dz = (z_max - z_min) / nz
    r_corner = 0.08
    
    grid = []
    for iz in range(nz + 1):
        layer = []
        z_raw = z_min + iz * dz
        for iy in range(ny + 1):
            row = []
            y_raw = y_min + iy * dy
            for ix in range(nx + 1):
                x_raw = x_min + ix * dx
                
                x, y = x_raw, y_raw
                cx = x_max - r_corner if x_raw > 0 else x_min + r_corner
                cy = y_max - r_corner if y_raw > 0 else y_min + r_corner
                if abs(x_raw) > (x_max - r_corner) and abs(y_raw) > (y_max - r_corner):
                    vx, vy = x_raw - cx, y_raw - cy
                    angle = math.atan2(vy, vx)
                    x = cx + r_corner * math.cos(angle)
                    y = cy + r_corner * math.sin(angle)
                    
                nx_val = (ix / nx) * 2.0 - 1.0
                ny_val = (iy / ny) * 2.0 - 1.0
                side_bulge = 0.008 * math.cos(nx_val * math.pi / 2) * math.cos(ny_val * math.pi / 2)
                z = z_raw + (side_bulge if (iz == 0 or iz == nz) else 0)
                
                row.append(bm.verts.new((x, y, z)))
            layer.append(row)
        grid.append(layer)
        
    for iy in range(ny):
        for ix in range(nx):
            bm.faces.new([grid[0][iy][ix], grid[0][iy+1][ix], grid[0][iy+1][ix+1], grid[0][iy][ix+1]])
            bm.faces.new([grid[nz][iy][ix], grid[nz][iy][ix+1], grid[nz][iy+1][ix+1], grid[nz][iy+1][ix]])
            
    for iz in range(nz):
        for ix in range(nx):
            bm.faces.new([grid[iz][0][ix], grid[iz][0][ix+1], grid[iz+1][0][ix+1], grid[iz+1][0][ix]])
            bm.faces.new([grid[iz][ny][ix], grid[iz+1][ny][ix], grid[iz+1][ny][ix+1], grid[iz][ny][ix]])
            
    for iz in range(nz):
        for iy in range(ny):
            bm.faces.new([grid[iz][iy][0], grid[iz+1][iy][0], grid[iz+1][iy+1][0], grid[iz][iy+1][0]])
            bm.faces.new([grid[iz][iy][nx], grid[iz][iy+1][nx], grid[iz+1][iy+1][nx], grid[iz+1][iy][nx]])

    bm.to_mesh(mesh)
    bm.free()
    
    sub = obj.modifiers.new("Subsurf", 'SUBSURF')
    sub.levels = 2
    sub.render_levels = 2
    
    obj.data.materials.append(mat_green)
    set_smooth(obj)
    return obj

# 3. Build Light Pink Blanket
def build_pink_blanket():
    mesh = bpy.data.meshes.new("BlanketMesh")
    obj = bpy.data.objects.new("Blanket_Pink", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    nx, ny = 32, 32
    
    x_bed_min, x_bed_max = -0.73, 0.73
    y_bed_max = 0.28
    z_bed = 0.515
    
    top_grid = []
    for iy in range(ny + 1):
        v_y = iy / ny
        if v_y < 0.15:
            t = v_y / 0.15
            y = -0.99 + t * 0.05
            z_base = 0.33 + (t**2) * (z_bed - 0.33)
        else:
            t = (v_y - 0.15) / 0.85
            y = -0.94 + t * (y_bed_max - (-0.94))
            z_base = z_bed
            
        row = []
        for ix in range(nx + 1):
            v_x = ix / nx
            if v_x < 0.15:
                t_x = v_x / 0.15
                x = -0.79 + t_x * 0.06
                drop = (1.0 - t_x)**1.5 * (z_base - 0.32)
                z = z_base - drop
            elif v_x > 0.85:
                t_x = (v_x - 0.85) / 0.15
                x = 0.73 + t_x * 0.06
                drop = (t_x)**1.5 * (z_base - 0.32)
                z = z_base - drop
            else:
                t_x = (v_x - 0.15) / 0.70
                x = x_bed_min + t_x * (x_bed_max - x_bed_min)
                z = z_base
                
            wave = 0.007 * math.sin(x * 12.0 + y * 6.0) + 0.004 * math.cos(x * 20.0)
            z += wave
            
            row.append(bm.verts.new((x, y, z)))
        top_grid.append(row)
        
    top_faces = []
    for iy in range(ny):
        for ix in range(nx):
            f = bm.faces.new([top_grid[iy][ix], top_grid[iy+1][ix], top_grid[iy+1][ix+1], top_grid[iy][ix+1]])
            top_faces.append(f)
            
    ret = bmesh.ops.extrude_face_region(bm, faces=top_faces)
    extruded_verts = [v for v in ret['geom'] if isinstance(v, bmesh.types.BMVert)]
    for v in extruded_verts:
        v.co.z -= 0.008
        
    bm.to_mesh(mesh)
    bm.free()
    
    sub = obj.modifiers.new("Subsurf", 'SUBSURF')
    sub.levels = 2
    sub.render_levels = 2
    
    obj.data.materials.append(mat_pink)
    set_smooth(obj)
    return obj

# 4. Build Folded Comforter
def build_folded_comforter():
    mesh = bpy.data.meshes.new("ComforterMesh")
    obj = bpy.data.objects.new("Comforter", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    nx, ny, nz = 24, 16, 6
    x_min, x_max = -0.74, 0.74
    y_min, y_max = 0.10, 0.52
    z_base = 0.518
    total_thickness = 0.085
    
    grid = []
    for iz in range(nz + 1):
        layer = []
        u_z = iz / nz
        for iy in range(ny + 1):
            u_y = iy / ny
            row = []
            for ix in range(nx + 1):
                u_x = ix / nx
                
                if u_x < 0.1:
                    t = u_x / 0.1
                    x = -0.78 + t * 0.04
                    drop_x = (1.0 - t)**2 * 0.07
                elif u_x > 0.9:
                    t = (u_x - 0.9) / 0.1
                    x = 0.74 + t * 0.04
                    drop_x = t**2 * 0.07
                else:
                    x = x_min + u_x * (x_max - x_min)
                    drop_x = 0.0
                    
                y = y_min + u_y * (y_max - y_min)
                z = z_base + u_z * total_thickness - drop_x
                
                quilt_x = math.sin(u_x * math.pi * 8)
                quilt_y = math.sin(u_y * math.pi * 5)
                puff = (quilt_x**2) * (quilt_y**2) * 0.010
                
                edge_mask = math.sin(u_x * math.pi) * math.sin(u_y * math.pi)
                if iz == nz:
                    z += puff * edge_mask
                elif iz == 0:
                    z -= puff * edge_mask * 0.5
                    
                if u_y < 0.2:
                    fold_round = math.sin(u_y / 0.2 * math.pi / 2)
                    y -= 0.02 * (1.0 - fold_round) * math.sin(u_z * math.pi)
                    
                row.append(bm.verts.new((x, y, z)))
            layer.append(row)
        grid.append(layer)
        
    for iz in range(nz):
        for iy in range(ny):
            for ix in range(nx):
                if iz == 0:
                    bm.faces.new([grid[0][iy][ix], grid[0][iy+1][ix], grid[0][iy+1][ix+1], grid[0][iy][ix+1]])
                if iz == nz - 1:
                    bm.faces.new([grid[nz][iy][ix], grid[nz][iy][ix+1], grid[nz][iy+1][ix+1], grid[nz][iy+1][ix]])
                if iy == 0:
                    bm.faces.new([grid[iz][0][ix], grid[iz][0][ix+1], grid[iz+1][0][ix+1], grid[iz+1][0][ix]])
                if iy == ny - 1:
                    bm.faces.new([grid[iz][ny][ix], grid[iz+1][ny][ix], grid[iz+1][ny][ix+1], grid[iz][ny][ix]])
                if ix == 0:
                    bm.faces.new([grid[iz][iy][0], grid[iz+1][iy][0], grid[iz+1][iy+1][0], grid[iz][iy+1][0]])
                if ix == nx - 1:
                    bm.faces.new([grid[iz][iy][nx], grid[iz][iy+1][nx], grid[iz+1][iy+1][nx], grid[iz+1][iy][nx]])

    bm.to_mesh(mesh)
    bm.free()
    
    sub = obj.modifiers.new("Subsurf", 'SUBSURF')
    sub.levels = 2
    sub.render_levels = 2
    
    obj.data.materials.append(mat_cream)
    set_smooth(obj)
    return obj

# 5. Build Pillow
def build_pillow(name, center_pos, size_x, size_y, thickness, tilt_angle_x=0, rot_z=0, material=mat_white):
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    nx, ny, nz = 16, 16, 4
    hx, hy, hz = size_x / 2.0, size_y / 2.0, thickness / 2.0
    
    grid = []
    for iz in range(nz + 1):
        layer = []
        u_z = (iz / nz) * 2.0 - 1.0
        for iy in range(ny + 1):
            row = []
            u_y = (iy / ny) * 2.0 - 1.0
            for ix in range(nx + 1):
                u_x = (ix / nx) * 2.0 - 1.0
                
                x = u_x * hx
                y = u_y * hy
                
                envelope_x = math.cos(u_x * math.pi / 2.0)
                envelope_y = math.cos(u_y * math.pi / 2.0)
                bulge = envelope_x * envelope_y
                
                z = u_z * hz * (0.2 + 0.8 * bulge)
                edge_factor = (1.0 - abs(u_x)**3) * (1.0 - abs(u_y)**3)
                z *= (0.3 + 0.7 * edge_factor)
                
                wrinkle = 0.002 * math.sin(u_x * 8.0) * math.sin(u_y * 8.0) * bulge
                z += wrinkle
                
                row.append(bm.verts.new((x, y, z)))
            layer.append(row)
        grid.append(layer)
        
    for iz in range(nz):
        for iy in range(ny):
            for ix in range(nx):
                if iz == 0:
                    bm.faces.new([grid[0][iy][ix], grid[0][iy+1][ix], grid[0][iy+1][ix+1], grid[0][iy][ix+1]])
                if iz == nz - 1:
                    bm.faces.new([grid[nz][iy][ix], grid[nz][iy][ix+1], grid[nz][iy+1][ix+1], grid[nz][iy+1][ix]])
                if iy == 0:
                    bm.faces.new([grid[iz][0][ix], grid[iz][0][ix+1], grid[iz+1][0][ix+1], grid[iz+1][0][ix]])
                if iy == ny - 1:
                    bm.faces.new([grid[iz][ny][ix], grid[iz+1][ny][ix], grid[iz+1][ny][ix+1], grid[iz][ny][ix]])
                if ix == 0:
                    bm.faces.new([grid[iz][iy][0], grid[iz+1][iy][0], grid[iz+1][iy+1][0], grid[iz][iy+1][0]])
                if ix == nx - 1:
                    bm.faces.new([grid[iz][iy][nx], grid[iz][iy+1][nx], grid[iz+1][iy+1][nx], grid[iz+1][iy][nx]])

    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = center_pos
    obj.rotation_euler = (math.radians(tilt_angle_x), 0, math.radians(rot_z))
    
    sub = obj.modifiers.new("Subsurf", 'SUBSURF')
    sub.levels = 2
    sub.render_levels = 2
    
    obj.data.materials.append(material)
    set_smooth(obj)
    return obj

# Construct full Bed assembly
frame_obj = build_bed_frame()
mattress_obj = build_mattress()
blanket_obj = build_pink_blanket()
comforter_obj = build_folded_comforter()

# Main pillows at headboard
pillow_l = build_pillow("Pillow_Main_Left", (-0.36, 0.76, 0.63), size_x=0.60, size_y=0.38, thickness=0.14, tilt_angle_x=22, rot_z=-2, material=mat_white)
pillow_r = build_pillow("Pillow_Main_Right", (0.36, 0.76, 0.63), size_x=0.60, size_y=0.38, thickness=0.14, tilt_angle_x=22, rot_z=2, material=mat_white)

# Accent pillows arranged in front
accent_l = build_pillow("Pillow_Accent_Left", (-0.28, 0.58, 0.59), size_x=0.42, size_y=0.34, thickness=0.12, tilt_angle_x=32, rot_z=-6, material=mat_accent)
accent_r = build_pillow("Pillow_Accent_Right", (0.28, 0.58, 0.59), size_x=0.42, size_y=0.34, thickness=0.12, tilt_angle_x=32, rot_z=6, material=mat_accent)

# Hierarchy organization
for child in [mattress_obj, blanket_obj, comforter_obj, pillow_l, pillow_r, accent_l, accent_r]:
    child.parent = frame_obj