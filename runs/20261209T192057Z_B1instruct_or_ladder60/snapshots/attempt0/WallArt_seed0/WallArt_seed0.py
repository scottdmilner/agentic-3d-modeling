import bpy
import bmesh
import math
from mathutils import Vector
import random

# Clear existing objects in scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(fill_type='ORPHAN_DATA')

# -----------------------------------------------------------------------------
# Material Creation Helper
# -----------------------------------------------------------------------------
def create_material(name, color_rgb, roughness=0.5, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color_rgb, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat

def assign_material(obj, mat):
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)

# Materials according to prompt color palette
mat_wood = create_material("Light_Tan_Wood", (0.76, 0.62, 0.46), roughness=0.35)
mat_teal = create_material("Pale_Blue_Teal", (0.38, 0.58, 0.60), roughness=0.75)
mat_orange = create_material("Orange_Tan", (0.84, 0.46, 0.20), roughness=0.60)
mat_green = create_material("Organic_Green", (0.16, 0.35, 0.20), roughness=0.55)
mat_olive = create_material("Olive_Green", (0.42, 0.45, 0.18), roughness=0.55)
mat_sage = create_material("Muted_Sage", (0.26, 0.40, 0.30), roughness=0.60)
mat_brass = create_material("Brass_Hardware", (0.72, 0.58, 0.32), roughness=0.30, metallic=0.85)

