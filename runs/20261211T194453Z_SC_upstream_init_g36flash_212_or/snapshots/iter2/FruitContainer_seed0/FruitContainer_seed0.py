import math
import random
import bpy
from mathutils import Vector


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)
    for m in list(bpy.data.materials):
        bpy.data.materials.remove(m)
    for c in list(bpy.data.cameras):
        bpy.data.cameras.remove(c)
    for l in list(bpy.data.lights):
        bpy.data.lights.remove(l)


def create_materials():
    mats = {}

    def make_mat(name, color, roughness, metallic=0.0):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nodes = m.node_tree.nodes
        bsdf = nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = color
            bsdf.inputs["Roughness"].default_value = roughness
            bsdf.inputs["Metallic"].default_value = metallic
        return m

    mats["bowl"] = make_mat("Mat_Bowl", (0.05, 0.05, 0.055, 1.0), 0.7)
    mats["apple"] = make_mat("Mat_Apple", (0.75, 0.06, 0.06, 1.0), 0.25)
    mats["orange"] = make_mat("Mat_Orange", (0.95, 0.40, 0.03, 1.0), 0.40)
    mats["plum"] = make_mat("Mat_Plum", (0.22, 0.03, 0.25, 1.0), 0.30)
    mats["berry"] = make_mat("Mat_Berry", (0.55, 0.02, 0.12, 1.0), 0.20)
    mats["stem"] = make_mat("Mat_Stem", (0.12, 0.07, 0.03, 1.0), 0.85)

    return mats


