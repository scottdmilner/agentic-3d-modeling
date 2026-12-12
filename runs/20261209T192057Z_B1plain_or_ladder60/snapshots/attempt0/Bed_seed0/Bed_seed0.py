import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing objects in the scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# -----------------------------------------------------------------------------
# Material Setup
# -----------------------------------------------------------------------------
def setup_materials():
    mats = {}

    # Rich Warm Wood
    wood = bpy.data.materials.new(name="Wood_Frame")
    wood.use_nodes = True
    bsdf = wood.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.24, 0.13, 0.06, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.35
    mats['wood'] = wood

    # Green Mattress
    green_mat = bpy.data.materials.new(name="Green_Mattress")
    green_mat.use_nodes = True
    bsdf = green_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.16, 0.38, 0.24, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.75
    mats['green_mattress'] = green_mat

    # Light Pink Blanket
    pink_mat = bpy.data.materials.new(name="Pink_Blanket")
    pink_mat.use_nodes = True
    bsdf = pink_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.90, 0.69, 0.73, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.85
    mats['pink_blanket'] = pink_mat

    # Folded Comforter (Warm Soft Cream)
    comforter_mat = bpy.data.materials.new(name="Comforter")
    comforter_mat.use_nodes = True
    bsdf = comforter_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.93, 0.91, 0.87, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.80
    mats['comforter'] = comforter_mat

    # Pillows (Warm White)
    pillow_mat = bpy.data.materials.new(name="Pillow")
    pillow_mat.use_nodes = True
    bsdf = pillow_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.96, 0.95, 0.93, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.70
    mats['pillow'] = pillow_mat

    # Accent Pillow (Muted Soft Rose)
    accent_mat = bpy.data.materials.new(name="Accent_Pillow")
    accent_mat.use_nodes = True
    bsdf = accent_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.78, 0.48, 0.52, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.75
    mats['accent_pillow'] = accent_mat

    return mats

materials = setup_materials()

# -----------------------------------------------------------------------------
# Helper Functions for Geometry
# -----------------------------------------------------------------------------
def create_box(name, size, pos, rot=(0,0,0), bevel_radius=0.004, mat=None):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    sx, sy, sz = size
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz

    if bevel_radius > 0:
        bmesh.ops.bevel(bm, geom=bm.edges, offset=bevel_radius, segments=2)
        
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = pos
    obj.rotation_euler = rot
    if mat:
        obj.data.materials.append(mat)
    return obj

def create_bed_post(name, pos, height, is_tall=True, mat=None):
    """ Creates a decorative post with a tapered leg bottom and finial top cap """
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    w_top, d_top = 0.075, 0.075
    w_bot, d_bot = 0.045, 0.045
    leg_h = 0.22
    
    # 1. Tapered lower leg (0 to leg_h)
    v_b = [bm.verts.new((x*w_bot/2, y*d_bot/2, 0)) for x, y in [(-1,-1), (1,-1), (1,1), (-1,1)]]
    v_l = [bm.verts.new((x*w_top/2, y*d_top/2, leg_h)) for x, y in [(-1,-1), (1,-1), (1,1), (-1,1)]]
    
    # 2. Main post shaft up to near top
    top_z = height - 0.06
    v_m = [bm.verts.new((x*w_top/2, y*d_top/2, top_z)) for x, y in [(-1,-1), (1,-1), (1,1), (-1,1)]]
    
    # 3. Decorative cap/finial
    w_cap, d_cap = w_top * 1.15, d_top * 1.15
    v_c1 = [bm.verts.new((x*w_cap/2, y*d_cap/2, top_z + 0.018)) for x, y in [(-1,-1), (1,-1), (1,1), (-1,1)]]
    v_c2 = [bm.verts.new((x*w_top/2, y*d_top/2, top_z + 0.035)) for x, y in [(-1,-1), (1,-1), (1,1), (-1,1)]]
    v_tip = bm.verts.new((0, 0, height + 0.02))
    
    # Faces
    bm.faces.new(v_b) # bottom cap
    for i in range(4):
        bm.faces.new((v_b[i], v_b[(i+1)%4], v_l[(i+1)%4], v_l[i])) # leg sides
        bm.faces.new((v_l[i], v_l[(i+1)%4], v_m[(i+1)%4], v_m[i])) # shaft sides
        bm.faces.new((v_m[i], v_m[(i+1)%4], v_c1[(i+1)%4], v_c1[i])) # cap overhang
        bm.faces.new((v_c1[i], v_c1[(i+1)%4], v_c2[(i+1)%4], v_c2[i])) # cap bevel
        bm.faces.new((v_c2[i], v_c2[(i+1)%4], v_tip)) # pyramidal tip
        
    bmesh.ops.bevel(bm, geom=bm.edges, offset=0.003, segments=2)
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = pos
    if mat:
        obj.data.materials.append(mat)
    return obj

