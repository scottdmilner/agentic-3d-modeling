import bpy
import bmesh
import math

# Clear existing objects in the scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

def generate_rounded_rect_points(width, length, radius, segments_per_corner=8):
    """Generates 2D vertices for a rounded rectangle centered at origin (CCW order in XY plane)."""
    points = []
    half_w = width / 2.0
    half_l = length / 2.0
    r = max(0.001, min(radius, half_w - 0.001, half_l - 0.001))
    
    corners = [
        (half_w - r, half_l - r, 0.0, math.pi / 2.0),
        (-half_w + r, half_l - r, math.pi / 2.0, math.pi),
        (-half_w + r, -half_l + r, math.pi, 3.0 * math.pi / 2.0),
        (half_w - r, -half_l + r, 3.0 * math.pi / 2.0, 2.0 * math.pi)
    ]
    
    for cx, cy, start_angle, end_angle in corners:
        for i in range(segments_per_corner):
            t = i / float(segments_per_corner)
            angle = start_angle + t * (end_angle - start_angle)
            x = cx + r * math.cos(angle)
            y = cy + r * math.sin(angle)
            points.append((x, y))
            
    return points

# Basket Geometry Parameters
b_width, b_length = 0.24, 0.34    # Bottom dimensions (X=shorter width, Y=longer length)
t_width, t_length = 0.30, 0.42    # Top dimensions (tapered outward)
height = 0.18                      # Overall height
b_radius = 0.035                   # Corner radius at bottom
t_radius = 0.045                   # Corner radius at top
segments = 8                       # Curve smoothness per corner

rim_out = 0.012                    # Top lip outward overhang
rim_down = 0.014                   # Top lip downward drop height
wall_thick = 0.006                 # Plastic shell wall thickness

# 1. Build Hollow Manifold Basket Mesh directly in BMesh
bm = bmesh.new()

# Calculate interpolated dimensions at the bottom of the rim lip (Z = height - rim_down)
t_fac = (height - rim_down) / height
wall_top_w = b_width + (t_width - b_width) * t_fac
wall_top_l = b_length + (t_length - b_length) * t_fac
wall_top_r = b_radius + (t_radius - b_radius) * t_fac

# Inner dimensions for hollow cavity
in_b_w = b_width - 2.0 * wall_thick
in_b_l = b_length - 2.0 * wall_thick
in_b_r = max(0.004, b_radius - wall_thick)

in_t_w = t_width - 2.0 * wall_thick
in_t_l = t_length - 2.0 * wall_thick
in_t_r = max(0.004, t_radius - wall_thick)

# Generate 2D point loops
pts_bot_ext  = generate_rounded_rect_points(b_width, b_length, b_radius, segments)
pts_wall_top = generate_rounded_rect_points(wall_top_w, wall_top_l, wall_top_r, segments)
pts_rim_bot  = generate_rounded_rect_points(t_width + 2*rim_out, t_length + 2*rim_out, t_radius + rim_out, segments)
pts_rim_top  = generate_rounded_rect_points(t_width + 2*rim_out, t_length + 2*rim_out, t_radius + rim_out, segments)
pts_in_top   = generate_rounded_rect_points(in_t_w, in_t_l, in_t_r, segments)
pts_in_bot   = generate_rounded_rect_points(in_b_w, in_b_l, in_b_r, segments)

N = len(pts_bot_ext)

# Instantiate 3D vertex rings along Z axis
v_bot_ext  = [bm.verts.new((pt[0], pt[1], 0.0)) for pt in pts_bot_ext]
v_wall_top = [bm.verts.new((pt[0], pt[1], height - rim_down)) for pt in pts_wall_top]
v_rim_bot  = [bm.verts.new((pt[0], pt[1], height - rim_down)) for pt in pts_rim_bot]
v_rim_top  = [bm.verts.new((pt[0], pt[1], height)) for pt in pts_rim_top]
v_in_top   = [bm.verts.new((pt[0], pt[1], height)) for pt in pts_in_top]
v_in_bot   = [bm.verts.new((pt[0], pt[1], wall_thick)) for pt in pts_in_bot]

# Bottom exterior floor face (facing down)
bm.faces.new(v_bot_ext[::-1])

