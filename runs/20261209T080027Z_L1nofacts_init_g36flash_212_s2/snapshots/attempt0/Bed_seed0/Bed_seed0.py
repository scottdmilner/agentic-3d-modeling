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

# ----------------------------------------------------
# 1. BED FRAME: Tapered Legs & Side Rails
# ----------------------------------------------------

# Tapered Leg Generator
def create_tapered_leg(name, location, height=0.38, r_top=0.042, r_bot=0.026):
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
    bev.width = 0.003
    bev.segments = 2
    
    obj.data.materials.append(mat_wood)
    apply_smooth_shading(obj)
    return obj

# Leg positions
leg_x = 0.78
leg_y = 1.02
leg_positions = [
    ("Leg_FL", (-leg_x, -leg_y, 0)),
    ("Leg_FR", (leg_x, -leg_y, 0)),
    ("Leg_BL", (-leg_x, leg_y, 0)),
    ("Leg_BR", (leg_x, leg_y, 0))
]

for name, pos in leg_positions:
    create_tapered_leg(name, pos, height=0.38)

# Frame Rails (Side & End Beams)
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
    bev.width = 0.004
    bev.segments = 2
    
    obj.data.materials.append(material)
    apply_smooth_shading(obj)
    return obj

# Side rails
create_beam("Rail_Left", (0.04, 2.00, 0.15), (-0.78, 0.0, 0.305))
create_beam("Rail_Right", (0.04, 2.00, 0.15), (0.78, 0.0, 0.305))
create_beam("Rail_Foot", (1.52, 0.04, 0.15), (0.0, -1.02, 0.305))
create_beam("Rail_Head", (1.52, 0.04, 0.15), (0.0, 1.02, 0.305))

# Internal support slats
for i in range(7):
    y_pos = -0.8 + i * 0.27
    create_beam(f"Slat_{i}", (1.52, 0.06, 0.02), (0.0, y_pos, 0.25), mat_wood_dark)

# ----------------------------------------------------
# 2. HEADBOARD & FOOTBOARD (Decorative Wooden Panels)
# ----------------------------------------------------

def create_post_cap(name, location, radius=0.048):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=16, radius=radius)
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.scale = (1.0, 1.0, 0.7)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_wood)
    apply_smooth_shading(obj)
    return obj

# Headboard Main Posts
create_beam("HeadPost_L", (0.07, 0.07, 1.35), (-0.78, 1.02, 0.675))
create_beam("HeadPost_R", (0.07, 0.07, 1.35), (0.78, 1.02, 0.675))
create_post_cap("HeadCap_L", (-0.78, 1.02, 1.37))
create_post_cap("HeadCap_R", (0.78, 1.02, 1.37))

# Bottom Headboard Cross Rail
create_beam("HeadRail_Bottom", (1.49, 0.045, 0.08), (0.0, 1.02, 0.42))

# Arched Top Headboard Rail
def create_arched_top_rail(name, width=1.49, thickness=0.045, height_center=1.30, height_edge=1.18, y_pos=1.02):
    bm = bmesh.new()
    segments = 24
    half_w = width / 2.0
    
    # Create front & back profile curves
    verts_front = []
    verts_back = []
    
    for i in range(segments + 1):
        t = i / float(segments)
        x = -half_w + t * width
        # Parabolic arch formula
        z_top = height_edge + (1.0 - (x / half_w)**2) * (height_center - height_edge)
        z_bot = z_top - 0.09
        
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
        
        # Front face
        bm.faces.new((f_b1, f_b2, f_t2, f_t1))
        # Back face
        bm.faces.new((b_b1, b_t1, b_t2, b_b2))
        # Top face
        bm.faces.new((f_t1, f_t2, b_t2, b_t1))
        # Bottom face
        bm.faces.new((f_b1, b_b1, b_b2, f_b2))
        
    # Cap left and right ends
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

