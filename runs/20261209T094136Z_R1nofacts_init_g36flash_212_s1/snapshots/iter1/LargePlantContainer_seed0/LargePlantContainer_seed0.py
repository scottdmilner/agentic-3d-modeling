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
    bsdf_p.inputs["Base Color"].default_value = (0.75, 0.70, 0.85, 1.0)
    bsdf_p.inputs["Roughness"].default_value = 0.28

    # Dark Rich Organic Soil Material
    mat_soil = bpy.data.materials.new(name="Rich_Soil")
    mat_soil.use_nodes = True
    nodes_s = mat_soil.node_tree.nodes
    bsdf_s = nodes_s.get("Principled BSDF")
    bsdf_s.inputs["Base Color"].default_value = (0.10, 0.07, 0.05, 1.0)
    bsdf_s.inputs["Roughness"].default_value = 0.95

    # Lush Tropical Broad Leaf Material
    mat_leaf = bpy.data.materials.new(name="Broad_Leaf_Green")
    mat_leaf.use_nodes = True
    nodes_l = mat_leaf.node_tree.nodes
    bsdf_l = nodes_l.get("Principled BSDF")
    bsdf_l.inputs["Base Color"].default_value = (0.07, 0.32, 0.10, 1.0)
    bsdf_l.inputs["Roughness"].default_value = 0.22

    return mat_planter, mat_soil, mat_leaf

mat_planter, mat_soil, mat_leaf = create_materials()

