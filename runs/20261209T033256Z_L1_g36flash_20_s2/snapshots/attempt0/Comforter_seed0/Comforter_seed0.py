import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear existing scene objects
bpy.ops.wm.read_factory_settings(load_factory_preferences=False)

for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# Helper function to create soft matte fabric materials
def create_fabric_material(name, color_rgb, roughness=0.82):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color_rgb, 1.0)
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = roughness
    return mat

# Materials palette (Pastels: Peach-pink, Lavender, Soft Blue, Cream, Pale Pink, Underside/Border, Details)
mat_peach    = create_fabric_material("Mat_PeachPink", (0.96, 0.72, 0.68))
mat_lavender = create_fabric_material("Mat_Lavender",  (0.78, 0.72, 0.86))
mat_blue     = create_fabric_material("Mat_SoftBlue",  (0.66, 0.79, 0.88))
mat_cream    = create_fabric_material("Mat_Cream",     (0.95, 0.91, 0.83))
mat_pink     = create_fabric_material("Mat_PalePink",  (0.95, 0.79, 0.82))
mat_border   = create_fabric_material("Mat_BorderBand", (0.92, 0.87, 0.80))
mat_bottom   = create_fabric_material("Mat_Underside",  (0.94, 0.90, 0.85))
mat_dot      = create_fabric_material("Mat_DotWhite",   (0.98, 0.96, 0.93), roughness=0.6)
mat_thread   = create_fabric_material("Mat_StitchThread", (0.90, 0.87, 0.82), roughness=0.5)

material_list = [
    mat_peach,     # 0
    mat_lavender,  # 1
    mat_blue,      # 2
    mat_cream,     # 3
    mat_pink,      # 4
    mat_border,    # 5
    mat_bottom,    # 6
    mat_dot,       # 7
    mat_thread     # 8
]

# Patchwork grid configuration
W = 1.8  # Width (X axis)
L = 2.2  # Length (Y axis)
Nx = 6   # Columns
Ny = 8   # Rows

# Patchwork color map (0: Peach-pink, 1: Lavender, 2: Soft Blue, 3: Cream, 4: Pale Pink)
patchwork_map = [
    [0, 1, 0, 2, 0, 3],  # row 0 (foot end)
    [2, 0, 4, 0, 1, 0],  # row 1
    [0, 3, 0, 1, 0, 4],  # row 2
    [1, 0, 2, 0, 3, 0],  # row 3
    [0, 4, 0, 3, 0, 1],  # row 4
    [3, 0, 1, 0, 2, 0],  # row 5
    [0, 2, 0, 4, 0, 0],  # row 6
    [1, 0, 3, 0, 1, 2],  # row 7 (head end - folded back)
]

# Surface evaluation function with quilting puff, seams, organic draping, and folded top edge
def evaluate_comforter_surface(u, v, is_bottom=False):
    x = (u - 0.5) * W
    y = (v - 0.5) * L

    # Patch tile indices
    i = max(0, min(Nx - 1, int(u * Nx)))
    j = max(0, min(Ny - 1, int(v * Ny)))

    u_tile = (u * Nx) - i
    v_tile = (v * Ny) - j

    # Quilt tile puffiness (convex dome shape per tile)
    puff = math.sin(math.pi * u_tile) * math.sin(math.pi * v_tile)
    
    thickness = 0.045
    if is_bottom:
        z_offset = -thickness * 0.5 - puff * 0.012
    else:
        z_offset = thickness * 0.5 + puff * 0.032

    # Seam indents near tile edges
    d_edge = min(u_tile, 1.0 - u_tile, v_tile, 1.0 - v_tile)
    if d_edge < 0.14:
        indent = ((0.14 - d_edge) / 0.14) ** 2
        if not is_bottom:
            z_offset -= 0.016 * indent
        else:
            z_offset += 0.008 * indent

    # Soft organic fabric wrinkles & table contact sag
    wrinkle = 0.007 * math.sin(3.5 * x + 2.2 * y) + 0.005 * math.cos(6.0 * x - 4.5 * y)
    sag = -0.012 * (1.0 - (2.0 * x / W)**2) * (1.0 - (2.0 * y / L)**2) if is_bottom else 0.0

    z_local = z_offset + wrinkle + sag

    # Fold transformation along top short end (v > 0.83)
    v_fold_start = 0.83
    y_fold_start = (v_fold_start - 0.5) * L

    if y > y_fold_start:
        frac = (y - y_fold_start) / (0.5 * L - y_fold_start)
        angle = frac * math.pi * 1.05  # Smooth ~180-degree turn
        R = 0.065 + z_local * 0.4      # Fold roll radius

        y_out = y_fold_start + R * math.sin(angle)
        z_out = R * (1.0 - math.cos(angle))
        x_out = x * (1.0 + 0.015 * math.sin(angle))  # Gentle side flare at fold

        # Approximated surface normal after roll
        n_z = math.cos(angle) if not is_bottom else -math.cos(angle)
        n_y = math.sin(angle) if not is_bottom else -math.sin(angle)
        normal = Vector((0.0, n_y, n_z)).normalized()

        return Vector((x_out, y_out, z_out)), normal, (i, j)
    else:
        normal = Vector((0.0, 0.0, -1.0 if is_bottom else 1.0))
        return Vector((x, y, z_local)), normal, (i, j)

