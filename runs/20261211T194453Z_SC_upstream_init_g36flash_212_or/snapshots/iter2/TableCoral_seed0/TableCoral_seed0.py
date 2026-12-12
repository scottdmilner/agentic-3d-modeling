import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def create_table_coral():
    # Clear existing objects and data
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

    for collection in (bpy.data.meshes, bpy.data.materials, bpy.data.textures):
        for block in collection:
            collection.remove(block)

    bm = bmesh.new()
    random.seed(42)

    # -------------------------------------------------------------
    # 1. Main Table Coral Plate (Flat, Saucer-Like with Deep Scalloped Rim)
    # -------------------------------------------------------------
    num_rings = 28
    num_segments = 140
    base_radius = 1.35

    def get_rim_radius(angle):
        # Deeply scalloped, irregular organic perimeter
        r = base_radius * (
            1.0 
            + 0.12 * math.sin(7 * angle)
            + 0.08 * math.cos(13 * angle + 0.8)
            + 0.05 * math.sin(23 * angle + 2.1)
            + 0.03 * math.cos(37 * angle)
        )
        return max(r, 0.2)

    grid_top = []
    grid_bot = []

    for i in range(num_rings):
        frac_r = (i + 1) / num_rings
        ring_top = []
        ring_bot = []

        for j in range(num_segments):
            angle = (2 * math.pi * j) / num_segments
            max_r = get_rim_radius(angle)
            cur_r = frac_r * max_r

            # Horizontal plate shape with gentle center dip and undulating edge
            z_center = 0.38
            z_dip = 0.06 * (frac_r ** 1.5)
            z_wave = 0.025 * math.sin(5 * angle + frac_r * 4.0)
            z_base = z_center - z_dip + z_wave

            # Thickness tapers from thick center to thin scalloped margin
            thickness = 0.09 * (1.0 - 0.7 * (frac_r ** 0.8))

            x = cur_r * math.cos(angle)
            y = cur_r * math.sin(angle)

            v_top = bm.verts.new((x, y, z_base + thickness * 0.5))
            v_bot = bm.verts.new((x, y, z_base - thickness * 0.5))

            ring_top.append(v_top)
            ring_bot.append(v_bot)

        grid_top.append(ring_top)
        grid_bot.append(ring_bot)

    # Center caps
    v_top_c = bm.verts.new((0, 0, 0.38 + 0.045))
    v_bot_c = bm.verts.new((0, 0, 0.38 - 0.045))

    for j in range(num_segments):
        j_next = (j + 1) % num_segments
        bm.faces.new((v_top_c, grid_top[0][j], grid_top[0][j_next]))
        bm.faces.new((v_bot_c, grid_bot[0][j_next], grid_bot[0][j]))

    # Quad rings
    for i in range(num_rings - 1):
        for j in range(num_segments):
            j_next = (j + 1) % num_segments
            bm.faces.new((grid_top[i][j], grid_top[i][j_next], grid_top[i+1][j_next], grid_top[i+1][j]))
            bm.faces.new((grid_bot[i][j], grid_bot[i+1][j], grid_bot[i+1][j_next], grid_bot[i][j_next]))

    # Outer scalloped edge rim
    for j in range(num_segments):
        j_next = (j + 1) % num_segments
        bm.faces.new((grid_top[-1][j], grid_bot[-1][j], grid_bot[-1][j_next], grid_top[-1][j_next]))

    # -------------------------------------------------------------
    # 2. Central Supporting Trunk / Pedestal
    # -------------------------------------------------------------
    stem_rings = 12
    stem_segs = 32
    stem_bot_z = 0.0
    stem_top_z = 0.35

    stem_grid = []
    for i in range(stem_rings):
        frac = i / (stem_rings - 1)
        z = stem_bot_z + frac * (stem_top_z - stem_bot_z)
        # Flares widely at top to support table plate
        r = 0.15 + 0.32 * (frac ** 2.5)
        ring = []
        for j in range(stem_segs):
            a = (2 * math.pi * j) / stem_segs
            r_var = r * (1.0 + 0.12 * math.sin(4 * a) + 0.06 * math.cos(7 * a))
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
    # 3. Upright Coral Projections (Short Organic Branchlets / Knobs)
    # -------------------------------------------------------------
    def add_projection(pos, height, radius):
        segs = 8
        rings = 5
        proj_grid = []

        # Outward tilt away from center
        tilt_dir = Vector((pos.x, pos.y, 0))
        if tilt_dir.length > 0.01:
            tilt_dir.normalize()
        else:
            tilt_dir = Vector((1, 0, 0))

        up = Vector((0, 0, 1))
        axis = up.slerp(tilt_dir, 0.25).normalized()

        tangent = axis.cross(Vector((0, 1, 0)))
        if tangent.length < 0.001:
            tangent = axis.cross(Vector((1, 0, 0)))
        tangent.normalize()
        bitangent = axis.cross(tangent).normalized()

        for r in range(rings):
            frac = r / (rings - 1)
            # Taper toward tip with slight bulbous end
            curr_r = radius * (1.0 - 0.45 * frac + 0.15 * math.sin(frac * math.pi))
            curr_pos = pos + axis * (height * frac)

            ring = []
            for s in range(segs):
                a = (2 * math.pi * s) / segs
                off = (tangent * math.cos(a) + bitangent * math.sin(a)) * curr_r
                ring.append(bm.verts.new(curr_pos + off))
            proj_grid.append(ring)

        # Concave tip cup vertex
        tip_v = bm.verts.new(pos + axis * height - axis * (height * 0.15))

        # Build faces for projection
        for r in range(rings - 1):
            for s in range(segs):
                s_next = (s + 1) % segs
                bm.faces.new((proj_grid[r][s], proj_grid[r][s_next], proj_grid[r+1][s_next], proj_grid[r+1][s]))

        for s in range(segs):
            s_next = (s + 1) % segs
            bm.faces.new((proj_grid[-1][s], proj_grid[-1][s_next], tip_v))

    # Scatter distinct upright projections across the upper plate
    num_projections = 110
    for _ in range(num_projections):
        r_frac = math.sqrt(random.uniform(0.04, 0.82))
        angle = random.uniform(0, 2 * math.pi)

        max_r = get_rim_radius(angle)
        cur_r = r_frac * max_r

        px = cur_r * math.cos(angle)
        py = cur_r * math.sin(angle)
        pz = 0.38 - 0.06 * (r_frac ** 1.5) + 0.025 * math.sin(5 * angle + r_frac * 4.0) + 0.035

        h = random.uniform(0.06, 0.14) * (1.0 - 0.35 * r_frac)
        rad = random.uniform(0.02, 0.038)

        add_projection(Vector((px, py, pz)), h, rad)

    # Finish BMesh geometry
    bm.normal_update()
    mesh = bpy.data.meshes.new("TableCoralMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Table_Coral", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision modifier
    subdiv = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subdiv.levels = 1
    subdiv.render_levels = 1

    # Voronoi Displacement for dense granular polyp texture
    tex = bpy.data.textures.new("PolypGranularTex", type='VORONOI')
    tex.noise_scale = 0.012
    tex.intensity = 1.0

    disp = obj.modifiers.new(name="GranularDisplace", type='DISPLACE')
    disp.texture = tex
    disp.strength = 0.012
    disp.mid_level = 0.5

    # -------------------------------------------------------------
    # 4. Coral Material Setup (Sandy Beige, Warm Tan, Olive-Green)
    # -------------------------------------------------------------
    mat = bpy.data.materials.new(name="TableCoral_Mat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new('ShaderNodeOutputMaterial')
    node_bsdf = nodes.new('ShaderNodeBsdfPrincipled')

    # Base Color Ramp with warm tan, sandy beige, and subtle olive-green
    node_noise_color = nodes.new('ShaderNodeTexNoise')
    node_noise_color.inputs['Scale'].default_value = 8.0
    node_noise_color.inputs['Detail'].default_value = 5.0

    node_ramp = nodes.new('ShaderNodeValToRGB')
    ramp = node_ramp.color_ramp
    ramp.interpolation = 'LINEAR'

    ramp.elements[0].position = 0.0
    ramp.elements[0].color = (0.32, 0.24, 0.14, 1.0)   # Deep warm tan/brown shadow

    e1 = ramp.elements.new(0.32)
    e1.color = (0.38, 0.40, 0.22, 1.0)                 # Subtle olive-green variation

    e2 = ramp.elements.new(0.68)
    e2.color = (0.76, 0.58, 0.38, 1.0)                 # Warm tan body

    ramp.elements[1].position = 1.0
    ramp.elements[1].color = (0.88, 0.78, 0.60, 1.0)   # Sandy beige highlights

    # Fine granular polyp bump detail
    node_noise_bump = nodes.new('ShaderNodeTexNoise')
    node_noise_bump.inputs['Scale'].default_value = 90.0
    node_noise_bump.inputs['Detail'].default_value = 6.0

    node_bump = nodes.new('ShaderNodeBump')
    node_bump.inputs['Strength'].default_value = 0.65
    node_bump.inputs['Distance'].default_value = 0.01

    # Connect material graph directly
    links.new(node_noise_color.outputs['Fac'], node_ramp.inputs['Fac'])
    links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])

    links.new(node_noise_bump.outputs['Fac'], node_bump.inputs['Height'])
    links.new(node_bump.outputs['Normal'], node_bsdf.inputs['Normal'])

    node_bsdf.inputs['Roughness'].default_value = 0.90  # Rough matte finish
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

    obj.data.materials.append(mat)
    obj.location = (0, 0, 0)

create_table_coral()