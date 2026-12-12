import bpy
import bmesh
import math
from mathutils import Vector, Euler, Matrix

# ---------------------------------------------------------
# Scene Setup & Cleanup
# ---------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)

for curve in list(bpy.data.curves):
    bpy.data.curves.remove(curve, do_unlink=True)

bpy.context.scene.cursor.location = (0, 0, 0)

# Create Root Collection / Parent Assembly
root_empty = bpy.data.objects.new("Armchair_With_Ottoman", None)
bpy.context.collection.objects.link(root_empty)

# ---------------------------------------------------------
# Helper Functions
# ---------------------------------------------------------

def link_and_parent(obj, parent):
    if obj.name not in bpy.context.collection.objects:
        bpy.context.collection.objects.link(obj)
    obj.parent = parent

def create_tapered_leg(name, height=0.16, r_top=0.028, r_bot=0.015, cap_height=0.025):
    """Creates a tapered wooden style leg with a brass foot cap."""
    bm = bmesh.new()
    segments = 16
    
    top_verts = []
    mid_verts = []
    bot_verts = []
    
    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        ca, sa = math.cos(angle), math.sin(angle)
        
        top_verts.append(bm.verts.new((r_top * ca, r_top * sa, height)))
        
        r_cap = r_bot + (r_top - r_bot) * (cap_height / height)
        mid_verts.append(bm.verts.new((r_cap * ca, r_cap * sa, cap_height)))
        
        bot_verts.append(bm.verts.new((r_bot * ca, r_bot * sa, 0.0)))
        
    for i in range(segments):
        ni = (i + 1) % segments
        # Main leg shaft
        f1 = bm.faces.new([top_verts[i], top_verts[ni], mid_verts[ni], mid_verts[i]])
        f1.smooth = True
        # Bottom metal cap
        f2 = bm.faces.new([mid_verts[i], mid_verts[ni], bot_verts[ni], bot_verts[i]])
        f2.smooth = True
        
    f_top = bm.faces.new(reversed(top_verts))
    f_bot = bm.faces.new(bot_verts)
    f_top.smooth = True
    f_bot.smooth = True
    
    bm.normal_update()
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    return obj


