import bpy
import bmesh
import math
from mathutils import Vector, Euler, Matrix

# Clear existing objects and data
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

# Materials
mat_wood = create_material("WoodFrame", (0.24, 0.13, 0.06, 1.0), roughness=0.35)
mat_wood_dark = create_material("WoodDark", (0.16, 0.08, 0.04, 1.0), roughness=0.4)
mat_mattress = create_material("GreenMattress", (0.16, 0.34, 0.22, 1.0), roughness=0.75)
mat_blanket = create_material("PinkBlanket", (0.92, 0.72, 0.76, 1.0), roughness=0.8)
mat_comforter = create_material("IvoryComforter", (0.94, 0.92, 0.87, 1.0), roughness=0.85)
mat_pillow_white = create_material("WhitePillow", (0.96, 0.96, 0.94, 1.0), roughness=0.8)
mat_pillow_accent = create_material("AccentPillow", (0.76, 0.46, 0.50, 1.0), roughness=0.8)

def apply_smooth_shading(obj):
    for poly in obj.data.polygons:
        poly.use_smooth = True

# Helper to create a box mesh beam
def create_beam(name, size, location, material=mat_wood):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.scale = (size[0]/2.0, size[1]/2.0, size[2]/2.0)
    obj.location = location
    bpy.context.collection.objects.link(obj)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.003
    bev.segments = 2
    
    obj.data.materials.append(material)
    apply_smooth_shading(obj)
    return obj

# ----------------------------------------------------
# 1. BED FRAME: Tapered Legs, Posts & Side Rails
# ----------------------------------------------------

# Tapered feet under the corner posts
def create_tapered_leg(name, location, height=0.25, r_top=0.04, r_bot=0.024):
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
    obj.location = (location[0], location[1], location[2] + height / 2.0)
    bpy.context.collection.objects.link(obj)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.002
    bev.segments = 2
    
    obj.data.materials.append(mat_wood)
    apply_smooth_shading(obj)
    return obj

# Base leg coordinates (Z=0.0 to 0.25)
leg_x = 0.75
leg_y = 1.00
create_tapered_leg("Leg_FL", (-leg_x, -leg_y, 0.0))
create_tapered_leg("Leg_FR", ( leg_x, -leg_y, 0.0))
create_tapered_leg("Leg_BL", (-leg_x,  leg_y, 0.0))
create_tapered_leg("Leg_BR", ( leg_x,  leg_y, 0.0))

# Main Corner Posts (rest directly on top of tapered legs at Z=0.25)
# Head posts: Z=0.25 to Z=1.15 (height 0.90, center Z=0.70)
create_beam("HeadPost_L", (0.08, 0.08, 0.90), (-0.75,  1.00, 0.70))
create_beam("HeadPost_R", (0.08, 0.08, 0.90), ( 0.75,  1.00, 0.70))

# Foot posts: Z=0.25 to Z=0.55 (height 0.30, center Z=0.40)
create_beam("FootPost_L", (0.08, 0.08, 0.30), (-0.75, -1.00, 0.40))
create_beam("FootPost_R", (0.08, 0.08, 0.30), ( 0.75, -1.00, 0.40))

# Spherical post finials resting flush on post tops
def create_post_cap(name, location, radius=0.045):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=16, radius=radius)
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.scale = (1.0, 1.0, 0.75)
    # Z-offset ensures bottom of finial rests exactly on top of post
    cap_z = location[2] + radius * 0.75
    obj.location = (location[0], location[1], cap_z)
    bpy.context.collection.objects.link(obj)
    
    obj.data.materials.append(mat_wood)
    apply_smooth_shading(obj)
    return obj

create_post_cap("HeadCap_L", (-0.75,  1.00, 1.15))
create_post_cap("HeadCap_R", ( 0.75,  1.00, 1.15))
create_post_cap("FootCap_L", (-0.75, -1.00, 0.55))
create_post_cap("FootCap_R", ( 0.75, -1.00, 0.55))