def create_bowl(mat_bowl):
    # Wide, low profile cylindrical bowl with broad rim and shallow basin
    profile_points = [
        (0.00, 0.15),  # Center floor
        (0.90, 0.18),  # Basin floor outer
        (1.60, 0.28),  # Basin slope
        (2.10, 0.48),  # Upper inner wall
        (2.30, 0.55),  # Inner rim curve
        (2.80, 0.55),  # Flat wide rim
        (2.85, 0.45),  # Rim outer edge
        (2.75, 0.25),  # Low cylindrical outer wall
        (2.60, 0.04),  # Outer bottom corner
        (2.30, 0.00),  # Base foot outer
        (1.80, 0.00),  # Base foot inner
        (1.80, 0.06),  # Bottom cavity edge
        (0.00, 0.06),  # Center bottom recess
    ]

    steps = 64
    verts = []
    faces = []
    ring_start_indices = []

    for k, (r, z) in enumerate(profile_points):
        if r == 0.0:
            ring_start_indices.append(len(verts))
            verts.append((0.0, 0.0, z))
        else:
            ring_start_indices.append(len(verts))
            for j in range(steps):
                angle = 2.0 * math.pi * j / steps
                verts.append((r * math.cos(angle), r * math.sin(angle), z))

    K = len(profile_points)
    for k in range(K - 1):
        r1, _ = profile_points[k]
        r2, _ = profile_points[k + 1]
        idx1 = ring_start_indices[k]
        idx2 = ring_start_indices[k + 1]

        if r1 == 0.0 and r2 > 0.0:
            for j in range(steps):
                j_next = (j + 1) % steps
                faces.append((idx1, idx2 + j, idx2 + j_next))
        elif r1 > 0.0 and r2 == 0.0:
            for j in range(steps):
                j_next = (j + 1) % steps
                faces.append((idx1 + j, idx2, idx1 + j_next))
        elif r1 > 0.0 and r2 > 0.0:
            for j in range(steps):
                j_next = (j + 1) % steps
                faces.append((idx1 + j, idx2 + j, idx2 + j_next, idx1 + j_next))

    mesh = bpy.data.meshes.new("BowlMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    for f in mesh.polygons:
        f.use_smooth = True

    bowl_obj = bpy.data.objects.new("FruitBowl", mesh)
    bpy.context.collection.objects.link(bowl_obj)
    bowl_obj.data.materials.append(mat_bowl)

    subsurf = bowl_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    return bowl_obj


def generate_fruit_mesh_data(fruit_type, u_segs=24, v_segs=18, radius=1.0):
    verts = []
    faces = []
    stem_face_indices = set()

    grid = []
    top_v_idx = len(verts)
    verts.append((0.0, 0.0, radius))

    for v in range(1, v_segs):
        phi = math.pi * v / v_segs
        ring = []
        for u in range(u_segs):
            theta = 2.0 * math.pi * u / u_segs

            x = math.sin(phi) * math.cos(theta)
            y = math.sin(phi) * math.sin(theta)
            z = math.cos(phi)

            if fruit_type == "apple":
                r_fac = 1.0 + 0.03 * math.sin(5.0 * theta) * math.sin(phi)
                if z > 0.3:
                    z -= 0.16 * ((z - 0.3) / 0.7) ** 2
                elif z < -0.3:
                    z += 0.10 * ((-z - 0.3) / 0.7) ** 2
                x *= r_fac
                y *= r_fac
            elif fruit_type == "orange":
                z *= 0.92
                r_fac = 1.0 + 0.015 * math.sin(8.0 * theta) * math.sin(4.0 * phi)
                x *= r_fac
                y *= r_fac
            elif fruit_type == "plum":
                x *= 0.92
                y *= 1.04
                z *= 0.98
                if x > 0:
                    crease = 0.08 * math.exp(-10.0 * (y**2)) * (1.0 - z**2)
                    x -= max(0.0, crease)
            elif fruit_type == "berry":
                z *= 1.05

            v_idx = len(verts)
            verts.append((x * radius, y * radius, z * radius))
            ring.append(v_idx)
        grid.append(ring)

    bot_v_idx = len(verts)
    verts.append((0.0, 0.0, -radius))

    for u in range(u_segs):
        u_next = (u + 1) % u_segs
        faces.append((top_v_idx, grid[0][u], grid[0][u_next]))

    for v in range(len(grid) - 1):
        for u in range(u_segs):
            u_next = (u + 1) % u_segs
            v1 = grid[v][u]
            v2 = grid[v + 1][u]
            v3 = grid[v + 1][u_next]
            v4 = grid[v][u_next]
            faces.append((v1, v2, v3, v4))

    last_ring = grid[-1]
    for u in range(u_segs):
        u_next = (u + 1) % u_segs
        faces.append((last_ring[u], bot_v_idx, last_ring[u_next]))

    if fruit_type in ["apple", "plum"]:
        top_z = verts[top_v_idx][2]
        stem_h = 0.25 * radius if fruit_type == "apple" else 0.20 * radius
        stem_r = 0.03 * radius

        stem_rings = 3
        stem_segs = 6
        stem_grid = []

        for sr in range(stem_rings):
            t = sr / (stem_rings - 1)
            sz = top_z + t * stem_h
            sx_off = 0.03 * radius * (t**1.5)
            sy_off = 0.01 * radius * (t**1.5)
            cur_r = stem_r * (1.0 - 0.2 * t)

            sring = []
            for su in range(stem_segs):
                stheta = 2.0 * math.pi * su / stem_segs
                sx = sx_off + cur_r * math.cos(stheta)
                sy = sy_off + cur_r * math.sin(stheta)
                s_idx = len(verts)
                verts.append((sx, sy, sz))
                sring.append(s_idx)
            stem_grid.append(sring)

        for sr in range(stem_rings - 1):
            for su in range(stem_segs):
                su_next = (su + 1) % stem_segs
                v1 = stem_grid[sr][su]
                v2 = stem_grid[sr + 1][su]
                v3 = stem_grid[sr + 1][su_next]
                v4 = stem_grid[sr][su_next]
                face_idx = len(faces)
                faces.append((v1, v2, v3, v4))
                stem_face_indices.add(face_idx)

    return verts, faces, stem_face_indices


def bowl_floor_z(r):
    # Matches the inner profile of the bowl basin: z floor as function of radius r
    if r < 0.90:
        return 0.15 + (0.18 - 0.15) * (r / 0.90) ** 2
    elif r < 1.60:
        t = (r - 0.90) / (1.60 - 0.90)
        return 0.18 + (0.28 - 0.18) * t
    else:
        t = (r - 1.60) / (2.10 - 1.60)
        return 0.28 + (0.48 - 0.28) * (t**1.5)


def generate_fruit_layout():
    random.seed(101)
    particles = []

    def add_p(x, y, z, r, f_type):
        rot = (
            random.uniform(-0.2, 0.2),
            random.uniform(-0.2, 0.2),
            random.uniform(0, math.pi * 2),
        )
        particles.append({
            "pos": Vector((x, y, z)),
            "radius": r,
            "type": f_type,
            "rot": rot,
        })

    # Bottom layer sitting directly inside bowl floor
    # Central base fruit
    r_base = 0.44
    add_p(0.0, 0.0, bowl_floor_z(0.0) + r_base * 0.85, r_base, "apple")

    # Inner ring sitting on bowl floor
    n_inner = 6
    types_inner = ["orange", "apple", "plum", "orange", "apple", "plum"]
    rads_inner = [0.42, 0.44, 0.39, 0.43, 0.45, 0.40]
    for i in range(n_inner):
        ang = i * (2 * math.pi / n_inner) + 0.15
        r_dist = 0.72
        x = math.cos(ang) * r_dist
        y = math.sin(ang) * r_dist
        rad = rads_inner[i]
        z = bowl_floor_z(r_dist) + rad * 0.85
        add_p(x, y, z, rad, types_inner[i])

    # Outer ring sitting against outer basin slope
    n_outer = 10
    types_outer = ["plum", "orange", "apple", "plum", "orange", "apple", "plum", "orange", "apple", "plum"]
    rads_outer = [0.38, 0.42, 0.43, 0.38, 0.41, 0.44, 0.39, 0.42, 0.43, 0.38]
    for i in range(n_outer):
        ang = i * (2 * math.pi / n_outer) + 0.05
        r_dist = 1.48
        x = math.cos(ang) * r_dist
        y = math.sin(ang) * r_dist
        rad = rads_outer[i]
        z = bowl_floor_z(r_dist) + rad * 0.85
        add_p(x, y, z, rad, types_outer[i])

    # Second layer resting on bottom fruits
    n_mid = 6
    types_mid = ["orange", "apple", "plum", "orange", "apple", "plum"]
    rads_mid = [0.43, 0.42, 0.39, 0.43, 0.41, 0.39]
    for i in range(n_mid):
        ang = i * (2 * math.pi / n_mid) + 0.5
        r_dist = 0.80
        x = math.cos(ang) * r_dist
        y = math.sin(ang) * r_dist
        rad = rads_mid[i]
        z = 0.62 + rad * 0.6
        add_p(x, y, z, rad, types_mid[i])

    # Top central stack
    add_p(0.08, -0.05, 0.98, 0.43, "orange")
    add_p(-0.15, 0.12, 0.92, 0.39, "plum")

    # Small berries filling gaps in outer ring
    for i in range(8):
        ang = i * (2 * math.pi / 8) + 0.3
        r_dist = random.uniform(1.1, 1.7)
        x = math.cos(ang) * r_dist
        y = math.sin(ang) * r_dist
        r_berry = random.uniform(0.18, 0.22)
        z = bowl_floor_z(r_dist) + r_berry * 0.9
        add_p(x, y, z, r_berry, "berry")

    # Gentle physics relaxation loop to settle contacts without floating
    max_cavity_r = 2.05
    for step in range(300):
        # Gravity pull
        for p in particles:
            p["pos"].z -= 0.008

        # Floor constraint
        for p in particles:
            pos = p["pos"]
            r = math.sqrt(pos.x**2 + pos.y**2)
            R = p["radius"]
            allowed_r = max_cavity_r - R * 0.3
            if r > allowed_r and r > 0:
                pos.x *= allowed_r / r
                pos.y *= allowed_r / r
                r = allowed_r
            min_z = bowl_floor_z(r) + R * 0.85
            if pos.z < min_z:
                pos.z = min_z

        # Particle overlap push
        n = len(particles)
        for i in range(n):
            p1 = particles[i]
            for j in range(i + 1, n):
                p2 = particles[j]
                diff = p1["pos"] - p2["pos"]
                dist = diff.length
                min_dist = (p1["radius"] + p2["radius"]) * 0.92
                if dist < min_dist and dist > 0.0001:
                    overlap = min_dist - dist
                    normal = diff / dist
                    # Give preference to moving the higher particle upward/outward
                    w1 = 0.6 if p1["pos"].z >= p2["pos"].z else 0.4
                    w2 = 1.0 - w1
                    p1["pos"] += normal * (overlap * w1)
                    p2["pos"] -= normal * (overlap * w2)

    return particles


def instantiate_fruits(particles, mats):
    master_meshes = {}
    for ftype in ["apple", "orange", "plum", "berry"]:
        verts, faces, stem_faces = generate_fruit_mesh_data(ftype, radius=1.0)
        mesh = bpy.data.meshes.new(f"MasterMesh_{ftype}")
        mesh.from_pydata(verts, [], faces)
        mesh.update()

        for f_idx, polygon in enumerate(mesh.polygons):
            polygon.use_smooth = True
            polygon.material_index = 1 if f_idx in stem_faces else 0

        mesh.materials.append(mats[ftype])
        mesh.materials.append(mats["stem"])
        master_meshes[ftype] = mesh

    fruit_parent = bpy.data.objects.new("FruitCollection", None)
    bpy.context.collection.objects.link(fruit_parent)

    for idx, p in enumerate(particles):
        ftype = p["type"]
        obj = bpy.data.objects.new(f"Fruit_{idx}_{ftype}", master_meshes[ftype])
        obj.location = p["pos"]
        obj.rotation_euler = p["rot"]
        obj.scale = Vector((p["radius"], p["radius"], p["radius"]))

        bpy.context.collection.objects.link(obj)
        obj.parent = fruit_parent


def main():
    clear_scene()
    mats = create_materials()
    create_bowl(mats["bowl"])
    particles = generate_fruit_layout()
    instantiate_fruits(particles, mats)


main()