def create_arched_rail(name, width, height, thickness, pos, arch_h=0.05, mat=None):
    """ Creates a top rail with a smooth arched crown """
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    segments = 20
    w2 = width / 2.0
    t2 = thickness / 2.0
    
    front_verts = []
    back_verts = []
    
    for i in range(segments + 1):
        t = i / segments
        x = -w2 + width * t
        arch = arch_h * (1.0 - (2.0 * t - 1.0)**2)
        
        z_bot = -height / 2.0
        z_top = height / 2.0 + arch
        
        v_f_bot = bm.verts.new((x, -t2, z_bot))
        v_f_top = bm.verts.new((x, -t2, z_top))
        v_b_bot = bm.verts.new((x,  t2, z_bot))
        v_b_top = bm.verts.new((x,  t2, z_top))
        
        front_verts.append((v_f_bot, v_f_top))
        back_verts.append((v_b_bot, v_b_top))
        
    for i in range(segments):
        f1_b, f1_t = front_verts[i]
        f2_b, f2_t = front_verts[i+1]
        b1_b, b1_t = back_verts[i]
        b2_b, b2_t = back_verts[i+1]
        
        bm.faces.new((f1_b, f2_b, f2_t, f1_t))
        bm.faces.new((b1_t, b2_t, b2_b, b1_b))
        bm.faces.new((f1_t, f2_t, b2_t, b1_t))
        bm.faces.new((f1_b, b1_b, b2_b, f2_b))
        
    f0_b, f0_t = front_verts[0]
    b0_b, b0_t = back_verts[0]
    bm.faces.new((f0_b, f0_t, b0_t, b0_b))
    
    fn_b, fn_t = front_verts[-1]
    bn_b, bn_t = back_verts[-1]
    bm.faces.new((fn_b, bn_b, bn_t, fn_t))
    
    bmesh.ops.bevel(bm, geom=bm.edges, offset=0.004, segments=2)
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = pos
    if mat:
        obj.data.materials.append(mat)
    return obj

# -----------------------------------------------------------------------------
# 1. Build Bed Frame, Headboard & Footboard
# -----------------------------------------------------------------------------
bed_width = 1.56
bed_length = 2.05
head_y = -bed_length / 2.0
foot_y =  bed_length / 2.0
post_x =  bed_width / 2.0

# Headboard Posts (Tall)
create_bed_post("Headboard_Post_L", (-post_x, head_y, 0), height=1.28, is_tall=True, mat=materials['wood'])
create_bed_post("Headboard_Post_R", ( post_x, head_y, 0), height=1.28, is_tall=True, mat=materials['wood'])

# Footboard Posts (Shorter)
create_bed_post("Footboard_Post_L", (-post_x, foot_y, 0), height=0.68, is_tall=False, mat=materials['wood'])
create_bed_post("Footboard_Post_R", ( post_x, foot_y, 0), height=0.68, is_tall=False, mat=materials['wood'])

# Headboard Frame & Slats
inner_w = bed_width - 0.075
create_box("Headboard_Bottom_Rail", (inner_w, 0.038, 0.09), (0, head_y, 0.44), mat=materials['wood'])
create_arched_rail("Headboard_Top_Rail", inner_w, 0.09, 0.038, (0, head_y, 1.14), arch_h=0.06, mat=materials['wood'])

