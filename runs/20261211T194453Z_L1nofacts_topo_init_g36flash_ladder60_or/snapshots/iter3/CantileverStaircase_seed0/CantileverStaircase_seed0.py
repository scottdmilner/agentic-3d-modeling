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
    "Architectural_Wall",
    color=(0.05, 0.055, 0.065, 1.0),
    metallic=0.0,
    roughness=0.75,
)

# -----------------------------------------------------------------------------
# Quad Topology Helper Functions
# -----------------------------------------------------------------------------
def add_box_to_bmesh(bm, x_range, y_range, z_range):
    """Creates a 6-face box with pure quad topology and consistent outward normals."""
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


def add_quad_cylinder_to_bmesh(
    bm,
    radius,
    length,
    center_pos,
    axis="Z",
    grid_n=4,
    rot_matrix=None,
):
    """Creates a cylinder with 100% pure quad topology and manifold outward normals."""
    half_l = length / 2.0
    inner_r = radius * 0.8

    # Inner cap grids
    verts_inner_bottom = []
    verts_inner_top = []

    for i in range(grid_n + 1):
        x_raw = -1.0 + 2.0 * i / grid_n
        row_b = []
        row_t = []
        for j in range(grid_n + 1):
            y_raw = -1.0 + 2.0 * j / grid_n
            u = x_raw * math.sqrt(max(0.0, 1.0 - (y_raw**2) / 2.0))
            v = y_raw * math.sqrt(max(0.0, 1.0 - (x_raw**2) / 2.0))
            px = u * inner_r
            py = v * inner_r
            vb = bm.verts.new((px, py, -half_l))
            vt = bm.verts.new((px, py, half_l))
            row_b.append(vb)
            row_t.append(vt)
        verts_inner_bottom.append(row_b)
        verts_inner_top.append(row_t)

    new_verts = []
    for r in verts_inner_bottom:
        new_verts.extend(r)
    for r in verts_inner_top:
        new_verts.extend(r)

    # Inner Cap Faces (Oriented consistently outward: -Z for bottom, +Z for top)
    for i in range(grid_n):
        for j in range(grid_n):
            bm.faces.new((
                verts_inner_bottom[i][j],
                verts_inner_bottom[i][j + 1],
                verts_inner_bottom[i + 1][j + 1],
                verts_inner_bottom[i + 1][j],
            ))
            bm.faces.new((
                verts_inner_top[i][j],
                verts_inner_top[i + 1][j],
                verts_inner_top[i + 1][j + 1],
                verts_inner_top[i][j + 1],
            ))

    # Ordered CCW perimeter of inner grid
    inner_ring_b = []
    inner_ring_t = []

    for i in range(grid_n):
        inner_ring_b.append(verts_inner_bottom[i][0])
        inner_ring_t.append(verts_inner_top[i][0])
    for j in range(grid_n):
        inner_ring_b.append(verts_inner_bottom[grid_n][j])
        inner_ring_t.append(verts_inner_top[grid_n][j])
    for i in range(grid_n, 0, -1):
        inner_ring_b.append(verts_inner_bottom[i][grid_n])
        inner_ring_t.append(verts_inner_top[i][grid_n])
    for j in range(grid_n, 0, -1):
        inner_ring_b.append(verts_inner_bottom[0][j])
        inner_ring_t.append(verts_inner_top[0][j])

    K = len(inner_ring_b)  # 4 * grid_n

    # Outer rim rings
    outer_ring_b = []
    outer_ring_t = []

    for k in range(K):
        vb_in = inner_ring_b[k]
        px, py = vb_in.co.x, vb_in.co.y
        d = math.sqrt(px * px + py * py)
        if d > 1e-6:
            nx, ny = px / d, py / d
        else:
            nx, ny = 1.0, 0.0
        opx = nx * radius
        opy = ny * radius

        v_out_b = bm.verts.new((opx, opy, -half_l))
        v_out_t = bm.verts.new((opx, opy, half_l))
        outer_ring_b.append(v_out_b)
        outer_ring_t.append(v_out_t)
        new_verts.extend([v_out_b, v_out_t])

    # Inset Cap Ring Faces & Side Wall Faces
    for k in range(K):
        kn = (k + 1) % K
        # Bottom inset face (-Z normal)
        bm.faces.new((
            inner_ring_b[k],
            inner_ring_b[kn],
            outer_ring_b[kn],
            outer_ring_b[k],
        ))
        # Top inset face (+Z normal)
        bm.faces.new((
            inner_ring_t[k],
            outer_ring_t[k],
            outer_ring_t[kn],
            inner_ring_t[kn],
        ))
        # Side wall face (outward radial normal)
        bm.faces.new((
            outer_ring_b[k],
            outer_ring_b[kn],
            outer_ring_t[kn],
            outer_ring_t[k],
        ))

    # Orientations
    if axis == "X":
        rot = Matrix.Rotation(math.radians(90), 4, "Y")
        bmesh.ops.transform(bm, matrix=rot, verts=new_verts)
    elif axis == "Y":
        rot = Matrix.Rotation(math.radians(-90), 4, "X")
        bmesh.ops.transform(bm, matrix=rot, verts=new_verts)

    if rot_matrix is not None:
        bmesh.ops.transform(bm, matrix=rot_matrix, verts=new_verts)

    trans = Matrix.Translation(center_pos)
    bmesh.ops.transform(bm, matrix=trans, verts=new_verts)


