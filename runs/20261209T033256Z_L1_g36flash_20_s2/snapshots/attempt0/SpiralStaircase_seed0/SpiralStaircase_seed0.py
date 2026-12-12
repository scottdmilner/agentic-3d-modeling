import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing objects and mesh/curve data
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for collection in (bpy.data.meshes, bpy.data.curves, bpy.data.materials):
    for item in list(collection):
        collection.remove(item)

# Staircase parameters
num_steps = 32
step_angle_deg = 15.0
step_angle = math.radians(step_angle_deg)
step_height = 0.18
r_pole = 0.12
r_outer = 1.30
tread_thick = 0.04
handrail_h = 0.95
handrail_r = r_outer - 0.07

def create_lathe_object(name, profile_2d, segments=24):
    """Creates a revolved mesh from a 2D profile list of (r, z) points."""
    bm = bmesh.new()
    verts = [bm.verts.new((pt[0], 0.0, pt[1])) for pt in profile_2d]
    edges = [bm.edges.new((verts[i], verts[i+1])) for i in range(len(verts)-1)]
    
    bmesh.ops.spin(
        bm,
        geom=verts + edges,
        angle=math.pi * 2,
        steps=segments,
        axis=(0, 0, 1),
        cent=(0, 0, 0)
    )
    
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
    
    for f in bm.faces:
        f.smooth = True
        
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    return bpy.data.objects.new(name, mesh)

