import bpy
import math

# Clear existing objects and data
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ---------------------------------------------------------
# MATERIALS SETUP
# ---------------------------------------------------------

def create_gold_bezel_mat():
    mat = bpy.data.materials.new(name="GoldBezel")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.85, 0.68, 0.35, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.95
        bsdf.inputs['Roughness'].default_value = 0.2
    return mat

def create_dark_metal_mat():
    mat = bpy.data.materials.new(name="DarkMetal")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.05, 0.05, 0.06, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.88
        bsdf.inputs['Roughness'].default_value = 0.32
    return mat

def create_abstract_screen_mat():
    mat = bpy.data.materials.new(name="AbstractScreenArtwork")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    # Procedural Noise Artwork for Abstract Pink & Mauve Texture
    tex_coord = nodes.new('ShaderNodeTexCoord')
    mapping = nodes.new('ShaderNodeMapping')
    mapping.inputs['Scale'].default_value = (1.6, 1.0, 1.0)

    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 3.5
    noise.inputs['Detail'].default_value = 4.0
    noise.inputs['Roughness'].default_value = 0.5

    ramp = nodes.new('ShaderNodeValToRGB')
    elements = ramp.color_ramp.elements
    
    # 0: Deep Plum / Mauve
    elements[0].position = 0.0
    elements[0].color = (0.18, 0.04, 0.15, 1.0)
    
    # 1: Rich Mauve
    e1 = elements.new(0.35)
    e1.color = (0.58, 0.18, 0.42, 1.0)
    
    # 2: Vibrant Pink
    e2 = elements.new(0.65)
    e2.color = (0.92, 0.35, 0.62, 1.0)
    
    # 3: Soft Pastel Pink / Cream
    elements[-1].position = 1.0
    elements[-1].color = (0.96, 0.82, 0.88, 1.0)

    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Roughness'].default_value = 0.05  # Glossy finish

    output = nodes.new('ShaderNodeOutputMaterial')

    links.new(tex_coord.outputs['Generated'], mapping.inputs['Vector'])
    links.new(mapping.outputs['Vector'], noise.inputs['Vector'])
    links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])

    return mat

gold_mat = create_gold_bezel_mat()
dark_metal_mat = create_dark_metal_mat()
screen_mat = create_abstract_screen_mat()

# ---------------------------------------------------------
# PARAMETERS & ROOT OBJECT
# ---------------------------------------------------------
screen_w = 1.44       # Display Width
screen_h = 0.81       # Display Height
panel_thick = 0.012   # Ultra-thin main display panel
chin_h = 0.030        # Dark bottom strip height
bezel_w = 0.006       # Slim gold bezel width
ground_clearance = 0.050
center_z = ground_clearance + chin_h + (screen_h / 2.0)

tv_root = bpy.data.objects.new("TV_Assembly", None)
bpy.context.scene.collection.objects.link(tv_root)

def setup_obj(obj, mat=None, parent=tv_root):
    if obj.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(obj)
    if mat:
        obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    return obj

# ---------------------------------------------------------
# 1. SCREEN DISPLAY PANEL
# ---------------------------------------------------------
bpy.ops.mesh.primitive_cube_add(
    size=1.0,
    location=(0, -0.001, center_z)
)
screen_obj = bpy.context.active_object
screen_obj.name = "TV_DisplayScreen"
screen_obj.scale = (screen_w, panel_thick * 0.5, screen_h)
bpy.ops.object.transform_apply(scale=True)

# Front face gets artwork, back/sides get dark metal
screen_mesh = screen_obj.data
screen_obj.data.materials.append(screen_mat)
screen_obj.data.materials.append(dark_metal_mat)

for poly in screen_mesh.polygons:
    if poly.normal.y < -0.5:
        poly.material_index = 0
    else:
        poly.material_index = 1

setup_obj(screen_obj, parent=tv_root)

