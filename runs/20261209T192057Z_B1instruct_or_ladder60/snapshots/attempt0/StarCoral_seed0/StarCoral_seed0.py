import bpy
import bmesh
import mathutils
from mathutils import Vector, Matrix, Quaternion
import math
import random

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def create_star_polyp_template():
    bm = bmesh.new()
    N = 24  # 12 primary star septa + 12 secondary septa
    
    # Center pit bottom
    v_center = bm.verts.new((0.0, 0.0, -0.016))
    
    # Ring 1: Pit floor rim
    r1_verts = []
    for i in range(N):
        a = 2.0 * math.pi * i / N
        r1_verts.append(bm.verts.new((0.011 * math.cos(a), 0.011 * math.sin(a), -0.010)))
        
    # Ring 2: Inner septa bases
    r2_verts = []
    for i in range(N):
        a = 2.0 * math.pi * i / N
        is_primary = (i % 2 == 0)
        r = 0.022 if is_primary else 0.018
        z = 0.003 if is_primary else -0.003
        r2_verts.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))
        
    # Ring 3: Radiating Chrysanthemum Starburst Crests
    r3_verts = []
    for i in range(N):
        a = 2.0 * math.pi * i / N
        is_primary = (i % 2 == 0)
        r = 0.048 if is_primary else 0.034
        z = 0.026 if is_primary else 0.012
        r3_verts.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))

    # Ring 4: Outer tentacle tips
    r4_verts = []
    for i in range(N):
        a = 2.0 * math.pi * i / N
        is_primary = (i % 2 == 0)
        r = 0.068 if is_primary else 0.052
        z = 0.008 if is_primary else 0.002
        r4_verts.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))

    # Ring 5: Outer corallite base flange
    r5_verts = []
    for i in range(N):
        a = 2.0 * math.pi * i / N
        r5_verts.append(bm.verts.new((0.082 * math.cos(a), 0.082 * math.sin(a), -0.004)))

    # Construct quad / triangle faces between rings
    for i in range(N):
        i_next = (i + 1) % N
        bm.faces.new([v_center, r1_verts[i], r1_verts[i_next]])
        bm.faces.new([r1_verts[i], r1_verts[i_next], r2_verts[i_next], r2_verts[i]])
        bm.faces.new([r2_verts[i], r2_verts[i_next], r3_verts[i_next], r3_verts[i]])
        bm.faces.new([r3_verts[i], r3_verts[i_next], r4_verts[i_next], r4_verts[i]])
        bm.faces.new([r4_verts[i], r4_verts[i_next], r5_verts[i_next], r5_verts[i]])

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    
    mesh = bpy.data.meshes.new("PolypTemplateMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_dome_base_mesh(radius_x=1.15, radius_y=1.15, radius_z=0.88, subdivisions=4):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide(bm, verts=bm.verts, edges=bm.edges, faces=bm.faces, cuts=subdivisions)
    
    for v in bm.verts:
        length = v.co.length
        norm_co = v.co.normalized() if length > 0 else v.co.copy()
            
        x = norm_co.x * radius_x
        y = norm_co.y * radius_y
        z = norm_co.z * radius_z
        
        # Organic undulations
        disp = 1.0 + 0.035 * math.sin(x * 3.2) * math.cos(y * 3.2)
        x *= disp
        y *= disp
        z *= disp
        
        # Flat bottom base resting at Z = 0
        if z < 0.02:
            z = 0.0
            
        v.co = Vector((x, y, z))
        
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    
    mesh = bpy.data.meshes.new("DomeBaseMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def generate_fibonacci_dome_points(target_count=520, radius_x=1.15, radius_y=1.15, radius_z=0.88):
    random.seed(42)
    points, normals, scales, rotations = [], [], [], []
    
    total_n = int(target_count * 1.8)
    phi = math.pi * (3.0 - math.sqrt(5.0))
    
    for i in range(total_n):
        y = 1.0 - (i / float(total_n - 1)) * 2.0
        if y < 0.02:  # Keep on upper dome
            continue
            
        radius_at_y = math.sqrt(max(0.0, 1.0 - y * y))
        theta = phi * i
        
        ux = math.cos(theta) * radius_at_y
        uz = math.sin(theta) * radius_at_y
        uy = y
        
        disp = 1.0 + 0.035 * math.sin(ux * 3.2 * radius_x) * math.cos(uz * 3.2 * radius_y)
        
        px = ux * radius_x * disp
        py = uz * radius_y * disp
        pz = max(0.0, uy * radius_z * disp)
        
        nx = ux / (radius_x ** 2)
        ny = uz / (radius_y ** 2)
        nz = uy / (radius_z ** 2)
        norm = Vector((nx, ny, nz)).normalized()
        
        scale = random.uniform(0.88, 1.12)
        if pz < 0.2:
            scale *= max(0.65, pz / 0.2)
            
        rot = random.uniform(0.0, 2.0 * math.pi)
        
        points.append(Vector((px, py, pz)))
        normals.append(norm)
        scales.append(scale)
        rotations.append(rot)
        
    return points, normals, scales, rotations

def create_coral_material():
    mat = bpy.data.materials.new(name="StarCoralMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_out.location = (800, 0)
    
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.location = (400, 0)
    
    node_ao = nodes.new(type='ShaderNodeAmbientOcclusion')
    node_ao.location = (-600, 100)
    node_ao.inputs['Distance'].default_value = 0.08
    
    ramp_ao = nodes.new(type='ShaderNodeValToRGB')
    ramp_ao.location = (-300, 100)
    ramp_ao.color_ramp.elements[0].position = 0.15
    ramp_ao.color_ramp.elements[0].color = (0.32, 0.24, 0.16, 1.0)  # Darker base in crevices
    ramp_ao.color_ramp.elements[1].position = 0.75
    ramp_ao.color_ramp.elements[1].color = (0.88, 0.78, 0.66, 1.0)  # Warm sandy beige
    
    links.new(node_ao.outputs['Color'], ramp_ao.inputs['Factor'])
    
    node_noise = nodes.new(type='ShaderNodeTexNoise')
    node_noise.location = (-600, -200)
    node_noise.inputs['Scale'].default_value = 14.0
    node_noise.inputs['Detail'].default_value = 3.0
    
    ramp_noise = nodes.new(type='ShaderNodeValToRGB')
    ramp_noise.location = (-300, -200)
    ramp_noise.color_ramp.elements[0].position = 0.3
    ramp_noise.color_ramp.elements[0].color = (0.86, 0.76, 0.64, 1.0)  # Sandy tan
    ramp_noise.color_ramp.elements[1].position = 0.7
    ramp_noise.color_ramp.elements[1].color = (0.96, 0.93, 0.88, 1.0)  # Pale cream white tips
    
    mix_color = nodes.new(type='ShaderNodeMix')
    mix_color.data_type = 'RGBA'
    mix_color.blend_type = 'MIX'
    mix_color.location = (100, 0)
    
    # Connect Factor, A, B safely across API versions
    factor_sock = mix_color.inputs.get('Factor') or mix_color.inputs[0]
    factor_sock.default_value = 0.35
    
    a_sock = mix_color.inputs.get('A') or mix_color.inputs[6]
    b_sock = mix_color.inputs.get('B') or mix_color.inputs[7]
    res_sock = mix_color.outputs.get('Result') or mix_color.outputs[2]
    
    links.new(ramp_ao.outputs['Color'], a_sock)
    links.new(ramp_noise.outputs['Color'], b_sock)
    links.new(res_sock, bsdf.inputs['Base Color'])
    
    bsdf.inputs['Roughness'].default_value = 0.62
    
    # Handle Blender 5.0 / 4.x Subsurface parameter naming
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.18
        if 'Subsurface Radius' in bsdf.inputs:
            bsdf.inputs['Subsurface Radius'].default_value = (0.08, 0.05, 0.03)
    elif 'Subsurface' in bsdf.inputs:
        bsdf.inputs['Subsurface'].default_value = 0.18
        
    links.new(bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    return mat

def build_star_coral():
    clear_scene()
    
    # Generate geometry components
    polyp_mesh = create_star_polyp_template()
    dome_mesh = create_dome_base_mesh()
    points, normals, scales, rotations = generate_fibonacci_dome_points()
    
    # Combine into unified high-detail BMesh
    final_bm = bmesh.new()
    final_bm.from_mesh(dome_mesh)
    
    up = Vector((0.0, 0.0, 1.0))
    
    for pos, norm, scale, rot in zip(points, normals, scales, rotations):
        v_start = len(final_bm.verts)
        final_bm.from_mesh(polyp_mesh)
        final_bm.verts.ensure_lookup_table()
        
        quat = up.rotation_difference(norm)
        rot_z = Quaternion(norm, rot)
        final_rot = rot_z @ quat
        
        # Embed slightly into dome base surface
        surface_pos = pos - norm * 0.003
        
        mat_loc = Matrix.Translation(surface_pos)
        mat_rot = final_rot.to_matrix().to_4x4()
        mat_scale = Matrix.Diagonal((scale, scale, scale, 1.0))
        mat = mat_loc @ mat_rot @ mat_scale
        
        for v in final_bm.verts[v_start:]:
            v.co = mat @ v.co
            
    final_mesh = bpy.data.meshes.new("StarCoralMesh")
    final_bm.to_mesh(final_mesh)
    final_bm.free()
    
    # Smooth shading
    for poly in final_mesh.polygons:
        poly.use_smooth = True
        
    coral_obj = bpy.data.objects.new("StarCoral", final_mesh)
    bpy.context.collection.objects.link(coral_obj)
    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)
    
    # Material
    mat = create_coral_material()
    coral_obj.data.materials.append(mat)
    
    # Clean up intermediate template data
    bpy.data.meshes.remove(polyp_mesh)
    bpy.data.meshes.remove(dome_mesh)

build_star_coral()