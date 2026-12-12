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
# 3. GEOMETRY: MITERED WOOD FRAME (ALL QUADS)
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

def create_mitered_frame(name, material):
    # 4 corner miter rings, connected seamlessly without n-gon end caps
    verts = []
    corners_sign = [(1, 1), (-1, 1), (-1, -1), (1, -1)]  # TR, TL, BL, BR
    
    for sign_x, sign_z in corners_sign:
        for dx, y in profile_2d:
            x = sign_x * (W - dx)
            z = sign_z * (H - dx)
            verts.append((x, y, z))
            
    faces = []
    # 4 side quad spans around the frame loop
    for k in range(4):
        k_next = (k + 1) % 4
        base_k = k * 6
        base_next = k_next * 6
        for i in range(6):
            i_next = (i + 1) % 6
            v0 = base_k + i
            v1 = base_k + i_next
            v2 = base_next + i_next
            v3 = base_next + i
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
    obj.data.materials.append(material)
    return obj

frame_obj = create_mitered_frame("Thin_Wood_Frame", mat_wood)

# ==========================================
# 4. GEOMETRY: QUAD BOX HELPER
# ==========================================
def create_quad_box(name, center, size, divs=(2, 2, 2), material=None):
    cx, cy, cz = center
    sx, sy, sz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    if max(divs) > 1:
        bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=1, use_grid_fill=True)
        
    for v in bm.verts:
        v.co.x = cx + v.co.x * 2.0 * sx
        v.co.y = cy + v.co.y * 2.0 * sy
        v.co.z = cz + v.co.z * 2.0 * sz
        
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if material:
        obj.data.materials.append(material)
    return obj

# Canvas Panel (63.8 cm x 93.8 cm x 1.5 cm)
canvas_obj = create_quad_box("Canvas_Panel", (0, 0.0125, 0), (0.638, 0.015, 0.938), divs=(2, 2, 2), material=mat_canvas_bg)

# ==========================================
# 5. ART COMPOSITION: ORANGE-TAN BLOCK
# ==========================================
orange_block = create_quad_box("Art_Orange_Tan_Block", (0.08, 0.0205, -0.10), (0.22, 0.0012, 0.32), divs=(2, 2, 2), material=mat_orange_block)

# ==========================================
# 6. ART COMPOSITION: ORGANIC GREEN & OLIVE PATCHES (PURE QUAD GRID TOPOLOGY)
# ==========================================
def create_organic_patch(name, center_x, center_z, rad_x, rad_z, y_pos, material, seed=0, irregularity=0.3):
    rng = random.Random(seed)
    N = 8  # 8x8 quad grid cap (100% quads, no n-gon or fan poles)
    
    harmonics = [
        (2, rng.uniform(0.12, irregularity), rng.uniform(0, 2 * math.pi)),
        (3, rng.uniform(0.08, irregularity * 0.8), rng.uniform(0, 2 * math.pi)),
        (4, rng.uniform(0.04, irregularity * 0.5), rng.uniform(0, 2 * math.pi)),
    ]
    
    thick = 0.0012  # Impasto paint layer thickness
    verts = []
    
    def calc_pos(u, v, y_level):
        x_disk = u * math.sqrt(max(0.0, 1.0 - 0.5 * v**2))
        z_disk = v * math.sqrt(max(0.0, 1.0 - 0.5 * u**2))
        angle = math.atan2(z_disk, x_disk)
        
        r_mult = 1.0
        for freq, amp, phase in harmonics:
            r_mult += amp * math.sin(freq * angle + phase)
            
        x = center_x + rad_x * x_disk * r_mult
        z = center_z + rad_z * z_disk * r_mult
        return (x, y_level, z)

    # Front grid vertices
    for j in range(N + 1):
        v = -1.0 + 2.0 * j / N
        for i in range(N + 1):
            u = -1.0 + 2.0 * i / N
            verts.append(calc_pos(u, v, y_pos + thick))
            
    # Back grid vertices
    for j in range(N + 1):
        v = -1.0 + 2.0 * j / N
        for i in range(N + 1):
            u = -1.0 + 2.0 * i / N
            verts.append(calc_pos(u, v, y_pos))

    num_grid_verts = (N + 1) * (N + 1)
    
    def idx_front(i, j):
        return j * (N + 1) + i
        
    def idx_back(i, j):
        return num_grid_verts + j * (N + 1) + i

    faces = []
    
    # Front quads
    for j in range(N):
        for i in range(N):
            v0 = idx_front(i, j)
            v1 = idx_front(i + 1, j)
            v2 = idx_front(i + 1, j + 1)
            v3 = idx_front(i, j + 1)
            faces.append([v0, v1, v2, v3])

    # Back quads
    for j in range(N):
        for i in range(N):
            v0 = idx_back(i, j)
            v1 = idx_back(i, j + 1)
            v2 = idx_back(i + 1, j + 1)
            v3 = idx_back(i + 1, j)
            faces.append([v0, v1, v2, v3])

    # Side wall quads (connecting boundary edges)
    boundary = []
    for i in range(N):
        boundary.append((i, 0))
    for j in range(N):
        boundary.append((N, j))
    for i in range(N, 0, -1):
        boundary.append((i, N))
    for j in range(N, 0, -1):
        boundary.append((0, j))

    num_b = len(boundary)
    for k in range(num_b):
        curr_ij = boundary[k]
        next_ij = boundary[(k + 1) % num_b]
        f_curr = idx_front(*curr_ij)
        f_next = idx_front(*next_ij)
        b_curr = idx_back(*curr_ij)
        b_next = idx_back(*next_ij)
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
# 7. REAR HARDWARE DETAILS (PURE QUAD TOPOLOGY)
# ==========================================
# Sawtooth hanger bracket
create_quad_box("Back_Sawtooth_Hanger", (0, -0.0008, 0.470), (0.07, 0.0015, 0.014), divs=(2, 2, 2), material=mat_metal)

