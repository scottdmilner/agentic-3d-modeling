import bpy
import bmesh
import math
from collections import defaultdict

# -----------------------------------------------------------------------------
# 1. Clear Existing Scene
# -----------------------------------------------------------------------------
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for block in list(bpy.data.meshes):
    bpy.data.meshes.remove(block)
for block in list(bpy.data.materials):
    bpy.data.materials.remove(block)
for block in list(bpy.data.cameras):
    bpy.data.cameras.remove(block)
for block in list(bpy.data.lights):
    bpy.data.lights.remove(block)

# -----------------------------------------------------------------------------
# 2. Parametric 2D Profile Generation (Right Half, X >= 0)
# -----------------------------------------------------------------------------
verts_2d = []
faces_2d = []

def add_v2d(x, z):
    idx = len(verts_2d)
    verts_2d.append((x, z))
    return idx

# --- HOLE & HEAD REGION ---
Z_c = 0.135       # Center of hanging hole
r_in = 0.0055     # Inner hole radius (11mm diameter hole)
r_out = 0.0120    # Outer radius of handle top head

# 9 inner hole vertices for right half (i = 0..8, angle 0 to pi)
v_in_idx = []
for i in range(9):
    angle = i * math.pi / 8.0
    x = r_in * math.sin(angle)
    z = Z_c + r_in * math.cos(angle)
    v_in_idx.append(add_v2d(x, z))

# Outer boundary vertices for head region (i = 0..7)
v_out_idx = []
# Top semicircular arc (i = 0..4)
for i in range(5):
    angle = i * math.pi / 8.0
    x = r_out * math.sin(angle)
    z = Z_c + r_out * math.cos(angle)
    v_out_idx.append(add_v2d(x, z))

# Tapering lower head boundary into handle shaft (i = 5..7)
v_out_idx.append(add_v2d(0.0110, 0.1235))
v_out_idx.append(add_v2d(0.0100, 0.1120))
v_out_idx.append(add_v2d(0.0090, 0.0950))

# Stem vertices on symmetry axis X=0
v_stem_1 = add_v2d(0.0, 0.1120)
v_stem_2 = add_v2d(0.0, 0.0950)

# Build Quads/Tris around hole:
# Upper ring quads (i = 0..5)
for i in range(6):
    faces_2d.append((v_in_idx[i], v_out_idx[i], v_out_idx[i+1], v_in_idx[i+1]))

# Lower head transition quads
faces_2d.append((v_in_idx[6], v_out_idx[6], v_stem_1, v_in_idx[7]))
faces_2d.append((v_in_idx[7], v_stem_1, v_in_idx[8]))  # Small corner transition tri
faces_2d.append((v_stem_1, v_out_idx[6], v_out_idx[7], v_stem_2))

# --- HANDLE SHAFT, NECK & BLADE REGION ---
# Z height and half-width profile levels from handle down to blade tip
z_levels = [
    (0.060,  0.0090),   # Handle shaft upper
    (0.020,  0.0090),   # Handle shaft mid
    (-0.020, 0.0095),   # Handle base
    (-0.050, 0.0180),   # Neck flare
    (-0.080, 0.0280),   # Blade top
    (-0.110, 0.0320),   # Blade body mid
    (-0.140, 0.0330),   # Blade body lower
    (-0.155, 0.0335),   # Blade near tip
    (-0.160, 0.0335)    # Blade scraping tip edge
]

last_center = v_stem_2
last_edge = v_out_idx[7]

for z, w in z_levels:
    c_idx = add_v2d(0.0, z)
    e_idx = add_v2d(w, z)
    faces_2d.append((last_center, last_edge, e_idx, c_idx))
    last_center = c_idx
    last_edge = e_idx

# -----------------------------------------------------------------------------
# 3. 3D Solid Mesh Construction via BMesh
# -----------------------------------------------------------------------------
def get_half_thickness(z):
    if z >= -0.02:
        return 0.0040  # 8mm handle thickness
    elif z >= -0.08:
        # Smooth transition from handle thickness to blade thickness
        t = (z - (-0.02)) / (-0.08 - (-0.02))
        return 0.0040 + t * (0.0016 - 0.0040)
    elif z >= -0.155:
        return 0.0015  # 3mm blade thickness
    else:
        # Taper to thin scraping front edge
        t = (z - (-0.155)) / (-0.160 - (-0.155))
        return 0.0015 + t * (0.0006 - 0.0015)

