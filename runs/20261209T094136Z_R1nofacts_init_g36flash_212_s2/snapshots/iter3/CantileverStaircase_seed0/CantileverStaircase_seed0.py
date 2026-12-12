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
    color=(0.01, 0.025, 0.085, 1.0),
    metallic=0.05,
    roughness=0.22,
)
wall_mat = create_mat(
    "Architectural_Wall",
    color=(0.07, 0.08, 0.095, 1.0),
    metallic=0.0,
    roughness=0.60,
)
metal_dark_mat = create_mat(
    "Dark_Structural_Steel",
    color=(0.03, 0.035, 0.04, 1.0),
    metallic=0.88,
    roughness=0.35,
)
chrome_mat = create_mat(
    "Stainless_Steel",
    color=(0.82, 0.84, 0.86, 1.0),
    metallic=0.95,
    roughness=0.12,
)
glass_mat = create_mat(
    "Balustrade_Glass",
    color=(0.88, 0.93, 0.96, 1.0),
    roughness=0.04,
    transmission=0.85,
)
led_mat = create_mat(
    "LED_Diffuser",
    color=(0.95, 0.97, 1.0, 1.0),
    roughness=0.1,
)

# -----------------------------------------------------------------------------
# Helper Geometry Functions
# -----------------------------------------------------------------------------
def add_box_to_bmesh(bm, x_range, y_range, z_range):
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


def add_cylinder_to_bmesh(
    bm, radius, length, center_pos, axis_rot_y=90, axis_rot_x=0, segments=16
):
    verts_before = set(bm.verts)
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=length,
    )
    new_verts = [v for v in bm.verts if v not in verts_before]

    if axis_rot_y != 0:
        rot_mat_y = Matrix.Rotation(math.radians(axis_rot_y), 4, "Y")
        bmesh.ops.transform(bm, matrix=rot_mat_y, verts=new_verts)
    if axis_rot_x != 0:
        rot_mat_x = Matrix.Rotation(math.radians(axis_rot_x), 4, "X")
        bmesh.ops.transform(bm, matrix=rot_mat_x, verts=new_verts)

    trans_mat = Matrix.Translation(center_pos)
    bmesh.ops.transform(bm, matrix=trans_mat, verts=new_verts)


# -----------------------------------------------------------------------------
# Main Assembly Setup
# -----------------------------------------------------------------------------
root = bpy.data.objects.new("Cantilever_Staircase", None)
root.empty_display_type = "PLAIN_AXES"
bpy.context.scene.collection.objects.link(root)

NUM_STEPS = 14
STEP_WIDTH = 1.20
STEP_DEPTH = 0.30
STEP_THICKNESS = 0.08
RISER_HEIGHT = 0.175
RUN_DEPTH = 0.27

total_run = (NUM_STEPS - 1) * RUN_DEPTH
total_rise = (NUM_STEPS - 1) * RISER_HEIGHT
stair_angle = math.atan2(total_rise, total_run)

# -----------------------------------------------------------------------------
# 1. Architectural Mounting Wall (Host Wall)
# -----------------------------------------------------------------------------
wall_mesh = bpy.data.meshes.new("Host_Wall_Mesh")
bm_host = bmesh.new()
add_box_to_bmesh(
    bm_host,
    (-0.25, 0.0),
    (-0.50, total_run + 0.60),
    (-0.30, total_rise + 1.20),
)
bm_host.to_mesh(wall_mesh)
bm_host.free()

host_wall_obj = bpy.data.objects.new("Host_Mounting_Wall", wall_mesh)
host_wall_obj.data.materials.append(wall_mat)
bpy.context.scene.collection.objects.link(host_wall_obj)
host_wall_obj.parent = root