# -----------------------------------------------------------------------------
# Geometry Generation: Wide Shallow Planter (Resting flat on z=0)
# -----------------------------------------------------------------------------
def create_planter():
    # Profile curve defining a stable wide bowl with a flat base on z=0
    profile_points = [
        Vector((0.00, 0.00, 0.00)),   # Center base on floor (z=0)
        Vector((0.24, 0.00, 0.00)),   # Flat base contact ring
        Vector((0.27, 0.00, 0.015)),  # Lower chamfer / foot curve
        Vector((0.38, 0.00, 0.07)),   # Wide shallow wall belly
        Vector((0.46, 0.00, 0.13)),   # Upper wall expanding outward
        Vector((0.48, 0.00, 0.165)),  # Outer lip lower curve
        Vector((0.475, 0.00, 0.180)), # Rounded outer top edge
        Vector((0.450, 0.00, 0.180)), # Inner rim crest
        Vector((0.435, 0.00, 0.160)), # Inner wall top edge
        Vector((0.410, 0.00, 0.11)),  # Inner sloping wall
        Vector((0.360, 0.00, 0.045)), # Interior bottom transition
        Vector((0.00, 0.00, 0.040))   # Interior floor center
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

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0008)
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
    soil_radius = 0.43
    soil_height = 0.155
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
            r_noise = random.uniform(-0.003, 0.004) if r > 1 else 0.0
            mound = 0.010 * (1.0 - (frac ** 1.8))
            x = math.cos(angle) * curr_radius
            y = math.sin(angle) * curr_radius
            z = soil_height + mound + r_noise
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

    # Soil texture displacement
    for v in bm.verts:
        if v != center_v:
            dist = math.sqrt(v.co.x**2 + v.co.y**2)
            if dist < soil_radius * 0.92:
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
# Geometry Generation: Upward-Growing Petiole & Broad Leaf Mesh
# -----------------------------------------------------------------------------
def build_leaf_mesh(petiole_len=0.20, petiole_angle=50.0, leaf_len=0.32, leaf_width=0.13, leaf_droop=0.04, v_fold=0.32):
    bm = bmesh.new()

    # 1. Petiole (Stem Tube) - Grows UP and OUTWARD from soil origin
    stem_steps = 10
    stem_sides = 8
    r_base = 0.007
    
    stem_rings = []
    pet_rad = math.radians(petiole_angle)
    dir_y = math.cos(pet_rad)
    dir_z = math.sin(pet_rad)

    for s in range(stem_steps + 1):
        t = s / stem_steps
        py = t * petiole_len * dir_y
        pz = t * petiole_len * dir_z + (t**1.4) * 0.018
        r = r_base * (1.0 - t * 0.4)

        ring = []
        for c in range(stem_sides):
            ang = (c / stem_sides) * math.pi * 2
            rx = math.cos(ang) * r
            ry = py - math.sin(ang) * r * dir_z * 0.5
            rz = pz + math.sin(ang) * r * dir_y * 0.5
            ring.append(bm.verts.new((rx, ry, rz)))
        stem_rings.append(ring)

    for s in range(stem_steps):
        for c in range(stem_sides):
            v1 = stem_rings[s][c]
            v2 = stem_rings[s][(c + 1) % stem_sides]
            v3 = stem_rings[s + 1][(c + 1) % stem_sides]
            v4 = stem_rings[s + 1][c]
            bm.faces.new([v1, v2, v3, v4])

    bm.faces.new(stem_rings[0])

    p_end_y = petiole_len * dir_y
    p_end_z = petiole_len * dir_z + 0.018

    # 2. Broad Leaf Blade Generation
    y_segments = 16
    x_segments = 8
    grid_verts = []

    for i in range(y_segments + 1):
        v = i / y_segments

        # Smooth angle transition from stem elevation to gentle outward/downward curve
        curr_angle = pet_rad * (1.0 - v * 0.70) - (v * 0.20)
        blade_dist = v * leaf_len
        
        by = p_end_y + blade_dist * math.cos(curr_angle)
        bz = p_end_z + blade_dist * math.sin(curr_angle) - (v ** 1.8) * leaf_droop

        # Leaf broad envelope tapering at base and tip
        if v < 0.12:
            w_factor = (v / 0.12) ** 0.75
        else:
            w_factor = math.sin((1.0 - (v - 0.12) / 0.88) * (math.pi / 2)) ** 0.65

        width = leaf_width * w_factor

        row = []
        for j in range(x_segments + 1):
            u = (j / x_segments) - 0.5
            bx = u * width
            z_v = abs(u) * width * v_fold
            ripple = math.sin(v * math.pi * 4.0 + u * 6.0) * 0.002 * (abs(u) * 2.0)

            vert = bm.verts.new((bx, by, bz + z_v + ripple))
            row.append(vert)
        grid_verts.append(row)

    for i in range(y_segments):
        for j in range(x_segments):
            v1 = grid_verts[i][j]
            v2 = grid_verts[i][j + 1]
            v3 = grid_verts[i + 1][j + 1]
            v4 = grid_verts[i + 1][j]
            bm.faces.new([v1, v2, v3, v4])

    # 3. Leaf Midrib Ridge Underneath
    midrib_verts = []
    for i in range(y_segments + 1):
        center_v = grid_verts[i][x_segments // 2]
        v = i / y_segments
        thick = (1.0 - v * 0.75) * 0.005
        m_v = bm.verts.new((center_v.co.x, center_v.co.y, center_v.co.z - thick))
        midrib_verts.append(m_v)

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
# Plant Assembly & Organic Leaf Clustering
# -----------------------------------------------------------------------------
def create_full_plant():
    plant_container = bpy.data.objects.new("Live_Plant_Foliage", None)
    bpy.context.collection.objects.link(plant_container)
    plant_container.location = (0, 0, 0.155) # Plant originates inside soil bed

    random.seed(2025)

    # Concentric foliage layers from outer arching leaves to inner young leaves
    leaf_layers = [
        # (count, petiole_len_range, petiole_angle_range, leaf_len_range, leaf_width_range, droop_range)
        (10, (0.20, 0.26), (32, 45), (0.32, 0.40), (0.13, 0.16), (0.04, 0.07)),
        (9,  (0.16, 0.22), (45, 58), (0.26, 0.34), (0.11, 0.14), (0.03, 0.05)),
        (7,  (0.12, 0.17), (58, 72), (0.20, 0.27), (0.08, 0.11), (0.02, 0.04)),
        (5,  (0.08, 0.12), (72, 85), (0.14, 0.20), (0.06, 0.08), (0.01, 0.02)),
    ]

    leaf_index = 0
    golden_angle = 137.508 * (math.pi / 180.0)

    for count, pet_r, ang_r, len_r, wid_r, droop_r in leaf_layers:
        for i in range(count):
            pet_len = random.uniform(*pet_r)
            pet_ang = random.uniform(*ang_r)
            leaf_len = random.uniform(*len_r)
            leaf_wid = random.uniform(*wid_r)
            droop = random.uniform(*droop_r)

            leaf_obj = build_leaf_mesh(
                petiole_len=pet_len,
                petiole_angle=pet_ang,
                leaf_len=leaf_len,
                leaf_width=leaf_wid,
                leaf_droop=droop,
                v_fold=random.uniform(0.28, 0.36)
            )

            # Spiral positioning around central axis
            angle = leaf_index * golden_angle + random.uniform(-0.12, 0.12)
            radius_offset = random.uniform(0.01, 0.05)

            loc_x = math.cos(angle) * radius_offset
            loc_y = math.sin(angle) * radius_offset
            loc_z = random.uniform(-0.004, 0.004)

            leaf_obj.location = Vector((loc_x, loc_y, loc_z))

            # Orient leaf pointing radially outward
            yaw = angle - (math.pi / 2)
            roll = math.radians(random.uniform(-10, 10))
            pitch = math.radians(random.uniform(-5, 5))

            leaf_obj.rotation_euler = Euler((pitch, roll, yaw), 'XYZ')
            leaf_obj.parent = plant_container

            bpy.context.collection.objects.link(leaf_obj)
            leaf_index += 1

    return plant_container

# -----------------------------------------------------------------------------
# Construct Complete Scene Geometry
# -----------------------------------------------------------------------------
planter_obj = create_planter()
soil_obj = create_soil()
plant_group = create_full_plant()

# Select planter as active object
bpy.ops.object.select_all(action='DESELECT')
planter_obj.select_set(True)
bpy.context.view_layer.objects.active = planter_obj
