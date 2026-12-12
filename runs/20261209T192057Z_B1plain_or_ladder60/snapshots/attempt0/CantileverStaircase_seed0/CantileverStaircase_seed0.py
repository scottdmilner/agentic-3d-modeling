import bpy
import bmesh
import math
from mathutils import Vector, Euler, Matrix

# -----------------------------------------------------------------------------
# 1. SCENE CLEANUP
# -----------------------------------------------------------------------------
def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.curves):
        for item in block:
            block.remove(item)

clear_scene()

# -----------------------------------------------------------------------------
# 2. MATERIAL CREATION (Blender 5.0 Compatible)
# -----------------------------------------------------------------------------
def create_material(name, color=(1, 1, 1, 1), metallic=0.0, roughness=0.5, transmission=0.0, emission_color=(0, 0, 0, 1), emission_strength=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()

    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    mat.node_tree.links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

    # Helper function to set BSDF socket values safely across API variations
    def set_socket(name_options, value):
        for opt in name_options:
            if opt in node_bsdf.inputs:
                node_bsdf.inputs[opt].default_value = value
                return

    set_socket(['Base Color', 'BaseColor'], color)
    set_socket(['Metallic'], metallic)
    set_socket(['Roughness'], roughness)
    set_socket(['Transmission Weight', 'Transmission'], transmission)
    
    if emission_strength > 0.0:
        set_socket(['Emission Color', 'Emission'], emission_color)
        set_socket(['Emission Strength'], emission_strength)

    return mat

# Materials
mat_navy = create_material(
    name="Navy_Blue_Lacquer",
    color=(0.012, 0.025, 0.08, 1.0), # Deep rich dark navy blue
    metallic=0.1,
    roughness=0.25
)

mat_dark_steel = create_material(
    name="Dark_Steel_Wall_Plate",
    color=(0.05, 0.05, 0.06, 1.0),
    metallic=0.9,
    roughness=0.35
)

mat_stainless = create_material(
    name="Brushed_Stainless_Steel",
    color=(0.7, 0.72, 0.75, 1.0),
    metallic=0.95,
    roughness=0.18
)

mat_glass = create_material(
    name="Tempered_Glass_Railing",
    color=(0.92, 0.96, 0.98, 1.0),
    metallic=0.0,
    roughness=0.05,
    transmission=0.92
)

mat_led = create_material(
    name="Warm_LED_Strip",
    color=(1.0, 0.9, 0.75, 1.0),
    emission_color=(1.0, 0.85, 0.65, 1.0),
    emission_strength=6.0
)

# -----------------------------------------------------------------------------
# 3. PARAMETERS FOR CANTILEVER STAIRCASE
# -----------------------------------------------------------------------------
NUM_STEPS = 14
STEP_WIDTH = 1.15       # Cantilevered length (X axis)
STEP_DEPTH = 0.30       # Y axis
STEP_THICKNESS = 0.08   # Z axis
STEP_RISE = 0.18        # Height difference between steps
STEP_RUN = 0.27         # Horizontal offset per step (overlapping slightly)

WALL_SIDE_X = -STEP_WIDTH / 2.0
OUTER_SIDE_X = STEP_WIDTH / 2.0

# -----------------------------------------------------------------------------
# 4. STEP MESH GENERATION (WITH RECESSED LED STRIP)
# -----------------------------------------------------------------------------
def build_step_mesh():
    mesh = bpy.data.meshes.new("Step_Mesh")
    bm = bmesh.new()

    # Base box dimensions
    dx = STEP_WIDTH / 2.0
    dy = STEP_DEPTH / 2.0
    dz = STEP_THICKNESS / 2.0

    # Recess LED channel configuration on the underside (-Z)
    channel_depth = 0.012
    channel_inset_y = 0.04
    channel_start_x = -dx + 0.05
    channel_end_x = dx - 0.05

    # Vertices for top block and bottom structure
    v1 = bm.verts.new((-dx, -dy, dz))
    v2 = bm.verts.new(( dx, -dy, dz))
    v3 = bm.verts.new(( dx,  dy, dz))
    v4 = bm.verts.new((-dx,  dy, dz))

    v5 = bm.verts.new((-dx, -dy, -dz))
    v6 = bm.verts.new(( dx, -dy, -dz))
    v7 = bm.verts.new(( dx,  dy, -dz))
    v8 = bm.verts.new((-dx,  dy, -dz))

    # Outer faces
    bm.faces.new((v1, v2, v3, v4)) # Top
    bm.faces.new((v1, v5, v6, v2)) # Front (-Y)
    bm.faces.new((v2, v6, v7, v3)) # Right (+X)
    bm.faces.new((v3, v7, v8, v4)) # Back (+Y)
    bm.faces.new((v4, v8, v5, v1)) # Left (-X)

    # Bottom face with recessed channel
    # Create bottom outer ring vertices
    v5_in = bm.verts.new((channel_start_x, -dy + channel_inset_y, -dz))
    v6_in = bm.verts.new((channel_end_x,   -dy + channel_inset_y, -dz))
    v7_in = bm.verts.new((channel_end_x,   dy - channel_inset_y, -dz))
    v8_in = bm.verts.new((channel_start_x,  dy - channel_inset_y, -dz))

    # Inner recessed top vertices
    v5_rec = bm.verts.new((channel_start_x, -dy + channel_inset_y, -dz + channel_depth))
    v6_rec = bm.verts.new((channel_end_x,   -dy + channel_inset_y, -dz + channel_depth))
    v7_rec = bm.verts.new((channel_end_x,   dy - channel_inset_y, -dz + channel_depth))
    v8_rec = bm.verts.new((channel_start_x,  dy - channel_inset_y, -dz + channel_depth))

    # Bottom surround faces
    bm.faces.new((v5, v6, v6_in, v5_in))
    bm.faces.new((v6, v7, v7_in, v6_in))
    bm.faces.new((v7, v8, v8_in, v7_in))
    bm.faces.new((v8, v5, v5_in, v8_in))

    # Channel walls
    bm.faces.new((v5_in, v6_in, v6_rec, v5_rec))
    bm.faces.new((v6_in, v7_in, v7_rec, v6_rec))
    bm.faces.new((v7_in, v8_in, v8_rec, v7_rec))
    bm.faces.new((v8_in, v5_in, v5_rec, v8_rec))

    # LED Recess Ceiling (Emissive face)
    led_face = bm.faces.new((v5_rec, v8_rec, v7_rec, v6_rec))
    led_face.material_index = 1

    bm.to_mesh(mesh)
    bm.free()

    return mesh

step_mesh_data = build_step_mesh()

# Group for hierarchy organization
stairs_collection = bpy.data.collections.new("Cantilever_Staircase")
bpy.context.scene.collection.children.link(stairs_collection)

# -----------------------------------------------------------------------------
# 5. INSTANTIATE STEPS & MOUNTING BRACKETS
# -----------------------------------------------------------------------------
step_objects = []

for i in range(NUM_STEPS):
    y_pos = i * STEP_RUN
    z_pos = i * STEP_RISE
    
    # Create Step Object
    step_obj = bpy.data.objects.new(f"Step_{i+1:02d}", step_mesh_data)
    step_obj.location = (0, y_pos, z_pos)
    stairs_collection.objects.link(step_obj)
    
    # Assign Materials (0: Navy Blue, 1: LED)
    step_obj.data.materials.append(mat_navy)
    step_obj.data.materials.append(mat_led)
    
    # Add Bevel Modifier for clean architectural edges
    bevel_mod = step_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.003
    bevel_mod.segments = 3
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(40)
    
    step_objects.append(step_obj)

    # Steel Anchoring Bracket (Embedded in Wall side)
    bpy.ops.mesh.primitive_cube_add(
        size=1.0, 
        location=(WALL_SIDE_X - 0.02, y_pos, z_pos)
    )
    bracket = bpy.context.active_object
    bracket.name = f"Wall_Anchor_{i+1:02d}"
    bracket.scale = (0.06, STEP_DEPTH * 0.7, STEP_THICKNESS * 1.4)
    bracket.data.materials.append(mat_dark_steel)
    stairs_collection.objects.link(bracket)
    bpy.context.scene.collection.objects.unlink(bracket)

# -----------------------------------------------------------------------------
# 6. STRUCTURAL WALL MOUNTING BEAM / PLATE (HIDDEN STRINGER EFFECT)
# -----------------------------------------------------------------------------
start_y = -STEP_DEPTH / 2.0
end_y = (NUM_STEPS - 1) * STEP_RUN + STEP_DEPTH / 2.0
start_z = -STEP_THICKNESS
end_z = (NUM_STEPS - 1) * STEP_RISE + STEP_THICKNESS

# Continuous Steel Wall Stringer Plate
bpy.ops.mesh.primitive_cube_add(size=1.0)
stringer = bpy.context.active_object
stringer.name = "Wall_Structural_Stringer"
stringer.data.materials.append(mat_dark_steel)

# Position and orient along incline
mid_y = (start_y + end_y) / 2.0
mid_z = (start_z + end_z) / 2.0
span_y = end_y - start_y
span_z = end_z - start_z
length = math.sqrt(span_y**2 + span_z**2) + 0.3
angle = math.atan2(span_z, span_y)

stringer.location = (WALL_SIDE_X - 0.051, mid_y, mid_z)
stringer.rotation_euler = (angle, 0, 0)
stringer.scale = (0.02, length, 0.35)
stairs_collection.objects.link(stringer)
bpy.context.scene.collection.objects.unlink(stringer)

# -----------------------------------------------------------------------------
# 7. GLASS GUARDRAIL & STAINLESS HARDWARE (UNSUPPORTED EDGE DETAILS)
# -----------------------------------------------------------------------------
GLASS_OFFSET_X = OUTER_SIDE_X + 0.04
GLASS_HEIGHT = 1.05
GLASS_THICKNESS = 0.015

# Standoff Hardware Pin (Attaches floating steps to glass panel)
def build_standoff_pin(x, y, z):
    # Steel Pin Cylinder
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.02,
        depth=0.045,
        rotation=(0, math.radians(90), 0),
        location=(x, y, z)
    )
    pin = bpy.context.active_object
    pin.name = "Glass_Standoff_Pin"
    pin.data.materials.append(mat_stainless)
    
    # Smooth shading
    for poly in pin.data.polygons:
        poly.use_smooth = True
        
    stairs_collection.objects.link(pin)
    bpy.context.scene.collection.objects.unlink(pin)

