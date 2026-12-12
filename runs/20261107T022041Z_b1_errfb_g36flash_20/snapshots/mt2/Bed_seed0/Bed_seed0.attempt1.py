import bpy
import bmesh
import math
from mathutils import Vector, Euler, Matrix

# Clear existing objects in scene
bpy.ops.wm.read_factory_settings(use_empty=True)

scene = bpy.context.scene

# --- Material Helpers ---
def make_material(name, color_rgba, roughness=0.5):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color_rgba
        bsdf.inputs["Roughness"].default_value = roughness
    return mat

mat_wood = make_material("Wood_Frame", (0.22, 0.12, 0.05, 1.0), roughness=0.35)
mat_green_mattress = make_material("Green_Mattress", (0.14, 0.33, 0.19, 1.0), roughness=0.7)
mat_pink_blanket = make_material("Pink_Blanket", (0.90, 0.65, 0.70, 1.0), roughness=0.8)
mat_comforter = make_material("Cream_Comforter", (0.94, 0.92, 0.86, 1.0), roughness=0.85)
mat_pillow_main = make_material("Pillow_White", (0.95, 0.94, 0.92, 1.0), roughness=0.9)
mat_pillow_accent = make_material("Pillow_Pink_Accent", (0.85, 0.52, 0.60, 1.0), roughness=0.75)

# --- Scene Assembly Root ---
bed_root = bpy.data.objects.new("Bed_Assembly", None)
scene.collection.objects.link(bed_root)

def object_from_bmesh(name, bm, material=None, parent=bed_root):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    if material:
        obj.data.materials.append(material)
    if parent:
        obj.parent = parent
    return obj

