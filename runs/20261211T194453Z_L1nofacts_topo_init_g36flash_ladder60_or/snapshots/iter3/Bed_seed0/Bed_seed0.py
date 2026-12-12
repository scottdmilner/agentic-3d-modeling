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

# Helper to create basic rectangular beams with clean quad mesh and precise dimensions
def create_beam(name, size, location, material=mat_wood):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    bpy.context.collection.objects.link(obj)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.004
    bev.segments = 2
    
    obj.data.materials.append(material)
    apply_smooth_shading(obj)
    return obj

# ----------------------------------------------------
# 1. INTEGRATED CORNER POSTS WITH TAPERED LEGS
# ----------------------------------------------------

def create_corner_post(name, location_xy, z_bottom=0.0, z_top=1.25, post_w=0.08, taper_h=0.22, taper_bot_w=0.045):
    bm = bmesh.new()
    x_loc, y_loc = location_xy
    hw = post_w / 2.0
    hw_bot = taper_bot_w / 2.0
    
    z0 = z_bottom
    z1 = z_bottom + taper_h
    z2 = z_top
    
    # Vertices
    v0 = bm.verts.new((-hw_bot, -hw_bot, z0))
    v1 = bm.verts.new(( hw_bot, -hw_bot, z0))
    v2 = bm.verts.new(( hw_bot,  hw_bot, z0))
    v3 = bm.verts.new((-hw_bot,  hw_bot, z0))
    
    v4 = bm.verts.new((-hw, -hw, z1))
    v5 = bm.verts.new(( hw, -hw, z1))
    v6 = bm.verts.new(( hw,  hw, z1))
    v7 = bm.verts.new((-hw,  hw, z1))
    
    v8  = bm.verts.new((-hw, -hw, z2))
    v9  = bm.verts.new(( hw, -hw, z2))
    v10 = bm.verts.new(( hw,  hw, z2))
    v11 = bm.verts.new((-hw,  hw, z2))
    
    # Faces
    bm.faces.new((v3, v2, v1, v0))
    bm.faces.new((v0, v1, v5, v4))
    bm.faces.new((v1, v2, v6, v5))
    bm.faces.new((v2, v3, v7, v6))
    bm.faces.new((v3, v0, v4, v7))
    bm.faces.new((v4, v5, v9, v8))
    bm.faces.new((v5, v6, v10, v9))
    bm.faces.new((v6, v7, v11, v10))
    bm.faces.new((v7, v4, v8, v11))
    bm.faces.new((v8, v9, v10, v11))
    
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = (x_loc, y_loc, 0.0)
    bpy.context.collection.objects.link(obj)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.003
    bev.segments = 2
    
    obj.data.materials.append(mat_wood)
    apply_smooth_shading(obj)
    return obj

# Main Corner Posts (Connected directly from ground up)
create_corner_post("HeadPost_L", (-0.78, 1.02), z_bottom=0.0, z_top=1.25)
create_corner_post("HeadPost_R", (0.78, 1.02), z_bottom=0.0, z_top=1.25)
create_corner_post("FootPost_L", (-0.78, -1.02), z_bottom=0.0, z_top=0.65)
create_corner_post("FootPost_R", (0.78, -1.02), z_bottom=0.0, z_top=0.65)

# Quad-based Decorative Caps flush on top of corner posts
def create_post_cap(name, location, radius=0.048):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    for _ in range(2):
        bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=1, use_grid_fill=True)
    for v in bm.verts:
        v.co.normalize()
        v.co *= radius
        v.co.z *= 0.70
        
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_wood)
    apply_smooth_shading(obj)
    return obj

create_post_cap("HeadCap_L", (-0.78, 1.02, 1.275))
create_post_cap("HeadCap_R", (0.78, 1.02, 1.275))
create_post_cap("FootCap_L", (-0.78, -1.02, 0.675))
create_post_cap("FootCap_R", (0.78, -1.02, 0.675))

# ----------------------------------------------------
# 2. FRAME RAILS & SLATS (Solid connection between posts)
# ----------------------------------------------------

# Side rails connecting directly between headboard and footboard corner posts
create_beam("Rail_Left", (0.06, 2.04, 0.18), (-0.78, 0.0, 0.36))
create_beam("Rail_Right", (0.06, 2.04, 0.18), (0.78, 0.0, 0.36))

# Internal mattress support slats spanning between side rails
for i in range(7):
    y_pos = -0.80 + i * 0.266
    create_beam(f"Slat_{i}", (1.50, 0.06, 0.03), (0.0, y_pos, 0.28), mat_wood_dark)

