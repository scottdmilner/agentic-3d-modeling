import bpy
import bmesh
import math
import random

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    for mesh in bpy.data.meshes:
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)
    for ng in bpy.data.node_groups:
        if ng.users == 0:
            bpy.data.node_groups.remove(ng)
            
    bpy.context.scene.cursor.location = (0, 0, 0)

def build_fan_geonode_tree():
    ng = bpy.data.node_groups.new(name="SeaFanGeoNodes", type='GeometryNodeTree')

    in_sock = ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.move(in_sock, 0)
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')

    nodes = ng.nodes
    links = ng.links

    n_in = nodes.new('NodeGroupInput')
    n_out = nodes.new('NodeGroupOutput')

    m2c = nodes.new('GeometryNodeMeshToCurve')

    attr = nodes.new('GeometryNodeInputNamedAttribute')
    attr.data_type = 'FLOAT'
    attr.inputs['Name'].default_value = 'thickness'

    set_rad = nodes.new('GeometryNodeSetCurveRadius')

    circle = nodes.new('GeometryNodeCurvePrimitiveCircle')
    circle.inputs['Resolution'].default_value = 6
    circle.inputs['Radius'].default_value = 1.0

    c2m = nodes.new('GeometryNodeCurveToMesh')

    set_pos = nodes.new('GeometryNodeSetPosition')

    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 45.0
    noise.inputs['Detail'].default_value = 2.0

    sub = nodes.new('ShaderNodeVectorMath')
    sub.operation = 'SUBTRACT'
    sub.inputs[1].default_value = (0.5, 0.5, 0.5)

    scale = nodes.new('ShaderNodeVectorMath')
    scale.operation = 'SCALE'
    scale.inputs['Scale'].default_value = 0.0025

    smooth = nodes.new('GeometryNodeSetShadeSmooth')
    smooth.inputs['Shade Smooth'].default_value = True

    realize = nodes.new('GeometryNodeRealizeInstances')

    links.new(noise.outputs['Color'], sub.inputs[0])
    links.new(sub.outputs['Vector'], scale.inputs['Vector'])
    links.new(scale.outputs['Vector'], set_pos.inputs['Offset'])

    links.new(n_in.outputs['Geometry'], m2c.inputs['Mesh'])
    links.new(m2c.outputs['Curve'], set_rad.inputs['Curve'])
    links.new(attr.outputs['Attribute'], set_rad.inputs['Radius'])
    links.new(set_rad.outputs['Curve'], c2m.inputs['Curve'])
    links.new(circle.outputs['Curve'], c2m.inputs['Profile Curve'])
    links.new(c2m.outputs['Mesh'], set_pos.inputs['Geometry'])
    links.new(set_pos.outputs['Geometry'], smooth.inputs['Geometry'])
    links.new(smooth.outputs['Geometry'], realize.inputs['Geometry'])
    links.new(realize.outputs['Geometry'], n_out.inputs['Geometry'])

    return ng

def generate_fan_graph():
    random.seed(101)

    verts = []
    edges = []
    thicknesses = []
    edge_set = set()

    def add_edge(v1, v2):
        if v1 != v2:
            e = (min(v1, v2), max(v1, v2))
            if e not in edge_set:
                edge_set.add(e)
                edges.append(e)

    H = 2.6
    Z_min = 0.32
    Nz = 44
    Nx = 44

    grid_map = {}

    for i in range(Nz):
        z_ratio = i / (Nz - 1)
        z = Z_min + z_ratio * (H - Z_min)

        w_factor = math.sin(math.pi * (z_ratio ** 0.7))
        max_x = 1.35 * w_factor * (1.08 - 0.22 * (z_ratio ** 2))

        for j in range(Nx):
            u = -1.0 + 2.0 * (j / (Nx - 1))
            x = u * max_x

            edge_noise = 0.07 * math.sin(5.0 * z_ratio * math.pi) + 0.04 * math.cos(9.0 * u)
            if abs(u) > (0.94 + edge_noise):
                continue

            d_hole1 = math.hypot(x - 0.38, z - 1.55)
            d_hole2 = math.hypot(x + 0.45, z - 2.05)
            if d_hole1 < 0.16 or d_hole2 < 0.13:
                continue

            jx = random.uniform(-0.016, 0.016)
            jz = random.uniform(-0.016, 0.016)

            y = (0.13 * math.sin(2.3 * x + 1.7 * z) +
                 0.05 * math.sin(4.8 * x - 2.8 * z) +
                 random.uniform(-0.01, 0.01))

            pos = (x + jx, y, z + jz)
            v_idx = len(verts)
            verts.append(pos)
            grid_map[(i, j)] = v_idx

            t_base = 0.026 * math.exp(-1.6 * z_ratio) + 0.004
            t_edge = 0.0035 + 0.0025 * random.random()
            t = t_base * (1.0 - 0.65 * (abs(u) ** 1.4)) + t_edge
            t = max(0.003, min(0.035, t))
            thicknesses.append(t)

    for (i, j), v_idx in grid_map.items():
        if (i + 1, j) in grid_map:
            add_edge(v_idx, grid_map[(i + 1, j)])

        if random.random() < 0.44:
            if (i + 1, j + 1) in grid_map:
                add_edge(v_idx, grid_map[(i + 1, j + 1)])
        if random.random() < 0.44:
            if (i + 1, j - 1) in grid_map:
                add_edge(v_idx, grid_map[(i + 1, j - 1)])

        z_ratio = i / (Nz - 1)
        p_cross = 0.78 if 0.12 < z_ratio < 0.88 else 0.35
        if random.random() < p_cross:
            if (i, j + 1) in grid_map:
                add_edge(v_idx, grid_map[(i, j + 1)])

    v_root = len(verts)
    verts.append((0.0, 0.0, 0.16))
    thicknesses.append(0.048)

    v_root_low = len(verts)
    verts.append((0.0, 0.0, 0.06))
    thicknesses.append(0.058)

    add_edge(v_root_low, v_root)

    fork_targets = [k for k in grid_map.keys() if k[0] <= 2]
    for (i, j) in fork_targets:
        v_target = grid_map[(i, j)]
        pos_target = verts[v_target]
        if math.hypot(pos_target[0], pos_target[1]) < 0.65:
            mid_x = pos_target[0] * 0.52 + random.uniform(-0.02, 0.02)
            mid_y = pos_target[1] * 0.52 + random.uniform(-0.02, 0.02)
            mid_z = 0.22 + random.uniform(-0.02, 0.02)
            v_mid = len(verts)
            verts.append((mid_x, mid_y, mid_z))
            thicknesses.append(0.034)

            add_edge(v_root, v_mid)
            add_edge(v_mid, v_target)

    return verts, edges, thicknesses