def create_upholstered_box(name, width, depth, height, bevel_r=0.03, subsurf_lvl=2):
    """Creates a soft upholstered box with rounded edges."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    for v in bm.verts:
        v.co.x *= width
        v.co.y *= depth
        v.co.z *= height
        
    for f in bm.faces:
        f.smooth = True
        
    bm.normal_update()
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = bevel_r
    bev.segments = 4
    bev.limit_method = 'NONE'
    
    sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = subsurf_lvl
    sub.render_levels = subsurf_lvl
    
    return obj


def create_plush_cushion(name, width, depth, height, sub_x=8, sub_y=8, sub_z=4, crown=0.035):
    """Creates a crowned, plush seat cushion with rounded puffiness."""
    bm = bmesh.new()
    verts = {}
    
    for ix in range(sub_x + 1):
        u = ix / sub_x
        x = (u - 0.5) * width
        fx = math.sin(u * math.pi)
        
        for iy in range(sub_y + 1):
            v = iy / sub_y
            y = (v - 0.5) * depth
            fy = math.sin(v * math.pi)
            
            for iz in range(sub_z + 1):
                w = iz / sub_z
                z = (w - 0.5) * height
                fz = math.sin(w * math.pi)
                
                bulge_z = crown * fx * fy * (w ** 1.3)
                bulge_xy = crown * 0.35 * fz * (fx * fy)
                
                px = x + (math.copysign(bulge_xy * (fx**2), x) if x != 0 else 0)
                py = y + (math.copysign(bulge_xy * (fy**2), y) if y != 0 else 0)
                pz = z + bulge_z
                
                verts[(ix, iy, iz)] = bm.verts.new((px, py, pz))
                
    # Faces creation for 6 sides
    def add_quad_grid(u_range, v_range, get_vert_func):
        for u_idx in u_range:
            for v_idx in v_range:
                v1 = get_vert_func(u_idx, v_idx)
                v2 = get_vert_func(u_idx + 1, v_idx)
                v3 = get_vert_func(u_idx + 1, v_idx + 1)
                v4 = get_vert_func(u_idx, v_idx + 1)
                f = bm.faces.new([v1, v2, v3, v4])
                f.smooth = True

    add_quad_grid(range(sub_x), range(sub_y), lambda x, y: verts[(x, y, sub_z)])
    add_quad_grid(range(sub_x), range(sub_y), lambda x, y: verts[(x, y + 1, 0)])
    add_quad_grid(range(sub_x), range(sub_z), lambda x, z: verts[(x, 0, z)])
    add_quad_grid(range(sub_x), range(sub_z), lambda x, z: verts[(x, sub_y, z + 1)])
    add_quad_grid(range(sub_y), range(sub_z), lambda y, z: verts[(0, y + 1, z)])
    add_quad_grid(range(sub_y), range(sub_z), lambda y, z: verts[(sub_x, y, z)])

    bm.normal_update()
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    
    sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 2
    sub.render_levels = 2
    
    return obj


def create_channel_tufted_cushion(name, width, height, depth, n_channels=5, sub_z=6):
    """Creates a backrest cushion with vertical channel tufting."""
    bm = bmesh.new()
    nx = n_channels * 4 + 1
    nz = sub_z * 2 + 1
    
    verts_front = {}
    verts_back = {}
    
    for ix in range(nx):
        u = ix / (nx - 1)
        x = (u - 0.5) * width
        
        # Channel puff wave pattern
        x_puff = (math.sin(u * n_channels * math.pi) ** 2) * 0.022
        
        for iz in range(nz):
            v = iz / (nz - 1)
            z = (v - 0.5) * height
            z_puff = math.sin(v * math.pi)
            
            total_puff = x_puff * z_puff
            
            yf = depth / 2.0 + total_puff
            if ix % 4 == 0 and 0 < ix < nx - 1:
                yf -= 0.014 * z_puff
                
            yb = -depth / 2.0 - (total_puff * 0.4)
            
            verts_front[(ix, iz)] = bm.verts.new((x, yf, z))
            verts_back[(ix, iz)] = bm.verts.new((x, yb, z))
            
    for ix in range(nx - 1):
        for iz in range(nz - 1):
            f1 = bm.faces.new([
                verts_front[(ix, iz)],
                verts_front[(ix + 1, iz)],
                verts_front[(ix + 1, iz + 1)],
                verts_front[(ix, iz + 1)]
            ])
            f2 = bm.faces.new([
                verts_back[(ix, iz + 1)],
                verts_back[(ix + 1, iz + 1)],
                verts_back[(ix + 1, iz)],
                verts_back[(ix, iz)]
            ])
            f1.smooth = True
            f2.smooth = True
            
    for iz in range(nz - 1):
        bm.faces.new([verts_back[(0, iz)], verts_front[(0, iz)], verts_front[(0, iz + 1)], verts_back[(0, iz + 1)]]).smooth = True
        bm.faces.new([verts_front[(nx-1, iz)], verts_back[(nx-1, iz)], verts_back[(nx-1, iz + 1)], verts_front[(nx-1, iz + 1)]]).smooth = True
        
    for ix in range(nx - 1):
        bm.faces.new([verts_back[(ix, 0)], verts_front[(ix, 0)], verts_front[(ix + 1, 0)], verts_back[(ix + 1, 0)]]).smooth = True
        bm.faces.new([verts_front[(ix, nz-1)], verts_back[(ix, nz-1)], verts_back[(ix + 1, nz-1)], verts_front[(ix + 1, nz-1)]]).smooth = True

    bm.normal_update()
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 2
    sub.render_levels = 2
    return obj


def create_piping_ring(name, width, depth, radius=0.007, corner_r=0.035, z_pos=0.0):
    """Generates welt seam piping around rectangular cushion outlines."""
    bm = bmesh.new()
    n_corner = 6
    hx = max(0.001, width / 2.0 - corner_r)
    hy = max(0.001, depth / 2.0 - corner_r)
    
    corners = [
        (hx, hy, 0.0),
        (-hx, hy, 0.5 * math.pi),
        (-hx, -hy, math.pi),
        (hx, -hy, 1.5 * math.pi)
    ]
    
    pts = []
    for cx, cy, start_angle in corners:
        for i in range(n_corner):
            a = start_angle + (0.5 * math.pi * i / (n_corner - 1))
            pts.append(Vector((cx + corner_r * math.cos(a), cy + corner_r * math.sin(a), z_pos)))
            
    n_pipe = 8
    pipe_rings = []
    for i, p in enumerate(pts):
        p_prev = pts[(i - 1) % len(pts)]
        p_next = pts[(i + 1) % len(pts)]
        tangent = (p_next - p_prev).normalized()
        normal = Vector((-tangent.y, tangent.x, 0.0)).normalized()
        binormal = Vector((0.0, 0.0, 1.0))
        
        ring = []
        for j in range(n_pipe):
            ang = 2.0 * math.pi * j / n_pipe
            offset = (normal * math.cos(ang) + binormal * math.sin(ang)) * radius
            ring.append(bm.verts.new(p + offset))
        pipe_rings.append(ring)
        
    for i in range(len(pts)):
        ni = (i + 1) % len(pts)
        for j in range(n_pipe):
            nj = (j + 1) % n_pipe
            f = bm.faces.new([
                pipe_rings[i][j],
                pipe_rings[ni][j],
                pipe_rings[ni][nj],
                pipe_rings[i][nj]
            ])
            f.smooth = True
            
    bm.normal_update()
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    return obj


# ---------------------------------------------------------
# Build Armchair
# ---------------------------------------------------------

# 1. Chair Legs
leg_positions = [
    ("Chair_Leg_FL", (-0.36, -0.32, 0.0), 0.12, -0.12),
    ("Chair_Leg_FR", (0.36, -0.32, 0.0), -0.12, -0.12),
    ("Chair_Leg_BL", (-0.36, 0.32, 0.0), 0.12, 0.12),
    ("Chair_Leg_BR", (0.36, 0.32, 0.0), -0.12, 0.12),
]

for name, pos, rot_y, rot_x in leg_positions:
    leg = create_tapered_leg(name, height=0.16, r_top=0.026, r_bot=0.015)
    leg.location = pos
    leg.rotation_euler = (rot_x, rot_y, 0.0)
    link_and_parent(leg, root_empty)

# 2. Chair Base Frame
chair_base = create_upholstered_box("Chair_Base_Frame", width=0.88, depth=0.82, height=0.14, bevel_r=0.035)
chair_base.location = (0.0, 0.0, 0.22)
link_and_parent(chair_base, root_empty)

base_piping = create_piping_ring("Chair_Base_Piping", width=0.88, depth=0.82, radius=0.007, z_pos=0.29)
link_and_parent(base_piping, root_empty)

# 3. Armrests (Left & Right)
arm_left = create_upholstered_box("Armrest_Left", width=0.14, depth=0.82, height=0.34, bevel_r=0.045)
arm_left.location = (-0.38, 0.0, 0.43)
link_and_parent(arm_left, root_empty)

arm_left_piping = create_piping_ring("Armrest_Left_Piping", width=0.14, depth=0.82, radius=0.006, z_pos=0.60)
arm_left_piping.location = (-0.38, 0.0, 0.0)
link_and_parent(arm_left_piping, root_empty)

arm_right = create_upholstered_box("Armrest_Right", width=0.14, depth=0.82, height=0.34, bevel_r=0.045)
arm_right.location = (0.38, 0.0, 0.43)
link_and_parent(arm_right, root_empty)

arm_right_piping = create_piping_ring("Armrest_Right_Piping", width=0.14, depth=0.82, radius=0.006, z_pos=0.60)
arm_right_piping.location = (0.38, 0.0, 0.0)
link_and_parent(arm_right_piping, root_empty)

# 4. Seat Cushion
seat_cushion = create_plush_cushion("Seat_Cushion", width=0.62, depth=0.72, height=0.15, crown=0.032)
seat_cushion.location = (0.0, -0.04, 0.35)
link_and_parent(seat_cushion, root_empty)

seat_piping_top = create_piping_ring("Seat_Piping_Top", width=0.62, depth=0.72, radius=0.006, z_pos=0.425)
seat_piping_top.location = (0.0, -0.04, 0.0)
link_and_parent(seat_piping_top, root_empty)

seat_piping_bot = create_piping_ring("Seat_Piping_Bottom", width=0.62, depth=0.72, radius=0.006, z_pos=0.28)
seat_piping_bot.location = (0.0, -0.04, 0.0)
link_and_parent(seat_piping_bot, root_empty)

# 5. Backrest Frame & Cushion (Reclined)
recline_angle = math.radians(11.0)

back_shell = create_upholstered_box("Backrest_Shell", width=0.88, depth=0.10, height=0.58, bevel_r=0.035)
back_shell.location = (0.0, 0.36, 0.57)
back_shell.rotation_euler = (recline_angle, 0.0, 0.0)
link_and_parent(back_shell, root_empty)

back_cushion = create_channel_tufted_cushion("Backrest_Cushion", width=0.62, height=0.52, depth=0.14, n_channels=5)
back_cushion.location = (0.0, 0.29, 0.58)
back_cushion.rotation_euler = (recline_angle, 0.0, 0.0)
link_and_parent(back_cushion, root_empty)


# ---------------------------------------------------------
# Build Matching Ottoman / Footrest
# ---------------------------------------------------------
ottoman_y = -0.92

# 1. Ottoman Legs
ottoman_leg_positions = [
    ("Ottoman_Leg_FL", (-0.28, ottoman_y - 0.18, 0.0), 0.12, -0.12),
    ("Ottoman_Leg_FR", (0.28, ottoman_y - 0.18, 0.0), -0.12, -0.12),
    ("Ottoman_Leg_BL", (-0.28, ottoman_y + 0.18, 0.0), 0.12, 0.12),
    ("Ottoman_Leg_BR", (0.28, ottoman_y + 0.18, 0.0), -0.12, 0.12),
]

for name, pos, rot_y, rot_x in ottoman_leg_positions:
    leg = create_tapered_leg(name, height=0.16, r_top=0.026, r_bot=0.015)
    leg.location = pos
    leg.rotation_euler = (rot_x, rot_y, 0.0)
    link_and_parent(leg, root_empty)

# 2. Ottoman Base Frame
ottoman_base = create_upholstered_box("Ottoman_Base_Frame", width=0.68, depth=0.50, height=0.14, bevel_r=0.035)
ottoman_base.location = (0.0, ottoman_y, 0.22)
link_and_parent(ottoman_base, root_empty)

ottoman_base_piping = create_piping_ring("Ottoman_Base_Piping", width=0.68, depth=0.50, radius=0.007, z_pos=0.29)
ottoman_base_piping.location = (0.0, ottoman_y, 0.0)
link_and_parent(ottoman_base_piping, root_empty)

# 3. Ottoman Cushion
ottoman_cushion = create_plush_cushion("Ottoman_Cushion", width=0.66, depth=0.48, height=0.14, crown=0.028)
ottoman_cushion.location = (0.0, ottoman_y, 0.35)
link_and_parent(ottoman_cushion, root_empty)

ottoman_piping_top = create_piping_ring("Ottoman_Piping_Top", width=0.66, depth=0.48, radius=0.006, z_pos=0.42)
ottoman_piping_top.location = (0.0, ottoman_y, 0.0)
link_and_parent(ottoman_piping_top, root_empty)

ottoman_piping_bot = create_piping_ring("Ottoman_Piping_Bottom", width=0.66, depth=0.48, radius=0.006, z_pos=0.28)
ottoman_piping_bot.location = (0.0, ottoman_y, 0.0)
link_and_parent(ottoman_piping_bot, root_empty)

# ---------------------------------------------------------
# Final View Layer & Selection Check
# ---------------------------------------------------------
bpy.context.view_layer.objects.active = root_empty
root_empty.select_set(True)
