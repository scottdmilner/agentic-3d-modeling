import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear existing scene objects and data blocks
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# Helper function to create soft matte fabric materials
def create_fabric_material(name, color_rgb, roughness=0.85):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color_rgb, 1.0)
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = roughness
    return mat

# Pastel Palette Materials
mat_peach    = create_fabric_material("Mat_PeachPink", (0.95, 0.71, 0.67))
mat_lavender = create_fabric_material("Mat_Lavender",  (0.77, 0.70, 0.85))
mat_blue     = create_fabric_material("Mat_SoftBlue",  (0.65, 0.78, 0.88))
mat_cream    = create_fabric_material("Mat_Cream",     (0.95, 0.92, 0.84))
mat_pink     = create_fabric_material("Mat_PalePink",  (0.94, 0.78, 0.82))
mat_border   = create_fabric_material("Mat_BorderBand", (0.91, 0.86, 0.79))
mat_bottom   = create_fabric_material("Mat_Underside",  (0.93, 0.89, 0.83))
mat_dot      = create_fabric_material("Mat_DotWhite",   (0.98, 0.96, 0.92), roughness=0.6)
mat_stitch   = create_fabric_material("Mat_StitchThread", (0.88, 0.84, 0.78), roughness=0.5)

material_list = [
    mat_peach,     # 0
    mat_lavender,  # 1
    mat_blue,      # 2
    mat_cream,     # 3
    mat_pink,      # 4
    mat_border,    # 5
    mat_bottom,    # 6
    mat_dot,       # 7
    mat_stitch     # 8
]

# Patchwork dimensions & layout (6 columns x 8 rows)
W = 1.7
L = 2.1
Nx = 6
Ny = 8

patchwork_map = [
    [0, 1, 0, 2, 0, 3],  # Row 0 (Foot end)
    [2, 0, 4, 0, 1, 0],  # Row 1
    [0, 3, 0, 1, 0, 4],  # Row 2
    [1, 0, 2, 0, 3, 0],  # Row 3
    [0, 4, 0, 3, 0, 1],  # Row 4
    [3, 0, 1, 0, 2, 0],  # Row 5
    [0, 2, 0, 4, 0, 0],  # Row 6
    [5, 5, 5, 5, 5, 5],  # Row 7 (Folded head border strip)
]

# Evaluation function for 3D padded comforter surface
def get_comforter_pos(u, v, layer='top'):
    x_flat = (u - 0.5) * W
    y_flat = (v - 0.5) * L

    # Tile indices
    i = max(0, min(Nx - 1, int(u * Nx)))
    j = max(0, min(Ny - 1, int(v * Ny)))
    u_t = u * Nx - i
    v_t = v * Ny - j

    # Quilted pillowy puff per tile
    puff = math.sin(u_t * math.pi) * math.sin(v_t * math.pi)

    # Indent seam grooves near edges of tiles
    edge_d = min(u_t, 1.0 - u_t, v_t, 1.0 - v_t)
    groove = 0.0
    if edge_d < 0.15:
        groove = ((0.15 - edge_d) / 0.15) ** 2

    puff_h = 0.018 * (puff ** 0.85) - 0.012 * groove

    # Micro fabric wrinkles
    wrinkle = (0.004 * math.sin(7 * x_flat + 5 * y_flat) +
               0.003 * math.cos(12 * x_flat - 8 * y_flat) +
               0.002 * math.sin(18 * x_flat + 15 * y_flat))

    sag = -0.012 * (1.0 - (2.0 * x_flat / W)**2) * (1.0 - (2.0 * y_flat / L)**2) if layer == 'bottom' else 0.0

    thick = 0.040
    if layer == 'top':
        offset_z = thick * 0.5 + puff_h + wrinkle
    else:
        offset_z = -thick * 0.5 - puff_h * 0.3 + wrinkle + sag

    # Folded border turn at top short end (v > 0.81)
    v_fold_start = 0.81
    if v > v_fold_start:
        t = (v - v_fold_start) / (1.0 - v_fold_start)
        angle = t * math.pi * 1.06
        R = 0.062

        y_hinge = (v_fold_start - 0.5) * L

        ny = math.sin(angle)
        nz = -math.cos(angle)

        cx = x_flat * (1.0 + 0.02 * math.sin(angle))
        cy = y_hinge + R * math.sin(angle)
        cz = R * (1.0 - math.cos(angle))

        px = cx
        py = cy + offset_z * ny
        pz = cz + offset_z * nz
        return Vector((px, py, pz))
    else:
        px = x_flat
        py = y_flat
        pz = offset_z
        return Vector((px, py, pz))