# Construct Comforter Base Geometry
bm = bmesh.new()

sub_x = 10
sub_y = 10
NX = Nx * sub_x
NY = Ny * sub_y

top_grid = []
for gx in range(NX + 1):
    row = []
    u = gx / NX
    for gy in range(NY + 1):
        v = gy / NY
        pos, norm, _ = evaluate_comforter_surface(u, v, is_bottom=False)
        v_mesh = bm.verts.new(pos)
        v_mesh.normal = norm
        row.append(v_mesh)
    top_grid.append(row)

bot_grid = []
for gx in range(NX + 1):
    row = []
    u = gx / NX
    for gy in range(NY + 1):
        v = gy / NY
        pos, norm, _ = evaluate_comforter_surface(u, v, is_bottom=True)
        v_mesh = bm.verts.new(pos)
        v_mesh.normal = norm
        row.append(v_mesh)
    bot_grid.append(row)

bm.verts.ensure_lookup_table()

# Build Top Quilted Faces & Assign Patchwork Materials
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

        # Folded edge hem strip along very end of folded section
        if j == 7 and gy >= NY - 3:
            face.material_index = 5  # Border band material
        else:
            face.material_index = patchwork_map[j][i]
        face.smooth = True

# Build Bottom Faces
for gx in range(NX):
    for gy in range(NY):
        v0 = bot_grid[gx][gy]
        v1 = bot_grid[gx][gy + 1]
        v2 = bot_grid[gx + 1][gy + 1]
        v3 = bot_grid[gx + 1][gy]
        face = bm.faces.new((v0, v1, v2, v3))
        face.material_index = 6  # Underside fabric material
        face.smooth = True

# Build Side Border Walls
for gx in range(NX):
    bm.faces.new((top_grid[gx][0], bot_grid[gx][0], bot_grid[gx + 1][0], top_grid[gx + 1][0])).material_index = 5
    bm.faces.new((top_grid[gx][NY], top_grid[gx + 1][NY], bot_grid[gx + 1][NY], bot_grid[gx][NY])).material_index = 5

for gy in range(NY):
    bm.faces.new((top_grid[0][gy], top_grid[0][gy + 1], bot_grid[0][gy + 1], bot_grid[0][gy])).material_index = 5
    bm.faces.new((top_grid[NX][gy], bot_grid[NX][gy], bot_grid[NX][gy + 1], top_grid[NX][gy + 1])).material_index = 5

for f in bm.faces:
    f.smooth = True

# Finalize Comforter Body Mesh
mesh_body = bpy.data.meshes.new("Mesh_ComforterBody")
bm.to_mesh(mesh_body)
bm.free()

obj_comforter = bpy.data.objects.new("Comforter", mesh_body)
bpy.context.collection.objects.link(obj_comforter)

for m in material_list:
    obj_comforter.data.materials.append(m)

# Add Subdivision Surface Modifier for plush softness
subsurf = obj_comforter.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2


# Generate 3D Polka-Dots and Stitching Details
bm_details = bmesh.new()

def add_polka_dot(bm_target, center, normal, radius, height, mat_idx):
    z_axis = Vector((0, 0, 1))
    rot_quat = z_axis.rotation_difference(normal)
    rot_mat = rot_quat.to_matrix().to_4x4()

    segments = 8
    ring_verts = []
    for s in range(segments):
        a = (2.0 * math.pi * s) / segments
        p_loc = Vector((radius * math.cos(a), radius * math.sin(a), 0.0))
        p_w = center + (rot_mat @ p_loc)
        ring_verts.append(bm_target.verts.new(p_w))

    apex_w = center + (rot_mat @ Vector((0.0, 0.0, height)))
    v_apex = bm_target.verts.new(apex_w)

    for s in range(segments):
        v0 = ring_verts[s]
        v1 = ring_verts[(s + 1) % segments]
        f = bm_target.faces.new((v0, v1, v_apex))
        f.material_index = mat_idx
        f.smooth = True

def add_stitch_dash(bm_target, center, direction, normal, length=0.007, width=0.0016, height=0.0012, mat_idx=8):
    z_ax = normal.normalized()
    x_ax = direction.normalized()
    y_ax = z_ax.cross(x_ax).normalized()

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
    verts = [bm_target.verts.new(center + rot_mat @ c) for c in corners]
    f = bm_target.faces.new(verts)
    f.material_index = mat_idx
    f.smooth = True

