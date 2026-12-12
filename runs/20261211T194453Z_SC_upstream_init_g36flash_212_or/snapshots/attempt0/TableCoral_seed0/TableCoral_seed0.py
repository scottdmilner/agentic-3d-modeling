import bpy
import bmesh
import math
import random
from mathutils import Vector, noise

def create_table_coral():
    # Clear existing objects in scene
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

    # Clear orphan data
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)
    for block in bpy.data.textures:
        bpy.data.textures.remove(block)

    bm = bmesh.new()
    random.seed(42)

    # -------------------------------------------------------------
    # 1. Procedural Plate Generation Function
    # -------------------------------------------------------------
    def generate_plate(center_offset, base_radius, z_curve, num_rings=18, num_segments=96, phase_offset=0.0):
        def get_radius(angle):
            # Complex radial variation for deeply scalloped irregular margins
            r = base_radius * (
                1.0 
                + 0.22 * math.sin(5 * angle + phase_offset) 
                + 0.15 * math.cos(9 * angle + phase_offset * 1.4)
                + 0.08 * math.sin(14 * angle + 0.8)
                + 0.05 * math.cos(23 * angle)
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
                max_r = get_radius(angle)
                cur_r = frac_r * max_r

                # Saucer shape (slight bowl center, dipping rim)
                height = center_offset.z - z_curve * (frac_r ** 1.5) + 0.025 * math.sin(4 * angle + frac_r * 2.5)

                # Plate thickness: thick in center (~6cm), tapering to thin margin (~1.2cm)
                thickness = 0.065 * (1.0 - 0.8 * (frac_r ** 0.85))

                x = center_offset.x + cur_r * math.cos(angle)
                y = center_offset.y + cur_r * math.sin(angle)

                v_top = bm.verts.new((x, y, height + thickness * 0.5))
                v_bot = bm.verts.new((x, y, height - thickness * 0.5))

                ring_top.append(v_top)
                ring_bot.append(v_bot)

            grid_top.append(ring_top)
            grid_bot.append(ring_bot)

        # Center vertices
        v_top_center = bm.verts.new((center_offset.x, center_offset.y, center_offset.z + 0.032))
        v_bot_center = bm.verts.new((center_offset.x, center_offset.y, center_offset.z - 0.032))

        # Center fan faces
        for j in range(num_segments):
            j_next = (j + 1) % num_segments
            bm.faces.new((v_top_center, grid_top[0][j], grid_top[0][j_next]))
            bm.faces.new((v_bot_center, grid_bot[0][j_next], grid_bot[0][j]))

        # Grid quad faces
        for i in range(num_rings - 1):
            for j in range(num_segments):
                j_next = (j + 1) % num_segments

                t1 = grid_top[i][j]
                t2 = grid_top[i][j_next]
                t3 = grid_top[i+1][j_next]
                t4 = grid_top[i+1][j]
                bm.faces.new((t1, t2, t3, t4))

                b1 = grid_bot[i][j]
                b2 = grid_bot[i][j_next]
                b3 = grid_bot[i+1][j_next]
                b4 = grid_bot[i+1][j]
                bm.faces.new((b1, b4, b3, b2))

        # Outer rim scalloped wall faces
        for j in range(num_segments):
            j_next = (j + 1) % num_segments
            t_edge1 = grid_top[-1][j]
            t_edge2 = grid_top[-1][j_next]
            b_edge1 = grid_bot[-1][j]
            b_edge2 = grid_bot[-1][j_next]
            bm.faces.new((t_edge1, b_edge1, b_edge2, t_edge2))

        return grid_top, get_radius

    # Primary wide plate (approx 2.2m diameter)
    grid_top_main, radius_fn = generate_plate(
        Vector((0, 0, 0.45)), 
        base_radius=1.15, 
        z_curve=0.14, 
        num_rings=18, 
        num_segments=96, 
        phase_offset=0.0
    )

    # Secondary lower overlapping shelf for organic depth
    generate_plate(
        Vector((0.35, -0.25, 0.36)), 
        base_radius=0.62, 
        z_curve=0.08, 
        num_rings=12, 
        num_segments=64, 
        phase_offset=2.3
    )

    # -------------------------------------------------------------
    # 2. Central Base Trunk / Stalk
    # -------------------------------------------------------------
    stalk_segments = 36
    stalk_rings = 10
    stalk_bottom_z = -0.12
    stalk_top_z = 0.40

    stalk_grid = []
    for i in range(stalk_rings):
        frac = i / (stalk_rings - 1)
        z = stalk_bottom_z + frac * (stalk_top_z - stalk_bottom_z)
        # Broadens outwards towards top to meet the main plate
        r = 0.14 + 0.22 * (frac ** 2.5)
        ring = []
        for j in range(stalk_segments):
            angle = (2 * math.pi * j) / stalk_segments
            r_var = r * (1.0 + 0.14 * math.sin(5 * angle) + 0.08 * math.cos(9 * angle))
            x = r_var * math.cos(angle)
            y = r_var * math.sin(angle)
            ring.append(bm.verts.new((x, y, z)))
        stalk_grid.append(ring)

    # Bottom cap
    v_base_bot = bm.verts.new((0, 0, stalk_bottom_z))
    for j in range(stalk_segments):
        j_next = (j + 1) % stalk_segments
        bm.faces.new((v_base_bot, stalk_grid[0][j_next], stalk_grid[0][j]))

    # Stalk side faces
    for i in range(stalk_rings - 1):
        for j in range(stalk_segments):
            j_next = (j + 1) % stalk_segments
            bm.faces.new((
                stalk_grid[i][j],
                stalk_grid[i][j_next],
                stalk_grid[i+1][j_next],
                stalk_grid[i+1][j]
            ))

    # -------------------------------------------------------------
    # 3. Upright Corallite Projections (Branchlets)
    # -------------------------------------------------------------
    def add_corallite_projection(pos, height, base_radius, tip_radius):
        # Radial growth direction leaning slightly outwards
        outward = Vector((pos.x, pos.y, 0))
        if outward.length > 0.01:
            outward.normalize()
            growth_dir = (Vector((0, 0, 1)) * 0.75 + outward * 0.25).normalized()
        else:
            growth_dir = Vector((0, 0, 1))

        # Local coordinate frame
        tangent = growth_dir.cross(Vector((0, 0, 1)))
        if tangent.length < 0.001:
            tangent = growth_dir.cross(Vector((1, 0, 0)))
        tangent.normalize()
        bitangent = growth_dir.cross(tangent).normalized()

        segs = 7
        base_verts = []
        tip_verts = []
        recess_verts = []

        # Base ring
        for s in range(segs):
            a = (2 * math.pi * s) / segs
            offset = (tangent * math.cos(a) + bitangent * math.sin(a)) * base_radius
            base_verts.append(bm.verts.new(pos + offset))

        # Tip ring
        tip_center = pos + growth_dir * height
        for s in range(segs):
            a = (2 * math.pi * s) / segs
            offset = (tangent * math.cos(a) + bitangent * math.sin(a)) * tip_radius
            tip_verts.append(bm.verts.new(tip_center + offset))

        # Inner corallite cup recess
        recess_center = tip_center - growth_dir * (height * 0.3)
        for s in range(segs):
            a = (2 * math.pi * s) / segs
            offset = (tangent * math.cos(a) + bitangent * math.sin(a)) * (tip_radius * 0.5)
            recess_verts.append(bm.verts.new(recess_center + offset))

        v_cup_bot = bm.verts.new(tip_center - growth_dir * (height * 0.4))

        # Construct corallite tube faces
        for s in range(segs):
            s_next = (s + 1) % segs
            bm.faces.new((base_verts[s], base_verts[s_next], tip_verts[s_next], tip_verts[s]))
            bm.faces.new((tip_verts[s], tip_verts[s_next], recess_verts[s_next], recess_verts[s]))
            bm.faces.new((recess_verts[s], recess_verts[s_next], v_cup_bot))

    # Scatter dense corallite projections on main plate
    num_main_projections = 550
    for _ in range(num_main_projections):
        r_frac = math.sqrt(random.uniform(0.01, 0.83))
        angle = random.uniform(0, 2 * math.pi)

        max_r = radius_fn(angle)
        cur_r = r_frac * max_r

        px = cur_r * math.cos(angle)
        py = cur_r * math.sin(angle)
        pz = 0.45 - 0.14 * (r_frac ** 1.5) + 0.025 * math.sin(4 * angle + r_frac * 2.5) + 0.028

        h = random.uniform(0.035, 0.085) * (1.0 - 0.4 * abs(r_frac - 0.5))
        b_rad = random.uniform(0.011, 0.019)
        t_rad = b_rad * random.uniform(0.55, 0.72)

        add_corallite_projection(Vector((px, py, pz)), h, b_rad, t_rad)

    # Scatter corallite projections on secondary shelf
    for _ in range(140):
        r_frac = math.sqrt(random.uniform(0.02, 0.80))
        angle = random.uniform(0, 2 * math.pi)
        cur_r = r_frac * 0.62

        px = 0.35 + cur_r * math.cos(angle)
        py = -0.25 + cur_r * math.sin(angle)
        pz = 0.36 - 0.08 * (r_frac ** 1.5) + 0.025

        h = random.uniform(0.025, 0.065)
        b_rad = random.uniform(0.009, 0.015)
        t_rad = b_rad * 0.6

        add_corallite_projection(Vector((px, py, pz)), h, b_rad, t_rad)

    # Finalize BMesh geometry
    bm.normal_update()

    mesh = bpy.data.meshes.new("TableCoralMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Table_Coral", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Clean geometry & apply smooth shading
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.remove_doubles(threshold=0.004)
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')

    # Subdivision for smooth organic surface base
    subdiv_mod = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subdiv_mod.levels = 1
    subdiv_mod.render_levels = 1

    # Fine 3D Granular Surface Displacement (Dense Granular Polyps Texture)
    tex = bpy.data.textures.new("GranularPolypNoise", type='VORONOI')
    tex.noise_scale = 0.012
    tex.intensity = 1.0
    tex.distance_metric = 'ACTUAL'

    disp_mod = obj.modifiers.new(name="GranularPolypDisplace", type='DISPLACE')
    disp_mod.texture = tex
    disp_mod.strength = 0.0075
    disp_mod.mid_level = 0.5

    # -------------------------------------------------------------
    # 4. Procedural Shader Material Setup
    # -------------------------------------------------------------
    mat = bpy.data.materials.new(name="TableCoral_ProceduralMat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    # Output & Principled BSDF
    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')

    # Primary Noise Node for Tan / Beige / Olive Green variations
    node_noise_color = nodes.new(type='ShaderNodeTexNoise')
    node_noise_color.inputs['Scale'].default_value = 7.5
    node_noise_color.inputs['Detail'].default_value = 5.0
    node_noise_color.inputs['Roughness'].default_value = 0.65

    # Color Ramp: Sandy beige to warm tan with subtle olive-green variation
    node_ramp = nodes.new(type='ShaderNodeValToRGB')
    ramp = node_ramp.color_ramp
    ramp.interpolation = 'LINEAR'

    # Color stops
    ramp.elements[0].position = 0.00
    ramp.elements[0].color = (0.36, 0.31, 0.22, 1.0)  # Deep warm tan/brown (crevices)

    e1 = ramp.elements.new(0.32)
    e1.color = (0.38, 0.42, 0.24, 1.0)  # Subtle olive-green variation

    e2 = ramp.elements.new(0.68)
    e2.color = (0.76, 0.65, 0.48, 1.0)  # Sandy beige

    ramp.elements[1].position = 1.00
    ramp.elements[1].color = (0.86, 0.76, 0.58, 1.0)  # Pale warm tan corallite tips

    # Secondary Noise Node for Fine Surface Micro-Bump / Polyp Texture
    node_noise_bump = nodes.new(type='ShaderNodeTexNoise')
    node_noise_bump.inputs['Scale'].default_value = 75.0
    node_noise_bump.inputs['Detail'].default_value = 4.0

    node_bump = nodes.new(type='ShaderNodeBump')
    node_bump.inputs['Strength'].default_value = 0.4
    node_bump.inputs['Distance'].default_value = 0.004

    # Connect Material Nodes
    links.new(node_noise_color.outputs['Factor'], node_ramp.inputs['Factor'])
    links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])

    # Matte rough texture finish
    node_bsdf.inputs['Roughness'].default_value = 0.88

    # Connect Micro Bump
    links.new(node_noise_bump.outputs['Factor'], node_bump.inputs['Height'])
    links.new(node_bump.outputs['Normal'], node_bsdf.inputs['Normal'])

    # Connect BSDF to Material Output
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

    # Assign Material
    obj.data.materials.append(mat)
    obj.location = (0, 0, 0)

create_table_coral()