def create_holdfast_bmesh():
    bm = bmesh.new()
    n_segments = 24

    ring0 = []
    for k in range(n_segments):
        angle = 2.0 * math.pi * k / n_segments
        r_flute = 0.38 + 0.075 * math.cos(7 * angle) + random.uniform(-0.008, 0.008)
        x = r_flute * math.cos(angle)
        y = r_flute * math.sin(angle) * 0.65
        z = 0.0
        v = bm.verts.new((x, y, z))
        ring0.append(v)

    ring1 = []
    for k in range(n_segments):
        angle = 2.0 * math.pi * k / n_segments
        r_flute = 0.21 + 0.035 * math.cos(7 * angle)
        x = r_flute * math.cos(angle)
        y = r_flute * math.sin(angle) * 0.72
        z = 0.08 + random.uniform(-0.004, 0.004)
        v = bm.verts.new((x, y, z))
        ring1.append(v)

    ring2 = []
    for k in range(n_segments):
        angle = 2.0 * math.pi * k / n_segments
        r2 = 0.095
        x = r2 * math.cos(angle)
        y = r2 * math.sin(angle) * 0.8
        z = 0.20
        v = bm.verts.new((x, y, z))
        ring2.append(v)

    for k in range(n_segments):
        k_next = (k + 1) % n_segments
        bm.faces.new([ring0[k], ring0[k_next], ring1[k_next], ring1[k]])
        bm.faces.new([ring1[k], ring1[k_next], ring2[k_next], ring2[k]])

    bm.faces.new(reversed(ring0))
    bm.faces.new(ring2)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

def main():
    clear_scene()

    verts, edges, thicknesses = generate_fan_graph()

    line_mesh = bpy.data.meshes.new("SeaFanGraphMesh")
    line_mesh.from_pydata(verts, edges, [])
    line_mesh.update()

    attr = line_mesh.attributes.new(name="thickness", type='FLOAT', domain='POINT')
    attr.data.foreach_set('value', thicknesses)

    fan_obj = bpy.data.objects.new("Sea_Fan_Coral", line_mesh)
    bpy.context.collection.objects.link(fan_obj)
    fan_obj.location = (0, 0, 0)

    gn_tree = build_fan_geonode_tree()
    mod = fan_obj.modifiers.new(name="GeoNodesFan", type='NODETREE')
    mod.node_group = gn_tree

    bpy.context.view_layer.objects.active = fan_obj
    fan_obj.select_set(True)

    dg = bpy.context.evaluated_depsgraph_get()
    eval_obj = fan_obj.evaluated_get(dg)
    evaluated_mesh = bpy.data.meshes.new_from_object(eval_obj)

    fan_obj.modifiers.clear()
    fan_obj.data = evaluated_mesh

    bm_fan = bmesh.new()
    bm_fan.from_mesh(fan_obj.data)

    bm_base = create_holdfast_bmesh()

    v_map = {}
    for v in bm_base.verts:
        v_map[v] = bm_fan.verts.new(v.co)
    for f in bm_base.faces:
        bm_fan.faces.new([v_map[v] for v in f.verts])

    bm_base.free()

    bmesh.ops.remove_doubles(bm_fan, verts=bm_fan.verts, dist=0.018)
    bmesh.ops.recalc_face_normals(bm_fan, faces=bm_fan.faces)

    bm_fan.to_mesh(fan_obj.data)
    bm_fan.free()
    fan_obj.data.update()

    subsurf = fan_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 1

    bpy.ops.object.select_all(action='DESELECT')
    fan_obj.select_set(True)
    bpy.context.view_layer.objects.active = fan_obj

if __name__ == "__main__":
    main()
