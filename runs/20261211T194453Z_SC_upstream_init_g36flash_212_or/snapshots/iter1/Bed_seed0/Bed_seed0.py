import bpy
import bmesh
import math
from mathutils import Vector, Euler

# Clear existing scene completely
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)

# Helper function to create materials
def create_material(name, color, roughness=0.5, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
        bsdf.inputs['Metallic'].default_value = metallic
    return mat

# Color Palette
mat_wood = create_material("WoodFrame", (0.35, 0.18, 0.08, 1.0), roughness=0.4)
mat_wood_dark = create_material("WoodDark", (0.22, 0.10, 0.04, 1.0), roughness=0.45)
mat_mattress = create_material("GreenMattress", (0.12, 0.32, 0.18, 1.0), roughness=0.7)
mat_blanket = create_material("PinkBlanket", (0.90, 0.55, 0.62, 1.0), roughness=0.85)
mat_comforter = create_material("IvoryComforter", (0.92, 0.88, 0.80, 1.0), roughness=0.85)
mat_pillow_white = create_material("WhitePillow", (0.95, 0.95, 0.92, 1.0), roughness=0.8)
mat_pillow_accent = create_material("AccentPillow", (0.75, 0.35, 0.40, 1.0), roughness=0.8)

def apply_smooth(obj):
    for poly in obj.data.polygons:
        poly.use_smooth = True

# Helper to create exact box meshes centered at location
def create_box(name, size, location, material=mat_wood, bevel=0.004):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    # Scale vertices to exact size
    sx, sy, sz = size
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
    
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    bpy.context.collection.objects.link(obj)
    
    if bevel > 0:
        bev = obj.modifiers.new(name="Bevel", type='BEVEL')
        bev.width = bevel
        bev.segments = 2
        
    obj.data.materials.append(material)
    apply_smooth(obj)
    return obj

# ----------------------------------------------------
# 1. BED FRAME DIMENSIONS & LEGS
# ----------------------------------------------------
# Overall bed dimensions: Width = 1.6m, Length = 2.1m
bed_w = 1.6
bed_l = 2.1
post_r = 0.04  # post half-width

x_left = -bed_w / 2.0
x_right = bed_w / 2.0
y_foot = -bed_l / 2.0
y_head = bed_l / 2.0

# Corner Tapered Legs (Bottom part of posts)
def create_tapered_leg(name, location, height=0.35, r_top=0.04, r_bot=0.025):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=16,
        radius1=r_bot,
        radius2=r_top,
        depth=height
    )
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = (location[0], location[1], height / 2.0)
    bpy.context.collection.objects.link(obj)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.003
    bev.segments = 2
    
    obj.data.materials.append(mat_wood)
    apply_smooth(obj)
    return obj

create_tapered_leg("Leg_FL", (x_left, y_foot))
create_tapered_leg("Leg_FR", (x_right, y_foot))
create_tapered_leg("Leg_BL", (x_left, y_head))
create_tapered_leg("Leg_BR", (x_right, y_head))

# Side Rails (connecting legs at Z=0.30 to Z=0.45)
rail_h = 0.15
rail_z = 0.35
rail_thick = 0.04

# Left & Right Side Rails
create_box("Rail_Left", (rail_thick, bed_l - 0.08, rail_h), (x_left, 0, rail_z))
create_box("Rail_Right", (rail_thick, bed_l - 0.08, rail_h), (x_right, 0, rail_z))

# Foot & Head Lower Cross Rails
create_box("Rail_Foot", (bed_w - 0.08, rail_thick, rail_h), (0, y_foot, rail_z))
create_box("Rail_Head", (bed_w - 0.08, rail_thick, rail_h), (0, y_head, rail_z))

# Internal Support Slats
for i in range(8):
    y_pos = y_foot + 0.25 + i * 0.23
    create_box(f"Slat_{i}", (bed_w - 0.08, 0.06, 0.02), (0, y_pos, 0.30), mat_wood_dark, bevel=0)

# ----------------------------------------------------
# 2. HEADBOARD & FOOTBOARD POSTS & DECORATIVE PANELS
# ----------------------------------------------------

# Decorative sphere finial caps
def create_post_cap(name, location, radius=0.045):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=16, radius=radius)
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.scale = (1.0, 1.0, 0.8)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_wood)
    apply_smooth(obj)
    return obj

# --- Headboard ---
head_post_h = 1.30
create_box("HeadPost_L", (0.07, 0.07, head_post_h - 0.35), (x_left, y_head, 0.35 + (head_post_h - 0.35)/2.0))
create_box("HeadPost_R", (0.07, 0.07, head_post_h - 0.35), (x_right, y_head, 0.35 + (head_post_h - 0.35)/2.0))
create_post_cap("HeadCap_L", (x_left, y_head, head_post_h + 0.03))
create_post_cap("HeadCap_R", (x_right, y_head, head_post_h + 0.03))

# Headboard Bottom Horizontal Rail
create_box("HeadRail_Bottom", (bed_w - 0.07, 0.04, 0.06), (0, y_head, 0.45))