# -----------------------------------------------------------------------------
# 2. Floating Steps (Dark Navy Blue) & Recessed Wall Mounts
# -----------------------------------------------------------------------------
for i in range(NUM_STEPS):
    y_center = i * RUN_DEPTH
    z_top = i * RISER_HEIGHT
    z_center = z_top - STEP_THICKNESS / 2.0

    # Recessed Steel Wall Collar (at Wall Interface X=0)
    collar_mesh = bpy.data.meshes.new(f"Wall_Collar_Mesh_{i}")
    bm_collar = bmesh.new()
    add_box_to_bmesh(
        bm_collar,
        (-0.015, 0.005),
        (y_center - STEP_DEPTH / 2.0 - 0.015, y_center + STEP_DEPTH / 2.0 + 0.015),
        (z_top - STEP_THICKNESS - 0.015, z_top + 0.015),
    )
    bm_collar.to_mesh(collar_mesh)
    bm_collar.free()

    collar_obj = bpy.data.objects.new(f"Wall_Anchor_{i+1:02d}", collar_mesh)
    collar_obj.data.materials.append(metal_dark_mat)
    bpy.context.scene.collection.objects.link(collar_obj)
    collar_obj.parent = root

    # Main Cantilever Tread Body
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

    # Under-Tread LED Strip Light
    led_mesh = bpy.data.meshes.new(f"LED_Mesh_{i}")
    bm_led = bmesh.new()
    add_box_to_bmesh(
        bm_led,
        (0.05, STEP_WIDTH - 0.05),
        (y_center + STEP_DEPTH / 2.0 - 0.04, y_center + STEP_DEPTH / 2.0 - 0.01),
        (z_top - STEP_THICKNESS - 0.006, z_top - STEP_THICKNESS),
    )
    bm_led.to_mesh(led_mesh)
    bm_led.free()

    led_obj = bpy.data.objects.new(f"LED_Strip_{i+1:02d}", led_mesh)
    led_obj.data.materials.append(led_mat)
    bpy.context.scene.collection.objects.link(led_obj)
    led_obj.parent = root

    # Stainless Steel Glass Standoff Pins (Outer Floating Edge, X = STEP_WIDTH)
    standoff_mesh = bpy.data.meshes.new(f"Standoffs_Mesh_{i}")
    bm_standoff = bmesh.new()
    for dy in [-0.09, 0.09]:
        pin_y = y_center + dy
        # Inner spacer sleeve (X: 1.20 to 1.22)
        add_cylinder_to_bmesh(
            bm_standoff,
            radius=0.018,
            length=0.02,
            center_pos=(STEP_WIDTH + 0.01, pin_y, z_center),
            axis_rot_y=90,
            segments=20,
        )
        # Glass clamping end cap (X: 1.22 to 1.235)
        add_cylinder_to_bmesh(
            bm_standoff,
            radius=0.024,
            length=0.015,
            center_pos=(STEP_WIDTH + 0.0275, pin_y, z_center),
            axis_rot_y=90,
            segments=20,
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
# 3. Structural Glass Balustrade (Floating Side Railing)
# -----------------------------------------------------------------------------
glass_mesh = bpy.data.meshes.new("Glass_Balustrade_Mesh")
bm_glass = bmesh.new()

y_start_g = -0.15
y_end_g = total_run + 0.35
z_b_start = y_start_g * (total_rise / total_run)
z_b_end = total_rise + 0.35 * (total_rise / total_run)
z_t_start = z_b_start + 0.92
z_t_end = z_b_end + 0.92

x_g1 = STEP_WIDTH + 0.016
x_g2 = STEP_WIDTH + 0.028

v0 = bm_glass.verts.new((x_g1, y_start_g, z_b_start))
v1 = bm_glass.verts.new((x_g2, y_start_g, z_b_start))
v2 = bm_glass.verts.new((x_g2, y_end_g, z_b_end))
v3 = bm_glass.verts.new((x_g1, y_end_g, z_b_end))

v4 = bm_glass.verts.new((x_g1, y_start_g, z_t_start))
v5 = bm_glass.verts.new((x_g2, y_start_g, z_t_start))
v6 = bm_glass.verts.new((x_g2, y_end_g, z_t_end))
v7 = bm_glass.verts.new((x_g1, y_end_g, z_t_end))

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
bev.width = 0.0015
bev.segments = 2
bpy.context.scene.collection.objects.link(glass_obj)
glass_obj.parent = root

# -----------------------------------------------------------------------------
# 4. Modern Stainless Steel Handrail & Brackets (Parallel Alignment)
# -----------------------------------------------------------------------------
rail_len = math.sqrt((y_end_g - y_start_g) ** 2 + (z_b_end - z_b_start) ** 2)
rail_mesh = bpy.data.meshes.new("Handrail_Mesh")
bm_rail = bmesh.new()
bmesh.ops.create_cone(
    bm_rail,
    cap_ends=True,
    cap_tris=False,
    segments=24,
    radius1=0.022,
    radius2=0.022,
    depth=rail_len,
)
bm_rail.to_mesh(rail_mesh)
bm_rail.free()

rail_obj = bpy.data.objects.new("Stainless_Handrail", rail_mesh)
rail_obj.data.materials.append(chrome_mat)

y_mid_rail = (y_start_g + y_end_g) / 2.0
z_mid_rail = (z_b_start + z_b_end) / 2.0 + 0.97
rail_obj.location = (STEP_WIDTH + 0.022, y_mid_rail, z_mid_rail)
# Correct alignment math: rotate cone from Z axis to the stair slope vector
rail_obj.rotation_euler = (stair_angle - math.pi / 2.0, 0, 0)

bev = rail_obj.modifiers.new(name="Bevel", type="BEVEL")
bev.width = 0.001
bev.segments = 2
bpy.context.scene.collection.objects.link(rail_obj)
rail_obj.parent = root

# Handrail Brackets (Clamped cleanly onto glass top edge)
bracket_indices = [1, 4, 7, 10, 13]
for idx in bracket_indices:
    b_y = idx * RUN_DEPTH
    b_z_glass = b_y * (total_rise / total_run) + 0.92

    brack_mesh = bpy.data.meshes.new(f"Bracket_Mesh_{idx}")
    bm_b = bmesh.new()

    # Glass top clamp saddle
    add_box_to_bmesh(
        bm_b,
        (STEP_WIDTH + 0.010, STEP_WIDTH + 0.034),
        (b_y - 0.02, b_y + 0.02),
        (b_z_glass - 0.025, b_z_glass + 0.008),
    )
    # Vertical post connecting clamp to handrail bottom
    add_cylinder_to_bmesh(
        bm_b,
        radius=0.008,
        length=0.04,
        center_pos=(STEP_WIDTH + 0.022, b_y, b_z_glass + 0.025),
        axis_rot_y=0,
        axis_rot_x=0,
        segments=16,
    )

    bm_b.to_mesh(brack_mesh)
    bm_b.free()

    brack_obj = bpy.data.objects.new(f"Handrail_Bracket_{idx}", brack_mesh)
    brack_obj.data.materials.append(chrome_mat)
    bpy.context.scene.collection.objects.link(brack_obj)
    brack_obj.parent = root
