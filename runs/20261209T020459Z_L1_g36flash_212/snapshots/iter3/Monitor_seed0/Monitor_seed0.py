import math
import bmesh
import bpy
from mathutils import Vector, Euler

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

def create_screen_material(name="Display_Screen_Mat"):
    """Procedural gray cloud-textured display surface material."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_ramp = nodes.new(type='ShaderNodeValToRGB')
    node_noise = nodes.new(type='ShaderNodeTexNoise')
    node_texcoord = nodes.new(type='ShaderNodeTexCoord')
    
    node_out.location = (400, 0)
    node_bsdf.location = (100, 0)
    node_ramp.location = (-150, 0)
    node_noise.location = (-400, 0)
    node_texcoord.location = (-650, 0)
    
    if 'Scale' in node_noise.inputs:
        node_noise.inputs['Scale'].default_value = 14.0
    if 'Detail' in node_noise.inputs:
        node_noise.inputs['Detail'].default_value = 5.0
    if 'Roughness' in node_noise.inputs:
        node_noise.inputs['Roughness'].default_value = 0.6
    
    node_ramp.color_ramp.elements[0].position = 0.2
    node_ramp.color_ramp.elements[0].color = (0.15, 0.16, 0.18, 1.0)
    node_ramp.color_ramp.elements[1].position = 0.8
    node_ramp.color_ramp.elements[1].color = (0.35, 0.38, 0.42, 1.0)
    
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.3
    if 'Metallic' in node_bsdf.inputs:
        node_bsdf.inputs['Metallic'].default_value = 0.0
    
    links.new(node_texcoord.outputs['Object'], node_noise.inputs['Vector'])
    links.new(node_noise.outputs['Factor'], node_ramp.inputs['Fac'])
    links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    
    return mat

def create_bezel_material(name="Tan_Silver_Bezel_Mat"):
    """Light tan-and-silver metallic bezel material."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_ramp = nodes.new(type='ShaderNodeValToRGB')
    node_noise = nodes.new(type='ShaderNodeTexNoise')
    
    node_out.location = (300, 0)
    node_bsdf.location = (0, 0)
    node_ramp.location = (-250, 0)
    node_noise.location = (-500, 0)
    
    if 'Scale' in node_noise.inputs:
        node_noise.inputs['Scale'].default_value = 20.0
        
    node_ramp.color_ramp.elements[0].position = 0.35
    node_ramp.color_ramp.elements[0].color = (0.78, 0.74, 0.68, 1.0)
    node_ramp.color_ramp.elements[1].position = 0.65
    node_ramp.color_ramp.elements[1].color = (0.85, 0.86, 0.88, 1.0)
    
    if 'Metallic' in node_bsdf.inputs:
        node_bsdf.inputs['Metallic'].default_value = 0.85
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.25
        
    links.new(node_noise.outputs['Factor'], node_ramp.inputs['Fac'])
    links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    
    return mat

def create_dark_material(name="Dark_Mat"):
    """Dark charcoal matte material for stand base and rear housing."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        if 'Base Color' in bsdf.inputs:
            bsdf.inputs['Base Color'].default_value = (0.05, 0.05, 0.06, 1.0)
        if 'Metallic' in bsdf.inputs:
            bsdf.inputs['Metallic'].default_value = 0.15
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.4
    return mat

def create_silver_material(name="Silver_Metal_Mat"):
    """Brushed silver metallic material for stand arm accents."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        if 'Base Color' in bsdf.inputs:
            bsdf.inputs['Base Color'].default_value = (0.75, 0.77, 0.80, 1.0)
        if 'Metallic' in bsdf.inputs:
            bsdf.inputs['Metallic'].default_value = 0.95
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.2
    return mat