# Arched Top Headboard Rail
def create_arched_top_rail(name, width, thickness, z_edge, z_center, y_pos):
    bm = bmesh.new()
    segments = 24
    half_w = width / 2.0
    
    verts_f = []
    verts_b = []
    
    for i in range(segments + 1):
        t = i / float(segments)
        x = -half_w + t * width
        # Parabolic arc top curve
        z_top = z_edge + (1.0 - (x / half_w)**2) * (z_center - z_edge)
        z_bot = z_top - 0.08
        
        vf_top = bm.verts.new((x, y_pos - thickness/2.0, z_top))
        vf_bot = bm.verts.new((x, y_pos - thickness/2.0, z_bot))
        vb_top = bm.verts.new((x, y_pos + thickness/2.0, z_top))
        vb_bot = bm.verts.new((x, y_pos + thickness/2.0, z_bot))
        
        verts_f.append((vf_bot, vf_top))
        verts_b.append((vb_bot, vb_top))
        
    bm.verts.ensure_lookup_table()
    
    for i in range(segments):
        f_b1, f_t1 = verts_f[i]
        f_b2, f_t2 = verts_f[i+1]
        b_b1, b_t1 = verts_b[i]
        b_b2, b_t2 = verts_b[i+1]
        
        bm.faces.new((f_b1, f_b2, f_t2, f_t1))
        bm.faces.new((b_b1, b_t1, b_t2, b_b2))
        bm.faces.new((f_t1, f_t2, b_t2, b_t1))
        bm.faces.new((f_b1, b_b1, b_b2, f_b2))
        
    bm.faces.new((verts_f[0][0], verts_f[0][1], verts_b[0][1], verts_b[0][0]))
    bm.faces.new((verts_f[-1][0], verts_b[-1][0], verts_b[-1][1], verts_f[-1][1]))
    
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.003
    bev.segments = 2
    
    obj.data.materials.append(mat_wood)
    apply_smooth(obj)
    return obj

create_arched_top_rail("HeadRail_Top", width=bed_w - 0.07, thickness=0.04, z_edge=1.22, z_center=1.35, y_pos=y_head)

# Vertical Slats in Headboard
num_head_slats = 11
for i in range(num_head_slats):
    t = (i + 1) / float(num_head_slats + 1)
    x = - (bed_w - 0.14) / 2.0 + t * (bed_w - 0.14)
    z_top_arch = 1.22 + (1.0 - (x / ((bed_w - 0.07)/2.0))**2) * (1.35 - 1.22) - 0.08
    z_bot = 0.48
    h_slat = z_top_arch - z_bot
    create_box(f"HeadSlat_{i}", (0.04, 0.02, h_slat), (x, y_head, z_bot + h_slat/2.0), mat_wood_dark, bevel=0.002)

# --- Footboard ---
foot_post_h = 0.65
create_box("FootPost_L", (0.07, 0.07, foot_post_h - 0.35), (x_left, y_foot, 0.35 + (foot_post_h - 0.35)/2.0))
create_box("FootPost_R", (0.07, 0.07, foot_post_h - 0.35), (x_right, y_foot, 0.35 + (foot_post_h - 0.35)/2.0))
create_post_cap("FootCap_L", (x_left, y_foot, foot_post_h + 0.03))
create_post_cap("FootCap_R", (x_right, y_foot, foot_post_h + 0.03))

create_box("FootRail_Bottom", (bed_w - 0.07, 0.04, 0.05), (0, y_foot, 0.38))
create_box("FootRail_Top", (bed_w - 0.07, 0.04, 0.05), (0, y_foot, 0.60))

num_foot_slats = 11
for i in range(num_foot_slats):
    t = (i + 1) / float(num_foot_slats + 1)
    x = - (bed_w - 0.14) / 2.0 + t * (bed_w - 0.14)
    create_box(f"FootSlat_{i}", (0.04, 0.02, 0.17), (x, y_foot, 0.49), mat_wood_dark, bevel=0.002)

# ----------------------------------------------------
# 3. GREEN MATTRESS
# ----------------------------------------------------
mattress_w = bed_w - 0.10
mattress_l = bed_l - 0.10
mattress_h = 0.22
mattress_z = 0.31 + mattress_h / 2.0  # rests on slats Z=0.31

create_box("Mattress", (mattress_w, mattress_l, mattress_h), (0, 0, mattress_z), mat_mattress, bevel=0.04)

# ----------------------------------------------------
# 4. BEDDING (Draped Pink Blanket & Ivory Comforter)
# ----------------------------------------------------

