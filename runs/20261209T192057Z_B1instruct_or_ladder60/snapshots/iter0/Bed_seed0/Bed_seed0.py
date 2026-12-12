import bpy
import bmesh
import math

# Clear default scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# Helper function to create materials
def create_material(name, color_rgba, roughness=0.5):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color_rgba
        bsdf.inputs['Roughness'].default_value = roughness
    return mat

# Materials setup
mat_wood = create_material("WoodFrame", (0.32, 0.18, 0.10, 1.0), roughness=0.35)
mat_green = create_material("MattressGreen", (0.22, 0.42, 0.28, 1.0), roughness=0.65)
mat_white = create_material("PillowWhite", (0.95, 0.94, 0.92, 1.0), roughness=0.5)
mat_pink = create_material("BlanketPink", (0.88, 0.62, 0.66, 1.0), roughness=0.7)
mat_cream = create_material("ComforterCream", (0.92, 0.89, 0.83, 1.0), roughness=0.6)
mat_accent = create_material("AccentPillow", (0.75, 0.48, 0.52, 1.0), roughness=0.55)

def set_smooth(obj):
    if hasattr(obj.data, "polygons"):
        for poly in obj.data.polygons:
            poly.use_smooth = True

# Structured 3D quad box helper
def add_grid_box(bm, x_range, y_range, z_range, segments=(1, 1, 1)):
    nx, ny, nz = segments
    x0, x1 = x_range
    y0, y1 = y_range
    z0, z1 = z_range
    
    grid = {}
    for iz in range(nz + 1):
        tz = iz / nz
        z = z0 + tz * (z1 - z0)
        for iy in range(ny + 1):
            ty = iy / ny
            y = y0 + ty * (y1 - y0)
            for ix in range(nx + 1):
                tx = ix / nx
                x = x0 + tx * (x1 - x0)
                grid[(ix, iy, iz)] = bm.verts.new((x, y, z))
                
    # Bottom face (z = 0)
    for iy in range(ny):
        for ix in range(nx):
            bm.faces.new([
                grid[(ix, iy, 0)],
                grid[(ix+1, iy, 0)],
                grid[(ix+1, iy+1, 0)],
                grid[(ix, iy+1, 0)]
            ])
            
    # Top face (z = nz)
    for iy in range(ny):
        for ix in range(nx):
            bm.faces.new([
                grid[(ix, iy, nz)],
                grid[(ix, iy+1, nz)],
                grid[(ix+1, iy+1, nz)],
                grid[(ix+1, iy, nz)]
            ])
            
    # Front face (y = 0)
    for iz in range(nz):
        for ix in range(nx):
            bm.faces.new([
                grid[(ix, 0, iz)],
                grid[(ix, 0, iz+1)],
                grid[(ix+1, 0, iz+1)],
                grid[(ix+1, 0, iz)]
            ])
            
    # Back face (y = ny)
    for iz in range(nz):
        for ix in range(nx):
            bm.faces.new([
                grid[(ix, ny, iz)],
                grid[(ix+1, ny, iz)],
                grid[(ix+1, ny, iz+1)],
                grid[(ix, ny, iz+1)]
            ])
            
    # Left face (x = 0)
    for iz in range(nz):
        for iy in range(ny):
            bm.faces.new([
                grid[(0, iy, iz)],
                grid[(0, iy+1, iz)],
                grid[(0, iy+1, iz+1)],
                grid[(0, iy, iz+1)]
            ])
            
    # Right face (x = nx)
    for iz in range(nz):
        for iy in range(ny):
            bm.faces.new([
                grid[(nx, iy, iz)],
                grid[(nx, iy, iz+1)],
                grid[(nx, iy+1, iz+1)],
                grid[(nx, iy+1, iz)]
            ])
            
    return grid

# Simple unsegmented quad box helper
def create_box(bm, x_min, x_max, y_min, y_max, z_min, z_max):
    add_grid_box(bm, (x_min, x_max), (y_min, y_max), (z_min, z_max), (1, 1, 1))

