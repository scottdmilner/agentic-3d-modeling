import bpy
import bmesh
import math
from mathutils import Vector

def reset_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for block in [bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.images, bpy.data.curves]:
        for item in list(block):
            block.remove(item)

def get_inp(node, key):
    if isinstance(key, int):
        return node.inputs[key]
    if key in node.inputs:
        return node.inputs[key]
    for inp in node.inputs:
        if key.lower() in inp.name.lower():
            return inp
    return node.inputs[0]

def get_out(node, key):
    if isinstance(key, int):
        return node.outputs[key]
    if key in node.outputs:
        return node.outputs[key]
    for out in node.outputs:
        if key.lower() in out.name.lower():
            return out
    return node.outputs[0]

def set_bsdf_prop(bsdf, names, value):
    for name in names:
        if name in bsdf.inputs:
            bsdf.inputs[name].default_value = value
            return
        for inp in bsdf.inputs:
            if name.lower() in inp.name.lower():
                inp.default_value = value
                return

def create_coconut_body():
    bm = bmesh.new()
    
    u_segs = 64
    v_segs = 48
    
    # Standard UV sphere topology
    v_top = bm.verts.new((0.0, 0.0, 1.0))
    grid = []
    
    for i in range(1, v_segs):
        phi = math.pi * i / v_segs
        z = math.cos(phi)
        r_ring = math.sin(phi)
        ring = []
        for j in range(u_segs):
            theta = 2.0 * math.pi * j / u_segs
            x = r_ring * math.cos(theta)
            y = r_ring * math.sin(theta)
            ring.append(bm.verts.new((x, y, z)))
        grid.append(ring)
        
    v_bot = bm.verts.new((0.0, 0.0, -1.0))
    
    # Top pole faces
    for j in range(u_segs):
        j_next = (j + 1) % u_segs
        bm.faces.new((v_top, grid[0][j], grid[0][j_next]))
        
    # Quad body rings
    for i in range(len(grid) - 1):
        for j in range(u_segs):
            j_next = (j + 1) % u_segs
            bm.faces.new((grid[i][j], grid[i+1][j], grid[i+1][j_next], grid[i][j_next]))
            
    # Bottom pole faces
    for j in range(u_segs):
        j_next = (j + 1) % u_segs
        bm.faces.new((v_bot, grid[-1][j_next], grid[-1][j]))

    # Parametric deformation for young drinking coconut shape
    height = 0.235   # ~23.5 cm tall
    r_max = 0.098    # ~9.8 cm max radius
    
    for v in bm.verts:
        x, y, z = v.co
        t = (z + 1.0) / 2.0  # Normalized height 0..1
        
        # Characteristic profile curve (wider lower-mid, tapered crown)
        profile = (math.sin(t ** 0.85 * math.pi) ** 0.52) * (1.06 - 0.16 * z + 0.03 * (z ** 2))
        
        # Subtle 3-lobed (tricarpellary) cross-section
        theta = math.atan2(y, x) if (x != 0 or y != 0) else 0.0
        tri_mod = 1.0 + 0.025 * math.cos(3.0 * theta)
        
        r_curr = r_max * profile * tri_mod
        
        vx = math.cos(theta) * r_curr if (x != 0 or y != 0) else 0.0
        vy = math.sin(theta) * r_curr if (x != 0 or y != 0) else 0.0
        vz = z * (height / 2.0)
        
        # Slightly flattened bottom base
        if vz < -height * 0.40:
            dz = vz - (-height * 0.40)
            vz = -height * 0.40 + dz * 0.50
            
        # Gently tapered crown top
        if vz > height * 0.40:
            dz = vz - (height * 0.40)
            vz = height * 0.40 + dz * 0.45
            
        v.co = Vector((vx, vy, vz))

    mesh = bpy.data.meshes.new("Coconut_Body_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Coconut_Body", mesh)
    bpy.context.collection.objects.link(obj)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    return obj