# Outer side walls (tapered)
for i in range(N):
    ni = (i + 1) % N
    bm.faces.new([v_bot_ext[i], v_bot_ext[ni], v_wall_top[ni], v_wall_top[i]])

# Rim lip underside horizontal flange
for i in range(N):
    ni = (i + 1) % N
    bm.faces.new([v_wall_top[i], v_wall_top[ni], v_rim_bot[ni], v_rim_bot[i]])

# Rim lip outer vertical band
for i in range(N):
    ni = (i + 1) % N
    bm.faces.new([v_rim_bot[i], v_rim_bot[ni], v_rim_top[ni], v_rim_top[i]])

# Rim top horizontal surface
for i in range(N):
    ni = (i + 1) % N
    bm.faces.new([v_rim_top[i], v_rim_top[ni], v_in_top[ni], v_in_top[i]])

# Inner cavity side walls (sloped inward)
for i in range(N):
    ni = (i + 1) % N
    bm.faces.new([v_in_top[i], v_in_top[ni], v_in_bot[ni], v_in_bot[i]])

# Inner cavity floor face (facing up)
bm.faces.new(v_in_bot)

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

basket_mesh = bpy.data.meshes.new("BasketMesh")
bm.to_mesh(basket_mesh)
bm.free()

basket_obj = bpy.data.objects.new("StorageBasket", basket_mesh)
bpy.context.collection.objects.link(basket_obj)
bpy.context.view_layer.objects.active = basket_obj
basket_obj.select_set(True)

# 2. Create Cutter Object for Rectangular Cutout Handles on Opposite Short Sides
h_width = 0.095        # Handle width along Y-axis (centered on short wall)
h_height = 0.032       # Handle height along Z-axis
h_radius = 0.012       # Handle corner radius
h_z_center = height - 0.048  # Height of handle centers near top rim

cutter_bm = bmesh.new()
h_pts = generate_rounded_rect_points(h_width, h_height, h_radius, segments_per_corner=6)
c_N = len(h_pts)

# Create handle cutter profile extruded along X-axis (pierces both short walls at X = -0.15 and +0.15)
c_v_left  = [cutter_bm.verts.new((-0.5, pt[0], h_z_center + pt[1])) for pt in h_pts]
c_v_right = [cutter_bm.verts.new(( 0.5, pt[0], h_z_center + pt[1])) for pt in h_pts]

cutter_bm.faces.new(c_v_left[::-1])
cutter_bm.faces.new(c_v_right)

for i in range(c_N):
    ni = (i + 1) % c_N
    cutter_bm.faces.new([c_v_left[i], c_v_left[ni], c_v_right[ni], c_v_right[i]])

bmesh.ops.recalc_face_normals(cutter_bm, faces=cutter_bm.faces)

cutter_mesh = bpy.data.meshes.new("CutterMesh")
cutter_bm.to_mesh(cutter_mesh)
cutter_bm.free()

cutter_obj = bpy.data.objects.new("HandleCutter", cutter_mesh)
bpy.context.collection.objects.link(cutter_obj)

# 3. Cut Handle Openings via Boolean Difference
bool_mod = basket_obj.modifiers.new(name="HandleBoolean", type='BOOLEAN')
bool_mod.operation = 'DIFFERENCE'
bool_mod.object = cutter_obj
bool_mod.solver = 'EXACT'
bpy.ops.object.modifier_apply(modifier="HandleBoolean")

bpy.data.objects.remove(cutter_obj, do_unlink=True)

# 4. Smooth Outer/Inner Plastic Edges with Bevel Modifier
bevel_mod = basket_obj.modifiers.new(name="Bevel", type='BEVEL')
bevel_mod.width = 0.0015
bevel_mod.segments = 3
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(35.0)

# Smooth shading across all surface polygons
for poly in basket_obj.data.polygons:
    poly.use_smooth = True

# 5. Smooth Mint-Green Material Creation
mat = bpy.data.materials.new(name="MintGreenMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes

bsdf = nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs['Base Color'].default_value = (0.35, 0.78, 0.60, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.25

basket_obj.data.materials.append(mat)
basket_obj.location = (0, 0, 0)