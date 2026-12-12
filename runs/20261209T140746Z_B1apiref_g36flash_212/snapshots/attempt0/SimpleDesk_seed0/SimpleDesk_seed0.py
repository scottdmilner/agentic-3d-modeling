import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_materials():
    # Tabletop material - clean white finish
    mat_tabletop = bpy.data.materials.new(name="Mat_Tabletop_White")
    nodes_t = mat_tabletop.node_tree.nodes
    bsdf_t = nodes_t.get("Principled BSDF")
    if bsdf_t:
        bsdf_t.inputs['Base Color'].default_value = (0.94, 0.94, 0.94, 1.0)
        bsdf_t.inputs['Roughness'].default_value = 0.22
        bsdf_t.inputs['Specular IOR Level'].default_value = 0.5

    # Metal legs material - satin black metal finish
    mat_metal = bpy.data.materials.new(name="Mat_Legs_BlackMetal")
    nodes_m = mat_metal.node_tree.nodes
    bsdf_m = nodes_m.get("Principled BSDF")
    if bsdf_m:
        bsdf_m.inputs['Base Color'].default_value = (0.04, 0.04, 0.04, 1.0)
        bsdf_m.inputs['Metallic'].default_value = 0.85
        bsdf_m.inputs['Roughness'].default_value = 0.35

    # Lower shelf material - dark gray finish
    mat_shelf = bpy.data.materials.new(name="Mat_Shelf_DarkGray")
    nodes_s = mat_shelf.node_tree.nodes
    bsdf_s = nodes_s.get("Principled BSDF")
    if bsdf_s:
        bsdf_s.inputs['Base Color'].default_value = (0.13, 0.14, 0.16, 1.0)
        bsdf_s.inputs['Roughness'].default_value = 0.4

    # Feet material - matte plastic glides
    mat_plastic = bpy.data.materials.new(name="Mat_Feet_Plastic")
    nodes_p = mat_plastic.node_tree.nodes
    bsdf_p = nodes_p.get("Principled BSDF")
    if bsdf_p:
        bsdf_p.inputs['Base Color'].default_value = (0.02, 0.02, 0.02, 1.0)
        bsdf_p.inputs['Roughness'].default_value = 0.65

    return mat_tabletop, mat_metal, mat_shelf, mat_plastic

def set_mesh_smooth_and_material(obj, material):
    if material:
        obj.data.materials.append(material)
    for p in obj.data.polygons:
        p.smooth = True
    obj.data.update()

def add_strut(bm, p1, p2, size_u, size_v, up_hint=Vector((0, 0, 1))):
    p1 = Vector(p1)
    p2 = Vector(p2)
    vec = p2 - p1
    length = vec.length
    if length < 1e-6:
        return
    center = (p1 + p2) * 0.5
    
    z_axis = vec.normalized()
    if abs(z_axis.dot(up_hint)) > 0.98:
        up_hint = Vector((1, 0, 0))
    x_axis = up_hint.cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    
    rot = Matrix((
        (x_axis.x, y_axis.x, z_axis.x),
        (x_axis.y, y_axis.y, z_axis.y),
        (x_axis.z, y_axis.z, z_axis.z)
    )).to_4x4()
    
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res['verts']
    
    scale_mat = Matrix.Scale(size_u, 4, Vector((1, 0, 0))) @ \
                Matrix.Scale(size_v, 4, Vector((0, 1, 0))) @ \
                Matrix.Scale(length, 4, Vector((0, 0, 1)))
    
    trans_mat = Matrix.Translation(center) @ rot @ scale_mat
    bmesh.ops.transform(bm, matrix=trans_mat, verts=verts)

