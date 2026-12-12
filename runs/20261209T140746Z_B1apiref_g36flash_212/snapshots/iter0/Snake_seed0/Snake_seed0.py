import bpy
import bmesh
import math
import numpy as np
from mathutils import Vector, Matrix

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    bpy.context.scene.cursor.location = (0, 0, 0)

def catmull_rom_eval(p0, p1, p2, p3, t):
    t2 = t * t
    t3 = t2 * t
    f0 = -0.5 * t3 + t2 - 0.5 * t
    f1 = 1.5 * t3 - 2.5 * t2 + 1.0
    f2 = -1.5 * t3 + 2.0 * t2 + 0.5 * t
    f3 = 0.5 * t3 - 0.5 * t2
    return f0 * p0 + f1 * p1 + f2 * p2 + f3 * p3

def catmull_rom_tangent(p0, p1, p2, p3, t):
    t2 = t * t
    f0 = -1.5 * t2 + 2.0 * t - 0.5
    f1 = 4.5 * t2 - 5.0 * t
    f2 = -4.5 * t2 + 4.0 * t + 0.5
    f3 = 1.5 * t2 - 1.0 * t
    return f0 * p0 + f1 * p1 + f2 * p2 + f3 * p3

def evaluate_spine(control_points, num_samples=180):
    num_segments = len(control_points) - 3
    points = []
    tangents = []

    total_steps = num_samples
    for i in range(total_steps):
        global_t = (i / (total_steps - 1)) * num_segments
        seg_idx = int(global_t)
        if seg_idx >= num_segments:
            seg_idx = num_segments - 1
            local_t = 1.0
        else:
            local_t = global_t - seg_idx

        p0 = control_points[seg_idx]
        p1 = control_points[seg_idx + 1]
        p2 = control_points[seg_idx + 2]
        p3 = control_points[seg_idx + 3]

        pt = catmull_rom_eval(p0, p1, p2, p3, local_t)
        tan = catmull_rom_tangent(p0, p1, p2, p3, local_t)
        tan_len = np.linalg.norm(tan)
        if tan_len > 1e-7:
            tan = tan / tan_len
        else:
            tan = np.array([1.0, 0.0, 0.0])

        points.append(pt)
        tangents.append(tan)

    return np.array(points), np.array(tangents)

def compute_parallel_frames(tangents):
    num_samples = len(tangents)
    normals = np.zeros((num_samples, 3))
    binormals = np.zeros((num_samples, 3))

    t0 = tangents[0]
    if abs(t0[2]) < 0.9:
        n0 = np.cross(t0, np.array([0.0, 0.0, 1.0]))
    else:
        n0 = np.cross(t0, np.array([1.0, 0.0, 0.0]))
    n0 = n0 / np.linalg.norm(n0)
    b0 = np.cross(t0, n0)

    normals[0] = n0
    binormals[0] = b0

    for i in range(num_samples - 1):
        t_curr = tangents[i]
        t_next = tangents[i + 1]

        v = np.cross(t_curr, t_next)
        v_norm = np.linalg.norm(v)
        if v_norm > 1e-7:
            axis = v / v_norm
            cos_a = np.clip(np.dot(t_curr, t_next), -1.0, 1.0)
            angle = np.arccos(cos_a)

            # Rodrigues formula for normal rotation
            n_curr = normals[i]
            n_next = (n_curr * np.cos(angle) +
                      np.cross(axis, n_curr) * np.sin(angle) +
                      axis * np.dot(axis, n_curr) * (1.0 - np.cos(angle)))
            n_next = n_next / np.linalg.norm(n_next)
        else:
            n_next = normals[i]

        b_next = np.cross(t_next, n_next)
        b_next = b_next / np.linalg.norm(b_next)

        normals[i + 1] = n_next
        binormals[i + 1] = b_next

    return normals, binormals

def get_body_dimensions(t):
    # Head region (t: 0.0 to 0.075)
    if t < 0.075:
        sn = t / 0.075
        w = 0.095 * (np.sin(sn * np.pi * 0.5) ** 0.4)
        h = 0.060 * (np.sin(sn * np.pi * 0.5) ** 0.5)
        # Flattened snout / wide head shape
        widening = np.sin(sn * np.pi) * 0.035
        w += widening
        h += widening * 0.15
    # Neck transition (t: 0.075 to 0.14)
    elif t < 0.14:
        sn = (t - 0.075) / (0.14 - 0.075)
        w_head = 0.095
        w_neck = 0.065
        h_head = 0.060
        h_neck = 0.075
        w = w_head * (1.0 - sn) + w_neck * sn
        h = h_head * (1.0 - sn) + h_neck * sn
    # Main body (t: 0.14 to 0.68) - Subtle bilateral flattening (taller than wide)
    elif t < 0.68:
        sn = (t - 0.14) / (0.68 - 0.14)
        body_factor = np.sin(sn * np.pi)
        w = 0.065 + 0.022 * body_factor
        h = 0.075 + 0.032 * body_factor
    # Tail taper (t: 0.68 to 1.0)
    else:
        sn = (t - 0.68) / (1.0 - 0.68)
        taper = (1.0 - sn) ** 1.6
        w = 0.065 * taper + 0.0015
        h = 0.075 * taper + 0.0015

    return w, h

