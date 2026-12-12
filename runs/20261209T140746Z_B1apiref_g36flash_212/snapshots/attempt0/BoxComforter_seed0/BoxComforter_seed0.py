import bpy
import bmesh
import math
import mathutils
from mathutils import Vector, Matrix

# ----------------------------------------------------
# 1. Clear Default Scene
# ----------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

if bpy.context.scene:
    bpy.context.scene.cursor.location = (0, 0, 0)

# ----------------------------------------------------
# 2. Material Helper & Color Palette
# ----------------------------------------------------
def create_fabric_mat(name, color_rgba):
    mat = bpy.data.materials.new(name=name)
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color_rgba
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.85
    return mat

mat_peach    = create_fabric_mat("PeachPink",   (0.95, 0.62, 0.58, 1.0))
mat_lavender = create_fabric_mat("Lavender",    (0.72, 0.58, 0.78, 1.0))
mat_cream    = create_fabric_mat("Cream",       (0.96, 0.92, 0.83, 1.0))
mat_blue     = create_fabric_mat("PaleBlue",    (0.62, 0.78, 0.88, 1.0))
mat_thread   = create_fabric_mat("StitchThread",(0.95, 0.93, 0.88, 1.0))

materials_list = [mat_peach, mat_lavender, mat_cream, mat_blue, mat_thread]

# ----------------------------------------------------
# 3. Comforter Parameters & Height Functions
# ----------------------------------------------------
W = 1.8   # Total width X
H = 2.2   # Total length Y
nx, ny = 5, 6
sub_x, sub_y = 8, 8

NX = nx * sub_x + 1
NY = ny * sub_y + 1

bw = W / nx
bh = H / ny
x0 = -W / 2.0
y0 = -H / 2.0

# Patch layout mapping (0: Peach, 1: Lavender, 2: Cream, 3: PaleBlue)
patch_map = [
    [0, 3, 0, 2, 0],  # j=0
    [1, 0, 2, 0, 3],  # j=1
    [0, 2, 0, 1, 0],  # j=2
    [3, 0, 1, 0, 2],  # j=3
    [0, 1, 0, 3, 0],  # j=4
    [1, 1, 1, 1, 1],  # j=5 (Top border area under fold)
]

def get_drape(x, y):
    """Low-frequency undulating fabric drape across the surface."""
    return 0.014 * math.sin(1.8 * x + 0.6 * y) + 0.010 * math.cos(1.2 * x - 1.5 * y)

def get_surface_point(x, y, is_top=True):
    """Calculates 3D coordinates for the puffy box-stitched quilt surface."""
    u_local = (x - (x0 + min(nx - 1, max(0, int((x - x0) / bw))) * bw)) / bw
    v_local = (y - (y0 + min(ny - 1, max(0, int((y - y0) / bh))) * bh)) / bh
    
    u_clamped = max(0.0, min(1.0, u_local))
    v_clamped = max(0.0, min(1.0, v_local))
    
    # Box puff profile (convex in middle, pinched at seam edges)
    p_u = math.sin(math.pi * u_clamped)
    p_v = math.sin(math.pi * v_clamped)
    puff = math.pow(p_u * p_v, 0.7)
    
    # Micro wrinkles
    wrinkle = 0.0025 * math.sin(3.0 * math.pi * u_clamped + 3.0 * math.pi * v_clamped) * p_u * p_v
    drape = get_drape(x, y)
    
    if is_top:
        z = 0.022 + 0.028 * puff + drape + wrinkle
    else:
        z = -0.022 - 0.018 * puff + drape
        
    return Vector((x, y, z))

def get_surface_normal(x, y, is_top=True):
    eps = 0.004
    p = get_surface_point(x, y, is_top)
    px = get_surface_point(x + eps, y, is_top)
    py = get_surface_point(x, y + eps, is_top)
    vx = px - p
    vy = py - p
    n = vx.cross(vy)
    if n.length > 0:
        n.normalize()
    else:
        n = Vector((0, 0, 1))
    return n

# ----------------------------------------------------
# 4. Generate Main Comforter Body
# ----------------------------------------------------
bm = bmesh.new()
top_verts = []
bot_verts = []

for j_idx in range(NY):
    row_top = []
    row_bot = []
    y = y0 + (j_idx / (NY - 1)) * H
    for i_idx in range(NX):
        x = x0 + (i_idx / (NX - 1)) * W
        pt_top = get_surface_point(x, y, is_top=True)
        pt_bot = get_surface_point(x, y, is_top=False)
        
        row_top.append(bm.verts.new(pt_top))
        row_bot.append(bm.verts.new(pt_bot))
    top_verts.append(row_top)
    bot_verts.append(row_bot)

