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
# Material Definitions (Blender 5.0 standard PBR)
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
    color=(0.012, 0.028, 0.085, 1.0),
    metallic=0.05,
    roughness=0.20,
)
metal_dark_mat = create_mat(
    "Dark_Structural_Steel",
    color=(0.03, 0.035, 0.045, 1.0),
    metallic=0.90,
    roughness=0.35,
)
chrome_mat = create_mat(
    "Stainless_Steel",
    color=(0.85, 0.87, 0.89, 1.0),
    metallic=0.98,
    roughness=0.10,
)
glass_mat = create_mat(
    "Balustrade_Glass",
    color=(0.90, 0.94, 0.96, 1.0),
    roughness=0.03,
    transmission=0.88,
)
led_mat = create_mat(
    "LED_Diffuser",
    color=(0.95, 0.97, 1.0, 1.0),
    roughness=0.10,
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
    bm, radius, length, center_pos, axis_rot_y=90, segments=16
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
        rot_mat = Matrix.Rotation(math.radians(axis_rot_y), 4, "Y")
        bmesh.ops.transform(bm, matrix=rot_mat, verts=new_verts)

    trans_mat = Matrix.Translation(center_pos)
    bmesh.ops.transform(bm, matrix=trans_mat, verts=new_verts)


# -----------------------------------------------------------------------------
# Master Parameters & Hierarchy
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

stair_angle = math.atan2(RISER_HEIGHT, RUN_DEPTH)

# -----------------------------------------------------------------------------
# 1. Floating Steps (Dark Navy Blue), LED Strips & Mounting Hardware
# -----------------------------------------------------------------------------
for i in range(NUM_STEPS):
    y_center = i * RUN_DEPTH
    z_top = (i + 1) * RISER_HEIGHT
    z_center = z_top - STEP_THICKNESS / 2.0

    # Primary Navy Blue Tread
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
    bev.width = 0.004
    bev.segments = 3
    bpy.context.scene.collection.objects.link(tread_obj)
    tread_obj.parent = root

    # Non-slip Metallic Tread Inlays (3 subtle safety strips near step front)
    inlay_mesh = bpy.data.meshes.new(f"Inlay_Mesh_{i}")
    bm_inlay = bmesh.new()
    for offset_y in [0.08, 0.11, 0.14]:
        add_box_to_bmesh(
            bm_inlay,
            (0.06, STEP_WIDTH - 0.06),
            (
                y_center + STEP_DEPTH / 2.0 - offset_y - 0.005,
                y_center + STEP_DEPTH / 2.0 - offset_y + 0.005,
            ),
            (z_top, z_top + 0.002),
        )
    bm_inlay.to_mesh(inlay_mesh)
    bm_inlay.free()

    inlay_obj = bpy.data.objects.new(f"Tread_Inlays_{i+1:02d}", inlay_mesh)
    inlay_obj.data.materials.append(chrome_mat)
    bpy.context.scene.collection.objects.link(inlay_obj)
    inlay_obj.parent = root

    # Under-Tread Recessed LED Light Strip
    led_mesh = bpy.data.meshes.new(f"LED_Mesh_{i}")
    bm_led = bmesh.new()
    add_box_to_bmesh(
        bm_led,
        (0.05, STEP_WIDTH - 0.05),
        (y_center + STEP_DEPTH / 2.0 - 0.06, y_center + STEP_DEPTH / 2.0 - 0.02),
        (z_top - STEP_THICKNESS - 0.006, z_top - STEP_THICKNESS),
    )
    bm_led.to_mesh(led_mesh)
    bm_led.free()

    led_obj = bpy.data.objects.new(f"LED_Strip_{i+1:02d}", led_mesh)
    led_obj.data.materials.append(led_mat)
    bpy.context.scene.collection.objects.link(led_obj)
    led_obj.parent = root

    # Structural Wall Anchor Bracket & Bolts (Wall Side, X <= 0)
    wall_mesh = bpy.data.meshes.new(f"Wall_Plate_Mesh_{i}")
    bm_wall = bmesh.new()
    add_box_to_bmesh(
        bm_wall,
        (-0.04, 0.0),
        (y_center - 0.11, y_center + 0.11),
        (z_center - 0.065, z_center + 0.065),
    )
    for dy in [-0.075, 0.075]:
        for dz in [-0.04, 0.04]:
            add_cylinder_to_bmesh(
                bm_wall,
                radius=0.009,
                length=0.015,
                center_pos=(-0.045, y_center + dy, z_center + dz),
                axis_rot_y=90,
                segments=6,
            )
    bm_wall.to_mesh(wall_mesh)
    bm_wall.free()

    wall_obj = bpy.data.objects.new(f"Wall_Mount_{i+1:02d}", wall_mesh)
    wall_obj.data.materials.append(metal_dark_mat)
    bpy.context.scene.collection.objects.link(wall_obj)
    wall_obj.parent = root

    # Glass Standoff Pins (Outer Floating Side, X = STEP_WIDTH)
    standoff_mesh = bpy.data.meshes.new(f"Standoffs_Mesh_{i}")
    bm_standoff = bmesh.new()
    for dy in [-0.08, 0.08]:
        pin_y = y_center + dy
        # Heavy inner spacer barrel (between step end X=1.20 and glass panel X=1.235)
        add_cylinder_to_bmesh(
            bm_standoff,
            radius=0.018,
            length=0.035,
            center_pos=(STEP_WIDTH + 0.0175, pin_y, z_center),
            axis_rot_y=90,
            segments=24,
        )
        # Outer retaining cap disc (on exterior of glass panel X=1.247 to 1.260)
        add_cylinder_to_bmesh(
            bm_standoff,
            radius=0.022,
            length=0.013,
            center_pos=(STEP_WIDTH + 0.0535, pin_y, z_center),
            axis_rot_y=90,
            segments=24,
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
# 2. Structural Wall Stringer Beam (Hidden flush inside the wall side)
# -----------------------------------------------------------------------------
y_start_str = 0.0
y_end_str = (NUM_STEPS - 1) * RUN_DEPTH
z_start_str = RISER_HEIGHT - STEP_THICKNESS / 2.0
z_end_str = NUM_STEPS * RISER_HEIGHT - STEP_THICKNESS / 2.0

str_len = math.sqrt((y_end_str - y_start_str) ** 2 + (z_end_str - z_start_str) ** 2) + 0.70
str_y_mid = (y_start_str + y_end_str) / 2.0
str_z_mid = (z_start_str + z_end_str) / 2.0

beam_mesh = bpy.data.meshes.new("Wall_Stringer_Mesh")
bm_beam = bmesh.new()
add_box_to_bmesh(
    bm_beam,
    (-0.05, 0.05),
    (-str_len / 2.0, str_len / 2.0),
    (-0.10, 0.10),
)
bm_beam.to_mesh(beam_mesh)
bm_beam.free()

stringer_obj = bpy.data.objects.new("Structural_Wall_Stringer", beam_mesh)
stringer_obj.data.materials.append(metal_dark_mat)
stringer_obj.location = (-0.08, str_y_mid, str_z_mid - 0.05)
stringer_obj.rotation_euler = (stair_angle, 0.0, 0.0)
bpy.context.scene.collection.objects.link(stringer_obj)
stringer_obj.parent = root

# -----------------------------------------------------------------------------
# 3. Structural Glass Guardrail (Parallel pitch & neat glass geometry)
# -----------------------------------------------------------------------------
glass_mesh = bpy.data.meshes.new("Glass_Balustrade_Mesh")
bm_glass = bmesh.new()

y_g_start = -0.15
y_g_end = (NUM_STEPS - 1) * RUN_DEPTH + STEP_DEPTH / 2.0 + 0.12

# Calculate exact height relative to stair incline slope
z_base_start = (y_g_start / RUN_DEPTH + 1.0) * RISER_HEIGHT
z_b_start = z_base_start - 0.10
z_t_start = z_base_start + 0.92

z_base_end = (y_g_end / RUN_DEPTH + 1.0) * RISER_HEIGHT
z_b_end = z_base_end - 0.10
z_t_end = z_base_end + 0.92

x_g1 = STEP_WIDTH + 0.035
x_g2 = STEP_WIDTH + 0.047

# 8 Vertices defining the sloped glass panel solid box
vg0 = bm_glass.verts.new((x_g1, y_g_start, z_b_start))
vg1 = bm_glass.verts.new((x_g2, y_g_start, z_b_start))
vg2 = bm_glass.verts.new((x_g2, y_g_end, z_b_end))
vg3 = bm_glass.verts.new((x_g1, y_g_end, z_b_end))

vg4 = bm_glass.verts.new((x_g1, y_g_start, z_t_start))
vg5 = bm_glass.verts.new((x_g2, y_g_start, z_t_start))
vg6 = bm_glass.verts.new((x_g2, y_g_end, z_t_end))
vg7 = bm_glass.verts.new((x_g1, y_g_end, z_t_end))

bm_glass.faces.new((vg3, vg2, vg1, vg0))
bm_glass.faces.new((vg4, vg5, vg6, vg7))
bm_glass.faces.new((vg0, vg1, vg5, vg4))
bm_glass.faces.new((vg1, vg2, vg6, vg5))
bm_glass.faces.new((vg2, vg3, vg7, vg6))
bm_glass.faces.new((vg3, vg0, vg4, vg7))

bm_glass.to_mesh(glass_mesh)
bm_glass.free()

glass_obj = bpy.data.objects.new("Glass_Balustrade", glass_mesh)
glass_obj.data.materials.append(glass_mat)
bev_g = glass_obj.modifiers.new(name="Bevel", type="BEVEL")
bev_g.width = 0.002
bev_g.segments = 2
bpy.context.scene.collection.objects.link(glass_obj)
glass_obj.parent = root

# -----------------------------------------------------------------------------
# 4. Modern Stainless Steel Handrail Cap (Slotted on top edge of glass)
# -----------------------------------------------------------------------------
rail_len = math.sqrt((y_g_end - y_g_start) ** 2 + (z_t_end - z_t_start) ** 2)
rail_y_mid = (y_g_start + y_g_end) / 2.0
rail_z_mid = (z_t_start + z_t_end) / 2.0
rail_x_mid = (x_g1 + x_g2) / 2.0

rail_mesh = bpy.data.meshes.new("Handrail_Cap_Mesh")
bm_rail = bmesh.new()
# Rectangular U-channel profile wrapping the top of the glass
add_box_to_bmesh(
    bm_rail,
    (-0.014, 0.014),
    (-rail_len / 2.0, rail_len / 2.0),
    (-0.016, 0.016),
)
bm_rail.to_mesh(rail_mesh)
bm_rail.free()

rail_obj = bpy.data.objects.new("Stainless_Handrail_Cap", rail_mesh)
rail_obj.data.materials.append(chrome_mat)
rail_obj.location = (rail_x_mid, rail_y_mid, rail_z_mid + 0.008)
rail_obj.rotation_euler = (stair_angle, 0.0, 0.0)

bev_r = rail_obj.modifiers.new(name="Bevel", type="BEVEL")
bev_r.width = 0.002
bev_r.segments = 2
bpy.context.scene.collection.objects.link(rail_obj)
rail_obj.parent = root

# Solid stainless steel end caps for handrail
for end_y, end_z in [(y_g_start, z_t_start), (y_g_end, z_t_end)]:
    end_mesh = bpy.data.meshes.new("Handrail_EndCap_Mesh")
    bm_end = bmesh.new()
    add_box_to_bmesh(
        bm_end,
        (-0.015, 0.015),
        (-0.01, 0.01),
        (-0.017, 0.017),
    )
    bm_end.to_mesh(end_mesh)
    bm_end.free()

    end_obj = bpy.data.objects.new("Handrail_EndCap", end_mesh)
    end_obj.data.materials.append(chrome_mat)
    end_obj.location = (rail_x_mid, end_y, end_z + 0.008)
    end_obj.rotation_euler = (stair_angle, 0.0, 0.0)
    bpy.context.scene.collection.objects.link(end_obj)
    end_obj.parent = root
