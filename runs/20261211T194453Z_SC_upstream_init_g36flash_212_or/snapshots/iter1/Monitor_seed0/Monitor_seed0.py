import math
import bpy
import bmesh
from mathutils import Vector

def clear_scene():
    """Clear all existing objects, meshes, and materials from the scene."""
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

def create_materials():
    """Create all required procedural materials with proper non-reflective tones."""
    # 1. Display Screen Material (Gray Cloud Texture)
    mat_screen = bpy.data.materials.new(name="Mat_Screen_Cloud")
    mat_screen.use_nodes = True
    nodes = mat_screen.node_tree.nodes
    links = mat_screen.node_tree.links
    nodes.clear()
    
    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_ramp = nodes.new(type='ShaderNodeValToRGB')
    node_noise = nodes.new(type='ShaderNodeTexNoise')
    node_texcoord = nodes.new(type='ShaderNodeTexCoord')
    
    if 'Scale' in node_noise.inputs:
        node_noise.inputs['Scale'].default_value = 8.0
    if 'Detail' in node_noise.inputs:
        node_noise.inputs['Detail'].default_value = 4.0
        
    node_ramp.color_ramp.elements[0].position = 0.2
    node_ramp.color_ramp.elements[0].color = (0.12, 0.14, 0.16, 1.0)
    node_ramp.color_ramp.elements[1].position = 0.8
    node_ramp.color_ramp.elements[1].color = (0.35, 0.38, 0.42, 1.0)
    
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.25
    if 'Metallic' in node_bsdf.inputs:
        node_bsdf.inputs['Metallic'].default_value = 0.0
        
    links.new(node_texcoord.outputs['Generated'], node_noise.inputs['Vector'])
    links.new(node_noise.outputs['Factor'], node_ramp.inputs['Fac'])
    links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    
    # 2. Tan & Silver Metallic Bezel Material
    mat_bezel = bpy.data.materials.new(name="Mat_Bezel_TanSilver")
    mat_bezel.use_nodes = True
    nodes = mat_bezel.node_tree.nodes
    links = mat_bezel.node_tree.links
    nodes.clear()
    
    n_out = nodes.new(type='ShaderNodeOutputMaterial')
    n_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    n_ramp = nodes.new(type='ShaderNodeValToRGB')
    n_noise = nodes.new(type='ShaderNodeTexNoise')
    
    if 'Scale' in n_noise.inputs:
        n_noise.inputs['Scale'].default_value = 15.0
        
    n_ramp.color_ramp.elements[0].position = 0.3
    n_ramp.color_ramp.elements[0].color = (0.72, 0.66, 0.58, 1.0) # Light tan
    n_ramp.color_ramp.elements[1].position = 0.7
    n_ramp.color_ramp.elements[1].color = (0.78, 0.80, 0.82, 1.0) # Silver
    
    if 'Metallic' in n_bsdf.inputs:
        n_bsdf.inputs['Metallic'].default_value = 0.6
    if 'Roughness' in n_bsdf.inputs:
        n_bsdf.inputs['Roughness'].default_value = 0.35
        
    links.new(n_noise.outputs['Factor'], n_ramp.inputs['Fac'])
    links.new(n_ramp.outputs['Color'], n_bsdf.inputs['Base Color'])
    links.new(n_bsdf.outputs['BSDF'], n_out.inputs['Surface'])

    # 3. Dark Base & Housing Material
    mat_dark = bpy.data.materials.new(name="Mat_Dark_Base")
    mat_dark.use_nodes = True
    bsdf_dark = mat_dark.node_tree.nodes.get("Principled BSDF")
    if bsdf_dark:
        if 'Base Color' in bsdf_dark.inputs:
            bsdf_dark.inputs['Base Color'].default_value = (0.04, 0.04, 0.05, 1.0)
        if 'Metallic' in bsdf_dark.inputs:
            bsdf_dark.inputs['Metallic'].default_value = 0.1
        if 'Roughness' in bsdf_dark.inputs:
            bsdf_dark.inputs['Roughness'].default_value = 0.5

    # 4. Silver Stand Arm Material
    mat_arm = bpy.data.materials.new(name="Mat_Silver_Arm")
    mat_arm.use_nodes = True
    bsdf_arm = mat_arm.node_tree.nodes.get("Principled BSDF")
    if bsdf_arm:
        if 'Base Color' in bsdf_arm.inputs:
            bsdf_arm.inputs['Base Color'].default_value = (0.65, 0.67, 0.70, 1.0)
        if 'Metallic' in bsdf_arm.inputs:
            bsdf_arm.inputs['Metallic'].default_value = 0.85
        if 'Roughness' in bsdf_arm.inputs:
            bsdf_arm.inputs['Roughness'].default_value = 0.3

    return mat_screen, mat_bezel, mat_dark, mat_arm