# --- 1. Wooden Bed Frame ---
def build_frame():
    bm = bmesh.new()
    
    post_w = 0.075
    post_d = 0.075
    head_h = 1.25
    foot_h = 0.62
    bed_w = 1.68
    bed_l = 2.12
    
    x_off = bed_w / 2.0
    y_off = bed_l / 2.0
    
    # 4 Corner Posts (Tapered bottom feet + straight post + top cap)
    leg_positions = [
        (-x_off,  y_off, head_h),
        ( x_off,  y_off, head_h),
        (-x_off, -y_off, foot_h),
        ( x_off, -y_off, foot_h),
    ]
    
    for px, py, ph in leg_positions:
        # Tapered foot from Z=0 to Z=0.25
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            segments=4,
            radius1=0.03,
            radius2=post_w * 0.707,
            depth=0.25,
            matrix=Matrix.Translation((px, py, 0.125)) * Matrix.Rotation(math.pi/4, 4, 'Z')
        )
        # Main upper post
        post_height = ph - 0.25
        bmesh.ops.create_cube(
            bm,
            size=1.0,
            matrix=Matrix.Translation((px, py, 0.25 + post_height/2.0)) * 
                   Matrix.Scale(post_w, 4, (1,0,0)) * 
                   Matrix.Scale(post_d, 4, (0,1,0)) * 
                   Matrix.Scale(post_height, 4, (0,0,1))
        )
        # Decorative pyramid cap on top of posts
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            segments=4,
            radius1=post_w * 0.75,
            radius2=0.005,
            depth=0.06,
            matrix=Matrix.Translation((px, py, ph + 0.03)) * Matrix.Rotation(math.pi/4, 4, 'Z')
        )

    # Side Rails (Left & Right)
    rail_h = 0.18
    rail_t = 0.035
    rail_z = 0.35
    rail_l = bed_l - post_d
    
    for sx in [-x_off, x_off]:
        bmesh.ops.create_cube(
            bm,
            size=1.0,
            matrix=Matrix.Translation((sx, 0, rail_z)) * 
                   Matrix.Scale(rail_t, 4, (1,0,0)) * 
                   Matrix.Scale(rail_l, 4, (0,1,0)) * 
                   Matrix.Scale(rail_h, 4, (0,0,1))
        )

    # Headboard Main Panel & Decorative Crown Moulding
    hb_w = bed_w - post_w
    hb_z_start = 0.45
    hb_z_end = 1.18
    hb_h = hb_z_end - hb_z_start
    hb_thick = 0.045
    
    bmesh.ops.create_cube(
        bm,
        size=1.0,
        matrix=Matrix.Translation((0, y_off, hb_z_start + hb_h/2.0)) * 
               Matrix.Scale(hb_w, 4, (1,0,0)) * 
               Matrix.Scale(hb_thick, 4, (0,1,0)) * 
               Matrix.Scale(hb_h, 4, (0,0,1))
    )
    bmesh.ops.create_cube(
        bm,
        size=1.0,
        matrix=Matrix.Translation((0, y_off, hb_z_end + 0.025)) * 
               Matrix.Scale(bed_w + 0.04, 4, (1,0,0)) * 
               Matrix.Scale(0.08, 4, (0,1,0)) * 
               Matrix.Scale(0.05, 4, (0,0,1))
    )
    
    # Footboard Panel & Moulding
    fb_z_start = 0.32
    fb_z_end = 0.58
    fb_h = fb_z_end - fb_z_start
    
    bmesh.ops.create_cube(
        bm,
        size=1.0,
        matrix=Matrix.Translation((0, -y_off, fb_z_start + fb_h/2.0)) * 
               Matrix.Scale(hb_w, 4, (1,0,0)) * 
               Matrix.Scale(hb_thick, 4, (0,1,0)) * 
               Matrix.Scale(fb_h, 4, (0,0,1))
    )
    bmesh.ops.create_cube(
        bm,
        size=1.0,
        matrix=Matrix.Translation((0, -y_off, fb_z_end + 0.02)) * 
               Matrix.Scale(bed_w + 0.04, 4, (1,0,0)) * 
               Matrix.Scale(0.07, 4, (0,1,0)) * 
               Matrix.Scale(0.04, 4, (0,0,1))
    )
    
    # Wooden Support Slats
    num_slats = 9
    slat_w = hb_w - 0.02
    slat_spacing = (bed_l - 0.3) / (num_slats - 1)
    for i in range(num_slats):
        sy = -y_off + 0.15 + i * slat_spacing
        bmesh.ops.create_cube(
            bm,
            size=1.0,
            matrix=Matrix.Translation((0, sy, 0.29)) * 
                   Matrix.Scale(slat_w, 4, (1,0,0)) * 
                   Matrix.Scale(0.08, 4, (0,1,0)) * 
                   Matrix.Scale(0.02, 4, (0,0,1))
        )

    # Decorative Recessed Trim Frames (Headboard & Footboard)
    panel_centers_x = [-0.48, 0.0, 0.48]
    for cx in panel_centers_x:
        bmesh.ops.create_cube(
            bm,
            size=1.0,
            matrix=Matrix.Translation((cx, y_off - 0.024, hb_z_start + hb_h/2.0)) * 
                   Matrix.Scale(0.40, 4, (1,0,0)) * 
                   Matrix.Scale(0.015, 4, (0,1,0)) * 
                   Matrix.Scale(hb_h - 0.12, 4, (0,0,1))
        )
        bmesh.ops.create_cube(
            bm,
            size=1.0,
            matrix=Matrix.Translation((cx, -y_off + 0.024, fb_z_start + fb_h/2.0)) * 
                   Matrix.Scale(0.40, 4, (1,0,0)) * 
                   Matrix.Scale(0.015, 4, (0,1,0)) * 
                   Matrix.Scale(fb_h - 0.08, 4, (0,0,1))
        )

    obj = object_from_bmesh("Bed_Frame", bm, mat_wood)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.005
    bev.segments = 2
    return obj

