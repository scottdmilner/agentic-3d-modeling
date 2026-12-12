import bpy
import bmesh
import math
import random
from mathutils import Vector


def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    for light in list(bpy.data.lights):
        bpy.data.lights.remove(light)
    for cam in list(bpy.data.cameras):
        bpy.data.cameras.remove(cam)
    bpy.context.scene.cursor.location = (0, 0, 0)


def create_color_material(name, color_rgba, roughness=0.5):
    mat = bpy.data.materials.new(name=name)
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = color_rgba
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = roughness
    return mat


def create_container_mesh(mat_container):
    bm = bmesh.new()

    # 2D profile points in (r, z) for a wide shallow bowl with a foot ring and rim edge
    profile = [
        (0.0, 0.04),       # Center bottom inner foot
        (0.60, 0.04),      # Foot inner radius
        (0.65, 0.0),       # Foot bottom inner lip
        (0.80, 0.0),       # Foot bottom outer lip
        (0.85, 0.06),      # Foot outer top transition
        (1.40, 0.18),      # Lower bowl curve
        (1.95, 0.38),      # Mid bowl belly
        (2.20, 0.62),      # Upper bowl sweep
        (2.25, 0.72),      # Outer rim maximum
        (2.22, 0.78),      # Outer rim top corner
        (2.12, 0.80),      # Rim top crest
        (2.02, 0.76),      # Inner rim top corner
        (1.98, 0.65),      # Inner wall top
        (1.90, 0.48),      # Inner wall mid / soil shelf
        (1.82, 0.38),      # Inner floor outer
        (0.0, 0.34)        # Inner floor center
    ]

    verts = [bm.verts.new((r, 0, z)) for r, z in profile]

    edges = []
    for i in range(len(verts) - 1):
        edges.append(bm.edges.new((verts[i], verts[i+1])))

    spin_res = 64
    bmesh.ops.spin(
        bm,
        geom=verts + edges,
        angle=math.pi * 2,
        steps=spin_res,
        axis=(0, 0, 1),
        cent=(0, 0, 0)
    )

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("ContainerMesh")
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new("PlanterContainer", mesh)
    obj.data.materials.append(mat_container)
    bpy.context.collection.objects.link(obj)
    return obj


def create_soil_mesh(mat_soil, container_inner_radius=1.85, base_z=0.38):
    bm = bmesh.new()

    num_rings = 16
    segments = 48

    center_v = bm.verts.new((0, 0, base_z + 0.07))
    ring_verts = []

    for r_idx in range(1, num_rings + 1):
        r_frac = r_idx / num_rings
        r = container_inner_radius * r_frac
        current_ring = []
        for s in range(segments):
            angle = s * (2 * math.pi / segments)
            mound = 0.08 * (math.cos(r_frac * math.pi * 0.5) ** 1.5)
            noise = 0.012 * (math.sin(s * 0.7 + r_idx * 1.3) + math.cos(s * 1.5 - r_idx * 0.8))
            z = base_z + mound + noise
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            v = bm.verts.new((x, y, z))
            current_ring.append(v)
        ring_verts.append(current_ring)

    for s in range(segments):
        s_next = (s + 1) % segments
        bm.faces.new((center_v, ring_verts[0][s], ring_verts[0][s_next]))

    for r_idx in range(len(ring_verts) - 1):
        r1 = ring_verts[r_idx]
        r2 = ring_verts[r_idx + 1]
        for s in range(segments):
            s_next = (s + 1) % segments
            bm.faces.new((r1[s], r2[s], r2[s_next], r1[s_next]))

    # Scatter soil pebbles
    random.seed(42)
    for _ in range(70):
        p_r = math.sqrt(random.random()) * (container_inner_radius * 0.92)
        p_ang = random.random() * math.pi * 2
        px = p_r * math.cos(p_ang)
        py = p_r * math.sin(p_ang)

        r_frac = p_r / container_inner_radius
        pz = base_z + 0.08 * (math.cos(r_frac * math.pi * 0.5) ** 1.5) + 0.005

        pebble_size = random.uniform(0.012, 0.038)
        p_bm = bmesh.new()
        bmesh.ops.create_icosphere(p_bm, subdivisions=1, radius=pebble_size)
        for v in p_bm.verts:
            v.co.x *= random.uniform(0.7, 1.3)
            v.co.y *= random.uniform(0.7, 1.3)
            v.co.z *= random.uniform(0.4, 0.9)
            v.co += Vector((px, py, pz))

        v_map = {}
        for v in p_bm.verts:
            v_map[v] = bm.verts.new(v.co)
        for f in p_bm.faces:
            bm.faces.new([v_map[v] for v in f.verts])
        p_bm.free()

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("SoilMesh")
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new("SoilSurface", mesh)
    obj.data.materials.append(mat_soil)
    bpy.context.collection.objects.link(obj)
    return obj


