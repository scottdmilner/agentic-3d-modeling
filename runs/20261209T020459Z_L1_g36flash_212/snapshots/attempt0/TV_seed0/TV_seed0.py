import bpy
import math

# Clear existing objects in the scene
if bpy.context.object:
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

# Remove orphan meshes and materials to keep scene clean
for mesh in bpy.data.meshes:
    bpy.data.meshes.remove(mesh)
for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

# ---------------------------------------------------------
# MATERIALS SETUP
# ---------------------------------------------------------

def create_gold_bezel_mat():
    mat = bpy.data.materials.new(name="GoldBezel")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.85, 0.68, 0.35, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.95
        bsdf.inputs['Roughness'].default_value = 0.2
    return mat

def create_dark_metal_mat():
    mat = bpy.data.materials.new(name="DarkMetal")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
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

    # Create procedural artwork texture nodes
    tex_coord = nodes.new('ShaderNodeTexCoord')
    mapping = nodes.new('ShaderNodeMapping')
    mapping.inputs['Scale'].default_value = (1.6, 1.0, 1.0)

    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 3.2
    noise.inputs['Detail'].default_value = 5.0
    noise.inputs['Roughness'].default_value = 0.4
    noise.inputs['Distortion'].default_value = 1.8

    voronoi = nodes.new('ShaderNodeTexVoronoi')
    voronoi.inputs['Scale'].default_value = 2.2
    voronoi.feature = 'F1'
    voronoi.distance_metric = 'SMOOTH_VORONOI'

    # Color Ramp for Pink & Mauve palette
    ramp = nodes.new('ShaderNodeValToRGB')
    elements = ramp.color_ramp.elements
    
    # 0: Deep Plum / Mauve
    elements[0].position = 0.0
    elements[0].color = (0.18, 0.04, 0.15, 1.0)
    
    # 1: Rich Mauve
    e1 = elements.new(0.32)
    e1.color = (0.58, 0.18, 0.42, 1.0)
    
    # 2: Vibrant Pink
    e2 = elements.new(0.62)
    e2.color = (0.92, 0.35, 0.62, 1.0)
    
    # 3: Soft Pastel Pink / Cream
    elements[-1].position = 1.0
    elements[-1].color = (0.96, 0.82, 0.88, 1.0)

    emission = nodes.new('ShaderNodeEmission')
    emission.inputs['Strength'].default_value = 1.2

    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = (0.01, 0.01, 0.01, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.04  # Glossy screen glass

    mix_shader = nodes.new('ShaderNodeMixShader')
    mix_shader.inputs['Factor'].default_value = 0.72  # Blend emission with glass reflections

    output = nodes.new('ShaderNodeOutputMaterial')

    # Connect nodes
    links.new(tex_coord.outputs['Generated'], mapping.inputs['Vector'])
    links.new(mapping.outputs['Vector'], noise.inputs['Vector'])
    links.new(noise.outputs['Fac'], voronoi.inputs['Vector'])
    links.new(voronoi.outputs['Distance'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], emission.inputs['Color'])

    links.new(bsdf.outputs['BSDF'], mix_shader.inputs[1])
    links.new(emission.outputs['Emission'], mix_shader.inputs[2])
    links.new(mix_shader.outputs['Shader'], output.inputs['Surface'])

    return mat

gold_mat = create_gold_bezel_mat()
dark_metal_mat = create_dark_metal_mat()
screen_mat = create_abstract_screen_mat()

# ---------------------------------------------------------
# PARAMETERS (Modern 65" TV Proportions)
# ---------------------------------------------------------
screen_w = 1.44       # Width
screen_h = 0.81       # Height
panel_thick = 0.012   # Very thin main panel thickness
chin_h = 0.028        # Dark bottom strip height
bezel_w = 0.006       # Slim gold bezel width
ground_clearance = 0.045
center_z = ground_clearance + chin_h + (screen_h / 2.0)

# Main parent collection/empty object
tv_root = bpy.data.objects.new("TV_Assembly", None)
bpy.context.scene.collection.objects.link(tv_root)

# Helper function to assign material and parent
def setup_obj(obj, mat, parent=tv_root):
    bpy.context.scene.collection.objects.link(obj)
    if mat:
        obj.data.materials.append(mat)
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

# Assign Screen Material to front face, Dark Metal to back/sides
screen_mesh = screen_obj.data
screen_obj.data.materials.append(screen_mat)
screen_obj.data.materials.append(dark_metal_mat)

for poly in screen_mesh.polygons:
    # Front facing polygon (-Y direction) gets artwork
    if poly.normal.y < -0.5:
        poly.material_index = 0
    else:
        poly.material_index = 1

screen_obj.parent = tv_root

# ---------------------------------------------------------
# 2. SLIM METALLIC GOLD BEZEL (Top, Left, Right)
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

# Add fine gold lip along the front edge
bpy.ops.mesh.primitive_cube_add(
    size=1.0,
    location=(0, -panel_thick / 2.0 - 0.001, center_z + (screen_h / 2.0) + bezel_w/2.0)
)
lip_top = bpy.context.active_object
lip_top.scale = (screen_w + (bezel_w * 2.0), 0.003, bezel_w)
bpy.ops.object.transform_apply(scale=True)
setup_obj(lip_top, gold_mat)

# ---------------------------------------------------------
# 3. DARK METALLIC BOTTOM CHIN STRIP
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

# Subtle bevel for chin
bev = chin_obj.modifiers.new(name="Bevel", type='BEVEL')
bev.width = 0.002
bev.segments = 3
setup_obj(chin_obj, dark_metal_mat)

# Small gold accent badge in bottom center
bpy.ops.mesh.primitive_cube_add(
    size=1.0,
    location=(0, -panel_thick / 2.0 - 0.004, chin_z - 0.004)
)
logo_badge = bpy.context.active_object
logo_badge.scale = (0.035, 0.002, 0.006)
bpy.ops.object.transform_apply(scale=True)
setup_obj(logo_badge, gold_mat)

# ---------------------------------------------------------
# 4. LOWER BACK HOUSING & DETAILS (Electronics Enclosure)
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

# VESA Mount holes (4 indentations on back)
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

# Ventilation slots along top of back housing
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
# 5. T-SHAPED METALLIC FEET (Left & Right)
# ---------------------------------------------------------
foot_x_offset = screen_w * 0.38
foot_depth = 0.22      # Front-to-back length of foot base
foot_bar_w = 0.022     # Width of the foot bar
foot_bar_h = 0.012     # Height of the floor bar

for side in [-1, 1]:
    fx = side * foot_x_offset

    # Horizontal floor bar of the T-foot
    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(fx, -0.015, foot_bar_h / 2.0)
    )
    foot_base = bpy.context.active_object
    foot_base.name = f"TV_Foot_Base_{'L' if side < 0 else 'R'}"
    foot_base.scale = (foot_bar_w, foot_depth, foot_bar_h)
    bpy.ops.object.transform_apply(scale=True)

    bev_foot = foot_base.modifiers.new(name="Bevel", type='BEVEL')
    bev_foot.width = 0.002
    bev_foot.segments = 3
    setup_obj(foot_base, dark_metal_mat)

    # Vertical / Angled stem connecting foot to TV body
    stem_h = ground_clearance + chin_h * 0.5
    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(fx, -0.005, stem_h / 2.0 + 0.004)
    )
    foot_stem = bpy.context.active_object
    foot_stem.name = f"TV_Foot_Stem_{'L' if side < 0 else 'R'}"
    foot_stem.scale = (foot_bar_w * 0.85, 0.035, stem_h)
    bpy.ops.object.transform_apply(scale=True)

    bev_stem = foot_stem.modifiers.new(name="Bevel", type='BEVEL')
    bev_stem.width = 0.002
    bev_stem.segments = 3
    setup_obj(foot_stem, dark_metal_mat)

    # Gold accent ring at stand attachment point
    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(fx, -0.005, ground_clearance + 0.002)
    )
    accent = bpy.context.active_object
    accent.scale = (foot_bar_w * 0.9, 0.038, 0.004)
    bpy.ops.object.transform_apply(scale=True)
    setup_obj(accent, gold_mat)

# ---------------------------------------------------------
# PRESENTATION ANGLE
# ---------------------------------------------------------
# Rotate the entire assembly to showcase the thin profile,
# sleek gold bezel, and abstract display from a stylish angle.
tv_root.rotation_euler = (math.radians(1.5), 0.0, math.radians(-22.0))
tv_root.location = (0.0, 0.0, 0.0)
