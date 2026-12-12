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
    bsdf_p.inputs["Roughness"].default_value = 0.30

    # Dark Rich Soil Material
    mat_soil = bpy.data.materials.new(name="Rich_Soil")
    mat_soil.use_nodes = True
    nodes_s = mat_soil.node_tree.nodes
    bsdf_s = nodes_s.get("Principled BSDF")
    bsdf_s.inputs["Base Color"].default_value = (0.10, 0.07, 0.05, 1.0)
    bsdf_s.inputs["Roughness"].default_value = 0.90

    # Leaf Material (Lush broad green)
    mat_leaf = bpy.data.materials.new(name="Broad_Leaf_Green")
    mat_leaf.use_nodes = True
    nodes_l = mat_leaf.node_tree.nodes
    bsdf_l = nodes_l.get("Principled BSDF")
    bsdf_l.inputs["Base Color"].default_value = (0.05, 0.28, 0.08, 1.0)
    bsdf_l.inputs["Roughness"].default_value = 0.25

    return mat_planter, mat_soil, mat_leaf

mat_planter, mat_soil, mat_leaf = create_materials()

# -----------------------------------------------------------------------------
# Geometry Generation: Wide Shallow Planter Container
# -----------------------------------------------------------------------------
def create_planter():
    # Profile Curve Points (X: radius, Z: height)
    # Elegant wide shallow bowl with low profile and subtle foot ring
    profile_points = [
        Vector((0.000, 0.00, 0.000)),
        Vector((0.200, 0.00, 0.000)),   # Base bottom ring
        Vector((0.220, 0.00, 0.012)),   # Foot ring outer corner
        Vector((0.230, 0.00, 0.025)),   # Inset transition
        Vector((0.420, 0.00, 0.120)),   # Broad outer bowl curve
        Vector((0.450, 0.00, 0.180)),   # Wide upper rim outer edge
        Vector((0.450, 0.00, 0.195)),   # Top lip outer radius
        Vector((0.435, 0.00, 0.200)),   # Top lip rounded crest
        Vector((0.420, 0.00, 0.195)),   # Inner lip top edge
        Vector((0.410, 0.00, 0.180)),   # Inner lip transition
        Vector((0.395, 0.00, 0.130)),   # Inner wall curve
        Vector((0.370, 0.00, 0.050)),   # Inner wall bottom radius
        Vector((0.000, 0.00, 0.045))    # Interior floor center
    ]

    bm = bmesh.new()
    verts = [bm.verts.new(p) for p in profile_points]
    edges = [bm.edges.new((verts[i], verts[i+1])) for i in range(len(verts)-1)]

    # Spin profile around Z-axis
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
    soil_radius = 0.40
    soil_height = 0.16
    segments = 36
    rings = 10

    center_v = bm.verts.new((0, 0, soil_height + 0.005))
    prev_ring = [center_v]

    random.seed(42)

    for r in range(1, rings + 1):
        frac = r / rings
        curr_radius = frac * soil_radius
        curr_ring = []
        for s in range(segments):
            angle = (s / segments) * math.pi * 2
            # Organic surface height variations
            r_noise = random.uniform(-0.003, 0.005) if r > 1 else 0.0
            x = math.cos(angle) * curr_radius
            y = math.sin(angle) * curr_radius
            # Soft central mound tapering to edges inside planter rim
            z = soil_height + (0.010 * (1.0 - frac**1.5)) + r_noise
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
# Geometry Generation: Parametric Upward-Growing Leaf & Petiole
# -----------------------------------------------------------------------------
def build_leaf_mesh(stem_len=0.18, blade_len=0.28, max_width=0.13,
                    pitch_start=15.0, pitch_mid=40.0, pitch_end=80.0,
                    tilt_fold=0.35):
    """
    Constructs a leaf starting from the root (0,0,0) growing UPWARD and OUTWARD (+Y, +Z).
    Guarantees no leaves bend downwards underneath the container.
    """
    bm = bmesh.new()

    # 1. Generate Stem (Petiole Tube) Trajectory
    stem_steps = 10
    stem_points = []
    stem_normals = []

    curr_y = 0.0
    curr_z = 0.0
    ds_stem = stem_len / stem_steps

    for i in range(stem_steps + 1):
        u = i / stem_steps
        ang = math.radians(pitch_start + u * (pitch_mid - pitch_start))
        if i > 0:
            curr_y += ds_stem * math.sin(ang)
            curr_z += ds_stem * math.cos(ang)
        stem_points.append(Vector((0.0, curr_y, curr_z)))
        stem_normals.append(Vector((0.0, -math.cos(ang), math.sin(ang))))

    # Construct Stem Cylindrical Cross-Sections
    stem_rad_base = 0.007
    stem_rad_top = 0.004
    c_steps = 8
    stem_rings = []

    for i in range(stem_steps + 1):
        u = i / stem_steps
        r = stem_rad_base * (1.0 - u) + stem_rad_top * u
        P = stem_points[i]
        N = stem_normals[i]
        B = Vector((1.0, 0.0, 0.0))

        ring = []
        for c in range(c_steps):
            a = (c / c_steps) * math.pi * 2.0
            v_co = P + r * (math.cos(a) * B + math.sin(a) * N)
            ring.append(bm.verts.new(v_co))
        stem_rings.append(ring)

    for i in range(stem_steps):
        for c in range(c_steps):
            v1 = stem_rings[i][c]
            v2 = stem_rings[i][(c + 1) % c_steps]
            v3 = stem_rings[i + 1][(c + 1) % c_steps]
            v4 = stem_rings[i + 1][c]
            bm.faces.new([v1, v2, v3, v4])

    # 2. Generate Broad Leaf Blade Mesh along Trajectory
    blade_steps = 16
    x_steps = 8
    ds_blade = blade_len / blade_steps

    blade_grid = []
    midrib_bot_verts = []

    for j in range(blade_steps + 1):
        v = j / blade_steps
        ang = math.radians(pitch_mid + (v ** 1.1) * (pitch_end - pitch_mid))
        if j > 0:
            curr_y += ds_blade * math.sin(ang)
            curr_z += ds_blade * math.cos(ang)

        P = Vector((0.0, curr_y, curr_z))
        norm = Vector((0.0, -math.cos(ang), math.sin(ang)))
        B = Vector((1.0, 0.0, 0.0))

        # Leaf Width Profile (Tapered base, broad middle, elegant tip point)
        if v < 0.15:
            w_fac = (v / 0.15) ** 0.75
        else:
            w_fac = math.sin(((1.0 - v) / 0.85) * (math.pi / 2.0)) ** 0.65

        w = max_width * w_fac

        row = []
        for k in range(x_steps + 1):
            u_w = (k / x_steps) - 0.5  # -0.5 to 0.5
            x_co = u_w * w

            # V-shaped cross section fold
            z_fold = abs(u_w) * w * tilt_fold

            # Subtle margin ruffling
            edge_dist = abs(u_w) * 2.0
            ruffle = math.sin(v * math.pi * 5.0 + u_w * 4.0) * 0.002 * (edge_dist ** 2)

            vert_pos = P + x_co * B + (z_fold + ruffle) * norm
            row.append(bm.verts.new(vert_pos))
        blade_grid.append(row)

        # Midrib underside reinforcement
        thick = (1.0 - v * 0.7) * 0.005
        midrib_bot_verts.append(bm.verts.new(P - thick * norm))

    # Blade Grid Faces
    for j in range(blade_steps):
        for k in range(x_steps):
            v1 = blade_grid[j][k]
            v2 = blade_grid[j][k + 1]
            v3 = blade_grid[j + 1][k + 1]
            v4 = blade_grid[j + 1][k]
            bm.faces.new([v1, v2, v3, v4])

    # Midrib Underside Faces
    mid_k = x_steps // 2
    for j in range(blade_steps):
        v_top1 = blade_grid[j][mid_k]
        v_top2 = blade_grid[j + 1][mid_k]
        v_bot1 = midrib_bot_verts[j]
        v_bot2 = midrib_bot_verts[j + 1]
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
# Assembly: Dense Leaf Canopy Inside Container Soil
# -----------------------------------------------------------------------------
def create_full_plant():
    plant_container = bpy.data.objects.new("Live_Plant_Foliage", None)
    bpy.context.collection.objects.link(plant_container)
    plant_container.location = (0, 0, 0)

    random.seed(2025)
    golden_angle = 137.508 * (math.pi / 180.0)

    # Layered structure: Outer mature leaves to inner young shoots
    leaf_layers = [
        # (count, stem_len_range, blade_len_range, max_width_range, pitch_start_range, pitch_mid_range, pitch_end_range, radius_range)
        (10, (0.15, 0.18), (0.26, 0.30), (0.12, 0.14), (18, 25), (42, 50), (78, 88), (0.04, 0.08)),
        (9,  (0.13, 0.16), (0.22, 0.26), (0.10, 0.12), (14, 20), (35, 42), (70, 78), (0.03, 0.06)),
        (7,  (0.10, 0.13), (0.17, 0.21), (0.08, 0.10), (10, 16), (25, 34), (55, 68), (0.02, 0.04)),
        (5,  (0.06, 0.09), (0.12, 0.15), (0.05, 0.07), (5,  12), (15, 24), (35, 48), (0.00, 0.02)),
    ]

    total_leaf_idx = 0
    soil_z_surface = 0.155  # Root base reliably inside the planter bowl

    for count, s_len_r, b_len_r, w_r, p_start_r, p_mid_r, p_end_r, r_dist_r in leaf_layers:
        for i in range(count):
            stem_len = random.uniform(*s_len_r)
            blade_len = random.uniform(*b_len_r)
            max_w = random.uniform(*w_r)
            p_start = random.uniform(*p_start_r)
            p_mid = random.uniform(*p_mid_r)
            p_end = random.uniform(*p_end_r)

            leaf_obj = build_leaf_mesh(
                stem_len=stem_len,
                blade_len=blade_len,
                max_width=max_w,
                pitch_start=p_start,
                pitch_mid=p_mid,
                pitch_end=p_end,
                tilt_fold=random.uniform(0.30, 0.40)
            )

            # Phyllotaxis spiral arrangement
            azimuth = total_leaf_idx * golden_angle + random.uniform(-0.10, 0.10)
            r_dist = random.uniform(*r_dist_r)

            loc_x = math.cos(azimuth) * r_dist
            loc_y = math.sin(azimuth) * r_dist
            loc_z = soil_z_surface + random.uniform(-0.005, 0.005)

            leaf_obj.location = Vector((loc_x, loc_y, loc_z))

            # Rotate leaf so local +Y faces radially outward
            yaw = azimuth - (math.pi / 2.0)
            pitch_var = math.radians(random.uniform(-4.0, 4.0))
            roll_var = math.radians(random.uniform(-10.0, 10.0))

            leaf_obj.rotation_euler = Euler((pitch_var, roll_var, yaw), 'XYZ')
            leaf_obj.parent = plant_container

            bpy.context.collection.objects.link(leaf_obj)
            total_leaf_idx += 1

    return plant_container

# -----------------------------------------------------------------------------
# Final Scene Construction
# -----------------------------------------------------------------------------
planter_obj = create_planter()
soil_obj = create_soil()
plant_group = create_full_plant()

# Set planter as active object
bpy.ops.object.select_all(action='DESELECT')
planter_obj.select_set(True)
bpy.context.view_layer.objects.active = planter_obj
