import bpy
import bmesh
import math
import random
from mathutils import Vector, Euler

# -----------------------------------------------------------------------------
# 1. Clear Default Scene and Reset Cursor
# -----------------------------------------------------------------------------
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

bpy.context.scene.cursor.location = (0, 0, 0)

# -----------------------------------------------------------------------------
# 2. Material Creation Helper (Blender 5.0 Compliant)
# -----------------------------------------------------------------------------
def create_material(name, color_rgba, roughness=0.35):
    mat = bpy.data.materials.new(name=name)
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color_rgba
        bsdf.inputs["Roughness"].default_value = roughness
    return mat

mat_magenta    = create_material("Mat_Magenta",    (0.85, 0.05, 0.45, 1.0), 0.30)
mat_light_pink = create_material("Mat_LightPink", (0.98, 0.42, 0.70, 1.0), 0.30)
mat_lavender   = create_material("Mat_Lavender",  (0.68, 0.52, 0.95, 1.0), 0.30)
mat_blue       = create_material("Mat_Blue",      (0.05, 0.42, 0.92, 1.0), 0.30)
mat_green      = create_material("Mat_Green",     (0.08, 0.85, 0.38, 1.0), 0.30)
mat_black      = create_material("Mat_Black",     (0.02, 0.02, 0.02, 1.0), 0.60)

# -----------------------------------------------------------------------------
# 3. Main Packaging Box Shell
# -----------------------------------------------------------------------------
W, D, H = 1.0, 0.8, 1.3  # Box dimensions: Width (X), Depth (Y), Height (Z)

bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
for v in bm.verts:
    v.co.x *= W
    v.co.y *= D
    v.co.z *= H

box_mesh = bpy.data.meshes.new("BoxMesh")
bm.to_mesh(box_mesh)
bm.free()

box_obj = bpy.data.objects.new("PackagingBox", box_mesh)
box_obj.location = (0, 0, 0)
bpy.context.collection.objects.link(box_obj)
box_obj.data.materials.append(mat_magenta)

# Apply cardboard edge bevel modifier
bev = box_obj.modifiers.new(name="CardboardBevel", type='BEVEL')
bev.width = 0.012
bev.segments = 3
bev.limit_method = 'ANGLE'
bev.angle_limit = math.radians(40)

# -----------------------------------------------------------------------------
# 4. Box Architectural Details: Flaps & Glue Seam
# -----------------------------------------------------------------------------
def create_panel(name, size, loc, mat, parent_obj):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    if parent_obj:
        obj.parent = parent_obj
    return obj

# Top major flaps (slightly layered for structural realism)
create_panel("TopFlapLeft", (W/2 - 0.005, D - 0.01, 0.003), 
             (-W/4 + 0.002, 0, H/2 + 0.0015), mat_magenta, box_obj)
create_panel("TopFlapRight", (W/2 - 0.005, D - 0.01, 0.003), 
             (W/4 - 0.002, 0, H/2 + 0.0010), mat_magenta, box_obj)

# Glued edge flap on side corner
create_panel("SideGlueSeam", (0.004, 0.05, H - 0.02), 
             (W/2 + 0.001, -D/2 + 0.025, 0), mat_magenta, box_obj)

# -----------------------------------------------------------------------------
# 5. Blue Color Block Graphics
# -----------------------------------------------------------------------------
def add_block_decal(name, width, height, center, normal, mat, parent_obj):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= width
        v.co.y *= height
        v.co.z *= 0.002
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = center
    norm_vec = Vector(normal).normalized()
    rot_q = Vector((0, 0, 1)).rotation_difference(norm_vec)
    obj.rotation_euler = rot_q.to_euler()
    
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    if parent_obj:
        obj.parent = parent_obj
    return obj

add_block_decal("BlueBlock_Front", 0.45, 0.65, (-0.15, D/2 + 0.0015, 0.10), (0, 1, 0), mat_blue, box_obj)
add_block_decal("BlueBlock_Back",  0.35, 0.50, ( 0.20, -D/2 - 0.0015, -0.10), (0, -1, 0), mat_blue, box_obj)
add_block_decal("BlueBlock_Left",  0.45, 0.60, (-W/2 - 0.0015, -0.05, -0.15), (-1, 0, 0), mat_blue, box_obj)
add_block_decal("BlueBlock_Right", 0.35, 0.45, ( W/2 + 0.0015, 0.10, 0.20), (1, 0, 0), mat_blue, box_obj)
add_block_decal("BlueBlock_Top",   0.35, 0.35, ( 0.15, -0.10, H/2 + 0.0025), (0, 0, 1), mat_blue, box_obj)

