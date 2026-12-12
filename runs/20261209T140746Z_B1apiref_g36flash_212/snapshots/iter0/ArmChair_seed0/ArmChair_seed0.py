import bpy
import bmesh
import math
from mathutils import Vector

# ---------------------------------------------------------
# Scene Cleanup & Preparation
# ---------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)

for curve in list(bpy.data.curves):
    bpy.data.curves.remove(curve, do_unlink=True)

bpy.context.scene.cursor.location = (0, 0, 0)

created_objects = []

# ---------------------------------------------------------
# Procedural Mesh Construction Helpers
# ---------------------------------------------------------

def create_tapered_leg(name, location, rotation=(0, 0, 0), height=0.18, r_top=0.026, r_bot=0.015, cap_h=0.03):
    """Creates a turned/tapered wooden leg with a metallic accent cap at the base."""
    bm = bmesh.new()
    segments = 16
    top_verts, mid_verts, bot_verts = [], [], []
    
    for i in range(segments):
        ang = 2.0 * math.pi * i / segments
        ca, sa = math.cos(ang), math.sin(ang)
        top_verts.append(bm.verts.new((r_top * ca, r_top * sa, height)))
        r_mid = r_bot + (r_top - r_bot) * (cap_h / height)
        mid_verts.append(bm.verts.new((r_mid * ca, r_mid * sa, cap_h)))
        bot_verts.append(bm.verts.new((r_bot * ca, r_bot * sa, 0.0)))
        
    for i in range(segments):
        ni = (i + 1) % segments
        bm.faces.new([top_verts[i], top_verts[ni], mid_verts[ni], mid_verts[i]]).smooth = True
        bm.faces.new([mid_verts[i], mid_verts[ni], bot_verts[ni], bot_verts[i]]).smooth = True
        
    bm.faces.new(reversed(top_verts)).smooth = True
    bm.faces.new(bot_verts).smooth = True
    
    bm.normal_update()
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.rotation_euler = rotation
    bpy.context.collection.objects.link(obj)
    created_objects.append(obj)
    return obj


def create_upholstered_box(name, size, location=(0, 0, 0), rotation=(0, 0, 0), bevel_r=0.035, subsurf_lvl=1):
    """Creates a smooth upholstered structural frame box with rounded bevel edges."""
    w, d, h = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= w
        v.co.y *= d
        v.co.z *= h
    for f in bm.faces:
        f.smooth = True
    bm.normal_update()
    
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.rotation_euler = rotation
    bpy.context.collection.objects.link(obj)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = bevel_r
    bev.segments = 4
    bev.limit_method = 'NONE'
    
    if subsurf_lvl > 0:
        sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
        sub.levels = subsurf_lvl
        sub.render_levels = subsurf_lvl
        
    created_objects.append(obj)
    return obj


