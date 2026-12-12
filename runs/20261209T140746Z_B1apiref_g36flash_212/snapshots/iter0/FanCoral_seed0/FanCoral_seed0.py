import bpy
import bmesh
import math
import random
from mathutils import Vector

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

def generate_fan_graph():
    random.seed(42)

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

    H_min = 0.35
    H_max = 2.85
    Nz = 38
    Nx = 38

    grid_map = {}

    for i in range(Nz):
        z_ratio = i / (Nz - 1)
        z = H_min + z_ratio * (H_max - H_min)

        width = 1.25 * math.sin(math.pi * (z_ratio ** 0.65)) * (1.1 - 0.22 * (z_ratio ** 2))

        for j in range(Nx):
            u = -1.0 + 2.0 * (j / (Nx - 1))
            x = u * width

            edge_noise = 0.06 * math.sin(6.0 * z_ratio * math.pi) + 0.035 * math.cos(8.0 * u)
            if abs(u) > (0.93 + edge_noise):
                continue

            d_hole1 = math.hypot(x - 0.35, z - 1.50)
            d_hole2 = math.hypot(x + 0.42, z - 1.95)
            d_hole3 = math.hypot(x - 0.10, z - 1.10)
            if d_hole1 < 0.15 or d_hole2 < 0.13 or d_hole3 < 0.10:
                continue

            jx = random.uniform(-0.015, 0.015)
            jz = random.uniform(-0.015, 0.015)

            y = (0.11 * math.sin(2.6 * x + 1.9 * z) +
                 0.04 * math.sin(5.5 * x - 3.1 * z) +
                 random.uniform(-0.012, 0.012))

            pos = (x + jx, y, z + jz)
            v_idx = len(verts)
            verts.append(pos)
            grid_map[(i, j)] = v_idx

            t_base = 0.024 * math.exp(-1.8 * z_ratio) + 0.005
            t_edge = 0.003 + 0.0025 * random.random()
            t = t_base * (1.0 - 0.6 * (abs(u) ** 1.3)) + t_edge
            t = max(0.0035, min(0.032, t))
            thicknesses.append(t)

    for (i, j), v_idx in grid_map.items():
        if random.random() < 0.92:
            if (i + 1, j) in grid_map:
                add_edge(v_idx, grid_map[(i + 1, j)])

        if random.random() < 0.42:
            if (i + 1, j + 1) in grid_map:
                add_edge(v_idx, grid_map[(i + 1, j + 1)])
        if random.random() < 0.42:
            if (i + 1, j - 1) in grid_map:
                add_edge(v_idx, grid_map[(i + 1, j - 1)])

        z_ratio = i / (Nz - 1)
        p_cross = 0.72 if 0.10 < z_ratio < 0.88 else 0.35
        if random.random() < p_cross:
            if (i, j + 1) in grid_map:
                add_edge(v_idx, grid_map[(i, j + 1)])

    v_trunk_base = len(verts)
    verts.append((0.0, 0.0, 0.10))
    thicknesses.append(0.065)

    v_trunk_mid = len(verts)
    verts.append((0.0, 0.0, 0.22))
    thicknesses.append(0.052)

    v_trunk_top = len(verts)
    verts.append((0.0, 0.0, 0.35))
    thicknesses.append(0.042)

    add_edge(v_trunk_base, v_trunk_mid)
    add_edge(v_trunk_mid, v_trunk_top)

    for (i, j), v_idx in grid_map.items():
        if i <= 2:
            pos = verts[v_idx]
            if math.hypot(pos[0], pos[1]) < 0.60:
                add_edge(v_trunk_top, v_idx)

    return verts, edges, thicknesses

