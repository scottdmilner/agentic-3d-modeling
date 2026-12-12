import bpy
import bmesh
import math

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)

def generate_profile_points():
    # Right half cross section profile (X >= 0)
    # Total Width = 0.38m (X: -0.19 to +0.19), Depth = 0.022m (Y: -0.011 to +0.011)
    right = []
    
    # Center front face
    right.append((0.0, 0.011))
    right.append((0.140, 0.011))
    
    # Vertical edge detailing: Pronounced inner quirk / groove
    right.append((0.144, 0.007))
    right.append((0.148, 0.007))
    
    # Raised architectural bead molding
    bead_cx = 0.154
    bead_cy = 0.008
    bead_r = 0.0045
    steps = 8
    for i in range(steps + 1):
        ang = math.pi - (i / float(steps)) * math.pi
        px = bead_cx + bead_r * math.cos(ang)
        py = bead_cy + bead_r * math.sin(ang)
        right.append((px, py))
        
    # Outer quirk / groove
    right.append((0.160, 0.007))
    right.append((0.164, 0.007))
    
    # Outer stile face
    right.append((0.168, 0.011))
    right.append((0.183, 0.011))
    
    # Beveled outer front corner
    right.append((0.188, 0.007))
    right.append((0.190, 0.003))
    
    # Outer side edge
    right.append((0.190, -0.008))
    
    # Back corner bevel and flat back
    right.append((0.187, -0.011))
    right.append((0.0, -0.011))
    
    # Full closed loop (counter-clockwise)
    full_profile = list(right)
    for x, y in reversed(right[1:-1]):
        full_profile.append((-x, y))
        
    return full_profile

def build_wood_material():
    mat = bpy.data.materials.new(name="LightWoodGrain")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    out_node = nodes.new(type='ShaderNodeOutputMaterial')
    out_node.location = (400, 0)
    
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.location = (100, 0)
    links.new(bsdf.outputs['BSDF'], out_node.inputs['Surface'])
    
    tex_coord = nodes.new(type='ShaderNodeTexCoord')
    tex_coord.location = (-800, 0)
    
    mapping = nodes.new(type='ShaderNodeMapping')
    mapping.location = (-600, 0)
    mapping.inputs['Scale'].default_value = (10.0, 10.0, 0.8)
    links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])
    
    wave = nodes.new(type='ShaderNodeTexWave')
    wave.location = (-380, 100)
    wave.wave_type = 'BANDS'
    wave.bands_direction = 'Z'
    wave.inputs['Scale'].default_value = 2.2
    wave.inputs['Distortion'].default_value = 1.8
    wave.inputs['Detail'].default_value = 3.0
    wave.inputs['Detail Scale'].default_value = 1.0
    links.new(mapping.outputs['Vector'], wave.inputs['Vector'])
    
    ramp = nodes.new(type='ShaderNodeValToRGB')
    ramp.location = (-120, 100)
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.86, 0.75, 0.62, 1.0) # Light birch/oak
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (0.68, 0.54, 0.39, 1.0) # Soft grain line
    links.new(wave.outputs['Color'], ramp.inputs['Fac'])
    
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.38
    
    bump = nodes.new(type='ShaderNodeBump')
    bump.location = (-120, -120)
    bump.inputs['Strength'].default_value = 0.03
    links.new(wave.outputs['Factor'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    
    return mat

def create_door_mesh():
    clear_scene()
    
    profile = generate_profile_points()
    num_pts = len(profile)
    height = 1.35
    half_h = height / 2.0
    
    bm = bmesh.new()
    
    # 2 profile layers: bottom and top
    z_levels = [-half_h, half_h]
    rings = []
    
    for z in z_levels:
        layer = [bm.verts.new((x, y, z)) for x, y in profile]
        rings.append(layer)
        
    bm.verts.ensure_lookup_table()
    
    # Side quads
    r1, r2 = rings[0], rings[1]
    for i in range(num_pts):
        ni = (i + 1) % num_pts
        bm.faces.new([r1[i], r1[ni], r2[ni], r2[i]])
        
    # Caps
    bm.faces.new(list(reversed(r1)))
    bm.faces.new(list(r2))
    
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("CabinetDoorMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    door_obj = bpy.data.objects.new("Cabinet_Door_Panel", mesh)
    bpy.context.collection.objects.link(door_obj)
    bpy.context.view_layer.objects.active = door_obj
    door_obj.select_set(True)
    
    # Mark sharp edges based on angle to keep details crisp
    for edge in door_obj.data.edges:
        edge.use_edge_sharp = True
        
    # Bevel Modifier for natural edge highlights
    bevel = door_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0008
    bevel.segments = 2
    bevel.limit_method = 'ANGLE'
    bevel.angle_limit = math.radians(40.0)
    
    # Apply Light Wood Material
    wood_mat = build_wood_material()
    door_obj.data.materials.append(wood_mat)

create_door_mesh()