# Side Rails & End Beams (Z=0.25 to 0.40, height 0.15, center Z=0.325)
# Side rails span between head and foot posts cleanly
create_beam("Rail_Left",  (0.04, 1.92, 0.15), (-0.75,  0.00, 0.325))
create_beam("Rail_Right", (0.04, 1.92, 0.15), ( 0.75,  0.00, 0.325))
create_beam("Rail_Foot",  (1.42, 0.04, 0.15), ( 0.00, -1.00, 0.325))
create_beam("Rail_Head",  (1.42, 0.04, 0.15), ( 0.00,  1.00, 0.325))

# Internal support slats (supporting mattress base)
for i in range(7):
    y_pos = -0.80 + i * 0.266
    create_beam(f"Slat_{i}", (1.42, 0.06, 0.02), (0.0, y_pos, 0.38), mat_wood_dark)

# ----------------------------------------------------
# 2. HEADBOARD & FOOTBOARD (Structured Wood Panels)
# ----------------------------------------------------

# Headboard Bottom Rail
create_beam("HeadRail_Bottom", (1.42, 0.04, 0.06), (0.0, 1.00, 0.43))

# Arched Top Headboard Rail (Connects directly to post tops at Z=1.15)
def create_arched_top_rail(name, width=1.42, thickness=0.04, height_center=1.25, height_edge=1.15, rail_h=0.08, y_pos=1.00):
    bm = bmesh.new()
    segments = 24
    half_w = width / 2.0
    
    verts_front = []
    verts_back = []
    
    for i in range(segments + 1):
        t = i / float(segments)
        x = -half_w + t * width
        norm_x = x / half_w
        z_top = height_edge + (1.0 - norm_x**2) * (height_center - height_edge)
        z_bot = z_top - rail_h
        
        vf_top = bm.verts.new((x, y_pos - thickness/2.0, z_top))
        vf_bot = bm.verts.new((x, y_pos - thickness/2.0, z_bot))
        vb_top = bm.verts.new((x, y_pos + thickness/2.0, z_top))
        vb_bot = bm.verts.new((x, y_pos + thickness/2.0, z_bot))
        
        verts_front.append((vf_bot, vf_top))
        verts_back.append((vb_bot, vb_top))
        
    bm.verts.ensure_lookup_table()
    
    for i in range(segments):
        f_b1, f_t1 = verts_front[i]
        f_b2, f_t2 = verts_front[i+1]
        b_b1, b_t1 = verts_back[i]
        b_b2, b_t2 = verts_back[i+1]
        
        bm.faces.new((f_b1, f_b2, f_t2, f_t1))
        bm.faces.new((b_b1, b_t1, b_t2, b_b2))
        bm.faces.new((f_t1, f_t2, b_t2, b_t1))
        bm.faces.new((f_b1, b_b1, b_b2, f_b2))
        
    bm.faces.new((verts_front[0][0], verts_front[0][1], verts_back[0][1], verts_back[0][0]))
    bm.faces.new((verts_front[-1][0], verts_back[-1][0], verts_back[-1][1], verts_front[-1][1]))
    
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.003
    bev.segments = 2
    
    obj.data.materials.append(mat_wood)
    apply_smooth_shading(obj)
    return obj

create_arched_top_rail("HeadRail_Top")

# Vertical Decorative Slats in Headboard (Flush with bottom rail and top arch)
num_slats = 9
for i in range(num_slats):
    t = (i + 1) / float(num_slats + 1)
    x = -0.65 + t * 1.30
    norm_x = x / 0.71
    z_arch_bot = (1.15 - 0.08) + (1.0 - norm_x**2) * (1.25 - 1.15)
    z_bottom = 0.46
    slat_h = z_arch_bot - z_bottom
    slat_z = z_bottom + slat_h / 2.0
    create_beam(f"HeadSlat_{i}", (0.05, 0.02, slat_h), (x, 1.00, slat_z), mat_wood_dark)

# Footboard Rails & Spindles
create_beam("FootRail_Bottom", (1.42, 0.04, 0.06), (0.0, -1.00, 0.33))
create_beam("FootRail_Top",    (1.42, 0.04, 0.06), (0.0, -1.00, 0.52))

