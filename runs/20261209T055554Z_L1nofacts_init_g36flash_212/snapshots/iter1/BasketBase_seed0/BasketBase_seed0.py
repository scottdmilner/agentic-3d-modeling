import bpy
import bmesh
import math

# Clear existing scene objects
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

def generate_rounded_rect_points(width, length, radius, segments=8):
    """Generates 2D vertices for a rounded rectangle centered at origin in CCW order."""
    points = []
    hw = width / 2.0
    hl = length / 2.0
    r = min(radius, hw - 0.001, hl - 0.001)
    
    corners = [
        (hw - r, hl - r, 0.0, math.pi / 2.0),
        (-hw + r, hl - r, math.pi / 2.0, math.pi),
        (-hw + r, -hl + r, math.pi, 3.0 * math.pi / 2.0),
        (hw - r, -hl + r, 3.0 * math.pi / 2.0, 2.0 * math.pi)
    ]
    
    for cx, cy, start_a, end_a in corners:
        for i in range(segments):
            t = i / float(segments)
            angle = start_a + t * (end_a - start_a)
            x = cx + r * math.cos(angle)
            y = cy + r * math.sin(angle)
            points.append((x, y))
            
    return points

# 1. Base Dimensions for Tapered Basket Shell
b_w, b_l = 0.26, 0.36      # Bottom dimensions (X=width, Y=length)
t_w, t_l = 0.32, 0.44      # Wall top dimensions
r_w, r_l = 0.335, 0.455    # Outward flared lip dimensions

height = 0.18
lip_h = 0.015

b_r = 0.035
t_r = 0.045
r_r = 0.050
segments = 10

# Generate profile loops
pts_bot  = generate_rounded_rect_points(b_w, b_l, b_r, segments)
pts_wall = generate_rounded_rect_points(t_w, t_l, t_r, segments)
pts_lip  = generate_rounded_rect_points(r_w, r_l, r_r, segments)
N = len(pts_bot)

# Construct Open-Top Shell BMesh
bm = bmesh.new()

v_bot  = [bm.verts.new((pt[0], pt[1], 0.0)) for pt in pts_bot]
v_wall = [bm.verts.new((pt[0], pt[1], height - lip_h)) for pt in pts_wall]
v_lip  = [bm.verts.new((pt[0], pt[1], height)) for pt in pts_lip]

# Bottom face (oriented downward)
bm.faces.new(v_bot[::-1])

# Main sloped side wall quads
for i in range(N):
    i_next = (i + 1) % N
    bm.faces.new([v_bot[i], v_bot[i_next], v_wall[i_next], v_wall[i]])

# Upper flared lip quads
for i in range(N):
    i_next = (i + 1) % N
    bm.faces.new([v_wall[i], v_wall[i_next], v_lip[i_next], v_lip[i]])

bm.normal_update()

basket_mesh = bpy.data.meshes.new("BasketMesh")
bm.to_mesh(basket_mesh)
bm.free()

basket_obj = bpy.data.objects.new("StorageBasket", basket_mesh)
bpy.context.collection.objects.link(basket_obj)
bpy.context.view_layer.objects.active = basket_obj
basket_obj.select_set(True)

# 2. Add Thickness via Solidify Modifier
solid_mod = basket_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
solid_mod.thickness = 0.007
solid_mod.offset = -1.0
solid_mod.use_rim = True

bpy.ops.object.modifier_apply(modifier="Solidify")

# 3. Create Cutter Object for Rectangular Handle Cutouts on Short Sides
cutter_bm = bmesh.new()

h_w = 0.095        # Handle width along X
h_h = 0.032        # Handle height along Z
h_r = 0.010        # Rounded corner radius
h_z = 0.130        # Z placement height
y_len = 0.60       # Extended length along Y to fully penetrate short walls

h_pts = generate_rounded_rect_points(h_w, h_h, h_r, segments=6)
cN = len(h_pts)

c_v_start = [cutter_bm.verts.new((pt[0], -y_len / 2.0, h_z + pt[1])) for pt in h_pts]
c_v_end   = [cutter_bm.verts.new((pt[0],  y_len / 2.0, h_z + pt[1])) for pt in h_pts]

cutter_bm.faces.new(c_v_start[::-1])
cutter_bm.faces.new(c_v_end)

for i in range(cN):
    i_next = (i + 1) % cN
    cutter_bm.faces.new([c_v_start[i], c_v_start[i_next], c_v_end[i_next], c_v_end[i]])

cutter_bm.normal_update()

cutter_mesh = bpy.data.meshes.new("CutterMesh")
cutter_bm.to_mesh(cutter_mesh)
cutter_bm.free()

cutter_obj = bpy.data.objects.new("HandleCutter", cutter_mesh)
bpy.context.collection.objects.link(cutter_obj)

# 4. Perform Boolean Difference for Handle Cutouts
bool_mod = basket_obj.modifiers.new(name="HandleBoolean", type='BOOLEAN')
bool_mod.operation = 'DIFFERENCE'
bool_mod.object = cutter_obj
bool_mod.solver = 'EXACT'

bpy.ops.object.modifier_apply(modifier="HandleBoolean")

# Cleanup cutter object
bpy.data.objects.remove(cutter_obj, do_unlink=True)

# 5. Smooth Shading & Edge Bevel Modifier
for poly in basket_obj.data.polygons:
    poly.use_smooth = True

bevel_mod = basket_obj.modifiers.new(name="Bevel", type='BEVEL')
bevel_mod.width = 0.0018
bevel_mod.segments = 3
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(35.0)

bpy.ops.object.modifier_apply(modifier="Bevel")

# 6. Smooth Mint-Green Material Setup
mat = bpy.data.materials.new(name="MintGreenMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
bsdf = nodes.get("Principled BSDF")

if bsdf:
    # Mint-green color (RGB float)
    bsdf.inputs['Base Color'].default_value = (0.35, 0.78, 0.60, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.25

basket_obj.data.materials.append(mat)
basket_obj.location = (0, 0, 0)