def create_mushroom_mesh(
    pos=(0, 0, 0.45),
    stem_h=1.3,
    stem_r_base=0.08,
    stem_r_top=0.045,
    tilt=(0.12, -0.05),
    cap_r=0.65,
    cap_h=0.30,
    umbo_h=0.07,
    num_gills=36,
    num_spots=12,
    seed=101,
    materials=None
):
    random.seed(seed)
    bm = bmesh.new()

    bx, by, bz = pos
    tx, ty = tilt

    # STEM
    stem_segments = 16
    stem_rings = 14
    stem_verts_grid = []

    for i in range(stem_rings + 1):
        t = i / stem_rings
        spine_x = bx + tx * (t ** 1.4)
        spine_y = by + ty * (t ** 1.4)
        spine_z = bz + stem_h * t

        base_flare = 0.04 * math.exp(-t * 5.0)
        skirt_bulge = 0.045 * math.exp(-((t - 0.72) / 0.06)**2)

        r = stem_r_base * (1.0 - 0.4 * t) + base_flare + skirt_bulge
        if t == 1.0:
            r = stem_r_top

        ring = []
        for s in range(stem_segments):
            angle = s * (2 * math.pi / stem_segments)
            r_var = r * (1.0 + 0.02 * math.sin(angle * 3 + t * 4))
            vx = spine_x + r_var * math.cos(angle)
            vy = spine_y + r_var * math.sin(angle)
            vz = spine_z
            ring.append(bm.verts.new((vx, vy, vz)))
        stem_verts_grid.append(ring)

    for i in range(stem_rings):
        r1 = stem_verts_grid[i]
        r2 = stem_verts_grid[i+1]
        for s in range(stem_segments):
            s_next = (s + 1) % stem_segments
            f = bm.faces.new((r1[s], r1[s_next], r2[s_next], r2[s]))
            f.material_index = 0

    # Stem annulus skirt
    skirt_idx = int(stem_rings * 0.72)
    skirt_spine_x = bx + tx * (0.72 ** 1.4)
    skirt_spine_y = by + ty * (0.72 ** 1.4)
    skirt_spine_z = bz + stem_h * 0.72

    skirt_outer_ring = []
    for s in range(stem_segments):
        angle = s * (2 * math.pi / stem_segments)
        skirt_r = stem_r_base * 0.6 + 0.09 + 0.01 * math.sin(angle * 4)
        vx = skirt_spine_x + skirt_r * math.cos(angle)
        vy = skirt_spine_y + skirt_r * math.sin(angle)
        vz = skirt_spine_z - 0.05
        skirt_outer_ring.append(bm.verts.new((vx, vy, vz)))

    skirt_stem_ring = stem_verts_grid[skirt_idx]
    for s in range(stem_segments):
        s_next = (s + 1) % stem_segments
        f = bm.faces.new((skirt_stem_ring[s], skirt_stem_ring[s_next], skirt_outer_ring[s_next], skirt_outer_ring[s]))
        f.material_index = 0

    # CAP
    cap_center_x = bx + tx
    cap_center_y = by + ty
    cap_base_z = bz + stem_h

    cap_rings = 9
    cap_segments = 32

    # Cap Top Surface
    cap_top_center = bm.verts.new((cap_center_x, cap_center_y, cap_base_z + cap_h + umbo_h))
    cap_top_grid = []

    for r_i in range(1, cap_rings + 1):
        u = r_i / cap_rings
        r = cap_r * u
        umbo = umbo_h * math.exp(-(u / 0.25)**2)
        dome_z = cap_h * (1.0 - u**1.7) + umbo

        ring = []
        for s in range(cap_segments):
            angle = s * (2 * math.pi / cap_segments)
            rim_wave = 0.035 * cap_h * math.sin(angle * 5 + seed) * (u**2)
            vx = cap_center_x + r * math.cos(angle)
            vy = cap_center_y + r * math.sin(angle)
            vz = cap_base_z + dome_z + rim_wave
            ring.append(bm.verts.new((vx, vy, vz)))
        cap_top_grid.append(ring)

    for s in range(cap_segments):
        s_next = (s + 1) % cap_segments
        f = bm.faces.new((cap_top_center, cap_top_grid[0][s], cap_top_grid[0][s_next]))
        f.material_index = 1

    for r_i in range(len(cap_top_grid) - 1):
        r1 = cap_top_grid[r_i]
        r2 = cap_top_grid[r_i + 1]
        for s in range(cap_segments):
            s_next = (s + 1) % cap_segments
            f = bm.faces.new((r1[s], r2[s], r2[s_next], r1[s_next]))
            f.material_index = 1

    # Cap Bottom Surface (Ceiling)
    cap_bot_center = bm.verts.new((cap_center_x, cap_center_y, cap_base_z + cap_h * 0.70 - 0.02))
    cap_bot_grid = []

    for r_i in range(1, cap_rings + 1):
        u = r_i / cap_rings
        r = cap_r * u
        ceiling_z = cap_h * (1.0 - u**1.5) * 0.72 - 0.02
        ring = []
        for s in range(cap_segments):
            angle = s * (2 * math.pi / cap_segments)
            rim_wave = 0.035 * cap_h * math.sin(angle * 5 + seed) * (u**2)
            vx = cap_center_x + (r - 0.015 * u) * math.cos(angle)
            vy = cap_center_y + (r - 0.015 * u) * math.sin(angle)
            vz = cap_base_z + ceiling_z + rim_wave
            ring.append(bm.verts.new((vx, vy, vz)))
        cap_bot_grid.append(ring)

    for s in range(cap_segments):
        s_next = (s + 1) % cap_segments
        f = bm.faces.new((cap_bot_center, cap_bot_grid[0][s_next], cap_bot_grid[0][s]))
        f.material_index = 1

    for r_i in range(len(cap_bot_grid) - 1):
        r1 = cap_bot_grid[r_i]
        r2 = cap_bot_grid[r_i + 1]
        for s in range(cap_segments):
            s_next = (s + 1) % cap_segments
            f = bm.faces.new((r1[s], r1[s_next], r2[s_next], r2[s]))
            f.material_index = 1

    # Bridge Cap Top & Bottom Rim
    top_rim = cap_top_grid[-1]
    bot_rim = cap_bot_grid[-1]
    for s in range(cap_segments):
        s_next = (s + 1) % cap_segments
        f = bm.faces.new((top_rim[s], top_rim[s_next], bot_rim[s_next], bot_rim[s]))
        f.material_index = 1

    # GILLS
    for g in range(num_gills):
        g_angle = g * (2 * math.pi / num_gills)
        is_half = (g % 2 == 1)

        r_start = (cap_r * 0.42) if is_half else (stem_r_top * 1.1)
        r_end = cap_r * 0.95

        cos_a = math.cos(g_angle)
        sin_a = math.sin(g_angle)

        u_start = r_start / cap_r
        z_top_start = cap_base_z + cap_h * (1.0 - u_start**1.5) * 0.72 - 0.02
        z_bot_start = z_top_start - (0.10 * cap_h * (1.0 - 0.4 * u_start))

        u_end = r_end / cap_r
        rim_wave_end = 0.035 * cap_h * math.sin(g_angle * 5 + seed)
        z_top_end = cap_base_z + cap_h * (1.0 - u_end**1.5) * 0.72 - 0.02 + rim_wave_end
        z_bot_end = z_top_end - 0.015 * cap_h

        v1 = bm.verts.new((cap_center_x + r_start * cos_a, cap_center_y + r_start * sin_a, z_top_start))
        v2 = bm.verts.new((cap_center_x + r_end * cos_a, cap_center_y + r_end * sin_a, z_top_end))
        v3 = bm.verts.new((cap_center_x + r_end * cos_a, cap_center_y + r_end * sin_a, z_bot_end))
        v4 = bm.verts.new((cap_center_x + r_start * cos_a, cap_center_y + r_start * sin_a, z_bot_start))

        f = bm.faces.new((v1, v2, v3, v4))
        f.material_index = 2

    # SPOTS
    for sp in range(num_spots):
        spot_r = math.sqrt(random.uniform(0.04, 0.82)) * cap_r
        spot_ang = random.uniform(0, math.pi * 2)
        u_sp = spot_r / cap_r

        spot_x = cap_center_x + spot_r * math.cos(spot_ang)
        spot_y = cap_center_y + spot_r * math.sin(spot_ang)

        umbo_sp = umbo_h * math.exp(-(u_sp / 0.25)**2)
        rim_wave_sp = 0.035 * cap_h * math.sin(spot_ang * 5 + seed) * (u_sp**2)
        spot_z = cap_base_z + cap_h * (1.0 - u_sp**1.7) + umbo_sp + rim_wave_sp + 0.004

        spot_size = random.uniform(0.025, 0.065) * cap_r
        sp_bm = bmesh.new()
        bmesh.ops.create_icosphere(sp_bm, subdivisions=1, radius=spot_size)
        for v in sp_bm.verts:
            v.co.z *= 0.35
            v.co += Vector((spot_x, spot_y, spot_z))

        v_map = {}
        for v in sp_bm.verts:
            v_map[v] = bm.verts.new(v.co)
        for f in sp_bm.faces:
            new_f = bm.faces.new([v_map[v] for v in f.verts])
            new_f.material_index = 3
        sp_bm.free()

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("MushroomMesh")
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new("Mushroom", mesh)
    if materials:
        for mat in materials:
            obj.data.materials.append(mat)

    bpy.context.collection.objects.link(obj)
    return obj


