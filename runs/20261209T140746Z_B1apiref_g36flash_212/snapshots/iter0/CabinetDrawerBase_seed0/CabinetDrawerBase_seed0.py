import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing objects and data
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for mesh in bpy.data.meshes:
    bpy.data.meshes.remove(mesh)
for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

bpy.context.scene.cursor.location = (0, 0, 0)

def clean_poly(poly):
    """Remove redundant consecutive duplicate points from a 2D polygon."""
    cleaned = []
    for p in poly:
        if not cleaned or (abs(p[0] - cleaned[-1][0]) > 1e-5 or abs(p[1] - cleaned[-1][1]) > 1e-5):
            cleaned.append(p)
    if len(cleaned) > 1 and abs(cleaned[0][0] - cleaned[-1][0]) < 1e-5 and abs(cleaned[0][1] - cleaned[-1][1]) < 1e-5:
        cleaned.pop()
    return cleaned

def add_prism_to_bmesh(bm, poly_2d, depth_min, depth_max, axis='Y'):
    """
    Extrude a closed 2D polygon into a solid 3D prism within a BMesh.
    axis defines the extrusion direction ('X', 'Y', or 'Z').
    """
    poly_2d = clean_poly(poly_2d)
    n = len(poly_2d)
    if n < 3:
        return []
        
    def get_vec(u, v, d):
        if axis == 'Y':
            return Vector((u, d, v))
        elif axis == 'X':
            return Vector((d, u, v))
        else: # 'Z'
            return Vector((u, v, d))

    verts_min = [bm.verts.new(get_vec(u, v, depth_min)) for u, v in poly_2d]
    verts_max = [bm.verts.new(get_vec(u, v, depth_max)) for u, v in poly_2d]
    
    faces_created = []
    
    # Cap faces
    try:
        f1 = bm.faces.new(verts_max)
        faces_created.append(f1)
    except ValueError:
        pass
        
    try:
        f2 = bm.faces.new(list(reversed(verts_min)))
        faces_created.append(f2)
    except ValueError:
        pass
        
    # Side faces
    for i in range(n):
        i_next = (i + 1) % n
        try:
            f_side = bm.faces.new([verts_min[i], verts_min[i_next], verts_max[i_next], verts_max[i]])
            faces_created.append(f_side)
        except ValueError:
            pass
            
    return faces_created

# Cabinet Drawer Box Dimensions
W = 0.44           # Total width (X)
D = 0.50           # Total depth (Y)
H_back = 0.18      # Back panel height (Z)
H_front = 0.09     # Front panel height (Z)
T = 0.014          # Solid wood panel thickness (14mm)
groove_d = 0.005   # Dado groove inset depth
bot_z = 0.012      # Bottom panel offset height
bot_t = 0.006      # Bottom panel thickness (6mm)

bm = bmesh.new()

# ---------------------------------------------------------
# 1. Back Panel (Axis Y: extruded from -D/2 to -D/2 + T)
# ---------------------------------------------------------
N_back = 5
fh_b = H_back / N_back

poly_back = [(-W/2 + T, 0.0), (W/2 - T, 0.0)]
for i in range(N_back):
    v0 = i * fh_b
    v1 = (i + 1) * fh_b
    if i % 2 == 0:
        poly_back.append((W/2 - T, v1))
    else:
        poly_back.append((W/2 - T, v0))
        poly_back.append((W/2, v0))
        poly_back.append((W/2, v1))
        poly_back.append((W/2 - T, v1))

poly_back.append((-W/2 + T, H_back))
for i in range(N_back - 1, -1, -1):
    v0 = i * fh_b
    v1 = (i + 1) * fh_b
    if i % 2 == 0:
        poly_back.append((-W/2 + T, v0))
    else:
        poly_back.append((-W/2 + T, v1))
        poly_back.append((-W/2, v1))
        poly_back.append((-W/2, v0))
        poly_back.append((-W/2 + T, v0))

add_prism_to_bmesh(bm, poly_back, -D/2, -D/2 + T, axis='Y')

# ---------------------------------------------------------
# 2. Front Panel (Axis Y: extruded from D/2 - T to D/2)
# ---------------------------------------------------------
N_front = 3
fh_f = H_front / N_front

poly_front = [(-W/2 + T, 0.0), (W/2 - T, 0.0)]
for j in range(N_front):
    v0 = j * fh_f
    v1 = (j + 1) * fh_f
    if j % 2 == 0:
        poly_front.append((W/2 - T, v1))
    else:
        poly_front.append((W/2 - T, v0))
        poly_front.append((W/2, v0))
        poly_front.append((W/2, v1))
        poly_front.append((W/2 - T, v1))

scoop_w = 0.10
scoop_d = 0.022
scoop_half = scoop_w / 2.0

poly_front.append((scoop_half, H_front))
scoop_steps = 12
for k in range(scoop_steps + 1):
    t_val = k / scoop_steps
    u = scoop_half * (1.0 - 2.0 * t_val)
    v = H_front - scoop_d * (0.5 + 0.5 * math.cos(math.pi * (1.0 - 2.0 * t_val)))
    poly_front.append((u, v))

