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
def create_material(
    name,
    color,
    metallic=0.0,
    roughness=0.5,
    transmission=0.0,
    emission_color=None,
    emission_strength=0.0,
):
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
        if transmission > 0:
            if "Transmission Weight" in bsdf.inputs:
                bsdf.inputs["Transmission Weight"].default_value = transmission
            elif "Transmission" in bsdf.inputs:
                bsdf.inputs["Transmission"].default_value = transmission
        if emission_color and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = emission_color
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat

navy_mat = create_material(
    "Navy_Tread", (0.012, 0.035, 0.12, 1.0), metallic=0.05, roughness=0.22
)
steel_mat = create_material(
    "Dark_Steel", (0.035, 0.04, 0.05, 1.0), metallic=0.88, roughness=0.35
)
chrome_mat = create_material(
    "Chrome", (0.82, 0.84, 0.86, 1.0), metallic=0.95, roughness=0.12
)
glass_mat = create_material(
    "Glass", (0.90, 0.95, 0.98, 1.0), roughness=0.04, transmission=0.88
)
led_mat = create_material(
    "LED",
    (1.0, 0.96, 0.88, 1.0),
    roughness=0.2,
    emission_color=(1.0, 0.96, 0.88, 1.0),
    emission_strength=4.0,
)

# -----------------------------------------------------------------------------
# BMesh Geometry Helpers
# -----------------------------------------------------------------------------
def add_box(bm, min_pt, max_pt, mat_idx=0):
    x0, y0, z0 = min_pt
    x1, y1, z1 = max_pt

    v0 = bm.verts.new((x0, y0, z0))
    v1 = bm.verts.new((x1, y0, z0))
    v2 = bm.verts.new((x1, y1, z0))
    v3 = bm.verts.new((x0, y1, z0))
    v4 = bm.verts.new((x0, y0, z1))
    v5 = bm.verts.new((x1, y0, z1))
    v6 = bm.verts.new((x1, y1, z1))
    v7 = bm.verts.new((x0, y1, z1))

    faces = [
        bm.faces.new((v3, v2, v1, v0)),
        bm.faces.new((v4, v5, v6, v7)),
        bm.faces.new((v0, v1, v5, v4)),
        bm.faces.new((v1, v2, v6, v5)),
        bm.faces.new((v2, v3, v7, v6)),
        bm.faces.new((v3, v0, v4, v7)),
    ]
    for f in faces:
        f.material_index = mat_idx


def add_cylinder_between(bm, p1, p2, radius, segments=16, mat_idx=0):
    p1 = Vector(p1)
    p2 = Vector(p2)
    vec = p2 - p1
    length = vec.length
    if length < 1e-6:
        return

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

    midpoint = (p1 + p2) * 0.5
    rot_quat = vec.to_track_quat("Z", "Y")
    transform_mat = Matrix.Translation(midpoint) @ rot_quat.to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=transform_mat, verts=new_verts)

    new_faces = set()
    for v in new_verts:
        for f in v.link_faces:
            new_faces.add(f)
    for f in new_faces:
        f.material_index = mat_idx

# -----------------------------------------------------------------------------
# Staircase Parameters & Centering Math
# -----------------------------------------------------------------------------
NUM_STEPS = 14
STEP_WIDTH = 1.15
STEP_DEPTH = 0.30
STEP_THICKNESS = 0.08
RISER_HEIGHT = 0.175
RUN_DEPTH = 0.27

# Calculate offset to center the complete staircase at (0, 0, 0)
total_run = (NUM_STEPS - 1) * RUN_DEPTH
total_rise = (NUM_STEPS - 1) * RISER_HEIGHT

OFFSET = Vector((STEP_WIDTH / 2.0, total_run / 2.0, total_rise / 2.0))

# Create BMesh for whole staircase assembly
bm = bmesh.new()

# Material mapping: 0=Navy, 1=Steel, 2=Chrome, 3=Glass, 4=LED

# 1. Structural Wall Stringer (running inside wall line at X = wall_side)
wall_x = -OFFSET.x - 0.03
p_str_start = (wall_x, -0.30 - OFFSET.y, -0.25 - OFFSET.z)
p_str_end = (wall_x, total_run + 0.30 - OFFSET.y, total_rise - 0.05 - OFFSET.z)
add_cylinder_between(bm, p_str_start, p_str_end, radius=0.07, segments=16, mat_idx=1)