# Generate Standoff Pins (2 per step for rigid structural modern design)
for i in range(NUM_STEPS):
    y_p = i * STEP_RUN
    z_p = i * STEP_RISE
    build_standoff_pin(OUTER_SIDE_X + 0.02, y_p - STEP_DEPTH * 0.22, z_p)
    build_standoff_pin(OUTER_SIDE_X + 0.02, y_p + STEP_DEPTH * 0.22, z_p)

# Glass Panel Creation (Slanted Parallelogram matching stair slope)
mesh_glass = bpy.data.meshes.new("Glass_Panel_Mesh")
bm_g = bmesh.new()

g_x = GLASS_THICKNESS / 2.0
p1_y = start_y - 0.05
p1_z = start_z + 0.05
p2_y = end_y + 0.05
p2_z = end_z + 0.05

# Front & back vertical extensions for clean architectural glass cut
v_g1 = bm_g.verts.new((-g_x, p1_y, p1_z))
v_g2 = bm_g.verts.new(( g_x, p1_y, p1_z))
v_g3 = bm_g.verts.new(( g_x, p2_y, p2_z))
v_g4 = bm_g.verts.new((-g_x, p2_y, p2_z))

v_g5 = bm_g.verts.new((-g_x, p1_y, p1_z + GLASS_HEIGHT))
v_g6 = bm_g.verts.new(( g_x, p1_y, p1_z + GLASS_HEIGHT))
v_g7 = bm_g.verts.new(( g_x, p2_y, p2_z + GLASS_HEIGHT))
v_g8 = bm_g.verts.new((-g_x, p2_y, p2_z + GLASS_HEIGHT))

