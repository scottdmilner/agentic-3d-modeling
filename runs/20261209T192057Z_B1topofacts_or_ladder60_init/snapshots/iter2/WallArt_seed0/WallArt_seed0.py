import bpy
import bmesh
import math
import random

# ==========================================
# 1. SCENE CLEANUP
# ==========================================
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

# ==========================================
# 2. MATERIAL CREATION (Procedural Shaders)
# ==========================================
def create_wood_material(name):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    
    tex_coord = nodes.new('ShaderNodeTexCoord')
    mapping = nodes.new('ShaderNodeMapping')
    mapping.inputs[3].default_value = (1.0, 10.0, 1.0)
    
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 16.0
    noise.inputs['Detail'].default_value = 4.0
    
    color_ramp = nodes.new('ShaderNodeValToRGB')
    color_ramp.color_ramp.elements[0].position = 0.25
    color_ramp.color_ramp.elements[0].color = (0.82, 0.70, 0.53, 1.0)  # Light tan wood base
    color_ramp.color_ramp.elements[1].position = 0.75
    color_ramp.color_ramp.elements[1].color = (0.64, 0.50, 0.35, 1.0)  # Wood grain detail
    
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Roughness'].default_value = 0.35
    
    output = nodes.new('ShaderNodeOutputMaterial')
    
    links = mat.node_tree.links
    links.new(tex_coord.outputs['Object'], mapping.inputs[0])
    links.new(mapping.outputs[0], noise.inputs[0])
    links.new(noise.outputs[0], color_ramp.inputs[0])
    links.new(color_ramp.outputs[0], bsdf.inputs['Base Color'])
    links.new(bsdf.outputs[0], output.inputs[0])
    
    return mat