# -----------------------------------------------------------------------------
# 1. Wooden Frame Construction (Continuous Quad Ring Molding)
# -----------------------------------------------------------------------------
def create_wooden_frame():
    w_canvas = 0.70
    h_canvas = 0.90
    
    frame_w = 0.022
    frame_d = 0.038
    rabbet_w = 0.008
    rabbet_d = 0.015
    
    w_inner = w_canvas - 2 * rabbet_w
    h_inner = h_canvas - 2 * rabbet_w
    w_outer = w_inner + 2 * frame_w
    h_outer = h_inner + 2 * frame_w
    
    bm = bmesh.new()
    
    # 2D cross-section profile (dist_inward_from_outer, y_depth)
    profile = [
        (0.000, 0.000),                      # Outer front corner
        (0.002, -0.0015),                    # Outer subtle bevel
        (frame_w - 0.004, 0.001),            # Front face slope
        (frame_w, 0.005),                    # Inner front edge
        (frame_w, rabbet_d),                 # Inner rabbet wall
        (frame_w - rabbet_w, rabbet_d),      # Rabbet shelf
        (frame_w - rabbet_w, frame_d),       # Inner back edge
        (0.000, frame_d)                     # Outer back edge
    ]
    
    num_p = len(profile)
    corners = [(1, 1), (-1, 1), (-1, -1), (1, -1)]
    
    vert_grid = []
    for sx, sz in corners:
        ring = []
        for dist, y in profile:
            x = sx * (w_outer / 2.0 - dist)
            z = sz * (h_outer / 2.0 - dist)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        vert_grid.append(ring)
        
    for c in range(4):
        next_c = (c + 1) % 4
        ring1 = vert_grid[c]
        ring2 = vert_grid[next_c]
        
        for i in range(num_p):
            next_i = (i + 1) % num_p
            v1 = ring1[i]
            v2 = ring2[i]
            v3 = ring2[next_i]
            v4 = ring1[next_i]
            bm.faces.new([v1, v2, v3, v4])
            
    bmesh.ops.reorient_faces(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("Frame_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Wooden_Frame", mesh)
    bpy.context.collection.objects.link(obj)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    assign_material(obj, mat_wood)
    return obj

# -----------------------------------------------------------------------------
# 2. Base Canvas Board
# -----------------------------------------------------------------------------
def create_canvas_board():
    w = 0.70
    h = 0.90
    d = 0.012
    rabbet_d = 0.015
    
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    # Scale and position into frame rabbet
    for v in bm.verts:
        v.co.x *= w
        v.co.y = rabbet_d + (v.co.y + 0.5) * d
        v.co.z *= h
        
    mesh = bpy.data.meshes.new("Canvas_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Canvas_Board", mesh)
    bpy.context.collection.objects.link(obj)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.001
    bev.segments = 2
    
    assign_material(obj, mat_teal)
    return obj

# -----------------------------------------------------------------------------
# 3. Organic Shapes Generator (100% Quad Topology)
# -----------------------------------------------------------------------------
def create_organic_quad_patch(name, center, radii, canvas_y=0.015, segments=14, seed=0, depth=0.0016, bevel_width=0.0005, mat=None):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=segments, y_segments=segments, size=1.0)
    
    rng = random.Random(seed)
    harmonics = [
        (2, rng.uniform(-0.16, 0.16), rng.uniform(0, 2 * math.pi)),
        (3, rng.uniform(-0.12, 0.12), rng.uniform(0, 2 * math.pi)),
        (4, rng.uniform(-0.08, 0.08), rng.uniform(0, 2 * math.pi)),
        (5, rng.uniform(-0.05, 0.05), rng.uniform(0, 2 * math.pi)),
    ]
    
    for v in bm.verts:
        x, z, _ = v.co
        r = math.hypot(x, z)
        theta = math.atan2(z, x)
        
        r_mod = 1.0
        for freq, amp, phase in harmonics:
            r_mod += amp * math.sin(freq * theta + phase)
            
        if r > 1e-6:
            x_disk = x * math.sqrt(max(0.0, 1.0 - (z ** 2) / 2.0))
            z_disk = z * math.sqrt(max(0.0, 1.0 - (x ** 2) / 2.0))
        else:
            x_disk, z_disk = 0.0, 0.0
            
        final_x = center[0] + x_disk * r_mod * radii[0]
        final_z = center[1] + z_disk * r_mod * radii[1]
        
        v.co = Vector((final_x, canvas_y, final_z))
        
    faces = list(bm.faces)
    res = bmesh.ops.extrude_face_region(bm, faces=faces)
    extruded_verts = [v for v in res['geom'] if isinstance(v, bmesh.types.BMVert)]
    # Extrude slightly forward (-Y direction) for impasto depth
    bmesh.ops.translate(bm, vec=(0, -depth, 0), verts=extruded_verts)
    
    bmesh.ops.reorient_faces(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = bevel_width
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(40)
    
    if mat:
        assign_material(obj, mat)
    return obj

# -----------------------------------------------------------------------------
# 4. Rectangular Painted Block
# -----------------------------------------------------------------------------
def create_rectangular_block(name, center, size, canvas_y=0.015, depth=0.0020, bevel_width=0.0006, mat=None):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=8, y_segments=8, size=1.0)
    
    for v in bm.verts:
        x, z, _ = v.co
        v.co = Vector((center[0] + x * size[0], canvas_y, center[1] + z * size[1]))
        
    faces = list(bm.faces)
    res = bmesh.ops.extrude_face_region(bm, faces=faces)
    extruded_verts = [v for v in res['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, -depth, 0), verts=extruded_verts)
    
    bmesh.ops.reorient_faces(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = bevel_width
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(40)
    
    if mat:
        assign_material(obj, mat)
    return obj

# -----------------------------------------------------------------------------
# 5. Back Hanging Hardware
# -----------------------------------------------------------------------------
def create_sawtooth_hanger():
    bm = bmesh.new()
    w = 0.08
    h = 0.014
    d = 0.0015
    num_teeth = 7
    
    top_y = h / 2.0
    bot_y = -h / 2.0
    tooth_depth = 0.003
    tooth_width = 0.006
    
    v_tl = bm.verts.new((-w/2, top_y, d))
    v_tr = bm.verts.new((w/2, top_y, d))
    
    bot_verts = [bm.verts.new((-w/2, bot_y, d))]
    teeth_start = - (num_teeth * tooth_width) / 2.0
    bot_verts.append(bm.verts.new((teeth_start, bot_y, d)))
    
    for i in range(num_teeth):
        x_base = teeth_start + i * tooth_width
        x_mid = x_base + tooth_width / 2.0
        x_end = x_base + tooth_width
        
        bot_verts.append(bm.verts.new((x_mid, bot_y + tooth_depth, d)))
        bot_verts.append(bm.verts.new((x_end, bot_y, d)))
        
    bot_verts.append(bm.verts.new((w/2, bot_y, d)))
    
    face_verts = [v_tl] + bot_verts[::-1] + [v_tr]
    front_face = bm.faces.new(face_verts)
    
    res = bmesh.ops.extrude_face_region(bm, faces=[front_face])
    extruded_verts = [v for v in res['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, 0, -d), verts=extruded_verts)
    
    mesh = bpy.data.meshes.new("Hanger_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Sawtooth_Hanger", mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = (0, 0.038, 0.41)
    
    assign_material(obj, mat_brass)
    return obj

def create_rivet(x, y, z):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.0025)
    for v in bm.verts:
        v.co.y *= 0.4
    mesh = bpy.data.meshes.new("Rivet_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Rivet", mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = (x, y, z)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    assign_material(obj, mat_brass)
    return obj

# -----------------------------------------------------------------------------
# Assembly
# -----------------------------------------------------------------------------
frame_obj = create_wooden_frame()
canvas_board = create_canvas_board()

# Composition elements
orange_block = create_rectangular_block(
    "Orange_Tan_Block", center=(0.10, -0.12), size=(0.26, 0.38), depth=0.0022, mat=mat_orange
)

organic_green_1 = create_organic_quad_patch(
    "Organic_Green_Patch_Large", center=(-0.12, 0.16), radii=(0.20, 0.24), seed=14, depth=0.0016, mat=mat_green
)

organic_olive_2 = create_organic_quad_patch(
    "Organic_Olive_Patch_Medium", center=(0.12, 0.16), radii=(0.17, 0.19), seed=42, depth=0.0024, mat=mat_olive
)

organic_sage_3 = create_organic_quad_patch(
    "Organic_Sage_Patch_Lower", center=(-0.14, -0.20), radii=(0.14, 0.15), seed=87, depth=0.0014, mat=mat_sage
)

organic_olive_4 = create_organic_quad_patch(
    "Organic_Olive_Accent_Top", center=(-0.02, 0.32), radii=(0.08, 0.08), seed=105, depth=0.0018, mat=mat_olive
)

hanger = create_sawtooth_hanger()
rivet_l = create_rivet(-0.03, 0.038, 0.41)
rivet_r = create_rivet(0.03, 0.038, 0.41)

# Parent all sub-components to the main wooden frame
children = [
    canvas_board,
    orange_block,
    organic_green_1,
    organic_olive_2,
    organic_sage_3,
    organic_olive_4,
    hanger,
    rivet_l,
    rivet_r
]

for child in children:
    child.parent = frame_obj