# ---------------------------------------------------------
# 2. SLIM METALLIC GOLD BEZEL (Top, Left, Right, Front Edge)
# ---------------------------------------------------------
# Top Bezel
bpy.ops.mesh.primitive_cube_add(
    size=1.0,
    location=(0, -0.001, center_z + (screen_h / 2.0) + (bezel_w / 2.0))
)
top_bezel = bpy.context.active_object
top_bezel.name = "Bezel_Top"
top_bezel.scale = (screen_w + (bezel_w * 2.0), panel_thick + 0.004, bezel_w)
bpy.ops.object.transform_apply(scale=True)
setup_obj(top_bezel, gold_mat)

# Left Bezel
bpy.ops.mesh.primitive_cube_add(
    size=1.0,
    location=(-(screen_w / 2.0) - (bezel_w / 2.0), -0.001, center_z)
)
left_bezel = bpy.context.active_object
left_bezel.name = "Bezel_Left"
left_bezel.scale = (bezel_w, panel_thick + 0.004, screen_h)
bpy.ops.object.transform_apply(scale=True)
setup_obj(left_bezel, gold_mat)

# Right Bezel
bpy.ops.mesh.primitive_cube_add(
    size=1.0,
    location=((screen_w / 2.0) + (bezel_w / 2.0), -0.001, center_z)
)
right_bezel = bpy.context.active_object
right_bezel.name = "Bezel_Right"
right_bezel.scale = (bezel_w, panel_thick + 0.004, screen_h)
bpy.ops.object.transform_apply(scale=True)
setup_obj(right_bezel, gold_mat)

# Fine gold edge highlight trim
bpy.ops.mesh.primitive_cube_add(
    size=1.0,
    location=(0, -panel_thick / 2.0 - 0.001, center_z + (screen_h / 2.0) + bezel_w / 2.0)
)
lip_top = bpy.context.active_object
lip_top.scale = (screen_w + (bezel_w * 2.0), 0.003, bezel_w)
bpy.ops.object.transform_apply(scale=True)
setup_obj(lip_top, gold_mat)

# ---------------------------------------------------------
# 3. DARK METALLIC BOTTOM STRIP (Chin) & ACCENTS
# ---------------------------------------------------------
chin_z = ground_clearance + (chin_h / 2.0)
bpy.ops.mesh.primitive_cube_add(
    size=1.0,
    location=(0, -0.001, chin_z)
)
chin_obj = bpy.context.active_object
chin_obj.name = "TV_BottomChin"
chin_obj.scale = (screen_w + (bezel_w * 2.0), panel_thick + 0.006, chin_h)
bpy.ops.object.transform_apply(scale=True)

bev_chin = chin_obj.modifiers.new(name="Bevel", type='BEVEL')
bev_chin.width = 0.002
bev_chin.segments = 3
setup_obj(chin_obj, dark_metal_mat)

# Small gold logo badge at chin center
bpy.ops.mesh.primitive_cube_add(
    size=1.0,
    location=(0, -panel_thick / 2.0 - 0.004, chin_z - 0.003)
)
logo_badge = bpy.context.active_object
logo_badge.scale = (0.035, 0.002, 0.006)
bpy.ops.object.transform_apply(scale=True)
setup_obj(logo_badge, gold_mat)

# ---------------------------------------------------------
# 4. BACK HOUSING & VESA / VENT DETAILS
# ---------------------------------------------------------
bump_h = screen_h * 0.48
bump_w = screen_w * 0.72
bump_d = 0.035
bump_z = ground_clearance + chin_h + (bump_h / 2.0)

bpy.ops.mesh.primitive_cube_add(
    size=1.0,
    location=(0, (panel_thick / 2.0) + (bump_d / 2.0), bump_z)
)
back_housing = bpy.context.active_object
back_housing.name = "TV_BackHousing"
back_housing.scale = (bump_w, bump_d, bump_h)
bpy.ops.object.transform_apply(scale=True)

bev_back = back_housing.modifiers.new(name="Bevel", type='BEVEL')
bev_back.width = 0.005
bev_back.segments = 4
setup_obj(back_housing, dark_metal_mat)