# -----------------------------------------------------------------------------
# 6. Pink & Lavender Circles Graphics
# -----------------------------------------------------------------------------
def add_circle_decal(name, center, radius, normal, mat, parent_obj):
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, cap_tris=False, segments=32, radius=radius)
    
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = center
    
    norm_vec = Vector(normal).normalized()
    rot_q = Vector((0, 0, 1)).rotation_difference(norm_vec)
    obj.rotation_euler = rot_q.to_euler()
    
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    if parent_obj:
        obj.parent = parent_obj
    return obj

# Front Face (+Y)
add_circle_decal("C_F1", (-0.30, D/2 + 0.002,  0.40), 0.08, (0, 1, 0), mat_light_pink, box_obj)
add_circle_decal("C_F2", ( 0.20, D/2 + 0.002, -0.30), 0.12, (0, 1, 0), mat_lavender,   box_obj)
add_circle_decal("C_F3", ( 0.30, D/2 + 0.002,  0.35), 0.06, (0, 1, 0), mat_light_pink, box_obj)
add_circle_decal("C_F4", (-0.20, D/2 + 0.002, -0.20), 0.09, (0, 1, 0), mat_lavender,   box_obj)
add_circle_decal("C_F5", ( 0.05, D/2 + 0.002,  0.00), 0.05, (0, 1, 0), mat_light_pink, box_obj)

# Left Face (-X)
add_circle_decal("C_L1", (-W/2 - 0.002,  0.15,  0.30), 0.11, (-1, 0, 0), mat_lavender,   box_obj)
add_circle_decal("C_L2", (-W/2 - 0.002, -0.20, -0.20), 0.07, (-1, 0, 0), mat_light_pink, box_obj)
add_circle_decal("C_L3", (-W/2 - 0.002,  0.25, -0.40), 0.09, (-1, 0, 0), mat_light_pink, box_obj)

# Right Face (+X)
add_circle_decal("C_R1", (W/2 + 0.002, -0.10, -0.25), 0.13, (1, 0, 0), mat_light_pink, box_obj)
add_circle_decal("C_R2", (W/2 + 0.002,  0.20,  0.35), 0.08, (1, 0, 0), mat_lavender,   box_obj)
add_circle_decal("C_R3", (W/2 + 0.002, -0.25,  0.20), 0.06, (1, 0, 0), mat_lavender,   box_obj)

# Top Face (+Z)
add_circle_decal("C_T1", (-0.25,  0.20, H/2 + 0.003), 0.09, (0, 0, 1), mat_light_pink, box_obj)
add_circle_decal("C_T2", ( 0.30,  0.25, H/2 + 0.003), 0.07, (0, 0, 1), mat_lavender,   box_obj)
add_circle_decal("C_T3", (-0.35, -0.20, H/2 + 0.003), 0.11, (0, 0, 1), mat_lavender,   box_obj)
add_circle_decal("C_T4", ( 0.10,  0.25, H/2 + 0.003), 0.05, (0, 0, 1), mat_light_pink, box_obj)

# Back Face (-Y)
add_circle_decal("C_B1", (-0.10, -D/2 - 0.002,  0.25), 0.10, (0, -1, 0), mat_lavender,   box_obj)
add_circle_decal("C_B2", ( 0.25, -D/2 - 0.002, -0.20), 0.08, (0, -1, 0), mat_light_pink, box_obj)

# -----------------------------------------------------------------------------
# 7. Green Dotted Cluster Patterns
# -----------------------------------------------------------------------------
def add_dotted_cluster(name, origin, normal, u_dir, v_dir, rows, cols, spacing, radius, mat, parent_obj):
    norm = Vector(normal).normalized()
    u = Vector(u_dir).normalized()
    v = Vector(v_dir).normalized()
    
    for r in range(rows):
        for c in range(cols):
            stagger = 0.5 * spacing if (r % 2 == 1) else 0.0
            pos = Vector(origin) + u * (c * spacing + stagger) + v * (r * spacing * 0.866)
            dot_name = f"{name}_r{r}_c{c}"
            add_circle_decal(dot_name, pos, radius, norm, mat, parent_obj)

# Front top-left cluster
add_dotted_cluster("Cluster_F1", (-0.42, D/2 + 0.0025, 0.45), (0, 1, 0), (1, 0, 0), (0, 0, 1), 
                   4, 4, 0.035, 0.009, mat_green, box_obj)