def build_metal_frame(mat_metal):
    bm = bmesh.new()
    tube_size = 0.03
    
    x_coords = [-0.58, 0.58]
    for x in x_coords:
        # Trapezoid frame vertices for side profiles
        p_tf = Vector((x, 0.25, 0.70))   # Top front
        p_tb = Vector((x, -0.25, 0.70))  # Top back
        p_bf = Vector((x, 0.31, 0.03))   # Bottom front (wider flare)
        p_bb = Vector((x, -0.31, 0.03))  # Bottom back (wider flare)
        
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
        p_left = Vector((-0.58, y_r, 0.69))
        p_right = Vector((0.58, y_r, 0.69))
        add_strut(bm, p_left, p_right, 0.025, 0.025)
        
    mesh = bpy.data.meshes.new("MetalFrameMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("MetalLegsFrame", mesh)
    bpy.context.collection.objects.link(obj)
    
    set_mesh_smooth_and_material(obj, mat_metal)
    
    mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    mod.width = 0.002
    mod.segments = 2
    mod.limit_method = 'ANGLE'
    mod.angle_limit = math.radians(40)
    
    return obj

def build_feet_glides(mat_plastic):
    bm = bmesh.new()
    x_coords = [-0.58, 0.58]
    for x in x_coords:
        feet_pos = [
            Vector((x, 0.31, 0.015)),
            Vector((x, -0.31, 0.015))
        ]
        for pos in feet_pos:
            bmesh.ops.create_cone(
                bm,
                cap_ends=True,
                cap_tris=False,
                segments=16,
                radius1=0.018,
                radius2=0.018,
                depth=0.03,
                matrix=Matrix.Translation(pos)
            )
            
    mesh = bpy.data.meshes.new("FeetGlidesMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("FeetGlides", mesh)
    bpy.context.collection.objects.link(obj)
    set_mesh_smooth_and_material(obj, mat_plastic)
    return obj

def build_tabletop(mat_white):
    bm = bmesh.new()
    # Tabletop dimensions: X = 1.40m, Y = 0.70m, Z = 0.035m
    center = Vector((0, 0, 0.7325))
    res = bmesh.ops.create_cube(bm, size=1.0)
    scale_mat = Matrix.Scale(1.40, 4, Vector((1, 0, 0))) @ \
                Matrix.Scale(0.70, 4, Vector((0, 1, 0))) @ \
                Matrix.Scale(0.035, 4, Vector((0, 0, 1)))
    trans_mat = Matrix.Translation(center) @ scale_mat
    bmesh.ops.transform(bm, matrix=trans_mat, verts=res['verts'])
    
    mesh = bpy.data.meshes.new("TabletopMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Tabletop", mesh)
    bpy.context.collection.objects.link(obj)
    set_mesh_smooth_and_material(obj, mat_white)
    
    mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    mod.width = 0.003
    mod.segments = 3
    mod.limit_method = 'ANGLE'
    mod.angle_limit = math.radians(40)
    
    return obj

def build_lower_shelf(mat_dark_gray, mat_metal):
    bm = bmesh.new()
    # Shelf dimensions: X = 1.14m, Y = 0.44m, Z = 0.02m
    center = Vector((0, 0, 0.3625))
    res = bmesh.ops.create_cube(bm, size=1.0)
    scale_mat = Matrix.Scale(1.14, 4, Vector((1, 0, 0))) @ \
                Matrix.Scale(0.44, 4, Vector((0, 1, 0))) @ \
                Matrix.Scale(0.02, 4, Vector((0, 0, 1)))
    trans_mat = Matrix.Translation(center) @ scale_mat
    bmesh.ops.transform(bm, matrix=trans_mat, verts=res['verts'])
    
    mesh = bpy.data.meshes.new("LowerShelfMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("LowerShelf", mesh)
    bpy.context.collection.objects.link(obj)
    set_mesh_smooth_and_material(obj, mat_dark_gray)
    
    mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    mod.width = 0.0025
    mod.segments = 3
    mod.limit_method = 'ANGLE'
    mod.angle_limit = math.radians(40)
    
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
            
    mesh_b = bpy.data.meshes.new("ShelfBracketsMesh")
    bm_b.to_mesh(mesh_b)
    bm_b.free()
    
    obj_b = bpy.data.objects.new("ShelfBrackets", mesh_b)
    bpy.context.collection.objects.link(obj_b)
    set_mesh_smooth_and_material(obj_b, mat_metal)
    
    return obj, obj_b

def generate_desk():
    clear_scene()
    
    mat_white, mat_metal, mat_dark_gray, mat_plastic = create_materials()
    
    # Root container object
    root_desk = bpy.data.objects.new("ModernDesk", None)
    bpy.context.collection.objects.link(root_desk)
    
    tabletop_obj = build_tabletop(mat_white)
    frame_obj = build_metal_frame(mat_metal)
    feet_obj = build_feet_glides(mat_plastic)
    shelf_obj, brackets_obj = build_lower_shelf(mat_dark_gray, mat_metal)
    
    # Attach all desk parts to root hierarchy
    for child in [tabletop_obj, frame_obj, feet_obj, shelf_obj, brackets_obj]:
        child.parent = root_desk

generate_desk()
