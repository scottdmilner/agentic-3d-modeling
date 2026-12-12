import math
import random
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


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

    # Dark matte bowl exterior
    m_bowl = bpy.data.materials.new("Mat_Bowl")
    m_bowl.use_nodes = True
    bsdf = m_bowl.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.03, 0.03, 0.035, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.75
    mats["bowl"] = m_bowl

    # Smooth red apple
    m_apple = bpy.data.materials.new("Mat_Apple")
    m_apple.use_nodes = True
    bsdf = m_apple.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.62, 0.04, 0.04, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.25
    mats["apple"] = m_apple

    # Vibrant orange
    m_orange = bpy.data.materials.new("Mat_Orange")
    m_orange.use_nodes = True
    bsdf = m_orange.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.88, 0.32, 0.03, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.45
    mats["orange"] = m_orange

    # Deep purple plum
    m_plum = bpy.data.materials.new("Mat_Plum")
    m_plum.use_nodes = True
    bsdf = m_plum.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.22, 0.03, 0.18, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.30
    mats["plum"] = m_plum

    # Glossy crimson berry
    m_berry = bpy.data.materials.new("Mat_Berry")
    m_berry.use_nodes = True
    bsdf = m_berry.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.45, 0.02, 0.07, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.18
    mats["berry"] = m_berry

    # Dark woody stem
    m_stem = bpy.data.materials.new("Mat_Stem")
    m_stem.use_nodes = True
    bsdf = m_stem.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.15, 0.08, 0.04, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.85
    mats["stem"] = m_stem

    return mats


def create_bowl(mat_bowl):
    # Profile points in (r, z) defining foot ring, exterior curve, wide rim, and cavity
    profile_points = [
        (0.0, 0.14),
        (0.6, 0.15),
        (1.4, 0.22),
        (2.2, 0.42),
        (2.8, 0.72),
        (3.05, 0.88),
        (3.40, 0.92),  # Outer rim tip
        (3.42, 0.86),  # Rounded rim edge
        (3.20, 0.80),
        (2.70, 0.50),
        (1.80, 0.22),
        (1.35, 0.08),  # Foot outer upper
        (1.35, 0.00),  # Foot outer bottom
        (1.15, 0.00),  # Foot inner bottom
        (1.15, 0.08),  # Foot inner corner
        (0.0, 0.08),  # Base center exterior
    ]

    mesh = bpy.data.meshes.new("BowlMesh")
    bm = bmesh.new()

    verts_2d = [bm.verts.new((p[0], 0, p[1])) for p in profile_points]
    edges_2d = []
    for i in range(len(verts_2d) - 1):
        edges_2d.append(bm.edges.new((verts_2d[i], verts_2d[i + 1])))

    # Lathe profile around Z-axis
    bmesh.ops.spin(
        bm,
        geom=verts_2d + edges_2d,
        angle=math.pi * 2,
        steps=64,
        axis=(0, 0, 1),
        cent=(0, 0, 0),
    )

    # Remove duplicate center vertices
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)

    for f in bm.faces:
        f.smooth = True

    bmesh.ops.normal_update_coords(bm)
    bm.to_mesh(mesh)
    bm.free()

    bowl_obj = bpy.data.objects.new("FruitBowl", mesh)
    bpy.context.collection.objects.link(bowl_obj)
    bowl_obj.data.materials.append(mat_bowl)

    # Add Subdivision Surface for a smooth ceramic profile
    subsurf = bowl_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    return bowl_obj


def get_bowl_floor_z(r):
    """Mathematical approximation of bowl interior height at radius r."""
    r_clamped = min(abs(r), 2.9)
    return 0.14 + 0.10 * (r_clamped / 1.4) ** 1.8 + 0.64 * (r_clamped / 3.0) ** 3.5


def add_stem_to_bmesh(
    bm, top_pos, height=0.22, radius=0.022, tilt=(0.04, 0.02)
):
    segments = 8
    rings = 5
    stem_verts = []
    for r in range(rings):
        t = r / (rings - 1)
        z = top_pos.z + t * height
        cx = top_pos.x + tilt[0] * (t**1.5)
        cy = top_pos.y + tilt[1] * (t**1.5)
        cur_r = radius * (1.0 - 0.25 * t)

        ring = []
        for i in range(segments):
            angle = i * (2 * math.pi / segments)
            vx = cx + cur_r * math.cos(angle)
            vy = cy + cur_r * math.sin(angle)
            v = bm.verts.new((vx, vy, z))
            ring.append(v)
        stem_verts.append(ring)

    for r in range(rings - 1):
        for i in range(segments):
            next_i = (i + 1) % segments
            v1 = stem_verts[r][i]
            v2 = stem_verts[r][next_i]
            v3 = stem_verts[r + 1][next_i]
            v4 = stem_verts[r + 1][i]
            f = bm.faces.new((v1, v2, v3, v4))
            f.material_index = 1
            f.smooth = True


