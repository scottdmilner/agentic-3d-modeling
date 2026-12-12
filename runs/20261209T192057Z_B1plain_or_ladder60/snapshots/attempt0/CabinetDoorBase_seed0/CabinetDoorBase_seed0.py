import math
import bmesh
import bpy


def lerp(a, b, t):
    return a + (b - a) * t


# Clear all existing scene objects and meshes
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

# ------------------------------------------------------------------------------
# 1. Geometry Construction: Tall, Narrow Cabinet Door with Vertical Edge Detailing
# ------------------------------------------------------------------------------

# Profile cross-section in X-Y plane (Door width = 380mm, Thickness = 21mm)
# Features front face stepped shadow gaps, micro V-carves, edge chamfers
base_profile = [
    # --- Right Side (Front Face Detailing) ---
    (0.000, 0.0105),
    (0.145, 0.0105),   # Main central slab face
    (0.146, 0.0097),   # Micro V-groove start
    (0.147, 0.0097),   # V-groove bottom (0.8mm deep)
    (0.148, 0.0105),   # V-groove end
    (0.156, 0.0105),   # Intermediate bead flat
    (0.157, 0.0080),   # Shadow channel inner wall (2.5mm deep)
    (0.160, 0.0080),   # Shadow channel floor (3mm wide)
    (0.161, 0.0105),   # Shadow channel outer wall
    (0.178, 0.0105),   # Outer edge molding flat
    (0.187, 0.0105),   # Front corner chamfer start
    (0.190, 0.0075),   # Outer side face upper
    (0.190, -0.0085),  # Outer side face lower
    (0.188, -0.0105),  # Rear chamfer corner
    (0.000, -0.0105),  # Rear face center
    # --- Left Side (Symmetrical Mirror) ---
    (-0.188, -0.0105),
    (-0.190, -0.0085),
    (-0.190, 0.0075),
    (-0.187, 0.0105),
    (-0.178, 0.0105),
    (-0.161, 0.0105),
    (-0.160, 0.0080),
    (-0.157, 0.0080),
    (-0.156, 0.0105),
    (-0.148, 0.0105),
    (-0.147, 0.0097),
    (-0.146, 0.0097),
    (-0.145, 0.0105),
]

# Height sections for extrusion (Total door height = 1.22m)
z_levels = [0.000, 0.003, 1.150, 1.185, 1.217, 1.220]
num_pts = len(base_profile)

mesh_data = bpy.data.meshes.new("CabinetDoorMesh")
door_obj = bpy.data.objects.new("CabinetDoorPanel", mesh_data)
bpy.context.collection.objects.link(door_obj)

bm = bmesh.new()
ring_verts = []

for i, z in enumerate(z_levels):
    level_verts = []
    for j, (x, y) in enumerate(base_profile):
        curr_x = x
        curr_y = y

        # Subtle bottom edge easing
        if i == 0:
            curr_x *= 0.993
            curr_y += -0.0012 if curr_y > 0 else 0.0012

        # Integrated J-pull finger scoop on upper rear face (for hand grip)
        if j in [12, 13, 14, 15, 16, 17]:
            if i == 3:
                curr_y = lerp(curr_y, -0.001, 0.55)
            elif i == 4:
                curr_y = lerp(curr_y, 0.002, 0.85)
            elif i == 5:
                curr_y = lerp(curr_y, 0.001, 0.80)

        # Top edge easing
        if i == 5:
            curr_x *= 0.993

        v = bm.verts.new((curr_x, curr_y, z))
        level_verts.append(v)

    ring_verts.append(level_verts)

# Construct quad faces along the vertical shaft
for i in range(len(z_levels) - 1):
    r1 = ring_verts[i]
    r2 = ring_verts[i + 1]
    for j in range(num_pts):
        j_next = (j + 1) % num_pts
        bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

# Fill top and bottom end caps
bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if len(e.link_faces) == 1])

bm.to_mesh(mesh_data)
bm.free()

# ------------------------------------------------------------------------------
# 2. Add Rear Concealed Hinge Pockets (Booleans)
# ------------------------------------------------------------------------------

cutters = []
hinge_z_positions = [0.15, 0.98]
hinge_x = -0.14  # Standard offset on rear side

for z_pos in hinge_z_positions:
    # 35mm diameter European cup hinge pocket
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.0175,
        depth=0.016,
        vertices=32,
        location=(hinge_x, -0.0105 + 0.006, z_pos),
        rotation=(math.radians(90), 0, 0),
    )
    cutters.append(bpy.context.active_object)

    # Screw mounting hole 1
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.0025,
        depth=0.012,
        vertices=16,
        location=(hinge_x, -0.0105 + 0.004, z_pos + 0.0225),
        rotation=(math.radians(90), 0, 0),
    )
    cutters.append(bpy.context.active_object)

    # Screw mounting hole 2
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.0025,
        depth=0.012,
        vertices=16,
        location=(hinge_x, -0.0105 + 0.004, z_pos - 0.0225),
        rotation=(math.radians(90), 0, 0),
    )
    cutters.append(bpy.context.active_object)