# Footboard vertical spindles connecting top and bottom foot rails
for i in range(num_slats):
    t = (i + 1) / float(num_slats + 1)
    x = -0.65 + t * 1.30
    create_beam(f"FootSlat_{i}", (0.05, 0.02, 0.13), (x, -1.00, 0.425), mat_wood_dark)

# ----------------------------------------------------
# 3. GREEN MATTRESS
# ----------------------------------------------------

def create_mattress(name="Mattress", size=(1.38, 1.88, 0.22), location=(0.0, -0.02, 0.50)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.scale = (size[0]/2.0, size[1]/2.0, size[2]/2.0)
    obj.location = location
    bpy.context.collection.objects.link(obj)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.05
    bev.segments = 4
    
    sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 1
    sub.render_levels = 1
    
    obj.data.materials.append(mat_mattress)
    apply_smooth_shading(obj)
    return obj

create_mattress()

# Mattress Piping Rim
def create_piping(name="MattressPiping", radius_x=0.68, radius_y=0.93, z_pos=0.605):
    bm = bmesh.new()
    segments = 64
    pipe_r = 0.01
    
    pts = []
    for i in range(segments):
        angle = (i / float(segments)) * 2.0 * math.pi
        cos_a = math.cos(angle)
        sen_a = math.sin(angle)
        
        px = math.copysign(abs(cos_a)**0.25, cos_a) * radius_x
        py = math.copysign(abs(sen_a)**0.25, sen_a) * radius_y - 0.02
        pts.append(Vector((px, py, z_pos)))
        
    for i in range(segments):
        p1 = pts[i]
        p2 = pts[(i + 1) % segments]
        axis = p2 - p1
        length = axis.length
        if length > 0.0001:
            axis.normalize()
            rot = Vector((0, 0, 1)).rotation_difference(axis)
            mid = (p1 + p2) * 0.5
            
            bmesh.ops.create_cone(
                bm,
                cap_ends=True,
                radius1=pipe_r,
                radius2=pipe_r,
                depth=length,
                matrix=Matrix.Translation(mid) @ rot.to_matrix().to_4x4(),
                segments=8
            )
            
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_mattress)
    apply_smooth_shading(obj)
    return obj

create_piping()

# ----------------------------------------------------
# 4. LAYERED BEDDING (Light Pink Blanket & Comforter)
# ----------------------------------------------------

def create_draped_bedding(name, width, length, center_y, top_z, drape_x, drape_y_foot, material, is_comforter=False):
    nx, ny = 38, 48
    bm = bmesh.new()
    
    grid_verts = []
    x_min, x_max = -width/2.0, width/2.0
    y_min, y_max = center_y - length/2.0, center_y + length/2.0
    
    dx = (x_max - x_min) / (nx - 1)
    dy = (y_max - y_min) / (ny - 1)
    
    for j in range(ny):
        row = []
        y_raw = y_min + j * dy
        for i in range(nx):
            x_raw = x_min + i * dx
            v = bm.verts.new((x_raw, y_raw, top_z))
            row.append(v)
        grid_verts.append(row)
        
    bm.verts.ensure_lookup_table()
    
    for j in range(ny - 1):
        for i in range(nx - 1):
            bm.faces.new((grid_verts[j][i], grid_verts[j+1][i], grid_verts[j+1][i+1], grid_verts[j][i+1]))
            
    bm.faces.ensure_lookup_table()
    
    bed_half_w = 0.69
    foot_y_edge = -0.92
    
    for j in range(ny):
        for i in range(nx):
            v = grid_verts[j][i]
            x, y, z = v.co.x, v.co.y, v.co.z
            
            z_ripple = 0.003 * math.sin(x * 14.0) * math.cos(y * 11.0)
            if is_comforter:
                z_ripple += 0.005 * math.sin(x * 8.0) * math.sin(y * 7.0)
            
            if abs(x) > bed_half_w:
                over = abs(x) - bed_half_w
                drop_factor = math.sin(min(over / (width/2.0 - bed_half_w), 1.0) * (math.pi / 2.0))
                z -= drop_factor * drape_x
                fold_w = 0.01 * math.sin(y * 20.0) * drop_factor
                if x > 0:
                    x += fold_w
                else:
                    x -= fold_w
            
            if y < foot_y_edge:
                over_y = foot_y_edge - y
                drop_y = math.sin(min(over_y / (length/2.0), 1.0) * (math.pi / 2.0))
                z -= drop_y * drape_y_foot
                y -= 0.008 * math.sin(x * 18.0) * drop_y

            fold_len = 0.26 if is_comforter else 0.16
            fold_start = y_max - fold_len
            if y > fold_start:
                t = (y - fold_start) / fold_len
                z_fold = math.sin(t * math.pi) * (0.05 if is_comforter else 0.03)
                y_shift = -t * (0.15 if is_comforter else 0.08) - math.sin(t * math.pi) * 0.03
                z += z_fold
                y = fold_start + y_shift
                
            v.co.x = x
            v.co.y = y
            v.co.z = z + z_ripple
            
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    mod_sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.022 if is_comforter else 0.008
    mod_sol.offset = 0.0
    
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2
    
    obj.data.materials.append(material)
    apply_smooth_shading(obj)
    return obj

