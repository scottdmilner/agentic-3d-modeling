import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing objects in the scene
if bpy.context.object:
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

def generate_rounded_rect_points(width, length, radius, segments_per_corner=8):
    """Generates 2D vertices for a rounded rectangle centered at origin."""
    points = []
    half_w = width / 2.0
    half_l = length / 2.0
    r = min(radius, half_w, half_l)
    
    # 4 corner arc definitions: (center_x, center_y, start_angle, end_angle)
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

# Basket Parameters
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
N = len(bot_pts)

# Create bottom and top perimeter vertices
bot_verts = [bm.verts.new((pt[0], pt[1], 0.0)) for pt in bot_pts]
top_verts = [bm.verts.new((pt[0], pt[1], height)) for pt in top_pts]

# Create bottom face
bm.faces.new(bot_verts[::-1])

# Create side faces
for i in range(N):
    i_next = (i + 1) % N
    bm.faces.new([bot_verts[i], bot_verts[i_next], top_verts[i_next], top_verts[i]])

# Create outward top rim overhang
rim_top_pts = generate_rounded_rect_points(t_width + 2*rim_out, t_length + 2*rim_out, t_radius + rim_out, segments)
rim_top_verts = [bm.verts.new((pt[0], pt[1], height)) for pt in rim_top_pts]

for i in range(N):
    i_next = (i + 1) % N
    bm.faces.new([top_verts[i], top_verts[i_next], rim_top_verts[i_next], rim_top_verts[i]])

# Create downward top rim lip
rim_bot_pts = generate_rounded_rect_points(t_width + 2*rim_out, t_length + 2*rim_out, t_radius + rim_out, segments)
rim_bot_verts = [bm.verts.new((pt[0], pt[1], height - rim_down)) for pt in rim_bot_pts]

for i in range(N):
    i_next = (i + 1) % N
    bm.faces.new([rim_top_verts[i], rim_top_verts[i_next], rim_bot_verts[i_next], rim_bot_verts[i]])

# Reorient normals for consistent shell extrusion
bmesh.ops.reorient_faces(bm, faces=bm.faces)

# Convert BMesh to Mesh Object
basket_mesh = bpy.data.meshes.new("BasketMesh")
bm.to_mesh(basket_mesh)
bm.free()

basket_obj = bpy.data.objects.new("StorageBasket", basket_mesh)
bpy.context.collection.objects.link(basket_obj)
bpy.context.view_layer.objects.active = basket_obj
basket_obj.select_set(True)

# 2. Add Solidify Modifier to give wall thickness
solid_mod = basket_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
solid_mod.thickness = wall_thickness
solid_mod.offset = -1.0  # Solidify inwards
bpy.ops.object.modifier_apply(modifier="Solidify")

# 3. Create Cutter Object for Rectangular Handle Cutouts
cutter_bm = bmesh.new()

h_width = 0.105        # Handle width (along X)
h_height = 0.034       # Handle height (along Z)
h_radius = 0.012       # Handle corner radius
h_z_center = 0.145     # Height of handle centers
cutter_length = 0.8    # Long enough to pass through both opposite walls (Y-axis)

# 2D rounded rectangle in XZ plane
h_pts = generate_rounded_rect_points(h_width, h_height, h_radius, segments_per_corner=6)
c_N = len(h_pts)

# Create front and back profile loops in XZ space
c_verts_front = [cutter_bm.verts.new((pt[0], -cutter_length / 2.0, h_z_center + pt[1])) for pt in h_pts]
c_verts_back  = [cutter_bm.verts.new((pt[0],  cutter_length / 2.0, h_z_center + pt[1])) for pt in h_pts]

# Cap ends and bridge sides
cutter_bm.faces.new(c_verts_front[::-1])
cutter_bm.faces.new(c_verts_back)

for i in range(c_N):
    i_next = (i + 1) % c_N
    cutter_bm.faces.new([c_verts_front[i], c_verts_front[i_next], c_verts_back[i_next], c_verts_back[i]])

bmesh.ops.reorient_faces(cutter_bm, faces=cutter_bm.faces)

cutter_mesh = bpy.data.meshes.new("CutterMesh")
cutter_bm.to_mesh(cutter_mesh)
cutter_bm.free()

cutter_obj = bpy.data.objects.new("HandleCutter", cutter_mesh)
bpy.context.collection.objects.link(cutter_obj)

# 4. Subtract Handle Cutters using Boolean Difference
bool_mod = basket_obj.modifiers.new(name="HandleBoolean", type='BOOLEAN')
bool_mod.operation = 'DIFFERENCE'
bool_mod.object = cutter_obj
bpy.ops.object.modifier_apply(modifier="HandleBoolean")

# Remove cutter helper object
bpy.data.objects.remove(cutter_obj, do_unlink=True)

# 5. Smooth Plastic Edges with Bevel Modifier
bevel_mod = basket_obj.modifiers.new(name="Bevel", type='BEVEL')
bevel_mod.width = 0.0016
bevel_mod.segments = 3
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(35.0)

# Shade Smooth
for poly in basket_obj.data.polygons:
    poly.use_smooth = True

# 6. Smooth Mint-Green Surface Material
mat = bpy.data.materials.new(name="MintGreenMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes

# Obtain Principled BSDF node
bsdf = nodes.get("Principled BSDF")
if bsdf:
    # Soft mint-green color
    bsdf.inputs['Base Color'].default_value = (0.32, 0.78, 0.58, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.28

basket_obj.data.materials.append(mat)
basket_obj.location = (0, 0, 0)
