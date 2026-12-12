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
    mapping.inputs['Scale'].default_value = (1.0, 12.0, 1.0)
    
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 18.0
    noise.inputs['Detail'].default_value = 4.0
    noise.inputs['Roughness'].default_value = 0.55
    
    color_ramp = nodes.new('ShaderNodeValToRGB')
    color_ramp.color_ramp.elements[0].position = 0.25
    color_ramp.color_ramp.elements[0].color = (0.80, 0.67, 0.50, 1.0)  # Light tan base
    color_ramp.color_ramp.elements[1].position = 0.75
    color_ramp.color_ramp.elements[1].color = (0.63, 0.49, 0.34, 1.0)  # Subtle darker wood grain
    
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Roughness'].default_value = 0.35
    
    output = nodes.new('ShaderNodeOutputMaterial')
    
    links = mat.node_tree.links
    links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])
    links.new(mapping.outputs['Vector'], noise.inputs['Vector'])
    links.new(noise.outputs['Fac'], color_ramp.inputs['Fac'])
    links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])
    links.new(bsdf.outputs['Surface'], output.inputs['Surface'])
    
    return mat

def create_canvas_material(name, color_rgba):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    
    tex_coord = nodes.new('ShaderNodeTexCoord')
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 220.0  # Fine canvas weave texture
    
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.035
    
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = color_rgba
    bsdf.inputs['Roughness'].default_value = 0.60
    
    output = nodes.new('ShaderNodeOutputMaterial')
    
    links = mat.node_tree.links
    links.new(tex_coord.outputs['Object'], noise.inputs['Vector'])
    links.new(noise.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    links.new(bsdf.outputs['Surface'], output.inputs['Surface'])
    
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
    mat.node_tree.links.new(bsdf.outputs['Surface'], output.inputs['Surface'])
    
    return mat

# Palette definitions
mat_wood = create_wood_material("Mat_LightTan_Wood")
mat_canvas_bg = create_canvas_material("Mat_PaleBlueTeal_BG", (0.38, 0.62, 0.65, 1.0))
mat_orange_block = create_canvas_material("Mat_OrangeTan_Block", (0.86, 0.44, 0.18, 1.0))

mat_green_olive1 = create_canvas_material("Mat_OliveGreen_Medium", (0.32, 0.42, 0.19, 1.0))
mat_green_dark   = create_canvas_material("Mat_OliveGreen_Dark", (0.16, 0.27, 0.14, 1.0))
mat_green_sage   = create_canvas_material("Mat_OliveGreen_Sage", (0.45, 0.54, 0.28, 1.0))
mat_green_moss   = create_canvas_material("Mat_OliveGreen_Moss", (0.24, 0.36, 0.20, 1.0))

mat_metal = create_simple_material("Mat_Hanger_Metal", (0.25, 0.23, 0.20, 1.0), roughness=0.3, metallic=0.85)

# ==========================================
# 3. GEOMETRY: MITERED WOOD FRAME
# ==========================================
# Profile cross-section points (dx = distance inward from perimeter, y = depth along Y axis)
# Slim frame profile: 2.8 cm total depth, 2.2 cm face width, with rebate for canvas
profile_2d = [
    (0.000, 0.000),  # P0: outer back
    (0.000, 0.024),  # P1: outer front chamfer start
    (0.003, 0.028),  # P2: outer front edge
    (0.018, 0.028),  # P3: inner front edge
    (0.018, 0.014),  # P4: rebate step drop
    (0.022, 0.014),  # P5: inner rebate corner
    (0.022, 0.000),  # P6: inner back
]

W = 0.35  # Half width (70 cm frame)
H = 0.50  # Half height (100 cm frame)
gap = 0.0001  # Tiny 0.1 mm seam for miter joint line realism

def create_frame_bar(name, start_pts, end_pts, material):
    verts = start_pts + end_pts
    faces = []
    
    # Quad faces connecting start and end miter profiles
    for i in range(6):
        faces.append([i, i+1, i+8, i+7])
    faces.append([6, 0, 7, 13])  # Close inner back loop
    
    # Cap faces at miter ends
    faces.append([6, 5, 4, 3, 2, 1, 0])
    faces.append([7, 8, 9, 10, 11, 12, 13])
    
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

# Generate 4 mitered frame sides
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

# Join frame bars into a single Frame object
for o in frame_parts:
    o.select_set(True)
bpy.context.view_layer.objects.active = frame_parts[0]
bpy.ops.object.join()
frame_obj = bpy.context.active_object
frame_obj.name = "Thin_Wood_Frame"

# Smooth shade frame edges with angle threshold
for poly in frame_obj.data.polygons:
    poly.use_smooth = True
frame_obj.data.use_auto_smooth = True
frame_obj.data.auto_smooth_angle = math.radians(40)

# ==========================================
# 4. GEOMETRY: CANVAS BOARD
# ==========================================
# Canvas fits into frame rebate (65.4 cm wide x 95.4 cm high x 1.8 cm deep)
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.017, 0))
canvas_obj = bpy.context.active_object
canvas_obj.name = "Canvas_Panel"
canvas_obj.scale = (0.654, 0.018, 0.954)
bpy.ops.object.transform_apply(scale=True)

# Chamfer canvas front edges for realistic wrapped cloth look
bev_canvas = canvas_obj.modifiers.new(name="Bevel", type='BEVEL')
bev_canvas.width = 0.002
bev_canvas.segments = 3
bpy.ops.object.modifier_apply(modifier="Bevel")

