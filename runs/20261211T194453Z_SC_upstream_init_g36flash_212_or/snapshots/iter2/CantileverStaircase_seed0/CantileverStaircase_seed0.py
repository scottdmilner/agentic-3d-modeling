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

# Sleek materials
navy_mat = create_material(
    "Navy_Tread", (0.01, 0.03, 0.12, 1.0), metallic=0.05, roughness=0.18
)
wall_mat = create_material(
    "Feature_Wall", (0.85, 0.85, 0.87, 1.0), metallic=0.0, roughness=0.7
)
chrome_mat = create_material(
    "Chrome", (0.85, 0.87, 0.90, 1.0), metallic=0.95, roughness=0.12
)
glass_mat = create_material(
    "Glass", (0.92, 0.96, 0.98, 1.0), roughness=0.02, transmission=0.92
)
led_mat = create_material(
    "Warm_LED",
    (1.0, 0.92, 0.80, 1.0),
    roughness=0.2,
    emission_color=(1.0, 0.92, 0.80, 1.0),
    emission_strength=5.0,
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
# Staircase Dimensions & Setup
# -----------------------------------------------------------------------------
NUM_STEPS = 13
STEP_WIDTH = 1.10
STEP_DEPTH = 0.30
STEP_THICKNESS = 0.08
RISER_HEIGHT = 0.18
RUN_DEPTH = 0.27

# Glass railing heights relative to tread surface
GLASS_HEIGHT_TOP = 0.90
GLASS_HEIGHT_BOT = -0.12
GLASS_THICKNESS = 0.012

# Wall Dimensions
WALL_THICKNESS = 0.15
WALL_X = 0.0

total_run = (NUM_STEPS - 1) * RUN_DEPTH
total_rise = (NUM_STEPS - 1) * RISER_HEIGHT
stair_slope = RISER_HEIGHT / RUN_DEPTH

# Centering offset (centered around origin)
center_x = (WALL_X - WALL_THICKNESS + WALL_X + STEP_WIDTH) / 2.0
center_y = total_run / 2.0
center_z = total_rise / 2.0
OFFSET = Vector((center_x, center_y, center_z))

bm = bmesh.new()

# Material map: 0=Navy, 1=Wall, 2=Chrome, 3=Glass, 4=LED

# 1. Backing Feature Wall (where steps cantilever from)
wall_min = (-WALL_THICKNESS - OFFSET.x, -0.40 - OFFSET.y, -0.40 - OFFSET.z)
wall_max = (0.00 - OFFSET.x, total_run + 0.40 - OFFSET.y, total_rise + 1.20 - OFFSET.z)
add_box(bm, wall_min, wall_max, mat_idx=1)

# 2. Cantilever Steps & Mountings
for i in range(NUM_STEPS):
    sy = i * RUN_DEPTH - OFFSET.y
    sz = i * RISER_HEIGHT - OFFSET.z

    x_start = 0.00 - OFFSET.x
    x_end = STEP_WIDTH - OFFSET.x

    # Dark Navy Floating Tread
    t_min = (x_start, sy - STEP_DEPTH / 2.0, sz - STEP_THICKNESS)
    t_max = (x_end, sy + STEP_DEPTH / 2.0, sz)
    add_box(bm, t_min, t_max, mat_idx=0)

    # Inset LED strip on tread underside
    led_min = (x_start + 0.10, sy + STEP_DEPTH / 2.0 - 0.04, sz - STEP_THICKNESS - 0.003)
    led_max = (x_end - 0.05, sy + STEP_DEPTH / 2.0 - 0.01, sz - STEP_THICKNESS)
    add_box(bm, led_min, led_max, mat_idx=4)

    # Structural Steel Anchor Insert (wall mounting plate)
    plate_min = (x_start - 0.02, sy - 0.11, sz - STEP_THICKNESS - 0.02)
    plate_max = (x_start + 0.01, sy + 0.11, sz + 0.01)
    add_box(bm, plate_min, plate_max, mat_idx=2)

    # Standoff pins for glass on floating side (+X)
    x_glass_center = x_end + 0.045
    for dy in [-0.09, 0.09]:
        pin_y = sy + dy
        pin_z = sz - STEP_THICKNESS / 2.0
        p1 = (x_end, pin_y, pin_z)
        p2 = (x_glass_center + GLASS_THICKNESS / 2.0 + 0.01, pin_y, pin_z)
        add_cylinder_between(bm, p1, p2, radius=0.016, segments=16, mat_idx=2)

# 3. Precision Glass Balustrade Panel
x_g_center = STEP_WIDTH - OFFSET.x + 0.045
x_g_in = x_g_center - GLASS_THICKNESS / 2.0
x_g_out = x_g_center + GLASS_THICKNESS / 2.0

y_start = -STEP_DEPTH / 2.0 - OFFSET.y
y_end = (NUM_STEPS - 1) * RUN_DEPTH + STEP_DEPTH / 2.0 - OFFSET.y

def get_z_base(y_coord):
    # Returns base tread top height corresponding to continuous stair line
    return (y_coord + OFFSET.y) * stair_slope - OFFSET.z

z_bot_start = get_z_base(y_start) + GLASS_HEIGHT_BOT
z_bot_end = get_z_base(y_end) + GLASS_HEIGHT_BOT
z_top_start = get_z_base(y_start) + GLASS_HEIGHT_TOP
z_top_end = get_z_base(y_end) + GLASS_HEIGHT_TOP

# Build solid 3D glass slab
gv0 = bm.verts.new((x_g_in, y_start, z_bot_start))
gv1 = bm.verts.new((x_g_out, y_start, z_bot_start))
gv2 = bm.verts.new((x_g_out, y_end, z_bot_end))
gv3 = bm.verts.new((x_g_in, y_end, z_bot_end))

gv4 = bm.verts.new((x_g_in, y_start, z_top_start))
gv5 = bm.verts.new((x_g_out, y_start, z_top_start))
gv6 = bm.verts.new((x_g_out, y_end, z_top_end))
gv7 = bm.verts.new((x_g_in, y_start, z_top_start)) # placeholder for clean vertex

gv7 = bm.verts.new((x_g_in, y_end, z_top_end))

glass_faces = [
    bm.faces.new((gv3, gv2, gv1, gv0)),
    bm.faces.new((gv4, gv5, gv6, gv7)),
    bm.faces.new((gv0, gv1, gv5, gv4)),
    bm.faces.new((gv1, gv2, gv6, gv5)),
    bm.faces.new((gv2, gv3, gv7, gv6)),
    bm.faces.new((gv3, gv0, gv4, gv7)),
]
for f in glass_faces:
    f.material_index = 3

# 4. Continuous Steel Handrail & Mounting Clamps
p_hr1 = (x_g_center, y_start - 0.05, z_top_start - 0.05 * stair_slope + 0.035)
p_hr2 = (x_g_center, y_end + 0.05, z_top_end + 0.05 * stair_slope + 0.035)
add_cylinder_between(bm, p_hr1, p_hr2, radius=0.018, segments=20, mat_idx=2)

# Sleek clamps attaching handrail to top edge of glass
for idx in [1, 4, 8, 11]:
    by = idx * RUN_DEPTH - OFFSET.y
    bz_top = get_z_base(by) + GLASS_HEIGHT_TOP

    clamp_min = (x_g_center - 0.015, by - 0.025, bz_top - 0.025)
    clamp_max = (x_g_center + 0.015, by + 0.025, bz_top + 0.005)
    add_box(bm, clamp_min, clamp_max, mat_idx=2)

    p_c1 = (x_g_center, by, bz_top + 0.005)
    p_c2 = (x_g_center, by, bz_top + 0.035)
    add_cylinder_between(bm, p_c1, p_c2, radius=0.007, segments=12, mat_idx=2)

# -----------------------------------------------------------------------------
# Finalize Mesh & Object
# -----------------------------------------------------------------------------
mesh = bpy.data.meshes.new("Cantilever_Staircase_Mesh")
bm.to_mesh(mesh)
bm.free()

mesh.materials.append(navy_mat)
mesh.materials.append(wall_mat)
mesh.materials.append(chrome_mat)
mesh.materials.append(glass_mat)
mesh.materials.append(led_mat)

stair_obj = bpy.data.objects.new("Cantilever_Staircase", mesh)
bpy.context.scene.collection.objects.link(stair_obj)

# Smooth finish bevel modifier
bev = stair_obj.modifiers.new(name="Bevel", type="BEVEL")
bev.width = 0.0025
bev.segments = 2
bev.limit_method = "ANGLE"
bev.angle_limit = math.radians(35.0)