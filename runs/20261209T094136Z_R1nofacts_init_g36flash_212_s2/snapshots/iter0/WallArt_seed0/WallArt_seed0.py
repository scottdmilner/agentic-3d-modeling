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
# 3. GEOMETRY: MITERED WOOD FRAME
# ==========================================
# Profile cross-section points (dx = distance inward from perimeter, y = depth along Y axis)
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
gap = 0.0001

def create_frame_bar(name, start_pts, end_pts, material):
    verts = start_pts + end_pts
    faces = []
    
    # Quads connecting start and end profile points
    for j in range(6):
        faces.append([j, (j + 1) % 6, (j + 1) % 6 + 6, j + 6])
    
    # End caps at miter joints
    faces.append([5, 4, 3, 2, 1, 0])
    faces.append([6, 7, 8, 9, 10, 11])
    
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

# 4 Mitered frame bars
right_start  = [(W - dx, y, -H + dx + gap) for dx, y in profile_2d]
right_end    = [(W - dx, y, H - dx - gap) for dx, y in profile_2d]

top_start    = [(W - dx - gap, y, H - dx) for dx, y in profile_2d]
top_end      = [(-W + dx + gap, y, H - dx) for dx, y in profile_2d]

left_start   = [(-W + dx, y, H - dx - gap) for dx, y in profile_2d]
left_end     = [(-W + dx, y, -H + dx + gap) for dx, y in profile_2d]

bottom_start = [(-W + dx + gap, y, -H + dx) for dx, y in profile_2d]
bottom_end   = [(W - dx - gap, y, -H + dx) for dx, y in profile_2d]

frame_parts = [
    create_frame_bar("Frame_Right", right_start, right_end, mat_wood),
    create_frame_bar("Frame_Top", top_start, top_end, mat_wood),
    create_frame_bar("Frame_Left", left_start, left_end, mat_wood),
    create_frame_bar("Frame_Bottom", bottom_start, bottom_end, mat_wood),
]

# Join frame bars into single object
for o in frame_parts:
    o.select_set(True)
bpy.context.view_layer.objects.active = frame_parts[0]
bpy.ops.object.join()
frame_obj = bpy.context.active_object
frame_obj.name = "Thin_Wood_Frame"

# Add bevel modifier for crisp frame edges
bev_frame = frame_obj.modifiers.new(name="Bevel", type='BEVEL')
bev_frame.width = 0.001
bev_frame.segments = 2

# ==========================================
# 4. GEOMETRY: CANVAS PANEL
# ==========================================
# Canvas fits into frame rebate (63.8 cm x 93.8 cm x 1.5 cm)
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.0125, 0))
canvas_obj = bpy.context.active_object
canvas_obj.name = "Canvas_Panel"
canvas_obj.scale = (0.638, 0.015, 0.938)
bpy.ops.object.transform_apply(scale=True)

bev_canvas = canvas_obj.modifiers.new(name="Bevel", type='BEVEL')
bev_canvas.width = 0.002
bev_canvas.segments = 3

canvas_obj.data.materials.append(mat_canvas_bg)

# ==========================================
# 5. ART COMPOSITION: ORANGE-TAN BLOCK
# ==========================================
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.08, 0.0205, -0.10))
orange_block = bpy.context.active_object
orange_block.name = "Art_Orange_Tan_Block"
orange_block.scale = (0.22, 0.0012, 0.32)
bpy.ops.object.transform_apply(scale=True)

bev_block = orange_block.modifiers.new(name="Bevel", type='BEVEL')
bev_block.width = 0.001
bev_block.segments = 2

orange_block.data.materials.append(mat_orange_block)

# ==========================================
# 6. ART COMPOSITION: ORGANIC GREEN & OLIVE PATCHES
# ==========================================
def create_organic_patch(name, center_x, center_z, rad_x, rad_z, y_pos, material, seed=0, irregularity=0.3):
    rng = random.Random(seed)
    num_pts = 44
    
    harmonics = [
        (2, rng.uniform(0.12, irregularity), rng.uniform(0, 2 * math.pi)),
        (3, rng.uniform(0.08, irregularity * 0.8), rng.uniform(0, 2 * math.pi)),
        (4, rng.uniform(0.04, irregularity * 0.5), rng.uniform(0, 2 * math.pi)),
    ]
    
    verts_front = []
    verts_back = []
    thick = 0.0012  # Impasto paint layer thickness
    
    for i in range(num_pts):
        angle = 2 * math.pi * i / num_pts
        r = 1.0
        for freq, amp, phase in harmonics:
            r += amp * math.sin(freq * angle + phase)
        
        x = center_x + rad_x * r * math.cos(angle)
        z = center_z + rad_z * r * math.sin(angle)
        
        verts_front.append((x, y_pos + thick, z))
        verts_back.append((x, y_pos, z))
    
    verts = verts_front + verts_back
    faces = []
    
    # Front and back caps
    faces.append(list(range(num_pts - 1, -1, -1)))
    faces.append(list(range(num_pts, 2 * num_pts)))
    
    # Perimeter side quads
    for i in range(num_pts):
        next_i = (i + 1) % num_pts
        faces.append([i, next_i, next_i + num_pts, i + num_pts])
        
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

organic_patch_objs = []
for p in patches_config:
    patch_obj = create_organic_patch(p[0], p[1], p[2], p[3], p[4], p[5], p[6], p[7], p[8])
    organic_patch_objs.append(patch_obj)

# ==========================================
# 7. REAR HARDWARE DETAILS
# ==========================================
# Sawtooth hanger bracket on upper rear frame
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.0008, 0.470))
hanger = bpy.context.active_object
hanger.name = "Back_Sawtooth_Hanger"
hanger.scale = (0.07, 0.0015, 0.014)
bpy.ops.object.transform_apply(scale=True)
hanger.data.materials.append(mat_metal)

# Mounting screws
for r_x in [-0.026, 0.026]:
    bpy.ops.mesh.primitive_cylinder_add(radius=0.0025, depth=0.002, location=(r_x, -0.0012, 0.470))
    screw = bpy.context.active_object
    screw.rotation_euler = (math.pi / 2, 0, 0)
    screw.name = f"Screw_{'L' if r_x < 0 else 'R'}"
    screw.data.materials.append(mat_metal)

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