# Combine cutters into a single object
bpy.ops.object.select_all(action="DESELECT")
for c in cutters:
    c.select_set(True)
bpy.context.view_layer.objects.active = cutters[0]
bpy.ops.object.join()
cutter_combined = bpy.context.active_object

# Apply Boolean Difference to door
bool_mod = door_obj.modifiers.new(name="HingeCutouts", type="BOOLEAN")
bool_mod.object = cutter_combined
bool_mod.operation = "DIFFERENCE"
bpy.context.view_layer.objects.active = door_obj
bpy.ops.object.modifier_apply(modifier=bool_mod.name)

# Cleanup cutter geometry
bpy.data.objects.remove(cutter_combined, do_unlink=True)

# ------------------------------------------------------------------------------
# 3. Smooth Shading & Bevel Refinement
# ------------------------------------------------------------------------------

bpy.ops.object.select_all(action="DESELECT")
door_obj.select_set(True)
bpy.context.view_layer.objects.active = door_obj

# Enable Smooth Shading
bpy.ops.object.shade_smooth()

# Add subtle Bevel modifier to catch rim highlights
bevel_mod = door_obj.modifiers.new(name="Bevel", type="BEVEL")
bevel_mod.width = 0.0008
bevel_mod.segments = 2
bevel_mod.limit_method = "ANGLE"
bevel_mod.angle_limit = math.radians(35)

# ------------------------------------------------------------------------------
# 4. Procedural Light Wood-Grain Material Setup
# ------------------------------------------------------------------------------

mat = bpy.data.materials.new(name="LightWoodGrain")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

# Output & Principled BSDF
node_output = nodes.new(type="ShaderNodeOutputMaterial")
node_output.location = (800, 0)

node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
node_bsdf.location = (500, 0)
links.new(node_bsdf.outputs["BSDF"], node_output.inputs["Surface"])

# Texture Coordinates & Mapping
node_tex_coord = nodes.new(type="ShaderNodeTexCoord")
node_tex_coord.location = (-800, 0)

node_mapping = nodes.new(type="ShaderNodeMapping")
node_mapping.location = (-600, 0)
node_mapping.inputs["Scale"].default_value = (12.0, 12.0, 1.2)
links.new(node_tex_coord.outputs["Object"], node_mapping.inputs["Vector"])

# Wave Texture for Wood Grain Lines
node_wave = nodes.new(type="ShaderNodeTexWave")
node_wave.location = (-350, 150)
node_wave.wave_type = "RINGS"
node_wave.rings_direction = "Z"
node_wave.inputs["Scale"].default_value = 4.8
node_wave.inputs["Distortion"].default_value = 2.4
node_wave.inputs["Detail"].default_value = 4.0
links.new(node_mapping.outputs["Vector"], node_wave.inputs["Vector"])

# ColorRamp for Light Ash / Natural Birch Tones
node_ramp = nodes.new(type="ShaderNodeValToRGB")
node_ramp.location = (-50, 150)
elements = node_ramp.color_ramp.elements
elements[0].position = 0.0
elements[0].color = (0.88, 0.79, 0.68, 1.0)  # Light birch base
elements[1].position = 0.68
elements[1].color = (0.78, 0.65, 0.51, 1.0)  # Soft warm grain tone
elem_extra = node_ramp.color_ramp.elements.new(0.92)
elem_extra.color = (0.62, 0.48, 0.35, 1.0)  # Thin dark fiber accent

links.new(node_wave.outputs["Color"], node_ramp.inputs["Fac"])
links.new(node_ramp.outputs["Color"], node_bsdf.inputs["Base Color"])

# Material Roughness
node_bsdf.inputs["Roughness"].default_value = 0.38

# Bump Map for Tactile Wood Grain
node_bump = nodes.new(type="ShaderNodeBump")
node_bump.location = (250, -200)
node_bump.inputs["Strength"].default_value = 0.06
node_bump.inputs["Distance"].default_value = 0.002
links.new(node_wave.outputs["Factor"], node_bump.inputs["Height"])
links.new(node_bump.outputs["Normal"], node_bsdf.inputs["Normal"])

# Assign Material
door_obj.data.materials.append(mat)

# ------------------------------------------------------------------------------
# 5. Position in Three-Quarter Perspective View
# ------------------------------------------------------------------------------

# Center object origin at base and apply a dynamic 3/4 perspective rotation
door_obj.location = (0, 0, 0)
door_obj.rotation_euler = (math.radians(8), math.radians(-14), math.radians(28))