# 2. Steps & Attachments
for i in range(NUM_STEPS):
    sy = i * RUN_DEPTH - OFFSET.y
    sz = i * RISER_HEIGHT - OFFSET.z

    x_min = -OFFSET.x
    x_max = STEP_WIDTH - OFFSET.x

    # Dark Navy Blue Floating Tread
    tread_min = (x_min, sy - STEP_DEPTH / 2.0, sz - STEP_THICKNESS)
    tread_max = (x_max, sy + STEP_DEPTH / 2.0, sz)
    add_box(bm, tread_min, tread_max, mat_idx=0)

    # Under-tread LED Light Strip
    led_min = (x_min + 0.06, sy + STEP_DEPTH / 2.0 - 0.04, sz - STEP_THICKNESS - 0.004)
    led_max = (x_max - 0.06, sy + STEP_DEPTH / 2.0 - 0.01, sz - STEP_THICKNESS)
    add_box(bm, led_min, led_max, mat_idx=4)

    # Wall Anchor Mount & Bolts (Supported Wall Side)
    wall_plate_min = (x_min - 0.025, sy - 0.10, sz - STEP_THICKNESS - 0.03)
    wall_plate_max = (x_min + 0.002, sy + 0.10, sz + 0.03)
    add_box(bm, wall_plate_min, wall_plate_max, mat_idx=1)

    for dy in [-0.065, 0.065]:
        b_p1 = (x_min - 0.005, sy + dy, sz - STEP_THICKNESS / 2.0)
        b_p2 = (x_min + 0.015, sy + dy, sz - STEP_THICKNESS / 2.0)
        add_cylinder_between(bm, b_p1, b_p2, radius=0.01, segments=12, mat_idx=2)

    # Glass Standoff Pins (Floating Outer Edge Side)
    for dy in [-0.08, 0.08]:
        pin_y = sy + dy
        pin_z = sz - STEP_THICKNESS / 2.0
        p1 = (x_max, pin_y, pin_z)
        p2 = (x_max + 0.045, pin_y, pin_z)
        add_cylinder_between(bm, p1, p2, radius=0.018, segments=16, mat_idx=2)
        # Outer Cap Disc
        p3 = (x_max + 0.045, pin_y, pin_z)
        p4 = (x_max + 0.055, pin_y, pin_z)
        add_cylinder_between(bm, p3, p4, radius=0.024, segments=16, mat_idx=2)

# 3. Glass Balustrade Panel
x_glass_in = STEP_WIDTH - OFFSET.x + 0.040
x_glass_out = STEP_WIDTH - OFFSET.x + 0.052

y_g_start = -0.15 - OFFSET.y
y_g_end = total_run + 0.25 - OFFSET.y

z_gb_start = -0.15 - OFFSET.z
z_gb_end = total_rise - 0.15 - OFFSET.z
z_gt_start = 0.92 - OFFSET.z
z_gt_end = total_rise + 0.92 - OFFSET.z

v0 = bm.verts.new((x_glass_in, y_g_start, z_gb_start))
v1 = bm.verts.new((x_glass_out, y_g_start, z_gb_start))
v2 = bm.verts.new((x_glass_out, y_g_end, z_gb_end))
v3 = bm.verts.new((x_glass_in, y_g_end, z_gb_end))

v4 = bm.verts.new((x_glass_in, y_g_start, z_gt_start))
v5 = bm.verts.new((x_glass_out, y_g_start, z_gt_start))
v6 = bm.verts.new((x_glass_out, y_g_end, z_gt_end))
v7 = bm.verts.new((x_glass_in, y_g_end, z_gt_end))

g_faces = [
    bm.faces.new((v3, v2, v1, v0)),
    bm.faces.new((v4, v5, v6, v7)),
    bm.faces.new((v0, v1, v5, v4)),
    bm.faces.new((v1, v2, v6, v5)),
    bm.faces.new((v2, v3, v7, v6)),
    bm.faces.new((v3, v0, v4, v7)),
]
for f in g_faces:
    f.material_index = 3

# 4. Stainless Steel Handrail & Brackets
x_rail = STEP_WIDTH - OFFSET.x + 0.046
p_hr1 = (x_rail, y_g_start - 0.05, z_gt_start + 0.025)
p_hr2 = (x_rail, y_g_end + 0.05, z_gt_end + 0.025)
add_cylinder_between(bm, p_hr1, p_hr2, radius=0.018, segments=20, mat_idx=2)

# Handrail Brackets on top of glass
for i in [1, 5, 8, 12]:
    by = i * RUN_DEPTH - OFFSET.y
    bz = i * RISER_HEIGHT + 0.92 - OFFSET.z
    clamp_min = (x_rail - 0.015, by - 0.025, bz - 0.02)
    clamp_max = (x_rail + 0.015, by + 0.025, bz + 0.005)
    add_box(bm, clamp_min, clamp_max, mat_idx=2)

    p_post1 = (x_rail, by, bz + 0.005)
    p_post2 = (x_rail, by, bz + 0.025)
    add_cylinder_between(bm, p_post1, p_post2, radius=0.006, segments=12, mat_idx=2)

# -----------------------------------------------------------------------------
# Finalize Mesh & Object
# -----------------------------------------------------------------------------
mesh = bpy.data.meshes.new("Cantilever_Staircase_Mesh")
bm.to_mesh(mesh)
bm.free()

mesh.materials.append(navy_mat)
mesh.materials.append(steel_mat)
mesh.materials.append(chrome_mat)
mesh.materials.append(glass_mat)
mesh.materials.append(led_mat)

stair_obj = bpy.data.objects.new("Cantilever_Staircase", mesh)
bpy.context.scene.collection.objects.link(stair_obj)

# Add subtle bevel modifier for smooth edge reflections
bev = stair_obj.modifiers.new(name="Bevel", type="BEVEL")
bev.width = 0.003
bev.segments = 2
bev.limit_method = "ANGLE"
bev.angle_limit = math.radians(35.0)