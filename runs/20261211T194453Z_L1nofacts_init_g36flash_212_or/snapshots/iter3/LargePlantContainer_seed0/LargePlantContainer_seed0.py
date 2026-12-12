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
    bsdf_l.inputs["Base Color"].default_value = (0.06, 0.30, 0.09, 1.0)
    bsdf_l.inputs["Roughness"].default_value = 0.25

    return mat_planter, mat_soil, mat_leaf

mat_planter, mat_soil, mat_leaf = create_materials()

# -----------------------------------------------------------------------------
# Geometry Generation: Wide Shallow Planter
# -----------------------------------------------------------------------------
def create_planter():
    # Planter Profile Curve Points (X: radius, Z: height)
    # Shallow wide bowl with an elegant rim and foot ring
    profile_points = [
        Vector((0.00, 0.00, 0.00)),
        Vector((0.20, 0.00, 0.00)),   # Base bottom
        Vector((0.22, 0.00, 0.012)),  # Foot ring outer corner
        Vector((0.23, 0.00, 0.025)),  # Inset transition
        Vector((0.42, 0.00, 0.120)),  # Soft lower bulge
        Vector((0.45, 0.00, 0.180)),  # Wide upper rim outer edge
        Vector((0.45, 0.00, 0.195)),  # Top lip outer radius
        Vector((0.435, 0.00, 0.200)), # Top lip rounded crest
        Vector((0.420, 0.00, 0.195)), # Inner lip top
        Vector((0.410, 0.00, 0.180)), # Inner lip transition
        Vector((0.395, 0.00, 0.130)), # Inner wall curve
        Vector((0.370, 0.00, 0.050)), # Inner wall bottom radius
        Vector((0.00, 0.00, 0.045))   # Interior floor center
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
    soil_radius = 0.405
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
            r_noise = random.uniform(-0.004, 0.005) if r > 1 else 0.0
            x = math.cos(angle) * curr_radius
            y = math.sin(angle) * curr_radius
            z = soil_height + r_noise - (0.015 * (frac ** 2))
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
# Geometry Generation: Upright Stem & Arching Broad Leaf Mesh
# -----------------------------------------------------------------------------
def build_leaf_mesh(petiole_len=0.22, blade_len=0.32, blade_width=0.14,
                    tilt_out=0.25, arch_amount=0.45, curl_v=0.35, wave_amp=0.0025):
    """
    Constructs a leaf with a prominent tubular petiole sprouting UPWARD from origin (0,0,0)
    and a broad elongated blade that arches outwards, remaining high above the container.
    """
    bm = bmesh.new()

    pet_steps = 10
    blade_steps = 22
    x_steps = 8

    spine_pts = []
    spine_normals = []
    spine_tangents = []

    curr_y = 0.0
    curr_z = 0.0

    # 1. Petiole backbone (upward & leaning outward)
    ds_pet = petiole_len / pet_steps
    for i in range(pet_steps + 1):
        t = i / pet_steps
        ang = tilt_out * (0.2 + 0.8 * t)
        if i > 0:
            curr_y += math.sin(ang) * ds_pet
            curr_z += math.cos(ang) * ds_pet
        tangent = Vector((0, math.sin(ang), math.cos(ang))).normalized()
        normal = Vector((0, -math.cos(ang), math.sin(ang))).normalized()
        spine_pts.append(Vector((0, curr_y, curr_z)))
        spine_tangents.append(tangent)
        spine_normals.append(normal)

    # 2. Blade backbone (continuing smoothly outward and arching)
    ds_blade = blade_len / blade_steps
    for i in range(1, blade_steps + 1):
        t = i / blade_steps
        ang = tilt_out + arch_amount * (t ** 1.15)
        curr_y += math.sin(ang) * ds_blade
        curr_z += math.cos(ang) * ds_blade
        tangent = Vector((0, math.sin(ang), math.cos(ang))).normalized()
        normal = Vector((0, -math.cos(ang), math.sin(ang))).normalized()
        spine_pts.append(Vector((0, curr_y, curr_z)))
        spine_tangents.append(tangent)
        spine_normals.append(normal)

    # -------------------------------------------------------------------------
    # Generate Petiole Tubular Mesh
    # -------------------------------------------------------------------------
    pet_rings = []
    c_steps = 8
    r_base = 0.0075
    r_top = 0.0045

    for i in range(pet_steps + 1):
        t = i / pet_steps
        r = r_base * (1.0 - t) + r_top * t
        pt = spine_pts[i]
        norm = spine_normals[i]
        side = Vector((1, 0, 0))

        ring_verts = []
        for c in range(c_steps):
            c_ang = (c / c_steps) * math.pi * 2.0
            offset = side * (math.cos(c_ang) * r) + norm * (math.sin(c_ang) * r)
            v = bm.verts.new(pt + offset)
            ring_verts.append(v)
        pet_rings.append(ring_verts)

    for i in range(pet_steps):
        for c in range(c_steps):
            v1 = pet_rings[i][c]
            v2 = pet_rings[i][(c + 1) % c_steps]
            v3 = pet_rings[i + 1][(c + 1) % c_steps]
            v4 = pet_rings[i + 1][c]
            bm.faces.new([v1, v2, v3, v4])

    # Cap stem base
    bm.faces.new(pet_rings[0])

    # -------------------------------------------------------------------------
    # Generate Leaf Blade Surface & Midrib
    # -------------------------------------------------------------------------
    blade_grid = []
    midrib_under_verts = []

    for i in range(blade_steps + 1):
        spine_idx = pet_steps + i
        v_frac = i / blade_steps
        pt = spine_pts[spine_idx]
        norm = spine_normals[spine_idx]
        side = Vector((1, 0, 0))

        # Tapered broad leaf shape
        if v_frac < 0.12:
            w_factor = (v_frac / 0.12) ** 0.6
        else:
            w_factor = math.sin(((1.0 - v_frac) / 0.88) * (math.pi / 2)) ** 0.65

        w = blade_width * w_factor

        row = []
        for j in range(x_steps + 1):
            u_frac = (j / x_steps) - 0.5  # -0.5 to 0.5
            x_offset = u_frac * w
            
            # Surface cross-sectional curvature (V-shape) and subtle ripples
            v_fold = abs(u_frac) * w * curl_v
            edge_dist = abs(u_frac) * 2.0
            ripple = math.sin(v_frac * math.pi * 7.0 + abs(u_frac) * 3.0) * wave_amp * (edge_dist ** 1.5)

            v_pos = pt + side * x_offset + norm * (v_fold + ripple)
            row.append(bm.verts.new(v_pos))
        blade_grid.append(row)

        # Prominent anatomical midrib under the central vein
        center_v_pos = row[x_steps // 2].co
        thick = (1.0 - v_frac * 0.75) * 0.005
        rib_pos = center_v_pos - norm * thick
        midrib_under_verts.append(bm.verts.new(rib_pos))

    # Blade quad faces
    for i in range(blade_steps):
        for j in range(x_steps):
            v1 = blade_grid[i][j]
            v2 = blade_grid[i][j + 1]
            v3 = blade_grid[i + 1][j + 1]
            v4 = blade_grid[i + 1][j]
            bm.faces.new([v1, v2, v3, v4])

    # Midrib side faces underneath
    for i in range(blade_steps):
        c_top1 = blade_grid[i][x_steps // 2]
        c_top2 = blade_grid[i + 1][x_steps // 2]
        c_bot1 = midrib_under_verts[i]
        c_bot2 = midrib_under_verts[i + 1]
        bm.faces.new([c_top1, c_top2, c_bot2, c_bot1])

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
# Plant Assembly & Natural Clustering
# -----------------------------------------------------------------------------
def create_full_plant():
    plant_container = bpy.data.objects.new("Live_Plant_Foliage", None)
    bpy.context.collection.objects.link(plant_container)
    plant_container.location = (0, 0, 0.160) # Base anchored inside top soil bed

    random.seed(2024)

    # Hierarchical foliage layers:
    # Layer 1: Central tall upright shoots (populates empty pot center)
    # Layer 2: Inner canopy
    # Layer 3: Main outer broad canopy
    # Layer 4: Lower outer arching leaves
    leaf_layers = [
        # (count, petiole_len_range, blade_len_range, blade_width_range, tilt_range, arch_range, dist_range)
        (6,  (0.22, 0.28), (0.28, 0.35), (0.10, 0.13), (0.08, 0.16), (0.20, 0.30), (0.005, 0.030)),
        (8,  (0.18, 0.25), (0.28, 0.36), (0.12, 0.15), (0.20, 0.32), (0.35, 0.48), (0.025, 0.060)),
        (10, (0.15, 0.22), (0.26, 0.34), (0.13, 0.16), (0.35, 0.50), (0.45, 0.60), (0.050, 0.095)),
        (6,  (0.12, 0.17), (0.22, 0.28), (0.11, 0.14), (0.50, 0.62), (0.55, 0.68), (0.080, 0.125)),
    ]

    golden_angle = 137.508 * (math.pi / 180.0)
    leaf_index = 0

    for count, pet_r, len_r, wid_r, tilt_r, arch_r, dist_r in leaf_layers:
        for i in range(count):
            petiole_l = random.uniform(*pet_r)
            blade_l = random.uniform(*len_r)
            blade_w = random.uniform(*wid_r)
            tilt_val = random.uniform(*tilt_r)
            arch_val = random.uniform(*arch_r)

            leaf_obj = build_leaf_mesh(
                petiole_len=petiole_l,
                blade_len=blade_l,
                blade_width=blade_w,
                tilt_out=tilt_val,
                arch_amount=arch_val,
                curl_v=random.uniform(0.30, 0.40),
                wave_amp=random.uniform(0.002, 0.0035)
            )

            angle = leaf_index * golden_angle + random.uniform(-0.12, 0.12)
            dist = random.uniform(*dist_r)

            loc_x = math.cos(angle) * dist
            loc_y = math.sin(angle) * dist
            loc_z = random.uniform(-0.003, 0.003)

            leaf_obj.location = Vector((loc_x, loc_y, loc_z))

            yaw = angle - (math.pi / 2)
            pitch = math.radians(random.uniform(-4, 4))
            roll = math.radians(random.uniform(-8, 8))

            leaf_obj.rotation_euler = Euler((pitch, roll, yaw), 'XYZ')
            leaf_obj.parent = plant_container

            bpy.context.collection.objects.link(leaf_obj)
            leaf_index += 1

    return plant_container

# -----------------------------------------------------------------------------
# Construct Complete Object Assembly
# -----------------------------------------------------------------------------
planter_obj = create_planter()
soil_obj = create_soil()
plant_group = create_full_plant()

# Activate main planter object
bpy.ops.object.select_all(action='DESELECT')
planter_obj.select_set(True)
bpy.context.view_layer.objects.active = planter_obj
