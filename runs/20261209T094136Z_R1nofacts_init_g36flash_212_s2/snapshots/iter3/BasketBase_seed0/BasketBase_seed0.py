import bpy
import bmesh
import math

# Clear existing objects in the scene
if bpy.context.object:
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

def generate_rounded_rect_points(width, length, radius, segments_per_corner=8):
    """Generates 2D vertices for a rounded rectangle centered at origin (CCW order)."""
    points = []
    half_w = width / 2.0
    half_l = length / 2.0
    r = min(radius, half_w, half_l)
    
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
b_width, b_length = 0.26, 0.36   # Bottom dimensions (X, Y)
t_width, t_length = 0.32, 0.44   # Top dimensions (X, Y) -> tapered sides
height = 0.20                     # Basket height
b_radius = 0.035                  # Corner radius at bottom
t_radius = 0.045                  # Corner radius at top
segments = 8                      # Curve smoothness per corner

rim_out = 0.014                   # Top lip overhang width
rim_down = 0.016                  # Top lip downward drop
wall_thickness = 0.005            # Solid shell thickness

# 1. Build Base Mesh Shell using BMesh
bm = bmesh.new()

bot_pts = generate_rounded_rect_points(b_width, b_length, b_radius, segments)
top_pts = generate_rounded_rect_points(t_width, t_length, t_radius, segments)
rim_top_pts = generate_rounded_rect_points(t_width + 2*rim_out, t_length + 2*rim_out, t_radius + rim_out, segments)
rim_bot_pts = generate_rounded_rect_points(t_width + 2*rim_out, t_length + 2*rim_out, t_radius + rim_out, segments)
N = len(bot_pts)

# Create perimeter vertex rings
bot_verts = [bm.verts.new((pt[0], pt[1], 0.0)) for pt in bot_pts]
top_verts = [bm.verts.new((pt[0], pt[1], height)) for pt in top_pts]
rim_top_verts = [bm.verts.new((pt[0], pt[1], height)) for pt in rim_top_pts]
rim_bot_verts = [bm.verts.new((pt[0], pt[1], height - rim_down)) for pt in rim_bot_pts]

# Bottom face (facing downward)
bm.faces.new(bot_verts[::-1])

# Tapered side faces (facing outward)
for i in range(N):
    i_next = (i + 1) % N
    bm.faces.new([bot_verts[i], bot_verts[i_next], top_verts[i_next], top_verts[i]])

# Horizontal rim overhang (facing upward)
for i in range(N):
    i_next = (i + 1) % N
    bm.faces.new([top_verts[i], rim_top_verts[i], rim_top_verts[i_next], top_verts[i_next]])

# Downward rim lip (facing outward)
for i in range(N):
    i_next = (i + 1) % N
    bm.faces.new([rim_top_verts[i], rim_top_verts[i_next], rim_bot_verts[i_next], rim_bot_verts[i]])

bm.normal_update()

# Convert BMesh to Mesh Object
basket_mesh = bpy.data.meshes.new("BasketMesh")
bm.to_mesh(basket_mesh)
bm.free()

basket_obj = bpy.data.objects.new("StorageBasket", basket_mesh)
bpy.context.collection.objects.link(basket_obj)
bpy.context.view_layer.objects.active = basket_obj
basket_obj.select_set(True)

# 2. Add Solidify Modifier to create solid wall thickness
solid_mod = basket_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
solid_mod.thickness = wall_thickness
solid_mod.offset = -1.0  # Solidify inwards
bpy.ops.object.modifier_apply(modifier="Solidify")

# 3. Build Cutter Objects for Rectangular Pass-Through Cutout Handles on Opposite Short Sides
cutter_bm = bmesh.new()

h_width = 0.10          # Handle slot width (along X direction of short wall)
h_height = 0.032        # Handle slot height (along sloped wall)
h_radius = 0.010        # Handle slot corner radius
h_z_center = 0.14       # Height of handle slot center
cutter_depth = 0.06     # Depth of cutter box through wall