def setup_camera_and_lighting():
    # Camera at elevated 3/4 perspective view
    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = 45
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    cam_obj.location = (4.4, -4.8, 3.8)

    target_pos = Vector((0.0, 0.0, 0.75))
    direction = target_pos - cam_obj.location
    rot_quat = direction.to_track_quat('-Z', 'Y')
    cam_obj.rotation_euler = rot_quat.to_euler()

    bpy.context.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    # Main Key Light
    key_light_data = bpy.data.lights.new("KeyLight", type='SUN')
    key_light_data.energy = 3.2
    key_light_data.color = (1.0, 0.95, 0.90)
    key_light_obj = bpy.data.objects.new("KeyLight", key_light_data)
    key_light_obj.location = (3.5, -2.5, 5.0)
    key_light_obj.rotation_euler = (math.radians(45), math.radians(15), math.radians(30))
    bpy.context.collection.objects.link(key_light_obj)

    # Soft Fill Light
    fill_light_data = bpy.data.lights.new("FillLight", type='SUN')
    fill_light_data.energy = 1.2
    fill_light_data.color = (0.80, 0.85, 1.0)
    fill_light_obj = bpy.data.objects.new("FillLight", fill_light_data)
    fill_light_obj.rotation_euler = (math.radians(-35), math.radians(-30), math.radians(-110))
    bpy.context.collection.objects.link(fill_light_obj)


