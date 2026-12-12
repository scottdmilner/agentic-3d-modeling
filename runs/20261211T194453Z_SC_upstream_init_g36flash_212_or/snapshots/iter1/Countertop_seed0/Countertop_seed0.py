import bpy
import bmesh
import math

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)

def create_pale_materials():
    # Primary White Quartz Slab Material
    mat_white = bpy.data.materials.new(name="Mat_White_Quartz")
    mat_white.use_nodes = True
    bsdf_w = mat_white.node_tree.nodes.get("Principled BSDF")
    if bsdf_w:
        bsdf_w.inputs['Base Color'].default_value = (0.93, 0.93, 0.94, 1.0)
        bsdf_w.inputs['Roughness'].default_value = 0.18

    # Pale Gray Slab / Base Material
    mat_pale_gray = bpy.data.materials.new(name="Mat_Pale_Gray")
    mat_pale_gray.use_nodes = True
    bsdf_g = mat_pale_gray.node_tree.nodes.get("Principled BSDF")
    if bsdf_g:
        bsdf_g.inputs['Base Color'].default_value = (0.82, 0.83, 0.85, 1.0)
        bsdf_g.inputs['Roughness'].default_value = 0.30

    # Light Ceramic White Accent Material
    mat_accent = bpy.data.materials.new(name="Mat_Light_Accent")
    mat_accent.use_nodes = True
    bsdf_a = mat_accent.node_tree.nodes.get("Principled BSDF")
    if bsdf_a:
        bsdf_a.inputs['Base Color'].default_value = (0.88, 0.89, 0.90, 1.0)
        bsdf_a.inputs['Roughness'].default_value = 0.15

    return mat_white, mat_pale_gray, mat_accent

def create_box(name, min_pt, max_pt, material=None, bevel_radius=0.003):
    dx = max_pt[0] - min_pt[0]
    dy = max_pt[1] - min_pt[1]
    dz = max_pt[2] - min_pt[2]
    cx = (min_pt[0] + max_pt[0]) / 2.0
    cy = (min_pt[1] + max_pt[1]) / 2.0
    cz = (min_pt[2] + max_pt[2]) / 2.0

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, cy, cz))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (dx, dy, dz)
    bpy.ops.object.transform_apply(scale=True)

    if material:
        obj.data.materials.append(material)

    if bevel_radius > 0:
        bev = obj.modifiers.new(name="Bevel", type='BEVEL')
        bev.width = bevel_radius
        bev.segments = 3
        bev.limit_method = 'ANGLE'
        bev.angle_limit = math.radians(30)

    return obj

def build_countertop_assembly():
    clear_scene()
    mat_white, mat_pale_gray, mat_accent = create_pale_materials()

    # Recessed base pedestals (pale gray to maintain uniform white-to-gray palette while casting deep shadows)
    create_box("Base_Pedestal_Main", (-1.75, -0.32, 0.0), (1.75, 0.32, 0.82), material=mat_pale_gray, bevel_radius=0.002)
    create_box("Base_Pedestal_North", (-0.32, 0.32, 0.0), (0.32, 1.55, 0.82), material=mat_pale_gray, bevel_radius=0.002)
    create_box("Base_Pedestal_South", (-1.45, -1.35, 0.0), (-0.75, -0.32, 0.82), material=mat_pale_gray, bevel_radius=0.002)

    # Recessed shadow gap reveal beneath slabs
    create_box("Shadow_Gap_Main", (-1.78, -0.35, 0.82), (1.78, 0.35, 0.84), material=mat_pale_gray, bevel_radius=0.0)
    create_box("Shadow_Gap_North", (-0.35, 0.35, 0.82), (0.35, 1.58, 0.84), material=mat_pale_gray, bevel_radius=0.0)
    create_box("Shadow_Gap_South", (-1.48, -1.38, 0.82), (-0.72, -0.35, 0.84), material=mat_pale_gray, bevel_radius=0.0)

    # Main Countertop Slab Segments (Uniform White Quartz, Z-range 0.84 to 0.90)
    
    # 1. Central Junction Slab
    create_box("Slab_Center", (-0.38, -0.38, 0.84), (0.38, 0.38, 0.90), material=mat_white)

    # 2. East Wing Extension Slab
    create_box("Slab_East_Wing", (0.382, -0.38, 0.84), (1.80, 0.38, 0.90), material=mat_white)

    # 3. West Wing Extension Slab with integrated sink cutout
    slab_west = create_box("Slab_West_Wing", (-1.80, -0.38, 0.84), (-0.382, 0.38, 0.90), material=mat_white)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-1.10, 0.0, 0.87))
    cutter = bpy.context.active_object
    cutter.scale = (0.70, 0.46, 0.12)
    bpy.ops.object.transform_apply(scale=True)

    mod_bool = slab_west.modifiers.new(name="SinkCutout", type='BOOLEAN')
    mod_bool.object = cutter
    mod_bool.operation = 'DIFFERENCE'
    mod_bool.solver = 'EXACT'
    bpy.context.view_layer.objects.active = slab_west
    bpy.ops.object.modifier_apply(modifier="SinkCutout")
    bpy.data.objects.remove(cutter, do_unlink=True)

    # Integrated Pale Basin vessel inside cutout
    create_box("Basin_Vessel", (-1.43, -0.21, 0.68), (-0.77, 0.21, 0.84), material=mat_accent)

    # 4. North Peninsula Slab
    create_box("Slab_North_Peninsula", (-0.38, 0.382, 0.84), (0.38, 1.60, 0.90), material=mat_white)

    # 5. South Wing Slab (Completing the irregular Cross / L-shape layout)
    create_box("Slab_South_Wing", (-1.50, -1.40, 0.84), (-0.70, -0.382, 0.90), material=mat_white)

    # Vertical Waterfall Edge Panels for architectural end caps
    create_box("Waterfall_East", (1.80, -0.38, 0.0), (1.86, 0.38, 0.90), material=mat_white)
    create_box("Waterfall_North", (-0.38, 1.60, 0.0), (0.38, 1.66, 0.90), material=mat_white)
    create_box("Waterfall_South", (-1.50, -1.46, 0.0), (-0.70, -1.40, 0.90), material=mat_white)
    create_box("Waterfall_West", (-1.86, -0.38, 0.0), (-1.80, 0.38, 0.90), material=mat_white)

    # Subtle flush pale ceramic details
    create_box("Flush_Cooktop_Panel", (-0.25, 0.65, 0.90), (0.25, 1.35, 0.903), material=mat_accent)

    # Subtle pale drain runnel grooves beside sink
    for i in range(5):
        gy = -0.12 + i * 0.06
        create_box(f"Runnel_{i}", (-0.70, gy - 0.008, 0.898), (-0.48, gy + 0.008, 0.902), material=mat_pale_gray, bevel_radius=0.001)

build_countertop_assembly()