def build_apple_mesh(mat_fruit, mat_stem):
    mesh = bpy.data.meshes.new("AppleMesh")
    bm = bmesh.new()

    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=24, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        angle = math.atan2(y, x)

        r_fac = 1.0 + 0.12 * z - 0.08 * z * z
        if z > 0.3:
            t = (z - 0.3) / 0.7
            v.co.z -= 0.30 * (t**2)
            r_fac *= 1.0 - 0.12 * t
        elif z < -0.2:
            t = (-z - 0.2) / 0.8
            v.co.z += 0.22 * (t**2)
            r_fac += 0.035 * math.sin(5.0 * angle) * t

        v.co.x *= r_fac
        v.co.y *= r_fac

    for f in bm.faces:
        f.material_index = 0
        f.smooth = True

    add_stem_to_bmesh(
        bm, Vector((0, 0, 0.70)), height=0.35, radius=0.03, tilt=(0.06, 0.03)
    )

    bmesh.ops.normal_update_coords(bm)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("AppleMaster", mesh)
    obj.data.materials.append(mat_fruit)
    obj.data.materials.append(mat_stem)
    return obj


def build_orange_mesh(mat_fruit, mat_stem):
    mesh = bpy.data.meshes.new("OrangeMesh")
    bm = bmesh.new()

    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=24, radius=1.0)
    for v in bm.verts:
        # Oblate citrus shape
        v.co.z *= 0.92
        z = v.co.z
        if z > 0.7:
            t = (z - 0.7) / 0.3
            v.co.z -= 0.1 * (t**2)

    for f in bm.faces:
        f.material_index = 0
        f.smooth = True

    # Calyx disk
    top_pos = Vector((0, 0, 0.82))
    points = 5
    center_v = bm.verts.new(top_pos)
    ring_verts = []
    for i in range(points * 2):
        angle = i * (math.pi / points)
        r = 0.08 if (i % 2 == 0) else 0.03
        vx = top_pos.x + r * math.cos(angle)
        vy = top_pos.y + r * math.sin(angle)
        vz = top_pos.z - 0.01
        ring_verts.append(bm.verts.new((vx, vy, vz)))

    for i in range(len(ring_verts)):
        next_i = (i + 1) % len(ring_verts)
        f = bm.faces.new((center_v, ring_verts[i], ring_verts[next_i]))
        f.material_index = 1
        f.smooth = True

    bmesh.ops.normal_update_coords(bm)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("OrangeMaster", mesh)
    obj.data.materials.append(mat_fruit)
    obj.data.materials.append(mat_stem)
    return obj


def build_plum_mesh(mat_fruit, mat_stem):
    mesh = bpy.data.meshes.new("PlumMesh")
    bm = bmesh.new()

    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=24, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        # Slightly oblong with vertical crease
        v.co.x *= 0.94
        v.co.y *= 1.04
        v.co.z *= 1.02

        if x > 0:
            crease = 0.12 * math.exp(-14.0 * (y**2)) * (1.0 - (z / 1.02) ** 2)
            v.co.x -= max(0.0, crease)

        if z > 0.4:
            t = (z - 0.4) / 0.6
            v.co.z -= 0.18 * (t**2)

    for f in bm.faces:
        f.material_index = 0
        f.smooth = True

    add_stem_to_bmesh(
        bm, Vector((0, 0, 0.84)), height=0.28, radius=0.02, tilt=(-0.05, 0.03)
    )

    bmesh.ops.normal_update_coords(bm)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("PlumMaster", mesh)
    obj.data.materials.append(mat_fruit)
    obj.data.materials.append(mat_stem)
    return obj


def build_berry_mesh(mat_fruit, mat_stem):
    mesh = bpy.data.meshes.new("BerryMesh")
    bm = bmesh.new()

    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1.0)
    for v in bm.verts:
        v.co.z *= 1.05

    for f in bm.faces:
        f.material_index = 0
        f.smooth = True

    add_stem_to_bmesh(
        bm, Vector((0, 0, 1.02)), height=0.45, radius=0.025, tilt=(0.08, -0.04)
    )

    bmesh.ops.normal_update_coords(bm)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("BerryMaster", mesh)
    obj.data.materials.append(mat_fruit)
    obj.data.materials.append(mat_stem)
    return obj


