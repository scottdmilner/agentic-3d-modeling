import bpy
import bmesh
import math
import random
from mathutils import Vector, Euler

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
    bsdf_p.inputs["Base Color"].default_value = (0.75, 0.70, 0.85, 1.0)
    bsdf_p.inputs["Roughness"].default_value = 0.28

    # Dark Rich Soil Material
    mat_soil = bpy.data.materials.new(name="Rich_Soil")
    mat_soil.use_nodes = True
    nodes_s = mat_soil.node_tree.nodes
    bsdf_s = nodes_s.get("Principled BSDF")
    bsdf_s.inputs["Base Color"].default_value = (0.10, 0.08, 0.06, 1.0)
    bsdf_s.inputs["Roughness"].default_value = 0.90

    # Leaf Material (Broad vibrant tropical green)
    mat_leaf = bpy.data.materials.new(name="Broad_Leaf_Green")
    mat_leaf.use_nodes = True
    nodes_l = mat_leaf.node_tree.nodes
    bsdf_l = nodes_l.get("Principled BSDF")
    bsdf_l.inputs["Base Color"].default_value = (0.05, 0.28, 0.08, 1.0)
    bsdf_l.inputs["Roughness"].default_value = 0.22

    # Stem Material
    mat_stem = bpy.data.materials.new(name="Stem_Green")
    mat_stem.use_nodes = True
    nodes_st = mat_stem.node_tree.nodes
    bsdf_st = nodes_st.get("Principled BSDF")
    bsdf_st.inputs["Base Color"].default_value = (0.08, 0.32, 0.09, 1.0)
    bsdf_st.inputs["Roughness"].default_value = 0.30

    return mat_planter, mat_soil, mat_leaf, mat_stem

mat_planter, mat_soil, mat_leaf, mat_stem = create_materials()