canvas_obj.data.materials.append(mat_canvas_bg)

# ==========================================
# 5. ART COMPOSITION: ORANGE-TAN BLOCK
# ==========================================
# Crisp rectangular block offset in composition
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.08, 0.0264, -0.12))
orange_block = bpy.context.active_object
orange_block.name = "Art_Orange_Tan_Block"
orange_block.scale = (0.22, 0.0012, 0.32)
bpy.ops.object.transform_apply(scale=True)

bev_block = orange_block.modifiers.new(name="Bevel", type='BEVEL')
bev_block.width = 0.0012
bev_block.segments = 2
bpy.ops.object.modifier_apply(modifier="Bevel")

orange_block.data.materials.append(mat_orange_block)

# ==========================================
# 6. ART COMPOSITION: ORGANIC GREEN & OLIVE PATCHES
# ==========================================
def create_organic_patch(name, center_x, center_z, rad_x, rad_z, y_pos, material, seed=0, irregularity=0.3):
    rng = random.Random(seed)
    num_pts = 40
    
    # Smooth organic harmonic distortion
    harmonics = [
        (2, rng.uniform(0.12, irregularity), rng.uniform(0, 2*math.pi)),
        (3, rng.uniform(0.08, irregularity * 0.8), rng.uniform(0, 2*math.pi)),
        (4, rng.uniform(0.04, irregularity * 0.5), rng.uniform(0, 2*math.pi)),
    ]
    
    verts_front = []
    verts_back = []
    thick = 0.0010  # 1.0 mm paint impasto relief thickness
    
    for i in range(num_pts):
        angle = 2 * math.pi * i / num_pts
        r = 1.0
        for freq, amp, phase in harmonics:
            r += amp * math.sin(freq * angle + phase)
        
        x = center_x + rad_x * r * math.cos(angle)
        z = center_z + rad_z * r * math.sin(angle)
        
        verts_front.append((x, y_pos, z))
        verts_back.append((x, y_pos - thick, z))
    
    verts = verts_front + verts_back
    faces = []
    
    # Front face (+Y) and Back face (-Y)
    faces.append(list(range(num_pts - 1, -1, -1)))
    faces.append(list(range(num_pts, 2 * num_pts)))
    
    # Side quad boundary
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
    
    # Subtle smooth shading
    for poly in obj.data.polygons:
        poly.use_smooth = True
        
    return obj

# Layout of organic abstract patches overlapping canvas surface
patches_config = [
    ("Patch_Olive_TopLeft",    -0.14,  0.22, 0.15, 0.18, 0.0265, mat_green_olive1, 101, 0.32),
    ("Patch_DarkOlive_MidLeft", -0.18, -0.04, 0.13, 0.21, 0.0266, mat_green_dark,   202, 0.28),
    ("Patch_Sage_TopRight",     0.10,  0.26, 0.14, 0.16, 0.0267, mat_green_sage,   303, 0.35),
    ("Patch_Olive_Bottom",     -0.04, -0.26, 0.18, 0.14, 0.0268, mat_green_olive1, 404, 0.30),
    ("Patch_DarkOlive_Center",  0.01,  0.06, 0.11, 0.13, 0.0269, mat_green_dark,   505, 0.38),
    ("Patch_Sage_BottomLeft",  -0.20, -0.30, 0.09, 0.11, 0.0270, mat_green_sage,   606, 0.25),
    ("Patch_Moss_TopCenter",   -0.03,  0.38, 0.12, 0.08, 0.0271, mat_green_moss,   707, 0.30),
]

organic_patch_objs = []
for p in patches_config:
    patch_obj = create_organic_patch(p[0], p[1], p[2], p[3], p[4], p[5], p[6], p[7], p[8])
    organic_patch_objs.append(patch_obj)

# ==========================================
# 7. REAR HARDWARE DETAIL (Hanger & Rivets)
# ==========================================
# Sawtooth hanger bracket on top rear frame
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.001, 0.482))
hanger = bpy.context.active_object
hanger.name = "Back_Sawtooth_Hanger"
hanger.scale = (0.07, 0.0015, 0.014)
bpy.ops.object.transform_apply(scale=True)
hanger.data.materials.append(mat_metal)

# Hanger mounting rivets
for r_x in [-0.026, 0.026]:
    bpy.ops.mesh.primitive_cylinder_add(radius=0.0025, depth=0.002, location=(r_x, 0.0005, 0.482))
    rivet = bpy.context.active_object
    rivet.rotation_euler = (math.pi / 2, 0, 0)
    rivet.name = f"Rivet_{'L' if r_x < 0 else 'R'}"
    rivet.data.materials.append(mat_metal)

# ==========================================
# 8. ORGANIZING HIERARCHY
# ==========================================
# Create a root parent object for the complete artwork assembly
root_obj = bpy.data.objects.new("Framed_Canvas_Artwork", None)
bpy.context.collection.objects.link(root_obj)

all_created_objs = [frame_obj, canvas_obj, orange_block, hanger] + organic_patch_objs
for obj in bpy.data.objects:
    if obj != root_obj and obj.parent is None:
        obj.parent = root_obj

# Deselect all and leave scene clean at origin
bpy.ops.object.select_all(action='DESELECT')
root_obj.select_set(True)
bpy.context.view_layer.objects.active = root_obj