def create_crown_and_stem():
    bm = bmesh.new()
    z_top = 0.106
    
    # 1. Raised Annular Crown Ring around central scar
    ring_segs = 36
    r_outer = 0.026
    r_inner = 0.014
    
    outer_verts = []
    mid_verts = []
    inner_verts = []
    
    for i in range(ring_segs):
        angle = i * (2.0 * math.pi / ring_segs)
        ca, sa = math.cos(angle), math.sin(angle)
        
        vo = bm.verts.new((ca * r_outer, sa * r_outer, z_top - 0.002))
        vm = bm.verts.new((ca * (r_outer + r_inner) * 0.5, sa * (r_outer + r_inner) * 0.5, z_top + 0.0038))
        vi = bm.verts.new((ca * r_inner, sa * r_inner, z_top + 0.0005))
        
        outer_verts.append(vo)
        mid_verts.append(vm)
        inner_verts.append(vi)
        
    for i in range(ring_segs):
        i_next = (i + 1) % ring_segs
        bm.faces.new((outer_verts[i], outer_verts[i_next], mid_verts[i_next], mid_verts[i]))
        bm.faces.new((mid_verts[i], mid_verts[i_next], inner_verts[i_next], inner_verts[i]))

    # 2. Three Sepals / Flower Scar Lobes radiating outward
    for k in range(3):
        angle = k * (2.0 * math.pi / 3.0) + (math.pi / 6.0)
        ca, sa = math.cos(angle), math.sin(angle)
        perp_a = angle + math.pi / 2.0
        cpa, spa = math.cos(perp_a), math.sin(perp_a)
        
        sepal_len = 0.022
        sepal_w = 0.012
        rows = 5
        cols = 3
        
        grid = []
        for r in range(rows):
            u = r / (rows - 1)
            dist = 0.007 + u * sepal_len
            w_fac = math.sin(u * math.pi) * (1.0 - 0.35 * u)
            w = sepal_w * 0.5 * w_fac
            h = z_top + 0.002 + 0.0025 * math.sin(u * math.pi)
            
            row = []
            for c in range(cols):
                v_fac = (c / (cols - 1)) - 0.5
                px = ca * dist + cpa * (v_fac * 2.0 * w)
                py = sa * dist + spa * (v_fac * 2.0 * w)
                pz = h
                row.append(bm.verts.new((px, py, pz)))
            grid.append(row)
            
        for r in range(rows - 1):
            for c in range(cols - 1):
                bm.faces.new((grid[r][c], grid[r+1][c], grid[r+1][c+1], grid[r][c+1]))

    # 3. Short Pale Green Stem
    stem_segs = 16
    stem_rings = 10
    stem_h = 0.038
    stem_r = 0.0075
    
    stem_grid = []
    for r in range(stem_rings):
        t = r / (stem_rings - 1)
        sz = z_top + 0.001 + t * stem_h
        
        sx_off = 0.0035 * math.sin(t * math.pi * 0.75)
        sy_off = 0.0020 * (1.0 - math.cos(t * math.pi * 0.5))
        r_curr = stem_r * (1.0 - 0.15 * t + 0.32 * (t ** 3))
        
        ring = []
        for s in range(stem_segs):
            sa_angle = s * (2.0 * math.pi / stem_segs)
            px = sx_off + math.cos(sa_angle) * r_curr
            py = sy_off + math.sin(sa_angle) * r_curr
            pz = sz
            ring.append(bm.verts.new((px, py, pz)))
        stem_grid.append(ring)
        
    for r in range(stem_rings - 1):
        for s in range(stem_segs):
            s_next = (s + 1) % stem_segs
            bm.faces.new((stem_grid[r][s], stem_grid[r][s_next], stem_grid[r+1][s_next], stem_grid[r+1][s]))
            
    # Flat cut top on stem end
    bm.faces.new(stem_grid[-1])

    mesh = bpy.data.meshes.new("Crown_Stem_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Crown_and_Stem", mesh)
    bpy.context.collection.objects.link(obj)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    return obj