def get_y_bend(z):
    if z >= -0.02:
        return 0.0
    else:
        # Smooth ergonomic forward tilt curve for the spatula blade
        factor = min(1.0, (-0.02 - z) / 0.14)
        return -0.012 * math.sin(factor * math.pi / 2.0)

bm = bmesh.new()

front_verts = []
back_verts = []

# Generate 3D front (+Y) and back (-Y) vertices
for x, z in verts_2d:
    ht = get_half_thickness(z)
    yb = get_y_bend(z)
    
    v_f = bm.verts.new((x, yb + ht, z))
    front_verts.append(v_f)
    
    v_b = bm.verts.new((x, yb - ht, z))
    back_verts.append(v_b)

bm.verts.ensure_lookup_table()

# Create front and back faces with opposing winding directions
for f in faces_2d:
    if len(f) == 4:
        v0, v1, v2, v3 = f
        bm.faces.new((front_verts[v0], front_verts[v1], front_verts[v2], front_verts[v3]))
        bm.faces.new((back_verts[v3], back_verts[v2], back_verts[v1], back_verts[v0]))
    elif len(f) == 3:
        v0, v1, v2 = f
        bm.faces.new((front_verts[v0], front_verts[v1], front_verts[v2]))
        bm.faces.new((back_verts[v2], back_verts[v1], back_verts[v0]))

# Bridge inner hanging hole wall
for i in range(8):
    u = v_in_idx[i]
    v = v_in_idx[i+1]
    bm.faces.new((back_verts[u], back_verts[v], front_verts[v], front_verts[u]))

# Identify outer perimeter edges and bridge side walls
edge_count = defaultdict(int)
for f in faces_2d:
    n = len(f)
    for i in range(n):
        u, v = f[i], f[(i+1)%n]
        edge_key = tuple(sorted((u, v)))
        edge_count[edge_key] += 1

hole_edges = set(tuple(sorted((v_in_idx[h_i], v_in_idx[h_i+1]))) for h_i in range(8))

for f in faces_2d:
    n = len(f)
    for i in range(n):
        u, v = f[i], f[(i+1)%n]
        edge_key = tuple(sorted((u, v)))
        if edge_count[edge_key] == 1:
            is_hole = edge_key in hole_edges
            is_sym = (verts_2d[u][0] < 1e-5 and verts_2d[v][0] < 1e-5)
            
            if not is_hole and not is_sym:
                bm.faces.new((front_verts[u], front_verts[v], back_verts[v], back_verts[u]))

# Convert bmesh to object
mesh = bpy.data.meshes.new("SpatulaMesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("KitchenSpatula", mesh)
bpy.context.collection.objects.link(obj)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# Smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

# -----------------------------------------------------------------------------
# 4. Modifiers Setup (Mirror & Subdivision Surface)
# -----------------------------------------------------------------------------
mirror_mod = obj.modifiers.new(name="Mirror", type='MIRROR')
mirror_mod.use_axis[0] = True
mirror_mod.use_clip = True
mirror_mod.merge_threshold = 0.0002

subsurf_mod = obj.modifiers.new(name="Subsurface", type='SUBSURF')
subsurf_mod.levels = 2
subsurf_mod.render_levels = 2

# -----------------------------------------------------------------------------
# 5. Uniform Dark Brown Material Assignment
# -----------------------------------------------------------------------------
mat = bpy.data.materials.new(name="DarkBrownSpatulaMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
principled = nodes.get("Principled BSDF")

if principled:
    # Rich dark brown wood/silicone color
    if "Base Color" in principled.inputs:
        principled.inputs["Base Color"].default_value = (0.045, 0.018, 0.008, 1.0)
    if "Roughness" in principled.inputs:
        principled.inputs["Roughness"].default_value = 0.35
    if "Metallic" in principled.inputs:
        principled.inputs["Metallic"].default_value = 0.0

obj.data.materials.append(mat)

# -----------------------------------------------------------------------------
# 6. Three-Quarter Perspective Camera & Studio Lighting
# -----------------------------------------------------------------------------
cam_data = bpy.data.cameras.new("ThreeQuarterCamera")
cam_obj = bpy.data.objects.new("ThreeQuarterCamera", cam_data)
bpy.context.collection.objects.link(cam_obj)

cam_obj.location = (0.32, -0.42, 0.12)
cam_obj.rotation_euler = (math.radians(72.0), math.radians(0.0), math.radians(36.0))
bpy.context.scene.camera = cam_obj

# Key light
key_light_data = bpy.data.lights.new(name="KeyLight", type='SUN')
key_light_data.energy = 3.5