# Calculate wall slope and normal for short walls (Y = ±length/2)
b_l2 = b_length / 2.0
t_l2 = t_length / 2.0
dy = t_l2 - b_l2
dz = height
len_yz = math.sqrt(dy * dy + dz * dz)

y_pos = b_l2 + dy * (h_z_center / height)

# 2D profile points in handle coordinate space (w, h)
h_pts = generate_rounded_rect_points(h_width, h_height, h_radius, segments_per_corner=6)
cP_N = len(h_pts)

# Orientation vectors for +Y and -Y short walls
u_horiz_pos = (1.0, 0.0, 0.0)
u_up_pos = (0.0, dy / len_yz, dz / len_yz)
u_norm_pos = (0.0, dz / len_yz, -dy / len_yz)
center_pos = (0.0, y_pos, h_z_center)

u_horiz_neg = (1.0, 0.0, 0.0)
u_up_neg = (0.0, -dy / len_yz, dz / len_yz)
u_norm_neg = (0.0, -dz / len_yz, -dy / len_yz)
center_neg = (0.0, -y_pos, h_z_center)

d_half = cutter_depth / 2.0

for center, u_h, u_u, u_n in [(center_pos, u_horiz_pos, u_up_pos, u_norm_pos),
                              (center_neg, u_horiz_neg, u_up_neg, u_norm_neg)]:
    verts_back = []
    verts_front = []
    
    for w, h in h_pts:
        p_back = (
            center[0] + w * u_h[0] + h * u_u[0] - d_half * u_n[0],
            center[1] + w * u_h[1] + h * u_u[1] - d_half * u_n[1],
            center[2] + w * u_h[2] + h * u_u[2] - d_half * u_n[2]
        )
        p_front = (
            center[0] + w * u_h[0] + h * u_u[0] + d_half * u_n[0],
            center[1] + w * u_h[1] + h * u_u[1] + d_half * u_n[1],
            center[2] + w * u_h[2] + h * u_u[2] + d_half * u_n[2]
        )
        verts_back.append(cutter_bm.verts.new(p_back))
        verts_front.append(cutter_bm.verts.new(p_front))
        
    cutter_bm.faces.new(verts_back[::-1])
    cutter_bm.faces.new(verts_front)
    
    for i in range(cP_N):
        i_next = (i + 1) % cP_N
        cutter_bm.faces.new([verts_back[i], verts_back[i_next], verts_front[i_next], verts_front[i]])

cutter_bm.normal_update()

cutter_mesh = bpy.data.meshes.new("CutterMesh")
cutter_bm.to_mesh(cutter_mesh)
cutter_bm.free()

cutter_obj = bpy.data.objects.new("HandleCutter", cutter_mesh)
bpy.context.collection.objects.link(cutter_obj)

# 4. Subtract Handle Cutters using Boolean Difference
bool_mod = basket_obj.modifiers.new(name="HandleBoolean", type='BOOLEAN')
bool_mod.operation = 'DIFFERENCE'
bool_mod.object = cutter_obj
bool_mod.solver = 'EXACT'
bpy.ops.object.modifier_apply(modifier="HandleBoolean")

# Remove cutter object
bpy.data.objects.remove(cutter_obj, do_unlink=True)

# 5. Smooth Plastic Edges with Bevel Modifier
bevel_mod = basket_obj.modifiers.new(name="Bevel", type='BEVEL')
bevel_mod.width = 0.0016
bevel_mod.segments = 3
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(35.0)
bevel_mod.harden_normals = True

# Apply smooth shading across all polygons
for poly in basket_obj.data.polygons:
    poly.use_smooth = True

# 6. Material Setup
mat = bpy.data.materials.new(name="MintGreenMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes

bsdf = nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs['Base Color'].default_value = (0.35, 0.78, 0.60, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.25

basket_obj.data.materials.append(mat)
basket_obj.location = (0, 0, 0)