# Light Pink Blanket (Covers lower portion of mattress)
create_draped_bedding(
    name="LightPinkBlanket",
    width=1.52,
    length=1.20,
    center_y=-0.32,
    top_z=0.615,
    drape_x=0.22,
    drape_y_foot=0.22,
    material=mat_blanket,
    is_comforter=False
)

# Folded Comforter / Duvet (Layered over blanket, upper bed)
create_draped_bedding(
    name="FoldedComforter",
    width=1.48,
    length=0.90,
    center_y=0.10,
    top_z=0.635,
    drape_x=0.20,
    drape_y_foot=0.10,
    material=mat_comforter,
    is_comforter=True
)

# ----------------------------------------------------
# 5. PILLOWS ARRANGED AT THE HEADBOARD
# ----------------------------------------------------

def create_plump_pillow(name, size=(0.60, 0.40, 0.16), location=(0,0,0), rotation=(0,0,0), material=mat_pillow_white):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=24, radius=0.5)
    
    half_x, half_y, half_z = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    
    for v in bm.verts:
        nx = v.co.x / 0.5
        ny = v.co.y / 0.5
        nz = v.co.z / 0.5
        
        px = math.copysign(abs(nx)**0.5, nx) * half_x if nx != 0 else 0
        py = math.copysign(abs(ny)**0.5, ny) * half_y if ny != 0 else 0
        pz = nz * half_z * (0.8 + 0.2 * math.cos(nx * math.pi * 0.45) * math.cos(ny * math.pi * 0.45))
        
        pz += 0.002 * math.sin(px * 20.0) * math.cos(py * 20.0)
        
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
    apply_smooth_shading(obj)
    return obj

# 2 Main Sleeping Pillows resting on mattress and headboard
create_plump_pillow(
    name="Pillow_Main_Left",
    size=(0.58, 0.38, 0.16),
    location=(-0.34, 0.72, 0.71),
    rotation=(math.radians(20), 0, math.radians(-3)),
    material=mat_pillow_white
)

create_plump_pillow(
    name="Pillow_Main_Right",
    size=(0.58, 0.38, 0.16),
    location=(0.34, 0.72, 0.71),
    rotation=(math.radians(20), 0, math.radians(3)),
    material=mat_pillow_white
)

# 2 Decorative Accent Pillows in front
create_plump_pillow(
    name="Pillow_Accent_Left",
    size=(0.42, 0.32, 0.13),
    location=(-0.28, 0.56, 0.67),
    rotation=(math.radians(15), 0, math.radians(-7)),
    material=mat_pillow_accent
)

create_plump_pillow(
    name="Pillow_Accent_Right",
    size=(0.42, 0.32, 0.13),
    location=(0.28, 0.56, 0.67),
    rotation=(math.radians(15), 0, math.radians(7)),
    material=mat_pillow_accent
)