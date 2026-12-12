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

# Helper function to create PBR materials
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

# Rich color palette
mat_wood = create_material("WarmWood", (0.24, 0.12, 0.05, 1.0), roughness=0.35)
mat_wood_dark = create_material("DarkWood", (0.15, 0.07, 0.03, 1.0), roughness=0.4)
mat_mattress = create_material("GreenMattress", (0.14, 0.35, 0.20, 1.0), roughness=0.7)
mat_blanket = create_material("PinkBlanket", (0.86, 0.50, 0.58, 1.0), roughness=0.85)
mat_comforter = create_material("IvoryComforter", (0.93, 0.90, 0.82, 1.0), roughness=0.85)
mat_pillow_white = create_material("WhitePillow", (0.95, 0.95, 0.93, 1.0), roughness=0.8)
mat_pillow_accent = create_material("AccentPillow", (0.78, 0.38, 0.45, 1.0), roughness=0.8)

def apply_smooth(obj):
    for poly in obj.data.polygons:
        poly.use_smooth = True

def create_box(name, size, location, material=mat_wood, bevel=0.004):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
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
# 1. BED FRAME & TAPERED LEGS
# ----------------------------------------------------
bed_w = 1.6
bed_l = 2.1
x_left = -bed_w / 2.0
x_right = bed_w / 2.0
y_foot = -bed_l / 2.0
y_head = bed_l / 2.0

def create_tapered_post(name, location, total_h, leg_h=0.30, post_w=0.075, bot_r=0.025):
    bm = bmesh.new()
    # Bottom tapered leg part (cone/truncated pyramid)
    bm_leg = bmesh.new()
    bmesh.ops.create_cone(bm_leg, cap_ends=True, cap_tris=False, segments=16, radius1=bot_r, radius2=post_w*0.6, depth=leg_h)
    for v in bm_leg.verts:
        v.co.z += leg_h / 2.0
        
    # Upper square post part
    bm_post = bmesh.new()
    post_len = total_h - leg_h
    bmesh.ops.create_cube(bm_post, size=1.0)
    for v in bm_post.verts:
        v.co.x *= post_w
        v.co.y *= post_w
        v.co.z = v.co.z * post_len + leg_h + post_len / 2.0
        
    # Merge meshes into one
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm_post.to_mesh(mesh)
    bm_leg.to_mesh(mesh)
    bm_leg.free()
    bm_post.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    bpy.context.collection.objects.link(obj)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.003
    bev.segments = 2
    
    obj.data.materials.append(mat_wood)
    apply_smooth(obj)
    return obj

# 4 Corner Posts with Tapered Legs
create_tapered_post("Post_FL", (x_left, y_foot, 0), total_h=0.68)
create_tapered_post("Post_FR", (x_right, y_foot, 0), total_h=0.68)
create_tapered_post("Post_HL", (x_left, y_head, 0), total_h=1.35)
create_tapered_post("Post_HR", (x_right, y_head, 0), total_h=1.35)

# Ball Finials on Post Tops
def create_finial(name, location, radius=0.048):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=16, radius=radius)
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.scale = (1.0, 1.0, 0.85)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_wood)
    apply_smooth(obj)
    return obj

create_finial("Finial_FL", (x_left, y_foot, 0.71))
create_finial("Finial_FR", (x_right, y_foot, 0.71))
create_finial("Finial_HL", (x_left, y_head, 1.38))
create_finial("Finial_HR", (x_right, y_head, 1.38))

# Frame Side Rails
rail_z = 0.35
rail_h = 0.14
rail_thick = 0.04
create_box("Rail_Left", (rail_thick, bed_l - 0.10, rail_h), (x_left, 0, rail_z))
create_box("Rail_Right", (rail_thick, bed_l - 0.10, rail_h), (x_right, 0, rail_z))
create_box("Rail_Foot", (bed_w - 0.10, rail_thick, rail_h), (0, y_foot, rail_z))
create_box("Rail_Head", (bed_w - 0.10, rail_thick, rail_h), (0, y_head, rail_z))

# Slats under mattress
for i in range(7):
    y_pos = y_foot + 0.30 + i * 0.25
    create_box(f"Slat_{i}", (bed_w - 0.08, 0.08, 0.02), (0, y_pos, 0.30), mat_wood_dark, bevel=0)

