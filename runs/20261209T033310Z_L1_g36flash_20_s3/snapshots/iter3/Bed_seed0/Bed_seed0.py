import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear existing objects and materials from scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

# -----------------------------------------------------------------------------
# MATERIALS
# -----------------------------------------------------------------------------
def create_material(name, color, roughness=0.4, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat

mat_wood = create_material("Wood_Warm", (0.22, 0.10, 0.04, 1.0), roughness=0.35)
mat_wood_dark = create_material("Wood_Accent", (0.13, 0.05, 0.02, 1.0), roughness=0.4)
mat_mattress = create_material("Mattress_Green", (0.09, 0.24, 0.13, 1.0), roughness=0.7)
mat_blanket = create_material("Blanket_Pink", (0.86, 0.53, 0.56, 1.0), roughness=0.6)
mat_comforter = create_material("Comforter_White", (0.92, 0.90, 0.86, 1.0), roughness=0.55)
mat_pillow = create_material("Pillow_Fabric", (0.96, 0.95, 0.93, 1.0), roughness=0.5)

def assign_material(obj, mat):
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)

def smooth_shading(obj):
    for p in obj.data.polygons:
        p.use_smooth = True

# -----------------------------------------------------------------------------
# PARAMETERS & DIMENSIONS
# -----------------------------------------------------------------------------
BED_W = 1.6
BED_L = 2.1
LEG_H = 0.22
RAIL_H = 0.18
RAIL_THICK = 0.045
MATTRESS_THICK = 0.24

HEAD_H = 1.30
FOOT_H = 0.65
POST_SIZE = 0.075

# -----------------------------------------------------------------------------
# 1. TAPERED LEGS / CORNER POSTS
# -----------------------------------------------------------------------------
def build_post(name, x, y, height, taper_h=0.25):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    for v in bm.verts:
        v.co.x *= POST_SIZE
        v.co.y *= POST_SIZE
        v.co.z = (v.co.z + 0.5) * height
        
        # Taper lower portion of the leg
        if v.co.z < taper_h:
            factor = 0.6 + 0.4 * (v.co.z / taper_h)
            v.co.x *= factor
            v.co.y *= factor
            
    for v in bm.verts:
        v.co.x += x
        v.co.y += y
        
    bm.to_mesh(mesh)
    bm.free()
    
    bev = obj.modifiers.new('Bevel', 'BEVEL')
    bev.width = 0.005
    bev.segments = 2
    
    assign_material(obj, mat_wood)
    return obj

build_post("Post_BL", -BED_W/2,  BED_L/2, HEAD_H)
build_post("Post_BR",  BED_W/2,  BED_L/2, HEAD_H)
build_post("Post_FL", -BED_W/2, -BED_L/2, FOOT_H)
build_post("Post_FR",  BED_W/2, -BED_L/2, FOOT_H)

# -----------------------------------------------------------------------------
# 2. FRAME RAILS & SLATS
# -----------------------------------------------------------------------------
def build_rail(name, start_pos, end_pos, height, thick, z_bottom):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    dx = end_pos[0] - start_pos[0]
    dy = end_pos[1] - start_pos[1]
    length = math.hypot(dx, dy)
    angle = math.atan2(dy, dx)
    
    for v in bm.verts:
        v.co.x = v.co.x * length
        v.co.y = v.co.y * thick
        v.co.z = (v.co.z + 0.5) * height + z_bottom
        
    rot = Matrix.Rotation(angle, 4, 'Z')
    trans = Matrix.Translation(Vector((start_pos[0] + dx/2, start_pos[1] + dy/2, 0)))
    mat_trans = trans @ rot
    
    for v in bm.verts:
        v.co = mat_trans @ v.co
        
    bm.to_mesh(mesh)
    bm.free()
    
    bev = obj.modifiers.new('Bevel', 'BEVEL')
    bev.width = 0.004
    bev.segments = 2
    
    assign_material(obj, mat_wood)
    return obj

