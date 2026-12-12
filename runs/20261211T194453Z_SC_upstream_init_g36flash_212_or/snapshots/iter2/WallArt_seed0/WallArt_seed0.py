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
# 2. MATERIAL CREATION
# ==========================================
def create_wood_material(name):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    
    tex_coord = nodes.new('ShaderNodeTexCoord')
    mapping = nodes.new('ShaderNodeMapping')
    mapping.inputs[3].default_value = (1.0, 15.0, 1.0)  # Stretched along Z/Y for wood grain
    
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 12.0
    noise.inputs['Detail'].default_value = 5.0
    noise.inputs['Roughness'].default_value = 0.6
    
    color_ramp = nodes.new('ShaderNodeValToRGB')
    color_ramp.color_ramp.elements[0].position = 0.3
    color_ramp.color_ramp.elements[0].color = (0.42, 0.26, 0.14, 1.0)  # Warm tan wood base
    color_ramp.color_ramp.elements[1].position = 0.7
    color_ramp.color_ramp.elements[1].color = (0.24, 0.13, 0.06, 1.0)  # Darker wood grain line
    
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.08
    
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Roughness'].default_value = 0.45
    
    output = nodes.new('ShaderNodeOutputMaterial')
    
    links = mat.node_tree.links
    links.new(tex_coord.outputs['Object'], mapping.inputs[0])
    links.new(mapping.outputs[0], noise.inputs[0])
    links.new(noise.outputs[0], color_ramp.inputs[0])
    links.new(color_ramp.outputs[0], bsdf.inputs['Base Color'])
    links.new(noise.outputs[0], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    links.new(bsdf.outputs[0], output.inputs[0])
    
    return mat

def create_canvas_material(name, color_rgba, roughness=0.65):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    
    tex_coord = nodes.new('ShaderNodeTexCoord')
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 180.0
    
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.03
    
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = color_rgba
    bsdf.inputs['Roughness'].default_value = roughness
    
    output = nodes.new('ShaderNodeOutputMaterial')
    
    links = mat.node_tree.links
    links.new(tex_coord.outputs['Object'], noise.inputs[0])
    links.new(noise.outputs[0], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    links.new(bsdf.outputs[0], output.inputs[0])
    
    return mat

def create_simple_material(name, color_rgba, roughness=0.3, metallic=0.8):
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

# Materials (Linear RGB values for rich AgX rendering)
mat_wood = create_wood_material("Mat_LightTan_Wood")
mat_canvas_bg = create_canvas_material("Mat_PaleBlueTeal_BG", (0.08, 0.26, 0.32, 1.0))
mat_orange_block = create_canvas_material("Mat_OrangeTan_Block", (0.65, 0.20, 0.04, 1.0))

mat_olive_med  = create_canvas_material("Mat_Olive_Medium", (0.08, 0.16, 0.03, 1.0))
mat_olive_dark = create_canvas_material("Mat_Olive_Dark",   (0.03, 0.08, 0.02, 1.0))
mat_sage       = create_canvas_material("Mat_Olive_Sage",   (0.14, 0.22, 0.08, 1.0))
mat_moss       = create_canvas_material("Mat_Olive_Moss",   (0.05, 0.12, 0.04, 1.0))

mat_metal = create_simple_material("Mat_Hardware_Metal", (0.1, 0.1, 0.1, 1.0))

# ==========================================
# 3. GEOMETRY: WOOD FRAME
# ==========================================
profile_2d = [
    (0.000, 0.000),  # Outer back
    (0.000, 0.030),  # Outer front
    (0.028, 0.030),  # Inner front edge
    (0.028, 0.015),  # Inner rebate step drop
    (0.036, 0.015),  # Inner rebate corner
    (0.036, 0.000),  # Inner back
]

W = 0.35  # Half width
H = 0.50  # Half height
gap = 0.0001

def create_frame_bar(name, start_pts, end_pts, material):
    verts = start_pts + end_pts
    faces = []
    
    for j in range(6):
        faces.append([j, (j + 1) % 6, (j + 1) % 6 + 6, j + 6])
    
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
    create_frame_bar("Frame_Bottom", bottom_start, bottom_end, bottom_start and mat_wood),
]

for o in frame_parts:
    o.select_set(True)
bpy.context.view_layer.objects.active = frame_parts[0]
bpy.ops.object.join()
frame_obj = bpy.context.active_object
frame_obj.name = "Thin_Wood_Frame"

bev_frame = frame_obj.modifiers.new(name="Bevel", type='BEVEL')
bev_frame.width = 0.0015
bev_frame.segments = 2

# ==========================================
# 4. GEOMETRY: CANVAS PANEL
# ==========================================
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.015, 0))
canvas_obj = bpy.context.active_object
canvas_obj.name = "Canvas_Panel"
canvas_obj.scale = (0.630, 0.018, 0.930)
bpy.ops.object.transform_apply(scale=True)