def get_comforter_normal(u, v, layer='top', eps=0.001):
    p = get_comforter_pos(u, v, layer)
    p_u = get_comforter_pos(min(1.0, u + eps), v, layer)
    p_v = get_comforter_pos(u, min(1.0, v + eps), layer)
    du = p_u - p
    dv = p_v - p
    norm = du.cross(dv)
    if norm.length > 1e-6:
        norm.normalize()
    else:
        norm = Vector((0, 0, 1))
    return p, norm

# Build Base Mesh
bm = bmesh.new()

sub_x = 8
sub_y = 8
NX = Nx * sub_x
NY = Ny * sub_y

top_grid = []
for gx in range(NX + 1):
    row = []
    u = gx / NX
    for gy in range(NY + 1):
        v = gy / NY
        pos = get_comforter_pos(u, v, layer='top')
        row.append(bm.verts.new(pos))
    top_grid.append(row)

bot_grid = []
for gx in range(NX + 1):
    row = []
    u = gx / NX
    for gy in range(NY + 1):
        v = gy / NY
        pos = get_comforter_pos(u, v, layer='bottom')
        row.append(bm.verts.new(pos))
    bot_grid.append(row)

# Create Top Faces with Patchwork Materials
for gx in range(NX):
    for gy in range(NY):
        v0 = top_grid[gx][gy]
        v1 = top_grid[gx + 1][gy]
        v2 = top_grid[gx + 1][gy + 1]
        v3 = top_grid[gx][gy + 1]
        face = bm.faces.new((v0, v1, v2, v3))

        u_c = (gx + 0.5) / NX
        v_c = (gy + 0.5) / NY
        i = max(0, min(Nx - 1, int(u_c * Nx)))
        j = max(0, min(Ny - 1, int(v_c * Ny)))

        face.material_index = patchwork_map[j][i]
        face.smooth = True

# Create Bottom Faces
for gx in range(NX):
    for gy in range(NY):
        v0 = bot_grid[gx][gy]
        v1 = bot_grid[gx][gy + 1]
        v2 = bot_grid[gx + 1][gy + 1]
        v3 = bot_grid[gx + 1][gy]
        face = bm.faces.new((v0, v1, v2, v3))
        face.material_index = 6
        face.smooth = True

# Create Side Border Rim
for gx in range(NX):
    bm.faces.new((top_grid[gx][0], bot_grid[gx][0], bot_grid[gx + 1][0], top_grid[gx + 1][0])).material_index = 5
    bm.faces.new((top_grid[gx][NY], top_grid[gx + 1][NY], bot_grid[gx + 1][NY], bot_grid[gx][NY])).material_index = 5

for gy in range(NY):
    bm.faces.new((top_grid[0][gy], top_grid[0][gy + 1], bot_grid[0][gy + 1], bot_grid[0][gy])).material_index = 5
    bm.faces.new((top_grid[NX][gy], bot_grid[NX][gy], bot_grid[NX][gy + 1], top_grid[NX][gy + 1])).material_index = 5

for f in bm.faces:
    f.smooth = True

# Add Raised Polka-Dots and Seam Stitching Details
def add_polka_dot(bm_target, center, normal, radius, height, mat_idx=7):
    z_axis = Vector((0, 0, 1))
    rot_quat = z_axis.rotation_difference(normal)
    rot_mat = rot_quat.to_matrix().to_4x4()

    segments = 8
    ring_verts = []
    for s in range(segments):
        a = (2.0 * math.pi * s) / segments
        p_loc = Vector((radius * math.cos(a), radius * math.sin(a), 0.0))
        ring_verts.append(bm_target.verts.new(center + (rot_mat @ p_loc)))

    v_apex = bm_target.verts.new(center + (rot_mat @ Vector((0.0, 0.0, height))))

    for s in range(segments):
        v0 = ring_verts[s]
        v1 = ring_verts[(s + 1) % segments]
        f = bm_target.faces.new((v0, v1, v_apex))
        f.material_index = mat_idx
        f.smooth = True

