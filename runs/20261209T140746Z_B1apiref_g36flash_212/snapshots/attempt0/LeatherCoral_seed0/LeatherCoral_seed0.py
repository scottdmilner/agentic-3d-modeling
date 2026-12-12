import bpy
import bmesh
import math

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_leather_coral():
    clear_scene()

    # Create material for Leather Coral
    mat = bpy.data.materials.new(name="LeatherCoralMaterial")
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    n_output = nodes.new('ShaderNodeOutputMaterial')
    n_bsdf = nodes.new('ShaderNodeBsdfPrincipled')

    n_noise = nodes.new('ShaderNodeTexNoise')
    n_noise.inputs['Scale'].default_value = 5.5
    n_noise.inputs['Detail'].default_value = 4.0
    n_noise.inputs['Roughness'].default_value = 0.65

    n_voro = nodes.new('ShaderNodeTexVoronoi')
    n_voro.inputs['Scale'].default_value = 16.0

    n_mix_tex = nodes.new('ShaderNodeMath')
    n_mix_tex.operation = 'ADD'
    links.new(n_noise.outputs['Factor'], n_mix_tex.inputs[0])
    links.new(n_voro.outputs['Distance'], n_mix_tex.inputs[1])

    n_ramp = nodes.new('ShaderNodeValToRGB')
    n_ramp.color_ramp.elements[0].position = 0.22
    n_ramp.color_ramp.elements[0].color = (0.24, 0.27, 0.12, 1.0)  # Olive green
    n_ramp.color_ramp.elements[1].position = 0.60
    n_ramp.color_ramp.elements[1].color = (0.58, 0.44, 0.28, 1.0)  # Warm sandy brown
    
    el2 = n_ramp.color_ramp.elements.new(0.85)
    el2.color = (0.75, 0.65, 0.46, 1.0)  # Sandy tan highlights

    links.new(n_mix_tex.outputs['Value'], n_ramp.inputs['Fac'])
    links.new(n_ramp.outputs['Color'], n_bsdf.inputs['Base Color'])

    n_bsdf.inputs['Roughness'].default_value = 0.90  # Extremely matte appearance
    if 'Subsurface Weight' in n_bsdf.inputs:
        n_bsdf.inputs['Subsurface Weight'].default_value = 0.15

    links.new(n_bsdf.outputs['BSDF'], n_output.inputs['Surface'])

    # Create Tiny Polyp Source Object for Instancing
    polyp_mesh = bpy.data.meshes.new("TinyPolypMesh")
    polyp_obj = bpy.data.objects.new("TinyPolyp", polyp_mesh)
    bpy.context.collection.objects.link(polyp_obj)

    bm_p = bmesh.new()
    p_base = bm_p.verts.new((0, 0, 0))
    p_center = bm_p.verts.new((0, 0, 0.03))
    
    n_t = 8
    t_verts = []
    for k in range(n_t):
        ang = (k / n_t) * 2.0 * math.pi
        tx = 0.015 * math.cos(ang)
        ty = 0.015 * math.sin(ang)
        tz = 0.038
        t_verts.append(bm_p.verts.new((tx, ty, tz)))

    for k in range(n_t):
        k_next = (k + 1) % n_t
        bm_p.faces.new([p_center, t_verts[k], t_verts[k_next]])
        bm_p.faces.new([p_base, t_verts[k_next], t_verts[k]])

    bmesh.ops.recalc_face_normals(bm_p)
    bm_p.to_mesh(polyp_mesh)
    bm_p.free()
    polyp_obj.data.materials.append(mat)
    polyp_obj.hide_viewport = True
    polyp_obj.hide_render = True

    # Build Coral Colony Base Mesh
    coral_mesh = bpy.data.meshes.new("LeatherCoralMesh")
    coral_obj = bpy.data.objects.new("LeatherCoral", coral_mesh)
    bpy.context.collection.objects.link(coral_obj)

    bm = bmesh.new()
    Nr = 36  # Radial rings
    Na = 96  # Angular resolution

    v_center_top = bm.verts.new((0, 0, 1.60))

    top_verts = []
    for i in range(1, Nr + 1):
        u = i / Nr
        ring = []
        for j in range(Na):
            v = (j / Na) * 2.0 * math.pi
            
            # Radiating broad lobes modulating radius
            lobe1 = 0.28 * math.sin(5 * v)
            lobe2 = 0.16 * math.cos(3 * v + 0.8)
            lobe3 = 0.09 * math.sin(8 * v - 0.4)
            r_max = 1.80 * (1.0 + lobe1 + lobe2 + lobe3)
            r = u * r_max

            # Vertical geometry (spire + wavy lobed surface + outer rim dip)
            spire = 1.25 * math.exp(-((u / 0.16) ** 2))
            folds = (0.20 * (u ** 1.3) * math.sin(5 * v + 0.4 * math.sin(3 * v)) +
                     0.10 * (u ** 1.8) * math.cos(9 * v))
            rim_dip = -0.30 * (u ** 2.8)

            z = 0.35 + spire + folds + rim_dip
            x = r * math.cos(v) + 0.03 * math.sin(3 * v + u * 3)
            y = r * math.sin(v) + 0.03 * math.cos(4 * v)

            ring.append(bm.verts.new((x, y, z)))
        top_verts.append(ring)

    # Stalk base at ground level z=0
    stalk_foot_verts = []
    for j in range(Na):
        angle = (j / Na) * 2.0 * math.pi
        r_foot = 0.50 * (1.0 + 0.06 * math.sin(4 * angle))
        stalk_foot_verts.append(bm.verts.new((r_foot * math.cos(angle), r_foot * math.sin(angle), 0.0)))

    v_center_bot = bm.verts.new((0, 0, 0.0))
    for j in range(Na):
        j_next = (j + 1) % Na
        bm.faces.new([v_center_bot, stalk_foot_verts[j_next], stalk_foot_verts[j]])

    bot_verts = []
    for i in range(1, Nr + 1):
        u = i / Nr
        ring = []
        for j in range(Na):
            top_co = top_verts[i - 1][j].co
            if u <= 0.35:
                t = u / 0.35
                foot_co = stalk_foot_verts[j].co
                target_z = top_co.z - 0.25
                target_x = top_co.x * 0.88
                target_y = top_co.y * 0.88
                x = foot_co.x * (1 - t) + target_x * t
                y = foot_co.y * (1 - t) + target_y * t
                z = foot_co.z * (1 - t) + target_z * t
            else:
                thickness = 0.20 * (1.0 - 0.35 * u)
                x = top_co.x * 0.96
                y = top_co.y * 0.96
                z = top_co.z - thickness
            ring.append(bm.verts.new((x, y, z)))
        bot_verts.append(ring)

    # Construct Faces
    for j in range(Na):
        j_next = (j + 1) % Na
        bm.faces.new([v_center_top, top_verts[0][j], top_verts[0][j_next]])

    for i in range(Nr - 1):
        for j in range(Na):
            j_next = (j + 1) % Na
            bm.faces.new([top_verts[i][j], top_verts[i][j_next], top_verts[i + 1][j_next], top_verts[i + 1][j]])

    for j in range(Na):
        j_next = (j + 1) % Na
        bm.faces.new([stalk_foot_verts[j], stalk_foot_verts[j_next], bot_verts[0][j_next], bot_verts[0][j]])

    for i in range(Nr - 1):
        for j in range(Na):
            j_next = (j + 1) % Na
            bm.faces.new([bot_verts[i][j], bot_verts[i + 1][j], bot_verts[i + 1][j_next], bot_verts[i][j_next]])

    for j in range(Na):
        j_next = (j + 1) % Na
        bm.faces.new([top_verts[Nr - 1][j], top_verts[Nr - 1][j_next], bot_verts[Nr - 1][j_next], bot_verts[Nr - 1][j]])

    bmesh.ops.recalc_face_normals(bm)
    bm.to_mesh(coral_mesh)
    bm.free()

    coral_obj.data.materials.append(mat)

    # Subsurface subdivision modifier for organic smooth curvature
    subsurf = coral_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Procedural Micro-texture & Dense Polyp Scattering via GeoNodes
    gn_mod = coral_obj.modifiers.new(name="CoralDetail", type='NODES')
    ng = bpy.data.node_groups.new(name="CoralGeoNodes", type='GeometryNodeTree')
    gn_mod.node_group = ng

    out_sock = ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    in_sock = ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.move(in_sock, 0)

    nodes = ng.nodes
    links = ng.links

    n_in = nodes.new('NodeGroupInput')
    n_out = nodes.new('NodeGroupOutput')

    n_pos = nodes.new('GeometryNodeInputPosition')
    n_norm = nodes.new('GeometryNodeInputNormal')

    # Fleshy bump noise displacement
    n_noise1 = nodes.new('ShaderNodeTexNoise')
    n_noise1.inputs['Scale'].default_value = 7.0
    n_noise1.inputs['Detail'].default_value = 3.0

    n_vec_mult1 = nodes.new('ShaderNodeVectorMath')
    n_vec_mult1.operation = 'SCALE'

    n_set_pos1 = nodes.new('GeometryNodeSetPosition')
    links.new(n_in.outputs['Geometry'], n_set_pos1.inputs['Geometry'])
    links.new(n_norm.outputs['Normal'], n_vec_mult1.inputs['Vector'])
    links.new(n_noise1.outputs['Factor'], n_vec_mult1.inputs['Scale'])
    links.new(n_vec_mult1.outputs['Vector'], n_set_pos1.inputs['Offset'])

    # Micro granular surface bump displacement
    n_noise2 = nodes.new('ShaderNodeTexNoise')
    n_noise2.inputs['Scale'].default_value = 32.0
    n_noise2.inputs['Detail'].default_value = 4.0

    n_vec_mult2 = nodes.new('ShaderNodeVectorMath')
    n_vec_mult2.operation = 'SCALE'

    n_set_pos2 = nodes.new('GeometryNodeSetPosition')
    links.new(n_set_pos1.outputs['Geometry'], n_set_pos2.inputs['Geometry'])
    links.new(n_norm.outputs['Normal'], n_vec_mult2.inputs['Vector'])
    links.new(n_noise2.outputs['Factor'], n_vec_mult2.inputs['Scale'])
    links.new(n_vec_mult2.outputs['Vector'], n_set_pos2.inputs['Offset'])

    # Polyp distribution on upper surface
    n_dist = nodes.new('GeometryNodeDistributePointsOnFaces')
    n_dist.inputs['Density'].default_value = 4200.0

    n_sep_xyz = nodes.new('ShaderNodeSeparateXYZ')
    links.new(n_norm.outputs['Normal'], n_sep_xyz.inputs['Vector'])

    n_comp = nodes.new('FunctionNodeCompare')
    n_comp.data_type = 'FLOAT'
    n_comp.operation = 'GREATER_THAN'
    n_comp.inputs[1].default_value = 0.20
    links.new(n_sep_xyz.outputs['Z'], n_comp.inputs[0])
    links.new(n_comp.outputs['Result'], n_dist.inputs['Selection'])

    links.new(n_set_pos2.outputs['Geometry'], n_dist.inputs['Mesh'])

    # Instance tiny polyps
    n_inst = nodes.new('GeometryNodeInstanceOnPoints')
    n_obj_info = nodes.new('GeometryNodeObjectInfo')
    n_obj_info.inputs['Object'].default_value = polyp_obj

    n_rand_scale = nodes.new('FunctionNodeRandomValue')
    n_rand_scale.data_type = 'FLOAT'
    n_rand_scale.inputs['Min'].default_value = 0.55
    n_rand_scale.inputs['Max'].default_value = 1.20

    links.new(n_dist.outputs['Points'], n_inst.inputs['Points'])
    links.new(n_obj_info.outputs['Geometry'], n_inst.inputs['Instance'])
    links.new(n_dist.outputs['Rotation'], n_inst.inputs['Rotation'])
    links.new(n_rand_scale.outputs['Value'], n_inst.inputs['Scale'])

    n_realize = nodes.new('GeometryNodeRealizeInstances')
    links.new(n_inst.outputs['Instances'], n_realize.inputs['Geometry'])

    n_join = nodes.new('GeometryNodeJoinGeometry')
    links.new(n_set_pos2.outputs['Geometry'], n_join.inputs['Geometry'])
    links.new(n_realize.outputs['Geometry'], n_join.inputs['Geometry'])

    links.new(n_join.outputs['Geometry'], n_out.inputs['Geometry'])

    # Activate coral object & set smooth shading
    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)
    bpy.ops.object.shade_smooth()

create_leather_coral()
