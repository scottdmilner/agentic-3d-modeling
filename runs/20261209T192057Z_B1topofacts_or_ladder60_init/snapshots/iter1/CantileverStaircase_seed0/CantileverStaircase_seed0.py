import math
import bmesh
import bpy
from mathutils import Matrix, Vector

# -----------------------------------------------------------------------------
# Scene Cleanup
# -----------------------------------------------------------------------------
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

for collection in (
    bpy.data.objects,
    bpy.data.meshes,
    bpy.data.materials,
    bpy.data.lights,
    bpy.data.cameras,
):
    for item in list(collection):
        collection.remove(item)

# -----------------------------------------------------------------------------
# Material Definitions
# -----------------------------------------------------------------------------
def create_mat(name, color, metallic=0.0, roughness=0.5, transmission=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = metallic
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = roughness
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = transmission
        elif "Transmission" in bsdf.inputs:
            bsdf.inputs["Transmission"].default_value = transmission
    return mat


navy_mat = create_mat(
    "Navy_Blue_Tread",
    color=(0.01, 0.025, 0.075, 1.0),
    metallic=0.05,
    roughness=0.22,
)
metal_dark_mat = create_mat(
    "Dark_Structural_Steel",
    color=(0.03, 0.035, 0.045, 1.0),
    metallic=0.88,
    roughness=0.38,
)
chrome_mat = create_mat(
    "Stainless_Steel",
    color=(0.82, 0.84, 0.86, 1.0),
    metallic=0.96,
    roughness=0.12,
)
glass_mat = create_mat(
    "Balustrade_Glass",
    color=(0.88, 0.93, 0.96, 1.0),
    roughness=0.04,
    transmission=0.85,
)
led_mat = create_mat(
    "LED_Diffuser", color=(0.95, 0.97, 1.0, 1.0), roughness=0.1
)

# -----------------------------------------------------------------------------
# Helper Geometry Functions (Strict Quad Topology)
# -----------------------------------------------------------------------------
def add_box_to_bmesh(bm, x_range, y_range, z_range):
    """Adds a box using 6 quad faces."""
    x0, x1 = x_range
    y0, y1 = y_range
    z0, z1 = z_range

    v0 = bm.verts.new((x0, y0, z0))
    v1 = bm.verts.new((x1, y0, z0))
    v2 = bm.verts.new((x1, y1, z0))
    v3 = bm.verts.new((x0, y1, z0))
    v4 = bm.verts.new((x0, y0, z1))
    v5 = bm.verts.new((x1, y0, z1))
    v6 = bm.verts.new((x1, y1, z1))
    v7 = bm.verts.new((x0, y1, z1))

    bm.faces.new((v3, v2, v1, v0))
    bm.faces.new((v4, v5, v6, v7))
    bm.faces.new((v0, v1, v5, v4))
    bm.faces.new((v1, v2, v6, v5))
    bm.faces.new((v2, v3, v7, v6))
    bm.faces.new((v3, v0, v4, v7))


def add_quad_cylinder(bm, radius, length, center_pos, axis_rot_y=90, segments=16):
    """
    Creates a cylinder with 100% quad topology.
    Caps are filled with a quad grid rather than an N-gon or triangle fan.
    """
    if segments % 4 != 0:
        segments = 16

    z_half = length / 2.0
    r_in = radius * 0.45

    # Outer circle verts
    v_bot = []
    v_top = []
    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        v_bot.append(bm.verts.new((radius * cos_a, radius * sin_a, -z_half)))
        v_top.append(bm.verts.new((radius * cos_a, radius * sin_a, z_half)))

    # Inner quad grid verts for caps
    in_coords = [
        (r_in, r_in),
        (-r_in, r_in),
        (-r_in, -r_in),
        (r_in, -r_in),
    ]
    in_bot = [bm.verts.new((x, y, -z_half)) for x, y in in_coords]
    in_top = [bm.verts.new((x, y, z_half)) for x, y in in_coords]

    # Side quad faces
    for i in range(segments):
        i_next = (i + 1) % segments
        bm.faces.new((v_bot[i], v_bot[i_next], v_top[i_next], v_top[i]))

    # Quad caps topology
    if segments == 8:
        # Top cap (+Z)
        bm.faces.new((in_top[0], in_top[1], in_top[2], in_top[3]))
        bm.faces.new((v_top[0], v_top[1], v_top[2], in_top[0]))
        bm.faces.new((v_top[2], v_top[3], v_top[4], in_top[1]))
        bm.faces.new((v_top[4], v_top[5], v_top[6], in_top[2]))
        bm.faces.new((v_top[6], v_top[7], v_top[0], in_top[3]))

        # Bottom cap (-Z)
        bm.faces.new((in_bot[0], in_bot[3], in_bot[2], in_bot[1]))
        bm.faces.new((v_bot[0], in_bot[0], v_bot[2], v_bot[1]))
        bm.faces.new((v_bot[2], in_bot[1], v_bot[4], v_bot[3]))
        bm.faces.new((v_bot[4], in_bot[2], v_bot[6], v_bot[5]))
        bm.faces.new((v_bot[6], in_bot[3], v_bot[0], v_bot[7]))
    else:  # 16 segments
        # Top cap (+Z)
        bm.faces.new((in_top[0], in_top[1], in_top[2], in_top[3]))
        bm.faces.new((v_top[0], v_top[1], v_top[2], in_top[0]))
        bm.faces.new((v_top[2], v_top[3], v_top[4], in_top[0]))
        bm.faces.new((v_top[4], v_top[5], v_top[6], in_top[1]))
        bm.faces.new((v_top[6], v_top[7], v_top[8], in_top[1]))
        bm.faces.new((v_top[8], v_top[9], v_top[10], in_top[2]))
        bm.faces.new((v_top[10], v_top[11], v_top[12], in_top[2]))
        bm.faces.new((v_top[12], v_top[13], v_top[14], in_top[3]))
        bm.faces.new((v_top[14], v_top[15], v_top[0], in_top[3]))

        # Bottom cap (-Z)
        bm.faces.new((in_bot[0], in_bot[3], in_bot[2], in_bot[1]))
        bm.faces.new((v_bot[0], in_bot[0], v_bot[2], v_bot[1]))
        bm.faces.new((v_bot[2], in_bot[0], v_bot[4], v_bot[3]))
        bm.faces.new((v_bot[4], in_bot[1], v_bot[6], v_bot[5]))
        bm.faces.new((v_bot[6], in_bot[1], v_bot[8], v_bot[7]))
        bm.faces.new((v_bot[8], in_bot[2], v_bot[10], v_bot[9]))
        bm.faces.new((v_bot[10], in_bot[2], v_bot[12], v_bot[11]))
        bm.faces.new((v_bot[12], in_bot[3], v_bot[14], v_bot[13]))
        bm.faces.new((v_bot[14], in_bot[3], v_bot[0], v_bot[15]))

    # Transform all newly generated vertices
    all_new_verts = v_bot + v_top + in_bot + in_top

    if axis_rot_y != 0:
        rot_mat = Matrix.Rotation(math.radians(axis_rot_y), 4, "Y")
        for v in all_new_verts:
            v.co = rot_mat @ v.co

    trans_mat = Matrix.Translation(center_pos)
    for v in all_new_verts:
        v.co = trans_mat @ v.co

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


# -----------------------------------------------------------------------------
# Main Assembly Setup
# -----------------------------------------------------------------------------
root = bpy.data.objects.new("Cantilever_Staircase", None)
root.empty_display_type = "PLAIN_AXES"
bpy.context.scene.collection.objects.link(root)

NUM_STEPS = 14
STEP_WIDTH = 1.20
STEP_DEPTH = 0.31
STEP_THICKNESS = 0.08
RISER_HEIGHT = 0.175
RUN_DEPTH = 0.27

# -----------------------------------------------------------------------------
# 1. Build Floating Steps (Dark Navy Blue) & Details
# -----------------------------------------------------------------------------
for i in range(NUM_STEPS):
    y_center = i * RUN_DEPTH
    z_top = i * RISER_HEIGHT
    z_center = z_top - STEP_THICKNESS / 2.0

    # Main Tread Body
    tread_mesh = bpy.data.meshes.new(f"Tread_Mesh_{i}")
    bm_tread = bmesh.new()
    add_box_to_bmesh(
        bm_tread,
        (0.0, STEP_WIDTH),
        (y_center - STEP_DEPTH / 2.0, y_center + STEP_DEPTH / 2.0),
        (z_top - STEP_THICKNESS, z_top),
    )
    bm_tread.to_mesh(tread_mesh)
    bm_tread.free()

    tread_obj = bpy.data.objects.new(f"Step_Tread_{i+1:02d}", tread_mesh)
    tread_obj.data.materials.append(navy_mat)
    bev = tread_obj.modifiers.new(name="Bevel", type="BEVEL")
    bev.width = 0.005
    bev.segments = 3
    bpy.context.scene.collection.objects.link(tread_obj)
    tread_obj.parent = root

    # Under-Tread LED Strip
    led_mesh = bpy.data.meshes.new(f"LED_Mesh_{i}")
    bm_led = bmesh.new()
    add_box_to_bmesh(
        bm_led,
        (0.06, STEP_WIDTH - 0.06),
        (y_center + STEP_DEPTH / 2.0 - 0.05, y_center + STEP_DEPTH / 2.0 - 0.02),
        (z_top - STEP_THICKNESS - 0.005, z_top - STEP_THICKNESS),
    )
    bm_led.to_mesh(led_mesh)
    bm_led.free()

    led_obj = bpy.data.objects.new(f"LED_Strip_{i+1:02d}", led_mesh)
    led_obj.data.materials.append(led_mat)
    bpy.context.scene.collection.objects.link(led_obj)
    led_obj.parent = root

    # Wall Mounting Plate & Hex Bolts (Supported Wall Side, X=0)
    wall_mesh = bpy.data.meshes.new(f"Wall_Plate_Mesh_{i}")
    bm_wall = bmesh.new()
    add_box_to_bmesh(
        bm_wall,
        (-0.03, 0.002),
        (y_center - 0.11, y_center + 0.11),
        (z_center - 0.065, z_center + 0.065),
    )
    for dy in [-0.075, 0.075]:
        for dz in [-0.04, 0.04]:
            add_quad_cylinder(
                bm_wall,
                radius=0.009,
                length=0.012,
                center_pos=(-0.034, y_center + dy, z_center + dz),
                axis_rot_y=90,
                segments=8,
            )
    bm_wall.to_mesh(wall_mesh)
    bm_wall.free()

    wall_obj = bpy.data.objects.new(f"Wall_Mount_{i+1:02d}", wall_mesh)
    wall_obj.data.materials.append(metal_dark_mat)
    bpy.context.scene.collection.objects.link(wall_obj)
    wall_obj.parent = root

    # Glass Standoff Pins (Outer Floating Side, X=STEP_WIDTH)
    standoff_mesh = bpy.data.meshes.new(f"Standoffs_Mesh_{i}")
    bm_standoff = bmesh.new()
    for dy in [-0.09, 0.09]:
        pin_y = y_center + dy
        # Inner spacer cylinder
        add_quad_cylinder(
            bm_standoff,
            radius=0.018,
            length=0.04,
            center_pos=(STEP_WIDTH + 0.02, pin_y, z_center),
            axis_rot_y=90,
            segments=16,
        )
        # Outer cap disc
        add_quad_cylinder(
            bm_standoff,
            radius=0.024,
            length=0.012,
            center_pos=(STEP_WIDTH + 0.058, pin_y, z_center),
            axis_rot_y=90,
            segments=16,
        )
    bm_standoff.to_mesh(standoff_mesh)
    bm_standoff.free()

    standoff_obj = bpy.data.objects.new(f"Standoffs_{i+1:02d}", standoff_mesh)
    standoff_obj.data.materials.append(chrome_mat)
    bev = standoff_obj.modifiers.new(name="Bevel", type="BEVEL")
    bev.width = 0.001
    bev.segments = 2
    bpy.context.scene.collection.objects.link(standoff_obj)
    standoff_obj.parent = root

# -----------------------------------------------------------------------------
# 2. Hidden Structural Wall Stringer Beam
# -----------------------------------------------------------------------------
total_run = (NUM_STEPS - 1) * RUN_DEPTH
total_rise = (NUM_STEPS - 1) * RISER_HEIGHT
beam_length = math.sqrt(total_run**2 + total_rise**2) + 0.80
stair_angle = math.atan2(total_rise, total_run)

beam_mesh = bpy.data.meshes.new("Wall_Stringer_Mesh")
bm_beam = bmesh.new()
add_box_to_bmesh(
    bm_beam,
    (-0.08, -0.03),
    (-beam_length / 2.0, beam_length / 2.0),
    (-0.10, 0.10),
)
bm_beam.to_mesh(beam_mesh)
bm_beam.free()

stringer_obj = bpy.data.objects.new("Structural_Wall_Stringer", beam_mesh)
stringer_obj.data.materials.append(metal_dark_mat)
stringer_obj.location = (-0.02, total_run / 2.0, total_rise / 2.0 - 0.04)
stringer_obj.rotation_euler = (math.pi / 2.0 - stair_angle, 0, 0)
bpy.context.scene.collection.objects.link(stringer_obj)
stringer_obj.parent = root

# -----------------------------------------------------------------------------
# 3. Structural Glass Guardrail (Balustrade)
# -----------------------------------------------------------------------------
glass_mesh = bpy.data.meshes.new("Glass_Balustrade_Mesh")
bm_glass = bmesh.new()

y_start = -0.12
y_end = total_run + STEP_DEPTH / 2.0 + 0.12
z_b_start = -0.12
z_b_end = total_rise - 0.12
z_t_start = 0.95
z_t_end = total_rise + 0.95
x_g1 = STEP_WIDTH + 0.040
x_g2 = STEP_WIDTH + 0.052

v0 = bm_glass.verts.new((x_g1, y_start, z_b_start))
v1 = bm_glass.verts.new((x_g2, y_start, z_b_start))
v2 = bm_glass.verts.new((x_g2, y_end, z_b_end))
v3 = bm_glass.verts.new((x_g1, y_end, z_b_end))

v4 = bm_glass.verts.new((x_g1, y_start, z_t_start))
v5 = bm_glass.verts.new((x_g2, y_start, z_t_start))
v6 = bm_glass.verts.new((x_g2, y_end, z_t_end))
v7 = bm_glass.verts.new((x_g1, y_end, z_t_end))

bm_glass.faces.new((v3, v2, v1, v0))
bm_glass.faces.new((v4, v5, v6, v7))
bm_glass.faces.new((v0, v1, v5, v4))
bm_glass.faces.new((v1, v2, v6, v5))
bm_glass.faces.new((v2, v3, v7, v6))
bm_glass.faces.new((v3, v0, v4, v7))

bm_glass.to_mesh(glass_mesh)
bm_glass.free()

glass_obj = bpy.data.objects.new("Glass_Balustrade", glass_mesh)
glass_obj.data.materials.append(glass_mat)
bev = glass_obj.modifiers.new(name="Bevel", type="BEVEL")
bev.width = 0.002
bev.segments = 2
bpy.context.scene.collection.objects.link(glass_obj)
glass_obj.parent = root

# -----------------------------------------------------------------------------
# 4. Modern Stainless Steel Handrail & Mounting Brackets
# -----------------------------------------------------------------------------
rail_len = math.sqrt(total_run**2 + total_rise**2) + 0.50
rail_mesh = bpy.data.meshes.new("Handrail_Mesh")
bm_rail = bmesh.new()
add_quad_cylinder(
    bm_rail,
    radius=0.02,
    length=rail_len,
    center_pos=(0, 0, 0),
    axis_rot_y=0,
    segments=16,
)
bm_rail.to_mesh(rail_mesh)
bm_rail.free()

rail_obj = bpy.data.objects.new("Stainless_Handrail", rail_mesh)
rail_obj.data.materials.append(chrome_mat)
rail_obj.location = (
    STEP_WIDTH + 0.046,
    total_run / 2.0,
    total_rise / 2.0 + 0.98,
)
rail_obj.rotation_euler = (math.pi / 2.0 - stair_angle, 0, 0)
bev = rail_obj.modifiers.new(name="Bevel", type="BEVEL")
bev.width = 0.0015
bev.segments = 2
bpy.context.scene.collection.objects.link(rail_obj)
rail_obj.parent = root

# Handrail Brackets
bracket_indices = [1, 5, 9, 12]
for idx in bracket_indices:
    b_y = idx * RUN_DEPTH
    b_z = idx * RISER_HEIGHT + 0.95

    brack_mesh = bpy.data.meshes.new(f"Bracket_Mesh_{idx}")
    bm_b = bmesh.new()

    # Glass edge clamp box
    add_box_to_bmesh(
        bm_b,
        (STEP_WIDTH + 0.032, STEP_WIDTH + 0.060),
        (b_y - 0.025, b_y + 0.025),
        (b_z - 0.02, b_z + 0.01),
    )
    # Post up to handrail (quad cylinder)
    add_quad_cylinder(
        bm_b,
        radius=0.007,
        length=0.03,
        center_pos=(STEP_WIDTH + 0.046, b_y, b_z + 0.015),
        axis_rot_y=0,
        segments=8,
    )

    bm_b.to_mesh(brack_mesh)
    bm_b.free()

    brack_obj = bpy.data.objects.new(f"Handrail_Bracket_{idx}", brack_mesh)
    brack_obj.data.materials.append(chrome_mat)
    bpy.context.scene.collection.objects.link(brack_obj)
    brack_obj.parent = root