# VESA Mount Indentations
vesa_spacing = 0.2
vesa_positions = [
    (-vesa_spacing, bump_z - vesa_spacing),
    ( vesa_spacing, bump_z - vesa_spacing),
    (-vesa_spacing, bump_z + vesa_spacing),
    ( vesa_spacing, bump_z + vesa_spacing),
]
for vx, vz in vesa_positions:
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.006,
        depth=0.005,
        location=(vx, (panel_thick / 2.0) + bump_d + 0.001, vz),
        rotation=(math.radians(90), 0, 0)
    )
    hole = bpy.context.active_object
    setup_obj(hole, gold_mat)

# Ventilation slots on back enclosure
vent_count = 14
vent_start_x = -bump_w * 0.35
vent_step = (bump_w * 0.7) / (vent_count - 1)
for i in range(vent_count):
    vx = vent_start_x + (i * vent_step)
    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(vx, (panel_thick / 2.0) + (bump_d / 2.0), bump_z + (bump_h / 2.0) - 0.015)
    )
    vent = bpy.context.active_object
    vent.scale = (0.008, bump_d + 0.002, 0.004)
    bpy.ops.object.transform_apply(scale=True)
    setup_obj(vent, dark_metal_mat)

# ---------------------------------------------------------
# 5. T-SHAPED METALLIC FEET (Left & Right Corners)
# ---------------------------------------------------------
foot_x_offset = screen_w * 0.40
foot_front_len = 0.09    # Front arm length of T
foot_back_len = 0.14     # Rear arm length of T
foot_cross_w = 0.08      # Crossbar width of T
foot_bar_h = 0.010       # Base height

for side in [-1, 1]:
    fx = side * foot_x_offset

    # T-Foot Front Crossbar
    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(fx, -foot_front_len, foot_bar_h / 2.0)
    )
    crossbar = bpy.context.active_object
    crossbar.name = f"TV_Foot_Cross_{'L' if side < 0 else 'R'}"
    crossbar.scale = (foot_cross_w, 0.018, foot_bar_h)
    bpy.ops.object.transform_apply(scale=True)
    bev1 = crossbar.modifiers.new(name="Bevel", type='BEVEL')
    bev1.width = 0.002
    bev1.segments = 3
    setup_obj(crossbar, dark_metal_mat)

    # T-Foot Longitudinal Base Bar (connects front crossbar to back)
    base_center_y = (-foot_front_len + foot_back_len) / 2.0
    base_total_len = foot_front_len + foot_back_len
    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(fx, base_center_y, foot_bar_h / 2.0)
    )
    base_bar = bpy.context.active_object
    base_bar.name = f"TV_Foot_Base_{'L' if side < 0 else 'R'}"
    base_bar.scale = (0.018, base_total_len, foot_bar_h)
    bpy.ops.object.transform_apply(scale=True)
    bev2 = base_bar.modifiers.new(name="Bevel", type='BEVEL')
    bev2.width = 0.002
    bev2.segments = 3
    setup_obj(base_bar, dark_metal_mat)

    # Vertical Stem connecting T-foot to the TV chin
    stem_h = ground_clearance + chin_h * 0.4
    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(fx, -0.002, stem_h / 2.0 + 0.002)
    )
    stem = bpy.context.active_object
    stem.name = f"TV_Foot_Stem_{'L' if side < 0 else 'R'}"
    stem.scale = (0.016, 0.032, stem_h)
    bpy.ops.object.transform_apply(scale=True)
    bev3 = stem.modifiers.new(name="Bevel", type='BEVEL')
    bev3.width = 0.002
    bev3.segments = 3
    setup_obj(stem, dark_metal_mat)

    # Small metallic gold collar rim where foot meets TV bottom
    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(fx, -0.002, ground_clearance + 0.001)
    )
    accent = bpy.context.active_object
    accent.scale = (0.022, 0.038, 0.004)
    bpy.ops.object.transform_apply(scale=True)
    setup_obj(accent, gold_mat)

# ---------------------------------------------------------
# PRESENTATION ANGLE
# ---------------------------------------------------------
# Rotate slightly to showcase the display, thin profile, and gold bezel
tv_root.rotation_euler = (math.radians(1.5), 0.0, math.radians(-22.0))
tv_root.location = (0.0, 0.0, 0.0)