def create_tread_mesh(r_inner, r_outer, step_angle_rad, tread_thick, sleeve_height):
    """Creates a single wedge-shaped tread with a central collar sleeve and support bracket."""
    bm = bmesh.new()
    
    overlap = math.radians(2.0)
    a_start = -overlap / 2.0
    a_end = step_angle_rad + overlap / 2.0
    
    arc_steps = 6
    rad_steps = 4
    
    # 1. Tread Plate Top & Bottom
    top_grid = []
    bot_grid = []
    
    for i in range(rad_steps + 1):
        r = r_inner + (r_outer - r_inner) * (i / rad_steps)
        top_row = []
        bot_row = []
        for j in range(arc_steps + 1):
            ang = a_start + (a_end - a_start) * (j / arc_steps)
            x = r * math.cos(ang)
            y = r * math.sin(ang)
            
            v_top = bm.verts.new((x, y, 0.0))
            v_bot = bm.verts.new((x, y, -tread_thick))
            top_row.append(v_top)
            bot_row.append(v_bot)
        top_grid.append(top_row)
        bot_grid.append(bot_row)
        
    for i in range(rad_steps):
        for j in range(arc_steps):
            v_t0, v_t1 = top_grid[i][j], top_grid[i+1][j]
            v_t2, v_t3 = top_grid[i+1][j+1], top_grid[i][j+1]
            bm.faces.new((v_t0, v_t1, v_t2, v_t3))
            
            v_b0, v_b1 = bot_grid[i][j], bot_grid[i+1][j]
            v_b2, v_b3 = bot_grid[i+1][j+1], bot_grid[i][j+1]
            bm.faces.new((v_b3, v_b2, v_b1, v_b0))
            
    # Tread Sides
    for j in range(arc_steps):
        bm.faces.new((top_grid[0][j], top_grid[0][j+1], bot_grid[0][j+1], bot_grid[0][j]))
        bm.faces.new((top_grid[rad_steps][j+1], top_grid[rad_steps][j], bot_grid[rad_steps][j], bot_grid[rad_steps][j+1]))
        
    for i in range(rad_steps):
        bm.faces.new((top_grid[i][0], bot_grid[i][0], bot_grid[i+1][0], top_grid[i+1][0]))
        bm.faces.new((top_grid[i+1][arc_steps], bot_grid[i+1][arc_steps], bot_grid[i][arc_steps], top_grid[i][arc_steps]))

    # 2. Pole Collar Sleeve
    r_sleeve_in = r_inner - 0.012
    sleeve_steps = 16
    z_top, z_bot = 0.0, -sleeve_height
    
    sleeve_top_out, sleeve_top_in = [], []
    sleeve_bot_out, sleeve_bot_in = [], []
    
    for k in range(sleeve_steps):
        ang = (math.pi * 2 / sleeve_steps) * k
        cos_a, sin_a = math.cos(ang), math.sin(ang)
        
        sleeve_top_out.append(bm.verts.new((r_inner * cos_a, r_inner * sin_a, z_top)))
        sleeve_top_in.append(bm.verts.new((r_sleeve_in * cos_a, r_sleeve_in * sin_a, z_top)))
        sleeve_bot_out.append(bm.verts.new((r_inner * cos_a, r_inner * sin_a, z_bot)))
        sleeve_bot_in.append(bm.verts.new((r_sleeve_in * cos_a, r_sleeve_in * sin_a, z_bot)))
        
    for k in range(sleeve_steps):
        kn = (k + 1) % sleeve_steps
        bm.faces.new((sleeve_top_in[k], sleeve_top_in[kn], sleeve_bot_in[kn], sleeve_bot_in[k]))
        bm.faces.new((sleeve_top_out[kn], sleeve_top_out[k], sleeve_bot_out[k], sleeve_bot_out[kn]))
        bm.faces.new((sleeve_bot_in[k], sleeve_bot_in[kn], sleeve_bot_out[kn], sleeve_bot_out[k]))
        bm.faces.new((sleeve_top_out[k], sleeve_top_out[kn], sleeve_top_in[kn], sleeve_top_in[k]))

    # 3. Under-tread Support Bracket
    mid_ang = step_angle_rad * 0.5
    cos_m, sin_m = math.cos(mid_ang), math.sin(mid_ang)
    px, py = -sin_m * 0.012, cos_m * 0.012
    
    r_bracket_end = r_inner + (r_outer - r_inner) * 0.65
    z_bracket_bot = z_bot + 0.02
    
    p1 = (r_inner * cos_m + px, r_inner * sin_m + py, -tread_thick)
    p2 = (r_inner * cos_m - px, r_inner * sin_m - py, -tread_thick)
    p3 = (r_bracket_end * cos_m + px, r_bracket_end * sin_m + py, -tread_thick)
    p4 = (r_bracket_end * cos_m - px, r_bracket_end * sin_m - py, -tread_thick)
    p5 = (r_inner * cos_m + px, r_inner * sin_m + py, z_bracket_bot)
    p6 = (r_inner * cos_m - px, r_inner * sin_m - py, z_bracket_bot)
    
    v1, v2, v3, v4, v5, v6 = [bm.verts.new(p) for p in (p1, p2, p3, p4, p5, p6)]
    
    bm.faces.new((v1, v3, v4, v2))
    bm.faces.new((v1, v2, v6, v5))
    bm.faces.new((v3, v1, v5))
    bm.faces.new((v2, v4, v6))
    bm.faces.new((v5, v6, v4, v3))

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("TreadMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    return bpy.data.objects.new("Tread", mesh)

def create_central_post_object(r_pole, total_h):
    """Creates the central cylindrical column with decorative base and top finial."""
    profile = [
        (0.0, -0.30),
        (0.24, -0.30),
        (0.24, -0.25),
        (0.18, -0.20),
        (0.20, -0.14),
        (0.15, -0.05),
        (r_pole, 0.0)
    ]
    
    profile.append((r_pole, total_h + 0.05))
    
    z_top = total_h + 0.05
    profile.extend([
        (r_pole + 0.04, z_top + 0.04),
        (r_pole + 0.02, z_top + 0.08),
        (r_pole + 0.06, z_top + 0.14),
        (r_pole + 0.07, z_top + 0.22),
        (r_pole + 0.03, z_top + 0.30),
        (0.09, z_top + 0.38),
        (0.0, z_top + 0.44)
    ])
    
    return create_lathe_object("CentralPost", profile, segments=32)

def create_baluster_object(height):
    """Creates a turned ornamental spindle/baluster."""
    r_base = 0.018
    r_thin = 0.010
    r_thick = 0.022
    
    profile = [
        (0.0, 0.0),
        (r_base, 0.0),
        (r_base, 0.03),
        (r_thin, 0.06),
        (r_thick, 0.15),
        (r_thick, 0.22),
        (r_thin, 0.30),
        (r_thick, 0.45),
        (r_thick * 1.15, 0.50),
        (r_thick, 0.55),
        (r_thin, 0.65),
        (r_thick, 0.75),
        (r_thin, 0.82),
        (r_base, 0.87),
        (r_base, height),
        (0.0, height)
    ]
    return create_lathe_object("Baluster", profile, segments=16)

def create_helical_stringer(num_steps, step_angle, step_height, r_outer):
    """Creates an outer structural helical stringer band wrapping around step edges."""
    bm = bmesh.new()
    subdivs_per_step = 4
    total_subdivs = num_steps * subdivs_per_step
    
    width = 0.025
    h_down = 0.12
    h_up = 0.03
    
    verts_top_in, verts_top_out = [], []
    verts_bot_in, verts_bot_out = [], []
    
    for i in range(total_subdivs + 1):
        t = i / subdivs_per_step
        ang = t * step_angle
        z_step = t * step_height
        
        r_in = r_outer - 0.005
        r_out = r_outer - 0.005 + width
        
        cos_a, sin_a = math.cos(ang), math.sin(ang)
        z_t, z_b = z_step + h_up, z_step - h_down
        
        verts_top_in.append(bm.verts.new((r_in * cos_a, r_in * sin_a, z_t)))
        verts_top_out.append(bm.verts.new((r_out * cos_a, r_out * sin_a, z_t)))
        verts_bot_in.append(bm.verts.new((r_in * cos_a, r_in * sin_a, z_b)))
        verts_bot_out.append(bm.verts.new((r_out * cos_a, r_out * sin_a, z_b)))
        
    for i in range(total_subdivs):
        in1, in2 = verts_top_in[i], verts_top_in[i+1]
        out1, out2 = verts_top_out[i], verts_top_out[i+1]
        bin1, bin2 = verts_bot_in[i], verts_bot_in[i+1]
        bout1, bout2 = verts_bot_out[i], verts_bot_out[i+1]
        
        bm.faces.new((in1, in2, out2, out1))
        bm.faces.new((bin1, bout1, bout2, bin2))
        bm.faces.new((out1, out2, bout2, bout1))
        bm.faces.new((in1, bin1, bin2, in2))
        
    bm.faces.new((verts_top_in[0], verts_top_out[0], verts_bot_out[0], verts_bot_in[0]))
    bm.faces.new((verts_top_in[-1], verts_bot_in[-1], verts_bot_out[-1], verts_top_out[-1]))
    
    for f in bm.faces:
        f.smooth = True
        
    mesh = bpy.data.meshes.new("StringerMesh")
    bm.to_mesh(mesh)
    bm.free()
    return bpy.data.objects.new("Stringer", mesh)

def create_handrail(num_steps, step_angle, step_height, r_handrail, h_handrail):
    """Creates a continuous helical handrail curve with round bevel profile."""
    curve_data = bpy.data.curves.new(name="HandrailCurve", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.fill_mode = 'FULL'
    curve_data.bevel_depth = 0.035
    curve_data.bevel_resolution = 8
    
    spline = curve_data.splines.new('BEZIER')
    
    num_points = num_steps * 3 + 4
    spline.target_u = 64
    spline.bezier_points.add(num_points - 1)
    
    t_start = -0.4
    t_end = num_steps + 0.3
    
    for i in range(num_points):
        t = t_start + (t_end - t_start) * (i / (num_points - 1))
        ang = t * step_angle
        z = t * step_height + h_handrail
        
        x = r_handrail * math.cos(ang)
        y = r_handrail * math.sin(ang)
        
        pt = spline.bezier_points[i]
        pt.co = Vector((x, y, z))
        pt.handle_left_type = 'AUTO'
        pt.handle_right_type = 'AUTO'
        
    return bpy.data.objects.new("Handrail", curve_data)

# Scene construction
collection = bpy.context.collection
all_objects = []

# 1. Central Column
total_height = num_steps * step_height
post_obj = create_central_post_object(r_pole, total_height)
collection.objects.link(post_obj)
all_objects.append(post_obj)

# 2. Outer Stringer
stringer_obj = create_helical_stringer(num_steps, step_angle, step_height, r_outer)
collection.objects.link(stringer_obj)
all_objects.append(stringer_obj)

# 3. Treads and Balusters
tread_proto = create_tread_mesh(r_pole + 0.012, r_outer, step_angle, tread_thick, step_height)
baluster_proto = create_baluster_object(handrail_h - 0.03)

for i in range(num_steps):
    z_pos = i * step_height
    ang = i * step_angle
    
    tread_copy = tread_proto.copy()
    tread_copy.data = tread_proto.data.copy()
    tread_copy.location = (0, 0, z_pos)
    tread_copy.rotation_euler = (0, 0, ang)
    collection.objects.link(tread_copy)
    all_objects.append(tread_copy)
    
    # 2 Balusters per tread step
    for b_idx in [0.28, 0.72]:
        b_ang = ang + step_angle * b_idx
        bx = handrail_r * math.cos(b_ang)
        by = handrail_r * math.sin(b_ang)
        
        bal_copy = baluster_proto.copy()
        bal_copy.data = baluster_proto.data.copy()
        bal_copy.location = (bx, by, z_pos)
        bal_copy.rotation_euler = (0, 0, b_ang)
        collection.objects.link(bal_copy)
        all_objects.append(bal_copy)

bpy.data.meshes.remove(tread_proto.data)
bpy.data.meshes.remove(baluster_proto.data)

# 4. Helical Handrail Curve -> Mesh Conversion
handrail_curve = create_handrail(num_steps, step_angle, step_height, handrail_r, handrail_h)
collection.objects.link(handrail_curve)

bpy.context.view_layer.update()
depsgraph = bpy.context.evaluated_depsgraph_get()
handrail_eval = handrail_curve.evaluated_get(depsgraph)
handrail_mesh = bpy.data.meshes.new_from_object(handrail_eval)
handrail_mesh_obj = bpy.data.objects.new("HandrailMesh", handrail_mesh)

collection.objects.link(handrail_mesh_obj)
collection.objects.unlink(handrail_curve)
bpy.data.objects.remove(handrail_curve)
all_objects.append(handrail_mesh_obj)

# 5. Join all components into one unified 3D object
bpy.ops.object.select_all(action='DESELECT')
for obj in all_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = all_objects[0]
bpy.ops.object.join()

final_staircase = bpy.context.view_layer.objects.active
final_staircase.name = "Spiral_Staircase"
final_staircase.location = (0, 0, 0)
