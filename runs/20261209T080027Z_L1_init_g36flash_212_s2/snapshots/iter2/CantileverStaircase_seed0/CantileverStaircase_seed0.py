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
# Geometry Helper Functions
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


def add_cylinder_between(bm, p1, p2, radius, segments=16):
    p1 = Vector(p1)
    p2 = Vector(p2)
    v = p2 - p1
    length = v.length
    if length < 1e-6:
        return
    center = (p1 + p2) * 0.5
    direction = v.normalized()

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

    rot_q = Vector((0, 0, 1)).rotation_difference(direction)
    mat = Matrix.Translation(center) @ rot_q.to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=mat, verts=new_verts)


# -----------------------------------------------------------------------------
# Parametric Staircase Setup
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
slope = total_rise / total_run

# -----------------------------------------------------------------------------
# 1. Floating Steps (Dark Navy Blue) & Structural Anchors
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
        (0.08, STEP_WIDTH - 0.08),
        (y_center + STEP_DEPTH / 2.0 - 0.05, y_center + STEP_DEPTH / 2.0 - 0.02),
        (z_top - STEP_THICKNESS - 0.005, z_top - STEP_THICKNESS),
    )
    bm_led.to_mesh(led_mesh)
    bm_led.free()

    led_obj = bpy.data.objects.new(f"LED_Strip_{i+1:02d}", led_mesh)
    led_obj.data.materials.append(led_mat)
    bpy.context.scene.collection.objects.link(led_obj)
    led_obj.parent = root

    # Wall Mounting Bracket & Fasteners (Wall Side, X=0)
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
            add_cylinder_between(
                bm_wall,
                (-0.02, y_center + dy, z_center + dz),
                (-0.035, y_center + dy, z_center + dz),
                radius=0.01,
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
    for dy in [-0.08, 0.08]:
        pin_y = y_center + dy
        # Inner spacer cylinder
        add_cylinder_between(
            bm_standoff,
            (STEP_WIDTH, pin_y, z_center),
            (STEP_WIDTH + 0.04, pin_y, z_center),
            radius=0.018,
            segments=20,
        )
        # Outer cap disc
        add_cylinder_between(
            bm_standoff,
            (STEP_WIDTH + 0.052, pin_y, z_center),
            (STEP_WIDTH + 0.064, pin_y, z_center),
            radius=0.024,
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
# 2. Structural Wall Stringer (Host Channel Recessed in Wall at X <= 0)
# -----------------------------------------------------------------------------
y_str_start = -0.25
y_str_end = total_run + 0.35
z_str_start = y_str_start * slope - 0.05
z_str_end = y_str_end * slope - 0.05

V_incline = Vector((0, y_str_end - y_str_start, z_str_end - z_str_start))
V_perp = Vector((0, -V_incline.z, V_incline.y)).normalized() * 0.12

A = Vector((0.00, y_str_start, z_str_start)) + V_perp
B = Vector((0.00, y_str_start, z_str_start)) - V_perp
C = Vector((0.00, y_str_end, z_str_end)) - V_perp
D = Vector((0.00, y_str_end, z_str_end)) + V_perp

offset_x = Vector((-0.08, 0, 0))
A_b, B_b, C_b, D_b = A + offset_x, B + offset_x, C + offset_x, D + offset_x

stringer_mesh = bpy.data.meshes.new("Wall_Stringer_Mesh")
bm_stringer = bmesh.new()

v_A = bm_stringer.verts.new(A)
v_B = bm_stringer.verts.new(B)
v_C = bm_stringer.verts.new(C)
v_D = bm_stringer.verts.new(D)
v_Ab = bm_stringer.verts.new(A_b)
v_Bb = bm_stringer.verts.new(B_b)
v_Cb = bm_stringer.verts.new(C_b)
v_Db = bm_stringer.verts.new(D_b)

bm_stringer.faces.new((v_A, v_B, v_C, v_D))
bm_stringer.faces.new((v_Db, v_Cb, v_Bb, v_Ab))
bm_stringer.faces.new((v_A, v_Ab, v_Bb, v_B))
bm_stringer.faces.new((v_B, v_Bb, v_Cb, v_C))
bm_stringer.faces.new((v_C, v_Cb, v_Db, v_D))
bm_stringer.faces.new((v_D, v_Db, v_Ab, v_A))

bm_stringer.to_mesh(stringer_mesh)
bm_stringer.free()

stringer_obj = bpy.data.objects.new("Structural_Wall_Stringer", stringer_mesh)
stringer_obj.data.materials.append(metal_dark_mat)
bpy.context.scene.collection.objects.link(stringer_obj)
stringer_obj.parent = root

# -----------------------------------------------------------------------------
# 3. Structural Glass Balustrade (Aligned Parallel to Incline Pitch)
# -----------------------------------------------------------------------------
y_g_start = -0.15
y_g_end = total_run + STEP_DEPTH / 2.0 + 0.15

x_g1 = STEP_WIDTH + 0.040
x_g2 = STEP_WIDTH + 0.052

z_b1 = y_g_start * slope - 0.12
z_t1 = y_g_start * slope + 0.95
z_b2 = y_g_end * slope - 0.12
z_t2 = y_g_end * slope + 0.95

glass_mesh = bpy.data.meshes.new("Glass_Balustrade_Mesh")
bm_glass = bmesh.new()

v0 = bm_glass.verts.new((x_g1, y_g_start, z_b1))
v1 = bm_glass.verts.new((x_g1, y_g_end, z_b2))
v2 = bm_glass.verts.new((x_g1, y_g_end, z_t2))
v3 = bm_glass.verts.new((x_g1, y_g_start, z_t1))

v4 = bm_glass.verts.new((x_g2, y_g_start, z_b1))
v5 = bm_glass.verts.new((x_g2, y_g_end, z_b2))
v6 = bm_glass.verts.new((x_g2, y_g_end, z_t2))
v7 = bm_glass.verts.new((x_g2, y_g_start, z_t1))

bm_glass.faces.new((v0, v1, v2, v3))
bm_glass.faces.new((v7, v6, v5, v4))
bm_glass.faces.new((v0, v4, v5, v1))
bm_glass.faces.new((v1, v5, v6, v2))
bm_glass.faces.new((v2, v6, v7, v3))
bm_glass.faces.new((v3, v7, v4, v0))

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
# 4. Modern Stainless Steel Handrail & Brackets
# -----------------------------------------------------------------------------
p_rail_start = (STEP_WIDTH + 0.046, y_g_start - 0.05, (y_g_start - 0.05) * slope + 0.98)
p_rail_end = (STEP_WIDTH + 0.046, y_g_end + 0.05, (y_g_end + 0.05) * slope + 0.98)

rail_mesh = bpy.data.meshes.new("Handrail_Mesh")
bm_rail = bmesh.new()
add_cylinder_between(bm_rail, p_rail_start, p_rail_end, radius=0.02, segments=24)
bm_rail.to_mesh(rail_mesh)
bm_rail.free()

rail_obj = bpy.data.objects.new("Stainless_Handrail", rail_mesh)
rail_obj.data.materials.append(chrome_mat)
bpy.context.scene.collection.objects.link(rail_obj)
rail_obj.parent = root

# Handrail Glass Clamps / Mounting Brackets
num_brackets = 4
for k in range(num_brackets):
    t = (k + 0.5) / num_brackets
    y_b = y_g_start + t * (y_g_end - y_g_start)
    z_g_top = y_b * slope + 0.95
    z_r_ctr = y_b * slope + 0.98

    brack_mesh = bpy.data.meshes.new(f"Bracket_Mesh_{k+1}")
    bm_b = bmesh.new()

    # Glass Edge Clamp
    add_box_to_bmesh(
        bm_b,
        (STEP_WIDTH + 0.034, STEP_WIDTH + 0.058),
        (y_b - 0.025, y_b + 0.025),
        (z_g_top - 0.03, z_g_top + 0.01),
    )
    # Support Stem
    add_cylinder_between(
        bm_b,
        (STEP_WIDTH + 0.046, y_b, z_g_top + 0.005),
        (STEP_WIDTH + 0.046, y_b, z_r_ctr),
        radius=0.007,
        segments=12,
    )

    bm_b.to_mesh(brack_mesh)
    bm_b.free()

    brack_obj = bpy.data.objects.new(f"Handrail_Bracket_{k+1}", brack_mesh)
    brack_obj.data.materials.append(chrome_mat)
    bpy.context.scene.collection.objects.link(brack_obj)
    brack_obj.parent = root
