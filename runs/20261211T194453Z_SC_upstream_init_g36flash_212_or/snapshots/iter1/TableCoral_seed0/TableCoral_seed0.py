import bpy
import bmesh
import math
import random
from mathutils import Vector

def create_table_coral():
    # Clear existing mesh/material/texture data
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

    for collection in (bpy.data.meshes, bpy.data.materials, bpy.data.textures):
        for block in collection:
            collection.remove(block)

    bm = bmesh.new()
    random.seed(101)

    # -------------------------------------------------------------
    # 1. Main Table Coral Plate (Organic Saucer with Fine Ruffles)
    # -------------------------------------------------------------
    num_rings = 24
    num_segments = 120
    base_radius = 1.1

    def get_plate_radius(angle):
        # Organic scalloped perimeter (fine multi-frequency ruffles, no sharp star arms)
        r = base_radius * (
            1.0 
            + 0.07 * math.sin(11 * angle) 
            + 0.05 * math.cos(17 * angle + 0.5)
            + 0.03 * math.sin(29 * angle + 1.2)
            + 0.02 * math.cos(43 * angle)
        )
        return max(r, 0.15)

    grid_top = []
    grid_bot = []

    for i in range(num_rings):
        frac_r = (i + 1) / num_rings
        ring_top = []
        ring_bot = []

        for j in range(num_segments):
            angle = (2 * math.pi * j) / num_segments
            max_r = get_plate_radius(angle)
            cur_r = frac_r * max_r

            # Slight bowl/plate curvature with subtle vertical undulating rim
            z_center = 0.35
            z_dip = 0.08 * (frac_r ** 1.8)
            z_wave = 0.02 * math.sin(7 * angle + frac_r * 3.0)
            z_base = z_center - z_dip + z_wave

            # Tapering thickness (thick center stem join, thin edges)
            thickness = 0.08 * (1.0 - 0.75 * (frac_r ** 0.9))

            x = cur_r * math.cos(angle)
            y = cur_r * math.sin(angle)

            v_top = bm.verts.new((x, y, z_base + thickness * 0.5))
            v_bot = bm.verts.new((x, y, z_base - thickness * 0.5))

            ring_top.append(v_top)
            ring_bot.append(v_bot)

        grid_top.append(ring_top)
        grid_bot.append(ring_bot)

    # Center caps
    v_top_c = bm.verts.new((0, 0, 0.35 + 0.04))
    v_bot_c = bm.verts.new((0, 0, 0.35 - 0.04))

    for j in range(num_segments):
        j_next = (j + 1) % num_segments
        bm.faces.new((v_top_c, grid_top[0][j], grid_top[0][j_next]))
        bm.faces.new((v_bot_c, grid_bot[0][j_next], grid_bot[0][j]))

    # Grid quad faces
    for i in range(num_rings - 1):
        for j in range(num_segments):
            j_next = (j + 1) % num_segments
            bm.faces.new((grid_top[i][j], grid_top[i][j_next], grid_top[i+1][j_next], grid_top[i+1][j]))
            bm.faces.new((grid_bot[i][j], grid_bot[i+1][j], grid_bot[i+1][j_next], grid_bot[i][j_next]))

    # Rim side faces
    for j in range(num_segments):
        j_next = (j + 1) % num_segments
        bm.faces.new((grid_top[-1][j], grid_bot[-1][j], grid_bot[-1][j_next], grid_top[-1][j_next]))

    # -------------------------------------------------------------
    # 2. Central Base Trunk / Stem
    # -------------------------------------------------------------
    stem_rings = 10
    stem_segs = 32
    stem_bot_z = 0.0
    stem_top_z = 0.32

    stem_grid = []
    for i in range(stem_rings):
        frac = i / (stem_rings - 1)
        z = stem_bot_z + frac * (stem_top_z - stem_bot_z)
        r = 0.12 + 0.28 * (frac ** 3.0)  # Flares broadly at top
        ring = []
        for j in range(stem_segs):
            a = (2 * math.pi * j) / stem_segs
            r_var = r * (1.0 + 0.1 * math.sin(5 * a) + 0.05 * math.cos(8 * a))
            ring.append(bm.verts.new((r_var * math.cos(a), r_var * math.sin(a), z)))
        stem_grid.append(ring)

    # Base bottom cap
    v_stem_bot = bm.verts.new((0, 0, stem_bot_z))
    for j in range(stem_segs):
        j_next = (j + 1) % stem_segs
        bm.faces.new((v_stem_bot, stem_grid[0][j_next], stem_grid[0][j]))

    # Stem sides
    for i in range(stem_rings - 1):
        for j in range(stem_segs):
            j_next = (j + 1) % stem_segs
            bm.faces.new((stem_grid[i][j], stem_grid[i][j_next], stem_grid[i+1][j_next], stem_grid[i+1][j]))

    # -------------------------------------------------------------
    # 3. Dense Surface Corallite Projections
    # -------------------------------------------------------------
    def add_corallite(pos, height, radius):
        outward = Vector((pos.x, pos.y, 0))
        out_len = outward.length
        if out_len > 0.05:
            outward.normalize()
            growth_dir = (Vector((0, 0, 1)) * 0.8 + outward * 0.2).normalized()
        else:
            growth_dir = Vector((0, 0, 1))

        tangent = growth_dir.cross(Vector((0, 0, 1)))
        if tangent.length < 0.001:
            tangent = growth_dir.cross(Vector((1, 0, 0)))
        tangent.normalize()
        bitangent = growth_dir.cross(tangent).normalized()

        segs = 6
        base_v = []
        tip_v = []

        for s in range(segs):
            a = (2 * math.pi * s) / segs
            off = (tangent * math.cos(a) + bitangent * math.sin(a)) * radius
            base_v.append(bm.verts.new(pos + off))

        tip_center = pos + growth_dir * height
        tip_rad = radius * 0.65
        for s in range(segs):
            a = (2 * math.pi * s) / segs
            off = (tangent * math.cos(a) + bitangent * math.sin(a)) * tip_rad
            tip_v.append(bm.verts.new(tip_center + off))

        # Cup cap vertex
        cup_v = bm.verts.new(tip_center - growth_dir * (height * 0.3))

        for s in range(segs):
            s_next = (s + 1) % segs
            bm.faces.new((base_v[s], base_v[s_next], tip_v[s_next], tip_v[s]))
            bm.faces.new((tip_v[s], tip_v[s_next], cup_v))

    # Dense uniform scattering on top surface (~900 projections)
    num_projections = 900
    for _ in range(num_projections):
        r_frac = math.sqrt(random.uniform(0.005, 0.88))
        angle = random.uniform(0, 2 * math.pi)

        max_r = get_plate_radius(angle)
        cur_r = r_frac * max_r

        px = cur_r * math.cos(angle)
        py = cur_r * math.sin(angle)
        pz = 0.35 - 0.08 * (r_frac ** 1.8) + 0.02 * math.sin(7 * angle + r_frac * 3.0) + 0.035

        h = random.uniform(0.025, 0.065) * (1.0 - 0.3 * r_frac)
        rad = random.uniform(0.008, 0.014)

        add_corallite(Vector((px, py, pz)), h, rad)

    # Mesh creation & cleanup
    bm.normal_update()
    mesh = bpy.data.meshes.new("TableCoralMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Table_Coral", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Smooth shading
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')

    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision
    subdiv = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subdiv.levels = 1
    subdiv.render_levels = 1

    # Voronoi Granular Surface Displacement for polyp micro-texture
    tex = bpy.data.textures.new("PolypGranularTex", type='VORONOI')
    tex.noise_scale = 0.008
    tex.intensity = 1.0

    disp = obj.modifiers.new(name="GranularDisplace", type='DISPLACE')
    disp.texture = tex
    disp.strength = 0.008
    disp.mid_level = 0.5

    # -------------------------------------------------------------
    # 4. Procedural Coral Shader Material
    # -------------------------------------------------------------
    mat = bpy.data.materials.new(name="TableCoral_Mat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new('ShaderNodeOutputMaterial')
    node_bsdf = nodes.new('ShaderNodeBsdfPrincipled')

    # Color Noise: Generates rich natural variation (Tan, Beige, Olive Green, Brown)
    node_noise1 = nodes.new('ShaderNodeTexNoise')
    node_noise1.inputs['Scale'].default_value = 6.0
    node_noise1.inputs['Detail'].default_value = 4.0
    node_noise1.inputs['Roughness'].default_value = 0.6

    node_ramp = nodes.new('ShaderNodeValToRGB')
    ramp = node_ramp.color_ramp
    ramp.interpolation = 'LINEAR'

    # Warm tan to sandy beige with subtle olive green accents
    ramp.elements[0].position = 0.0
    ramp.elements[0].color = (0.28, 0.20, 0.12, 1.0)  # Dark brownish crevices

    e1 = ramp.elements.new(0.3)
    e1.color = (0.32, 0.35, 0.18, 1.0)  # Subtle olive green

    e2 = ramp.elements.new(0.6)
    e2.color = (0.68, 0.52, 0.34, 1.0)  # Warm tan

    ramp.elements[1].position = 1.0
    ramp.elements[1].color = (0.85, 0.74, 0.55, 1.0)  # Pale sandy beige tips

    # Fine Granular Micro-Bump for Rough Matte Polyp Surface
    node_noise2 = nodes.new('ShaderNodeTexNoise')
    node_noise2.inputs['Scale'].default_value = 120.0
    node_noise2.inputs['Detail'].default_value = 6.0

    node_bump = nodes.new('ShaderNodeBump')
    node_bump.inputs['Strength'].default_value = 0.75
    node_bump.inputs['Distance'].default_value = 0.008

    # Ambient Occlusion node to darken crevices between crowded corallites
    node_ao = nodes.new('ShaderNodeAmbientOcclusion')
    node_ao.inputs['Distance'].default_value = 0.1

    node_mix_color = nodes.new('ShaderNodeMix')
    node_mix_color.data_type = 'RGBA'
    node_mix_color.blend_type = 'MULTIPLY'
    node_mix_color.inputs['Factor'].default_value = 0.5

    # Connect material graph
    links.new(node_noise1.outputs['Color'], node_ramp.inputs['Fac'])
    links.new(node_ramp.outputs['Color'], node_mix_color.inputs[1])
    links.new(node_ao.outputs['Color'], node_mix_color.inputs[2])

    links.new(node_mix_color.outputs[2], node_bsdf.inputs['Base Color'])
    node_bsdf.inputs['Roughness'].default_value = 0.92  # Matte finish

    links.new(node_noise2.outputs['Fac'], node_bump.inputs['Height'])
    links.new(node_bump.outputs['Normal'], node_bsdf.inputs['Normal'])

    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

    obj.data.materials.append(mat)
    obj.location = (0, 0, 0)

create_table_coral()