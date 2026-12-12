import math
import bmesh
import bpy
from mathutils import Matrix, Vector

# Clear existing objects in scene
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

for block in bpy.data.meshes:
    bpy.data.meshes.remove(block)
for block in bpy.data.materials:
    bpy.data.materials.remove(block)

bpy.context.scene.cursor.location = (0, 0, 0)


# Helper: Material creation
def make_material(name, color, roughness=0.5, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat


mat_dark_gloss = make_material(
    "DarkGloss", (0.02, 0.02, 0.025, 1.0), roughness=0.15, metallic=0.1
)
mat_off_white = make_material(
    "OffWhiteFabric", (0.91, 0.89, 0.84, 1.0), roughness=0.75, metallic=0.0
)
mat_brass = make_material(
    "BrassAccent", (0.72, 0.55, 0.22, 1.0), roughness=0.25, metallic=0.9
)
mat_bulb = make_material(
    "BulbGlass", (0.98, 0.95, 0.88, 1.0), roughness=0.10, metallic=0.0
)
mat_dark_rim = make_material(
    "DarkRim", (0.015, 0.015, 0.018, 1.0), roughness=0.4, metallic=0.0
)


# Helper: Revolve a 2D profile (r, z) around the Z-axis
def add_revolved_profile(
    bm, profile_points, n_segments=64, mat_idx=0, closed=False
):
    pts = list(profile_points)
    if closed and len(pts) > 1 and pts[0] == pts[-1]:
        pts.pop()

    ring_verts = []
    for r, z in pts:
        if abs(r) < 1e-6:
            v = bm.verts.new((0.0, 0.0, z))
            ring_verts.append([v])
        else:
            ring = []
            for i in range(n_segments):
                angle = 2.0 * math.pi * i / n_segments
                x = r * math.cos(angle)
                y = r * math.sin(angle)
                v = bm.verts.new((x, y, z))
                ring.append(v)
            ring_verts.append(ring)

    num_pts = len(pts)
    num_steps = num_pts if closed else num_pts - 1

    for i in range(num_steps):
        i_next = (i + 1) % num_pts
        rv1 = ring_verts[i]
        rv2 = ring_verts[i_next]

        if len(rv1) == 1 and len(rv2) > 1:
            center = rv1[0]
            for j in range(n_segments):
                v_curr = rv2[j]
                v_next = rv2[(j + 1) % n_segments]
                f = bm.faces.new([center, v_curr, v_next])
                f.material_index = mat_idx
                f.smooth = True
        elif len(rv1) > 1 and len(rv2) == 1:
            center = rv2[0]
            for j in range(n_segments):
                v_curr = rv1[j]
                v_next = rv1[(j + 1) % n_segments]
                f = bm.faces.new([v_curr, center, v_next])
                f.material_index = mat_idx
                f.smooth = True
        elif len(rv1) > 1 and len(rv2) > 1:
            for j in range(n_segments):
                v1_curr = rv1[j]
                v1_next = rv1[(j + 1) % n_segments]
                v2_curr = rv2[j]
                v2_next = rv2[(j + 1) % n_segments]
                f = bm.faces.new([v1_curr, v1_next, v2_next, v2_curr])
                f.material_index = mat_idx
                f.smooth = True


# Helper: Cylinder connecting two 3D points
def add_cylinder_between_points(
    bm, p1, p2, radius, n_segments=16, mat_idx=0
):
    v1 = Vector(p1)
    v2 = Vector(p2)
    vec = v2 - v1
    length = vec.length
    if length < 1e-6:
        return
    dir_vec = vec.normalized()

    up = Vector((0, 0, 1))
    if abs(dir_vec.dot(up)) > 0.99:
        up = Vector((1, 0, 0))
    right = dir_vec.cross(up).normalized()
    up = right.cross(dir_vec).normalized()

    ring1 = []
    ring2 = []
    for i in range(n_segments):
        angle = 2.0 * math.pi * i / n_segments
        offset = right * (radius * math.cos(angle)) + up * (
            radius * math.sin(angle)
        )
        v_a = bm.verts.new(v1 + offset)
        v_b = bm.verts.new(v2 + offset)
        ring1.append(v_a)
        ring2.append(v_b)

    for i in range(n_segments):
        v1_c, v1_n = ring1[i], ring1[(i + 1) % n_segments]
        v2_c, v2_n = ring2[i], ring2[(i + 1) % n_segments]
        f = bm.faces.new([v1_c, v1_n, v2_n, v2_c])
        f.material_index = mat_idx
        f.smooth = True

    f1 = bm.faces.new(list(reversed(ring1)))
    f1.material_index = mat_idx
    f1.smooth = True

    f2 = bm.faces.new(ring2)
    f2.material_index = mat_idx
    f2.smooth = True


# Helper: Axis-aligned box
def add_box(bm, center, size, mat_idx=0):
    dx, dy, dz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    corners = [
        Vector((-dx, -dy, -dz)),
        Vector((dx, -dy, -dz)),
        Vector((dx, dy, -dz)),
        Vector((-dx, dy, -dz)),
        Vector((-dx, -dy, dz)),
        Vector((dx, -dy, dz)),
        Vector((dx, dy, dz)),
        Vector((-dx, dy, dz)),
    ]
    c_vec = Vector(center)
    verts = [bm.verts.new(c_vec + c) for c in corners]

    faces_idx = [
        (0, 1, 2, 3),
        (4, 7, 6, 5),
        (0, 4, 5, 1),
        (1, 5, 6, 2),
        (2, 6, 7, 3),
        (3, 7, 4, 0),
    ]

    for fi in faces_idx:
        f = bm.faces.new([verts[i] for i in fi])
        f.material_index = mat_idx
        f.smooth = False


# Create Master BMesh
bm = bmesh.new()

# 1. Base Assembly: Flat Circular Foot Plate & Glossy Dark Truncated Cone
base_profile = [
    (0.000, 0.000),  # Foot plate bottom center
    (0.114, 0.000),  # Foot plate outer radius
    (0.118, 0.002),  # Bottom chamfer
    (0.118, 0.010),  # Side wall
    (0.114, 0.014),  # Top chamfer
    (0.088, 0.014),  # Flat step onto truncated cone base
    (0.088, 0.015),
    (0.084, 0.020),  # Fillet curve into cone slope
    (0.044, 0.086),  # Truncated cone main slope
    (0.038, 0.092),  # Top shoulder bevel
    (0.024, 0.094),  # Top platform
]
add_revolved_profile(
    bm, base_profile, n_segments=64, mat_idx=0, closed=False
)

# 2. Metallic Brass Collar / Transition Ring
brass_collar_profile = [
    (0.024, 0.094),
    (0.027, 0.097),
    (0.022, 0.100),
    (0.012, 0.100),
]
add_revolved_profile(
    bm, brass_collar_profile, n_segments=64, mat_idx=2, closed=False
)

# 3. Short Dark Stem
stem_profile = [
    (0.012, 0.100),
    (0.012, 0.280),
    (0.015, 0.284),  # Upper accent ring
    (0.012, 0.288),
]
add_revolved_profile(
    bm, stem_profile, n_segments=64, mat_idx=0, closed=False
)

# 4. Socket Housing & Rotary Switch Knob
socket_profile = [
    (0.012, 0.288),
    (0.019, 0.294),
    (0.019, 0.345),
    (0.021, 0.348),
    (0.010, 0.348),
]
add_revolved_profile(
    bm, socket_profile, n_segments=64, mat_idx=2, closed=False
)

# Switch turn key
add_cylinder_between_points(
    bm,
    (0.018, 0.0, 0.320),
    (0.038, 0.0, 0.320),
    radius=0.003,
    n_segments=12,
    mat_idx=2,
)
add_box(bm, center=(0.042, 0.0, 0.320), size=(0.006, 0.016, 0.005), mat_idx=2)

# 5. Internal Light Bulb
bulb_profile = [
    (0.010, 0.348),
    (0.010, 0.365),
    (0.014, 0.370),
    (0.032, 0.405),
    (0.030, 0.435),
    (0.016, 0.455),
    (0.000, 0.460),
]
add_revolved_profile(
    bm, bulb_profile, n_segments=64, mat_idx=3, closed=False
)

# 6. Tapered Conical Fabric Shade Body (Off-White)
shade_profile = [
    (0.162, 0.300),  # Inner bottom
    (0.165, 0.300),  # Outer bottom
    (0.100, 0.500),  # Outer top
    (0.097, 0.500),  # Inner top
    (0.162, 0.300),  # Closed profile shell
]
add_revolved_profile(
    bm, shade_profile, n_segments=64, mat_idx=1, closed=True
)

# 7. Dark Trim Rims (Top and Bottom Shade Borders)
top_rim_profile = [
    (0.1008, 0.490),
    (0.1008, 0.503),
    (0.0962, 0.503),
    (0.0962, 0.490),
    (0.1008, 0.490),
]
add_revolved_profile(
    bm, top_rim_profile, n_segments=64, mat_idx=4, closed=True
)

bottom_rim_profile = [
    (0.1658, 0.312),
    (0.1658, 0.297),
    (0.1612, 0.297),
    (0.1612, 0.312),
    (0.1658, 0.312),
]
add_revolved_profile(
    bm, bottom_rim_profile, n_segments=64, mat_idx=4, closed=True
)

# 8. Shade Support Frame (Harp Post, Spider Arms & Brass Finial)
harp_post_profile = [
    (0.004, 0.348),
    (0.004, 0.500),
]
add_revolved_profile(
    bm, harp_post_profile, n_segments=32, mat_idx=2, closed=False
)

finial_profile = [
    (0.014, 0.500),
    (0.014, 0.504),
    (0.006, 0.507),
    (0.012, 0.516),
    (0.007, 0.524),
    (0.000, 0.527),
]
add_revolved_profile(
    bm, finial_profile, n_segments=48, mat_idx=2, closed=False
)

# Radial Spider Spokes (3-way mount)
for k in range(3):
    angle = k * (2.0 * math.pi / 3.0)
    p1 = (0.004 * math.cos(angle), 0.004 * math.sin(angle), 0.500)
    p2 = (0.0965 * math.cos(angle), 0.0965 * math.sin(angle), 0.500)
    add_cylinder_between_points(
        bm, p1, p2, radius=0.002, n_segments=12, mat_idx=2
    )

# 9. Base Power Cord Detail
cord_pts = [
    (-0.115, 0.00, 0.006),
    (-0.135, 0.00, 0.004),
    (-0.160, 0.01, 0.002),
    (-0.200, 0.03, 0.001),
    (-0.250, 0.06, 0.000),
]
for i in range(len(cord_pts) - 1):
    add_cylinder_between_points(
        bm, cord_pts[i], cord_pts[i + 1], radius=0.0035, n_segments=12, mat_idx=0
    )

# Finalize Mesh & Create Object
mesh = bpy.data.meshes.new("DeskLampMesh")
obj = bpy.data.objects.new("DeskLamp", mesh)
bpy.context.collection.objects.link(obj)

# Assign Material Slots
obj.data.materials.append(mat_dark_gloss)  # Slot 0
obj.data.materials.append(mat_off_white)  # Slot 1
obj.data.materials.append(mat_brass)  # Slot 2
obj.data.materials.append(mat_bulb)  # Slot 3
obj.data.materials.append(mat_dark_rim)  # Slot 4

# Write BMesh to Mesh
bm.to_mesh(mesh)
bm.free()
mesh.update()

# Set Active Object & Smooth Shading
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
bpy.ops.object.shade_smooth()