# -----------------------------------------------------------------------------
# Geometry Generation: Wide Shallow Planter
# -----------------------------------------------------------------------------
def create_planter():
    # Profile curve points for a wide shallow ceramic bowl with foot ring and rounded lip
    profile_points = [
        Vector((0.000, 0.00, 0.000)),
        Vector((0.200, 0.00, 0.000)),  # Base inner
        Vector((0.215, 0.00, 0.012)),  # Foot ring outer corner
        Vector((0.225, 0.00, 0.025)),  # Inset transition
        Vector((0.400, 0.00, 0.110)),  # Broad shallow body wall
        Vector((0.440, 0.00, 0.170)),  # Wide upper flare
        Vector((0.445, 0.00, 0.188)),  # Outer rim edge
        Vector((0.435, 0.00, 0.195)),  # Soft top lip crest
        Vector((0.420, 0.00, 0.188)),  # Inner rim lip
        Vector((0.400, 0.00, 0.165)),  # Interior wall ledge
        Vector((0.370, 0.00, 0.060)),  # Inner sloping wall
        Vector((0.000, 0.00, 0.045))   # Center bottom interior
    ]

    bm = bmesh.new()
    verts = [bm.verts.new(p) for p in profile_points]
    edges = [bm.edges.new((verts[i], verts[i+1])) for i in range(len(verts)-1)]

    # Spin profile around Z-axis
    bmesh.ops.spin(
        bm,
        geom=verts + edges,
        angle=math.pi * 2,
        steps=48,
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
    soil_radius = 0.395
    soil_height = 0.160
    segments = 32
    rings = 10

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
            if dist_center < soil_radius * 0.90:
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
# Geometry Generation: Upward-Spreading Leaf & Stem
# -----------------------------------------------------------------------------
def build_leaf_mesh(length=0.32, max_width=0.12, stem_length=0.22, 
                    stem_angle_deg=60.0, tip_angle_deg=-10.0, tilt_fold=0.35):
    bm = bmesh.new()

    # 1. Build Petiole (Stem) curving upwards
    stem_steps = 10
    c_steps = 8
    stem_rad_base = 0.007
    stem_rad_top = 0.0045

    stem_rings = []
    cur_y = 0.0
    cur_z = 0.0
    ds_stem = stem_length / stem_steps

    for s in range(stem_steps + 1):
        t = s / stem_steps
        # Stem starts near vertical and curves to stem_angle_deg
        ang_deg = 82.0 - (82.0 - stem_angle_deg) * (t ** 0.85)
        ang_rad = math.radians(ang_deg)

        if s > 0:
            cur_y += math.cos(ang_rad) * ds_stem
            cur_z += math.sin(ang_rad) * ds_stem

        r = stem_rad_base * (1.0 - t) + stem_rad_top * t

        ring = []
        for c in range(c_steps):
            c_ang = (c / c_steps) * math.pi * 2
            cos_c = math.cos(c_ang)
            sin_c = math.sin(c_ang)

            vx = cos_c * r
            vy = cur_y - sin_c * r * math.sin(ang_rad)
            vz = cur_z + sin_c * r * math.cos(ang_rad)

            ring.append(bm.verts.new((vx, vy, vz)))
        stem_rings.append(ring)

    for s in range(stem_steps):
        for c in range(c_steps):
            v1 = stem_rings[s][c]
            v2 = stem_rings[s][(c + 1) % c_steps]
            v3 = stem_rings[s + 1][(c + 1) % c_steps]
            v4 = stem_rings[s + 1][c]
            bm.faces.new([v1, v2, v3, v4])

    bm.faces.new(stem_rings[0])

    # 2. Build Leaf Blade from Stem Tip (cur_y, cur_z)
    y_segments = 20
    x_segments = 8
    ds_blade = length / y_segments

    blade_spine = []
    b_y = cur_y
    b_z = cur_z

    for i in range(y_segments + 1):
        v_frac = i / y_segments
        ang_deg = stem_angle_deg + (tip_angle_deg - stem_angle_deg) * (v_frac ** 0.85)
        ang_rad = math.radians(ang_deg)

        if i > 0:
            b_y += math.cos(ang_rad) * ds_blade
            b_z += math.sin(ang_rad) * ds_blade

        blade_spine.append((b_y, b_z, ang_rad))

    grid_verts = []
    for i in range(y_segments + 1):
        v_frac = i / y_segments
        sp_y, sp_z, ang_rad = blade_spine[i]

        if v_frac < 0.12:
            w_factor = (v_frac / 0.12) ** 0.6
        else:
            w_factor = math.sin(((1.0 - v_frac) / 0.88) * (math.pi / 2)) ** 0.75

        curr_width = max_width * w_factor

        row = []
        for j in range(x_segments + 1):
            u_frac = (j / x_segments) - 0.5
            x_pos = u_frac * curr_width

            v_lift = abs(u_frac) * curr_width * tilt_fold
            edge_wave = math.sin(v_frac * math.pi * 5.0 + abs(u_frac) * 4.0) * 0.0025 * ((abs(u_frac) * 2.0) ** 2)

            vy = sp_y - (v_lift + edge_wave) * math.sin(ang_rad)
            vz = sp_z + (v_lift + edge_wave) * math.cos(ang_rad)

            vert = bm.verts.new((x_pos, vy, vz))
            row.append(vert)
        grid_verts.append(row)

    for i in range(y_segments):
        for j in range(x_segments):
            v1 = grid_verts[i][j]
            v2 = grid_verts[i][j + 1]
            v3 = grid_verts[i + 1][j + 1]
            v4 = grid_verts[i + 1][j]
            bm.faces.new([v1, v2, v3, v4])

    # 3. Add Midrib Ridge Underneath Blade Spine
    midrib_verts = []
    center_idx = x_segments // 2
    for i in range(y_segments + 1):
        v_frac = i / y_segments
        sp_y, sp_z, ang_rad = blade_spine[i]
        thick = (1.0 - v_frac * 0.75) * 0.005

        m_y = sp_y + thick * math.sin(ang_rad)
        m_z = sp_z - thick * math.cos(ang_rad)
        midrib_verts.append(bm.verts.new((0.0, m_y, m_z)))

    for i in range(y_segments):
        v_top1 = grid_verts[i][center_idx]
        v_top2 = grid_verts[i + 1][center_idx]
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
    plant_container.location = (0, 0, 0.155)  # Stem bases firmly set in top soil surface

    random.seed(108)

    # Layers defined from outer spreading leaves to inner vertical growth:
    # (count, stem_len_range, blade_len_range, width_range, stem_ang_range, tip_ang_range, dist_from_center)
    leaf_layers = [
        # Outer spreading ring (gracefully reaching outward and slightly drooping at tip, remaining well above ground)
        (10, (0.18, 0.24), (0.28, 0.35), (0.12, 0.15), (42, 52), (-15, -25), (0.04, 0.12)),
        # Mid-level full ring
        (10, (0.22, 0.28), (0.25, 0.32), (0.10, 0.13), (55, 65), (-5, -15),  (0.02, 0.08)),
        # Upper inner ring
        (7,  (0.20, 0.26), (0.20, 0.26), (0.08, 0.11), (68, 78), (10, -5),   (0.01, 0.05)),
        # Central young shoots
        (5,  (0.14, 0.20), (0.14, 0.20), (0.05, 0.08), (78, 86), (30, 15),   (0.00, 0.03)),
    ]

    golden_angle = 137.508 * (math.pi / 180.0)
    leaf_index = 0

    for count, stem_r, blade_r, wid_r, stem_ang_r, tip_ang_r, dist_r in leaf_layers:
        for i in range(count):
            stem_len = random.uniform(*stem_r)
            blade_len = random.uniform(*blade_r)
            blade_wid = random.uniform(*wid_r)
            stem_ang = random.uniform(*stem_ang_r)
            tip_ang = random.uniform(*tip_ang_r)

            leaf_obj = build_leaf_mesh(
                length=blade_len,
                max_width=blade_wid,
                stem_length=stem_len,
                stem_angle_deg=stem_ang,
                tip_angle_deg=tip_ang,
                tilt_fold=random.uniform(0.30, 0.42)
            )

            # Natural spiral placement around soil center
            angle = leaf_index * golden_angle + random.uniform(-0.12, 0.12)
            dist = random.uniform(*dist_r)

            loc_x = math.cos(angle) * dist
            loc_y = math.sin(angle) * dist
            loc_z = random.uniform(-0.002, 0.005)

            leaf_obj.location = Vector((loc_x, loc_y, loc_z))

            # Orient leaf pointing radially outward
            yaw = angle - (math.pi / 2)
            roll = math.radians(random.uniform(-8, 8))
            pitch = math.radians(random.uniform(-3, 3))

            leaf_obj.rotation_euler = Euler((pitch, roll, yaw), 'XYZ')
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

# Make planter active object
bpy.ops.object.select_all(action='DESELECT')
planter_obj.select_set(True)
bpy.context.view_layer.objects.active = planter_obj
