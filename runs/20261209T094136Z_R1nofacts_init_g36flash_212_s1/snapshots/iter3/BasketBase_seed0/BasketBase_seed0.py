import bpy
import bmesh
import math

# Clear existing objects in the scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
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

# 1. Basket Geometry Parameters
b_width, b_length = 0.26, 0.36   # Bottom dimensions (X, Y)
t_width, t_length = 0.32, 0.44   # Top dimensions (X, Y) -> gently sloped sides
height = 0.20                     # Basket height
b_radius = 0.035                  # Corner radius at bottom
t_radius = 0.045                  # Corner radius at top
segments = 8                      # Smoothness per corner
wall_thickness = 0.007            # Wall thickness (7 mm)

# 2. Build Base Outer Shell using BMesh
bm_basket = bmesh.new()

bot_pts = generate_rounded_rect_points(b_width, b_length, b_radius, segments)
top_pts = generate_rounded_rect_points(t_width, t_length, t_radius, segments)
N = len(bot_pts)

bot_verts = [bm_basket.verts.new((pt[0], pt[1], 0.0)) for pt in bot_pts]
top_verts = [bm_basket.verts.new((pt[0], pt[1], height)) for pt in top_pts]

# Bottom face (facing downward)
bm_basket.faces.new(bot_verts[::-1])

# Outer tapered side faces
for i in range(N):
    i_next = (i + 1) % N
    bm_basket.faces.new([bot_verts[i], bot_verts[i_next], top_verts[i_next], top_verts[i]])

# Ensure correct normal orientation
bmesh.ops.recalc_face_normals(bm_basket, faces=bm_basket.faces)

basket_mesh = bpy.data.meshes.new("BasketMesh")
bm_basket.to_mesh(basket_mesh)
bm_basket.free()

basket_obj = bpy.data.objects.new("StorageBasket", basket_mesh)
bpy.context.collection.objects.link(basket_obj)

bpy.context.view_layer.objects.active = basket_obj
basket_obj.select_set(True)

# 3. Add Solidify Modifier to create open-top solid container
solid_mod = basket_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
solid_mod.thickness = wall_thickness
solid_mod.offset = -1.0  # Solidify inwards
solid_mod.use_even_offset = True
bpy.ops.object.modifier_apply(modifier="Solidify")

# 4. Create Cutter Object for Rectangular Handle Cutouts on opposite sides
h_width = 0.11        # Handle cutout width (along X)
h_height = 0.035      # Handle cutout height (along Z)
h_radius = 0.012      # Handle corner radius
h_z_center = 0.145    # Center height near top rim
cutter_length = 0.8   # Long enough to pierce through opposite short sides (along Y)

bm_cutter = bmesh.new()
c_pts = generate_rounded_rect_points(h_width, h_height, h_radius, segments)
c_N = len(c_pts)

y_min, y_max = -cutter_length / 2.0, cutter_length / 2.0
verts_f = [bm_cutter.verts.new((pt[0], y_min, h_z_center + pt[1])) for pt in c_pts]
verts_b = [bm_cutter.verts.new((pt[0], y_max, h_z_center + pt[1])) for pt in c_pts]

bm_cutter.faces.new(verts_f[::-1])
bm_cutter.faces.new(verts_b)
for i in range(c_N):
    i_next = (i + 1) % c_N
    bm_cutter.faces.new([verts_f[i], verts_f[i_next], verts_b[i_next], verts_b[i]])

bmesh.ops.recalc_face_normals(bm_cutter, faces=bm_cutter.faces)

cutter_mesh = bpy.data.meshes.new("CutterMesh")
bm_cutter.to_mesh(cutter_mesh)
bm_cutter.free()

cutter_obj = bpy.data.objects.new("HandleCutter", cutter_mesh)
bpy.context.collection.objects.link(cutter_obj)

# 5. Subtract Handle Cutter using Boolean Difference
bool_mod = basket_obj.modifiers.new(name="HandleBoolean", type='BOOLEAN')
bool_mod.operation = 'DIFFERENCE'
bool_mod.object = cutter_obj
bool_mod.solver = 'EXACT'
bpy.ops.object.modifier_apply(modifier="HandleBoolean")

# Remove cutter object
bpy.data.objects.remove(cutter_obj, do_unlink=True)

# 6. Smooth Plastic Edges with Bevel Modifier
bevel_mod = basket_obj.modifiers.new(name="Bevel", type='BEVEL')
bevel_mod.width = 0.002
bevel_mod.segments = 3
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(30.0)

# Shade smooth across geometry
bpy.ops.object.shade_smooth()

# 7. Assign Smooth Mint-Green Material
mat = bpy.data.materials.new(name="MintGreenPlastic")
mat.use_nodes = True
nodes = mat.node_tree.nodes

bsdf = nodes.get("Principled BSDF")
if bsdf:
    if "Base Color" in bsdf.inputs:
        bsdf.inputs["Base Color"].default_value = (0.35, 0.78, 0.62, 1.0)
    if "Roughness" in bsdf.inputs:
        bsdf.inputs["Roughness"].default_value = 0.25

basket_obj.data.materials.append(mat)
basket_obj.location = (0, 0, 0)