# -----------------------------------------------------------------------------
# Parametric Staircase Constants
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

# -----------------------------------------------------------------------------
# 1. Structural Wall Feature (Anchoring Wall on X <= 0)
# -----------------------------------------------------------------------------
wall_mesh = bpy.data.meshes.new("Structural_Wall_Mesh")
bm_wall = bmesh.new()
add_box_to_bmesh(
    bm_wall,
    (-0.25, -0.002),
    (-0.40, total_run + 0.50),
    (-0.40, total_rise + 1.00),
)
bmesh.ops.recalc_face_normals(bm_wall, faces=bm_wall.faces)
bm_wall.to_mesh(wall_mesh)
bm_wall.free()

wall_obj = bpy.data.objects.new("Structural_Wall", wall_mesh)
wall_obj.data.materials.append(wall_mat)
bpy.context.scene.collection.objects.link(wall_obj)
wall_obj.parent = root

# Recessed Steel Wall Stringer Plate inside Wall
beam_length = math.sqrt(total_run**2 + total_rise**2) + 0.60
stringer_mesh = bpy.data.meshes.new("Wall_Stringer_Mesh")
bm_str = bmesh.new()
add_box_to_bmesh(
    bm_str,
    (-0.08, -0.005),
    (-beam_length / 2.0, beam_length / 2.0),
    (-0.06, 0.06),
)
rot_str = Matrix.Rotation(stair_angle, 4, "X")
bmesh.ops.transform(bm_str, matrix=rot_str, verts=list(bm_str.verts))
trans_str = Matrix.Translation((
    -0.03,
    total_run / 2.0,
    total_rise / 2.0 - 0.04,
))
bmesh.ops.transform(bm_str, matrix=trans_str, verts=list(bm_str.verts))
bmesh.ops.recalc_face_normals(bm_str, faces=bm_str.faces)
bm_str.to_mesh(stringer_mesh)
bm_str.free()

stringer_obj = bpy.data.objects.new("Structural_Wall_Stringer", stringer_mesh)
stringer_obj.data.materials.append(metal_dark_mat)
bpy.context.scene.collection.objects.link(stringer_obj)
stringer_obj.parent = root