bev_canvas = canvas_obj.modifiers.new(name="Bevel", type='BEVEL')
bev_canvas.width = 0.002
bev_canvas.segments = 2

canvas_obj.data.materials.append(mat_canvas_bg)

# ==========================================
# 5. ART COMPOSITION: ORANGE-TAN BLOCK
# ==========================================
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-0.06, 0.0242, -0.08))
orange_block = bpy.context.active_object
orange_block.name = "Art_Orange_Tan_Block"
orange_block.scale = (0.24, 0.0015, 0.36)
bpy.ops.object.transform_apply(scale=True)

bev_block = orange_block.modifiers.new(name="Bevel", type='BEVEL')
bev_block.width = 0.001
bev_block.segments = 2

orange_block.data.materials.append(mat_orange_block)

# ==========================================
# 6. ART COMPOSITION: ORGANIC GREEN & OLIVE PATCHES
# ==========================================
def create_organic_patch(name, center_x, center_z, rad_x, rad_z, y_pos, material, seed=0, irregularity=0.35):
    rng = random.Random(seed)
    num_pts = 48
    
    harmonics = [
        (2, rng.uniform(0.15, irregularity), rng.uniform(0, 2 * math.pi)),
        (3, rng.uniform(0.10, irregularity * 0.8), rng.uniform(0, 2 * math.pi)),
        (4, rng.uniform(0.06, irregularity * 0.5), rng.uniform(0, 2 * math.pi)),
    ]
    
    verts_front = []
    verts_back = []
    thick = 0.0015
    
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
    
    faces.append(list(range(num_pts - 1, -1, -1)))
    faces.append(list(range(num_pts, 2 * num_pts)))
    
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
    ("Patch_Olive_TopLeft",    -0.12,  0.20, 0.16, 0.20, 0.0243, mat_olive_med,  101, 0.35),
    ("Patch_DarkOlive_Mid",     0.02,  0.08, 0.15, 0.24, 0.0244, mat_olive_dark, 202, 0.32),
    ("Patch_Sage_TopRight",     0.11,  0.25, 0.13, 0.17, 0.0245, mat_sage,       303, 0.38),
    ("Patch_Olive_Bottom",      0.03, -0.22, 0.19, 0.16, 0.0246, mat_olive_med,  404, 0.30),
    ("Patch_Sage_BottomLeft",  -0.15, -0.25, 0.12, 0.14, 0.0247, mat_sage,       606, 0.28),
    ("Patch_Moss_TopCenter",   -0.02,  0.36, 0.13, 0.10, 0.0248, mat_moss,       707, 0.32),
]

for p in patches_config:
    create_organic_patch(p[0], p[1], p[2], p[3], p[4], p[5], p[6], p[7], p[8])

# ==========================================
# 7. REAR HARDWARE DETAIL
# ==========================================
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.001, 0.465))
hanger = bpy.context.active_object
hanger.name = "Back_Sawtooth_Hanger"
hanger.scale = (0.08, 0.002, 0.016)
bpy.ops.object.transform_apply(scale=True)
hanger.data.materials.append(mat_metal)

# ==========================================
# 8. HIERARCHY SETUP
# ==========================================
root_obj = bpy.data.objects.new("Framed_Canvas_Artwork", None)
bpy.context.collection.objects.link(root_obj)

for obj in list(bpy.data.objects):
    if obj != root_obj and obj.parent is None:
        obj.parent = root_obj

bpy.ops.object.select_all(action='DESELECT')
root_obj.select_set(True)
bpy.context.view_layer.objects.active = root_obj