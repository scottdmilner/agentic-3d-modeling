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
# Materials
# -----------------------------------------------------------------------------
def create_materials():
    # Pastel Lavender Ceramic
    mat_planter = bpy.data.materials.new(name="Pastel_Lavender_Ceramic")
    mat_planter.use_nodes = True
    nodes = mat_planter.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.68, 0.58, 0.82, 1.0) # Vivid pastel lavender
    bsdf.inputs["Roughness"].default_value = 0.35

    # Rich Dark Soil
    mat_soil = bpy.data.materials.new(name="Rich_Soil")
    mat_soil.use_nodes = True
    nodes = mat_soil.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.08, 0.05, 0.03, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.95

    # Lush Broad Leaf Green
    mat_leaf = bpy.data.materials.new(name="Broad_Leaf_Green")
    mat_leaf.use_nodes = True
    nodes = mat_leaf.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.04, 0.35, 0.08, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.28

    # Petiole / Stem Green
    mat_stem = bpy.data.materials.new(name="Stem_Green")
    mat_stem.use_nodes = True
    nodes = mat_stem.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.08, 0.40, 0.10, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.40

    return mat_planter, mat_soil, mat_leaf, mat_stem

mat_planter, mat_soil, mat_leaf, mat_stem = create_materials()

# -----------------------------------------------------------------------------
# 1. Wide Shallow Planter Container
# -----------------------------------------------------------------------------
def create_planter():
    # Profile curve for wide shallow planter bowl
    # (x radius, z height)
    profile = [
        (0.00, 0.00),
        (0.25, 0.00),   # Foot base
        (0.26, 0.015),  # Foot rim
        (0.48, 0.08),   # Wide shallow wall flare
        (0.55, 0.16),   # Upper wide lip outer curve
        (0.55, 0.18),   # Top lip height
        (0.53, 0.185),  # Lip top radius
        (0.50, 0.175),  # Inner lip rim
        (0.48, 0.14),   # Inner wall curve top
        (0.35, 0.05),   # Inner wall curve bottom
        (0.00, 0.04)    # Interior floor center
    ]

    bm = bmesh.new()
    verts = [bm.verts.new((p[0], 0, p[1])) for p in profile]
    edges = [bm.edges.new((verts[i], verts[i+1])) for i in range(len(verts)-1)]

    # Spin to create bowl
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
# 2. Soil Surface Fill
# -----------------------------------------------------------------------------
def create_soil():
    bm = bmesh.new()
    soil_radius = 0.49
    soil_z = 0.155
    rings = 10
    segments = 32

    center_v = bm.verts.new((0, 0, soil_z))
    prev_ring = [center_v]

    random.seed(1234)

    for r in range(1, rings + 1):
        frac = r / rings
        curr_rad = frac * soil_radius
        curr_ring = []
        for s in range(segments):
            angle = (s / segments) * math.pi * 2
            # Subtle soil mounds
            bump = random.uniform(-0.005, 0.005) if r > 1 else 0
            x = math.cos(angle) * curr_rad
            y = math.sin(angle) * curr_rad
            z = soil_z + bump - (0.012 * (frac ** 2)) # slightly lower towards center
            curr_ring.append(bm.verts.new((x, y, z)))

        if r == 1:
            for s in range(segments):
                bm.faces.new([center_v, curr_ring[s], curr_ring[(s + 1) % segments]])
        else:
            for s in range(segments):
                bm.faces.new([
                    prev_ring[s],
                    prev_ring[(s + 1) % segments],
                    curr_ring[(s + 1) % segments],
                    curr_ring[s]
                ])
        prev_ring = curr_ring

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
# 3. Broad Leaf Mesh Construction
# -----------------------------------------------------------------------------
def build_broad_leaf(leaf_length=0.42, leaf_width=0.20, petiole_len=0.25, arch=0.25):
    bm = bmesh.new()

    rows = 16
    cols = 8

    grid_verts = []

    # Create Petiole Stem Vertices
    p_steps = 8
    p_radius = 0.007
    petiole_top_v = None

    p_rings = []
    for i in range(p_steps + 1):
        t = i / p_steps
        # Stem curves slightly outwards
        py = t * petiole_len
        pz = (t ** 1.3) * (petiole_len * 0.35)
        pr = p_radius * (1.0 - t * 0.35)

        ring = []
        for c in range(6):
            ang = (c / 6.0) * math.pi * 2
            rx = math.cos(ang) * pr
            rz = pz + math.sin(ang) * pr
            ring.append(bm.verts.new((rx, py, rz)))
        p_rings.append(ring)

    for i in range(p_steps):
        for c in range(6):
            bm.faces.new([
                p_rings[i][c],
                p_rings[i][(c + 1) % 6],
                p_rings[i + 1][(c + 1) % 6],
                p_rings[i + 1][c]
            ])

    # Leaf Blade Vertices
    start_y = petiole_len
    start_z = (petiole_len * 0.35)

    for r in range(rows + 1):
        v = r / rows  # 0 to 1 along length of blade
        y_pos = start_y + v * leaf_length

        # Broad tropical leaf outline (widest around 40% length)
        if v < 0.4:
            w_factor = math.sin((v / 0.4) * (math.pi / 2)) ** 0.7
        else:
            w_factor = math.sin(((1.0 - v) / 0.6) * (math.pi / 2)) ** 0.8

        curr_w = leaf_width * w_factor

        # Arch bending downward gracefully towards tip
        z_arch = start_z + math.sin(v * math.pi * 0.85) * (leaf_length * arch * 0.4) - (v ** 1.8) * (leaf_length * arch * 0.6)

        row_v = []
        for c in range(cols + 1):
            u = (c / cols) - 0.5  # -0.5 to 0.5 across width
            x_pos = u * curr_w

            # Upward V-fold along central midrib
            v_fold = abs(u) * curr_w * 0.35
            # Edge wave ripple
            edge_factor = abs(u) * 2.0
            ripple = math.sin(v * math.pi * 4.0) * 0.004 * (edge_factor ** 2)

            z_pos = z_arch + v_fold + ripple
            row_v.append(bm.verts.new((x_pos, y_pos, z_pos)))
        grid_verts.append(row_v)

    # Blade Faces
    for r in range(rows):
        for c in range(cols):
            bm.faces.new([
                grid_verts[r][c],
                grid_verts[r][c + 1],
                grid_verts[r + 1][c + 1],
                grid_verts[r + 1][c]
            ])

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
# 4. Plant Cluster Assembly
# -----------------------------------------------------------------------------
def create_plant():
    plant_root = bpy.data.objects.new("Plant_Foliage", None)
    bpy.context.collection.objects.link(plant_root)
    plant_root.location = (0, 0, 0.145) # Soil surface height

    random.seed(42)

    # Parameters for layered leaf structure ( outer large -> inner young upright )
    layers = [
        # (count, len_range, width_range, tilt_up_angle_deg, radius_dist)
        (8,  (0.38, 0.46), (0.17, 0.22), (25, 38), 0.15),
        (7,  (0.32, 0.40), (0.14, 0.18), (40, 55), 0.10),
        (6,  (0.24, 0.30), (0.11, 0.14), (60, 72), 0.06),
        (4,  (0.15, 0.20), (0.07, 0.10), (75, 85), 0.02),
    ]

    total_idx = 0
    golden_angle = 137.508 * (math.pi / 180.0)

    for count, l_range, w_range, tilt_range, rad_dist in layers:
        for i in range(count):
            l_len = random.uniform(*l_range)
            l_wid = random.uniform(*w_range)
            p_len = l_len * random.uniform(0.40, 0.55)

            leaf_obj = build_broad_leaf(
                leaf_length=l_len,
                leaf_width=l_wid,
                petiole_len=p_len,
                arch=random.uniform(0.20, 0.32)
            )

            angle = total_idx * golden_angle + random.uniform(-0.1, 0.1)
            dist = rad_dist + random.uniform(-0.02, 0.02)

            lx = math.cos(angle) * dist
            ly = math.sin(angle) * dist
            lz = random.uniform(-0.005, 0.01)

            leaf_obj.location = Vector((lx, ly, lz))

            # Orient leaf pointing outwards and tilted upward properly to float above bowl rim
            tilt_deg = random.uniform(*tilt_range)
            pitch = math.radians(90.0 - tilt_deg) # Pitch upward from horizontal
            roll = math.radians(random.uniform(-8, 8))
            yaw = angle - (math.pi / 2.0) # Align length radially outward

            leaf_obj.rotation_euler = Euler((pitch, roll, yaw), 'XYZ')
            leaf_obj.parent = plant_root

            bpy.context.collection.objects.link(leaf_obj)
            total_idx += 1

    return plant_root

# -----------------------------------------------------------------------------
# Execute Geometry Construction
# -----------------------------------------------------------------------------
planter_obj = create_planter()
soil_obj = create_soil()
plant_obj = create_plant()

# Select planter as active object
bpy.ops.object.select_all(action='DESELECT')
planter_obj.select_set(True)
bpy.context.view_layer.objects.active = planter_obj