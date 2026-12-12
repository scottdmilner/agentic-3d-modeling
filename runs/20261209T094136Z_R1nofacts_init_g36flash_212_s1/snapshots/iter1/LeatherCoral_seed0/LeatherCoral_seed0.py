import bpy
import math
import random
from mathutils import Vector, Matrix

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)
    for mesh_data in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh_data, do_unlink=True)

def create_coral_material():
    mat = bpy.data.materials.new(name="LeatherCoral_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output_node = nodes.new(type='ShaderNodeOutputMaterial')
    output_node.location = (400, 0)

    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.location = (100, 0)

    tex_coord = nodes.new(type='ShaderNodeTexCoord')
    tex_coord.location = (-800, 0)

    mapping = nodes.new(type='ShaderNodeMapping')
    mapping.location = (-600, 0)
    links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])

    # Large scale organic color variation
    noise_col = nodes.new(type='ShaderNodeTexNoise')
    noise_col.location = (-400, 100)
    noise_col.inputs['Scale'].default_value = 3.5
    noise_col.inputs['Detail'].default_value = 8.0
    noise_col.inputs['Roughness'].default_value = 0.65
    links.new(mapping.outputs['Vector'], noise_col.inputs['Vector'])

    color_ramp = nodes.new(type='ShaderNodeValToRGB')
    color_ramp.location = (-150, 100)
    ramp = color_ramp.color_ramp

    ramp.elements[0].position = 0.15
    ramp.elements[0].color = (0.20, 0.25, 0.11, 1.0)

    ramp.elements[1].position = 0.85
    ramp.elements[1].color = (0.75, 0.59, 0.37, 1.0)

    e_mid = ramp.elements.new(0.48)
    e_mid.color = (0.46, 0.43, 0.22, 1.0)

    links.new(noise_col.outputs['Fac'], color_ramp.inputs['Fac'])

    # Micro bump for fine granular surface texture
    noise_bump = nodes.new(type='ShaderNodeTexNoise')
    noise_bump.location = (-400, -200)
    noise_bump.inputs['Scale'].default_value = 75.0
    noise_bump.inputs['Detail'].default_value = 10.0
    noise_bump.inputs['Roughness'].default_value = 0.85
    links.new(mapping.outputs['Vector'], noise_bump.inputs['Vector'])

    bump = nodes.new(type='ShaderNodeBump')
    bump.location = (-150, -200)
    bump.inputs['Strength'].default_value = 0.45
    bump.inputs['Distance'].default_value = 0.012
    links.new(noise_bump.outputs['Fac'], bump.inputs['Height'])

    links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.88

    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.22
    elif 'Subsurface' in bsdf.inputs:
        bsdf.inputs['Subsurface'].default_value = 0.22

    if 'Subsurface Radius' in bsdf.inputs:
        bsdf.inputs['Subsurface Radius'].default_value = (0.6, 0.4, 0.25)

    links.new(bsdf.outputs['BSDF'], output_node.inputs['Surface'])
    return mat

def get_R_max(theta):
    # Multi-frequency asymmetric lobed footprint
    r0 = 2.45
    l1 = 0.45 * math.sin(3 * theta + 0.5)
    l2 = 0.35 * math.cos(5 * theta - 0.8)
    l3 = 0.20 * math.sin(7 * theta + 1.7)
    l4 = 0.12 * math.cos(11 * theta - 0.3)
    return r0 + l1 + l2 + l3 + l4

def eval_coral_top(u, theta):
    R_max = get_R_max(theta)
    r = u * R_max

    x = r * math.cos(theta)
    y = r * math.sin(theta)

    # Soft organic shift for central spire base
    spire_cx = 0.08 * math.sin(r * 1.5 + 0.4)
    spire_cy = 0.06 * math.cos(r * 1.2 - 0.5)
    dx = x - spire_cx
    dy = y - spire_cy
    r_spire = math.hypot(dx, dy)

    # Soft-deformed fleshy central spire
    z_spire = 1.45 * math.exp(-((r_spire / 0.48)**1.5)) * (1.0 + 0.15 * math.sin(3 * theta + 0.7) + 0.08 * math.cos(5 * theta))

    # Fleshy lobed sections with undulating folds
    fold1 = 0.35 * (u**1.2) * math.sin(3 * theta + 0.5)
    fold2 = 0.25 * (u**1.6) * math.cos(5 * theta - 0.8)
    fold3 = 0.14 * (u**2.2) * math.sin(7 * theta + 1.4)
    z_lobes = fold1 + fold2 + fold3

    # Bulbous fleshy rim roll near edge
    z_rim_roll = 0.18 * math.sin(math.pi * (u**1.3)) * (1.0 + 0.22 * math.sin(4 * theta + 0.2))

    # Surface organic micro-undulations
    z_ripples = 0.035 * math.sin(7.0 * r + 1.5 * theta) * math.cos(4.0 * theta)

    z_base = 0.28
    z_total = z_spire + z_lobes + z_rim_roll + z_ripples + z_base

    return R_max, r, x, y, z_total

