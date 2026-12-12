import bpy
import math
import mathutils

# Clear default scene
if bpy.context.object:
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# Parameters for the pine needle
length = 0.12  # 12 cm long
num_segments = 140
profile_res = 10

# Curve shape parameters (gentle arc curvature with slight 3D twist)
arc_height = 0.014  # Arc bend magnitude
twist_height = 0.004

# Base cross-section template (flattened triangular/crescent pine needle shape)
base_profile_2d = [
    (0.0, 0.55),     # Top central ridge
    (0.45, 0.40),    # Top right shoulder
    (0.85, 0.05),    # Right edge
    (0.60, -0.35),   # Bottom right
    (0.0, -0.45),    # Bottom center groove/flat
    (-0.60, -0.35),  # Bottom left
    (-0.85, 0.05),   # Left edge
    (-0.45, 0.40),   # Top left shoulder
]

def get_path_point_and_tangent(t):
    """Computes 3D position and tangent vector along the needle length t in [0, 1]."""
    # Arc curve (parabolic / sinusoidal bend)
    x = (t - 0.5) * length
    y = math.sin(math.pi * t) * arc_height
    z = math.sin(math.pi * t * 0.8) * twist_height
    
    # Numerical derivative for tangent
    dt = 0.0001
    t2 = min(1.0, t + dt)
    x2 = (t2 - 0.5) * length
    y2 = math.sin(math.pi * t2) * arc_height
    z2 = math.sin(math.pi * t2 * 0.8) * twist_height
    
    tangent = mathutils.Vector((x2 - x, y2 - y, z2 - z)).normalized()
    pos = mathutils.Vector((x, y, z))
    return pos, tangent

def get_thickness_scale(t):
    """Computes width/thickness scaling along needle (fascicle base, main body, tip taper)."""
    # Fascicle base (t in 0.0 to 0.06)
    if t < 0.06:
        # Papery sheath base with subtle swelling and ridges
        sheath_t = t / 0.06
        ridge = 0.06 * math.sin(sheath_t * math.pi * 4)
        return (1.35 - 0.3 * sheath_t + ridge, 1.2 - 0.2 * sheath_t)
    # Main needle body (t in 0.06 to 0.85)
    elif t <= 0.85:
        body_t = (t - 0.06) / (0.85 - 0.06)
        width_scale = 1.0 - 0.15 * body_t
        thick_scale = 1.0 - 0.20 * body_t
        return (width_scale, thick_scale)
    # Tip taper (t in 0.85 to 1.0)
    else:
        tip_t = (t - 0.85) / 0.15
        # Smooth cubic taper to a fine point
        taper = (1.0 - tip_t) ** 1.8
        return (0.85 * taper + 0.01, 0.80 * taper + 0.01)

# Generate vertices and faces
vertices = []
faces = []

# Initial reference frame vectors
up_ref = mathutils.Vector((0, 0, 1))

# Needle base width/height dimensions (in meters)
base_width = 0.0011   # ~1.1 mm wide
base_height = 0.00075  # ~0.75 mm thick

for i in range(num_segments + 1):
    t = i / num_segments
    pos, tangent = get_path_point_and_tangent(t)
    
    # Construct smooth parallel-transport frame along curve
    normal = tangent.cross(up_ref).normalized()
    if normal.length == 0:
        normal = mathutils.Vector((0, 1, 0))
    binormal = tangent.cross(normal).normalized()
    up_ref = binormal  # Propagate frame smoothly
    
    w_scale, h_scale = get_thickness_scale(t)
    
    # Create cross-section ring vertices
    for px, py in base_profile_2d:
        vx = px * base_width * w_scale
        vy = py * base_height * h_scale
        vert_pos = pos + normal * vx + binormal * vy
        vertices.append(vert_pos)

# Connect ring segments with quad faces
num_profile_pts = len(base_profile_2d)
for i in range(num_segments):
    ring1 = i * num_profile_pts
    ring2 = (i + 1) * num_profile_pts
    for j in range(num_profile_pts):
        j_next = (j + 1) % num_profile_pts
        faces.append([ring1 + j, ring1 + j_next, ring2 + j_next, ring2 + j])

# Cap the base end (t = 0)
base_cap = [j for j in range(num_profile_pts - 1, -1, -1)]
faces.append(base_cap)

# Cap the tip end (t = 1)
tip_start = num_segments * num_profile_pts
tip_cap = [tip_start + j for j in range(num_profile_pts)]
faces.append(tip_cap)

# Create Mesh and Object
mesh = bpy.data.meshes.new("PineNeedle_Mesh")
mesh.from_pydata(vertices, [], faces)
mesh.update()

# Set smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

needle_obj = bpy.data.objects.new("PineNeedle", mesh)
bpy.context.collection.objects.link(needle_obj)

# Create brownish-tan material for natural dried/semi-fresh pine needle look
mat = bpy.data.materials.new(name="PineNeedle_BrownishTan")
mat.use_nodes = True
nodes = mat.node_tree.nodes

# Set Principled BSDF color properties
bsdf = nodes.get("Principled BSDF")
if bsdf:
    # Subtle brownish-tan color (sRGB converted roughly to linear)
    bsdf.inputs['Base Color'].default_value = (0.38, 0.25, 0.14, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.55

needle_obj.data.materials.append(mat)

# Select object
bpy.context.view_layer.objects.active = needle_obj
needle_obj.select_set(True)