# Side & End Rails
build_rail("Rail_Left",  (-BED_W/2 + POST_SIZE/2, -BED_L/2 + POST_SIZE/2), (-BED_W/2 + POST_SIZE/2,  BED_L/2 - POST_SIZE/2), RAIL_H, RAIL_THICK, LEG_H)
build_rail("Rail_Right", ( BED_W/2 - POST_SIZE/2, -BED_L/2 + POST_SIZE/2), ( BED_W/2 - POST_SIZE/2,  BED_L/2 - POST_SIZE/2), RAIL_H, RAIL_THICK, LEG_H)
build_rail("Rail_Foot",  (-BED_W/2 + POST_SIZE/2, -BED_L/2 + POST_SIZE/2), ( BED_W/2 - POST_SIZE/2, -BED_L/2 + POST_SIZE/2), RAIL_H, RAIL_THICK, LEG_H)
build_rail("Rail_Head_Bot", (-BED_W/2 + POST_SIZE/2, BED_L/2 - POST_SIZE/2), (BED_W/2 - POST_SIZE/2, BED_L/2 - POST_SIZE/2), RAIL_H, RAIL_THICK, LEG_H)

# Support Slats
num_slats = 8
slat_z = LEG_H + 0.04
for i in range(num_slats):
    y_pos = -BED_L/2 + POST_SIZE + (i + 0.5) * ((BED_L - 2*POST_SIZE) / num_slats)
    build_rail(f"Slat_{i}", (-BED_W/2 + RAIL_THICK, y_pos), (BED_W/2 - RAIL_THICK, y_pos), 0.02, 0.07, slat_z)

# -----------------------------------------------------------------------------
# 3. DECORATIVE HEADBOARD & FOOTBOARD PANELS
# -----------------------------------------------------------------------------
def build_board_slats(prefix, x_min, x_max, y_pos, z_min, z_max, count=9, slat_w=0.08, slat_t=0.025):
    cap_h = 0.05
    # Molded Top Cap
    build_rail(f"{prefix}_TopCap", (x_min, y_pos), (x_max, y_pos), cap_h, slat_t * 1.8, z_max - cap_h)
    # Bottom Rail
    build_rail(f"{prefix}_BotCap", (x_min, y_pos), (x_max, y_pos), cap_h, slat_t * 1.5, z_min)
    
    # Vertical decorative slats
    inner_w = (x_max - x_min)
    span = inner_w / (count + 1)
    slat_h = z_max - z_min - 2*cap_h
    for i in range(1, count + 1):
        sx = x_min + i * span
        mesh = bpy.data.meshes.new(f"{prefix}_Slat_{i}")
        obj = bpy.data.objects.new(f"{prefix}_Slat_{i}", mesh)
        bpy.context.collection.objects.link(obj)
        
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co.x = sx + v.co.x * slat_w
            v.co.y = y_pos + v.co.y * slat_t
            v.co.z = z_min + cap_h + (v.co.z + 0.5) * slat_h
        bm.to_mesh(mesh)
        bm.free()
        
        bev = obj.modifiers.new('Bevel', 'BEVEL')
        bev.width = 0.003
        bev.segments = 2
        assign_material(obj, mat_wood_dark if i % 2 == 1 else mat_wood)

build_board_slats("Headboard", -BED_W/2 + POST_SIZE/2, BED_W/2 - POST_SIZE/2, BED_L/2 - POST_SIZE/2, LEG_H + RAIL_H - 0.02, HEAD_H, count=9)
build_board_slats("Footboard", -BED_W/2 + POST_SIZE/2, BED_W/2 - POST_SIZE/2, -BED_L/2 + POST_SIZE/2, LEG_H + RAIL_H - 0.02, FOOT_H, count=9)

# -----------------------------------------------------------------------------
# 4. GREEN MATTRESS
# -----------------------------------------------------------------------------
mattress_w = BED_W - 2 * RAIL_THICK - 0.02
mattress_l = BED_L - 2 * POST_SIZE - 0.02
mattress_z_center = LEG_H + RAIL_H/2 + MATTRESS_THICK/2

mesh_m = bpy.data.meshes.new("Mattress")
obj_m = bpy.data.objects.new("Mattress", mesh_m)
bpy.context.collection.objects.link(obj_m)

bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
for v in bm.verts:
    v.co.x *= mattress_w
    v.co.y *= mattress_l
    v.co.z *= MATTRESS_THICK
    # Crown the top surface slightly
    r_xy = math.sqrt((v.co.x/(mattress_w/2))**2 + (v.co.y/(mattress_l/2))**2)
    if v.co.z > 0:
        v.co.z += 0.015 * (1.0 - 0.3 * min(r_xy**2, 1.0))

bm.to_mesh(mesh_m)
bm.free()

obj_m.location = (0, 0, mattress_z_center)