# --- 2. Green Mattress ---
def build_mattress():
    bm = bmesh.new()
    
    mw, ml, mh = 1.56, 1.96, 0.26
    z_center = 0.30 + mh / 2.0
    
    bmesh.ops.create_cube(
        bm,
        size=1.0,
        matrix=Matrix.Translation((0, -0.02, z_center)) * 
               Matrix.Scale(mw, 4, (1,0,0)) * 
               Matrix.Scale(ml, 4, (0,1,0)) * 
               Matrix.Scale(mh, 4, (0,0,1))
    )
    
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=4, use_grid_fill=True)
    
    # Organic cushion bulging
    for v in bm.verts:
        nx = v.co.x / (mw / 2.0)
        ny = (v.co.y + 0.02) / (ml / 2.0)
        nz = (v.co.z - z_center) / (mh / 2.0)
        
        if abs(nz - 1.0) < 0.1:
            dist_sq = (nx*nx + ny*ny)
            v.co.z += 0.015 * math.cos(min(1.0, math.sqrt(dist_sq)) * (math.pi / 2.2))
        if abs(nz) < 0.9:
            v.co.x += 0.01 * math.sin(nz * math.pi) * (1.0 if nx > 0 else -1.0) * math.cos(ny * math.pi / 2)

    obj = object_from_bmesh("Mattress", bm, mat_green_mattress)
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.04
    bev.segments = 4
    
    sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 1
    
    # Piping Border Around Top Edge
    bm_pipe = bmesh.new()
    pipe_radius = 0.012
    top_z = z_center + mh/2.0
    rect_pts = [
        Vector((mw/2.0 - 0.02,  ml/2.0 - 0.04, top_z + 0.005)),
        Vector((-mw/2.0 + 0.02, ml/2.0 - 0.04, top_z + 0.005)),
        Vector((-mw/2.0 + 0.02, -ml/2.0 + 0.00, top_z + 0.005)),
        Vector((mw/2.0 - 0.02,  -ml/2.0 + 0.00, top_z + 0.005)),
    ]
    for i in range(4):
        p1 = rect_pts[i]
        p2 = rect_pts[(i+1)%4]
        edge_vec = p2 - p1
        length = edge_vec.length
        mid = (p1 + p2) / 2.0
        rot = edge_vec.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        bmesh.ops.create_cone(
            bm_pipe,
            cap_ends=True,
            segments=8,
            radius1=pipe_radius,
            radius2=pipe_radius,
            depth=length,
            matrix=Matrix.Translation(mid) * rot
        )
    object_from_bmesh("Mattress_Piping", bm_pipe, mat_green_mattress)
    return obj

# --- 3. Light Pink Blanket ---
def build_pink_blanket():
    bm = bmesh.new()
    
    x_res, y_res = 36, 40
    ml_start, ml_end = -0.98, 0.32
    top_z = 0.575
    
    verts_grid = []
    for iy in range(y_res):
        v_row = []
        ty = iy / (y_res - 1)
        py = ml_start + ty * (ml_end - ml_start)
        
        for ix in range(x_res):
            tx = ix / (x_res - 1)
            px = -0.92 + tx * 1.84
            pz = top_z
            
            # Side Drape
            abs_x = abs(px)
            if abs_x > 0.74:
                drape_dist = abs_x - 0.74
                pz -= 0.28 * (1.0 - math.cos(min(1.0, drape_dist / 0.18) * math.pi / 2))
                pz += 0.015 * math.sin(py * 16.0 + (1.0 if px > 0 else -1.0)) * math.sin(drape_dist * 20.0)
            
            # Foot Drape
            if py < -0.90:
                foot_drape = (-0.90 - py)
                pz -= 0.24 * (1.0 - math.cos(min(1.0, foot_drape / 0.10) * math.pi / 2))
                pz += 0.012 * math.cos(px * 18.0) * (foot_drape / 0.10)
            
            # Top Surface Wrinkles
            if abs_x <= 0.74 and py >= -0.90:
                pz += 0.006 * math.sin(px * 10.0 + py * 8.0) * math.cos(py * 14.0)
                
            v = bm.verts.new((px, py, pz))
            v_row.append(v)
        verts_grid.append(v_row)
        
    bm.verts.ensure_lookup_table()
    for iy in range(y_res - 1):
        for ix in range(x_res - 1):
            bm.faces.new((verts_grid[iy][ix], verts_grid[iy][ix+1], verts_grid[iy+1][ix+1], verts_grid[iy+1][ix]))
            
    bm.normal_update()
    obj = object_from_bmesh("Pink_Blanket", bm, mat_pink_blanket)
    
    sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    sol.thickness = 0.012
    sol.offset = 1.0
    
    sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 2
    return obj

