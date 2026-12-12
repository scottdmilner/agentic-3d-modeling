import math
import bmesh
import bpy

# Clear existing scene completely
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(confirm=False)

for collection in (bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.curves):
    for item in list(collection):
        collection.remove(item)

# 1. Procedural Wood Material
def create_wood_material():
    mat = bpy.data.materials.new(name="Wood_Grain")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out_node = nodes.new(type="ShaderNodeOutputMaterial")
    bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")

    tex_coord = nodes.new(type="ShaderNodeTexCoord")
    mapping = nodes.new(type="ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.5, 6.0, 1.5)

    noise = nodes.new(type="ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 12.0
    noise.inputs["Detail"].default_value = 4.0

    wave = nodes.new(type="ShaderNodeTexWave")
    wave.wave_type = "RINGS"
    wave.rings_direction = "Y"
    wave.inputs["Scale"].default_value = 2.5
    wave.inputs["Distortion"].default_value = 3.5
    wave.inputs["Detail"].default_value = 2.0

    ramp = nodes.new(type="ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.15
    ramp.color_ramp.elements[0].color = (0.22, 0.11, 0.04, 1.0)  # Rich brown
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (0.52, 0.31, 0.14, 1.0)  # Warm golden oak

    bump = nodes.new(type="ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08

    links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])
    links.new(mapping.outputs["Vector"], wave.inputs["Vector"])
    links.new(wave.outputs["Color"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(wave.outputs["Factor"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    bsdf.inputs["Roughness"].default_value = 0.3

    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])
    return mat

# 2. Metal Frame Material
def create_metal_material():
    mat = bpy.data.materials.new(name="Sled_Metal")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.1, 0.1, 0.11, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.9
        bsdf.inputs["Roughness"].default_value = 0.35
    return mat

# 3. Glide Material
def create_glide_material():
    mat = bpy.data.materials.new(name="Black_Plastic")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.02, 0.02, 0.02, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.6
    return mat

wood_mat = create_wood_material()
metal_mat = create_metal_material()
glide_mat = create_glide_material()

# Helper to add a box to a bmesh with a specific material index
def add_box(bm, x1, x2, y1, y2, z1, z2, mat_idx=0):
    v = [
        bm.verts.new((x1, y1, z1)),
        bm.verts.new((x2, y1, z1)),
        bm.verts.new((x2, y2, z1)),
        bm.verts.new((x1, y2, z1)),
        bm.verts.new((x1, y1, z2)),
        bm.verts.new((x2, y1, z2)),
        bm.verts.new((x2, y2, z2)),
        bm.verts.new((x1, y2, z2)),
    ]
    faces = [
        bm.faces.new((v[0], v[3], v[2], v[1])),
        bm.faces.new((v[4], v[5], v[6], v[7])),
        bm.faces.new((v[0], v[1], v[5], v[4])),
        bm.faces.new((v[2], v[3], v[7], v[6])),
        bm.faces.new((v[0], v[4], v[7], v[3])),
        bm.faces.new((v[1], v[2], v[6], v[5])),
    ]
    for f in faces:
        f.material_index = mat_idx

# Build complete table centered around origin (0,0,0)
# Height: 0.75m -> Z from -0.375 to +0.375
bm = bmesh.new()

MAT_WOOD = 0
MAT_METAL = 1
MAT_GLIDE = 2

# Tabletop Dimensions
top_size = 1.10
top_thickness = 0.038
z_top_max = 0.375
z_top_min = z_top_max - top_thickness

# Build Tabletop with subtle plank grooves
num_planks = 5
plank_gap = 0.002
plank_w = (top_size - (num_planks - 1) * plank_gap) / num_planks

for i in range(num_planks):
    x_start = -top_size / 2.0 + i * (plank_w + plank_gap)
    x_end = x_start + plank_w
    add_box(bm, x_start, x_end, -top_size / 2.0, top_size / 2.0, z_top_min, z_top_max, MAT_WOOD)

# Apron / Frame support under top
apron_w = 0.90
apron_h = 0.03
apron_t = 0.02
z_apron_bottom = z_top_min - apron_h
add_box(bm, -apron_w/2, apron_w/2, apron_w/2 - apron_t, apron_w/2, z_apron_bottom, z_top_min, MAT_WOOD)
add_box(bm, -apron_w/2, apron_w/2, -apron_w/2, -apron_w/2 + apron_t, z_apron_bottom, z_top_min, MAT_WOOD)
add_box(bm, apron_w/2 - apron_t, apron_w/2, -apron_w/2 + apron_t, apron_w/2 - apron_t, z_apron_bottom, z_top_min, MAT_WOOD)
add_box(bm, -apron_w/2, -apron_w/2 + apron_t, -apron_w/2 + apron_t, apron_w/2 - apron_t, z_apron_bottom, z_top_min, MAT_WOOD)

# Sled Base Frame Dimensions
tube = 0.035
z_bottom = -0.365  # Above glides
sled_w = 0.88
sled_l = 0.88

# Two inverted-U / rectangular sled side frames
for x_pos in [-sled_w / 2.0, sled_w / 2.0 - tube]:
    x1, x2 = x_pos, x_pos + tube
    y1, y2 = -sled_l / 2.0, sled_l / 2.0
    
    # Top horizontal member (attaching to top)
    add_box(bm, x1, x2, y1, y2, z_top_min - apron_h - tube, z_top_min - apron_h, MAT_METAL)
    # Bottom runner (on floor)
    add_box(bm, x1, x2, y1, y2, z_bottom, z_bottom + tube, MAT_METAL)
    # Front leg
    add_box(bm, x1, x2, y2 - tube, y2, z_bottom + tube, z_top_min - apron_h - tube, MAT_METAL)
    # Rear leg
    add_box(bm, x1, x2, y1, y1 + tube, z_bottom + tube, z_top_min - apron_h - tube, MAT_METAL)

# Lower crossbars (connecting side frames to hold shelf)
cb_z = -0.12
cb_size = 0.028
for y_cb in [-0.28, 0.28]:
    add_box(
        bm,
        -sled_w / 2.0 + tube,
        sled_w / 2.0 - tube,
        y_cb - cb_size / 2.0,
        y_cb + cb_size / 2.0,
        cb_z,
        cb_z + cb_size,
        MAT_METAL
    )

# Lower Slatted Shelf Structure resting on crossbars
num_slats = 9
shelf_span_x = 0.74
slat_w = 0.05
slat_l = 0.64
slat_h = 0.018
shelf_z = cb_z + cb_size

gap_slat = (shelf_span_x - num_slats * slat_w) / (num_slats - 1)
for i in range(num_slats):
    sx1 = -shelf_span_x / 2.0 + i * (slat_w + gap_slat)
    sx2 = sx1 + slat_w
    add_box(bm, sx1, sx2, -slat_l / 2.0, slat_l / 2.0, shelf_z, shelf_z + slat_h, MAT_WOOD)

# Plastic Glides / Feet under corners
glide_h = 0.010
for x_g in [-sled_w / 2.0 + tube / 2.0, sled_w / 2.0 - tube / 2.0]:
    for y_g in [-sled_l / 2.0 + tube / 2.0, sled_l / 2.0 - tube / 2.0]:
        add_box(
            bm,
            x_g - 0.012,
            x_g + 0.012,
            y_g - 0.012,
            y_g + 0.012,
            -0.375,
            -0.365,
            MAT_GLIDE
        )

# Finalize Mesh and Object
mesh = bpy.data.meshes.new("DiningTableMesh")
bm.to_mesh(mesh)
bm.free()

mesh.materials.append(wood_mat)
mesh.materials.append(metal_mat)
mesh.materials.append(glide_mat)

table_obj = bpy.data.objects.new("DiningTable", mesh)
bpy.context.scene.collection.objects.link(table_obj)

# Add bevel modifier for crisp realism
bev = table_obj.modifiers.new(name="Bevel", type="BEVEL")
bev.width = 0.0025
bev.segments = 2
bev.limit_method = "ANGLE"
bev.angle_limit = math.radians(35)