num_slats = 9
slat_spacing = inner_w / (num_slats + 1)
for i in range(1, num_slats + 1):
    sx = -inner_w/2.0 + i * slat_spacing
    create_box(f"Headboard_Slat_{i}", (0.065, 0.018, 0.63), (sx, head_y, 0.79), mat=materials['wood'])

# Footboard Frame & Slats
create_box("Footboard_Bottom_Rail", (inner_w, 0.038, 0.07), (0, foot_y, 0.27), mat=materials['wood'])
create_box("Footboard_Top_Rail", (inner_w, 0.038, 0.07), (0, foot_y, 0.59), mat=materials['wood'])

for i in range(1, num_slats + 1):
    sx = -inner_w/2.0 + i * slat_spacing
    create_box(f"Footboard_Slat_{i}", (0.065, 0.018, 0.27), (sx, foot_y, 0.43), mat=materials['wood'])

# Side Rails (Left & Right)
rail_len = bed_length - 0.075
create_box("Side_Rail_L", (0.035, rail_len, 0.16), (-post_x, 0, 0.27), mat=materials['wood'])
create_box("Side_Rail_R", (0.035, rail_len, 0.16), ( post_x, 0, 0.27), mat=materials['wood'])

# Inner Mattress Support Slats
for i in range(5):
    sy = -0.75 + i * 0.38
    create_box(f"Support_Slat_{i}", (inner_w - 0.02, 0.07, 0.02), (0, sy, 0.22), mat=materials['wood'])

# -----------------------------------------------------------------------------
# 2. Build Green Mattress
# -----------------------------------------------------------------------------
mattress_w = 1.46
mattress_l = 1.94
mattress_h = 0.22
mattress_z = 0.23 + mattress_h / 2.0  # Center Z = 0.34

mattress_mesh = bpy.data.meshes.new("Green_Mattress")
mattress_obj = bpy.data.objects.new("Green_Mattress", mattress_mesh)
bpy.context.collection.objects.link(mattress_obj)

bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
for v in bm.verts:
    v.co.x *= mattress_w / 2.0
    v.co.y *= mattress_l / 2.0
    v.co.z *= mattress_h / 2.0

bmesh.ops.bevel(bm, geom=bm.edges, offset=0.045, segments=3)
bm.to_mesh(mattress_mesh)
bm.free()

sub_m = mattress_obj.modifiers.new("Subsurf", 'SUBSURF')
sub_m.levels = 2
mattress_obj.location = (0, 0, mattress_z)

for poly in mattress_obj.data.polygons:
    poly.use_smooth = True
mattress_obj.data.materials.append(materials['green_mattress'])

