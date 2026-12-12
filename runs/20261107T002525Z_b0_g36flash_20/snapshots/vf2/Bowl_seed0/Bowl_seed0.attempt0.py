import bpy
import bmesh
import math

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def set_bsdf_value(bsdf, names, value):
    for name in names:
        if name in bsdf.inputs:
            bsdf.inputs[name].default_value = value
            break

def get_bsdf_socket(bsdf, names):
    for name in names:
        if name in bsdf.inputs:
            return bsdf.inputs[name]
    return None

def create_dark_outer_material():
    mat = bpy.data.materials.new(name="Dark_Ceramic_Outer")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    output = nodes.new(type='ShaderNodeOutputMaterial')
    output.location = (400, 0)
    
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.location = (0, 0)
    
    set_bsdf_value(bsdf, ['Base Color'], (0.02, 0.02, 0.023, 1.0))
    set_bsdf_value(bsdf, ['Roughness'], 0.4)
    set_bsdf_value(bsdf, ['Specular IOR Level', 'Specular'], 0.45)
    
    # Subtle clay micro-texture
    noise = nodes.new(type='ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 90.0
    noise.inputs['Detail'].default_value = 3.0
    noise.location = (-400, -100)
    
    bump = nodes.new(type='ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.02
    bump.inputs['Distance'].default_value = 0.05
    bump.location = (-200, -100)
    
    links.new(noise.outputs['Factor'], bump.inputs['Height'])
    
    norm_socket = get_bsdf_socket(bsdf, ['Normal'])
    if norm_socket:
        links.new(bump.outputs['Normal'], norm_socket)
        
    surf_socket = get_bsdf_socket(output, ['Surface'])
    if surf_socket:
        links.new(bsdf.outputs['BSDF'], surf_socket)
        
    return mat

def create_blue_gray_inner_material():
    mat = bpy.data.materials.new(name="BlueGray_Ceramic_Inner")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    output = nodes.new(type='ShaderNodeOutputMaterial')
    output.location = (400, 0)
    
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.location = (0, 0)
    
    set_bsdf_value(bsdf, ['Roughness'], 0.16)
    set_bsdf_value(bsdf, ['Specular IOR Level', 'Specular'], 0.65)
    
    # Organic glaze color variation
    noise = nodes.new(type='ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 12.0
    noise.inputs['Detail'].default_value = 4.0
    noise.location = (-500, 100)
    
    ramp = nodes.new(type='ShaderNodeValToRGB')
    ramp.location = (-250, 100)
    ramp.color_ramp.elements[0].position = 0.1
    ramp.color_ramp.elements[0].color = (0.025, 0.06, 0.09, 1.0)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (0.055, 0.115, 0.155, 1.0)
    
    links.new(noise.outputs['Factor'], ramp.inputs['Fac'])
    
    base_color_socket = get_bsdf_socket(bsdf, ['Base Color'])
    if base_color_socket:
        links.new(ramp.outputs['Color'], base_color_socket)
        
    # Subtle glaze ripple bump
    bump = nodes.new(type='ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.012
    bump.inputs['Distance'].default_value = 0.08
    bump.location = (-250, -100)
    
    links.new(noise.outputs['Factor'], bump.inputs['Height'])
    
    norm_socket = get_bsdf_socket(bsdf, ['Normal'])
    if norm_socket:
        links.new(bump.outputs['Normal'], norm_socket)
        
    surf_socket = get_bsdf_socket(output, ['Surface'])
    if surf_socket:
        links.new(bsdf.outputs['BSDF'], surf_socket)
        
    return mat

def sample_bezier(p0, p1, p2, p3, steps):
    points = []
    for i in range(steps + 1):
        t = i / steps
        u = 1.0 - t
        tt = t * t
        uu = u * u
        uuu = uu * u
        ttt = tt * t
        
        r = uuu * p0[0] + 3 * uu * t * p1[0] + 3 * u * tt * p2[0] + ttt * p3[0]
        z = uuu * p0[1] + 3 * uu * t * p1[1] + 3 * u * tt * p2[1] + ttt * p3[1]
        points.append((r, z))
    return points

def generate_bowl_profile():
    profile = []
    
    # 1. Interior curve (Deep Blue-Gray -> Material Index 1)
    pts_inner = sample_bezier((0.0, 0.10), (0.35, 0.10), (0.85, 0.32), (1.16, 0.88), 24)
    for r, z in pts_inner:
        profile.append((r, z, 1))
        
    # 2. Rounded Rim transition
    pts_rim = sample_bezier((1.16, 0.88), (1.18, 0.95), (1.22, 0.96), (1.24, 0.91), 8)[1:]
    for idx, (r, z) in enumerate(pts_rim):
        m = 1 if idx < 3 else 0
        profile.append((r, z, m))
        
    # 3. Outer curved wall (Dark Outer -> Material Index 0)
    pts_outer = sample_bezier((1.24, 0.91), (1.02, 0.38), (0.56, 0.08), (0.45, 0.02), 24)[1:]
    for r, z in pts_outer:
        profile.append((r, z, 0))
        
    # 4. Small circular flat base and foot ring transition
    pts_foot = sample_bezier((0.45, 0.02), (0.44, 0.003), (0.43, 0.00), (0.40, 0.00), 6)[1:]
    for r, z in pts_foot:
        profile.append((r, z, 0))
        
    # 5. Base bottom (slightly recessed center)
    pts_base = sample_bezier((0.40, 0.00), (0.35, 0.00), (0.28, 0.012), (0.0, 0.01), 10)[1:]
    for r, z in pts_base:
        profile.append((r, z, 0))
        
    return profile

def build_bowl_object(profile, n_sides=64):
    mesh = bpy.data.meshes.new("ServingBowlMesh")
    bm = bmesh.new()
    
    vert_rings = []
    
    for r, z, mat in profile:
        ring = []
        if abs(r) < 1e-6:
            v = bm.verts.new((0.0, 0.0, z))
            ring.append(v)
        else:
            for s in range(n_sides):
                angle = 2.0 * math.pi * s / n_sides
                x = r * math.cos(angle)
                y = r * math.sin(angle)
                v = bm.verts.new((x, y, z))
                ring.append(v)
        vert_rings.append(ring)
        
    bm.verts.ensure_lookup_table()
    
    for i in range(len(profile) - 1):
        mat_idx = profile[i][2]
        ring1 = vert_rings[i]
        ring2 = vert_rings[i + 1]
        
        is_r1_zero = (len(ring1) == 1)
        is_r2_zero = (len(ring2) == 1)
        
        if is_r1_zero and not is_r2_zero:
            v_center = ring1[0]
            for s in range(n_sides):
                s_next = (s + 1) % n_sides
                f = bm.faces.new([v_center, ring2[s], ring2[s_next]])
                f.material_index = mat_idx
                
        elif not is_r1_zero and not is_r2_zero:
            for s in range(n_sides):
                s_next = (s + 1) % n_sides
                f = bm.faces.new([ring1[s], ring1[s_next], ring2[s_next], ring2[s]])
                f.material_index = mat_idx
                
        elif not is_r1_zero and is_r2_zero:
            v_center = ring2[0]
            for s in range(n_sides):
                s_next = (s + 1) % n_sides
                f = bm.faces.new([ring1[s], ring1[s_next], v_center])
                f.material_index = mat_idx

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Serving_Bowl", mesh)
    return obj

def main():
    clear_scene()
    
    profile = generate_bowl_profile()
    bowl_obj = build_bowl_object(profile, n_sides=64)
    
    # Link to active scene
    scene = bpy.context.scene
    scene.collection.objects.link(bowl_obj)
    
    # Enable smooth shading across all faces
    mesh = bowl_obj.data
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    # Add Subdivision Surface modifier
    subsurf = bowl_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.render_levels = 2
    subsurf.levels = 2
    
    # Create and assign materials
    dark_mat = create_dark_outer_material()
    blue_mat = create_blue_gray_inner_material()
    
    bowl_obj.data.materials.append(dark_mat)  # Slot 0
    bowl_obj.data.materials.append(blue_mat)  # Slot 1
    
    # Make active and selected at origin
    bpy.context.view_layer.objects.active = bowl_obj
    bowl_obj.select_set(True)

main()