def create_plush_cushion(name, size, location=(0, 0, 0), rotation=(0, 0, 0), crown=0.035):
    """Creates a crowned seat/ottoman cushion with organic soft bulging geometry."""
    w, d, h = size
    bm = bmesh.new()
    sub_x, sub_y, sub_z = 8, 8, 4
    verts = {}
    
    for ix in range(sub_x + 1):
        u = ix / sub_x
        x = (u - 0.5) * w
        fx = math.sin(u * math.pi)
        for iy in range(sub_y + 1):
            v = iy / sub_y
            y = (v - 0.5) * d
            fy = math.sin(v * math.pi)
            for iz in range(sub_z + 1):
                w_factor = iz / sub_z
                z = (w_factor - 0.5) * h
                fz = math.sin(w_factor * math.pi)
                
                bulge_z = crown * fx * fy * (w_factor ** 1.2)
                bulge_xy = crown * 0.3 * fz * fx * fy
                
                px = x + (math.copysign(bulge_xy, x) if x != 0 else 0.0)
                py = y + (math.copysign(bulge_xy, y) if y != 0 else 0.0)
                pz = z + bulge_z
                
                verts[(ix, iy, iz)] = bm.verts.new((px, py, pz))
                
    # Top face grid (+Z)
    for ix in range(sub_x):
        for iy in range(sub_y):
            bm.faces.new([verts[(ix, iy, sub_z)], verts[(ix + 1, iy, sub_z)], verts[(ix + 1, iy + 1, sub_z)], verts[(ix, iy + 1, sub_z)]])
            
    # Bottom face grid (-Z)
    for ix in range(sub_x):
        for iy in range(sub_y):
            bm.faces.new([verts[(ix, iy, 0)], verts[(ix, iy + 1, 0)], verts[(ix + 1, iy + 1, 0)], verts[(ix + 1, iy, 0)]])
            
    # Front face grid (-Y)
    for ix in range(sub_x):
        for iz in range(sub_z):
            bm.faces.new([verts[(ix, 0, iz)], verts[(ix + 1, 0, iz)], verts[(ix + 1, 0, iz + 1)], verts[(ix, 0, iz + 1)]])
            
    # Back face grid (+Y)
    for ix in range(sub_x):
        for iz in range(sub_z):
            bm.faces.new([verts[(ix, sub_y, iz)], verts[(ix, sub_y, iz + 1)], verts[(ix + 1, sub_y, iz + 1)], verts[(ix + 1, sub_y, iz)]])
            
    # Left face grid (-X)
    for iy in range(sub_y):
        for iz in range(sub_z):
            bm.faces.new([verts[(0, iy, iz)], verts[(0, iy, iz + 1)], verts[(0, iy + 1, iz + 1)], verts[(0, iy + 1, iz)]])
            
    # Right face grid (+X)
    for iy in range(sub_y):
        for iz in range(sub_z):
            bm.faces.new([verts[(sub_x, iy, iz)], verts[(sub_x, iy + 1, iz)], verts[(sub_x, iy + 1, iz + 1)], verts[(sub_x, iy, iz + 1)]])

    for f in bm.faces:
        f.smooth = True

    bm.normal_update()
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.rotation_euler = rotation
    bpy.context.collection.objects.link(obj)
    
    sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 2
    sub.render_levels = 2
    
    created_objects.append(obj)
    return obj


def create_tufted_cushion(name, size, location=(0, 0, 0), rotation=(0, 0, 0), n_channels=5):
    """Creates a channel-tufted backrest cushion with vertical plush segments."""
    w, d, h = size
    bm = bmesh.new()
    sub_x = n_channels * 4
    sub_z = 8
    verts_front, verts_back = {}, {}
    
    for ix in range(sub_x + 1):
        u = ix / sub_x
        x = (u - 0.5) * w
        x_puff = (math.sin(u * n_channels * math.pi) ** 2) * 0.022
        
        for iz in range(sub_z + 1):
            v = iz / sub_z
            z = (v - 0.5) * h
            z_puff = math.sin(v * math.pi)
            total_puff = x_puff * z_puff
            
            yf = (d / 2.0) + total_puff
            if ix % 4 == 0 and 0 < ix < sub_x:
                yf -= 0.014 * z_puff
            yb = -d / 2.0 - (total_puff * 0.4)
            
            verts_front[(ix, iz)] = bm.verts.new((x, yf, z))
            verts_back[(ix, iz)] = bm.verts.new((x, yb, z))
            
    for ix in range(sub_x):
        for iz in range(sub_z):
            bm.faces.new([verts_front[(ix, iz)], verts_front[(ix + 1, iz)], verts_front[(ix + 1, iz + 1)], verts_front[(ix, iz + 1)]]).smooth = True
            bm.faces.new([verts_back[(ix, iz + 1)], verts_back[(ix + 1, iz + 1)], verts_back[(ix + 1, iz)], verts_back[(ix, iz)]]).smooth = True
            
    for iz in range(sub_z):
        bm.faces.new([verts_back[(0, iz)], verts_front[(0, iz)], verts_front[(0, iz + 1)], verts_back[(0, iz + 1)]]).smooth = True
        bm.faces.new([verts_front[(sub_x, iz)], verts_back[(sub_x, iz)], verts_back[(sub_x, iz + 1)], verts_front[(sub_x, iz + 1)]]).smooth = True
        
    for ix in range(sub_x):
        bm.faces.new([verts_back[(ix, 0)], verts_front[(ix, 0)], verts_front[(ix + 1, 0)], verts_back[(ix + 1, 0)]]).smooth = True
        bm.faces.new([verts_front[(ix, sub_z)], verts_back[(ix, sub_z)], verts_back[(ix + 1, sub_z)], verts_front[(ix + 1, sub_z)]]).smooth = True

    bm.normal_update()
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.rotation_euler = rotation
    bpy.context.collection.objects.link(obj)
    
    sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 2
    sub.render_levels = 2
    
    created_objects.append(obj)
    return obj