poly_front.append((-W/2 + T, H_front))
for j in range(N_front - 1, -1, -1):
    v0 = j * fh_f
    v1 = (j + 1) * fh_f
    if j % 2 == 0:
        poly_front.append((-W/2 + T, v0))
    else:
        poly_front.append((-W/2 + T, v1))
        poly_front.append((-W/2, v1))
        poly_front.append((-W/2, v0))
        poly_front.append((-W/2 + T, v0))

add_prism_to_bmesh(bm, poly_front, D/2 - T, D/2, axis='Y')

# ---------------------------------------------------------
# 3. Left Side Panel (Axis X: extruded from -W/2 to -W/2 + T)
# ---------------------------------------------------------
poly_side = [(-D/2, 0.0), (D/2, 0.0)]
for j in range(N_front):
    v0 = j * fh_f
    v1 = (j + 1) * fh_f
    if j % 2 == 1:
        poly_side.append((D/2, v0))
        poly_side.append((D/2 - T, v0))
        poly_side.append((D/2 - T, v1))
        poly_side.append((D/2, v1))
    else:
        poly_side.append((D/2, v1))

poly_side.append((-D/2, H_back))
for i in range(N_back - 1, -1, -1):
    v0 = i * fh_b
    v1 = (i + 1) * fh_b
    if i % 2 == 1:
        poly_side.append((-D/2, v1))
        poly_side.append((-D/2 + T, v1))
        poly_side.append((-D/2 + T, v0))
        poly_side.append((-D/2, v0))
    else:
        poly_side.append((-D/2, v0))

add_prism_to_bmesh(bm, poly_side, -W/2, -W/2 + T, axis='X')

# ---------------------------------------------------------
# 4. Right Side Panel (Axis X: extruded from W/2 - T to W/2)
# ---------------------------------------------------------
add_prism_to_bmesh(bm, poly_side, W/2 - T, W/2, axis='X')

# ---------------------------------------------------------
# 5. Bottom Panel (Axis Z: extruded from bot_z to bot_z + bot_t)
# ---------------------------------------------------------
poly_bot = [
    (-W/2 + T - groove_d, -D/2 + T - groove_d),
    ( W/2 - T + groove_d, -D/2 + T - groove_d),
    ( W/2 - T + groove_d,  D/2 - T + groove_d),
    (-W/2 + T - groove_d,  D/2 - T + groove_d)
]
add_prism_to_bmesh(bm, poly_bot, bot_z, bot_z + bot_t, axis='Z')

# ---------------------------------------------------------
# 6. Outer Side Wooden Runner Rails
# ---------------------------------------------------------
runner_y_min = -D/2 + 0.03
runner_y_max =  D/2 - 0.03
runner_z_min = 0.028
runner_z_max = 0.042
runner_thick = 0.007

poly_runner = [
    (runner_y_min, runner_z_min),
    (runner_y_max, runner_z_min),
    (runner_y_max, runner_z_max),
    (runner_y_min, runner_z_max)
]
add_prism_to_bmesh(bm, poly_runner, -W/2 - runner_thick, -W/2, axis='X')
add_prism_to_bmesh(bm, poly_runner, W/2, W/2 + runner_thick, axis='X')

# ---------------------------------------------------------
# 7. Interior Wooden Divider Slats
# ---------------------------------------------------------
div_thick = 0.008
div_x_positions = [-W/6, W/6]
div_y_min = -D/2 + T - 0.003
div_y_max =  D/2 - T + 0.003
div_z_bottom = bot_z + bot_t
div_z_top = 0.072
div_chamfer = 0.014

poly_divider = [
    (div_y_min, div_z_bottom),
    (div_y_max, div_z_bottom),
    (div_y_max, div_z_top - div_chamfer),
    (div_y_max - div_chamfer, div_z_top),
    (div_y_min + div_chamfer, div_z_top),
    (div_y_min, div_z_top - div_chamfer)
]

for dx in div_x_positions:
    add_prism_to_bmesh(bm, poly_divider, dx - div_thick/2, dx + div_thick/2, axis='X')

# ---------------------------------------------------------
# Post-Processing: Clean Normals & Convert to Mesh Object
# ---------------------------------------------------------
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

ngons = [f for f in bm.faces if len(f.verts) > 4]
if ngons:
    bmesh.ops.triangulate(bm, faces=ngons)

mesh = bpy.data.meshes.new("DrawerBoxMesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("Cabinet_Drawer_Box", mesh)
bpy.context.collection.objects.link(obj)

# Set active object
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# Apply subtle Bevel Modifier for clean wooden edge highlights
bev_mod = obj.modifiers.new(name="Bevel", type='BEVEL')
bev_mod.width = 0.0012
bev_mod.segments = 2
bev_mod.limit_method = 'ANGLE'
bev_mod.angle_limit = math.radians(35)

bpy.ops.object.shade_auto_smooth()
