import bpy
import bmesh
import math

# Clear existing objects in the scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# Helper for creating materials
def make_mat(name, color, roughness=0.5, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat

# Material Definitions
mat_frame = make_mat("Frame_TanWood", (0.72, 0.56, 0.38, 1.0), roughness=0.4)
mat_canvas_bg = make_mat("Canvas_TealBG", (0.35, 0.58, 0.60, 1.0), roughness=0.85)
mat_orange = make_mat("Patch_OrangeTan", (0.84, 0.45, 0.20, 1.0), roughness=0.7)
mat_olive = make_mat("Patch_Olive", (0.32, 0.40, 0.18, 1.0), roughness=0.75)
mat_dark_green = make_mat("Patch_DarkGreen", (0.14, 0.25, 0.15, 1.0), roughness=0.75)
mat_light_green = make_mat("Patch_LightGreen", (0.50, 0.58, 0.40, 1.0), roughness=0.75)
mat_stretcher = make_mat("Back_StretcherWood", (0.52, 0.38, 0.22, 1.0), roughness=0.6)
mat_metal = make_mat("Metal_Hardware", (0.75, 0.75, 0.78, 1.0), roughness=0.25, metallic=0.9)

# Overall Canvas & Frame Dimensions (Slim side profile, standard wall art aspect ratio)
W = 0.90      # Canvas Width (X axis)
H = 1.20      # Canvas Height (Z axis)
D = 0.032     # Thin Frame Depth (Y axis)
border = 0.025 # Frame front width profile
lip = 0.008   # Inner rabbet lip depth

# Root parent empty
art_root = bpy.data.objects.new("WallArt_Canvas_Root", None)
bpy.context.scene.collection.objects.link(art_root)

# ---------------------------------------------------------
# 1. THIN WOODEN FRAME (Mitered Outer Wall Profile)
# ---------------------------------------------------------
mesh_frame = bpy.data.meshes.new("FrameMesh")
obj_frame = bpy.data.objects.new("Frame", mesh_frame)
bpy.context.scene.collection.objects.link(obj_frame)
obj_frame.parent = art_root

bm = bmesh.new()

half_w, half_h = W / 2.0, H / 2.0
in_w, in_h = half_w - border, half_h - border
rabbet_w, rabbet_h = in_w + lip, in_h + lip

# Outer front ring
v_o_ft = [
    bm.verts.new((-half_w, D/2, -half_h)),
    bm.verts.new(( half_w, D/2, -half_h)),
    bm.verts.new(( half_w, D/2,  half_h)),
    bm.verts.new((-half_w, D/2,  half_h))
]

# Inner front ring
v_i_ft = [
    bm.verts.new((-in_w, D/2, -in_h)),
    bm.verts.new(( in_w, D/2, -in_h)),
    bm.verts.new(( in_w, D/2,  in_h)),
    bm.verts.new((-in_w, D/2,  in_h))
]

# Outer back ring
v_o_bk = [
    bm.verts.new((-half_w, -D/2, -half_h)),
    bm.verts.new(( half_w, -D/2, -half_h)),
    bm.verts.new(( half_w, -D/2,  half_h)),
    bm.verts.new((-half_w, -D/2,  half_h))
]

# Inner rabbet step
v_i_mid = [
    bm.verts.new((-in_w, -D/2 + lip, -in_h)),
    bm.verts.new(( in_w, -D/2 + lip, -in_h)),
    bm.verts.new(( in_w, -D/2 + lip,  in_h)),
    bm.verts.new((-in_w, -D/2 + lip,  in_h))
]

# Inner back rabbet ring
v_i_bk = [
    bm.verts.new((-rabbet_w, -D/2 + lip, -rabbet_h)),
    bm.verts.new(( rabbet_w, -D/2 + lip, -rabbet_h)),
    bm.verts.new(( rabbet_w, -D/2 + lip,  rabbet_h)),
    bm.verts.new((-rabbet_w, -D/2 + lip,  rabbet_h))
]

# Build frame faces
for i in range(4):
    n = (i + 1) % 4
    # Front face
    bm.faces.new([v_o_ft[i], v_o_ft[n], v_i_ft[n], v_i_ft[i]])
    # Outer side walls
    bm.faces.new([v_o_bk[n], v_o_bk[i], v_o_ft[i], v_o_ft[n]])
    # Inner rabbet wall 1
    bm.faces.new([v_i_ft[i], v_i_ft[n], v_i_mid[n], v_i_mid[i]])
    # Inner rabbet ledge
    bm.faces.new([v_i_mid[i], v_i_mid[n], v_i_bk[n], v_i_bk[i]])
    # Back face ring
    bm.faces.new([v_o_bk[i], v_o_bk[n], v_i_bk[n], v_i_bk[i]])

bm.normal_update()
bm.to_mesh(mesh_frame)
bm.free()

obj_frame.data.materials.append(mat_frame)

# Bevel for crisp wood edges
mod_bevel = obj_frame.modifiers.new(name="Bevel", type='BEVEL')
mod_bevel.width = 0.0012
mod_bevel.segments = 3

# ---------------------------------------------------------
# 2. MAIN CANVAS BOARD (Teal Background Base)
# ---------------------------------------------------------
mesh_canvas = bpy.data.meshes.new("CanvasMesh")
obj_canvas = bpy.data.objects.new("CanvasBase", mesh_canvas)
bpy.context.scene.collection.objects.link(obj_canvas)
obj_canvas.parent = art_root

cw, ch, cd = (in_w + lip * 0.7) * 2, (in_h + lip * 0.7) * 2, 0.016
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
for v in bm.verts:
    v.co.x *= cw / 2.0
    v.co.y *= cd / 2.0
    v.co.z *= ch / 2.0
    v.co.y += (D/2 - border*0.5 - cd/2) + 0.003

bm.normal_update()
bm.to_mesh(mesh_canvas)
bm.free()

obj_canvas.data.materials.append(mat_canvas_bg)

mod_cbevel = obj_canvas.modifiers.new(name="Bevel", type='BEVEL')
mod_cbevel.width = 0.0015
mod_cbevel.segments = 2

# Canvas front plane position for composition placement
canvas_front_y = (D/2 - border*0.5 - cd/2) + 0.003 + cd/2 + 0.0002

# ---------------------------------------------------------
# 3. PAINTED COMPOSITION (Layered Geometric & Organic Geometry)
# ---------------------------------------------------------

def add_patch(name, mat, poly_verts, thickness=0.001, y_pos=canvas_front_y):
    """Generates an artwork patch with thickness and soft beveling."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = art_root
    
    bm = bmesh.new()
    bverts = [bm.verts.new((vx, y_pos, vz)) for vx, vz in poly_verts]
    face = bm.faces.new(bverts)
    bm.normal_update()
    
    # Ensure normal points forward (+Y)
    if face.normal.y < 0:
        face.normal_flip()
    
    # Extrude patch forward slightly using correct bmesh API syntax
    res = bmesh.ops.extrude_face_region(bm, geom=[face])
    extruded_verts = [v for v in res['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, thickness, 0), verts=extruded_verts)
    
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    
    obj.data.materials.append(mat)
    
    b_mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    b_mod.width = 0.0008
    b_mod.segments = 2
    return obj

# A. Orange-Tan Rectangular Block
block_w, block_h = 0.30, 0.44
block_cx, block_cz = 0.12, -0.10
orange_rect = [
    (block_cx - block_w/2, block_cz - block_h/2),
    (block_cx + block_w/2, block_cz - block_h/2),
    (block_cx + block_w/2, block_cz + block_h/2),
    (block_cx - block_w/2, block_cz + block_h/2),
]
add_patch("OrangeBlock", mat_orange, orange_rect, thickness=0.001, y_pos=canvas_front_y + 0.0003)

# Helper function to compute smooth procedural organic shapes
def generate_organic_shape(cx, cz, r_base, harmonics, num_points=72):
    pts = []
    for i in range(num_points):
        angle = (2.0 * math.pi * i) / num_points
        r = r_base
        for amp, freq, phase in harmonics:
            r += amp * math.sin(freq * angle + phase)
        x = cx + r * math.cos(angle)
        z = cz + r * math.sin(angle)
        pts.append((x, z))
    return pts

# B. Large Olive Green Organic Patch (Upper Left)
p1_verts = generate_organic_shape(
    cx=-0.14, cz=0.22, r_base=0.22,
    harmonics=[(0.05, 2, 0.2), (0.03, 3, 1.5), (0.02, 5, 0.5)],
    num_points=80
)
add_patch("OlivePatch_Large", mat_olive, p1_verts, thickness=0.0012, y_pos=canvas_front_y + 0.0006)

# C. Dark Green Organic Blob (Overlapping Upper Center/Right)
p2_verts = generate_organic_shape(
    cx=0.05, cz=0.25, r_base=0.17,
    harmonics=[(0.04, 3, 0.8), (0.03, 2, 2.1), (0.015, 6, 0.0)],
    num_points=72
)
add_patch("DarkGreenPatch", mat_dark_green, p2_verts, thickness=0.0015, y_pos=canvas_front_y + 0.0010)

# D. Light Sage Green Accent Patch (Lower Left)
p3_verts = generate_organic_shape(
    cx=-0.18, cz=-0.22, r_base=0.15,
    harmonics=[(0.035, 2, 1.0), (0.02, 4, 0.4)],
    num_points=64
)
add_patch("LightGreenPatch", mat_light_green, p3_verts, thickness=0.0011, y_pos=canvas_front_y + 0.0008)

# E. Small Olive Green Overlapping Accent (Lower Right)
p4_verts = generate_organic_shape(
    cx=0.20, cz=-0.25, r_base=0.11,
    harmonics=[(0.025, 3, 0.3), (0.015, 5, 1.2)],
    num_points=56
)
add_patch("OlivePatch_Small", mat_olive, p4_verts, thickness=0.0018, y_pos=canvas_front_y + 0.0014)

# ---------------------------------------------------------
# 4. BACK SIDE DETAILS (Stretcher Frame & Hardware)
# ---------------------------------------------------------

# Wooden Stretcher Frame on Back
sw_x, sw_z, sw_t = W - 0.12, H - 0.12, 0.012
mesh_stretcher = bpy.data.meshes.new("StretcherMesh")
obj_stretcher = bpy.data.objects.new("StretcherBars", mesh_stretcher)
bpy.context.scene.collection.objects.link(obj_stretcher)
obj_stretcher.parent = art_root

bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
for v in bm.verts:
    v.co.x *= sw_x / 2.0
    v.co.y *= sw_t / 2.0
    v.co.z *= sw_z / 2.0
    v.co.y += -D/2 + sw_t/2 + 0.002
bm.normal_update()
bm.to_mesh(mesh_stretcher)
bm.free()
obj_stretcher.data.materials.append(mat_stretcher)

# Metal D-Ring Brackets
for side in [-1, 1]:
    d_x = side * (sw_x / 2.0 - 0.05)
    d_z = sw_z / 4.0
    d_y = -D/2 + 0.003
    
    mesh_d = bpy.data.meshes.new(f"DRing_{side}")
    obj_d = bpy.data.objects.new(f"DRing_{side}", mesh_d)
    bpy.context.scene.collection.objects.link(obj_d)
    obj_d.parent = art_root
    
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= 0.012
        v.co.y *= 0.004
        v.co.z *= 0.020
    bm.normal_update()
    bm.to_mesh(mesh_d)
    bm.free()
    
    obj_d.location = (d_x, d_y, d_z)
    obj_d.data.materials.append(mat_metal)

# Hanging Wire Mesh
wire_mesh = bpy.data.meshes.new('HangingWireMesh')
obj_wire = bpy.data.objects.new('HangingWireObj', wire_mesh)
bpy.context.scene.collection.objects.link(obj_wire)
obj_wire.parent = art_root

bm = bmesh.new()
wire_pts = 32
x_start = -sw_x / 2.0 + 0.05
x_end = sw_x / 2.0 - 0.05
z_base = sw_z / 4.0

for i in range(wire_pts):
    t = i / (wire_pts - 1)
    x = x_start + t * (x_end - x_start)
    z = z_base + 0.12 * math.sin(t * math.pi)
    y = -D/2 - 0.004 - 0.008 * math.sin(t * math.pi)
    bm.verts.new((x, y, z))

bm.verts.ensure_lookup_table()
for i in range(wire_pts - 1):
    bm.edges.new((bm.verts[i], bm.verts[i+1]))

bm.to_mesh(wire_mesh)
bm.free()

obj_wire.data.materials.append(mat_metal)
mod_skin = obj_wire.modifiers.new(name="Skin", type='SKIN')
for v in obj_wire.data.skin_vertices[0].data:
    v.radius = (0.0015, 0.0015)
mod_subsurf = obj_wire.modifiers.new(name="Subsurf", type='SUBSURF')
mod_subsurf.levels = 1