# --- 4. Folded Comforter / Duvet ---
def build_folded_comforter():
    bm = bmesh.new()
    
    x_res, y_res = 32, 32
    top_z = 0.585
    verts_grid = []
    
    for iy in range(y_res):
        ty = iy / (y_res - 1)
        
        # Fold geometry curve along Y/Z
        if ty <= 0.68:
            py = 0.08 + (ty / 0.68) * 0.57
            pz = top_z + 0.025 * math.sin(ty * math.pi)
        else:
            fold_t = (ty - 0.68) / 0.32
            angle = fold_t * math.pi
            py = 0.65 - 0.18 * (1.0 - math.cos(angle)) / 2.0
            pz = top_z + 0.02 + 0.045 * math.sin(angle)

        v_row = []
        for ix in range(x_res):
            tx = ix / (x_res - 1)
            px = -0.86 + tx * 1.72
            curr_z = pz
            
            abs_x = abs(px)
            if abs_x > 0.76:
                drape = abs_x - 0.76
                curr_z -= 0.22 * (1.0 - math.cos(min(1.0, drape / 0.14) * math.pi / 2))
                
            curr_z += 0.018 * math.sin(tx * math.pi * 6) * math.sin(ty * math.pi * 5)
            
            v = bm.verts.new((px, py, curr_z))
            v_row.append(v)
        verts_grid.append(v_row)
        
    for iy in range(y_res - 1):
        for ix in range(x_res - 1):
            bm.faces.new((verts_grid[iy][ix], verts_grid[iy][ix+1], verts_grid[iy+1][ix+1], verts_grid[iy+1][ix]))
            
    bm.normal_update()
    obj = object_from_bmesh("Folded_Comforter", bm, mat_comforter)
    
    sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    sol.thickness = 0.035
    sol.offset = 0.0
    
    sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 2
    return obj

# --- 5. Pillows Arranged at Head ---
def make_pillow_mesh(name, width, depth, thickness, mat):
    bm = bmesh.new()
    
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=3, use_grid_fill=True)
    
    for v in bm.verts:
        nx = v.co.x * 2.0
        ny = v.co.y * 2.0
        nz = v.co.z * 2.0
        
        puff_factor = math.cos(nx * math.pi * 0.45) * math.cos(ny * math.pi * 0.45)
        
        v.co.x = nx * (width / 2.0)
        v.co.y = ny * (depth / 2.0)
        v.co.z = nz * (thickness / 2.0) * (0.25 + 0.75 * puff_factor)
        v.co.z += 0.005 * math.sin(nx * 8.0) * math.cos(ny * 6.0)

    obj = object_from_bmesh(name, bm, mat)
    
    sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 2
    return obj

def place_pillows():
    # Back sleeping pillows leaning on headboard
    p_bg_1 = make_pillow_mesh("Pillow_Back_L", 0.68, 0.44, 0.18, mat_pillow_main)
    p_bg_1.location = Vector((-0.38, 0.74, 0.68))
    p_bg_1.rotation_euler = Euler((math.radians(24), 0, math.radians(-4)), 'XYZ')
    
    p_bg_2 = make_pillow_mesh("Pillow_Back_R", 0.68, 0.44, 0.18, mat_pillow_main)
    p_bg_2.location = Vector((0.38, 0.74, 0.68))
    p_bg_2.rotation_euler = Euler((math.radians(24), 0, math.radians(4)), 'XYZ')
    
    # Front sleeping pillows
    p_fg_1 = make_pillow_mesh("Pillow_Front_L", 0.62, 0.40, 0.16, mat_pillow_main)
    p_fg_1.location = Vector((-0.35, 0.58, 0.62))
    p_fg_1.rotation_euler = Euler((math.radians(16), 0, math.radians(-2)), 'XYZ')
    
    p_fg_2 = make_pillow_mesh("Pillow_Front_R", 0.62, 0.40, 0.16, mat_pillow_main)
    p_fg_2.location = Vector((0.35, 0.58, 0.62))
    p_fg_2.rotation_euler = Euler((math.radians(16), 0, math.radians(2)), 'XYZ')

    # Decorative accent throw pillow
    p_acc = make_pillow_mesh("Pillow_Accent", 0.42, 0.38, 0.14, mat_pillow_accent)
    p_acc.location = Vector((0.0, 0.48, 0.58))
    p_acc.rotation_euler = Euler((math.radians(12), math.radians(6), math.radians(8)), 'XYZ')

# Build everything
build_frame()
build_mattress()
build_pink_blanket()
build_folded_comforter()
place_pillows()

# Ensure smooth shading across all meshes
for obj in scene.collection.objects:
    if obj.type == 'MESH':
        if hasattr(obj.data, "shade_smooth"):
            obj.data.shade_smooth()
        else:
            for poly in obj.data.polygons:
                poly.use_smooth = True
