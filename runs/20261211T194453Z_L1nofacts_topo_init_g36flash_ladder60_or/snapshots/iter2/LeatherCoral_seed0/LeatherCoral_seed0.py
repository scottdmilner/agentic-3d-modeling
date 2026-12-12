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
    # Irregular 5-lobed soft coral perimeter
    return 2.3 * (1.0 + 0.26 * math.sin(5 * theta) + 0.14 * math.cos(3 * theta + 1.2) + 0.07 * math.sin(10 * theta - 0.4))

def get_z_top(r, theta, u):
    # Smooth central spire with soft Gaussian fillet transition
    z_spire = 1.25 * math.exp(-((r / 0.55)**2)) * (1.0 + 0.08 * math.sin(5 * theta))
    
    # Thick, fleshy radiating lobed mounds
    z_lobe = 0.42 * (u**1.2) * (1.0 + 0.45 * math.sin(5 * theta + 0.6) + 0.22 * math.cos(10 * theta))
    
    # Surface undulations
    x = r * math.cos(theta)
    y = r * math.sin(theta)
    z_undul = 0.03 * math.sin(8 * x) * math.cos(8 * y) + 0.018 * math.sin(18 * r)
    
    z_base = 0.38
    return z_base + z_spire + z_lobe + z_undul

def build_leather_coral_mesh():
    verts = []
    faces = []
    top_face_indices = []

    k = 8  # 16x16 quad grid cap at center (S = 64 perimeter)
    r_core = 0.45

    # --- 1. Top Central Quad Grid (100% quads, no triangle fan) ---
    grid_map = {}
    for i in range(-k, k + 1):
        for j in range(-k, k + 1):
            x_g = (i / k) * r_core
            y_g = (j / k) * r_core
            x = x_g * math.sqrt(max(0.0, 1.0 - (y_g**2) / (2 * r_core**2)))
            y = y_g * math.sqrt(max(0.0, 1.0 - (x_g**2) / (2 * r_core**2)))
            r = math.sqrt(x**2 + y**2)
            theta = math.atan2(y, x)
            z = get_z_top(r, theta, 0.0)

            idx = len(verts)
            verts.append(Vector((x, y, z)))
            grid_map[(i, j)] = idx

    for i in range(-k, k):
        for j in range(-k, k):
            faces.append([grid_map[(i, j)], grid_map[(i + 1, j)], grid_map[(i + 1, j + 1)], grid_map[(i, j + 1)]])
            top_face_indices.append(len(faces) - 1)

    # Perimeter vertices of top quad grid in counter-clockwise order
    perim_ij = []
    for i in range(-k, k):
        perim_ij.append((i, -k))
    for j in range(-k, k):
        perim_ij.append((k, j))
    for i in range(k, -k, -1):
        perim_ij.append((i, k))
    for j in range(k, -k, -1):
        perim_ij.append((-k, j))

    perim_indices = [grid_map[pair] for pair in perim_ij]
    S = len(perim_indices)  # 64 radial sectors
    angles = [math.atan2(verts[idx].y, verts[idx].x) for idx in perim_indices]

    # --- 2. Radiating Top Surface Concentric Rings ---
    R_top = 20
    prev_ring = perim_indices

    for i in range(1, R_top + 1):
        u = i / R_top
        curr_ring = []
        for m in range(S):
            theta = angles[m]
            R_max = get_R_max(theta)
            r = r_core + u * (R_max - r_core)
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            z = get_z_top(r, theta, u)

            idx = len(verts)
            verts.append(Vector((x, y, z)))
            curr_ring.append(idx)

        for m in range(S):
            m_next = (m + 1) % S
            faces.append([prev_ring[m], curr_ring[m], curr_ring[m_next], prev_ring[m_next]])
            top_face_indices.append(len(faces) - 1)
        prev_ring = curr_ring

    # --- 3. Thick Bulbous Fleshy Margin / Edge Roll ---
    R_rim = 4
    for r_step in range(1, R_rim + 1):
        v_rim = r_step / R_rim
        phi = v_rim * (math.pi / 2.0)
        curr_ring = []
        for m in range(S):
            theta = angles[m]
            R_max = get_R_max(theta)
            z_top_edge = get_z_top(R_max, theta, 1.0)
            t_edge = 0.38 + 0.14 * math.sin(5 * theta + 0.6)

            r = R_max + 0.08 * math.sin(phi)
            z = z_top_edge - t_edge * (1.0 - math.cos(phi))
            x = r * math.cos(theta)
            y = r * math.sin(theta)

            idx = len(verts)
            verts.append(Vector((x, y, z)))
            curr_ring.append(idx)

        for m in range(S):
            m_next = (m + 1) % S
            faces.append([prev_ring[m], curr_ring[m], curr_ring[m_next], prev_ring[m_next]])
        prev_ring = curr_ring

    # --- 4. Underside Transition to Stalk ---
    R_under = 8
    r_stalk_top = 0.85
    z_stalk_top = 0.22

    for k_step in range(1, R_under + 1):
        w = k_step / R_under
        curr_ring = []
        for m in range(S):
            theta = angles[m]
            R_max = get_R_max(theta)
            z_top_edge = get_z_top(R_max, theta, 1.0)
            t_edge = 0.38 + 0.14 * math.sin(5 * theta + 0.6)

            z_rim_bot = z_top_edge - t_edge
            r_rim_bot = R_max + 0.08

            r = r_rim_bot * (1.0 - w) + r_stalk_top * w
            z = z_rim_bot * (1.0 - w) + z_stalk_top * w - 0.12 * math.sin(math.pi * w)
            x = r * math.cos(theta)
            y = r * math.sin(theta)

            idx = len(verts)
            verts.append(Vector((x, y, z)))
            curr_ring.append(idx)

        for m in range(S):
            m_next = (m + 1) % S
            faces.append([prev_ring[m], curr_ring[m], curr_ring[m_next], prev_ring[m_next]])
        prev_ring = curr_ring

    # --- 5. Base Stalk Rings ---
    R_stalk = 5
    r_stalk_bot = 0.60

    for m_step in range(1, R_stalk + 1):
        t = m_step / R_stalk
        curr_ring = []
        for m in range(S):
            theta = angles[m]
            r = r_stalk_top * (1.0 - t) + r_stalk_bot * t
            z = z_stalk_top * (1.0 - t)
            x = r * math.cos(theta)
            y = r * math.sin(theta)

            idx = len(verts)
            verts.append(Vector((x, y, z)))
            curr_ring.append(idx)

        for m in range(S):
            m_next = (m + 1) % S
            faces.append([prev_ring[m], curr_ring[m], curr_ring[m_next], prev_ring[m_next]])
        prev_ring = curr_ring

    # --- 6. Bottom Stalk Quad Grid Cap (100% quads, no triangle fan) ---
    bot_grid_map = {}
    for i in range(-k, k + 1):
        for j in range(-k, k + 1):
            if abs(i) == k or abs(j) == k:
                p_idx = perim_ij.index((i, j))
                bot_grid_map[(i, j)] = prev_ring[p_idx]
            else:
                x_g = (i / k) * r_stalk_bot
                y_g = (j / k) * r_stalk_bot
                x = x_g * math.sqrt(max(0.0, 1.0 - (y_g**2) / (2 * r_stalk_bot**2)))
                y = y_g * math.sqrt(max(0.0, 1.0 - (x_g**2) / (2 * r_stalk_bot**2)))

                idx = len(verts)
                verts.append(Vector((x, y, 0.0)))
                bot_grid_map[(i, j)] = idx

    for i in range(-k, k):
        for j in range(-k, k):
            faces.append([bot_grid_map[(i, j)], bot_grid_map[(i, j + 1)], bot_grid_map[(i + 1, j + 1)], bot_grid_map[(i + 1, j)]])

    # --- 7. Granular Quad Micro-Polyps ---
    add_granular_polyps(verts, faces, top_face_indices)

    mesh = bpy.data.meshes.new("LeatherCoralMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))

    return mesh

def create_quad_polyp(center, normal, scale, verts, faces):
    if abs(normal.z) < 0.9:
        U = normal.cross(Vector((0, 0, 1))).normalized()
    else:
        U = normal.cross(Vector((1, 0, 0))).normalized()
    V = normal.cross(U).normalized()

    rot_angle = random.uniform(0, 2 * math.pi)
    cos_a, sin_a = math.cos(rot_angle), math.sin(rot_angle)
    U_r = U * cos_a + V * sin_a
    V_r = -U * sin_a + V * cos_a

    dirs = [
        U_r + V_r,
        -U_r + V_r,
        -U_r - V_r,
        U_r - V_r
    ]

    levels = [
        (0.000 * scale, 0.007 * scale),
        (0.008 * scale, 0.005 * scale),
        (0.018 * scale, 0.012 * scale),
        (0.014 * scale, 0.004 * scale)
    ]

    ring_indices = []
    for h, r in levels:
        ring = []
        for d in dirs:
            v_pos = center + normal * h + d * r
            idx = len(verts)
            verts.append(v_pos)
            ring.append(idx)
        ring_indices.append(ring)

    for lvl in range(3):
        r_curr = ring_indices[lvl]
        r_next = ring_indices[lvl + 1]
        for c in range(4):
            c_next = (c + 1) % 4
            faces.append([r_curr[c], r_curr[c_next], r_next[c_next], r_next[c]])

    r_top = ring_indices[3]
    faces.append([r_top[0], r_top[3], r_top[2], r_top[1]])

def add_granular_polyps(verts, faces, top_face_indices):
    random.seed(42)
    for f_idx in top_face_indices:
        if random.random() > 0.55:
            continue

        f_v_indices = faces[f_idx]
        v_coords = [verts[idx] for idx in f_v_indices]
        center = sum(v_coords, Vector()) / len(v_coords)

        v0, v1, v2 = v_coords[0], v_coords[1], v_coords[2]
        n = (v1 - v0).cross(v2 - v0)
        if n.length < 1e-6:
            continue
        n.normalize()

        if n.z < 0.25:
            continue

        scale = random.uniform(0.75, 1.25)
        create_quad_polyp(center, n, scale, verts, faces)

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
