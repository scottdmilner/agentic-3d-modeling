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
wall_mat = create_mat(
    "Mounting_Wall_Plaster",
    color=(0.75, 0.77, 0.80, 1.0),
    metallic=0.0,
    roughness=0.65,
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

total_run = (NUM_STEPS - 1) * RUN_DEPTH
total_rise = (NUM_STEPS - 1) * RISER_HEIGHT
stair_angle = math.atan2(total_rise, total_run)
stair_slope = total_rise / total_run

# -----------------------------------------------------------------------------
# 1. Structural Mounting Wall (Anchors the cantilever steps on the left)
# -----------------------------------------------------------------------------
wall_struct_mesh = bpy.data.meshes.new("Mounting_Wall_Mesh")
bm_wstruct = bmesh.new()
add_box_to_bmesh(
    bm_wstruct,
    (-0.25, 0.0),
    (-0.40, total_run + 0.60),
    (-0.30, total_rise + 1.20),
)
bm_wstruct.to_mesh(wall_struct_mesh)
bm_wstruct.free()

wall_struct_obj = bpy.data.objects.new("Mounting_Wall", wall_struct_mesh)
wall_struct_obj.data.materials.append(wall_mat)
bpy.context.scene.collection.objects.link(wall_struct_obj)
wall_struct_obj.parent = root

# -----------------------------------------------------------------------------
# 2. Wall Stringer Beam (Flush along the wall for step attachment)
# -----------------------------------------------------------------------------
beam_length = math.sqrt(total_run**2 + total_rise**2) + 0.60
beam_mesh = bpy.data.meshes.new("Wall_Stringer_Mesh")
bm_beam = bmesh.new()
add_box_to_bmesh(
    bm_beam,
    (-0.04, 0.0),
    (-beam_length / 2.0, beam_length / 2.0),
    (-0.10, 0.10),
)
bm_beam.to_mesh(beam_mesh)
bm_beam.free()

stringer_obj = bpy.data.objects.new("Structural_Wall_Stringer", beam_mesh)
stringer_obj.data.materials.append(metal_dark_mat)
stringer_obj.location = (-0.01, total_run / 2.0, total_rise / 2.0 - 0.04)
stringer_obj.rotation_euler = (stair_angle, 0, 0)
bpy.context.scene.collection.objects.link(stringer_obj)
stringer_obj.parent = root

# -----------------------------------------------------------------------------
# 3. Build Floating Steps (Dark Navy Blue) & Details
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
        (-0.02, 0.002),
        (y_center - 0.11, y_center + 0.11),
        (z_center - 0.065, z_center + 0.065),
    )
    for dy in [-0.075, 0.075]:
        for dz in [-0.04, 0.04]:
            add_cylinder_to_bmesh(
                bm_wall,
                radius=0.009,
                length=0.012,
                center_pos=(-0.024, y_center + dy, z_center + dz),
                axis_rot_y=90,
                segments=6,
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
        add_cylinder_to_bmesh(
            bm_standoff,
            radius=0.018,
            length=0.04,
            center_pos=(STEP_WIDTH + 0.02, pin_y, z_center),
            axis_rot_y=90,
            segments=20,
        )
        # Outer cap disc
        add_cylinder_to_bmesh(
            bm_standoff,
            radius=0.024,
            length=0.012,
            center_pos=(STEP_WIDTH + 0.058, pin_y, z_center),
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
# 4. Structural Glass Guardrail (Balustrade)
# -----------------------------------------------------------------------------
glass_mesh = bpy.data.meshes.new("Glass_Balustrade_Mesh")
bm_glass = bmesh.new()

y_start = -0.15
y_end = total_run + 0.35

z_b_start = y_start * stair_slope - 0.15
z_b_end = y_end * stair_slope - 0.15
z_t_start = y_start * stair_slope + 0.92
z_t_end = y_end * stair_slope + 0.92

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
# 5. Modern Stainless Steel Handrail (Aligned perfectly along glass top edge)
# -----------------------------------------------------------------------------
x_mid = (x_g1 + x_g2) / 2.0
z_rail_start = y_start * stair_slope + 0.95
z_rail_end = y_end * stair_slope + 0.95

p1 = Vector((x_mid, y_start, z_rail_start))
p2 = Vector((x_mid, y_end, z_rail_end))
rail_dir = (p2 - p1).normalized()
rail_len = (p2 - p1).length
rail_center = (p1 + p2) / 2.0

rail_mesh = bpy.data.meshes.new("Handrail_Mesh")
bm_rail = bmesh.new()

# Create cylinder along local Z from -depth/2 to +depth/2
bmesh.ops.create_cone(
    bm_rail,
    cap_ends=True,
    cap_tris=False,
    segments=24,
    radius1=0.02,
    radius2=0.02,
    depth=rail_len,
)

# Rotate local Z to rail_dir vector and translate to exact rail midpoint
rot_mat = Vector((0, 0, 1)).rotation_difference(rail_dir).to_matrix().to_4x4()
trans_mat = Matrix.Translation(rail_center)
bmesh.ops.transform(bm_rail, matrix=trans_mat @ rot_mat)

bm_rail.to_mesh(rail_mesh)
bm_rail.free()

rail_obj = bpy.data.objects.new("Stainless_Handrail", rail_mesh)
rail_obj.data.materials.append(chrome_mat)

bev = rail_obj.modifiers.new(name="Bevel", type="BEVEL")
bev.width = 0.0015
bev.segments = 2
bpy.context.scene.collection.objects.link(rail_obj)
rail_obj.parent = root

# -----------------------------------------------------------------------------
# 6. Stainless Steel Mounting Brackets (Attaching Handrail to Glass Top Edge)
# -----------------------------------------------------------------------------
bracket_indices = [1, 5, 9, 12]
for idx in bracket_indices:
    b_y = idx * RUN_DEPTH
    b_z_glass_top = b_y * stair_slope + 0.92

    brack_mesh = bpy.data.meshes.new(f"Bracket_Mesh_{idx}")
    bm_b = bmesh.new()

    # Glass top edge U-clamp bracket
    add_box_to_bmesh(
        bm_b,
        (STEP_WIDTH + 0.032, STEP_WIDTH + 0.060),
        (b_y - 0.025, b_y + 0.025),
        (b_z_glass_top - 0.025, b_z_glass_top + 0.005),
    )

    # Vertical support post up to the handrail center
    verts_before = set(bm_b.verts)
    bmesh.ops.create_cone(
        bm_b,
        cap_ends=True,
        cap_tris=False,
        segments=12,
        radius1=0.008,
        radius2=0.008,
        depth=0.03,
    )
    new_verts = [v for v in bm_b.verts if v not in verts_before]
    trans_mat = Matrix.Translation((x_mid, b_y, b_z_glass_top + 0.015))
    bmesh.ops.transform(bm_b, matrix=trans_mat, verts=new_verts)

    bm_b.to_mesh(brack_mesh)
    bm_b.free()

    brack_obj = bpy.data.objects.new(f"Handrail_Bracket_{idx}", brack_mesh)
    brack_obj.data.materials.append(chrome_mat)
    bpy.context.scene.collection.objects.link(brack_obj)
    brack_obj.parent = root
