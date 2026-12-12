import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

# -----------------------------------------------------------------------------
# Clean Scene Setup
# -----------------------------------------------------------------------------
def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

clear_scene()

# -----------------------------------------------------------------------------
# Materials Setup
# -----------------------------------------------------------------------------
def create_materials():
    # Pastel Lavender Ceramic Material
    mat_planter = bpy.data.materials.new(name="Pastel_Lavender_Ceramic")
    mat_planter.use_nodes = True
    nodes_p = mat_planter.node_tree.nodes
    bsdf_p = nodes_p.get("Principled BSDF")
    bsdf_p.inputs["Base Color"].default_value = (0.73, 0.68, 0.83, 1.0)
    bsdf_p.inputs["Roughness"].default_value = 0.32

    # Dark Rich Soil Material
    mat_soil = bpy.data.materials.new(name="Rich_Soil")
    mat_soil.use_nodes = True
    nodes_s = mat_soil.node_tree.nodes
    bsdf_s = nodes_s.get("Principled BSDF")
    bsdf_s.inputs["Base Color"].default_value = (0.11, 0.08, 0.06, 1.0)
    bsdf_s.inputs["Roughness"].default_value = 0.92

    # Leaf Material (Broad tropical green)
    mat_leaf = bpy.data.materials.new(name="Broad_Leaf_Green")
    mat_leaf.use_nodes = True
    nodes_l = mat_leaf.node_tree.nodes
    bsdf_l = nodes_l.get("Principled BSDF")
    bsdf_l.inputs["Base Color"].default_value = (0.07, 0.32, 0.10, 1.0)
    bsdf_l.inputs["Roughness"].default_value = 0.25

    return mat_planter, mat_soil, mat_leaf

mat_planter, mat_soil, mat_leaf = create_materials()

# -----------------------------------------------------------------------------
# Geometry Generation: Wide Shallow Planter
# -----------------------------------------------------------------------------
def create_planter():
    profile_points = [
        Vector((0.000, 0.00, 0.000)),
        Vector((0.220, 0.00, 0.000)),  # Base bottom
        Vector((0.240, 0.00, 0.015)),  # Foot ring outer corner
        Vector((0.230, 0.00, 0.030)),  # Inset transition
        Vector((0.440, 0.00, 0.120)),  # Soft lower bulge
        Vector((0.480, 0.00, 0.180)),  # Wide upper rim outer edge
        Vector((0.480, 0.00, 0.200)),  # Top lip outer radius
        Vector((0.465, 0.00, 0.205)),  # Top lip rounded crest
        Vector((0.450, 0.00, 0.200)),  # Inner lip top
        Vector((0.440, 0.00, 0.180)),  # Inner lip transition
        Vector((0.420, 0.00, 0.130)),  # Inner wall curve
        Vector((0.380, 0.00, 0.050)),  # Inner wall bottom radius
        Vector((0.000, 0.00, 0.045))   # Interior floor center
    ]

    bm = bmesh.new()
    verts = [bm.verts.new(p) for p in profile_points]
    edges = [bm.edges.new((verts[i], verts[i+1])) for i in range(len(verts)-1)]

    spin_res = 48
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

    mesh = bpy.data.meshes.new("Planter_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Planter", mesh)
    bpy.context.collection.objects.link(obj)

    for poly in mesh.polygons:
        poly.use_smooth = True

    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.render_levels = 2
    subsurf.levels = 2

    obj.data.materials.append(mat_planter)
    return obj

# -----------------------------------------------------------------------------
# Geometry Generation: Soil Bed
# -----------------------------------------------------------------------------
def create_soil():
    bm = bmesh.new()
    soil_radius = 0.435
    soil_height = 0.165
    segments = 36
    rings = 14

    center_v = bm.verts.new((0, 0, soil_height))
    prev_ring = [center_v]

    random.seed(42)

    for r in range(1, rings + 1):
        frac = r / rings
        curr_radius = frac * soil_radius
        curr_ring = []
        for s in range(segments):
            angle = (s / segments) * math.pi * 2
            r_noise = random.uniform(-0.004, 0.004) if r > 1 else 0.0
            x = math.cos(angle) * curr_radius
            y = math.sin(angle) * curr_radius
            z = soil_height + r_noise - (0.012 * (frac ** 2))
            curr_ring.append(bm.verts.new((x, y, z)))
        
        if r == 1:
            for s in range(segments):
                bm.faces.new([center_v, curr_ring[s], curr_ring[(s + 1) % segments]])
        else:
            for s in range(segments):
                v1 = prev_ring[s]
                v2 = prev_ring[(s + 1) % segments]
                v3 = curr_ring[(s + 1) % segments]
                v4 = curr_ring[s]
                bm.faces.new([v1, v2, v3, v4])
        prev_ring = curr_ring

    for v in bm.verts:
        if v != center_v:
            dist_center = math.sqrt(v.co.x**2 + v.co.y**2)
            if dist_center < soil_radius * 0.95:
                v.co.z += random.uniform(-0.003, 0.005)
                v.co.x += random.uniform(-0.002, 0.002)
                v.co.y += random.uniform(-0.002, 0.002)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Soil_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Soil", mesh)
    bpy.context.collection.objects.link(obj)

    for poly in mesh.polygons:
        poly.use_smooth = True

    obj.data.materials.append(mat_soil)
    return obj