def create_led_material(name="LED_Accent_Mat"):
    """Emissive status indicator LED material."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        if 'Base Color' in bsdf.inputs:
            bsdf.inputs['Base Color'].default_value = (0.1, 0.7, 1.0, 1.0)
        if 'Emission Color' in bsdf.inputs:
            bsdf.inputs['Emission Color'].default_value = (0.1, 0.7, 1.0, 1.0)
        if 'Emission Strength' in bsdf.inputs:
            bsdf.inputs['Emission Strength'].default_value = 4.0
    return mat

def build_base_stand(mat_dark, mat_silver):
    """Construct the wide rectangular dark base stand with bevels and feet."""
    bm = bmesh.new()
    
    w_bot, d_bot = 0.26, 0.18
    w_top, d_top = 0.246, 0.166
    z0, z1 = 0.003, 0.015
    y_center = 0.01
    
    v_bot = [
        bm.verts.new((-w_bot/2, y_center - d_bot/2, z0)),
        bm.verts.new(( w_bot/2, y_center - d_bot/2, z0)),
        bm.verts.new(( w_bot/2, y_center + d_bot/2, z0)),
        bm.verts.new((-w_bot/2, y_center + d_bot/2, z0))
    ]
    v_top = [
        bm.verts.new((-w_top/2, y_center - d_top/2, z1)),
        bm.verts.new(( w_top/2, y_center - d_top/2, z1)),
        bm.verts.new(( w_top/2, y_center + d_top/2, z1)),
        bm.verts.new((-w_top/2, y_center + d_top/2, z1))
    ]
    
    bm.faces.new([v_bot[3], v_bot[2], v_bot[1], v_bot[0]])
    bm.faces.new([v_top[0], v_top[1], v_top[2], v_top[3]])
    bm.faces.new([v_bot[0], v_bot[1], v_top[1], v_top[0]])
    bm.faces.new([v_bot[1], v_bot[2], v_top[2], v_top[1]])
    bm.faces.new([v_bot[2], v_bot[3], v_top[3], v_top[2]])
    bm.faces.new([v_bot[3], v_bot[0], v_top[0], v_top[3]])
    
    vert_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.005]
    if vert_edges:
        try:
            bmesh.ops.bevel(bm, geom=vert_edges, offset=0.012, segments=4)
        except Exception:
            pass
        
    top_edges = [e for e in bm.edges if all(v.co.z > (z1 - 0.002) for v in e.verts)]
    if top_edges:
        try:
            bmesh.ops.bevel(bm, geom=top_edges, offset=0.0025, segments=3)
        except Exception:
            pass
        
    for f in bm.faces:
        f.smooth = True
        
    mesh = bpy.data.meshes.new("Base_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj_base = bpy.data.objects.new("Monitor_Base", mesh)
    bpy.context.collection.objects.link(obj_base)
    obj_base.data.materials.append(mat_dark)
    
    feet_positions = [
        (-w_bot*0.42, y_center - d_bot*0.40, z0/2),
        ( w_bot*0.42, y_center - d_bot*0.40, z0/2),
        (-w_bot*0.42, y_center + d_bot*0.40, z0/2),
        ( w_bot*0.42, y_center + d_bot*0.40, z0/2),
    ]
    for i, pos in enumerate(feet_positions):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.009, depth=z0, location=pos)
        foot = bpy.context.active_object
        foot.name = f"Rubber_Foot_{i+1}"
        foot.data.materials.append(mat_dark)
        foot.parent = obj_base
        
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.024, depth=0.004,
        location=(0, y_center + 0.04, z1 + 0.002)
    )
    collar = bpy.context.active_object
    collar.name = "Arm_Attachment_Collar"
    collar.data.materials.append(mat_silver)
    collar.parent = obj_base
    
    return obj_base

def build_pedestal_arm(mat_silver, mat_dark):
    """Construct the slim central pedestal arm with cable hole and hinge."""
    bm = bmesh.new()
    
    p1 = Vector((0, 0.050, 0.015))
    p2 = Vector((0, 0.068, 0.330))
    steps = 18
    w_bottom, d_bottom = 0.038, 0.028
    w_top, d_top = 0.032, 0.022
    
    rings = []
    num_ring = 16
    for i in range(steps + 1):
        t = i / steps
        pos = p1.lerp(p2, t)
        w = w_bottom + (w_top - w_bottom) * t
        d = d_bottom + (d_top - d_bottom) * t
        
        current_ring = []
        for r in range(num_ring):
            angle = 2 * math.pi * r / num_ring
            rx = math.cos(angle)
            ry = math.sin(angle)
            x = (abs(rx)**0.65) * math.copysign(1, rx) * (w / 2)
            y = (abs(ry)**0.65) * math.copysign(1, ry) * (d / 2)
            v = bm.verts.new((pos.x + x, pos.y + y, pos.z))
            current_ring.append(v)
        rings.append(current_ring)
        
    for i in range(steps):
        r1 = rings[i]
        r2 = rings[i+1]
        for r in range(num_ring):
            r_next = (r + 1) % num_ring
            bm.faces.new([r1[r], r1[r_next], r2[r_next], r2[r]])
            
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[-1])))
    
    for f in bm.faces:
        f.smooth = True
        
    mesh = bpy.data.meshes.new("Arm_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj_arm = bpy.data.objects.new("Monitor_Arm", mesh)
    bpy.context.collection.objects.link(obj_arm)
    obj_arm.data.materials.append(mat_silver)
    
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.011, depth=0.06,
        location=(0, 0.056, 0.115)
    )
    cutter = bpy.context.active_object
    cutter.name = "Arm_Hole_Cutter"
    cutter.rotation_euler = (math.radians(90), 0, 0)
    cutter.hide_viewport = True
    cutter.hide_render = True
    
    bool_mod = obj_arm.modifiers.new(name="CablePassThrough", type='BOOLEAN')
    bool_mod.operation = 'DIFFERENCE'
    bool_mod.object = cutter
    
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.012, minor_radius=0.002,
        location=(0, 0.056, 0.115)
    )
    clip = bpy.context.active_object
    clip.name = "Cable_Grommet"
    clip.rotation_euler = (math.radians(90), 0, 0)
    clip.data.materials.append(mat_dark)
    clip.parent = obj_arm
    
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.016, depth=0.048,
        location=(0, 0.068, 0.33)
    )
    hinge = bpy.context.active_object
    hinge.name = "Tilt_Hinge_Joint"
    hinge.rotation_euler = (0, math.radians(90), 0)
    hinge.data.materials.append(mat_silver)
    hinge.parent = obj_arm
    
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.050, 0.33))
    bracket = bpy.context.active_object
    bracket.name = "VESA_Mount_Neck"
    bracket.scale = (0.042, 0.024, 0.042)
    bracket.data.materials.append(mat_dark)
    bracket.parent = obj_arm
    
    return obj_arm

def build_monitor_head(mat_bezel, mat_screen, mat_dark, mat_silver, mat_led):
    """Construct the monitor head assembly: screen, tan/silver bezel, rear cover."""
    head_center = Vector((0, 0.020, 0.350))
    
    w_outer, h_outer = 0.540, 0.318
    w_inner, h_inner = 0.528, 0.296
    d_bezel = 0.016
    chin_h = 0.016
    
    z_min_out = head_center.z - h_outer/2
    z_max_out = head_center.z + h_outer/2
    x_min_out = -w_outer/2
    x_max_out = w_outer/2
    
    z_min_in = head_center.z - h_outer/2 + chin_h
    z_max_in = head_center.z + h_outer/2 - 0.006
    x_min_in = -w_inner/2
    x_max_in = w_inner/2
    
    y_front = head_center.y - d_bezel/2
    y_back = head_center.y + d_bezel/2
    
    bm_bezel = bmesh.new()
    
    v_out_f = [
        bm_bezel.verts.new((x_min_out, y_front, z_min_out)),
        bm_bezel.verts.new((x_max_out, y_front, z_min_out)),
        bm_bezel.verts.new((x_max_out, y_front, z_max_out)),
        bm_bezel.verts.new((x_min_out, y_front, z_max_out))
    ]
    v_in_f = [
        bm_bezel.verts.new((x_min_in, y_front + 0.002, z_min_in)),
        bm_bezel.verts.new((x_max_in, y_front + 0.002, z_min_in)),
        bm_bezel.verts.new((x_max_in, y_front + 0.002, z_max_out)),
        bm_bezel.verts.new((x_min_in, y_front + 0.002, z_max_out))
    ]
    v_out_b = [
        bm_bezel.verts.new((x_min_out, y_back, z_min_out)),
        bm_bezel.verts.new((x_max_out, y_back, z_min_out)),
        bm_bezel.verts.new((x_max_out, y_back, z_max_out)),
        bm_bezel.verts.new((x_min_out, y_back, z_max_out))
    ]
    v_in_b = [
        bm_bezel.verts.new((x_min_in, y_back, z_min_in)),
        bm_bezel.verts.new((x_max_in, y_back, z_min_in)),
        bm_bezel.verts.new((x_max_in, y_back, z_max_out)),
        bm_bezel.verts.new((x_min_in, y_back, z_max_out))
    ]
    
    bm_bezel.faces.new([v_out_f[0], v_out_f[1], v_in_f[1], v_in_f[0]])
    bm_bezel.faces.new([v_out_f[1], v_out_f[2], v_in_f[2], v_in_f[1]])
    bm_bezel.faces.new([v_out_f[2], v_out_f[3], v_in_f[3], v_in_f[2]])
    bm_bezel.faces.new([v_out_f[3], v_out_f[0], v_in_f[0], v_in_f[3]])
    
    bm_bezel.faces.new([v_out_f[0], v_out_b[0], v_out_b[1], v_out_f[1]])
    bm_bezel.faces.new([v_out_f[1], v_out_b[1], v_out_b[2], v_out_f[2]])
    bm_bezel.faces.new([v_out_f[2], v_out_b[2], v_out_b[3], v_out_f[3]])
    bm_bezel.faces.new([v_out_f[3], v_out_b[3], v_out_b[0], v_out_f[0]])
    
    bm_bezel.faces.new([v_in_f[0], v_in_f[1], v_in_b[1], v_in_b[0]])
    bm_bezel.faces.new([v_in_f[1], v_in_f[2], v_in_b[2], v_in_b[1]])
    bm_bezel.faces.new([v_in_f[2], v_in_f[3], v_in_b[3], v_in_b[2]])
    bm_bezel.faces.new([v_in_f[3], v_in_f[0], v_in_b[0], v_in_b[3]])

    outer_edges = [
        e for e in bm_bezel.edges 
        if any(v in v_out_f or v in v_out_b for v in e.verts)
    ]
    if outer_edges:
        try:
            bmesh.ops.bevel(bm_bezel, geom=outer_edges, offset=0.0015, segments=3)
        except Exception:
            pass
        
    for f in bm_bezel.faces:
        f.smooth = True

    bezel_mesh = bpy.data.meshes.new("Bezel_Mesh")
    bm_bezel.to_mesh(bezel_mesh)
    bm_bezel.free()
    
    obj_bezel = bpy.data.objects.new("Monitor_Bezel", bezel_mesh)
    bpy.context.collection.objects.link(obj_bezel)
    obj_bezel.data.materials.append(mat_bezel)
    
    bm_screen = bmesh.new()
    y_screen_front = y_front - 0.0005
    y_screen_back = y_front + 0.003
    
    vs = [
        bm_screen.verts.new((x_min_in, y_screen_front, z_min_in)),
        bm_screen.verts.new((x_max_in, y_screen_front, z_min_in)),
        bm_screen.verts.new((x_max_in, y_screen_front, z_max_in)),
        bm_screen.verts.new((x_min_in, y_screen_front, z_max_in)),
        bm_screen.verts.new((x_min_in, y_screen_back, z_min_in)),
        bm_screen.verts.new((x_max_in, y_screen_back, z_min_in)),
        bm_screen.verts.new((x_max_in, y_screen_back, z_max_in)),
        bm_screen.verts.new((x_min_in, y_screen_back, z_max_in)),
    ]
    
    bm_screen.faces.new([vs[3], vs[2], vs[1], vs[0]])
    bm_screen.faces.new([vs[4], vs[5], vs[6], vs[7]])
    bm_screen.faces.new([vs[0], vs[1], vs[5], vs[4]])
    bm_screen.faces.new([vs[1], vs[2], vs[6], vs[5]])
    bm_screen.faces.new([vs[2], vs[3], vs[7], vs[6]])
    bm_screen.faces.new([vs[3], vs[0], vs[4], vs[7]])
            
    screen_mesh = bpy.data.meshes.new("Screen_Mesh")
    bm_screen.to_mesh(screen_mesh)
    bm_screen.free()
    
    obj_screen = bpy.data.objects.new("Monitor_Screen", screen_mesh)
    bpy.context.collection.objects.link(obj_screen)
    obj_screen.data.materials.append(mat_screen)
    obj_screen.parent = obj_bezel

    bm_back = bmesh.new()
    w_housing, h_housing = 0.44, 0.26
    y_housing_max = y_back + 0.028
    
    v_b_out = [
        bm_back.verts.new((x_min_out, y_back, z_min_out)),
        bm_back.verts.new((x_max_out, y_back, z_min_out)),
        bm_back.verts.new((x_max_out, y_back, z_max_out)),
        bm_back.verts.new((x_min_out, y_back, z_max_out))
    ]
    v_b_center = [
        bm_back.verts.new((-w_housing/2, y_housing_max, head_center.z - h_housing/2)),
        bm_back.verts.new(( w_housing/2, y_housing_max, head_center.z - h_housing/2)),
        bm_back.verts.new(( w_housing/2, y_housing_max, head_center.z + h_housing/2)),
        bm_back.verts.new((-w_housing/2, y_housing_max, head_center.z + h_housing/2))
    ]
    
    bm_back.faces.new([v_b_out[0], v_b_out[1], v_b_center[1], v_b_center[0]])
    bm_back.faces.new([v_b_out[1], v_b_out[2], v_b_center[2], v_b_center[1]])
    bm_back.faces.new([v_b_out[2], v_b_out[3], v_b_center[3], v_b_center[2]])
    bm_back.faces.new([v_b_out[3], v_b_out[0], v_b_center[0], v_b_center[3]])
    bm_back.faces.new([v_b_center[0], v_b_center[1], v_b_center[2], v_b_center[3]])
    
    if bm_back.edges:
        try:
            bmesh.ops.bevel(bm_back, geom=bm_back.edges, offset=0.012, segments=4)
        except Exception:
            pass
        
    for f in bm_back.faces:
        f.smooth = True

    back_mesh = bpy.data.meshes.new("BackHousing_Mesh")
    bm_back.to_mesh(back_mesh)
    bm_back.free()
    
    obj_back = bpy.data.objects.new("Monitor_BackHousing", back_mesh)
    bpy.context.collection.objects.link(obj_back)
    obj_back.data.materials.append(mat_dark)
    obj_back.parent = obj_bezel

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, y_housing_max, head_center.z))
    vesa_plate = bpy.context.active_object
    vesa_plate.name = "VESA_Plate"
    vesa_plate.scale = (0.115, 0.004, 0.115)
    vesa_plate.data.materials.append(mat_dark)
    vesa_plate.parent = obj_back

    vesa_offsets = [(-0.05, -0.05), (0.05, -0.05), (0.05, 0.05), (-0.05, 0.05)]
    for i, (vx, vz) in enumerate(vesa_offsets):
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=6, radius=0.004, depth=0.005,
            location=(vx, y_housing_max + 0.002, head_center.z + vz)
        )
        bolt = bpy.context.active_object
        bolt.name = f"VESA_Bolt_{i+1}"
        bolt.rotation_euler = (math.radians(90), 0, 0)
        bolt.data.materials.append(mat_silver)
        bolt.parent = vesa_plate

    vent_y = y_housing_max - 0.004
    vent_z_start = head_center.z + 0.08
    for i in range(12):
        vz = vent_z_start + i * 0.0045
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, vent_y, vz))
        slat = bpy.context.active_object
        slat.name = f"Cooling_Vent_{i+1}"
        slat.scale = (0.18, 0.002, 0.0015)
        slat.rotation_euler = (math.radians(-15), 0, 0)
        slat.data.materials.append(mat_dark)
        slat.parent = obj_back

    port_bay_y = y_housing_max - 0.010
    port_bay_z = head_center.z - 0.098
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, port_bay_y, port_bay_z))
    port_bay = bpy.context.active_object
    port_bay.name = "IO_Port_Bay"
    port_bay.scale = (0.14, 0.015, 0.018)
    port_bay.data.materials.append(mat_dark)
    port_bay.parent = obj_back

    ports = [
        ("Port_HDMI_1", -0.045, (0.007, 0.003, 0.004), mat_silver),
        ("Port_HDMI_2", -0.025, (0.007, 0.003, 0.004), mat_silver),
        ("Port_DisplayPort", -0.005, (0.008, 0.003, 0.004), mat_silver),
        ("Port_USB_Hub", 0.020, (0.009, 0.004, 0.005), mat_silver),
        ("Port_AC_Power", 0.045, (0.012, 0.005, 0.008), mat_dark),
    ]
    for p_name, px, p_scale, p_mat in ports:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(px, port_bay_y + 0.005, port_bay_z))
        port_obj = bpy.context.active_object
        port_obj.name = p_name
        port_obj.scale = p_scale
        port_obj.data.materials.append(p_mat)
        port_obj.parent = port_bay

    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.006, depth=0.008,
        location=(0.18, y_housing_max - 0.004, head_center.z - 0.088)
    )
    joystick = bpy.context.active_object
    joystick.name = "OSD_Joystick"
    joystick.rotation_euler = (math.radians(90), 0, 0)
    joystick.data.materials.append(mat_dark)
    joystick.parent = obj_back

    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(0, y_front - 0.0005, z_min_out + chin_h/2)
    )
    logo_badge = bpy.context.active_object
    logo_badge.name = "Brand_Logo_Badge"
    logo_badge.scale = (0.022, 0.001, 0.004)
    logo_badge.data.materials.append(mat_silver)
    logo_badge.parent = obj_bezel

    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.0015, depth=0.002,
        location=(x_max_out - 0.025, y_front - 0.0005, z_min_out + chin_h/2)
    )
    led_dot = bpy.context.active_object
    led_dot.name = "Status_LED"
    led_dot.rotation_euler = (math.radians(90), 0, 0)
    led_dot.data.materials.append(mat_led)
    led_dot.parent = obj_bezel

    return obj_bezel

def generate_flat_panel_monitor():
    """Build complete procedural 3D model of the computer monitor."""
    clear_scene()
    
    mat_screen = create_screen_material()
    mat_bezel = create_bezel_material()
    mat_dark = create_dark_material()
    mat_silver = create_silver_material()
    mat_led = create_led_material()
    
    base_obj = build_base_stand(mat_dark, mat_silver)
    arm_obj = build_pedestal_arm(mat_silver, mat_dark)
    head_obj = build_monitor_head(mat_bezel, mat_screen, mat_dark, mat_silver, mat_led)
    
    root_obj = bpy.data.objects.new("Computer_Monitor", None)
    bpy.context.collection.objects.link(root_obj)
    
    base_obj.parent = root_obj
    arm_obj.parent = root_obj
    head_obj.parent = root_obj
    
    root_obj.rotation_euler = (math.radians(2), math.radians(0), math.radians(-25))

generate_flat_panel_monitor()