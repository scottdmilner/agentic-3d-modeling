import bpy
import bmesh
import math

# Clear existing objects in scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

def generate_rounded_rect(width, length, radius, segs=8):
    """Generates 2D points for a rounded rectangle in CCW order around Z axis."""
    hw, hl = width / 2.0, length / 2.0
    r = min(radius, hw - 0.001, hl - 0.001)
    pts = []
    corners = [
        (hw - r, hl - r, 0.0, math.pi / 2.0),
        (-hw + r, hl - r, math.pi / 2.0, math.pi),
        (-hw + r, -hl + r, math.pi, 3.0 * math.pi / 2.0),
        (hw - r, -hl + r, 3.0 * math.pi / 2.0, 2.0 * math.pi)
    ]
    for cx, cy, start_a, end_a in corners:
        for i in range(segs):
            angle = start_a + (end_a - start_a) * (i / float(segs))
            x = cx + r * math.cos(angle)
            y = cy + r * math.sin(angle)
            pts.append((x, y))
    return pts

# 1. Primary Basket Parameters
b_w, b_l = 0.28, 0.38      # Bottom width (X) and length (Y)
t_w, t_l = 0.34, 0.44      # Wall top width and length
r_w, r_l = 0.355, 0.455    # Flared outer lip width and length

height = 0.18
lip_h = 0.015

b_r = 0.040
t_r = 0.050
r_r = 0.055
segs = 8

# Generate contour loops
pts_bot = generate_rounded_rect(b_w, b_l, b_r, segs)
pts_top = generate_rounded_rect(t_w, t_l, t_r, segs)
pts_lip = generate_rounded_rect(r_w, r_l, r_r, segs)
N = len(pts_bot)

# 2. Build Base Basket BMesh Shell
bm = bmesh.new()

v_bot = [bm.verts.new((p[0], p[1], 0.0)) for p in pts_bot]
v_top = [bm.verts.new((p[0], p[1], height - lip_h)) for p in pts_top]
v_lip = [bm.verts.new((p[0], p[1], height)) for p in pts_lip]

# Bottom face (facing down -Z)
bm.faces.new(v_bot[::-1])

# Tapered wall faces (facing outward)
for i in range(N):
    ni = (i + 1) % N
    bm.faces.new([v_bot[i], v_bot[ni], v_top[ni], v_top[i]])

# Flared top rim faces
for i in range(N):
    ni = (i + 1) % N
    bm.faces.new([v_top[i], v_top[ni], v_lip[ni], v_lip[i]])

bm.normal_update()

basket_mesh = bpy.data.meshes.new("BasketMesh")
bm.to_mesh(basket_mesh)
bm.free()

basket_obj = bpy.data.objects.new("StorageBasket", basket_mesh)
bpy.context.collection.objects.link(basket_obj)
bpy.context.view_layer.objects.active = basket_obj
basket_obj.select_set(True)

# 3. Add Wall Thickness via Solidify
solid_mod = basket_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
solid_mod.thickness = 0.008
solid_mod.offset = -1.0
solid_mod.use_rim = True
solid_mod.use_even_offset = True

bpy.ops.object.modifier_apply(modifier="Solidify")

# 4. Construct Handle Cutter Mesh & Cut Rectangular Openings
c_w = 0.10   # Cutout width along X
c_h = 0.035  # Cutout height along Z
c_r = 0.012  # Cutout corner radius
c_pts = generate_rounded_rect(c_w, c_h, c_r, segs=6)
cN = len(c_pts)

cutter_bm = bmesh.new()
h_z = 0.135

# Front side (+Y) cutter volume
v_f1 = [cutter_bm.verts.new((pt[0], 0.10, h_z + pt[1])) for pt in c_pts]
v_f2 = [cutter_bm.verts.new((pt[0], 0.30, h_z + pt[1])) for pt in c_pts]
cutter_bm.faces.new(v_f1[::-1])
cutter_bm.faces.new(v_f2)
for i in range(cN):
    ni = (i + 1) % cN
    cutter_bm.faces.new([v_f1[i], v_f1[ni], v_f2[ni], v_f2[i]])

# Back side (-Y) cutter volume
v_b1 = [cutter_bm.verts.new((pt[0], -0.30, h_z + pt[1])) for pt in c_pts]
v_b2 = [cutter_bm.verts.new((pt[0], -0.10, h_z + pt[1])) for pt in c_pts]
cutter_bm.faces.new(v_b1[::-1])
cutter_bm.faces.new(v_b2)
for i in range(cN):
    ni = (i + 1) % cN
    cutter_bm.faces.new([v_b1[i], v_b1[ni], v_b2[ni], v_b2[i]])

cutter_bm.normal_update()

cutter_mesh = bpy.data.meshes.new("HandleCutterMesh")
cutter_bm.to_mesh(cutter_mesh)
cutter_bm.free()

cutter_obj = bpy.data.objects.new("HandleCutter", cutter_mesh)
bpy.context.collection.objects.link(cutter_obj)

# Execute Boolean Difference
bool_mod = basket_obj.modifiers.new(name="HandleBoolean", type='BOOLEAN')
bool_mod.operation = 'DIFFERENCE'
bool_mod.object = cutter_obj
bool_mod.solver = 'EXACT'

bpy.ops.object.modifier_apply(modifier="HandleBoolean")
bpy.data.objects.remove(cutter_obj, do_unlink=True)

# 5. Smooth Shading & Edge Beveling
bpy.context.view_layer.objects.active = basket_obj
basket_obj.select_set(True)

for poly in basket_obj.data.polygons:
    poly.use_smooth = True

bevel_mod = basket_obj.modifiers.new(name="Bevel", type='BEVEL')
bevel_mod.width = 0.002
bevel_mod.segments = 3
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(35.0)

bpy.ops.object.modifier_apply(modifier="Bevel")

# 6. Smooth Mint-Green Material Creation & Assignment
mat = bpy.data.materials.new(name="MintGreenMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
bsdf = nodes.get("Principled BSDF")

if bsdf:
    # Soft mint green hue (RGB)
    bsdf.inputs['Base Color'].default_value = (0.35, 0.78, 0.62, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.25

basket_obj.data.materials.append(mat)
basket_obj.location = (0.0, 0.0, 0.0)
