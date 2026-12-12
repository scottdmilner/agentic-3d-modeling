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
    
    # Palette: Dark olive green -> Olive green midtone -> Warm sandy brown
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

def build_leather_coral_mesh():
    S = 96           # Radial sector resolution
    R_top = 32       # Radial top surface resolution
    R_rim = 8        # Rounded outer rim arc resolution
    R_under = 14     # Underside transition resolution
    R_stalk = 10     # Base stalk resolution

    verts = []
    faces = []
    top_face_indices = []

    def get_R_max(theta):
        # Broad, rounded organic lobes (5 primary lobes with secondary modulation)
        r_base = 2.2
        l1 = 0.22 * math.sin(5 * theta + 0.3)
        l2 = 0.10 * math.cos(3 * theta - 0.8)
        l3 = 0.05 * math.sin(10 * theta + 1.2)
        return r_base * (1.0 + l1 + l2 + l3)

    def get_z_top(u, theta, r_val):
        # 1. Central spire with smooth, gradual base blending (no sharp cone junction)
        z_spire = 1.20 * math.exp(-((r_val / 0.50)**1.4)) * (1.0 + 0.08 * math.sin(3 * theta + 0.5))

        # 2. Central fleshy mound integrating spire smoothly into the capitulum body
        z_mound = 0.35 * math.exp(-((r_val / 1.15)**2.0))

        # 3. Radial dish slope
        z_dish = 0.15 * (u**1.8)

        # 4. Deep, broad fleshy vertical folds along lobes and outer margin
        z_folds = 0.38 * (u**1.4) * (math.sin(5 * theta + 0.5) + 0.35 * math.sin(10 * theta + 0.2))

        # 5. Organic surface micro-noise
        x = r_val * math.cos(theta)
        y = r_val * math.sin(theta)
        z_noise = 0.015 * math.sin(8 * x) * math.cos(8 * y) + 0.01 * math.sin(18 * r_val)

        return z_spire + z_mound + z_dish + z_folds + z_noise

    def get_rim_radius(theta):
        # Thick, fleshy rolled outer edge
        return 0.16 + 0.05 * math.sin(5 * theta + 0.8)

    # --- 1. Top Surface Vertices ---
    verts.append(Vector((0.0, 0.0, get_z_top(0.0, 0.0, 0.0))))
    grid_top = []

    for i in range(1, R_top + 1):
        u = i / R_top
        ring_verts = []
        for j in range(S):
            theta = 2.0 * math.pi * j / S
            R_max = get_R_max(theta)
            r = u * R_max
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            z = get_z_top(u, theta, r)

            idx = len(verts)
            verts.append(Vector((x, y, z)))
            ring_verts.append(idx)
        grid_top.append(ring_verts)

    # Top Surface Faces
    for j in range(S):
        j_next = (j + 1) % S
        faces.append([0, grid_top[0][j], grid_top[0][j_next]])
        top_face_indices.append(len(faces) - 1)

    for i in range(R_top - 1):
        r_curr = grid_top[i]
        r_next = grid_top[i + 1]
        for j in range(S):
            j_next = (j + 1) % S
            faces.append([r_curr[j], r_next[j], r_next[j_next], r_curr[j_next]])
            top_face_indices.append(len(faces) - 1)

    # --- 2. Rounded Fleshy Outer Rim ---
    # Creates a thick, rounded margin profile around every lobe
    grid_rim = []
    prev_ring = grid_top[-1]

    for k in range(1, R_rim + 1):
        phi = math.pi * k / R_rim  # 0 to pi
        ring_verts = []
        for j in range(S):
            theta = 2.0 * math.pi * j / S
            R_max = get_R_max(theta)
            r_rim = get_rim_radius(theta)
            z_edge_top = get_z_top(1.0, theta, R_max)

            r_curr = R_max + r_rim * math.sin(phi)
            x = r_curr * math.cos(theta)
            y = r_curr * math.sin(theta)
            z = z_edge_top - r_rim * (1.0 - math.cos(phi))

            idx = len(verts)
            verts.append(Vector((x, y, z)))
            ring_verts.append(idx)
        grid_rim.append(ring_verts)

        curr_ring = ring_verts
        for j in range(S):
            j_next = (j + 1) % S
            faces.append([prev_ring[j], prev_ring[j_next], curr_ring[j_next], curr_ring[j]])
            if k <= R_rim // 2:
                top_face_indices.append(len(faces) - 1)
        prev_ring = curr_ring

    # --- 3. Fleshy Underside Cap ---
    grid_under = []
    stalk_r_factor = 0.35
    stalk_top_z = 0.20

    for k in range(1, R_under + 1):
        v = k / R_under
        u_under = 1.0 - v * (1.0 - stalk_r_factor)
        ring_verts = []

        for j in range(S):
            theta = 2.0 * math.pi * j / S
            R_max = get_R_max(theta)
            r_rim = get_rim_radius(theta)
            z_edge_bottom = get_z_top(1.0, theta, R_max) - 2.0 * r_rim

            r = u_under * R_max
            x = r * math.cos(theta)
            y = r * math.sin(theta)

            z = z_edge_bottom * (1.0 - v) + stalk_top_z * v - 0.12 * math.sin(v * math.pi)

            idx = len(verts)
            verts.append(Vector((x, y, z)))
            ring_verts.append(idx)
        grid_under.append(ring_verts)

        curr_ring = ring_verts
        for j in range(S):
            j_next = (j + 1) % S
            faces.append([prev_ring[j], prev_ring[j_next], curr_ring[j_next], curr_ring[j]])
        prev_ring = curr_ring

    # --- 4. Central Base Stalk ---
    grid_stalk = []

    for m in range(1, R_stalk + 1):
        w = m / R_stalk
        ring_verts = []
        for j in range(S):
            theta = 2.0 * math.pi * j / S
            R_max = get_R_max(theta)
            r = stalk_r_factor * R_max * (1.0 - 0.20 * (w**0.8))
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            z = stalk_top_z * (1.0 - w)

            idx = len(verts)
            verts.append(Vector((x, y, z)))
            ring_verts.append(idx)
        grid_stalk.append(ring_verts)

        curr_ring = ring_verts
        for j in range(S):
            j_next = (j + 1) % S
            faces.append([prev_ring[j], prev_ring[j_next], curr_ring[j_next], curr_ring[j]])
        prev_ring = curr_ring

    # Bottom Stalk Cap
    bottom_center_idx = len(verts)
    verts.append(Vector((0.0, 0.0, 0.0)))
    last_stalk_ring = grid_stalk[-1]
    for j in range(S):
        j_next = (j + 1) % S
        faces.append([bottom_center_idx, last_stalk_ring[j_next], last_stalk_ring[j]])

    # --- Granular Polyps Scatter ---
    add_granular_polyps(verts, faces, top_face_indices)

    mesh = bpy.data.meshes.new("LeatherCoralMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))

    return mesh

def add_granular_polyps(verts, faces, top_face_indices):
    random.seed(42)

    # 6-star flared polyp template
    polyp_v = []
    for i in range(6):
        a = i * math.pi / 3
        polyp_v.append(Vector((0.005 * math.cos(a), 0.005 * math.sin(a), 0.0)))
    for i in range(6):
        a = i * math.pi / 3 + math.pi / 6
        polyp_v.append(Vector((0.007 * math.cos(a), 0.007 * math.sin(a), 0.014)))
    for i in range(6):
        a = i * math.pi / 3
        r_t = 0.013 if i % 2 == 0 else 0.009
        h_t = 0.026 if i % 2 == 0 else 0.022
        polyp_v.append(Vector((r_t * math.cos(a), r_t * math.sin(a), h_t)))
    polyp_v.append(Vector((0.0, 0.0, 0.020)))
    tip_idx = 18

    polyp_f = []
    for i in range(6):
        i_next = (i + 1) % 6
        polyp_f.append([i, i_next, 6 + i_next, 6 + i])
        polyp_f.append([6 + i, 6 + i_next, 12 + i_next, 12 + i])
        polyp_f.append([12 + i, 12 + i_next, tip_idx])

    for f_idx in top_face_indices:
        if random.random() > 0.65:
            continue

        f_v_indices = faces[f_idx]
        v0 = verts[f_v_indices[0]]
        v1 = verts[f_v_indices[1]]
        v2 = verts[f_v_indices[2]]

        center = sum((verts[idx] for idx in f_v_indices), Vector()) / len(f_v_indices)
        n = (v1 - v0).cross(v2 - v0)
        if n.length < 1e-6:
            continue
        n.normalize()

        if n.z < 0.2:
            continue

        scale = random.uniform(0.7, 1.25)
        rot_matrix = n.to_track_quat('Z', 'Y').to_matrix()
        rot_z = Matrix.Rotation(random.uniform(0, 2 * math.pi), 3, 'Z')
        transform_m = rot_matrix @ rot_z

        base_idx = len(verts)
        for pv in polyp_v:
            t_v = center + n * 0.001 + transform_m @ (pv * scale)
            verts.append(t_v)

        for pf in polyp_f:
            faces.append([base_idx + idx for idx in pf])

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