# Vertical Decorative Slats in Headboard
num_slats = 9
for i in range(num_slats):
    t = (i + 1) / float(num_slats + 1)
    x = -0.68 + t * 1.36
    z_arch_top = 1.18 + (1.0 - (x / 0.745)**2) * (1.30 - 1.18) - 0.09
    z_bottom = 0.46
    slat_h = z_arch_top - z_bottom
    slat_z = z_bottom + slat_h / 2.0
    create_beam(f"HeadSlat_{i}", (0.055, 0.02, slat_h), (x, 1.02, slat_z), mat_wood_dark)

# Footboard Main Posts & Rails
create_beam("FootPost_L", (0.07, 0.07, 0.68), (-0.78, -1.02, 0.34))
create_beam("FootPost_R", (0.07, 0.07, 0.68), (0.78, -1.02, 0.34))
create_post_cap("FootCap_L", (-0.78, -1.02, 0.70))
create_post_cap("FootCap_R", (0.78, -1.02, 0.70))

create_beam("FootRail_Bottom", (1.49, 0.045, 0.06), (0.0, -1.02, 0.32))
create_beam("FootRail_Top", (1.49, 0.045, 0.06), (0.0, -1.02, 0.63))

# Footboard Slats
for i in range(num_slats):
    t = (i + 1) / float(num_slats + 1)
    x = -0.68 + t * 1.36
    create_beam(f"FootSlat_{i}", (0.055, 0.02, 0.25), (x, -1.02, 0.475), mat_wood_dark)

# ----------------------------------------------------
# 3. GREEN MATTRESS
# ----------------------------------------------------

def create_mattress(name="Mattress", size=(1.48, 1.94, 0.25), location=(0.0, 0.0, 0.485)):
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
    bev.width = 0.06
    bev.segments = 4
    
    sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 1
    sub.render_levels = 1
    
    obj.data.materials.append(mat_mattress)
    apply_smooth_shading(obj)
    return obj

create_mattress()

# Decorative Mattress Piping Seam (Torus Rim around top edge)
def create_piping(name="MattressPiping", radius_x=0.73, radius_y=0.96, z_pos=0.60):
    bm = bmesh.new()
    segments = 64
    pipe_r = 0.012
    
    # Path along outer perimeter of mattress top edge
    pts = []
    for i in range(segments):
        angle = (i / float(segments)) * 2.0 * math.pi
        # Superellipse / rounded rectangle equation
        cos_a = math.cos(angle)
        sen_a = math.sin(angle)
        
        # Soft rectangular shape
        px = math.copysign(abs(cos_a)**0.3, cos_a) * radius_x
        py = math.copysign(abs(sen_a)**0.3, sen_a) * radius_y
        pts.append(Vector((px, py, z_pos)))
        
    for i in range(segments):
        p1 = pts[i]
        p2 = pts[(i + 1) % segments]
        # Create segment cylinders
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
    
    bed_half_w = 0.725
    foot_y_edge = -0.94
    
    for j in range(ny):
        for i in range(nx):
            v = grid_verts[j][i]
            x, y, z = v.co.x, v.co.y, v.co.z
            
            # Procedural surface ripples / cloth wrinkles
            z_ripple = 0.0035 * math.sin(x * 14.0) * math.cos(y * 11.0)
            if is_comforter:
                z_ripple += 0.006 * math.sin(x * 8.0) * math.sin(y * 7.0)
            
            # Side draping over mattress edges (-X and +X)
            if abs(x) > bed_half_w:
                over = abs(x) - bed_half_w
                drop_factor = math.sin(min(over / (width/2.0 - bed_half_w), 1.0) * (math.pi / 2.0))
                z -= drop_factor * drape_x
                # Rippling folds along Y edge
                fold_w = 0.012 * math.sin(y * 20.0) * drop_factor
                if x > 0:
                    x += fold_w
                else:
                    x -= fold_w
            
            # Foot end draping (-Y)
            if y < foot_y_edge:
                over_y = foot_y_edge - y
                drop_y = math.sin(min(over_y / (length/2.0), 1.0) * (math.pi / 2.0))
                z -= drop_y * drape_y_foot
                y -= 0.009 * math.sin(x * 18.0) * drop_y

            # Upper fold turn-down (Folded comforter / blanket cuff)
            fold_len = 0.28 if is_comforter else 0.18
            fold_start = y_max - fold_len
            if y > fold_start:
                t = (y - fold_start) / fold_len
                z_fold = math.sin(t * math.pi) * (0.055 if is_comforter else 0.035)
                y_shift = -t * (0.16 if is_comforter else 0.09) - math.sin(t * math.pi) * 0.04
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
    mod_sol.thickness = 0.024 if is_comforter else 0.009
    mod_sol.offset = 0.0
    
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2
    
    obj.data.materials.append(material)
    apply_smooth_shading(obj)
    return obj