# Mattress Piping Cord (Top & Bottom edge welting)
def create_piping(name, z_offset):
    curve_data = bpy.data.curves.new(name, type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = 0.007
    curve_data.bevel_resolution = 3
    
    spline = curve_data.splines.new('POLY')
    spline.use_cyclic_u = True
    
    w2 = mattress_w / 2.0 - 0.015
    l2 = mattress_l / 2.0 - 0.015
    pts = [(w2, l2, z_offset), (-w2, l2, z_offset), (-w2, -l2, z_offset), (w2, -l2, z_offset)]
    
    spline.points.add(len(pts) - 1)
    for i, pt in enumerate(pts):
        spline.points[i].co = (pt[0], pt[1], pt[2], 1.0)
        
    pipe_obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(pipe_obj)
    pipe_obj.location = (0, 0, mattress_z)
    pipe_obj.data.materials.append(materials['green_mattress'])
    return pipe_obj

create_piping("Mattress_Piping_Top", mattress_h / 2.0 - 0.01)
create_piping("Mattress_Piping_Bottom", -mattress_h / 2.0 + 0.01)

# -----------------------------------------------------------------------------
# 3. Layered Bedding: Light Pink Blanket & Folded Comforter
# -----------------------------------------------------------------------------
def create_bed_cover(name, x_span, y_span, base_z, drop_x, drop_y, thickness, wave_amp, mat, fold_top=False):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    nx, ny = 32, 42
    
    x_min, x_max = x_span
    y_min, y_max = y_span
    w_half = (x_max - x_min) / 2.0
    x_mid = (x_max + x_min) / 2.0
    
    grid = []
    for j in range(ny):
        row = []
        y = y_min + (y_max - y_min) * j / (ny - 1)
        for i in range(nx):
            x = x_min + (x_max - x_min) * i / (nx - 1)
            z = base_z
            
            # Side drape down
            dx = abs(x - x_mid)
            if dx > w_half - drop_x:
                factor_x = (dx - (w_half - drop_x)) / drop_x
                z -= (factor_x ** 1.8) * 0.16
                
            # Foot drape down at lower Y edge
            if y > y_max - drop_y:
                factor_y = (y - (y_max - drop_y)) / drop_y
                z -= (factor_y ** 1.8) * 0.15
                
            # Soft wave wrinkles & natural cloth bulge
            wrinkle = wave_amp * (
                math.sin(i * 0.5 + j * 0.4) * 0.5 + 
                math.cos(i * 0.3 - j * 0.6) * 0.5
            )
            puff = 0.012 * math.sin((i / (nx-1)) * math.pi) * math.sin((j / (ny-1)) * math.pi)
            
            # Top fold bulge feature if comforter
            if fold_top and y < y_min + 0.22:
                fold_p = (y - y_min) / 0.22
                z += 0.04 * math.sin(fold_p * math.pi)
                
            v = bm.verts.new((x, y, z + wrinkle + puff))
            row.append(v)
        grid.append(row)
        
    for j in range(ny - 1):
        for i in range(nx - 1):
            bm.faces.new((grid[j][i], grid[j+1][i], grid[j+1][i+1], grid[j][i+1]))
            
    bm.to_mesh(mesh)
    bm.free()
    
    sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = thickness
    sol.offset = 1.0  # solidify upward/outward
    
    sub = obj.modifiers.new("Subsurf", 'SUBSURF')
    sub.levels = 2
    
    for poly in obj.data.polygons:
        poly.use_smooth = True
    if mat:
        obj.data.materials.append(mat)
    return obj

# 3A. Light Pink Blanket (Covering mattress from head to foot, draped on sides)
create_bed_cover(
    name="Light_Pink_Blanket",
    x_span=(-0.76, 0.76),
    y_span=(-0.82, 0.97),
    base_z=0.455,
    drop_x=0.08,
    drop_y=0.08,
    thickness=0.01,
    wave_amp=0.004,
    mat=materials['pink_blanket'],
    fold_top=False
)

# 3B. Folded Comforter (Draped over lower 60% of bed, folded back at the upper edge)
create_bed_cover(
    name="Folded_Comforter_Base",
    x_span=(-0.78, 0.78),
    y_span=(-0.15, 0.96),
    base_z=0.468,
    drop_x=0.09,
    drop_y=0.09,
    thickness=0.028,
    wave_amp=0.007,
    mat=materials['comforter'],
    fold_top=True
)

# Extra plush fold-over cuff on top of the comforter
create_bed_cover(
    name="Comforter_Folded_Cuff",
    x_span=(-0.76, 0.76),
    y_span=(-0.18, 0.06),
    base_z=0.505,
    drop_x=0.07,
    drop_y=0.01,
    thickness=0.024,
    wave_amp=0.005,
    mat=materials['comforter'],
    fold_top=False
)

# -----------------------------------------------------------------------------
# 4. Pillows Arranged at the Headboard
# -----------------------------------------------------------------------------
def create_pillow(name, pos, rot_x, size, puffiness, mat):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    w, d, h = size
    for v in bm.verts:
        px, py, pz = v.co.x, v.co.y, v.co.z
        
        # Parabolic puffiness curve from center to edges
        factor_x = math.cos(px * math.pi)
        factor_y = math.cos(py * math.pi)
        bulge = factor_x * factor_y
        
        sz = pz * h * (0.35 + 0.65 * bulge * puffiness)
        sx = px * w * (0.94 + 0.06 * (1 - abs(pz)*2))
        sy = py * d * (0.94 + 0.06 * (1 - abs(pz)*2))
        
        v.co = Vector((sx, sy, sz))
        
    bmesh.ops.bevel(bm, geom=bm.edges, offset=0.035, segments=3)
    bm.to_mesh(mesh)
    bm.free()
    
    sub = obj.modifiers.new("Subsurf", 'SUBSURF')
    sub.levels = 2
    
    for poly in obj.data.polygons:
        poly.use_smooth = True
        
    obj.location = pos
    obj.rotation_euler = (math.radians(rot_x), 0, 0)
    if mat:
        obj.data.materials.append(mat)
    return obj

# Main Sleeping Pillows (Propped against headboard)
create_pillow("Main_Pillow_L", (-0.36, -0.72, 0.54), rot_x=-18, size=(0.64, 0.42, 0.16), puffiness=1.2, mat=materials['pillow'])
create_pillow("Main_Pillow_R", ( 0.36, -0.72, 0.54), rot_x=-18, size=(0.64, 0.42, 0.16), puffiness=1.2, mat=materials['pillow'])

# Decorative Accent Pillows (Leaning in front)
create_pillow("Accent_Pillow_L", (-0.32, -0.50, 0.52), rot_x=-24, size=(0.42, 0.38, 0.13), puffiness=1.1, mat=materials['accent_pillow'])
create_pillow("Accent_Pillow_R", ( 0.32, -0.50, 0.52), rot_x=-24, size=(0.42, 0.38, 0.13), puffiness=1.1, mat=materials['accent_pillow'])

# -----------------------------------------------------------------------------
# 5. Camera & Studio Lighting (Elevated Three-Quarter Perspective)
# -----------------------------------------------------------------------------
target_obj = bpy.data.objects.new("CameraTarget", None)
bpy.context.collection.objects.link(target_obj)
target_obj.location = (0, -0.05, 0.50)

cam_data = bpy.data.cameras.new("Elevated_3Q_Camera")
cam_data.lens = 48
cam_obj = bpy.data.objects.new("Elevated_3Q_Camera", cam_data)
bpy.context.collection.objects.link(cam_obj)
cam_obj.location = (3.1, -3.7, 2.4)

track = cam_obj.constraints.new(type='TRACK_TO')
track.target = target_obj
track.track_axis = 'TRACK_NEGATIVE_Z'
track.up_axis = 'UP_Y'
bpy.context.scene.camera = cam_obj

# Key Light
key_light_data = bpy.data.lights.new("KeyLight", type='AREA')
key_light_data.energy = 320
key_light_data.size = 2.5
key_light = bpy.data.objects.new("KeyLight", key_light_data)
bpy.context.collection.objects.link(key_light)
key_light.location = (2.8, -2.6, 3.4)
key_light.rotation_euler = (math.radians(45), math.radians(12), math.radians(32))

# Fill Light
fill_light_data = bpy.data.lights.new("FillLight", type='AREA')
fill_light_data.energy = 110
fill_light_data.size = 3.5
fill_light = bpy.data.objects.new("FillLight", fill_light_data)
bpy.context.collection.objects.link(fill_light)
fill_light.location = (-3.0, -1.8, 2.4)
fill_light.rotation_euler = (math.radians(50), math.radians(-15), math.radians(-45))

# Soft Rim/Back Light
rim_light_data = bpy.data.lights.new("RimLight", type='SPOT')
rim_light_data.energy = 160
rim_light_data.spot_size = math.radians(60)
rim_light = bpy.data.objects.new("RimLight", rim_light_data)
bpy.context.collection.objects.link(rim_light)
rim_light.location = (-0.5, 2.4, 2.8)
rim_light.rotation_euler = (math.radians(-40), math.radians(180), 0)