def main():
    clear_scene()

    # Create Materials
    mat_container = create_color_material("PastelPurpleContainer", (0.74, 0.64, 0.84, 1.0), roughness=0.30)
    mat_soil = create_color_material("SandySoil", (0.46, 0.36, 0.26, 1.0), roughness=0.92)

    mat_stem = create_color_material("MushroomStem", (0.92, 0.90, 0.84, 1.0), roughness=0.50)
    mat_cap = create_color_material("MushroomCap", (0.84, 0.44, 0.48, 1.0), roughness=0.38)
    mat_gills = create_color_material("MushroomGills", (0.86, 0.74, 0.70, 1.0), roughness=0.60)
    mat_spots = create_color_material("MushroomSpots", (0.96, 0.94, 0.88, 1.0), roughness=0.50)

    mushroom_mats = [mat_stem, mat_cap, mat_gills, mat_spots]

    # Build Container and Soil
    container_obj = create_container_mesh(mat_container)
    soil_obj = create_soil_mesh(mat_soil, container_inner_radius=1.85, base_z=0.38)
    soil_obj.parent = container_obj

    # Mushroom specs arrangement
    mushrooms_data = [
        # Main Hero Cluster (left foreground)
        {"pos": (-0.35, -0.20, 0.44), "stem_h": 1.45, "stem_r_base": 0.095, "stem_r_top": 0.050, "tilt": (0.16, 0.10),  "cap_r": 0.72, "cap_h": 0.32, "umbo_h": 0.08, "gills": 40, "spots": 15, "seed": 101},
        {"pos": (-0.75, -0.42, 0.44), "stem_h": 1.15, "stem_r_base": 0.075, "stem_r_top": 0.042, "tilt": (0.24, 0.14),  "cap_r": 0.55, "cap_h": 0.25, "umbo_h": 0.06, "gills": 32, "spots": 11, "seed": 102},
        {"pos": (-0.18, -0.48, 0.45), "stem_h": 0.65, "stem_r_base": 0.055, "stem_r_top": 0.035, "tilt": (-0.06, 0.12), "cap_r": 0.34, "cap_h": 0.17, "umbo_h": 0.04, "gills": 24, "spots": 7,  "seed": 103},

        # Right Cluster
        {"pos": (0.75, -0.15, 0.43),  "stem_h": 1.30, "stem_r_base": 0.085, "stem_r_top": 0.048, "tilt": (-0.18, 0.08), "cap_r": 0.64, "cap_h": 0.28, "umbo_h": 0.07, "gills": 36, "spots": 13, "seed": 104},
        {"pos": (1.10, 0.20, 0.41),   "stem_h": 0.92, "stem_r_base": 0.065, "stem_r_top": 0.038, "tilt": (-0.16, -0.12),"cap_r": 0.44, "cap_h": 0.21, "umbo_h": 0.05, "gills": 28, "spots": 9,  "seed": 105},
        {"pos": (0.50, -0.50, 0.44),  "stem_h": 0.52, "stem_r_base": 0.048, "stem_r_top": 0.030, "tilt": (0.05, 0.08),  "cap_r": 0.28, "cap_h": 0.14, "umbo_h": 0.03, "gills": 20, "spots": 5,  "seed": 106},

        # Back Cluster
        {"pos": (0.12, 0.65, 0.43),   "stem_h": 1.38, "stem_r_base": 0.080, "stem_r_top": 0.045, "tilt": (-0.08, -0.18),"cap_r": 0.58, "cap_h": 0.26, "umbo_h": 0.06, "gills": 36, "spots": 12, "seed": 107},
        {"pos": (-0.52, 0.52, 0.44),  "stem_h": 0.98, "stem_r_base": 0.068, "stem_r_top": 0.038, "tilt": (0.12, -0.14), "cap_r": 0.46, "cap_h": 0.22, "umbo_h": 0.05, "gills": 28, "spots": 10, "seed": 108},
        {"pos": (-0.22, 0.82, 0.43),  "stem_h": 0.45, "stem_r_base": 0.045, "stem_r_top": 0.028, "tilt": (0.02, -0.06), "cap_r": 0.23, "cap_h": 0.12, "umbo_h": 0.03, "gills": 18, "spots": 4,  "seed": 109}
    ]

    for m_data in mushrooms_data:
        m_obj = create_mushroom_mesh(
            pos=m_data["pos"],
            stem_h=m_data["stem_h"],
            stem_r_base=m_data["stem_r_base"],
            stem_r_top=m_data["stem_r_top"],
            tilt=m_data["tilt"],
            cap_r=m_data["cap_r"],
            cap_h=m_data["cap_h"],
            umbo_h=m_data["umbo_h"],
            num_gills=m_data["gills"],
            num_spots=m_data["spots"],
            seed=m_data["seed"],
            materials=mushroom_mats
        )
        m_obj.parent = container_obj

    setup_camera_and_lighting()

    bpy.context.view_layer.objects.active = container_obj
    container_obj.select_set(True)


main()