def add_stitch_dash(bm_target, center, direction, normal, length=0.007, width=0.0016, height=0.0012, mat_idx=8):
    z_ax = normal.normalized()
    x_ax = direction.normalized()
    y_ax = z_ax.cross(x_ax)
    if y_ax.length > 1e-5:
        y_ax.normalize()
    else:
        y_ax = Vector((0, 1, 0))

    rot_mat = Matrix((
        (x_ax.x, y_ax.x, z_ax.x, 0),
        (x_ax.y, y_ax.y, z_ax.y, 0),
        (x_ax.z, y_ax.z, z_ax.z, 0),
        (0,        0,        0,        1)
    ))

    hx, hy, hz = length * 0.5, width * 0.5, height
    corners = [
        Vector((-hx, -hy, hz)),
        Vector(( hx, -hy, hz)),
        Vector(( hx,  hy, hz)),
        Vector((-hx,  hy, hz))
    ]
    verts = [bm_target.verts.new(center + (rot_mat @ c)) for c in corners]
    f = bm_target.faces.new(verts)
    f.material_index = mat_idx
    f.smooth = True

# Add Dots to Lavender (type 1) and Soft Blue (type 2) Patches
for i in range(Nx):
    for j in range(Ny - 1): # Exclude folded head strip
        p_type = patchwork_map[j][i]
        
        # Lavender tiles: 3x3 polka dot grid
        if p_type == 1:
            offsets = [0.25, 0.50, 0.75]
            for du in offsets:
                for dv in offsets:
                    u_g = (i + du) / Nx
                    v_g = (j + dv) / Ny
                    pos, norm = get_comforter_normal(u_g, v_g, layer='top')
                    add_polka_dot(bm, pos + norm * 0.001, norm, radius=0.014, height=0.0022, mat_idx=7)
                    
        # Soft Blue tiles: 4x4 micro dot grid
        elif p_type == 2:
            offsets = [0.2, 0.4, 0.6, 0.8]
            for du in offsets:
                for dv in offsets:
                    u_g = (i + du) / Nx
                    v_g = (j + dv) / Ny
                    pos, norm = get_comforter_normal(u_g, v_g, layer='top')
                    add_polka_dot(bm, pos + norm * 0.001, norm, radius=0.009, height=0.0018, mat_idx=7)

# Add Horizontal Quilt Seam Stitching
for j in range(1, Ny):
    v_seam = j / float(Ny)
    u_curr = 0.02
    while u_curr < 0.98:
        pos0, norm0 = get_comforter_normal(u_curr, v_seam, layer='top')
        pos1, _     = get_comforter_normal(u_curr + 0.008, v_seam, layer='top')
        center = (pos0 + pos1) * 0.5 + norm0 * 0.001
        direction = (pos1 - pos0).normalized()
        add_stitch_dash(bm, center, direction, norm0, length=0.006, width=0.0015, height=0.001, mat_idx=8)
        u_curr += 0.016

# Add Vertical Quilt Seam Stitching
for i in range(1, Nx):
    u_seam = i / float(Nx)
    v_curr = 0.02
    while v_curr < 0.98:
        pos0, norm0 = get_comforter_normal(u_seam, v_curr, layer='top')
        pos1, _     = get_comforter_normal(u_seam, v_curr + 0.006, layer='top')
        center = (pos0 + pos1) * 0.5 + norm0 * 0.001
        direction = (pos1 - pos0).normalized()
        add_stitch_dash(bm, center, direction, norm0, length=0.006, width=0.0015, height=0.001, mat_idx=8)
        v_curr += 0.014

# Finalize Mesh and Create Object
mesh_comforter = bpy.data.meshes.new("Mesh_Comforter")
bm.to_mesh(mesh_comforter)
bm.free()

obj_comforter = bpy.data.objects.new("Comforter", mesh_comforter)
bpy.context.collection.objects.link(obj_comforter)

for mat in material_list:
    obj_comforter.data.materials.append(mat)

# Add Subdivision Surface for Soft Fabric Pillowing
subsurf = obj_comforter.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2