def build_tube_segment(bm, p1, p2, r1, r2, sides=6, cap1=False, cap2=False):
    v1 = Vector(p1)
    v2 = Vector(p2)
    dir_vec = v2 - v1
    length = dir_vec.length
    if length < 1e-6:
        return
    dir_norm = dir_vec / length

    if abs(dir_norm.z) < 0.9:
        ref = Vector((0, 0, 1))
    else:
        ref = Vector((1, 0, 0))

    side_u = dir_norm.cross(ref).normalized()
    side_v = dir_norm.cross(side_u).normalized()

    ring1 = []
    ring2 = []

    for k in range(sides):
        angle = 2.0 * math.pi * k / sides
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        offset1 = (side_u * cos_a + side_v * sin_a) * r1
        offset2 = (side_u * cos_a + side_v * sin_a) * r2

        v_top = bm.verts.new(v1 + offset1)
        v_bot = bm.verts.new(v2 + offset2)
        ring1.append(v_top)
        ring2.append(v_bot)

    for k in range(sides):
        k_next = (k + 1) % sides
        bm.faces.new([ring1[k], ring1[k_next], ring2[k_next], ring2[k]])

    if cap1:
        tip1 = bm.verts.new(v1 - dir_norm * r1 * 0.7)
        for k in range(sides):
            k_next = (k + 1) % sides
            bm.faces.new([ring1[k_next], ring1[k], tip1])

    if cap2:
        tip2 = bm.verts.new(v2 + dir_norm * r2 * 0.7)
        for k in range(sides):
            k_next = (k + 1) % sides
            bm.faces.new([ring2[k], ring2[k_next], tip2])

def add_holdfast_base(bm):
    n_segments = 20

    ring0 = []
    for k in range(n_segments):
        angle = 2.0 * math.pi * k / n_segments
        r_flute = 0.38 + 0.08 * math.cos(8 * angle) + random.uniform(-0.008, 0.008)
        x = r_flute * math.cos(angle)
        y = r_flute * math.sin(angle) * 0.65
        z = 0.0
        v = bm.verts.new((x, y, z))
        ring0.append(v)

    ring1 = []
    for k in range(n_segments):
        angle = 2.0 * math.pi * k / n_segments
        r_flute = 0.22 + 0.035 * math.cos(8 * angle)
        x = r_flute * math.cos(angle)
        y = r_flute * math.sin(angle) * 0.70
        z = 0.08 + random.uniform(-0.004, 0.004)
        v = bm.verts.new((x, y, z))
        ring1.append(v)

    ring2 = []
    for k in range(n_segments):
        angle = 2.0 * math.pi * k / n_segments
        r2 = 0.10
        x = r2 * math.cos(angle)
        y = r2 * math.sin(angle) * 0.80
        z = 0.20
        v = bm.verts.new((x, y, z))
        ring2.append(v)

    for k in range(n_segments):
        k_next = (k + 1) % n_segments
        bm.faces.new([ring0[k], ring0[k_next], ring1[k_next], ring1[k]])
        bm.faces.new([ring1[k], ring1[k_next], ring2[k_next], ring2[k]])

    bm.faces.new(reversed(ring0))
    bm.faces.new(ring2)

def main():
    clear_scene()

    verts, edges, thicknesses = generate_fan_graph()

    degrees = [0] * len(verts)
    for v1, v2 in edges:
        degrees[v1] += 1
        degrees[v2] += 1

    bm = bmesh.new()

    for v1, v2 in edges:
        p1 = verts[v1]
        p2 = verts[v2]
        r1 = thicknesses[v1]
        r2 = thicknesses[v2]

        cap1 = (degrees[v1] == 1)
        cap2 = (degrees[v2] == 1)

        build_tube_segment(bm, p1, p2, r1, r2, sides=6, cap1=cap1, cap2=cap2)

    add_holdfast_base(bm)

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.006)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("SeaFanMesh")
    fan_obj = bpy.data.objects.new("Sea_Fan_Coral", mesh)
    bpy.context.collection.objects.link(fan_obj)
    fan_obj.location = (0, 0, 0)

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    bpy.context.view_layer.objects.active = fan_obj
    fan_obj.select_set(True)

    bpy.ops.object.shade_smooth()

    subsurf = fan_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 1

    bpy.ops.object.select_all(action='DESELECT')
    fan_obj.select_set(True)
    bpy.context.view_layer.objects.active = fan_obj

if __name__ == "__main__":
    main()