bm.verts.ensure_lookup_table()

# Create Quilt Top and Bottom Faces with Patch Material Assignments
for j_idx in range(NY - 1):
    for i_idx in range(NX - 1):
        cell_x = min(nx - 1, i_idx // sub_x)
        cell_y = min(ny - 1, j_idx // sub_y)
        mat_idx = patch_map[cell_y][cell_x]
        
        # Top Face
        v_t = [
            top_verts[j_idx][i_idx],
            top_verts[j_idx][i_idx + 1],
            top_verts[j_idx + 1][i_idx + 1],
            top_verts[j_idx + 1][i_idx]
        ]
        f_top = bm.faces.new(v_t)
        f_top.material_index = mat_idx
        f_top.smooth = True
        
        # Bottom Face
        v_b = [
            bot_verts[j_idx][i_idx],
            bot_verts[j_idx + 1][i_idx],
            bot_verts[j_idx + 1][i_idx + 1],
            bot_verts[j_idx][i_idx + 1]
        ]
        f_bot = bm.faces.new(v_b)
        f_bot.material_index = mat_idx
        f_bot.smooth = True

# Create Side Wall Faces
for i_idx in range(NX - 1):
    cell_x = min(nx - 1, i_idx // sub_x)
    # Bottom side (-Y)
    v1 = [top_verts[0][i_idx], top_verts[0][i_idx+1], bot_verts[0][i_idx+1], bot_verts[0][i_idx]]
    f1 = bm.faces.new(v1)
    f1.material_index = patch_map[0][cell_x]
    f1.smooth = True
    # Top side (+Y)
    v2 = [top_verts[NY-1][i_idx+1], top_verts[NY-1][i_idx], bot_verts[NY-1][i_idx], bot_verts[NY-1][i_idx+1]]
    f2 = bm.faces.new(v2)
    f2.material_index = patch_map[ny-1][cell_x]
    f2.smooth = True

for j_idx in range(NY - 1):
    cell_y = min(ny - 1, j_idx // sub_y)
    # Left side (-X)
    v1 = [top_verts[j_idx+1][0], top_verts[j_idx][0], bot_verts[j_idx][0], bot_verts[j_idx+1][0]]
    f1 = bm.faces.new(v1)
    f1.material_index = patch_map[cell_y][0]
    f1.smooth = True
    # Right side (+X)
    v2 = [top_verts[j_idx][NX-1], top_verts[j_idx+1][NX-1], bot_verts[j_idx+1][NX-1], bot_verts[j_idx][NX-1]]
    f2 = bm.faces.new(v2)
    f2.material_index = patch_map[cell_y][nx-1]
    f2.smooth = True

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

mesh_comforter = bpy.data.meshes.new("ComforterMesh")
bm.to_mesh(mesh_comforter)
bm.free()

obj_comforter = bpy.data.objects.new("Comforter", mesh_comforter)
for m in materials_list:
    obj_comforter.data.materials.append(m)

bpy.context.collection.objects.link(obj_comforter)

# ----------------------------------------------------
# 5. Folded Lavender Border Cuff (Top Short End)
# ----------------------------------------------------
bm_cuff = bmesh.new()
cuff_nx = 32
cuff_ny = 24
y_cuff_start = y0 + 4.8 * bh
y_cuff_end   = y0 + H

cuff_grid_verts = []

for j_idx in range(cuff_ny):
    row = []
    t = j_idx / (cuff_ny - 1)  # 0 to 1 wrapping loop
    
    # Path wrapping from bottom surface around top fold back onto upper surface
    for i_idx in range(cuff_nx):
        x = x0 + (i_idx / (cuff_nx - 1)) * W
        
        if t < 0.45:
            # Under layer resting right over quilt
            y = y_cuff_start + (t / 0.45) * (y_cuff_end - y_cuff_start)
            surf_p = get_surface_point(x, y, is_top=True)
            norm = get_surface_normal(x, y, is_top=True)
            p = surf_p + norm * 0.003
        elif t < 0.55:
            # Fold loop turn at short edge
            angle = (t - 0.45) / 0.10 * math.pi
            y = y_cuff_end + 0.03 * math.sin(angle)
            base_p = get_surface_point(x, y_cuff_end, is_top=True)
            norm = get_surface_normal(x, y_cuff_end, is_top=True)
            p = base_p + norm * (0.003 + 0.02 * math.sin(angle)) + Vector((0, 0.02 * math.sin(angle), 0))
        else:
            # Over layer turned back over top surface
            t_back = (t - 0.55) / 0.45
            y = y_cuff_end - t_back * (y_cuff_end - y_cuff_start)
            surf_p = get_surface_point(x, y, is_top=True)
            norm = get_surface_normal(x, y, is_top=True)
            puff_cuff = 0.006 * math.sin(math.pi * t_back)
            p = surf_p + norm * (0.014 + puff_cuff)
            
        row.append(bm_cuff.verts.new(p))
    cuff_grid_verts.append(row)

for j_idx in range(cuff_ny - 1):
    for i_idx in range(cuff_nx - 1):
        v = [
            cuff_grid_verts[j_idx][i_idx],
            cuff_grid_verts[j_idx][i_idx + 1],
            cuff_grid_verts[j_idx + 1][i_idx + 1],
            cuff_grid_verts[j_idx + 1][i_idx]
        ]
        f = bm_cuff.faces.new(v)
        f.material_index = 1  # Lavender
        f.smooth = True

bmesh.ops.recalc_face_normals(bm_cuff, faces=bm_cuff.faces)
mesh_cuff = bpy.data.meshes.new("CuffMesh")
bm_cuff.to_mesh(mesh_cuff)
bm_cuff.free()

obj_cuff = bpy.data.objects.new("LavenderBorderCuff", mesh_cuff)
for m in materials_list:
    obj_cuff.data.materials.append(m)
bpy.context.collection.objects.link(obj_cuff)

# ----------------------------------------------------
# 6. Physical 3D Polka-Dot Fabrics on Printed Patches
# ----------------------------------------------------
bm_dots = bmesh.new()

def add_polka_dot(bm_target, center_x, center_y, dot_radius, dot_mat_idx):
    p_center = get_surface_point(center_x, center_y, is_top=True)
    norm = get_surface_normal(center_x, center_y, is_top=True)
    
    # Alignment matrix to surface normal
    rot_q = norm.to_track_quat('Z', 'Y')
    mat_rot = rot_q.to_matrix().to_4x4()
    
    segments = 12
    dot_verts = []
    
    # Circle vertices
    for i in range(segments):
        ang = 2.0 * math.pi * i / segments
        dx = dot_radius * math.cos(ang)
        dy = dot_radius * math.sin(ang)
        local_v = Vector((dx, dy, 0.001))
        world_v = p_center + mat_rot @ local_v + norm * 0.0008
        dot_verts.append(bm_target.verts.new(world_v))
        
    f = bm_target.faces.new(dot_verts)
    f.material_index = dot_mat_idx
    f.smooth = True

# Add polka dots on Lavender (1) and PaleBlue (3) grid patches
for j in range(ny - 1): # Skip top fold area
    for i in range(nx):
        pttype = patch_map[j][i]
        if pttype in (1, 3):
            dot_mat = 2 if pttype == 1 else 1 # Cream dots on Lavender, Lavender dots on PaleBlue
            box_cx = x0 + (i + 0.5) * bw
            box_cy = y0 + (j + 0.5) * bh
            
            # 3x3 array of dots inside patch
            for du in (-0.28, 0.0, 0.28):
                for dv in (-0.28, 0.0, 0.28):
                    dot_x = box_cx + du * bw
                    dot_y = box_cy + dv * bh
                    add_polka_dot(bm_dots, dot_x, dot_y, 0.016, dot_mat)

mesh_dots = bpy.data.meshes.new("PolkaDotsMesh")
bm_dots.to_mesh(mesh_dots)
bm_dots.free()

obj_dots = bpy.data.objects.new("PolkaDots", mesh_dots)
for m in materials_list:
    obj_dots.data.materials.append(m)
bpy.context.collection.objects.link(obj_dots)

# ----------------------------------------------------
# 7. Physical Box-Stitch Thread Lines
# ----------------------------------------------------
bm_stitches = bmesh.new()

def add_stitch_segment(bm_target, p1, p2, thread_radius=0.0015):
    vec = p2 - p1
    length = vec.length
    if length < 1e-4:
        return
    dir_v = vec.normalized()
    mid_p = (p1 + p2) * 0.5
    
    rot_q = dir_v.to_track_quat('Z', 'Y')
    mat_rot = rot_q.to_matrix().to_4x4()
    
    # 4-sided micro stitch cylinder
    v1 = mid_p + mat_rot @ Vector(( thread_radius, 0, -length*0.4))
    v2 = mid_p + mat_rot @ Vector((-thread_radius, 0, -length*0.4))
    v3 = mid_p + mat_rot @ Vector((-thread_radius, 0,  length*0.4))
    v4 = mid_p + mat_rot @ Vector(( thread_radius, 0,  length*0.4))
    
    verts = [bm_target.verts.new(v) for v in (v1, v2, v3, v4)]
    f = bm_target.faces.new(verts)
    f.material_index = 4  # StitchThread
    f.smooth = True

# Vertical seam lines
for i in range(1, nx):
    seam_x = x0 + i * bw
    y_curr = y0
    y_max_stitch = y0 + 4.8 * bh
    while y_curr < y_max_stitch:
        p_start = get_surface_point(seam_x, y_curr, is_top=True)
        p_end   = get_surface_point(seam_x, min(y_max_stitch, y_curr + 0.012), is_top=True)
        add_stitch_segment(bm_stitches, p_start, p_end)
        y_curr += 0.022  # Stitch step + gap

# Horizontal seam lines
for j in range(1, ny):
    seam_y = y0 + j * bh
    x_curr = x0
    while x_curr < x0 + W:
        p_start = get_surface_point(x_curr, seam_y, is_top=True)
        p_end   = get_surface_point(min(x0 + W, x_curr + 0.012), seam_y, is_top=True)
        add_stitch_segment(bm_stitches, p_start, p_end)
        x_curr += 0.022

mesh_stitches = bpy.data.meshes.new("StitchesMesh")
bm_stitches.to_mesh(mesh_stitches)
bm_stitches.free()

obj_stitches = bpy.data.objects.new("BoxStitches", mesh_stitches)
for m in materials_list:
    obj_stitches.data.materials.append(m)
bpy.context.collection.objects.link(obj_stitches)

# ----------------------------------------------------
# 8. Perimeter Fabric Piping / Binding Rim
# ----------------------------------------------------
bm_piping = bmesh.new()

def generate_piping_path(path_pts, radius=0.009):
    for idx in range(len(path_pts) - 1):
        p1 = path_pts[idx]
        p2 = path_pts[idx+1]
        vec = p2 - p1
        if vec.length < 1e-4:
            continue
        rot_q = vec.normalized().to_track_quat('Z', 'Y')
        mat_rot = rot_q.to_matrix().to_4x4()
        
        pipe_verts = []
        for a in (0, math.pi/2, math.pi, 3*math.pi/2):
            offset = mat_rot @ Vector((radius * math.cos(a), radius * math.sin(a), 0))
            pipe_verts.append(bm_piping.verts.new(p1 + offset))
            pipe_verts.append(bm_piping.verts.new(p2 + offset))
            
        for k in range(4):
            k_next = (k + 1) % 4
            v = [
                pipe_verts[k*2],
                pipe_verts[k*2 + 1],
                pipe_verts[k_next*2 + 1],
                pipe_verts[k_next*2]
            ]
            f = bm_piping.faces.new(v)
            f.material_index = 1  # Lavender binding
            f.smooth = True

# Collect outer edge paths
piping_samples = 40
bottom_edge = [get_surface_point(x0 + (s/(piping_samples-1))*W, y0, is_top=True) for s in range(piping_samples)]
left_edge   = [get_surface_point(x0, y0 + (s/(piping_samples-1))*H, is_top=True) for s in range(piping_samples)]
right_edge  = [get_surface_point(x0 + W, y0 + (s/(piping_samples-1))*H, is_top=True) for s in range(piping_samples)]

generate_piping_path(bottom_edge)
generate_piping_path(left_edge)
generate_piping_path(right_edge)

mesh_piping = bpy.data.meshes.new("PipingMesh")
bm_piping.to_mesh(mesh_piping)
bm_piping.free()

obj_piping = bpy.data.objects.new("EdgePiping", mesh_piping)
for m in materials_list:
    obj_piping.data.materials.append(m)
bpy.context.collection.objects.link(obj_piping)

# ----------------------------------------------------
# 9. Modifiers & Final Assembly Setup
# ----------------------------------------------------
# Apply subtle Subdivision Surface to Main Comforter for plush pillow appearance
subsurf = obj_comforter.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 2

# Ensure proper selection and active object setting
bpy.context.view_layer.objects.active = obj_comforter
obj_comforter.select_set(True)
obj_cuff.select_set(True)
obj_dots.select_set(True)
obj_stitches.select_set(True)
obj_piping.select_set(True)