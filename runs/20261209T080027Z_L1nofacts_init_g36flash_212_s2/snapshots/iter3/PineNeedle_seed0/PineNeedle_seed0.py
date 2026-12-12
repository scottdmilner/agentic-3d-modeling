import bpy
import math
import mathutils

# Clear default scene
if bpy.context.object:
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# Parameters for the pine needle
length = 0.16  # 16 cm long
num_segments = 120
num_profile = 10

def get_path_data(t):
    """Computes 3D position along the needle length t in [0, 1]."""
    t_clamped = max(0.0, min(1.0, t))
    # Gentle arc curvature in XY plane
    x = (t_clamped - 0.5) * length
    y = math.sin(math.pi * t_clamped) * 0.015
    # Subtle 3D twist/S-curve in Z
    z = math.sin(math.pi * t_clamped * 1.2) * 0.003
    return mathutils.Vector((x, y, z))

def get_tangent(t):
    """Computes normalized tangent vector along the curve."""
    dt = 0.0001
    p1 = get_path_data(max(0.0, t - dt))
    p2 = get_path_data(min(1.0, t + dt))
    tangent = p2 - p1
    if tangent.length < 1e-8:
        return mathutils.Vector((1, 0, 0))
    return tangent.normalized()

def get_profile_point(angle):
    """Base 2D cross-section template (flattened rounded needle shape with top ridge)."""
    rx = math.cos(angle)
    ry = math.sin(angle) * 0.5  # Flattened height
    if ry > 0:
        ry += 0.15 * math.sin(angle)  # Central top ridge
    return rx, ry

def get_scale(t):
    """Computes width/height dimensions along length, handling sheath, body, and taper."""
    t_clamped = max(0.0, min(1.0, t))
    base_w = 0.0012  # ~1.2 mm wide
    base_h = 0.0008  # ~0.8 mm thick

    if t_clamped < 0.05:
        # Fascicle sheath base
        st = t_clamped / 0.05
        w_fac = 1.35 - 0.35 * st
        h_fac = 1.25 - 0.25 * st
    elif t_clamped > 0.85:
        # Tip taper
        tt = (t_clamped - 0.85) / 0.15
        tt = max(0.0, min(1.0, tt))
        taper = max(0.0, 1.0 - tt) ** 1.5
        w_fac = 0.85 * taper + 0.02
        h_fac = 0.85 * taper + 0.02
    else:
        # Main needle body taper
        bt = (t_clamped - 0.05) / 0.80
        w_fac = 1.0 - 0.15 * bt
        h_fac = 1.0 - 0.15 * bt

    return base_w * w_fac, base_h * h_fac

# Build geometry
vertices = []
faces = []

profile_angles = [i * 2.0 * math.pi / num_profile for i in range(num_profile)]
up_ref = mathutils.Vector((0, 0, 1))

for i in range(num_segments + 1):
    t = i / num_segments
    pos = get_path_data(t)
    tangent = get_tangent(t)

    # Frame alignment (parallel transport approximation)
    right = tangent.cross(up_ref)
    if right.length < 1e-5:
        right = mathutils.Vector((0, 1, 0))
    else:
        right.normalize()

    normal = right.cross(tangent).normalized()
    up_ref = normal

    w, h = get_scale(t)

    # Ring vertices
    for angle in profile_angles:
        px, py = get_profile_point(angle)
        vx = right * (px * w)
        vy = normal * (py * h)
        vertices.append(pos + vx + vy)

# Connect ring quad faces
for i in range(num_segments):
    ring1 = i * num_profile
    ring2 = (i + 1) * num_profile
    for j in range(num_profile):
        j_next = (j + 1) % num_profile
        faces.append([ring1 + j, ring1 + j_next, ring2 + j_next, ring2 + j])

# End caps
base_cap = [j for j in range(num_profile - 1, -1, -1)]
faces.append(base_cap)

tip_start = num_segments * num_profile
tip_cap = [tip_start + j for j in range(num_profile)]
faces.append(tip_cap)

# Create Mesh and Object
mesh = bpy.data.meshes.new("PineNeedle_Mesh")
mesh.from_pydata(vertices, [], faces)
mesh.update()

for p in mesh.polygons:
    p.use_smooth = True

needle_obj = bpy.data.objects.new("PineNeedle", mesh)
bpy.context.collection.objects.link(needle_obj)

# Create brownish-tan material
mat = bpy.data.materials.new(name="PineNeedle_BrownishTan")
mat.use_nodes = True
nodes = mat.node_tree.nodes

bsdf = nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs['Base Color'].default_value = (0.40, 0.26, 0.15, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.55

needle_obj.data.materials.append(mat)

# Select object
bpy.context.view_layer.objects.active = needle_obj
needle_obj.select_set(True)