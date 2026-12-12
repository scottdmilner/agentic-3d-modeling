import bpy
import bmesh
import math
from mathutils import Vector
import random

# -----------------------------------------------------------------------------
# Clean Scene
# -----------------------------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

# -----------------------------------------------------------------------------
# Material Helpers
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

mat_wood = create_material("Light_Tan_Wood", (0.76, 0.62, 0.46), roughness=0.35)
mat_teal = create_material("Pale_Blue_Teal", (0.38, 0.58, 0.60), roughness=0.75)
mat_orange = create_material("Orange_Tan", (0.84, 0.46, 0.20), roughness=0.60)
mat_green = create_material("Organic_Green", (0.16, 0.35, 0.20), roughness=0.55)
mat_olive = create_material("Olive_Green", (0.42, 0.45, 0.18), roughness=0.55)
mat_sage = create_material("Muted_Sage", (0.26, 0.40, 0.30), roughness=0.60)
mat_brass = create_material("Brass_Hardware", (0.72, 0.58, 0.32), roughness=0.30, metallic=0.85)

# -----------------------------------------------------------------------------
# Frame Creation (Continuous Molded Quad Frame)
# -----------------------------------------------------------------------------
def create_wooden_frame():
    w_canvas = 0.70
    h_canvas = 0.90
    
    frame_w = 0.025
    frame_d = 0.035
    rabbet_w = 0.008
    rabbet_d = 0.015
    
    w_inner = w_canvas - 2 * rabbet_w
    h_inner = h_canvas - 2 * rabbet_w
    w_outer = w_inner + 2 * frame_w
    h_outer = h_inner + 2 * frame_w
    
    bm = bmesh.new()
    
    # Cross section profile points (dist_inward_from_outer, y_depth_front_to_back)
    profile = [
        (0.000, 0.000),                      # Outer front edge
        (0.003, -0.002),                    # Subtle front outer bevel
        (frame_w - 0.004, 0.002),            # Slanted front face
        (frame_w, 0.006),                    # Inner front lip corner
        (frame_w, rabbet_d),                 # Rabbet inner wall
        (frame_w - rabbet_w, rabbet_d),      # Rabbet seat
        (frame_w - rabbet_w, frame_d),       # Back inner corner
        (0.000, frame_d)                     # Back outer corner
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
            bm.faces.new([v1, v4, v3, v2])
            
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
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
# Base Canvas Board
# -----------------------------------------------------------------------------
def create_canvas_board():
    w = 0.70
    h = 0.90
    d = 0.012
    rabbet_d = 0.015
    
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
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
# Organic Patches (Quad topology)
# -----------------------------------------------------------------------------
def create_organic_patch(name, center, radii, canvas_y=0.015, segments=16, seed=0, depth=0.0018, mat=None):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=segments, y_segments=segments, size=1.0)
    
    rng = random.Random(seed)
    harmonics = [
        (2, rng.uniform(-0.18, 0.18), rng.uniform(0, 2 * math.pi)),
        (3, rng.uniform(-0.14, 0.14), rng.uniform(0, 2 * math.pi)),
        (4, rng.uniform(-0.09, 0.09), rng.uniform(0, 2 * math.pi)),
        (5, rng.uniform(-0.06, 0.06), rng.uniform(0, 2 * math.pi)),
    ]
    
    for v in bm.verts:
        x, z, _ = v.co
        theta = math.atan2(z, x)
        
        r_mod = 1.0
        for freq, amp, phase in harmonics:
            r_mod += amp * math.sin(freq * theta + phase)
            
        x_disk = x * math.sqrt(max(0.0, 1.0 - (z ** 2) / 2.0))
        z_disk = z * math.sqrt(max(0.0, 1.0 - (x ** 2) / 2.0))
            
        final_x = center[0] + x_disk * r_mod * radii[0]
        final_z = center[1] + z_disk * r_mod * radii[1]
        
        v.co = Vector((final_x, canvas_y, final_z))
        
    faces = list(bm.faces)
    res = bmesh.ops.extrude_face_region(bm, faces=faces)
    extruded_verts = [v for v in res['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, -depth, 0), verts=extruded_verts)
    
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.0006
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(40)
    
    if mat:
        assign_material(obj, mat)
    return obj

# -----------------------------------------------------------------------------
# Rectangular Painted Block
# -----------------------------------------------------------------------------
def create_rectangular_block(name, center, size, canvas_y=0.015, depth=0.0022, mat=None):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=8, y_segments=8, size=1.0)
    
    for v in bm.verts:
        x, z, _ = v.co
        v.co = Vector((center[0] + x * size[0], canvas_y, center[1] + z * size[1]))
        
    faces = list(bm.faces)
    res = bmesh.ops.extrude_face_region(bm, faces=faces)
    extruded_verts = [v for v in res['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, -depth, 0), verts=extruded_verts)
    
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.0008
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(40)
    
    if mat:
        assign_material(obj, mat)
    return obj

# -----------------------------------------------------------------------------
# Hanging Hardware (Back)
# -----------------------------------------------------------------------------
def create_sawtooth_hanger():
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    w, h, d = 0.08, 0.014, 0.002
    for v in bm.verts:
        v.co.x *= w
        v.co.z *= h
        v.co.y *= d
        
    mesh = bpy.data.meshes.new("Hanger_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Sawtooth_Hanger", mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = (0, 0.035, 0.41)
    
    assign_material(obj, mat_brass)
    return obj

def create_rivet(x, y, z):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= 0.005
        v.co.y *= 0.003
        v.co.z *= 0.005
    
    mesh = bpy.data.meshes.new("Rivet_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Rivet", mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = (x, y, z)
    
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    assign_material(obj, mat_brass)
    return obj

# -----------------------------------------------------------------------------
# Main Assembly
# -----------------------------------------------------------------------------
frame_obj = create_wooden_frame()
canvas_board = create_canvas_board()

# Painted components
orange_block = create_rectangular_block(
    "Orange_Tan_Block", center=(0.10, -0.12), size=(0.26, 0.38), depth=0.0022, mat=mat_orange
)

organic_green_1 = create_organic_patch(
    "Organic_Green_Patch_Large", center=(-0.12, 0.16), radii=(0.20, 0.24), seed=14, depth=0.0016, mat=mat_green
)

organic_olive_2 = create_organic_patch(
    "Organic_Olive_Patch_Medium", center=(0.12, 0.16), radii=(0.17, 0.19), seed=42, depth=0.0024, mat=mat_olive
)

organic_sage_3 = create_organic_patch(
    "Organic_Sage_Patch_Lower", center=(-0.14, -0.20), radii=(0.14, 0.15), seed=87, depth=0.0014, mat=mat_sage
)

organic_olive_4 = create_organic_patch(
    "Organic_Olive_Accent_Top", center=(-0.02, 0.32), radii=(0.08, 0.08), seed=105, depth=0.0018, mat=mat_olive
)

hanger = create_sawtooth_hanger()
rivet_l = create_rivet(-0.03, 0.035, 0.41)
rivet_r = create_rivet(0.03, 0.035, 0.41)

# Parent everything to main frame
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