bev_m = obj_m.modifiers.new('Bevel', 'BEVEL')
bev_m.width = 0.06
bev_m.segments = 4
sub_m = obj_m.modifiers.new('Subsurf', 'SUBSURF')
sub_m.levels = 2

assign_material(obj_m, mat_mattress)
smooth_shading(obj_m)

top_z = mattress_z_center + MATTRESS_THICK/2 + 0.005

# -----------------------------------------------------------------------------
# 5. PILLOWS AT THE HEAD
# -----------------------------------------------------------------------------
def create_pillow(name, pos, rot_deg, size=(0.65, 0.42, 0.16)):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    pw, pl, ph = size
    cols, rows = 12, 8
    
    grid_verts = []
    for r in range(rows):
        row_v = []
        v_frac = r / (rows - 1)
        y = (v_frac - 0.5) * pl
        fy = math.cos((v_frac - 0.5) * math.pi * 0.9)
        
        for c in range(cols):
            u_frac = c / (cols - 1)
            x = (u_frac - 0.5) * pw
            fx = math.cos((u_frac - 0.5) * math.pi * 0.9)
            
            puff = fx * fy
            z = (ph * 0.5) * puff
            
            v = bm.verts.new((x, y, z))
            row_v.append(v)
        grid_verts.append(row_v)
        
    bm.verts.ensure_lookup_table()
    
    for r in range(rows - 1):
        for c in range(cols - 1):
            bm.faces.new((
                grid_verts[r][c],
                grid_verts[r][c+1],
                grid_verts[r+1][c+1],
                grid_verts[r+1][c]
            ))
            
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = pos
    obj.rotation_euler = (math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(rot_deg[2]))
    
    sol = obj.modifiers.new('Solidify', 'SOLIDIFY')
    sol.thickness = ph * 0.45
    sol.offset = 0.0
    
    sub = obj.modifiers.new('Subsurf', 'SUBSURF')
    sub.levels = 2
    
    assign_material(obj, mat_pillow)
    smooth_shading(obj)
    return obj

pillow_y_back = BED_L/2 - POST_SIZE - 0.25
create_pillow("Pillow_Back_Left",  (-BED_W*0.23, pillow_y_back, top_z + 0.14), (22, 0, -3))
create_pillow("Pillow_Back_Right", ( BED_W*0.23, pillow_y_back, top_z + 0.14), (22, 0, 3))

pillow_y_front = pillow_y_back - 0.22
create_pillow("Pillow_Front_Left",  (-BED_W*0.20, pillow_y_front, top_z + 0.10), (32, -5, -8), size=(0.55, 0.38, 0.14))
create_pillow("Pillow_Front_Right", ( BED_W*0.20, pillow_y_front, top_z + 0.10), (32, 5, 8), size=(0.55, 0.38, 0.14))