# ----------------------------------------------------
# 2. HEADBOARD & FOOTBOARD DETAILS
# ----------------------------------------------------
# Headboard bottom rail & arched top rail
create_box("HeadRail_Bottom", (bed_w - 0.08, 0.04, 0.05), (0, y_head, 0.45))

def create_arched_rail(name, width, thickness, z_edge, z_center, y_pos):
    bm = bmesh.new()
    segments = 24
    half_w = width / 2.0
    verts_f, verts_b = [], []
    
    for i in range(segments + 1):
        t = i / float(segments)
        x = -half_w + t * width
        z_top = z_edge + (1.0 - (x / half_w)**2) * (z_center - z_edge)
        z_bot = z_top - 0.07
        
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

create_arched_rail("HeadRail_Top", width=bed_w - 0.08, thickness=0.04, z_edge=1.22, z_center=1.35, y_pos=y_head)

# Headboard Slats
num_slats = 11
for i in range(num_slats):
    t = (i + 1) / float(num_slats + 1)
    x = - (bed_w - 0.14) / 2.0 + t * (bed_w - 0.14)
    z_top = 1.22 + (1.0 - (x / ((bed_w - 0.08)/2.0))**2) * (1.35 - 1.22) - 0.07
    z_bot = 0.47
    h_slat = z_top - z_bot
    create_box(f"HeadSlat_{i}", (0.04, 0.02, h_slat), (x, y_head, z_bot + h_slat/2.0), mat_wood_dark, bevel=0.002)

# Footboard Rail & Slats
create_box("FootRail_Bottom", (bed_w - 0.08, 0.04, 0.05), (0, y_foot, 0.38))
create_box("FootRail_Top", (bed_w - 0.08, 0.04, 0.05), (0, y_foot, 0.63))

for i in range(num_slats):
    t = (i + 1) / float(num_slats + 1)
    x = - (bed_w - 0.14) / 2.0 + t * (bed_w - 0.14)
    create_box(f"FootSlat_{i}", (0.04, 0.02, 0.20), (x, y_foot, 0.50), mat_wood_dark, bevel=0.002)

# ----------------------------------------------------
# 3. MATTRESS (GREEN)
# ----------------------------------------------------
mattress_w = bed_w - 0.10
mattress_l = bed_l - 0.10
mattress_h = 0.22
mattress_z = 0.31 + mattress_h / 2.0

create_box("Mattress", (mattress_w, mattress_l, mattress_h), (0, 0, mattress_z), mat_mattress, bevel=0.035)

# ----------------------------------------------------
# 4. BEDDING (SMOOTH DRAPED FABRICS)
# ----------------------------------------------------
def create_draped_sheet(name, width, length, center_y, top_z, drape_side=0.22, drape_foot=0.22, material=mat_blanket):
    nx, ny = 40, 48
    bm = bmesh.new()
    
    x_min, x_max = -width/2.0, width/2.0
    y_min, y_max = center_y - length/2.0, center_y + length/2.0
    
    bed_edge_x = mattress_w / 2.0
    foot_edge_y = y_foot + 0.05
    
    grid = []
    for j in range(ny):
        row = []
        ty = j / (ny - 1)
        y_raw = y_min + ty * (y_max - y_min)
        for i in range(nx):
            tx = i / (nx - 1)
            x_raw = x_min + tx * (x_max - x_min)
            
            x, y, z = x_raw, y_raw, top_z
            
            # Smooth side drape curve
            if abs(x_raw) > bed_edge_x:
                over = (abs(x_raw) - bed_edge_x) / (width/2.0 - bed_edge_x)
                # Smooth cosine drop
                drop = (1.0 - math.cos(over * math.pi * 0.5)) * drape_side
                z -= drop
                # Inward subtle drape curve
                x = math.copysign(bed_edge_x + (abs(x_raw) - bed_edge_x) * 0.7, x_raw)
                
            # Smooth foot drape curve
            if y_raw < foot_edge_y and drape_foot > 0:
                over_y = (foot_edge_y - y_raw) / (foot_edge_y - y_min + 1e-4)
                drop_y = (1.0 - math.cos(over_y * math.pi * 0.5)) * drape_foot
                z -= drop_y
                y = foot_edge_y - (foot_edge_y - y_raw) * 0.7
                
            # Soft fabric wrinkles
            z += 0.004 * math.sin(x_raw * 14.0 + y_raw * 8.0) * math.cos(x_raw * 6.0)
            
            v = bm.verts.new((x, y, z))
            row.append(v)
        grid.append(row)
        
    bm.verts.ensure_lookup_table()
    for j in range(ny - 1):
        for i in range(nx - 1):
            bm.faces.new((grid[j][i], grid[j+1][i], grid[j+1][i+1], grid[j][i+1]))
            
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    mod_sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.008
    mod_sol.offset = 0.0
    
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2
    
    obj.data.materials.append(material)
    apply_smooth(obj)
    return obj