def create_piping_ring(name, location, size, radius=0.007, corner_r=0.035):
    """Generates piped seam trim following rounded rectangular cushion contours."""
    w, d = size[0], size[1]
    bm = bmesh.new()
    n_corner = 6
    hx = max(0.001, w / 2.0 - corner_r)
    hy = max(0.001, d / 2.0 - corner_r)
    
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
            pts.append(Vector((cx + corner_r * math.cos(a), cy + corner_r * math.sin(a), 0.0)))
            
    n_pipe = 8
    pipe_rings = []
    n_pts = len(pts)
    for i, p in enumerate(pts):
        p_prev = pts[(i - 1) % n_pts]
        p_next = pts[(i + 1) % n_pts]
        tangent = (p_next - p_prev).normalized()
        normal = Vector((-tangent.y, tangent.x, 0.0)).normalized()
        binormal = Vector((0.0, 0.0, 1.0))
        
        ring = []
        for j in range(n_pipe):
            ang = 2.0 * math.pi * j / n_pipe
            offset = (normal * math.cos(ang) + binormal * math.sin(ang)) * radius
            ring.append(bm.verts.new(p + offset))
        pipe_rings.append(ring)
        
    for i in range(n_pts):
        ni = (i + 1) % n_pts
        for j in range(n_pipe):
            nj = (j + 1) % n_pipe
            bm.faces.new([pipe_rings[i][j], pipe_rings[ni][j], pipe_rings[ni][nj], pipe_rings[i][nj]]).smooth = True
            
    bm.normal_update()
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    bpy.context.collection.objects.link(obj)
    created_objects.append(obj)
    return obj


# ---------------------------------------------------------
# Build Upholstered Armchair
# ---------------------------------------------------------

# 1. Tapered Wooden Legs
leg_positions = [
    ("Chair_Leg_FL", (-0.36, -0.32, 0.0), (0.10, -0.10, 0.0)),
    ("Chair_Leg_FR", (0.36, -0.32, 0.0), (0.10, 0.10, 0.0)),
    ("Chair_Leg_BL", (-0.36, 0.32, 0.0), (-0.10, -0.10, 0.0)),
    ("Chair_Leg_BR", (0.36, 0.32, 0.0), (-0.10, 0.10, 0.0)),
]
for name, pos, rot in leg_positions:
    create_tapered_leg(name, location=pos, rotation=rot, height=0.18, r_top=0.026, r_bot=0.015)

# 2. Lower Main Frame & Piping Seam
create_upholstered_box("Chair_Base_Frame", size=(0.88, 0.82, 0.14), location=(0.0, 0.0, 0.25), bevel_r=0.035)
create_piping_ring("Chair_Base_Piping", location=(0.0, 0.0, 0.32), size=(0.88, 0.82), radius=0.007)

# 3. Two Raised Armrests & Piping Seams
create_upholstered_box("Armrest_Left", size=(0.14, 0.82, 0.34), location=(-0.38, 0.0, 0.46), bevel_r=0.045)
create_piping_ring("Armrest_Left_Piping", location=(-0.38, 0.0, 0.63), size=(0.14, 0.82), radius=0.006)