# -----------------------------------------------------------------------------
# 2. Build Floating Steps (Dark Navy Blue) & Details
# -----------------------------------------------------------------------------
for i in range(NUM_STEPS):
    y_center = i * RUN_DEPTH
    z_top = i * RISER_HEIGHT
    z_center = z_top - STEP_THICKNESS / 2.0

    # Main Floating Tread Body
    tread_mesh = bpy.data.meshes.new(f"Tread_Mesh_{i}")
    bm_tread = bmesh.new()
    add_box_to_bmesh(
        bm_tread,
        (0.0, STEP_WIDTH),
        (y_center - STEP_DEPTH / 2.0, y_center + STEP_DEPTH / 2.0),
        (z_top - STEP_THICKNESS, z_top),
    )
    bmesh.ops.recalc_face_normals(bm_tread, faces=bm_tread.faces)
    bm_tread.to_mesh(tread_mesh)
    bm_tread.free()

    tread_obj = bpy.data.objects.new(f"Step_Tread_{i+1:02d}", tread_mesh)
    tread_obj.data.materials.append(navy_mat)
    bev = tread_obj.modifiers.new(name="Bevel", type="BEVEL")
    bev.width = 0.005
    bev.segments = 3
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(30)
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
    bmesh.ops.recalc_face_normals(bm_led, faces=bm_led.faces)
    bm_led.to_mesh(led_mesh)
    bm_led.free()

    led_obj = bpy.data.objects.new(f"LED_Strip_{i+1:02d}", led_mesh)
    led_obj.data.materials.append(led_mat)
    bpy.context.scene.collection.objects.link(led_obj)
    led_obj.parent = root

    # Wall Mounting Plate & Hex Bolts (Supported Wall Side, X=0)
    mount_mesh = bpy.data.meshes.new(f"Wall_Plate_Mesh_{i}")
    bm_mount = bmesh.new()
    add_box_to_bmesh(
        bm_mount,
        (-0.03, 0.001),
        (y_center - 0.11, y_center + 0.11),
        (z_center - 0.065, z_center + 0.065),
    )
    for dy in [-0.075, 0.075]:
        add_quad_cylinder_to_bmesh(
            bm_mount,
            radius=0.010,
            length=0.015,
            center_pos=(-0.035, y_center + dy, z_center),
            axis="X",
            grid_n=4,
        )
    bmesh.ops.recalc_face_normals(bm_mount, faces=bm_mount.faces)
    bm_mount.to_mesh(mount_mesh)
    bm_mount.free()

    mount_obj = bpy.data.objects.new(f"Wall_Mount_{i+1:02d}", mount_mesh)
    mount_obj.data.materials.append(metal_dark_mat)
    bpy.context.scene.collection.objects.link(mount_obj)
    mount_obj.parent = root

    # Glass Standoff Pins (Outer Floating Side, X=STEP_WIDTH)
    standoff_mesh = bpy.data.meshes.new(f"Standoffs_Mesh_{i}")
    bm_standoff = bmesh.new()
    for dy in [-0.09, 0.09]:
        pin_y = y_center + dy
        # Inner spacer cylinder
        add_quad_cylinder_to_bmesh(
            bm_standoff,
            radius=0.018,
            length=0.040,
            center_pos=(STEP_WIDTH + 0.020, pin_y, z_center),
            axis="X",
            grid_n=4,
        )
        # Outer clamping cap disc
        add_quad_cylinder_to_bmesh(
            bm_standoff,
            radius=0.024,
            length=0.012,
            center_pos=(STEP_WIDTH + 0.058, pin_y, z_center),
            axis="X",
            grid_n=4,
        )
    bmesh.ops.recalc_face_normals(bm_standoff, faces=bm_standoff.faces)
    bm_standoff.to_mesh(standoff_mesh)
    bm_standoff.free()

    standoff_obj = bpy.data.objects.new(f"Standoffs_{i+1:02d}", standoff_mesh)
    standoff_obj.data.materials.append(chrome_mat)
    bev = standoff_obj.modifiers.new(name="Bevel", type="BEVEL")
    bev.width = 0.001
    bev.segments = 2
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(30)
    bpy.context.scene.collection.objects.link(standoff_obj)
    standoff_obj.parent = root