# Tapered leg and decorative post builder
def build_leg_and_post(bm, center_x, center_y, z_bottom, z_taper, z_top, is_tall=True):
    w_bot = 0.040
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
        w_c2 = w_mid * 0.75
        v_c2 = [
            bm.verts.new((center_x - w_c2/2, center_y - w_c2/2, z_c2)),
            bm.verts.new((center_x + w_c2/2, center_y - w_c2/2, z_c2)),
            bm.verts.new((center_x + w_c2/2, center_y + w_c2/2, z_c2)),
            bm.verts.new((center_x - w_c2/2, center_y + w_c2/2, z_c2)),
        ]
        for i in range(4):
            bm.faces.new([v_c1[i], v_c1[(i+1)%4], v_c2[(i+1)%4], v_c2[i]])
        bm.faces.new(v_c2)
    else:
        z_c1 = z_top + 0.015
        w_c1 = w_mid * 1.08
        v_c1 = [
            bm.verts.new((center_x - w_c1/2, center_y - w_c1/2, z_c1)),
            bm.verts.new((center_x + w_c1/2, center_y - w_c1/2, z_c1)),
            bm.verts.new((center_x + w_c1/2, center_y + w_c1/2, z_c1)),
            bm.verts.new((center_x - w_c1/2, center_y + w_c1/2, z_c1)),
        ]
        for i in range(4):
            bm.faces.new([v_top[i], v_top[(i+1)%4], v_c1[(i+1)%4], v_c1[i]])
        bm.faces.new(v_c1)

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