# Construct glass volume faces
bm_g.faces.new((v_g1, v_g2, v_g3, v_g4)) # Bottom
bm_g.faces.new((v_g5, v_g8, v_g7, v_g6)) # Top
bm_g.faces.new((v_g1, v_g5, v_g6, v_g2)) # Front
bm_g.faces.new((v_g2, v_g6, v_g7, v_g3)) # Outer side
bm_g.faces.new((v_g3, v_g7, v_g8, v_g4)) # Back
bm_g.faces.new((v_g4, v_g8, v_g5, v_g1)) # Inner side

bm_g.to_mesh(mesh_glass)
bm_g.free()

glass_obj = bpy.data.objects.new("Glass_Railing_Panel", mesh_glass)
glass_obj.location = (GLASS_OFFSET_X, 0, 0)
glass_obj.data.materials.append(mat_glass)
stairs_collection.objects.link(glass_obj)

# Add subtle bevel to glass edges
mod_gb = glass_obj.modifiers.new(name="Glass_Bevel", type='BEVEL')
mod_gb.width = 0.002
mod_gb.segments = 2

# -----------------------------------------------------------------------------
# 8. MINIMALIST STAINLESS STEEL HANDRAIL (TOP CAP CHANNEL)
# -----------------------------------------------------------------------------
handrail_curve = bpy.data.curves.new(name="Handrail_Path", type='CURVE')
handrail_curve.dimensions = '3D'
handrail_curve.bevel_depth = 0.02
handrail_curve.bevel_resolution = 4

spline = handrail_curve.splines.new('POLY')
spline.points.add(1) # Start with 2 points

start_hr = Vector((GLASS_OFFSET_X, p1_y - 0.02, p1_z + GLASS_HEIGHT))
end_hr   = Vector((GLASS_OFFSET_X, p2_y + 0.02, p2_z + GLASS_HEIGHT))

spline.points[0].co = (start_hr.x, start_hr.y, start_hr.z, 1.0)
spline.points[1].co = (end_hr.x, end_hr.y, end_hr.z, 1.0)

handrail_obj = bpy.data.objects.new("Stainless_Handrail", handrail_curve)
handrail_obj.data.materials.append(mat_stainless)
stairs_collection.objects.link(handrail_obj)

# -----------------------------------------------------------------------------
# 9. SMOOTH SHADING & FINAL CLEANUP
# -----------------------------------------------------------------------------
for obj in stairs_collection.objects:
    if obj.type == 'MESH':
        for poly in obj.data.polygons:
            poly.use_smooth = True

# Clear any lingering selections
bpy.ops.object.select_all(action='DESELECT')