def build_husk_material():
    mat = bpy.data.materials.new(name="Young_Coconut_Husk")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    
    tex_coord = nodes.new('ShaderNodeTexCoord')
    sep_xyz = nodes.new('ShaderNodeSeparateXYZ')
    
    # Map height range -0.115 to +0.105 into 0.0 to 1.0 using Math nodes
    add_node = nodes.new('ShaderNodeMath')
    add_node.operation = 'ADD'
    add_node.inputs[1].default_value = 0.115
    
    mul_node = nodes.new('ShaderNodeMath')
    mul_node.operation = 'MULTIPLY'
    mul_node.inputs[1].default_value = 4.545  # 1.0 / (0.105 - (-0.115))

    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.interpolation = 'LINEAR'
    
    # Bottom: Pale yellowish white-green transition
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.58, 0.78, 0.28, 1.0)
    
    # Mid: Vibrant fresh bright green
    e1 = ramp.color_ramp.elements.new(0.35)
    e1.color = (0.22, 0.62, 0.12, 1.0)
    
    # Top: Rich darker green crown
    ramp.color_ramp.elements[1].position = 0.90
    ramp.color_ramp.elements[1].color = (0.07, 0.35, 0.04, 1.0)

    # Micro bump texture for realistic glossy husk skin
    noise = nodes.new('ShaderNodeTexNoise')
    get_inp(noise, 'Scale').default_value = 45.0
    get_inp(noise, 'Detail').default_value = 2.5
    
    bump = nodes.new('ShaderNodeBump')
    get_inp(bump, 'Strength').default_value = 0.015
    get_inp(bump, 'Distance').default_value = 0.003

    # Link vertical color gradient
    links.new(get_out(tex_coord, 'Object'), get_inp(sep_xyz, 'Vector'))
    links.new(get_out(sep_xyz, 'Z'), get_inp(add_node, 0))
    links.new(get_out(add_node, 0), get_inp(mul_node, 0))
    links.new(get_out(mul_node, 0), get_inp(ramp, 'Factor'))
    links.new(get_out(ramp, 'Color'), get_inp(bsdf, 'Base Color'))
    
    # Link noise bump
    links.new(get_out(tex_coord, 'Object'), get_inp(noise, 'Vector'))
    links.new(get_out(noise, 'Factor'), get_inp(bump, 'Height'))
    links.new(get_out(bump, 'Normal'), get_inp(bsdf, 'Normal'))

    # Surface glossy properties for fresh drinking coconut
    set_bsdf_prop(bsdf, ["Roughness"], 0.20)
    set_bsdf_prop(bsdf, ["Coat Weight", "Coat"], 0.40)
    set_bsdf_prop(bsdf, ["Coat Roughness"], 0.08)
    set_bsdf_prop(bsdf, ["Subsurface Weight", "Subsurface"], 0.06)
    set_bsdf_prop(bsdf, ["Subsurface Color"], (0.25, 0.60, 0.15, 1.0))

    links.new(get_out(bsdf, 'BSDF'), get_inp(output, 'Surface'))
    return mat

def build_stem_crown_material():
    mat = bpy.data.materials.new(name="Stem_Crown_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')

    tex_coord = nodes.new('ShaderNodeTexCoord')
    sep_xyz = nodes.new('ShaderNodeSeparateXYZ')

    add_node = nodes.new('ShaderNodeMath')
    add_node.operation = 'ADD'
    add_node.inputs[1].default_value = -0.104
    
    mul_node = nodes.new('ShaderNodeMath')
    mul_node.operation = 'MULTIPLY'
    mul_node.inputs[1].default_value = 24.39  # 1.0 / (0.145 - 0.104)

    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.interpolation = 'LINEAR'
    
    # Crown ring & sepals: Muted olive green
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.28, 0.36, 0.14, 1.0)

    # Stem cylinder: Pale fresh green
    e1 = ramp.color_ramp.elements.new(0.25)
    e1.color = (0.38, 0.58, 0.22, 1.0)

    # Stem cut end: Pale beige cut core
    ramp.color_ramp.elements[1].position = 0.90
    ramp.color_ramp.elements[1].color = (0.80, 0.77, 0.60, 1.0)

    links.new(get_out(tex_coord, 'Object'), get_inp(sep_xyz, 'Vector'))
    links.new(get_out(sep_xyz, 'Z'), get_inp(add_node, 0))
    links.new(get_out(add_node, 0), get_inp(mul_node, 0))
    links.new(get_out(mul_node, 0), get_inp(ramp, 'Factor'))
    links.new(get_out(ramp, 'Color'), get_inp(bsdf, 'Base Color'))

    set_bsdf_prop(bsdf, ["Roughness"], 0.45)

    links.new(get_out(bsdf, 'BSDF'), get_inp(output, 'Surface'))
    return mat

def build_green_coconut():
    reset_scene()
    
    # 1. Create mesh geometries
    coconut_body = create_coconut_body()
    crown_stem = create_crown_and_stem()
    
    # 2. Create and assign materials
    husk_mat = build_husk_material()
    stem_mat = build_stem_crown_material()
    
    coconut_body.data.materials.append(husk_mat)
    crown_stem.data.materials.append(stem_mat)
    
    # 3. Join components into single coconut object
    bpy.ops.object.select_all(action='DESELECT')
    coconut_body.select_set(True)
    crown_stem.select_set(True)
    bpy.context.view_layer.objects.active = coconut_body
    bpy.ops.object.join()
    
    final_coconut = bpy.context.active_object
    final_coconut.name = "Green_Coconut"
    
    # Add Subdivision Surface Modifier for smooth result
    subsurf = final_coconut.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    
    # Center origin and sit at (0, 0, 0)
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
    final_coconut.location = Vector((0.0, 0.0, 0.0))

build_green_coconut()
