import math
import bmesh
import bpy

# -----------------------------------------------------------------------------
# Clean Scene
# -----------------------------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)


# -----------------------------------------------------------------------------
# Cross-Section Generator
# -----------------------------------------------------------------------------
def create_ring_verts(y_raw, w, h, r, y_pivot, angle_rad, num_corner_pts=4):
    """Generates a smooth rounded rectangular profile with high vertex density."""
    r = min(r, max(w - 0.0001, 0.0001), max(h - 0.0001, 0.0001))
    cx = max(0.0, w - r)
    cz = max(0.0, h - r)

    raw_coords = []

    # Corner 1: Top-Right (0 to 90 deg)
    for i in range(num_corner_pts):
        ang = (math.pi / 2) * (i / (num_corner_pts - 1))
        raw_coords.append((cx + r * math.cos(ang), cz + r * math.sin(ang)))

    # Corner 2: Top-Left (90 to 180 deg)
    for i in range(num_corner_pts):
        ang = (math.pi / 2) + (math.pi / 2) * (i / (num_corner_pts - 1))
        raw_coords.append((-cx + r * math.cos(ang), cz + r * math.sin(ang)))

    # Corner 3: Bottom-Left (180 to 270 deg)
    for i in range(num_corner_pts):
        ang = math.pi + (math.pi / 2) * (i / (num_corner_pts - 1))
        raw_coords.append((-cx + r * math.cos(ang), -cz + r * math.sin(ang)))

    # Corner 4: Bottom-Right (270 to 360 deg)
    for i in range(num_corner_pts):
        ang = 1.5 * math.pi + (math.pi / 2) * (i / (num_corner_pts - 1))
        raw_coords.append((cx + r * math.cos(ang), -cz + r * math.sin(ang)))

    # Rotate blade downwards around X axis if below pivot
    verts = []
    for x, z in raw_coords:
        if y_raw < y_pivot:
            dy = y_raw - y_pivot
            y_rot = y_pivot + dy * math.cos(angle_rad) - z * math.sin(angle_rad)
            z_rot = dy * math.sin(angle_rad) + z * math.cos(angle_rad)
        else:
            y_rot = y_raw
            z_rot = z
        verts.append((x, y_rot, z_rot))

    return verts


# -----------------------------------------------------------------------------
# Build Spatula Base Geometry
# -----------------------------------------------------------------------------
mesh = bpy.data.meshes.new("SpatulaMesh")
spatula_obj = bpy.data.objects.new("Spatula", mesh)
bpy.context.collection.objects.link(spatula_obj)

y_pivot = -0.015
blade_angle = math.radians(-10.0)

# Station profile definitions: (y_pos, half_width, half_thickness, corner_radius)
stations = [
    (0.160, 0.0030, 0.0030, 0.0020),
    (0.155, 0.0100, 0.0045, 0.0030),
    (0.145, 0.0130, 0.0050, 0.0035),
    (0.120, 0.0130, 0.0050, 0.0035),
    (0.080, 0.0110, 0.0045, 0.0030),
    (0.030, 0.0095, 0.0040, 0.0028),
    (-0.010, 0.0095, 0.0038, 0.0025),
    (-0.020, 0.0120, 0.0032, 0.0020),
    (-0.035, 0.0250, 0.0022, 0.0015),
    (-0.050, 0.0375, 0.0018, 0.0012),
    (-0.090, 0.0375, 0.0016, 0.0010),
    (-0.130, 0.0375, 0.0012, 0.0008),
    (-0.142, 0.0370, 0.0008, 0.0005),
    (-0.148, 0.0340, 0.0005, 0.0003),
]

bm = bmesh.new()

ring_vert_objs = []
for st in stations:
    v_coords = create_ring_verts(
        st[0], st[1], st[2], st[3], y_pivot, blade_angle, num_corner_pts=4
    )
    r_verts = [bm.verts.new(pt) for pt in v_coords]
    ring_vert_objs.append(r_verts)

# Connect adjacent cross-section loops with quads
for i in range(len(ring_vert_objs) - 1):
    r1 = ring_vert_objs[i]
    r2 = ring_vert_objs[i + 1]
    n = len(r1)
    for j in range(n):
        j_next = (j + 1) % n
        bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

# Create caps for handle end and blade edge
bm.faces.new(reversed(ring_vert_objs[0]))
bm.faces.new(ring_vert_objs[-1])

bm.to_mesh(mesh)
bm.free()


# -----------------------------------------------------------------------------
# Smooth Base Mesh FIRST (to provide dense topology for circular cut)
# -----------------------------------------------------------------------------
bpy.ops.object.select_all(action="DESELECT")
spatula_obj.select_set(True)
bpy.context.view_layer.objects.active = spatula_obj

subsurf_mod = spatula_obj.modifiers.new(name="Subsurf", type="SUBSURF")
subsurf_mod.levels = 2
subsurf_mod.render_levels = 2
bpy.ops.object.modifier_apply(modifier=subsurf_mod.name)


# -----------------------------------------------------------------------------
# Cut Perfect Circular Hanging Hole in Handle
# -----------------------------------------------------------------------------
# High-resolution cylinder (64 vertices) for a smooth circular cutout
bpy.ops.mesh.primitive_cylinder_add(
    radius=0.0045,
    depth=0.04,
    vertices=64,
    location=(0, 0.135, 0),
    rotation=(0, 0, 0),
)
hole_cutter = bpy.context.active_object

bool_mod = spatula_obj.modifiers.new(name="HoleCut", type="BOOLEAN")
bool_mod.object = hole_cutter
bool_mod.operation = "DIFFERENCE"
bool_mod.solver = "EXACT"

bpy.context.view_layer.objects.active = spatula_obj
bpy.ops.object.modifier_apply(modifier=bool_mod.name)

bpy.data.objects.remove(hole_cutter, do_unlink=True)


# -----------------------------------------------------------------------------
# Bevel and Smooth Shading
# -----------------------------------------------------------------------------
bevel_mod = spatula_obj.modifiers.new(name="Bevel", type="BEVEL")
bevel_mod.width = 0.0003
bevel_mod.segments = 2
bevel_mod.limit_method = "ANGLE"
bevel_mod.angle_limit = math.radians(35)
bpy.ops.object.modifier_apply(modifier=bevel_mod.name)

bpy.ops.object.select_all(action="DESELECT")
spatula_obj.select_set(True)
bpy.context.view_layer.objects.active = spatula_obj
bpy.ops.object.shade_smooth()

for p in spatula_obj.data.polygons:
    p.use_smooth = True


# -----------------------------------------------------------------------------
# Uniform Dark Brown Material
# -----------------------------------------------------------------------------
mat = bpy.data.materials.new(name="DarkBrownSpatula")
mat.use_nodes = True

nodes = mat.node_tree.nodes
principled = nodes.get("Principled BSDF")

if principled:
    principled.inputs["Base Color"].default_value = (0.10, 0.05, 0.025, 1.0)
    principled.inputs["Roughness"].default_value = 0.35

spatula_obj.data.materials.append(mat)