# Pink Blanket (draped across bottom 2/3 of mattress and hanging down sides/foot)
create_draped_sheet(
    name="LightPinkBlanket",
    width=mattress_w + 0.34,
    length=mattress_l * 0.72,
    center_y=-0.22,
    top_z=mattress_z + mattress_h/2.0 + 0.006,
    drape_side=0.20,
    drape_foot=0.22,
    material=mat_blanket
)

# Ivory Comforter (Layered on top, folded back neat section at the upper portion)
create_draped_sheet(
    name="IvoryComforterMain",
    width=mattress_w + 0.28,
    length=1.05,
    center_y=0.05,
    top_z=mattress_z + mattress_h/2.0 + 0.016,
    drape_side=0.16,
    drape_foot=0.0,
    material=mat_comforter
)

# Folded Turn-down Comforter Layer near the pillows
def create_folded_comforter(name, location, size, material=mat_comforter):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
        # Add puffiness
        v.co.z += 0.01 * math.cos(v.co.x * 6.0)
        
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    bpy.context.collection.objects.link(obj)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.02
    bev.segments = 3
    
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 1
    
    obj.data.materials.append(material)
    apply_smooth(obj)
    return obj

create_folded_comforter(
    name="ComforterFold",
    location=(0, 0.48, mattress_z + mattress_h/2.0 + 0.025),
    size=(mattress_w + 0.22, 0.32, 0.04),
    material=mat_comforter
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
        
        # Soft pillow distortion with puffy center and thin edges
        px = math.copysign(abs(nx)**0.6, nx) * (sx / 2.0)
        py = math.copysign(abs(ny)**0.6, ny) * (sy / 2.0)
        pz = nz * (sz / 2.0) * (0.80 + 0.20 * math.cos(nx * math.pi * 0.45) * math.cos(ny * math.pi * 0.45))
        
        v.co.x = px
        v.co.y = py
        v.co.z = pz
        
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.rotation_euler = Euler(rotation, 'XYZ')
    bpy.context.collection.objects.link(obj)
    
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 1
    mod_sub.render_levels = 1
    
    obj.data.materials.append(material)
    apply_smooth(obj)
    return obj

# Main Sleeping Pillows (White)
pillow_z = mattress_z + mattress_h/2.0 + 0.09
pillow_y = y_head - 0.26

create_pillow(
    name="Pillow_Main_Left",
    size=(0.64, 0.42, 0.15),
    location=(-0.35, pillow_y, pillow_z),
    rotation=(math.radians(24), 0, math.radians(-3)),
    material=mat_pillow_white
)

create_pillow(
    name="Pillow_Main_Right",
    size=(0.64, 0.42, 0.15),
    location=(0.35, pillow_y, pillow_z),
    rotation=(math.radians(24), 0, math.radians(3)),
    material=mat_pillow_white
)

# Accent Decorative Pillows (Pink/Mauve)
create_pillow(
    name="Pillow_Accent_Left",
    size=(0.44, 0.32, 0.12),
    location=(-0.28, pillow_y - 0.18, pillow_z - 0.02),
    rotation=(math.radians(16), 0, math.radians(-6)),
    material=mat_pillow_accent
)

create_pillow(
    name="Pillow_Accent_Right",
    size=(0.44, 0.32, 0.12),
    location=(0.28, pillow_y - 0.18, pillow_z - 0.02),
    rotation=(math.radians(16), 0, math.radians(6)),
    material=mat_pillow_accent
)