def get_top_surface_pos_and_normal(u, theta):
    eps_u = 0.002
    eps_t = 0.005

    R_m, r, x, y, z = eval_coral_top(u, theta)
    p = Vector((x, y, z))

    u1 = max(0.0, u - eps_u)
    u2 = min(1.0, u + eps_u)
    _, _, x1, y1, z1 = eval_coral_top(u1, theta)
    _, _, x2, y2, z2 = eval_coral_top(u2, theta)
    du = Vector((x2 - x1, y2 - y1, z2 - z1))

    t1 = theta - eps_t
    t2 = theta + eps_t
    _, _, xt1, yt1, zt1 = eval_coral_top(u, t1)
    _, _, xt2, yt2, zt2 = eval_coral_top(u, t2)
    dt = Vector((xt2 - xt1, yt2 - yt1, zt2 - zt1))

    normal = du.cross(dt)
    if normal.length > 1e-6:
        normal.normalize()
    else:
        normal = Vector((0.0, 0.0, 1.0))

    return p, normal

def add_dense_polyps(verts, faces):
    random.seed(42)
    num_polyps = 3400

    for _ in range(num_polyps):
        u = math.sqrt(random.random()) * 0.95 + 0.02
        theta = random.uniform(0, 2 * math.pi)

        pos, normal = get_top_surface_pos_and_normal(u, theta)

        up = Vector((0, 0, 1))
        if abs(normal.dot(up)) > 0.95:
            tangent = Vector((1, 0, 0)).cross(normal).normalized()
        else:
            tangent = up.cross(normal).normalized()
        bitangent = normal.cross(tangent).normalized()

        rot_angle = random.uniform(0, 2 * math.pi)
        c_a = math.cos(rot_angle)
        s_a = math.sin(rot_angle)
        t_rot = tangent * c_a + bitangent * s_a
        b_rot = -tangent * s_a + bitangent * c_a

        scale = random.uniform(0.65, 1.85) * (1.1 - 0.25 * u)
        is_star = (random.random() < 0.6)

        base_idx = len(verts)

        if is_star:
            r_outer = 0.016 * scale
            r_inner = 0.007 * scale
            h_tip = 0.026 * scale
            h_mouth = 0.008 * scale

            verts.append(pos + normal * h_mouth)

            for k in range(6):
                ang = k * math.pi / 3.0
                v_local = t_rot * (r_inner * math.cos(ang)) + b_rot * (r_inner * math.sin(ang)) + normal * (h_mouth * 1.5)
                verts.append(pos + v_local)

            for k in range(6):
                ang = k * math.pi / 3.0 + math.pi / 6.0
                v_local = t_rot * (r_outer * math.cos(ang)) + b_rot * (r_outer * math.sin(ang)) + normal * h_tip
                verts.append(pos + v_local)

            for k in range(6):
                ang = k * math.pi / 3.0
                v_local = t_rot * (r_outer * 0.8 * math.cos(ang)) + b_rot * (r_outer * 0.8 * math.sin(ang))
                verts.append(pos + v_local)

            for k in range(6):
                k_next = (k + 1) % 6
                faces.append([base_idx + 0, base_idx + 1 + k, base_idx + 1 + k_next])
                faces.append([base_idx + 1 + k, base_idx + 7 + k, base_idx + 1 + k_next])
                faces.append([base_idx + 7 + k, base_idx + 13 + k_next, base_idx + 13 + k])

        else:
            r_bump = 0.020 * scale
            h_bump = 0.016 * scale

            verts.append(pos + normal * h_bump)

            for k in range(6):
                ang = k * math.pi / 3.0
                v_local = t_rot * (r_bump * 0.65 * math.cos(ang)) + b_rot * (r_bump * 0.65 * math.sin(ang)) + normal * (h_bump * 0.75)
                verts.append(pos + v_local)

            for k in range(6):
                ang = k * math.pi / 3.0
                v_local = t_rot * (r_bump * math.cos(ang)) + b_rot * (r_bump * math.sin(ang))
                verts.append(pos + v_local)

            for k in range(6):
                k_next = (k + 1) % 6
                faces.append([base_idx + 0, base_idx + 1 + k, base_idx + 1 + k_next])
                faces.append([base_idx + 1 + k, base_idx + 7 + k, base_idx + 7 + k_next, base_idx + 1 + k_next])