# Front bottom-right cluster
add_dotted_cluster("Cluster_F2", (0.12, D/2 + 0.0025, -0.55), (0, 1, 0), (1, 0, 0), (0, 0, 1), 
                   3, 5, 0.030, 0.008, mat_green, box_obj)

# Left face cluster
add_dotted_cluster("Cluster_L1", (-W/2 - 0.0025, -0.25, 0.10), (-1, 0, 0), (0, 1, 0), (0, 0, 1), 
                   4, 4, 0.032, 0.008, mat_green, box_obj)

# Right face cluster
add_dotted_cluster("Cluster_R1", (W/2 + 0.0025, -0.15, 0.35), (1, 0, 0), (0, 1, 0), (0, 0, 1), 
                   3, 4, 0.030, 0.008, mat_green, box_obj)

# Top face cluster
add_dotted_cluster("Cluster_T1", (-0.10, 0.05, H/2 + 0.0035), (0, 0, 1), (1, 0, 0), (0, 1, 0), 
                   4, 5, 0.032, 0.008, mat_green, box_obj)

# -----------------------------------------------------------------------------
# 8. Handwritten Black Scribbled Text Across Top Face (Converted to Mesh)
# -----------------------------------------------------------------------------
def create_scribble_text_mesh(name, start_pt, length, amplitude, frequency, loop_interval, mat, parent_obj):
    curve_data = bpy.data.curves.new(name=name + "_curve", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = 0.0035
    curve_data.bevel_resolution = 3
    
    spline = curve_data.splines.new('BEZIER')
    
    x0, y0, z0 = start_pt
    num_pts = max(6, int(length / 0.012))
    spline.bezier_points.add(num_pts - 1)
    
    dx = length / float(num_pts - 1)
    
    for i in range(num_pts):
        t = i / float(num_pts - 1)
        x = x0 + t * length
        
        main_wave = math.sin(t * math.pi * frequency) * amplitude
        loop_spike = 0.0
        if (i % loop_interval) == 0 and i > 0 and i < num_pts - 1:
            loop_spike = (1.8 if (i % (loop_interval * 2) == 0) else -1.2) * amplitude * 1.5
            
        y = y0 + main_wave + loop_spike + random.uniform(-0.002, 0.002)
        z = z0 + random.uniform(0.0, 0.0004)
        
        bp = spline.bezier_points[i]
        bp.co = (x, y, z)
        bp.handle_left  = (x - dx * 0.4, y - main_wave * 0.2, z)
        bp.handle_right = (x + dx * 0.4, y + main_wave * 0.2, z)
        
    temp_obj = bpy.data.objects.new(name + "_temp", curve_data)
    bpy.context.collection.objects.link(temp_obj)
    
    # Convert curve to mesh cleanly using evaluated depsgraph
    depsgraph = bpy.context.evaluated_depsgraph_get()
    temp_eval = temp_obj.evaluated_get(depsgraph)
    mesh_data = bpy.data.meshes.new_from_object(temp_eval)
    
    mesh_obj = bpy.data.objects.new(name, mesh_data)
    bpy.context.collection.objects.link(mesh_obj)
    mesh_obj.data.materials.append(mat)
    if parent_obj:
        mesh_obj.parent = parent_obj
        
    bpy.data.objects.remove(temp_obj, do_unlink=True)
    return mesh_obj

random.seed(101)
top_z = H/2 + 0.0045

create_scribble_text_mesh("ScribbleLine1", (-0.42,  0.24, top_z), 0.77, 0.015, 12, 4, mat_black, box_obj)
create_scribble_text_mesh("ScribbleLine2", (-0.42,  0.10, top_z), 0.70, 0.012, 14, 5, mat_black, box_obj)
create_scribble_text_mesh("ScribbleLine3", (-0.42, -0.04, top_z), 0.80, 0.014, 16, 4, mat_black, box_obj)
create_scribble_text_mesh("ScribbleLine4", (-0.42, -0.18, top_z), 0.62, 0.011, 10, 3, mat_black, box_obj)
create_scribble_text_mesh("ScribbleLine5", (-0.10, -0.28, top_z), 0.50, 0.016,  8, 3, mat_black, box_obj)

# -----------------------------------------------------------------------------
# 9. Final Scene Setup & Selection
# -----------------------------------------------------------------------------
bpy.context.view_layer.objects.active = box_obj
box_obj.select_set(True)

for obj in bpy.data.objects:
    if obj.type == 'MESH':
        for poly in obj.data.polygons:
            poly.use_smooth = True
        obj.data.update()