# -----------------------------------------------------------------------------
# 6. LAYERED BEDDING: LIGHT PINK BLANKET
# -----------------------------------------------------------------------------
def create_blanket():
    mesh = bpy.data.meshes.new("Blanket_Pink")
    obj = bpy.data.objects.new("Blanket_Pink", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    rows, cols = 35, 30
    drape_margin = 0.07
    x_min, x_max = -BED_W/2 - drape_margin, BED_W/2 + drape_margin
    y_min, y_max = -BED_L/2 + POST_SIZE + 0.02, BED_L/2 - 0.65
    
    mattress_hw = mattress_w / 2.0
    mattress_hl = mattress_l / 2.0
    
    grid_verts = []
    for r in range(rows):
        row_v = []
        v_frac = r / (rows - 1)
        y = y_min + v_frac * (y_max - y_min)
        
        for c in range(cols):
            u_frac = c / (cols - 1)
            x = x_min + u_frac * (x_max - x_min)
            z = top_z + 0.005
            
            # Side drape down (shortened to terminate neatly near side rail level)
            if abs(x) > mattress_hw:
                drape_dist = abs(x) - mattress_hw
                z -= 0.15 * ((drape_dist / drape_margin) ** 1.2)
                x_sign = 1.0 if x > 0 else -1.0
                x = x_sign * (mattress_hw + drape_dist * 0.7)
                
            # Foot drape down (shortened)
            if y < -mattress_hl:
                drape_dist = -mattress_hl - y
                z -= 0.15 * ((drape_dist / 0.05) ** 1.2)
                
            # Natural soft wrinkles
            wrinkle = 0.004 * math.sin(x * 12.0) * math.cos(y * 10.0)
            wrinkle += 0.002 * math.sin((x + y) * 18.0)
            z += wrinkle
            
            v = bm.verts.new((x, y, z))
            row_v.append(v)
        grid_verts.append(row_v)
        
    bm.verts.ensure_lookup_table()
    
    for r in range(rows - 1):
        for c in range(cols - 1):
            bm.faces.new((
                grid_verts[r][c],
                grid_verts[r+1][c],
                grid_verts[r+1][c+1],
                grid_verts[r][c+1]
            ))
            
    bm.to_mesh(mesh)
    bm.free()
    
    sol = obj.modifiers.new('Solidify', 'SOLIDIFY')
    sol.thickness = 0.006
    sol.offset = 1.0
    
    sub = obj.modifiers.new('Subsurf', 'SUBSURF')
    sub.levels = 2
    
    assign_material(obj, mat_blanket)
    smooth_shading(obj)
    return obj

create_blanket()

# -----------------------------------------------------------------------------
# 7. LAYERED BEDDING: FOLDED COMFORTER / DUVET
# -----------------------------------------------------------------------------
def create_folded_comforter():
    mesh = bpy.data.meshes.new("Comforter_Folded")
    obj = bpy.data.objects.new("Comforter_Folded", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    u_steps = 32
    v_steps = 45
    
    drape_margin = 0.08
    x_min, x_max = -BED_W/2 - drape_margin, BED_W/2 + drape_margin
    mattress_hw = mattress_w / 2.0
    mattress_hl = mattress_l / 2.0
    
    y_foot = -BED_L/2 + POST_SIZE + 0.03
    y_fold_start = 0.10
    y_fold_back  = -0.25
    
    grid_verts = []
    for iv in range(v_steps):
        t_v = iv / (v_steps - 1)
        row_v = []
        
        if t_v <= 0.70:
            # Main top sheet extending towards head
            t_main = t_v / 0.70
            y = y_foot + t_main * (y_fold_start - y_foot)
            z_base = top_z + 0.015
        else:
            # Curved fold-over top section
            t_fold = (t_v - 0.70) / 0.30
            angle = t_fold * math.pi
            y = y_fold_start + 0.16 * math.sin(angle) - t_fold * (y_fold_start - y_fold_back)
            z_base = top_z + 0.015 + 0.035 * math.sin(angle) + 0.012 * t_fold
            
        for iu in range(u_steps):
            t_u = iu / (u_steps - 1)
            x = x_min + t_u * (x_max - x_min)
            z = z_base
            
            # Side draping (shortened to remain above lower frame)
            if abs(x) > mattress_hw:
                drape_dist = abs(x) - mattress_hw
                z -= 0.16 * ((drape_dist / drape_margin) ** 1.3)
                x_sign = 1.0 if x > 0 else -1.0
                x = x_sign * (mattress_hw + drape_dist * 0.75)
                
            # Foot draping (shortened)
            if y < -mattress_hl and t_v < 0.3:
                drape_dist = -mattress_hl - y
                z -= 0.16 * ((drape_dist / 0.05) ** 1.3)
                
            # Plush fabric volume & wave folds
            puff = 0.010 * math.sin(t_u * math.pi) * math.sin(t_v * math.pi)
            wrinkle = 0.003 * math.sin(x * 15.0 + y * 8.0)
            z += puff + wrinkle
            
            v = bm.verts.new((x, y, z))
            row_v.append(v)
        grid_verts.append(row_v)
        
    bm.verts.ensure_lookup_table()
    
    for r in range(v_steps - 1):
        for c in range(u_steps - 1):
            bm.faces.new((
                grid_verts[r][c],
                grid_verts[r+1][c],
                grid_verts[r+1][c+1],
                grid_verts[r][c+1]
            ))
            
    bm.to_mesh(mesh)
    bm.free()
    
    sol = obj.modifiers.new('Solidify', 'SOLIDIFY')
    sol.thickness = 0.016
    sol.offset = 0.0
    
    sub = obj.modifiers.new('Subsurf', 'SUBSURF')
    sub.levels = 2
    
    assign_material(obj, mat_comforter)
    smooth_shading(obj)
    return obj

create_folded_comforter()

# Deselect all objects upon completion
bpy.ops.object.select_all(action='DESELECT')