# 1. Build Wooden Bed Frame
def build_bed_frame():
    mesh = bpy.data.meshes.new("FrameMesh")
    obj = bpy.data.objects.new("BedFrame", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    # Four Tapered Corner Legs & Posts
    build_leg_and_post(bm, center_x=-0.77, center_y=0.995, z_bottom=0.0, z_taper=0.25, z_top=1.12, is_tall=True)
    build_leg_and_post(bm, center_x=0.77, center_y=0.995, z_bottom=0.0, z_taper=0.25, z_top=1.12, is_tall=True)
    build_leg_and_post(bm, center_x=-0.77, center_y=-0.995, z_bottom=0.0, z_taper=0.25, z_top=0.55, is_tall=False)
    build_leg_and_post(bm, center_x=0.77, center_y=-0.995, z_bottom=0.0, z_taper=0.25, z_top=0.55, is_tall=False)
    
    # Side Rails
    create_box(bm, x_min=-0.79, x_max=-0.74, y_min=-0.96, y_max=0.96, z_min=0.25, z_max=0.40)
    create_box(bm, x_min=0.74, x_max=0.79, y_min=-0.96, y_max=0.96, z_min=0.25, z_max=0.40)
    
    # Decorative Headboard Frame & Slats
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
                   
    # Internal Support Slats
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
    nx, ny, nz = 16, 24, 4
    x0, x1 = -0.73, 0.73
    y0, y1 = -0.94, 0.94
    z0, z1 = 0.29, 0.51
    
    grid = add_grid_box(bm, (x0, x1), (y0, y1), (z0, z1), (nx, ny, nz))
    
    for (ix, iy, iz), v in grid.items():
        ux = (ix / nx) * 2.0 - 1.0
        uy = (iy / ny) * 2.0 - 1.0
        uz = (iz / nz) * 2.0 - 1.0
        
        # Soft pillow-top crown
        bulge_z = 0.012 * (1.0 - ux**4) * (1.0 - uy**4)
        if uz > 0:
            v.co.z += bulge_z
        else:
            v.co.z -= bulge_z
            
        # Side cushion bulge
        bulge_xy = 0.008 * (1.0 - uz**2)
        if abs(ux) > 0.7:
            v.co.x += math.copysign(bulge_xy * (abs(ux) - 0.7) / 0.3, ux)
        if abs(uy) > 0.7:
            v.co.y += math.copysign(bulge_xy * (abs(uy) - 0.7) / 0.3, uy)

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
    nx, ny = 24, 28
    
    grid = {}
    for iy in range(ny + 1):
        vy = iy / ny
        if vy < 0.20:
            t = vy / 0.20
            y = -0.99 + t * 0.04
            z_base = 0.31 + (t**1.8) * (0.515 - 0.31)
        else:
            t = (vy - 0.20) / 0.80
            y = -0.95 + t * (0.28 - (-0.95))
            z_base = 0.518
            
        for ix in range(nx + 1):
            vx = ix / nx
            if vx < 0.15:
                tx = vx / 0.15
                x = -0.79 + tx * 0.06
                z = z_base - (1.0 - tx)**1.8 * (z_base - 0.31)
            elif vx > 0.85:
                tx = (vx - 0.85) / 0.15
                x = 0.73 + tx * 0.06
                z = z_base - (tx)**1.8 * (z_base - 0.31)
            else:
                tx = (vx - 0.15) / 0.70
                x = -0.73 + tx * (0.73 - (-0.73))
                z = z_base
                
            wave = 0.005 * math.sin(x * 14.0 + y * 8.0) + 0.003 * math.cos(x * 22.0)
            z += wave
            
            grid[(ix, iy)] = bm.verts.new((x, y, z))
            
    for iy in range(ny):
        for ix in range(nx):
            bm.faces.new([
                grid[(ix, iy)],
                grid[(ix+1, iy)],
                grid[(ix+1, iy+1)],
                grid[(ix, iy+1)]
            ])
            
    bm.to_mesh(mesh)
    bm.free()
    
    sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = 0.008
    sol.offset = -1
    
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
    nx, ny, nz = 24, 16, 4
    x0, x1 = -0.74, 0.74
    y0, y1 = 0.08, 0.50
    z0, z1 = 0.52, 0.60
    
    grid = add_grid_box(bm, (x0, x1), (y0, y1), (z0, z1), (nx, ny, nz))
    
    for (ix, iy, iz), v in grid.items():
        ux = (ix / nx)
        uy = (iy / ny)
        uz = (iz / nz)
        
        if ux < 0.12:
            tx = ux / 0.12
            v.co.x = -0.78 + tx * 0.04
            v.co.z -= (1.0 - tx)**2 * 0.07
        elif ux > 0.88:
            tx = (ux - 0.88) / 0.12
            v.co.x = 0.74 + tx * 0.04
            v.co.z -= (tx)**2 * 0.07
            
        quilt = (math.sin(ux * math.pi * 8)**2) * (math.sin(uy * math.pi * 5)**2)
        puff = quilt * 0.012
        if uz > 0.5:
            v.co.z += puff
        else:
            v.co.z -= puff * 0.5
            
        if uy < 0.25:
            fold_factor = math.sin((1.0 - uy/0.25) * math.pi / 2)
            v.co.y -= 0.015 * fold_factor

    bm.to_mesh(mesh)
    bm.free()
    
    sub = obj.modifiers.new("Subsurf", 'SUBSURF')
    sub.levels = 2
    sub.render_levels = 2
    
    obj.data.materials.append(mat_cream)
    set_smooth(obj)
    return obj

# 5. Build Soft Pillow Helper
def build_pillow(name, center_pos, size_x, size_y, thickness, tilt_angle_x=0, rot_z=0, material=mat_white):
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    nx, ny, nz = 16, 16, 4
    hx, hy, hz = size_x / 2.0, size_y / 2.0, thickness / 2.0
    
    grid = add_grid_box(bm, (-hx, hx), (-hy, hy), (-hz, hz), (nx, ny, nz))
    
    for (ix, iy, iz), v in grid.items():
        ux = (ix / nx) * 2.0 - 1.0
        uy = (iy / ny) * 2.0 - 1.0
        
        bulge_xy = math.cos(ux * math.pi / 2.0) * math.cos(uy * math.pi / 2.0)
        v.co.z *= (0.2 + 0.8 * bulge_xy)
        v.co.z += 0.0025 * math.sin(ux * 9.0) * math.sin(uy * 9.0) * bulge_xy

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

# Assemble full bed
frame_obj = build_bed_frame()
mattress_obj = build_mattress()
blanket_obj = build_pink_blanket()
comforter_obj = build_folded_comforter()

# Main sleeping pillows at headboard
pillow_l = build_pillow("Pillow_Main_Left", (-0.36, 0.76, 0.63), size_x=0.60, size_y=0.38, thickness=0.14, tilt_angle_x=22, rot_z=-2, material=mat_white)
pillow_r = build_pillow("Pillow_Main_Right", (0.36, 0.76, 0.63), size_x=0.60, size_y=0.38, thickness=0.14, tilt_angle_x=22, rot_z=2, material=mat_white)

# Decorative accent pillows in front
accent_l = build_pillow("Pillow_Accent_Left", (-0.28, 0.58, 0.59), size_x=0.42, size_y=0.34, thickness=0.12, tilt_angle_x=32, rot_z=-6, material=mat_accent)
accent_r = build_pillow("Pillow_Accent_Right", (0.28, 0.58, 0.59), size_x=0.42, size_y=0.34, thickness=0.12, tilt_angle_x=32, rot_z=6, material=mat_accent)

# Hierarchy setup
for child in [mattress_obj, blanket_obj, comforter_obj, pillow_l, pillow_r, accent_l, accent_r]:
    child.parent = frame_obj