def create_snake_mesh():
    control_points = [
        np.array([-1.7, -0.4, 1.15]),   # P0 (virtual start)
        np.array([-1.4, -0.15, 0.98]),  # Head elevated at upper left
        np.array([-1.05, 0.38, 0.72]),  # Upper neck curve
        np.array([-0.45, 0.58, 0.42]),  # Upper S-curve peak
        np.array([0.15, -0.48, 0.22]),  # Mid body sweeping down-right
        np.array([0.85, -0.42, 0.10]),  # Lower body curve
        np.array([1.35, 0.15, 0.045]),  # Lower right curve
        np.array([1.65, 0.35, 0.015]),  # Tail tip at bottom right
        np.array([1.85, 0.45, 0.0])     # P8 (virtual end)
    ]

    num_rings = 180
    ring_verts_count = 32

    points, tangents = evaluate_spine(control_points, num_samples=num_rings)
    normals, binormals = compute_parallel_frames(tangents)

    bm = bmesh.new()

    ring_vert_rings = []

    for i in range(num_rings):
        t = i / (num_rings - 1)
        center = points[i]
        norm = normals[i]
        binorm = binormals[i]

        w, h = get_body_dimensions(t)

        ring = []
        for j in range(ring_verts_count):
            phi = (2.0 * math.pi * j) / ring_verts_count
            cos_p = math.cos(phi)
            sin_p = math.sin(phi)

            # Local coordinates
            rx = cos_p * w
            ry = sin_p * h

            # Bilateral flattening & belly shape
            if t >= 0.075:
                # Slightly flatten the bottom venter
                if sin_p < 0:
                    ry *= 0.86
                # Subtle lateral compression
                rx *= 0.95
            else:
                # Head flattening on top/bottom
                ry *= 0.82
                # Eye bulge on head
                if 0.03 <= t <= 0.06:
                    eye_factor = np.sin((t - 0.03) / 0.03 * np.pi)
                    if abs(cos_p) > 0.6 and sin_p > 0.1:
                        rx *= (1.0 + 0.18 * eye_factor)
                        ry *= (1.0 + 0.10 * eye_factor)

            # Transform to 3D world position
            pos = center + rx * norm + ry * binorm
            v = bm.verts.new(pos)
            ring.append(v)

        ring_vert_rings.append(ring)

    # Add blunt snout vertex at front (t=0)
    snout_pos = points[0] - tangents[0] * 0.015
    snout_vert = bm.verts.new(snout_pos)

    # Add tail tip vertex at end (t=1)
    tail_pos = points[-1] + tangents[-1] * 0.01
    tail_vert = bm.verts.new(tail_pos)

    # Build faces between rings
    for i in range(num_rings - 1):
        r1 = ring_vert_rings[i]
        r2 = ring_vert_rings[i + 1]
        for j in range(ring_verts_count):
            j_next = (j + 1) % ring_verts_count
            v1 = r1[j]
            v2 = r1[j_next]
            v3 = r2[j_next]
            v4 = r2[j]
            bm.faces.new([v1, v2, v3, v4])

    # Cap snout tip with triangles
    for j in range(ring_verts_count):
        j_next = (j + 1) % ring_verts_count
        v1 = ring_vert_rings[0][j]
        v2 = ring_vert_rings[0][j_next]
        bm.faces.new([snout_vert, v2, v1])

    # Cap tail tip with triangles
    last_ring = ring_vert_rings[-1]
    for j in range(ring_verts_count):
        j_next = (j + 1) % ring_verts_count
        v1 = last_ring[j]
        v2 = last_ring[j_next]
        bm.faces.new([tail_vert, v1, v2])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("SnakeMesh")
    bm.to_mesh(mesh)
    bm.free()

    snake_obj = bpy.data.objects.new("Snake", mesh)
    bpy.context.collection.objects.link(snake_obj)
    bpy.context.view_layer.objects.active = snake_obj
    snake_obj.select_set(True)

    # Set smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Add Subdivision Surface modifier for ultra-smooth serpentine form
    subsurf = snake_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    return snake_obj

def create_olive_material():
    mat = bpy.data.materials.new(name="OliveSnakeSkin")
    
    # Material setup in Blender 5.0 (use_nodes defaults to True)
    nodes = mat.node_tree.nodes
    principled = None
    for node in nodes:
        if node.type == 'BSDF_PRINCIPLED':
            principled = node
            break

    if principled:
        # Uniform deep olive-green color
        # Base color hex ~ #2E3B16
        principled.inputs['Base Color'].default_value = (0.08, 0.13, 0.03, 1.0)
        # Smooth, slightly matte surface
        principled.inputs['Roughness'].default_value = 0.38
        if 'Specular IOR Level' in principled.inputs:
            principled.inputs['Specular IOR Level'].default_value = 0.5
        elif 'Specular' in principled.inputs:
            principled.inputs['Specular'].default_value = 0.5

    return mat

def main():
    clear_scene()
    snake = create_snake_mesh()
    mat = create_olive_material()
    snake.data.materials.append(mat)

main()
