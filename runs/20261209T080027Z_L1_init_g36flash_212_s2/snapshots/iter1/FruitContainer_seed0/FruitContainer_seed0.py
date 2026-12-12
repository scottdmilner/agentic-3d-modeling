import math
import random
import bpy
from mathutils import Vector, Euler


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

    def make_mat(name, color, roughness):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nodes = m.node_tree.nodes
        bsdf = nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = color
            bsdf.inputs["Roughness"].default_value = roughness
        return m

    mats["bowl"] = make_mat("Mat_Bowl", (0.025, 0.025, 0.03, 1.0), 0.75)
    mats["apple"] = make_mat("Mat_Apple", (0.65, 0.04, 0.04, 1.0), 0.22)
    mats["orange"] = make_mat("Mat_Orange", (0.90, 0.35, 0.02, 1.0), 0.40)
    mats["plum"] = make_mat("Mat_Plum", (0.22, 0.03, 0.18, 1.0), 0.28)
    mats["berry"] = make_mat("Mat_Berry", (0.50, 0.02, 0.08, 1.0), 0.18)
    mats["stem"] = make_mat("Mat_Stem", (0.15, 0.08, 0.04, 1.0), 0.85)

    return mats


def create_bowl(mat_bowl):
    profile_points = [
        (0.00, 0.14),  # Inside floor center
        (0.80, 0.15),  # Inside floor lower
        (1.60, 0.22),  # Inside floor mid
        (2.30, 0.38),  # Inside curve rising
        (2.85, 0.65),  # Upper inner wall
        (3.15, 0.84),  # Near rim inner
        (3.35, 0.88),  # Wide rim top edge
        (3.40, 0.82),  # Rim outer curvature
        (3.20, 0.72),  # Exterior upper wall
        (2.60, 0.42),  # Exterior mid wall
        (1.70, 0.18),  # Exterior lower wall
        (1.35, 0.00),  # Foot ring outer bottom
        (1.05, 0.00),  # Foot ring inner bottom
        (1.05, 0.08),  # Foot ring recess corner
        (0.00, 0.08),  # Base exterior center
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
        r1, z1 = profile_points[k]
        r2, z2 = profile_points[k + 1]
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


def get_bowl_floor_z(r):
    r_c = min(abs(r), 2.9)
    return 0.14 + 0.12 * (r_c / 1.5) ** 1.8 + 0.55 * (r_c / 2.9) ** 3.5


def generate_fruit_mesh_data(fruit_type, u_segs=28, v_segs=20, radius=1.0):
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
                r_fac = 1.0 + 0.04 * math.sin(5.0 * theta) * math.sin(phi)
                if z > 0.4:
                    z -= 0.22 * ((z - 0.4) / 0.6) ** 2
                elif z < -0.3:
                    z += 0.15 * ((-z - 0.3) / 0.7) ** 2
                x *= r_fac
                y *= r_fac
            elif fruit_type == "orange":
                z *= 0.92
                r_fac = 1.0 + 0.015 * math.sin(8.0 * theta) * math.sin(
                    4.0 * phi
                )
                x *= r_fac
                y *= r_fac
            elif fruit_type == "plum":
                x *= 0.93
                y *= 1.05
                z *= 1.02
                if x > 0:
                    crease = 0.10 * math.exp(-12.0 * (y**2)) * (1.0 - z**2)
                    x -= max(0.0, crease)
                if z > 0.5:
                    z -= 0.15 * ((z - 0.5) / 0.5) ** 2
            elif fruit_type == "berry":
                z *= 1.06
                r_fac = 1.0 + 0.02 * math.cos(6.0 * theta)
                x *= r_fac
                y *= r_fac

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

    if fruit_type in ["apple", "plum", "berry"]:
        top_z = verts[top_v_idx][2]
        stem_h = (
            0.35 * radius
            if fruit_type == "apple"
            else (0.28 * radius if fruit_type == "plum" else 0.40 * radius)
        )
        stem_r = (
            0.035 * radius
            if fruit_type == "apple"
            else (0.025 * radius if fruit_type == "plum" else 0.030 * radius)
        )

        stem_rings = 4
        stem_segs = 8
        stem_grid = []

        for sr in range(stem_rings):
            t = sr / (stem_rings - 1)
            sz = top_z + t * stem_h
            sx_off = 0.05 * radius * (t**1.5)
            sy_off = 0.02 * radius * (t**1.5)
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


def generate_layout():
    random.seed(101)
    particles = []

    def add_p(x, y, z, r, f_type):
        rot = (
            random.uniform(-0.4, 0.4),
            random.uniform(-0.4, 0.4),
            random.uniform(0, math.pi * 2),
        )
        particles.append(
            {
                "pos": Vector((x, y, z)),
                "radius": r,
                "type": f_type,
                "rot": rot,
            }
        )

    # Center bottom
    add_p(0.0, 0.0, 0.65, 0.52, "apple")

    # Layer 1: Inner ring (6 items)
    for i in range(6):
        ang = i * (2 * math.pi / 6) + 0.15
        r_dist = 1.05
        ft = ["orange", "apple", "plum", "orange", "apple", "plum"][i]
        rad = [0.50, 0.54, 0.45, 0.51, 0.52, 0.46][i]
        add_p(math.cos(ang) * r_dist, math.sin(ang) * r_dist, 0.75, rad, ft)

    # Layer 1: Outer ring (8 items)
    for i in range(8):
        ang = i * (2 * math.pi / 8) + 0.35
        r_dist = 1.95
        ft = ["plum", "orange", "apple", "plum", "orange", "apple", "plum", "orange"][i]
        rad = [0.44, 0.49, 0.53, 0.45, 0.50, 0.48, 0.43, 0.49][i]
        add_p(math.cos(ang) * r_dist, math.sin(ang) * r_dist, 0.95, rad, ft)

    # Layer 2: Mid layer (6 items resting on lower layer)
    for i in range(6):
        ang = i * (2 * math.pi / 6) + 0.55
        r_dist = 0.98
        ft = ["apple", "orange", "plum", "apple", "orange", "plum"][i]
        rad = [0.52, 0.48, 0.46, 0.51, 0.49, 0.45][i]
        add_p(math.cos(ang) * r_dist, math.sin(ang) * r_dist, 1.30, rad, ft)

    # Layer 3: Top mound (3 items nestled at peak)
    for i in range(3):
        ang = i * (2 * math.pi / 3) + 0.2
        r_dist = 0.45
        ft = ["orange", "apple", "plum"][i]
        rad = [0.49, 0.51, 0.46][i]
        add_p(math.cos(ang) * r_dist, math.sin(ang) * r_dist, 1.70, rad, ft)

    # Accent small berries tucked into gaps (8 items)
    for i in range(8):
        ang = i * (2 * math.pi / 8) + 0.75
        r_dist = random.uniform(1.2, 2.2)
        add_p(
            math.cos(ang) * r_dist,
            math.sin(ang) * r_dist,
            1.40,
            random.uniform(0.20, 0.25),
            "berry",
        )

    return particles


def relax_particles(particles, iterations=300):
    dt = 0.03
    gravity = Vector((0, 0, -4.0))

    for _ in range(iterations):
        for p in particles:
            p["pos"] += gravity * (dt * 0.1)

        for p in particles:
            pos = p["pos"]
            r = math.sqrt(pos.x**2 + pos.y**2)
            max_r = 2.70 - p["radius"] * 0.4
            if r > max_r and max_r > 0:
                pos.x *= max_r / r
                pos.y *= max_r / r
                r = max_r

            min_z = get_bowl_floor_z(r) + p["radius"] * 0.95
            if pos.z < min_z:
                pos.z = min_z

        n = len(particles)
        for i in range(n):
            p1 = particles[i]
            for j in range(i + 1, n):
                p2 = particles[j]
                diff = p1["pos"] - p2["pos"]
                dist = diff.length
                min_dist = p1["radius"] + p2["radius"]
                if dist < min_dist and dist > 0.0001:
                    overlap = min_dist - dist
                    normal = diff / dist
                    p1["pos"] += normal * (overlap * 0.5)
                    p2["pos"] -= normal * (overlap * 0.5)

        for p in particles:
            pos = p["pos"]
            r = math.sqrt(pos.x**2 + pos.y**2)
            max_r = 2.70 - p["radius"] * 0.4
            if r > max_r and max_r > 0:
                pos.x *= max_r / r
                pos.y *= max_r / r
                r = max_r
            min_z = get_bowl_floor_z(r) + p["radius"] * 0.95
            if pos.z < min_z:
                pos.z = min_z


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

    # Create wide shallow fruit bowl
    create_bowl(mats["bowl"])

    # Generate layout and settle fruits into bowl
    particles = generate_layout()
    relax_particles(particles, iterations=300)
    instantiate_fruits(particles, mats)


main()
