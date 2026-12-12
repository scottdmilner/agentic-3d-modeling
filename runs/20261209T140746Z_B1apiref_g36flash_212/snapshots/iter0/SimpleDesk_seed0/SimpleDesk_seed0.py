import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)

def set_bsdf_prop(bsdf, name, value):
    if name in bsdf.inputs:
        bsdf.inputs[name].default_value = value

def create_material(name, color, roughness=0.3, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        set_bsdf_prop(bsdf, 'Base Color', color)
        set_bsdf_prop(bsdf, 'Roughness', roughness)
        set_bsdf_prop(bsdf, 'Metallic', metallic)
    return mat

def create_object_from_bm(name, bm, material=None, bevel_w=0.0, bevel_seg=3):
    for f in bm.faces:
        f.smooth = True
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    if material:
        obj.data.materials.append(material)
        
    if bevel_w > 0.0:
        mod = obj.modifiers.new(name="Bevel", type='BEVEL')
        mod.width = bevel_w
        mod.segments = bevel_seg
        mod.limit_method = 'ANGLE'
        mod.angle_limit = math.radians(40)
        
    return obj

def add_strut(bm, p1, p2, width, depth):
    p1 = Vector(p1)
    p2 = Vector(p2)
    vec = p2 - p1
    length = vec.length
    if length < 1e-6:
        return
    center = (p1 + p2) * 0.5
    
    z_axis = vec.normalized()
    up_hint = Vector((0, 0, 1))
    if abs(z_axis.dot(up_hint)) > 0.95:
        up_hint = Vector((1, 0, 0))
    x_axis = up_hint.cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    
    rot = Matrix((
        (x_axis.x, y_axis.x, z_axis.x),
        (x_axis.y, y_axis.y, z_axis.y),
        (x_axis.z, y_axis.z, z_axis.z)
    ))
    
    res = bmesh.ops.create_cube(bm, size=1.0)
    scale_m = Matrix.Scale(width, 4, Vector((1, 0, 0))) @ \
              Matrix.Scale(depth, 4, Vector((0, 1, 0))) @ \
              Matrix.Scale(length, 4, Vector((0, 0, 1)))
    trans_m = Matrix.Translation(center) @ rot.to_4x4() @ scale_m
    bmesh.ops.transform(bm, matrix=trans_m, verts=res['verts'])

def build_tabletop(mat_white):
    bm = bmesh.new()
    center = Vector((0, 0, 0.7325))
    res = bmesh.ops.create_cube(bm, size=1.0)
    scale_mat = Matrix.Scale(1.40, 4, Vector((1, 0, 0))) @ \
                Matrix.Scale(0.70, 4, Vector((0, 1, 0))) @ \
                Matrix.Scale(0.035, 4, Vector((0, 0, 1)))
    trans_mat = Matrix.Translation(center) @ scale_mat
    bmesh.ops.transform(bm, matrix=trans_mat, verts=res['verts'])
    
    return create_object_from_bm("Tabletop", bm, mat_white, bevel_w=0.003, bevel_seg=3)

def build_metal_frame(mat_metal):
    bm = bmesh.new()
    tube_size = 0.03
    
    x_coords = [-0.58, 0.58]
    for x in x_coords:
        p_tf = Vector((x, 0.25, 0.70))   # Top front
        p_tb = Vector((x, -0.25, 0.70))  # Top back
        p_bf = Vector((x, 0.31, 0.03))   # Bottom front (trapezoid flare)
        p_bb = Vector((x, -0.31, 0.03))  # Bottom back (trapezoid flare)
        
        # Outer trapezoidal frame loops
        add_strut(bm, p_tb, p_tf, tube_size, tube_size)
        add_strut(bm, p_tf, p_bf, tube_size, tube_size)
        add_strut(bm, p_bf, p_bb, tube_size, tube_size)
        add_strut(bm, p_bb, p_tb, tube_size, tube_size)
        
        # Mid-height shelf support crossbars at Z = 0.35m
        z_target = 0.35
        t_f = (z_target - p_bf.z) / (p_tf.z - p_bf.z)
        p_mid_f = p_bf.lerp(p_tf, t_f)
        
        t_b = (z_target - p_bb.z) / (p_tb.z - p_bb.z)
        p_mid_b = p_bb.lerp(p_tb, t_b)
        
        add_strut(bm, p_mid_b, p_mid_f, 0.025, 0.025)

    # Longitudinal under-tabletop support rails connecting left and right frames
    for y_r in [-0.18, 0.18]:
        p_left = Vector((-0.58, y_r, 0.695))
        p_right = Vector((0.58, y_r, 0.695))
        add_strut(bm, p_left, p_right, 0.025, 0.025)
        
    return create_object_from_bm("MetalLegsFrame", bm, mat_metal, bevel_w=0.002, bevel_seg=2)

def build_lower_shelf(mat_dark_gray, mat_metal):
    bm = bmesh.new()
    center = Vector((0, 0, 0.3625))
    res = bmesh.ops.create_cube(bm, size=1.0)
    scale_mat = Matrix.Scale(1.14, 4, Vector((1, 0, 0))) @ \
                Matrix.Scale(0.44, 4, Vector((0, 1, 0))) @ \
                Matrix.Scale(0.02, 4, Vector((0, 0, 1)))
    trans_mat = Matrix.Translation(center) @ scale_mat
    bmesh.ops.transform(bm, matrix=trans_mat, verts=res['verts'])
    
    shelf_obj = create_object_from_bm("LowerShelf", bm, mat_dark_gray, bevel_w=0.0025, bevel_seg=3)

    # Metal mounting brackets securing shelf to crossbars
    bm_b = bmesh.new()
    for bx in [-0.565, 0.565]:
        for by in [-0.15, 0.15]:
            res_b = bmesh.ops.create_cube(bm_b, size=1.0)
            s_mat = Matrix.Scale(0.025, 4, Vector((1, 0, 0))) @ \
                    Matrix.Scale(0.04, 4, Vector((0, 1, 0))) @ \
                    Matrix.Scale(0.015, 4, Vector((0, 0, 1)))
            t_mat = Matrix.Translation(Vector((bx, by, 0.35))) @ s_mat
            bmesh.ops.transform(bm_b, matrix=t_mat, verts=res_b['verts'])
            
    brackets_obj = create_object_from_bm("ShelfBrackets", bm_b, mat_metal, bevel_w=0.001, bevel_seg=2)
    
    return shelf_obj, brackets_obj

def build_feet_glides(mat_plastic):
    bm = bmesh.new()
    x_coords = [-0.58, 0.58]
    for x in x_coords:
        feet_pos = [
            Vector((x, 0.31, 0.015)),
            Vector((x, -0.31, 0.015))
        ]
        for pos in feet_pos:
            res = bmesh.ops.create_cube(bm, size=1.0)
            scale_mat = Matrix.Scale(0.036, 4, Vector((1, 0, 0))) @ \
                        Matrix.Scale(0.036, 4, Vector((0, 1, 0))) @ \
                        Matrix.Scale(0.03, 4, Vector((0, 0, 1)))
            trans_mat = Matrix.Translation(pos) @ scale_mat
            bmesh.ops.transform(bm, matrix=trans_mat, verts=res['verts'])
            
    return create_object_from_bm("FeetGlides", bm, mat_plastic, bevel_w=0.003, bevel_seg=2)

def generate_desk():
    clear_scene()
    
    mat_white = create_material("Mat_Tabletop_White", (0.94, 0.94, 0.94, 1.0), roughness=0.22, metallic=0.0)
    mat_metal = create_material("Mat_Legs_BlackMetal", (0.04, 0.04, 0.04, 1.0), roughness=0.35, metallic=0.85)
    mat_dark_gray = create_material("Mat_Shelf_DarkGray", (0.13, 0.14, 0.16, 1.0), roughness=0.4, metallic=0.0)
    mat_plastic = create_material("Mat_Feet_Plastic", (0.02, 0.02, 0.02, 1.0), roughness=0.65, metallic=0.0)

    tabletop_obj = build_tabletop(mat_white)
    frame_obj = build_metal_frame(mat_metal)
    feet_obj = build_feet_glides(mat_plastic)
    shelf_obj, brackets_obj = build_lower_shelf(mat_dark_gray, mat_metal)
    
    # Root container object
    root_desk = bpy.data.objects.new("DeskAssembly", None)
    bpy.context.collection.objects.link(root_desk)
    
    for child in [tabletop_obj, frame_obj, feet_obj, shelf_obj, brackets_obj]:
        child.parent = root_desk

generate_desk()