# Light Pink Blanket (Covers lower 65% of bed)
create_draped_bedding(
    name="LightPinkBlanket",
    width=1.62,
    length=1.28,
    center_y=-0.36,
    top_z=0.615,
    drape_x=0.24,
    drape_y_foot=0.24,
    material=mat_blanket,
    is_comforter=False
)

# Folded Comforter / Duvet (Layered over blanket, upper-middle bed)
create_draped_bedding(
    name="FoldedComforter",
    width=1.58,
    length=0.95,
    center_y=0.10,
    top_z=0.635,
    drape_x=0.22,
    drape_y_foot=0.12,
    material=mat_comforter,
    is_comforter=True
)

# ----------------------------------------------------
# 5. PILLOWS ARRANGED AT THE HEADBOARD
# ----------------------------------------------------

def create_plump_pillow(name, size=(0.62, 0.42, 0.16), location=(0,0,0), rotation=(0,0,0), material=mat_pillow_white):
    sx, sy, sz = size[0]/2.0, size[1]/2.0, size[2]/2.0
    
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide(bm, edges=bm.edges, cuts=4)
    
    # Sculpt smooth organic plump shape
    for v in bm.verts:
        nx = v.co.x * 2.0
        ny = v.co.y * 2.0
        nz = v.co.z * 2.0
        
        factor_x = math.cos(nx * math.pi * 0.46)
        factor_y = math.cos(ny * math.pi * 0.46)
        
        v.co.x *= sx * (0.82 + 0.28 * factor_y)
        v.co.y *= sy * (0.82 + 0.28 * factor_x)
        v.co.z *= sz * (0.35 + 0.65 * factor_x * factor_y)
        
        # Subtle tufting / softness wave
        v.co.z += 0.003 * math.sin(v.co.x * 18.0) * math.cos(v.co.y * 18.0)
        
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    obj.location = location
    obj.rotation_euler = Euler(rotation, 'XYZ')
    
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2
    
    obj.data.materials.append(material)
    apply_smooth_shading(obj)
    return obj

# 2 Main Sleeping Pillows leaning on headboard
create_plump_pillow(
    name="Pillow_Main_Left",
    size=(0.62, 0.40, 0.17),
    location=(-0.36, 0.74, 0.72),
    rotation=(math.radians(24), 0, math.radians(-3)),
    material=mat_pillow_white
)

create_plump_pillow(
    name="Pillow_Main_Right",
    size=(0.62, 0.40, 0.17),
    location=(0.36, 0.74, 0.72),
    rotation=(math.radians(24), 0, math.radians(3)),
    material=mat_pillow_white
)

# 2 Decorative Accent Pillows in front
create_plump_pillow(
    name="Pillow_Accent_Left",
    size=(0.44, 0.34, 0.14),
    location=(-0.30, 0.58, 0.68),
    rotation=(math.radians(16), 0, math.radians(-8)),
    material=mat_pillow_accent
)

create_plump_pillow(
    name="Pillow_Accent_Right",
    size=(0.44, 0.34, 0.14),
    location=(0.30, 0.58, 0.68),
    rotation=(math.radians(16), 0, math.radians(8)),
    material=mat_pillow_accent
)