# -----------------------------------------------------------------------------
# 3. Structural Glass Guardrail (Balustrade)
# -----------------------------------------------------------------------------
glass_mesh = bpy.data.meshes.new("Glass_Balustrade_Mesh")
bm_glass = bmesh.new()

y_start = -0.15
y_end = total_run + 0.15
z_b_start = y_start * (total_rise / total_run) - 0.08
z_b_end = total_rise + (0.15 * (total_rise / total_run)) - 0.08
z_t_start = z_b_start + 0.98
z_t_end = z_b_end + 0.98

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

bmesh.ops.recalc_face_normals(bm_glass, faces=bm_glass.faces)
bm_glass.to_mesh(glass_mesh)
bm_glass.free()

glass_obj = bpy.data.objects.new("Glass_Balustrade", glass_mesh)
glass_obj.data.materials.append(glass_mat)
bev = glass_obj.modifiers.new(name="Bevel", type="BEVEL")
bev.width = 0.002
bev.segments = 2
bev.limit_method = "ANGLE"
bev.angle_limit = math.radians(30)
bpy.context.scene.collection.objects.link(glass_obj)
glass_obj.parent = root

# -----------------------------------------------------------------------------
# 4. Modern Stainless Steel Handrail & Mounting Brackets
# -----------------------------------------------------------------------------
rail_len = math.sqrt(total_run**2 + total_rise**2) + 0.50
rail_mesh = bpy.data.meshes.new("Handrail_Mesh")
bm_rail = bmesh.new()

rot_rail = Matrix.Rotation(stair_angle, 4, "X")
add_quad_cylinder_to_bmesh(
    bm_rail,
    radius=0.02,
    length=rail_len,
    center_pos=(
        STEP_WIDTH + 0.046,
        total_run / 2.0,
        total_rise / 2.0 + 0.94,
    ),
    axis="Y",
    grid_n=4,
    rot_matrix=rot_rail,
)

bmesh.ops.recalc_face_normals(bm_rail, faces=bm_rail.faces)
bm_rail.to_mesh(rail_mesh)
bm_rail.free()

rail_obj = bpy.data.objects.new("Stainless_Handrail", rail_mesh)
rail_obj.data.materials.append(chrome_mat)
bev = rail_obj.modifiers.new(name="Bevel", type="BEVEL")
bev.width = 0.0015
bev.segments = 2
bev.limit_method = "ANGLE"
bev.angle_limit = math.radians(30)
bpy.context.scene.collection.objects.link(rail_obj)
rail_obj.parent = root

# Handrail Brackets (Clamped along top of glass balustrade)
bracket_indices = [1, 5, 9, 12]
for idx in bracket_indices:
    b_y = idx * RUN_DEPTH
    b_z = idx * RISER_HEIGHT + 0.90

    brack_mesh = bpy.data.meshes.new(f"Bracket_Mesh_{idx}")
    bm_b = bmesh.new()

    # Glass edge top clamp block
    add_box_to_bmesh(
        bm_b,
        (STEP_WIDTH + 0.032, STEP_WIDTH + 0.060),
        (b_y - 0.025, b_y + 0.025),
        (b_z - 0.015, b_z + 0.015),
    )
    # Vertical support stem to handrail
    add_quad_cylinder_to_bmesh(
        bm_b,
        radius=0.007,
        length=0.030,
        center_pos=(STEP_WIDTH + 0.046, b_y, b_z + 0.025),
        axis="Z",
        grid_n=4,
    )

    bmesh.ops.recalc_face_normals(bm_b, faces=bm_b.faces)
    bm_b.to_mesh(brack_mesh)
    bm_b.free()

    brack_obj = bpy.data.objects.new(f"Handrail_Bracket_{idx}", brack_mesh)
    brack_obj.data.materials.append(chrome_mat)
    bpy.context.scene.collection.objects.link(brack_obj)
    brack_obj.parent = root