# ----------------------------------------------------
# 3. HEADBOARD & FOOTBOARD (Solidly intersecting components)
# ----------------------------------------------------

# Bottom Headboard Cross Rail (Spans X from -0.78 to 0.78 directly into posts)
create_beam("HeadRail_Bottom", (1.56, 0.05, 0.12), (0.0, 1.02, 0.35))

# Arched Top Headboard Rail (Spans X from -0.78 to 0.78 into top of head posts)
def create_arched_top_rail(name, width=1.56, thickness=0.05, height_center=1.25, height_edge=1.15, y_pos=1.02):
    bm = bmesh.new()
    segments = 24
    half_w = width / 2.0
    
    verts_front = []
    verts_back = []
    
    for i in range(segments + 1):
        t = i / float(segments)
        x = -half_w + t * width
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

# Vertical Headboard Slats (Embedded solidly inside bottom and top headboard rails)
num_slats = 9
for i in range(num_slats):
    t = (i + 1) / float(num_slats + 1)
    x = -0.68 + t * 1.36
    z_bottom = 0.33
    z_arch_bot = 1.06 + (1.0 - (x / 0.78)**2) * (1.16 - 1.06)
    z_top = z_arch_bot + 0.03
    slat_h = z_top - z_bottom
    slat_z = (z_bottom + z_top) / 2.0
    create_beam(f"HeadSlat_{i}", (0.04, 0.025, slat_h), (x, 1.02, slat_z), mat_wood_dark)

# Footboard Rails & Slats (Spans X from -0.78 to 0.78 directly into foot posts)
create_beam("FootRail_Bottom", (1.56, 0.05, 0.10), (0.0, -1.02, 0.35))
create_beam("FootRail_Top", (1.56, 0.05, 0.08), (0.0, -1.02, 0.62))

for i in range(num_slats):
    t = (i + 1) / float(num_slats + 1)
    x = -0.68 + t * 1.36
    z_bottom = 0.32  # Embeds inside FootRail_Bottom
    z_top = 0.64     # Embeds inside FootRail_Top
    slat_h = z_top - z_bottom
    slat_z = (z_bottom + z_top) / 2.0
    create_beam(f"FootSlat_{i}", (0.04, 0.025, slat_h), (x, -1.02, slat_z), mat_wood_dark)

# ----------------------------------------------------
# 4. GREEN MATTRESS & PIPING
# ----------------------------------------------------