create_upholstered_box("Armrest_Right", size=(0.14, 0.82, 0.34), location=(0.38, 0.0, 0.46), bevel_r=0.045)
create_piping_ring("Armrest_Right_Piping", location=(0.38, 0.0, 0.63), size=(0.14, 0.82), radius=0.006)

# 4. Cushioned Seat & Perimeter Welts
create_plush_cushion("Seat_Cushion", size=(0.62, 0.72, 0.15), location=(0.0, -0.04, 0.39), crown=0.032)
create_piping_ring("Seat_Piping_Top", location=(0.0, -0.04, 0.465), size=(0.62, 0.72), radius=0.006)
create_piping_ring("Seat_Piping_Bot", location=(0.0, -0.04, 0.32), size=(0.62, 0.72), radius=0.006)

# 5. Reclined Backrest Frame Shell & Channel-Tufted Cushion
recline_angle = math.radians(11.0)
create_upholstered_box("Backrest_Shell", size=(0.88, 0.10, 0.58), location=(0.0, 0.36, 0.61), rotation=(recline_angle, 0.0, 0.0), bevel_r=0.035)
create_tufted_cushion("Backrest_Cushion", size=(0.62, 0.14, 0.52), location=(0.0, 0.29, 0.62), rotation=(recline_angle, 0.0, 0.0), n_channels=5)

# ---------------------------------------------------------
# Build Matching Ottoman / Footrest
# ---------------------------------------------------------
ottoman_y = -0.92

# 1. Ottoman Legs
ottoman_leg_positions = [
    ("Ottoman_Leg_FL", (-0.28, ottoman_y - 0.18, 0.0), (0.10, -0.10, 0.0)),
    ("Ottoman_Leg_FR", (0.28, ottoman_y - 0.18, 0.0), (0.10, 0.10, 0.0)),
    ("Ottoman_Leg_BL", (-0.28, ottoman_y + 0.18, 0.0), (-0.10, -0.10, 0.0)),
    ("Ottoman_Leg_BR", (0.28, ottoman_y + 0.18, 0.0), (-0.10, 0.10, 0.0)),
]
for name, pos, rot in ottoman_leg_positions:
    create_tapered_leg(name, location=pos, rotation=rot, height=0.18, r_top=0.026, r_bot=0.015)

# 2. Ottoman Base Frame & Piping
create_upholstered_box("Ottoman_Base_Frame", size=(0.68, 0.50, 0.14), location=(0.0, ottoman_y, 0.25), bevel_r=0.035)
create_piping_ring("Ottoman_Base_Piping", location=(0.0, ottoman_y, 0.32), size=(0.68, 0.50), radius=0.007)

# 3. Plush Ottoman Cushion & Seams
create_plush_cushion("Ottoman_Cushion", size=(0.66, 0.48, 0.14), location=(0.0, ottoman_y, 0.39), crown=0.028)
create_piping_ring("Ottoman_Piping_Top", location=(0.0, ottoman_y, 0.46), size=(0.66, 0.48), radius=0.006)
create_piping_ring("Ottoman_Piping_Bot", location=(0.0, ottoman_y, 0.32), size=(0.66, 0.48), radius=0.006)

# ---------------------------------------------------------
# Final Assembly into Unified Mesh Model
# ---------------------------------------------------------
bpy.ops.object.select_all(action='DESELECT')
for obj in created_objects:
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    for mod in list(obj.modifiers):
        if mod.type == 'SUBSURF' and mod.levels == 0:
            continue
        try:
            bpy.ops.object.modifier_apply(modifier=mod.name)
        except Exception:
            pass
    obj.select_set(False)

for obj in created_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = created_objects[0]
bpy.ops.object.join()

final_armchair_model = bpy.context.view_layer.objects.active
final_armchair_model.name = "Armchair_With_Ottoman"

bpy.ops.object.select_all(action='DESELECT')
final_armchair_model.select_set(True)
bpy.context.view_layer.objects.active = final_armchair_model