# Add Polka Dots on Lavender and Blue Patches
for i in range(Nx):
    for j in range(Ny):
        p_type = patchwork_map[j][i]
        
        # Lavender tiles: 3x3 polka dot grid
        if p_type == 1:
            u_offsets = [0.25, 0.50, 0.75]
            v_offsets = [0.25, 0.50, 0.75]
            for du in u_offsets:
                for dv in v_offsets:
                    u_g = (i + du) / Nx
                    v_g = (j + dv) / Ny
                    pos, norm, _ = evaluate_comforter_surface(u_g, v_g, is_bottom=False)
                    add_polka_dot(bm_details, pos + norm * 0.001, norm, radius=0.013, height=0.0025, mat_idx=7)
                    
        # Soft Blue tiles: 4x4 micro-dots
        elif p_type == 2:
            u_offsets = [0.2, 0.4, 0.6, 0.8]
            v_offsets = [0.2, 0.4, 0.6, 0.8]
            for du in u_offsets:
                for dv in v_offsets:
                    u_g = (i + du) / Nx
                    v_g = (j + dv) / Ny
                    pos, norm, _ = evaluate_comforter_surface(u_g, v_g, is_bottom=False)
                    add_polka_dot(bm_details, pos + norm * 0.001, norm, radius=0.008, height=0.002, mat_idx=7)

# Add Stitching Lines along Quilt Tile Seams
# Horizontal seam lines
for j in range(1, Ny):
    v_seam = j / float(Ny)
    u_curr = 0.02
    while u_curr < 0.98:
        pos0, norm0, _ = evaluate_comforter_surface(u_curr, v_seam, is_bottom=False)
        pos1, norm1, _ = evaluate_comforter_surface(u_curr + 0.008, v_seam, is_bottom=False)
        center = (pos0 + pos1) * 0.5 + norm0 * 0.001
        direction = (pos1 - pos0).normalized()
        add_stitch_dash(bm_details, center, direction, norm0, length=0.007, width=0.0015, height=0.001, mat_idx=8)
        u_curr += 0.016

# Vertical seam lines
for i in range(1, Nx):
    u_seam = i / float(Nx)
    v_curr = 0.02
    while v_curr < 0.98:
        pos0, norm0, _ = evaluate_comforter_surface(u_seam, v_curr, is_bottom=False)
        pos1, norm1, _ = evaluate_comforter_surface(u_seam, v_curr + 0.006, is_bottom=False)
        center = (pos0 + pos1) * 0.5 + norm0 * 0.001
        direction = (pos1 - pos0).normalized()
        add_stitch_dash(bm_details, center, direction, norm0, length=0.007, width=0.0015, height=0.001, mat_idx=8)
        v_curr += 0.014

# Border Flange Stitch Line along the Folded Short End
v_fold_border = (Ny - 0.3) / float(Ny)
u_curr = 0.02
while u_curr < 0.98:
    pos0, norm0, _ = evaluate_comforter_surface(u_curr, v_fold_border, is_bottom=False)
    pos1, norm1, _ = evaluate_comforter_surface(u_curr + 0.008, v_fold_border, is_bottom=False)
    center = (pos0 + pos1) * 0.5 + norm0 * 0.0012
    direction = (pos1 - pos0).normalized()
    add_stitch_dash(bm_details, center, direction, norm0, length=0.008, width=0.0018, height=0.0012, mat_idx=8)
    u_curr += 0.015

# Finalize Details Mesh
mesh_details = bpy.data.meshes.new("Mesh_ComforterDetails")
bm_details.to_mesh(mesh_details)
bm_details.free()

obj_details = bpy.data.objects.new("Comforter_Details", mesh_details)
bpy.context.collection.objects.link(obj_details)

for m in material_list:
    obj_details.data.materials.append(m)

# Parent Details to Main Object
obj_details.parent = obj_comforter


# Camera and Lighting Setup (Viewed from a slight top-down angle)
cam_data = bpy.data.cameras.new("Camera")
cam_data.lens = 45
cam_obj = bpy.data.objects.new("Camera", cam_data)
bpy.context.collection.objects.link(cam_obj)

# Position camera for a classic 3/4 top-down bedding display
cam_obj.location = Vector((0.0, -2.4, 2.3))
cam_obj.rotation_euler = (math.radians(48), 0.0, 0.0)

# Soft studio lighting for cozy fabric display
light_main_data = bpy.data.lights.new(name="Light_SunMain", type='SUN')
light_main_data.energy = 3.2
light_main_data.angle = math.radians(15.0)
light_main = bpy.data.objects.new("Light_SunMain", light_main_data)
light_main.rotation_euler = (math.radians(35), math.radians(-20), math.radians(40))
bpy.context.collection.objects.link(light_main)

light_fill_data = bpy.data.lights.new(name="Light_SunFill", type='SUN')
light_fill_data.energy = 1.5
light_fill = bpy.data.objects.new("Light_SunFill", light_fill_data)
light_fill.rotation_euler = (math.radians(55), math.radians(30), math.radians(-60))
bpy.context.collection.objects.link(light_fill)

# Set active camera
bpy.context.scene.camera = cam_obj