def create_bed_cover(name, width, length, center_y, top_z, drape_x, drape_y_foot, material, fold_back=False):
    nx, ny = 32, 40
    bm = bmesh.new()
    
    grid = []
    x_min, x_max = -width/2.0, width/2.0
    y_min, y_max = center_y - length/2.0, center_y + length/2.0
    
    dx = (x_max - x_min) / (nx - 1)
    dy = (y_max - y_min) / (ny - 1)
    
    for j in range(ny):
        row = []
        y_val = y_min + j * dy
        for i in range(nx):
            x_val = x_min + i * dx
            v = bm.verts.new((x_val, y_val, top_z))
            row.append(v)
        grid.append(row)
        
    bm.verts.ensure_lookup_table()
    
    for j in range(ny - 1):
        for i in range(nx - 1):
            bm.faces.new((grid[j][i], grid[j+1][i], grid[j+1][i+1], grid[j][i+1]))
            
    bm.faces.ensure_lookup_table()
    
    bed_edge_x = mattress_w / 2.0 - 0.02
    foot_edge_y = y_foot + 0.06
    
    for j in range(ny):
        for i in range(nx):
            v = grid[j][i]
            x, y, z = v.co.x, v.co.y, v.co.z
            
            # Gentle fabric surface ripples
            z_ripple = 0.003 * math.sin(x * 12.0) * math.cos(y * 10.0)
            
            # Side draping
            if abs(x) > bed_edge_x:
                over_x = (abs(x) - bed_edge_x) / (width/2.0 - bed_edge_x)
                drop_x = math.sin(min(over_x, 1.0) * (math.pi / 2.0)) * drape_x
                z -= drop_x
                
            # Foot end draping
            if y < foot_edge_y and drape_y_foot > 0:
                over_y = (foot_edge_y - y) / (foot_edge_y - y_min + 1e-4)
                drop_y = math.sin(min(over_y, 1.0) * (math.pi / 2.0)) * drape_y_foot
                z -= drop_y

            # Fold back at the top edge (comforter turn-down)
            if fold_back and y > y_max - 0.25:
                t = (y - (y_max - 0.25)) / 0.25
                z += math.sin(t * math.pi) * 0.04
                y -= t * 0.08
                
            v.co.x = x
            v.co.y = y
            v.co.z = z + z_ripple
            
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    mod_sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.012
    mod_sol.offset = 0.0
    
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 1
    mod_sub.render_levels = 1
    
    obj.data.materials.append(material)
    apply_smooth(obj)
    return obj

# Light Pink Blanket (spread over mattress, draping at sides and foot)
create_bed_cover(
    name="LightPinkBlanket",
    width=mattress_w + 0.35,
    length=mattress_l * 0.75,
    center_y=-0.15,
    top_z=mattress_z + mattress_h/2.0 + 0.008,
    drape_x=0.22,
    drape_y_foot=0.20,
    material=mat_blanket,
    fold_back=False
)

# Folded Ivory Comforter (Layered over upper-middle part with turned-down fold)
create_bed_cover(
    name="FoldedComforter",
    width=mattress_w + 0.30,
    length=1.1,
    center_y=0.25,
    top_z=mattress_z + mattress_h/2.0 + 0.022,
    drape_x=0.18,
    drape_y_foot=0.0,
    material=mat_comforter,
    fold_back=True
)

# ----------------------------------------------------
# 5. PILLOWS AT HEAD OF BED
# ----------------------------------------------------

def create_pillow(name, size, location, rotation, material):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=0.5)
    
    sx, sy, sz = size
    for v in bm.verts:
        nx = v.co.x / 0.5
        ny = v.co.y / 0.5
        nz = v.co.z / 0.5
        
        # Flatten and shape into soft pillow pillow form
        px = math.copysign(abs(nx)**0.65, nx) * (sx / 2.0)
        py = math.copysign(abs(ny)**0.65, ny) * (sy / 2.0)
        pz = nz * (sz / 2.0) * (0.85 + 0.15 * math.cos(nx * math.pi * 0.4) * math.cos(ny * math.pi * 0.4))
        
        v.co.x = px
        v.co.y = py
        v.co.z = pz
        
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    obj.location = location
    obj.rotation_euler = Euler(rotation, 'XYZ')
    
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 1
    mod_sub.render_levels = 1
    
    obj.data.materials.append(material)
    apply_smooth(obj)
    return obj

# Main White Sleeping Pillows (propped up against headboard)
pillow_z = mattress_z + mattress_h/2.0 + 0.10
pillow_y = y_head - 0.28

create_pillow(
    name="Pillow_Main_Left",
    size=(0.60, 0.40, 0.16),
    location=(-0.36, pillow_y, pillow_z),
    rotation=(math.radians(22), 0, math.radians(-4)),
    material=mat_pillow_white
)

create_pillow(
    name="Pillow_Main_Right",
    size=(0.60, 0.40, 0.16),
    location=(0.36, pillow_y, pillow_z),
    rotation=(math.radians(22), 0, math.radians(4)),
    material=mat_pillow_white
)

# Accent Pillows in front
create_pillow(
    name="Pillow_Accent_Left",
    size=(0.42, 0.32, 0.13),
    location=(-0.30, pillow_y - 0.18, pillow_z - 0.03),
    rotation=(math.radians(15), 0, math.radians(-8)),
    material=mat_pillow_accent
)

create_pillow(
    name="Pillow_Accent_Right",
    size=(0.42, 0.32, 0.13),
    location=(0.30, pillow_y - 0.18, pillow_z - 0.03),
    rotation=(math.radians(15), 0, math.radians(8)),
    material=mat_pillow_accent
)