def generate_layout():
    random.seed(101)
    particles = []

    def add_p(x, y, z, r, f_type):
        rot = (
            random.uniform(-0.5, 0.5),
            random.uniform(-0.5, 0.5),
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

    # Center base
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

    # Layer 3: Top layer (3 items nestled at peak)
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


def relax_particles(particles, iterations=350):
    dt = 0.04
    gravity = Vector((0, 0, -4.5))

    for _ in range(iterations):
        for p in particles:
            p["pos"] += gravity * (dt * 0.1)

        for p in particles:
            pos = p["pos"]
            r = math.sqrt(pos.x**2 + pos.y**2)
            max_r = 2.65 - p["radius"] * 0.35
            if r > max_r and max_r > 0:
                pos.x *= max_r / r
                pos.y *= max_r / r
                r = max_r

            min_z = get_bowl_floor_z(r) + p["radius"]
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
                if dist < min_dist and dist > 0.00001:
                    overlap = min_dist - dist
                    normal = diff / dist
                    p1["pos"] += normal * (overlap * 0.5)
                    p2["pos"] -= normal * (overlap * 0.5)

        for p in particles:
            pos = p["pos"]
            r = math.sqrt(pos.x**2 + pos.y**2)
            max_r = 2.70 - p["radius"] * 0.3
            if r > max_r and max_r > 0:
                pos.x *= max_r / r
                pos.y *= max_r / r
                r = max_r
            min_z = get_bowl_floor_z(r) + p["radius"]
            if pos.z < min_z:
                pos.z = min_z


def instantiate_fruits(particles, masters):
    fruit_group = bpy.data.objects.new("FruitAssembly", None)
    bpy.context.collection.objects.link(fruit_group)

    for idx, p in enumerate(particles):
        master_obj = masters[p["type"]]
        new_obj = bpy.data.objects.new(f"Fruit_{idx}_{p['type']}", master_obj.data)
        new_obj.location = p["pos"]
        new_obj.rotation_euler = p["rot"]
        new_obj.scale = Vector((p["radius"], p["radius"], p["radius"]))

        # Add modifier to fruit duplicates for smooth render
        subsurf = new_obj.modifiers.new(name="Subsurf", type="SUBSURF")
        subsurf.levels = 1
        subsurf.render_levels = 1

        bpy.context.collection.objects.link(new_obj)
        new_obj.parent = fruit_group


def setup_camera_and_lighting():
    # Elevated three-quarter perspective camera
    cam_data = bpy.data.cameras.new("ThreeQuarterCamera")
    cam_data.lens = 65
    cam_obj = bpy.data.objects.new("Camera", cam_data)

    # Positioned for elevated 3/4 view
    cam_obj.location = Vector((5.5, -6.0, 4.5))
    target = Vector((0.0, 0.0, 0.75))
    direction = target - cam_obj.location
    rot_quat = direction.to_track_quat("-Z", "Y")
    cam_obj.rotation_euler = rot_quat.to_euler()

    bpy.context.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    # Key light
    key_light_data = bpy.data.lights.new("KeyLight", type="AREA")
    key_light_data.energy = 300
    key_light_data.size = 3.5
    key_obj = bpy.data.objects.new("KeyLight", key_light_data)
    key_obj.location = Vector((4.5, -3.5, 5.5))
    key_obj.rotation_euler = (
        (target - key_obj.location).to_track_quat("-Z", "Y").to_euler()
    )
    bpy.context.collection.objects.link(key_obj)

    # Soft fill light
    fill_light_data = bpy.data.lights.new("FillLight", type="AREA")
    fill_light_data.energy = 120
    fill_light_data.size = 5.0
    fill_obj = bpy.data.objects.new("FillLight", fill_light_data)
    fill_obj.location = Vector((-4.5, -2.5, 3.5))
    fill_obj.rotation_euler = (
        (target - fill_obj.location).to_track_quat("-Z", "Y").to_euler()
    )
    bpy.context.collection.objects.link(fill_obj)

    # Rim light for edge definition
    rim_light_data = bpy.data.lights.new("RimLight", type="AREA")
    rim_light_data.energy = 220
    rim_light_data.size = 2.5
    rim_obj = bpy.data.objects.new("RimLight", rim_light_data)
    rim_obj.location = Vector((0.5, 5.0, 4.5))
    rim_obj.rotation_euler = (
        (target - rim_obj.location).to_track_quat("-Z", "Y").to_euler()
    )
    bpy.context.collection.objects.link(rim_obj)


def main():
    clear_scene()

    mats = create_materials()

    # Create wide shallow fruit bowl
    create_bowl(mats["bowl"])

    # Create master fruit templates
    masters = {
        "apple": build_apple_mesh(mats["apple"], mats["stem"]),
        "orange": build_orange_mesh(mats["orange"], mats["stem"]),
        "plum": build_plum_mesh(mats["plum"], mats["stem"]),
        "berry": build_berry_mesh(mats["berry"], mats["stem"]),
    }

    # Generate fruit positions and settle them loosely into the bowl
    particles = generate_layout()
    relax_particles(particles, iterations=350)
    instantiate_fruits(particles, masters)

    # Setup camera and lighting for 3/4 elevated perspective
    setup_camera_and_lighting()


main()