def build_leather_coral_mesh():
    S = 120
    R_top = 40
    R_edge = 6
    R_under = 14
    R_stalk = 8

    verts = []
    faces = []

    # 0: Top center vert
    top_center_pos, _ = get_top_surface_pos_and_normal(0.0, 0.0)
    verts.append(top_center_pos)

    # Top surface grid
    grid_top = []
    for i in range(1, R_top + 1):
        u = i / R_top
        ring = []
        for j in range(S):
            theta = 2.0 * math.pi * j / S
            _, _, x, y, z = eval_coral_top(u, theta)
            idx = len(verts)
            verts.append(Vector((x, y, z)))
            ring.append(idx)
        grid_top.append(ring)

    # Top center fan faces
    for j in range(S):
        j_next = (j + 1) % S
        faces.append([0, grid_top[0][j], grid_top[0][j_next]])

    # Top quad rings
    for i in range(R_top - 1):
        r_curr = grid_top[i]
        r_next = grid_top[i + 1]
        for j in range(S):
            j_next = (j + 1) % S
            faces.append([r_curr[j], r_next[j], r_next[j_next], r_curr[j_next]])

    # Thick rounded edge margin rings
    grid_edge = []
    for k in range(1, R_edge + 1):
        e = k / R_edge
        ring = []
        for j in range(S):
            theta = 2.0 * math.pi * j / S
            R_max, _, _, _, z_top_margin = eval_coral_top(1.0, theta)
            thick = 0.38 + 0.12 * math.sin(4 * theta + 0.5)
            r_edge = R_max * (1.0 + 0.06 * math.sin(e * math.pi))
            x = r_edge * math.cos(theta)
            y = r_edge * math.sin(theta)
            z = z_top_margin - e * thick
            idx = len(verts)
            verts.append(Vector((x, y, z)))
            ring.append(idx)
        grid_edge.append(ring)

    prev_ring = grid_top[-1]
    for k in range(R_edge):
        curr_ring = grid_edge[k]
        for j in range(S):
            j_next = (j + 1) % S
            faces.append([prev_ring[j], prev_ring[j_next], curr_ring[j_next], curr_ring[j]])
        prev_ring = curr_ring

    # Underside rings curving towards base stalk
    grid_under = []
    for m in range(1, R_under + 1):
        v = m / R_under
        ring = []
        for j in range(S):
            theta = 2.0 * math.pi * j / S
            R_max, _, _, _, z_top_margin = eval_coral_top(1.0, theta)
            thick = 0.38 + 0.12 * math.sin(4 * theta + 0.5)
            z_edge_bottom = z_top_margin - thick
            r_stalk_top = 0.65 + 0.10 * math.sin(3 * theta)

            r = R_max * (1.0 - v) + r_stalk_top * v
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            z = z_edge_bottom * (1.0 - v) + 0.35 * v - 0.12 * math.sin(v * math.pi)

            idx = len(verts)
            verts.append(Vector((x, y, z)))
            ring.append(idx)
        grid_under.append(ring)

    for m in range(R_under):
        curr_ring = grid_under[m]
        for j in range(S):
            j_next = (j + 1) % S
            faces.append([prev_ring[j], prev_ring[j_next], curr_ring[j_next], curr_ring[j]])
        prev_ring = curr_ring

    # Base stalk rings
    grid_stalk = []
    for n in range(1, R_stalk + 1):
        w = n / R_stalk
        ring = []
        for j in range(S):
            theta = 2.0 * math.pi * j / S
            r_stalk_top = 0.65 + 0.10 * math.sin(3 * theta)
            r = r_stalk_top * (1.0 - 0.12 * w)
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            z = 0.35 * (1.0 - w)

            idx = len(verts)
            verts.append(Vector((x, y, z)))
            ring.append(idx)
        grid_stalk.append(ring)

    for n in range(R_stalk):
        curr_ring = grid_stalk[n]
        for j in range(S):
            j_next = (j + 1) % S
            faces.append([prev_ring[j], prev_ring[j_next], curr_ring[j_next], curr_ring[j]])
        prev_ring = curr_ring

    # Bottom stalk cap (at z=0)
    bottom_center_idx = len(verts)
    verts.append(Vector((0.0, 0.0, 0.0)))
    last_stalk_ring = grid_stalk[-1]
    for j in range(S):
        j_next = (j + 1) % S
        faces.append([bottom_center_idx, last_stalk_ring[j_next], last_stalk_ring[j]])

    # Scatter granular and tentacle polyps across upper lobed surface
    add_dense_polyps(verts, faces)

    mesh = bpy.data.meshes.new("LeatherCoralMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))

    return mesh

def main():
    clear_scene()

    coral_mesh = build_leather_coral_mesh()
    coral_obj = bpy.data.objects.new("LeatherCoral", coral_mesh)
    bpy.context.collection.objects.link(coral_obj)

    material = create_coral_material()
    coral_obj.data.materials.append(material)

    coral_obj.location = (0.0, 0.0, 0.0)

if __name__ == "__main__":
    main()