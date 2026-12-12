import math
import bpy

def clear_scene():
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

def create_materials():
    # 1. Dark Base & Rear Cabinet Material
    mat_dark = bpy.data.materials.new(name="Mat_Dark")
    mat_dark.use_nodes = True
    bsdf_dark = mat_dark.node_tree.nodes.get("Principled BSDF")
    if bsdf_dark:
        bsdf_dark.inputs['Base Color'].default_value = (0.05, 0.05, 0.06, 1.0)
        bsdf_dark.inputs['Roughness'].default_value = 0.4
        bsdf_dark.inputs['Metallic'].default_value = 0.1

    # 2. Silver Pedestal Arm Material
    mat_silver = bpy.data.materials.new(name="Mat_Silver")
    mat_silver.use_nodes = True
    bsdf_silver = mat_silver.node_tree.nodes.get("Principled BSDF")
    if bsdf_silver:
        bsdf_silver.inputs['Base Color'].default_value = (0.70, 0.72, 0.75, 1.0)
        bsdf_silver.inputs['Roughness'].default_value = 0.25
        bsdf_silver.inputs['Metallic'].default_value = 0.85

    # 3. Tan & Silver Metallic Bezel Material
    mat_bezel = bpy.data.materials.new(name="Mat_Bezel")
    mat_bezel.use_nodes = True
    nodes = mat_bezel.node_tree.nodes
    links = mat_bezel.node_tree.links
    nodes.clear()
    
    b_out = nodes.new(type='ShaderNodeOutputMaterial')
    b_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    b_bsdf.inputs['Metallic'].default_value = 0.65
    b_bsdf.inputs['Roughness'].default_value = 0.35
    
    b_tex = nodes.new(type='ShaderNodeTexNoise')
    if 'Scale' in b_tex.inputs:
        b_tex.inputs['Scale'].default_value = 10.0
        
    b_ramp = nodes.new(type='ShaderNodeValToRGB')
    b_ramp.color_ramp.elements[0].position = 0.3
    b_ramp.color_ramp.elements[0].color = (0.65, 0.58, 0.48, 1.0)  # Light tan
    b_ramp.color_ramp.elements[1].position = 0.7
    b_ramp.color_ramp.elements[1].color = (0.75, 0.77, 0.80, 1.0)  # Silver
    
    links.new(b_tex.outputs['Factor'], b_ramp.inputs['Fac'])
    links.new(b_ramp.outputs['Color'], b_bsdf.inputs['Base Color'])
    links.new(b_bsdf.outputs['BSDF'], b_out.inputs['Surface'])

    # 4. Gray Cloud Textured Display Surface Material
    mat_screen = bpy.data.materials.new(name="Mat_Screen")
    mat_screen.use_nodes = True
    nodes = mat_screen.node_tree.nodes
    links = mat_screen.node_tree.links
    nodes.clear()
    
    s_out = nodes.new(type='ShaderNodeOutputMaterial')
    s_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    s_bsdf.inputs['Roughness'].default_value = 0.3
    s_bsdf.inputs['Metallic'].default_value = 0.0
    
    s_tc = nodes.new(type='ShaderNodeTexCoord')
    s_tex = nodes.new(type='ShaderNodeTexNoise')
    if 'Scale' in s_tex.inputs:
        s_tex.inputs['Scale'].default_value = 6.0
    if 'Detail' in s_tex.inputs:
        s_tex.inputs['Detail'].default_value = 3.0
        
    s_ramp = nodes.new(type='ShaderNodeValToRGB')
    s_ramp.color_ramp.elements[0].position = 0.15
    s_ramp.color_ramp.elements[0].color = (0.12, 0.14, 0.17, 1.0)  # Dark gray cloud
    s_ramp.color_ramp.elements[1].position = 0.85
    s_ramp.color_ramp.elements[1].color = (0.42, 0.45, 0.48, 1.0)  # Light gray cloud
    
    links.new(s_tc.outputs['Object'], s_tex.inputs['Vector'])
    links.new(s_tex.outputs['Factor'], s_ramp.inputs['Fac'])
    links.new(s_ramp.outputs['Color'], s_bsdf.inputs['Base Color'])
    links.new(s_bsdf.outputs['BSDF'], s_out.inputs['Surface'])

    return mat_dark, mat_silver, mat_bezel, mat_screen

def build_monitor():
    clear_scene()
    mat_dark, mat_silver, mat_bezel, mat_screen = create_materials()
    parts = []

    # 1. Wide Rectangular Dark Base Stand
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.01))
    base = bpy.context.active_object
    base.name = "Part_Base"
    base.scale = (0.34, 0.20, 0.015)
    base.data.materials.append(mat_dark)
    parts.append(base)
    
    mod_base = base.modifiers.new(name="Bevel", type='BEVEL')
    mod_base.width = 0.008
    mod_base.segments = 3

    # 2. Slim Central Pedestal Arm
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.03, 0.14))
    arm = bpy.context.active_object
    arm.name = "Part_Arm"
    arm.scale = (0.035, 0.02, 0.24)
    arm.data.materials.append(mat_silver)
    parts.append(arm)
    
    mod_arm = arm.modifiers.new(name="Bevel", type='BEVEL')
    mod_arm.width = 0.003
    mod_arm.segments = 2

    # Arm Back Hinge/Joint
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.02, 0.25))
    joint = bpy.context.active_object
    joint.name = "Part_Joint"
    joint.scale = (0.07, 0.03, 0.06)
    joint.data.materials.append(mat_dark)
    parts.append(joint)

    # 3. Rear Cabinet Housing (Dark Backing)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.008, 0.27))
    housing = bpy.context.active_object
    housing.name = "Part_Housing"
    housing.scale = (0.54, 0.022, 0.33)
    housing.data.materials.append(mat_dark)
    parts.append(housing)

    mod_h = housing.modifiers.new(name="Bevel", type='BEVEL')
    mod_h.width = 0.012
    mod_h.segments = 3

    # 4. Tan-and-Silver Metallic Bezel Frame
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.006, 0.27))
    bezel = bpy.context.active_object
    bezel.name = "Part_Bezel"
    bezel.scale = (0.56, 0.01, 0.35)
    bezel.data.materials.append(mat_bezel)
    parts.append(bezel)

    mod_b = bezel.modifiers.new(name="Bevel", type='BEVEL')
    mod_b.width = 0.004
    mod_b.segments = 2

    # 5. Display Screen Surface (Facing Front -Y)
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, -0.012, 0.27))
    screen = bpy.context.active_object
    screen.name = "Part_Screen"
    screen.rotation_euler = (-math.radians(90), 0, 0)  # Face normal pointing -Y
    screen.scale = (0.52, 0.31, 1.0)
    screen.data.materials.append(mat_screen)
    parts.append(screen)

    # Apply all modifiers and join into a single coherent object
    bpy.ops.object.select_all(action='DESELECT')
    for p in parts:
        p.select_set(True)
        bpy.context.view_layer.objects.active = p
        for mod in list(p.modifiers):
            bpy.ops.object.modifier_apply(modifier=mod.name)

    bpy.ops.object.join()
    final_monitor = bpy.context.active_object
    final_monitor.name = "Flat_Panel_Monitor"

build_monitor()