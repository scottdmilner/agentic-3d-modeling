import bpy
import bmesh
import math

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    bpy.context.scene.cursor.location = (0, 0, 0)

def build_leather_coral():
    clear_scene()

    # --- Material Setup ---
    mat = bpy.data.materials.new(name="LeatherCoralMat")
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out_node = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')

    # Macro noise for olive-green & warm sandy brown color variations
    noise_tex = nodes.new('ShaderNodeTexNoise')
    noise_tex.inputs['Scale'].default_value = 6.0
    noise_tex.inputs['Detail'].default_value = 4.0
    noise_tex.inputs['Roughness'].default_value = 0.65

    # Voronoi for granular polyp cell shading structure
    voro_tex = nodes.new('ShaderNodeTexVoronoi')
    voro_tex.inputs['Scale'].default_value = 35.0

    mix_tex = nodes.new('ShaderNodeMath')
    mix_tex.operation = 'ADD'
    links.new(noise_tex.outputs['Factor'], mix_tex.inputs[0])
    links.new(voro_tex.outputs['Distance'], mix_tex.inputs[1])

    color_ramp = nodes.new('ShaderNodeValToRGB')
    elements = color_ramp.color_ramp.elements
    # Olive green undertones
    elements[0].position = 0.20
    elements[0].color = (0.22, 0.26, 0.11, 1.0)
    # Warm olive-tan midtone
    el_mid = elements.new(0.42)
    el_mid.color = (0.38, 0.36, 0.19, 1.0)
    # Warm sandy brown main body
    elements[1].position = 0.68
    elements[1].color = (0.56, 0.43, 0.27, 1.0)
    # Light sandy tan highlight
    el_hi = elements.new(0.88)
    el_hi.color = (0.72, 0.62, 0.44, 1.0)

    links.new(mix_tex.outputs['Value'], color_ramp.inputs['Fac'])
    links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])

    # Extremely matte, soft fleshy appearance
    bsdf.inputs['Roughness'].default_value = 0.90
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.18
    if 'Subsurface Radius' in bsdf.inputs:
        bsdf.inputs['Subsurface Radius'].default_value = (0.4, 0.3, 0.15)

    # Micro procedural bump map for fine granular surface texture
    bump_node = nodes.new('ShaderNodeBump')
    bump_node.inputs['Strength'].default_value = 0.40
    bump_node.inputs['Distance'].default_value = 0.03

    noise_bump = nodes.new('ShaderNodeTexNoise')
    noise_bump.inputs['Scale'].default_value = 75.0
    noise_bump.inputs['Detail'].default_value = 6.0

    links.new(noise_bump.outputs['Factor'], bump_node.inputs['Height'])
    links.new(bump_node.outputs['Normal'], bsdf.inputs['Normal'])

    links.new(bsdf.outputs['BSDF'], out_node.inputs['Surface'])

    # --- Geometry Generation (BMesh) ---
    mesh = bpy.data.meshes.new("LeatherCoralMesh")
    obj = bpy.data.objects.new("LeatherCoral", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    Nr = 64  # Radial rings
    Na = 128 # Angular resolution

    # Center peak of central upright spire
    v_top_center = bm.verts.new((0.0, 0.0, 0.85))

    top_grid = []
    for i in range(1, Nr + 1):
        u = i / Nr
        ring = []
        for j in range(Na):
            angle = (j / Na) * 2.0 * math.pi

            # Radiating broad lobed footprint modulation
            lobe1 = 0.28 * math.sin(6 * angle + 0.3 * math.sin(3 * angle))
            lobe2 = 0.15 * math.cos(3 * angle + 0.8)
            lobe3 = 0.07 * math.sin(11 * angle - 0.4)
            r_max = 1.15 * (1.0 + lobe1 + lobe2 + lobe3)
            r = u * r_max

            # Single prominent upright central spire
            spire = 0.60 * math.exp(-((u / 0.15) ** 2))

            # Fleshy folds, undulating ridges and turned-up lobed edges
            folds = 0.14 * (u ** 1.3) * math.sin(6 * angle + 0.4 * math.sin(3 * angle)) + \
                    0.06 * (u ** 1.9) * math.cos(12 * angle)
            rim_shape = -0.16 * (u ** 2.2) + 0.10 * (u ** 3.2) * math.sin(6 * angle)

            z_base = 0.25 + spire + folds + rim_shape

            x = r * math.cos(angle)
            y = r * math.sin(angle)

            # High-frequency procedural micro-bumps & granular polyp nubs directly on vertices
            freq1 = math.sin(x * 30.0) * math.cos(y * 30.0)
            freq2 = math.sin(x * 80.0 + y * 80.0)
            polyp_nub = max(0.0, math.sin(x * 55.0) * math.sin(y * 55.0)) ** 3
            micro_bump = 0.012 * freq1 + 0.007 * freq2 + 0.020 * polyp_nub * (u ** 0.4)

            z = z_base + micro_bump
            ring.append(bm.verts.new((x, y, z)))
        top_grid.append(ring)

    # Base stalk at ground level z=0
    stalk_foot = []
    for j in range(Na):
        angle = (j / Na) * 2.0 * math.pi
        r_foot = 0.36 * (1.0 + 0.08 * math.sin(5 * angle))
        x = r_foot * math.cos(angle)
        y = r_foot * math.sin(angle)
        stalk_foot.append(bm.verts.new((x, y, 0.0)))

    # Stalk bottom seal face
    v_bot_center = bm.verts.new((0.0, 0.0, 0.0))
    for j in range(Na):
        j_next = (j + 1) % Na
        bm.faces.new([v_bot_center, stalk_foot[j_next], stalk_foot[j]])

    # Under-cap / stalk wall grid
    bot_grid = []
    for i in range(1, Nr + 1):
        u = i / Nr
        ring = []
        for j in range(Na):
            top_v = top_grid[i - 1][j].co
            if u <= 0.38:
                t = u / 0.38
                foot_v = stalk_foot[j].co
                x = foot_v.x * (1 - t) + top_v.x * 0.84 * t
                y = foot_v.y * (1 - t) + top_v.y * 0.84 * t
                z = foot_v.z * (1 - t) + (top_v.z - 0.16) * t
            else:
                thickness = 0.13 * (1.0 - 0.45 * u)
                x = top_v.x * 0.97
                y = top_v.y * 0.97
                z = top_v.z - max(0.04, thickness)
            ring.append(bm.verts.new((x, y, z)))
        bot_grid.append(ring)

    # Construct faces: Top cap center fan
    for j in range(Na):
        j_next = (j + 1) % Na
        bm.faces.new([v_top_center, top_grid[0][j], top_grid[0][j_next]])

    # Top cap rings
    for i in range(Nr - 1):
        for j in range(Na):
            j_next = (j + 1) % Na
            bm.faces.new([top_grid[i][j], top_grid[i][j_next], top_grid[i + 1][j_next], top_grid[i + 1][j]])

    # Stalk wall base ring
    for j in range(Na):
        j_next = (j + 1) % Na
        bm.faces.new([stalk_foot[j], stalk_foot[j_next], bot_grid[0][j_next], bot_grid[0][j]])

    # Under-surface rings
    for i in range(Nr - 1):
        for j in range(Na):
            j_next = (j + 1) % Na
            bm.faces.new([bot_grid[i][j], bot_grid[i + 1][j], bot_grid[i + 1][j_next], bot_grid[i][j_next]])

    # Rim seal between top and bottom surfaces
    for j in range(Na):
        j_next = (j + 1) % Na
        bm.faces.new([top_grid[Nr - 1][j], top_grid[Nr - 1][j_next], bot_grid[Nr - 1][j_next], bot_grid[Nr - 1][j]])

    bmesh.ops.recalc_face_normals(bm)
    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(mat)

    # Smooth Subdivision Surface Modifier
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Set Active Object & Shade Smooth
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()

build_leather_coral()