def create_monitor_mesh():
    clear_scene()
    mat_screen, mat_bezel, mat_dark, mat_arm = create_materials()
    
    created_objects = []

    # 1. Dark Base Stand
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.02, 0.01))
    base = bpy.context.active_object
    base.name = "Part_Base"
    base.scale = (0.28, 0.18, 0.016)
    base.data.materials.append(mat_dark)
    created_objects.append(base)
    
    # Base bevel modifier for rounded clean stand edges
    mod_base = base.modifiers.new(name="Bevel", type='BEVEL')
    mod_base.width = 0.02
    mod_base.segments = 3

    # Base rubber foot pads / trim
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.02, 0.002))
    base_feet = bpy.context.active_object
    base_feet.name = "Part_Base_Feet"
    base_feet.scale = (0.282, 0.182, 0.004)
    base_feet.data.materials.append(mat_dark)
    created_objects.append(base_feet)

    # 2. Pedestal Arm (Slim silver metallic post)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.016, depth=0.22, location=(0, 0.04, 0.12))
    arm = bpy.context.active_object
    arm.name = "Part_Arm"
    arm.scale = (1.0, 0.7, 1.0) # Slim flat profile
    arm.data.materials.append(mat_arm)
    created_objects.append(arm)

    # Arm Hinge / Bracket mount behind screen
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.03, 0.22))
    arm_mount = bpy.context.active_object
    arm_mount.name = "Part_Arm_Mount"
    arm_mount.scale = (0.06, 0.03, 0.06)
    arm_mount.data.materials.append(mat_dark)
    created_objects.append(arm_mount)

    # 3. Rear Cabinet Housing (Dark back casing)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.012, 0.26))
    housing = bpy.context.active_object
    housing.name = "Part_Housing"
    housing.scale = (0.48, 0.025, 0.28)
    housing.data.materials.append(mat_dark)
    created_objects.append(housing)

    # Housing Bevel
    mod_h = housing.modifiers.new(name="Bevel", type='BEVEL')
    mod_h.width = 0.015
    mod_h.segments = 3

    # 4. Light Tan-and-Silver Metallic Bezel Frame
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.002, 0.26))
    bezel = bpy.context.active_object
    bezel.name = "Part_Bezel"
    bezel.scale = (0.54, 0.014, 0.32)
    bezel.data.materials.append(mat_bezel)
    created_objects.append(bezel)

    # Bevel on bezel frame edges
    mod_b = bezel.modifiers.new(name="Bevel", type='BEVEL')
    mod_b.width = 0.008
    mod_b.segments = 2

    # 5. Display Surface Screen (Gray Cloud Textured Surface)
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, -0.010, 0.26))
    screen = bpy.context.active_object
    screen.name = "Part_Screen"
    screen.rotation_euler = (math.radians(90), 0, 0)
    screen.scale = (0.518, 0.298, 1.0)
    screen.data.materials.append(mat_screen)
    created_objects.append(screen)

    # Apply all modifiers and join objects into one solid final mesh object
    bpy.ops.object.select_all(action='DESELECT')
    for obj in created_objects:
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        for mod in list(obj.modifiers):
            bpy.ops.object.modifier_apply(modifier=mod.name)

    bpy.ops.object.join()
    final_monitor = bpy.context.active_object
    final_monitor.name = "Flat_Panel_Monitor"
    
    # Orient slightly to show off three-quarter view cleanly at origin
    final_monitor.location = (0, 0, 0)

create_monitor_mesh()