# -----------------------------------------------------------------------------
# Geometry Generation: Upward-Growing Broad Leaf & Petiole
# -----------------------------------------------------------------------------
def build_leaf_mesh(
    blade_length=0.30,
    max_width=0.13,
    stem_length=0.18,
    stem_angle_deg=22.0,
    start_pitch_deg=45.0,
    end_pitch_deg=-5.0,
    tilt_fold=0.35
):
    bm = bmesh.new()

    # 1. Stem (Petiole) Path - Grows upward and outward
    stem_steps = 10
    stem_rad_base = 0.0065
    stem_rad_top = 0.004

    stem_angle_rad = math.radians(stem_angle_deg)
    stem_pts = []
    for s in range(stem_steps + 1):
        t = s / stem_steps
        curr_ang = stem_angle_rad * (t ** 0.85)
        sz = (t * stem_length) * math.cos(curr_ang)
        sy = (t * stem_length) * math.sin(curr_ang)
        stem_pts.append((sy, sz))

    # Construct stem cylinder mesh
    stem_rings = []
    c_steps = 8
    for s in range(stem_steps + 1):
        sy, sz = stem_pts[s]
        t = s / stem_steps
        r = stem_rad_base * (1.0 - t) + stem_rad_top * t

        ring = []
        for c in range(c_steps):
            ang = (c / c_steps) * math.pi * 2.0
            rx = math.cos(ang) * r
            ry = sy + math.sin(ang) * r * 0.3
            rz = sz + math.sin(ang) * r * 0.9
            ring.append(bm.verts.new((rx, ry, rz)))
        stem_rings.append(ring)

    for s in range(stem_steps):
        for c in range(c_steps):
            v1 = stem_rings[s][c]
            v2 = stem_rings[s][(c + 1) % c_steps]
            v3 = stem_rings[s + 1][(c + 1) % c_steps]
            v4 = stem_rings[s + 1][c]
            bm.faces.new([v1, v2, v3, v4])

    stem_tip_y, stem_tip_z = stem_pts[-1]

    # 2. Leaf Blade Trajectory (Upward reach + graceful arching tip)
    y_segments = 18
    x_segments = 8

    spine_pts = []
    curr_y = stem_tip_y
    curr_z = stem_tip_z
    step_len = blade_length / y_segments

    for i in range(y_segments + 1):
        v_frac = i / y_segments
        pitch_deg = start_pitch_deg * (1.0 - (v_frac ** 0.85)) + end_pitch_deg * (v_frac ** 0.85)
        pitch_rad = math.radians(pitch_deg)
        spine_pts.append(Vector((0.0, curr_y, curr_z)))
        curr_y += step_len * math.cos(pitch_rad)
        curr_z += step_len * math.sin(pitch_rad)

    # 3. Leaf Blade Surfaces
    grid_verts = []
    for i in range(y_segments + 1):
        v_frac = i / y_segments

        # Broad leaf width profile with smooth taper
        if v_frac < 0.25:
            w_factor = (v_frac / 0.25) ** 0.65
        else:
            w_factor = math.cos(((v_frac - 0.25) / 0.75) * (math.pi / 2.0)) ** 0.75

        curr_width = max_width * w_factor
        spine_pt = spine_pts[i]

        row = []
        for j in range(x_segments + 1):
            u_frac = (j / x_segments) - 0.5
            x_pos = u_frac * curr_width

            # Cupped V-shape transverse fold
            v_fold = (abs(u_frac) ** 1.2) * curr_width * tilt_fold

            # Subtle organic edge ripples
            edge_dist = abs(u_frac) * 2.0
            ripple = math.sin(v_frac * math.pi * 5.0 + u_frac * 4.0) * 0.002 * (edge_dist ** 2)

            y_pos = spine_pt.y
            z_pos = spine_pt.z + v_fold + ripple

            vert = bm.verts.new((x_pos, y_pos, z_pos))
            row.append(vert)
        grid_verts.append(row)

    for i in range(y_segments):
        for j in range(x_segments):
            v1 = grid_verts[i][j]
            v2 = grid_verts[i][j + 1]
            v3 = grid_verts[i + 1][j + 1]
            v4 = grid_verts[i + 1][v4_idx := j]
            bm.faces.new([v1, v2, v3, v4])

    # 4. Underneath Central Midrib Ridge
    midrib_verts = []
    for i in range(y_segments + 1):
        center_v = grid_verts[i][x_segments // 2]
        v_frac = i / y_segments
        rib_thick = (1.0 - v_frac * 0.7) * 0.005
        rib_v = bm.verts.new((center_v.co.x, center_v.co.y, center_v.co.z - rib_thick))
        midrib_verts.append(rib_v)

    for i in range(y_segments):
        v_top1 = grid_verts[i][x_segments // 2]
        v_top2 = grid_verts[i + 1][x_segments // 2]
        v_bot1 = midrib_verts[i]
        v_bot2 = midrib_verts[i + 1]
        bm.faces.new([v_top1, v_top2, v_bot2, v_bot1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Leaf_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Leaf", mesh)
    for poly in mesh.polygons:
        poly.use_smooth = True

    obj.data.materials.append(mat_leaf)
    return obj

# -----------------------------------------------------------------------------
# Plant Assembly & Organic Clustering
# -----------------------------------------------------------------------------
def create_full_plant():
    plant_container = bpy.data.objects.new("Live_Plant_Foliage", None)
    bpy.context.collection.objects.link(plant_container)
    plant_container.location = (0, 0, 0.155)  # Roots grounded on soil surface

    random.seed(2025)

    # Layered foliage structure (Outer large arching leaves -> Inner young upright shoots)
    layers = [
        # Layer 1: Outer arching broad leaves
        {
            "count": 10,
            "blade_len": (0.28, 0.35),
            "width": (0.13, 0.16),
            "stem_len": (0.16, 0.22),
            "stem_angle": (20, 30),
            "start_pitch": (35, 45),
            "end_pitch": (-10, 0),
            "radius": (0.04, 0.08)
        },
        # Layer 2: Middle filling leaves
        {
            "count": 10,
            "blade_len": (0.24, 0.30),
            "width": (0.10, 0.13),
            "stem_len": (0.12, 0.17),
            "stem_angle": (14, 24),
            "start_pitch": (45, 55),
            "end_pitch": (0, 10),
            "radius": (0.02, 0.05)
        },
        # Layer 3: Inner upright leaves
        {
            "count": 8,
            "blade_len": (0.18, 0.24),
            "width": (0.08, 0.11),
            "stem_len": (0.09, 0.13),
            "stem_angle": (8, 16),
            "start_pitch": (55, 68),
            "end_pitch": (15, 30),
            "radius": (0.01, 0.03)
        },
        # Layer 4: Central young shoots
        {
            "count": 4,
            "blade_len": (0.12, 0.17),
            "width": (0.05, 0.08),
            "stem_len": (0.06, 0.09),
            "stem_angle": (3, 10),
            "start_pitch": (68, 78),
            "end_pitch": (35, 50),
            "radius": (0.00, 0.015)
        }
    ]

    golden_angle = 137.508 * (math.pi / 180.0)
    leaf_index = 0

    for layer in layers:
        for i in range(layer["count"]):
            bl_len = random.uniform(*layer["blade_len"])
            w_val = random.uniform(*layer["width"])
            st_len = random.uniform(*layer["stem_len"])
            st_ang = random.uniform(*layer["stem_angle"])
            sp_pitch = random.uniform(*layer["start_pitch"])
            ep_pitch = random.uniform(*layer["end_pitch"])

            leaf_obj = build_leaf_mesh(
                blade_length=bl_len,
                max_width=w_val,
                stem_length=st_len,
                stem_angle_deg=st_ang,
                start_pitch_deg=sp_pitch,
                end_pitch_deg=ep_pitch,
                tilt_fold=random.uniform(0.28, 0.40)
            )

            # Natural spiral distribution originating strictly inside soil bed
            azimuth = leaf_index * golden_angle + random.uniform(-0.1, 0.1)
            rad = random.uniform(*layer["radius"])

            loc_x = math.cos(azimuth) * rad
            loc_y = math.sin(azimuth) * rad
            loc_z = random.uniform(-0.003, 0.003)

            leaf_obj.location = Vector((loc_x, loc_y, loc_z))

            # Orient leaf pointing outward along radial direction
            yaw = azimuth - (math.pi / 2.0)
            pitch_offset = math.radians(random.uniform(-4, 4))
            roll_offset = math.radians(random.uniform(-10, 10))

            leaf_obj.rotation_euler = Euler((pitch_offset, roll_offset, yaw), 'XYZ')
            leaf_obj.parent = plant_container

            bpy.context.collection.objects.link(leaf_obj)
            leaf_index += 1

    return plant_container

# -----------------------------------------------------------------------------
# Construct Scene Geometry
# -----------------------------------------------------------------------------
planter_obj = create_planter()
soil_obj = create_soil()
plant_group = create_full_plant()

# Select planter as active object
bpy.ops.object.select_all(action='DESELECT')
planter_obj.select_set(True)
bpy.context.view_layer.objects.active = planter_obj