def create_mattress(name="Mattress", size=(1.46, 1.94, 0.22), location=(0.0, 0.0, 0.40)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    bpy.context.collection.objects.link(obj)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.04
    bev.segments = 4
    
    sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 1
    sub.render_levels = 1
    
    obj.data.materials.append(mat_mattress)
    apply_smooth_shading(obj)
    return obj

create_mattress()

# Continuous Quad-Tube Mattress Piping Seam
def create_piping(name="MattressPiping", width=1.46, length=1.94, z_pos=0.51, radius=0.012):
    bm = bmesh.new()
    segments_path = 64
    circle_segs = 8
    
    r_corner = 0.08
    hx = width/2.0 - r_corner
    hy = length/2.0 - r_corner
    
    path_pts = []
    corners = [(hx, hy), (-hx, hy), (-hx, -hy), (hx, -hy)]
    angles = [(0, math.pi/2), (math.pi/2, math.pi), (math.pi, 3*math.pi/2), (3*math.pi/2, 2*math.pi)]
    
    pts_per_arc = segments_path // 4
    for (cx, cy), (a1, a2) in zip(corners, angles):
        for k in range(pts_per_arc):
            ang = a1 + (a2 - a1) * (k / pts_per_arc)
            px = cx + r_corner * math.cos(ang)
            py = cy + r_corner * math.sin(ang)
            path_pts.append(Vector((px, py, z_pos)))
            
    num_p = len(path_pts)
    ring_verts = []
    
    for i in range(num_p):
        p_curr = path_pts[i]
        p_next = path_pts[(i + 1) % num_p]
        p_prev = path_pts[(i - 1 + num_p) % num_p]
        
        tangent = (p_next - p_prev).normalized()
        normal = Vector((-tangent.y, tangent.x, 0)).normalized()
        binormal = tangent.cross(normal).normalized()
        
        row = []
        for c in range(circle_segs):
            c_ang = 2.0 * math.pi * c / circle_segs
            offset = (normal * math.cos(c_ang) + binormal * math.sin(c_ang)) * radius
            v = bm.verts.new(p_curr + offset)
            row.append(v)
        ring_verts.append(row)
        
    for i in range(num_p):
        i_next = (i + 1) % num_p
        for c in range(circle_segs):
            c_next = (c + 1) % circle_segs
            v1 = ring_verts[i][c]
            v2 = ring_verts[i_next][c]
            v3 = ring_verts[i_next][c_next]
            v4 = ring_verts[i][c_next]
            bm.faces.new((v1, v2, v3, v4))
            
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
# 5. LAYERED BEDDING (Light Pink Blanket & Comforter)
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
    
    bed_half_w = 0.73
    foot_y_edge = -0.97
    
    for j in range(ny):
        for i in range(nx):
            v = grid_verts[j][i]
            x, y, z = v.co.x, v.co.y, v.co.z
            
            z_ripple = 0.0035 * math.sin(x * 14.0) * math.cos(y * 11.0)
            if is_comforter:
                z_ripple += 0.006 * math.sin(x * 8.0) * math.sin(y * 7.0)
            
            if abs(x) > bed_half_w:
                over = abs(x) - bed_half_w
                drop_factor = math.sin(min(over / (width/2.0 - bed_half_w), 1.0) * (math.pi / 2.0))
                z -= drop_factor * drape_x
                fold_w = 0.012 * math.sin(y * 20.0) * drop_factor
                if x > 0:
                    x += fold_w
                else:
                    x -= fold_w
            
            if y < foot_y_edge:
                over_y = foot_y_edge - y
                drop_y = math.sin(min(over_y / (length/2.0), 1.0) * (math.pi / 2.0))
                z -= drop_y * drape_y_foot
                y -= 0.009 * math.sin(x * 18.0) * drop_y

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

# Light Pink Blanket (Lower portion)
create_draped_bedding(
    name="LightPinkBlanket",
    width=1.56,
    length=1.30,
    center_y=-0.30,
    top_z=0.515,
    drape_x=0.22,
    drape_y_foot=0.22,
    material=mat_blanket,
    is_comforter=False
)

# Folded Comforter (Upper-middle bed)
create_draped_bedding(
    name="FoldedComforter",
    width=1.52,
    length=0.95,
    center_y=0.12,
    top_z=0.535,
    drape_x=0.20,
    drape_y_foot=0.10,
    material=mat_comforter,
    is_comforter=True
)

# ----------------------------------------------------
# 6. QUAD-TOPOLOGY PLUMP PILLOWS AT HEADBOARD
# ----------------------------------------------------

def create_plump_pillow(name, size=(0.60, 0.38, 0.16), location=(0,0,0), rotation=(0,0,0), material=mat_pillow_white):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for _ in range(3):
        bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=1, use_grid_fill=True)
    
    half_x, half_y, half_z = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    
    for v in bm.verts:
        vec = v.co.normalized()
        nx, ny, nz = vec.x, vec.y, vec.z
        
        px = nx * half_x * 1.15
        py = ny * half_y * 1.15
        pz = nz * half_z * (0.8 + 0.2 * math.cos(nx * math.pi * 0.45) * math.cos(ny * math.pi * 0.45))
        
        v.co.x = math.copysign(min(abs(px), half_x), px)
        v.co.y = math.copysign(min(abs(py), half_y), py)
        v.co.z = pz + 0.002 * math.sin(px * 18.0) * math.cos(py * 18.0)
        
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

# Main Sleeping Pillows
create_plump_pillow(
    name="Pillow_Main_Left",
    size=(0.60, 0.38, 0.16),
    location=(-0.34, 0.68, 0.60),
    rotation=(math.radians(24), 0, math.radians(-3)),
    material=mat_pillow_white
)

create_plump_pillow(
    name="Pillow_Main_Right",
    size=(0.60, 0.38, 0.16),
    location=(0.34, 0.68, 0.60),
    rotation=(math.radians(24), 0, math.radians(3)),
    material=mat_pillow_white
)

# Decorative Accent Pillows
create_plump_pillow(
    name="Pillow_Accent_Left",
    size=(0.42, 0.32, 0.13),
    location=(-0.28, 0.52, 0.57),
    rotation=(math.radians(16), 0, math.radians(-8)),
    material=mat_pillow_accent
)

create_plump_pillow(
    name="Pillow_Accent_Right",
    size=(0.42, 0.32, 0.13),
    location=(0.28, 0.52, 0.57),
    rotation=(math.radians(16), 0, math.radians(8)),
    material=mat_pillow_accent
)