def create_canvas_material(name, color_rgba):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    
    tex_coord = nodes.new('ShaderNodeTexCoord')
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 220.0  # Fine weave texture
    
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.035
    
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = color_rgba
    bsdf.inputs['Roughness'].default_value = 0.60
    
    output = nodes.new('ShaderNodeOutputMaterial')
    
    links = mat.node_tree.links
    links.new(tex_coord.outputs['Object'], noise.inputs[0])
    links.new(noise.outputs[0], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    links.new(bsdf.outputs[0], output.inputs[0])
    
    return mat

def create_simple_material(name, color_rgba, roughness=0.4, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = color_rgba
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Metallic'].default_value = metallic
    
    output = nodes.new('ShaderNodeOutputMaterial')
    mat.node_tree.links.new(bsdf.outputs[0], output.inputs[0])
    
    return mat

# Materials setup
mat_wood = create_wood_material("Mat_LightTan_Wood")
mat_canvas_bg = create_canvas_material("Mat_PaleBlueTeal_BG", (0.36, 0.60, 0.64, 1.0))
mat_orange_block = create_canvas_material("Mat_OrangeTan_Block", (0.86, 0.45, 0.19, 1.0))

mat_olive_med  = create_canvas_material("Mat_Olive_Medium", (0.31, 0.41, 0.18, 1.0))
mat_olive_dark = create_canvas_material("Mat_Olive_Dark",   (0.15, 0.26, 0.13, 1.0))
mat_sage       = create_canvas_material("Mat_Olive_Sage",   (0.44, 0.53, 0.27, 1.0))
mat_moss       = create_canvas_material("Mat_Olive_Moss",   (0.23, 0.35, 0.19, 1.0))

mat_metal = create_simple_material("Mat_Hardware_Metal", (0.22, 0.20, 0.18, 1.0), roughness=0.3, metallic=0.85)

# ==========================================
# HELPER: ALL-QUAD SUBDIVIDED BOX BUILDER
# ==========================================
def create_quad_box(name, center, dx, dy, dz, nx=4, ny=2, nz=4, material=None):
    """Creates a solid box with continuous quad loops on all sides (0 bad loop terminations)."""
    verts = []
    for ix in range(nx + 1):
        x = center[0] - dx + (2.0 * dx * ix / nx)
        for iy in range(ny + 1):
            y = center[1] - dy + (2.0 * dy * iy / ny)
            for iz in range(nz + 1):
                z = center[2] - dz + (2.0 * dz * iz / nz)
                verts.append((x, y, z))

    def vidx(ix, iy, iz):
        return ix * (ny + 1) * (nz + 1) + iy * (nz + 1) + iz

    faces = []

    # Front (+Y, iy = ny)
    for ix in range(nx):
        for iz in range(nz):
            v0 = vidx(ix, ny, iz)
            v1 = vidx(ix, ny, iz + 1)
            v2 = vidx(ix + 1, ny, iz + 1)
            v3 = vidx(ix + 1, ny, iz)
            faces.append([v0, v1, v2, v3])

    # Back (-Y, iy = 0)
    for ix in range(nx):
        for iz in range(nz):
            v0 = vidx(ix, 0, iz)
            v1 = vidx(ix + 1, 0, iz)
            v2 = vidx(ix + 1, 0, iz + 1)
            v3 = vidx(ix, 0, iz + 1)
            faces.append([v0, v1, v2, v3])

    # Right (+X, ix = nx)
    for iy in range(ny):
        for iz in range(nz):
            v0 = vidx(nx, iy, iz)
            v1 = vidx(nx, iy + 1, iz)
            v2 = vidx(nx, iy + 1, iz + 1)
            v3 = vidx(nx, iy, iz + 1)
            faces.append([v0, v1, v2, v3])

    # Left (-X, ix = 0)
    for iy in range(ny):
        for iz in range(nz):
            v0 = vidx(0, iy, iz)
            v1 = vidx(0, iy, iz + 1)
            v2 = vidx(0, iy + 1, iz + 1)
            v3 = vidx(0, iy + 1, iz)
            faces.append([v0, v1, v2, v3])

    # Top (+Z, iz = nz)
    for ix in range(nx):
        for iy in range(ny):
            v0 = vidx(ix, iy, nz)
            v1 = vidx(ix + 1, iy, nz)
            v2 = vidx(ix + 1, iy + 1, nz)
            v3 = vidx(ix, iy + 1, nz)
            faces.append([v0, v1, v2, v3])

    # Bottom (-Z, iz = 0)
    for ix in range(nx):
        for iy in range(ny):
            v0 = vidx(ix, iy, 0)
            v1 = vidx(ix, iy + 1, 0)
            v2 = vidx(ix + 1, iy + 1, 0)
            v3 = vidx(ix + 1, iy, 0)
            faces.append([v0, v1, v2, v3])

    mesh = bpy.data.meshes.new(name + "_mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if material:
        obj.data.materials.append(material)

    return obj

# ==========================================
# 3. GEOMETRY: CONTINUOUS QUAD-RING MITERED WOOD FRAME
# ==========================================
profile_2d = [
    (0.000, 0.000),  # Outer back
    (0.000, 0.025),  # Outer front
    (0.022, 0.025),  # Inner front edge
    (0.022, 0.013),  # Inner rebate step drop
    (0.030, 0.013),  # Inner rebate corner
    (0.030, 0.000),  # Inner back
]

W = 0.35  # Half width (70 cm frame)
H = 0.50  # Half height (100 cm frame)

corner_signs = [(1, 1), (-1, 1), (-1, -1), (1, -1)]
P = len(profile_2d)
verts_frame = []

for sx, sz in corner_signs:
    for dx, y in profile_2d:
        x = sx * (W - dx)
        z = sz * (H - dx)
        verts_frame.append((x, y, z))

faces_frame = []
for c in range(4):
    c_next = (c + 1) % 4
    for p in range(P):
        p_next = (p + 1) % P
        v0 = c * P + p
        v1 = c * P + p_next
        v2 = c_next * P + p_next
        v3 = c_next * P + p
        faces_frame.append([v0, v3, v2, v1])

mesh_frame = bpy.data.meshes.new("Thin_Wood_Frame_mesh")
mesh_frame.from_pydata(verts_frame, [], faces_frame)
mesh_frame.update()

bm = bmesh.new()
bm.from_mesh(mesh_frame)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(mesh_frame)
bm.free()

frame_obj = bpy.data.objects.new("Thin_Wood_Frame", mesh_frame)
bpy.context.collection.objects.link(frame_obj)
frame_obj.data.materials.append(mat_wood)

bev_frame = frame_obj.modifiers.new(name="Bevel", type='BEVEL')
bev_frame.width = 0.001
bev_frame.segments = 2

# ==========================================
# 4. GEOMETRY: CANVAS PANEL (Subdivided Quad Box)
# ==========================================
canvas_obj = create_quad_box(
    "Canvas_Panel",
    center=(0, 0.0125, 0),
    dx=0.319, dy=0.0075, dz=0.469,
    nx=12, ny=2, nz=16,
    material=mat_canvas_bg
)

bev_canvas = canvas_obj.modifiers.new(name="Bevel", type='BEVEL')
bev_canvas.width = 0.002
bev_canvas.segments = 2

# ==========================================
# 5. ART COMPOSITION: ORANGE-TAN BLOCK (Subdivided Quad Box)
# ==========================================
orange_block = create_quad_box(
    "Art_Orange_Tan_Block",
    center=(0.08, 0.0205, -0.10),
    dx=0.11, dy=0.0006, dz=0.16,
    nx=8, ny=2, nz=10,
    material=mat_orange_block
)

bev_block = orange_block.modifiers.new(name="Bevel", type='BEVEL')
bev_block.width = 0.001
bev_block.segments = 2

# ==========================================
# 6. ART COMPOSITION: QUAD-GRID ORGANIC PATCHES
# ==========================================
def create_organic_patch(name, center_x, center_z, rad_x, rad_z, y_pos, material, seed=0, irregularity=0.3, grid_res=10):
    rng = random.Random(seed)
    harmonics = [
        (2, rng.uniform(0.12, irregularity), rng.uniform(0, 2 * math.pi)),
        (3, rng.uniform(0.08, irregularity * 0.8), rng.uniform(0, 2 * math.pi)),
        (4, rng.uniform(0.04, irregularity * 0.5), rng.uniform(0, 2 * math.pi)),
    ]
    
    thick = 0.0012  # Impasto layer thickness
    N = grid_res
    num_verts_layer = (N + 1) * (N + 1)
    
    verts = []
    
    # Front layer (Y = y_pos + thick) and Back layer (Y = y_pos)
    for layer, y in enumerate([y_pos + thick, y_pos]):
        for i in range(N + 1):
            u = (i / N) * 2.0 - 1.0
            for j in range(N + 1):
                v = (j / N) * 2.0 - 1.0
                
                # Smooth square-to-disk projection
                u2 = u * u
                v2 = v * v
                x_disk = u * math.sqrt(max(0.0, 1.0 - v2 / 2.0))
                z_disk = v * math.sqrt(max(0.0, 1.0 - u2 / 2.0))
                
                theta = math.atan2(z_disk, x_disk)
                r_mod = 1.0
                for freq, amp, phase in harmonics:
                    r_mod += amp * math.sin(freq * theta + phase)
                
                x = center_x + x_disk * rad_x * r_mod
                z = center_z + z_disk * rad_z * r_mod
                
                verts.append((x, y, z))
                
    faces = []
    
    def grid_idx(i, j, layer):
        return layer * num_verts_layer + i * (N + 1) + j
        
    # Front quad grid faces
    for i in range(N):
        for j in range(N):
            v0 = grid_idx(i, j, 0)
            v1 = grid_idx(i + 1, j, 0)
            v2 = grid_idx(i + 1, j + 1, 0)
            v3 = grid_idx(i, j + 1, 0)
            faces.append([v0, v3, v2, v1])
            
    # Back quad grid faces
    for i in range(N):
        for j in range(N):
            v0 = grid_idx(i, j, 1)
            v1 = grid_idx(i + 1, j, 1)
            v2 = grid_idx(i + 1, j + 1, 1)
            v3 = grid_idx(i, j + 1, 1)
            faces.append([v0, v1, v2, v3])
            
    # Perimeter side quads
    boundary_indices = []
    for i in range(N):
        boundary_indices.append((i, 0))
    for j in range(N):
        boundary_indices.append((N, j))
    for i in range(N, 0, -1):
        boundary_indices.append((i, N))
    for j in range(N, 0, -1):
        boundary_indices.append((0, j))
        
    num_bnd = len(boundary_indices)
    for k in range(num_bnd):
        i_curr, j_curr = boundary_indices[k]
        i_next, j_next = boundary_indices[(k + 1) % num_bnd]
        
        f_curr = grid_idx(i_curr, j_curr, 0)
        f_next = grid_idx(i_next, j_next, 0)
        b_curr = grid_idx(i_curr, j_curr, 1)
        b_next = grid_idx(i_next, j_next, 1)
        
        faces.append([f_curr, f_next, b_next, b_curr])
        
    mesh = bpy.data.meshes.new(name + "_mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(material)
    return obj

patches_config = [
    ("Patch_Olive_TopLeft",    -0.14,  0.22, 0.15, 0.18, 0.0202, mat_olive_med,  101, 0.32),
    ("Patch_DarkOlive_MidLeft", -0.18, -0.04, 0.13, 0.21, 0.0203, mat_olive_dark, 202, 0.28),
    ("Patch_Sage_TopRight",     0.10,  0.26, 0.14, 0.16, 0.0204, mat_sage,       303, 0.35),
    ("Patch_Olive_Bottom",     -0.04, -0.26, 0.18, 0.14, 0.0205, mat_olive_med,  404, 0.30),
    ("Patch_DarkOlive_Center",  0.01,  0.06, 0.11, 0.13, 0.0206, mat_olive_dark, 505, 0.38),
    ("Patch_Sage_BottomLeft",  -0.20, -0.30, 0.09, 0.11, 0.0207, mat_sage,       606, 0.25),
    ("Patch_Moss_TopCenter",   -0.03,  0.38, 0.12, 0.08, 0.0208, mat_moss,       707, 0.30),
]

for p in patches_config:
    create_organic_patch(p[0], p[1], p[2], p[3], p[4], p[5], p[6], p[7], p[8])

# ==========================================
# 7. REAR HARDWARE DETAILS (QUAD CYLINDERS & BRACKET)
# ==========================================
def create_quad_cylinder(name, radius, depth, location, rotation_euler, material):
    grid_coords = [-1.0, 0.0, 1.0]
    verts = []
    
    for layer, local_y in enumerate([depth / 2.0, -depth / 2.0]):
        for u in grid_coords:
            for v in grid_coords:
                if u == 0.0 and v == 0.0:
                    x, z = 0.0, 0.0
                else:
                    angle = math.atan2(v, u)
                    x = radius * math.cos(angle)
                    z = radius * math.sin(angle)
                verts.append((x, local_y, z))
                
    faces = []
    def qidx(i, j, layer):
        return layer * 9 + i * 3 + j
        
    # Top quads
    for i in range(2):
        for j in range(2):
            v0 = qidx(i, j, 0)
            v1 = qidx(i + 1, j, 0)
            v2 = qidx(i + 1, j + 1, 0)
            v3 = qidx(i, j + 1, 0)
            faces.append([v0, v3, v2, v1])
            
    # Bottom quads
    for i in range(2):
        for j in range(2):
            v0 = qidx(i, j, 1)
            v1 = qidx(i + 1, j, 1)
            v2 = qidx(i + 1, j + 1, 1)
            v3 = qidx(i, j + 1, 1)
            faces.append([v0, v1, v2, v3])
            
    # Side quads
    boundary = [(0,0), (1,0), (2,0), (2,1), (2,2), (1,2), (0,2), (0,1)]
    for k in range(8):
        i_curr, j_curr = boundary[k]
        i_next, j_next = boundary[(k + 1) % 8]
        
        f_curr = qidx(i_curr, j_curr, 0)
        f_next = qidx(i_next, j_next, 0)
        b_curr = qidx(i_curr, j_curr, 1)
        b_next = qidx(i_next, j_next, 1)
        
        faces.append([f_curr, f_next, b_next, b_curr])
        
    mesh = bpy.data.meshes.new(name + "_mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.rotation_euler = rotation_euler
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(material)
    return obj

# Sawtooth hanger bracket on upper rear frame (Clean Quad Grid Box)
create_quad_box(
    "Back_Sawtooth_Hanger",
    center=(0, -0.0008, 0.470),
    dx=0.035, dy=0.00075, dz=0.007,
    nx=6, ny=2, nz=2,
    material=mat_metal
)

# Mounting screws with clean quad topology
create_quad_cylinder("Screw_L", radius=0.0025, depth=0.002, location=(-0.026, -0.0012, 0.470), rotation_euler=(math.pi / 2, 0, 0), material=mat_metal)
create_quad_cylinder("Screw_R", radius=0.0025, depth=0.002, location=(0.026, -0.0012, 0.470), rotation_euler=(math.pi / 2, 0, 0), material=mat_metal)

# ==========================================
# 8. SCENE HIERARCHY SETUP
# ==========================================
root_obj = bpy.data.objects.new("Framed_Canvas_Artwork", None)
bpy.context.collection.objects.link(root_obj)

for obj in list(bpy.data.objects):
    if obj != root_obj and obj.parent is None:
        obj.parent = root_obj

bpy.ops.object.select_all(action='DESELECT')
root_obj.select_set(True)
bpy.context.view_layer.objects.active = root_obj