# Mounting screws (Quad cylinder format)
def create_quad_screw(name, center, radius, depth, material):
    cx, cy, cz = center
    N = 4
    verts = []
    
    def calc_pos(u, v, y_val):
        x_disk = u * math.sqrt(max(0.0, 1.0 - 0.5 * v**2))
        z_disk = v * math.sqrt(max(0.0, 1.0 - 0.5 * u**2))
        return (cx + radius * x_disk, y_val, cz + radius * z_disk)

    y_front = cy - depth / 2.0
    y_back = cy + depth / 2.0
    
    for j in range(N + 1):
        v = -1.0 + 2.0 * j / N
        for i in range(N + 1):
            u = -1.0 + 2.0 * i / N
            verts.append(calc_pos(u, v, y_front))
            
    for j in range(N + 1):
        v = -1.0 + 2.0 * j / N
        for i in range(N + 1):
            u = -1.0 + 2.0 * i / N
            verts.append(calc_pos(u, v, y_back))

    num_grid_verts = (N + 1) * (N + 1)
    
    def idx_front(i, j):
        return j * (N + 1) + i
        
    def idx_back(i, j):
        return num_grid_verts + j * (N + 1) + i

    faces = []
    
    for j in range(N):
        for i in range(N):
            faces.append([idx_front(i, j), idx_front(i + 1, j), idx_front(i + 1, j + 1), idx_front(i, j + 1)])

    for j in range(N):
        for i in range(N):
            faces.append([idx_back(i, j), idx_back(i, j + 1), idx_back(i + 1, j + 1), idx_back(i + 1, j)])

    boundary = []
    for i in range(N):
        boundary.append((i, 0))
    for j in range(N):
        boundary.append((N, j))
    for i in range(N, 0, -1):
        boundary.append((i, N))
    for j in range(N, 0, -1):
        boundary.append((0, j))

    num_b = len(boundary)
    for k in range(num_b):
        curr_ij = boundary[k]
        next_ij = boundary[(k + 1) % num_b]
        faces.append([idx_front(*curr_ij), idx_front(*next_ij), idx_back(*next_ij), idx_back(*curr_ij)])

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

create_quad_screw("Screw_L", (-0.026, -0.0012, 0.470), 0.0025, 0.002, mat_metal)
create_quad_screw("Screw_R", ( 0.026, -0.0012, 0.470), 0.0025, 0.002, mat_metal)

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
