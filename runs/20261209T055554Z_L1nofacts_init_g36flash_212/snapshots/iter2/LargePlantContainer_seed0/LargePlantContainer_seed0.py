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
    bsdf_l.inputs["Base Color"].default_value = (0.06, 0.32, 0.10, 1.0)
    bsdf_l.inputs["Roughness"].default_value = 0.28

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
    soil_radius = 0.405
    soil_height = 0.165
    segments = 32
    rings = 12

    center_v = bm.verts.new((0, 0, soil_height))
    prev_ring = [center_v]

    for r in range(1, rings + 1):
        frac = r / rings
        curr_radius = frac * soil_radius
        curr_ring = []
        for s in range(segments):
            angle = (s / segments) * math.pi * 2
            r_noise = random.uniform(-0.005, 0.005) if r > 1 else 0.0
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

    random.seed(42)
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
# Geometry Generation: Upward-Growing Broad Leaf & Petiole Mesh
# -----------------------------------------------------------------------------
def build_leaf_mesh(length=0.35, max_width=0.14, stem_length=0.20, stem_angle=30.0, arch_deg=35.0, tilt_fold=0.3):
    bm = bmesh.new()

    # 1. Stem (Petiole) construction along upward path
    n_stem = 10
    stem_rad_base = 0.007
    stem_rad_top = 0.004

    stem_spine = []
    stem_tangents = []
    stem_radii = []

    for i in range(n_stem + 1):
        t = i / n_stem
        ang = math.radians(stem_angle * (t ** 0.85))
        y = t * stem_length * math.sin(ang)
        z = t * stem_length * math.cos(ang)
        stem_spine.append(Vector((0.0, y, z)))
        stem_radii.append(stem_rad_base * (1.0 - 0.45 * t))

    for i in range(n_stem + 1):
        if i < n_stem:
            tang = (stem_spine[i+1] - stem_spine[i]).normalized()
        else:
            tang = (stem_spine[i] - stem_spine[i-1]).normalized()
        stem_tangents.append(tang)

    stem_rings = []
    c_steps = 8
    for i in range(n_stem + 1):
        p = stem_spine[i]
        tang = stem_tangents[i]
        r = stem_radii[i]

        side = Vector((1.0, 0.0, 0.0))
        up = side.cross(tang).normalized()
        side = tang.cross(up).normalized()

        ring = []
        for c in range(c_steps):
            ang_c = (c / c_steps) * math.pi * 2.0
            v_pos = p + r * (math.cos(ang_c) * side + math.sin(ang_c) * up)
            ring.append(bm.verts.new(v_pos))
        stem_rings.append(ring)

    for i in range(n_stem):
        for c in range(c_steps):
            v1 = stem_rings[i][c]
            v2 = stem_rings[i][(c + 1) % c_steps]
            v3 = stem_rings[i + 1][(c + 1) % c_steps]
            v4 = stem_rings[i + 1][c]
            bm.faces.new([v1, v2, v3, v4])

    # 2. Leaf Blade construction extending from stem top
    n_blade = 18
    x_segments = 8

    blade_spine = []
    blade_widths = []
    blade_tangents = []

    curr_p = Vector(stem_spine[-1])
    step_len = length / n_blade

    for i in range(n_blade + 1):
        t = i / n_blade
        ang = math.radians(stem_angle + arch_deg * (t ** 1.2))
        
        if i > 0:
            dy = step_len * math.sin(ang)
            dz = step_len * math.cos(ang)
            curr_p = curr_p + Vector((0.0, dy, dz))
        
        blade_spine.append(Vector(curr_p))

        # Broad tropical leaf shape taper
        if t < 0.15:
            w = max_width * ((t / 0.15) ** 0.65)
        else:
            w = max_width * math.sin(((1.0 - t) / 0.85) * (math.pi / 2.0)) ** 0.6

        blade_widths.append(w)

    for i in range(n_blade + 1):
        if i < n_blade:
            tang = (blade_spine[i+1] - blade_spine[i]).normalized()
        else:
            tang = (blade_spine[i] - blade_spine[i-1]).normalized()
        blade_tangents.append(tang)

    blade_grid = []
    for i in range(n_blade + 1):
        p = blade_spine[i]
        w = blade_widths[i]
        tang = blade_tangents[i]
        t = i / n_blade

        side = Vector((1.0, 0.0, 0.0))
        up = side.cross(tang).normalized()

        row = []
        for j in range(x_segments + 1):
            u = (j / x_segments) - 0.5  # -0.5 to 0.5
            dist = u * w
            
            # V-fold cross section
            v_fold = abs(u) * w * tilt_fold

            # Subtle organic leaf margin wave
            edge_factor = (abs(u) * 2.0) ** 2
            ripple = math.sin(t * math.pi * 5.0 + u * 4.0) * 0.003 * edge_factor

            v_pos = p + dist * side + (v_fold + ripple) * up
            row.append(bm.verts.new(v_pos))
        blade_grid.append(row)

    # Quad faces for Leaf Blade
    for i in range(n_blade):
        for j in range(x_segments):
            v1 = blade_grid[i][j]
            v2 = blade_grid[i][j + 1]
            v3 = blade_grid[i + 1][j + 1]
            v4 = blade_grid[i + 1][j]
            bm.faces.new([v1, v2, v3, v4])

    # 3. Midrib Ridge underneath leaf blade centerline
    midrib_verts = []
    for i in range(n_blade + 1):
        center_v = blade_grid[i][x_segments // 2]
        tang = blade_tangents[i]
        side = Vector((1.0, 0.0, 0.0))
        down = tang.cross(side).normalized()
        
        t = i / n_blade
        thick = (1.0 - t * 0.7) * 0.005
        rib_pos = center_v.co + down * thick
        midrib_verts.append(bm.verts.new(rib_pos))

    for i in range(n_blade):
        v_top1 = blade_grid[i][x_segments // 2]
        v_top2 = blade_grid[i + 1][x_segments // 2]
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
# Plant Assembly & Upward Natural Clustering
# -----------------------------------------------------------------------------
def create_full_plant():
    plant_container = bpy.data.objects.new("Live_Plant_Foliage", None)
    bpy.context.collection.objects.link(plant_container)
    # Root attachment level inside the soil bed
    plant_container.location = (0, 0, 0.160)

    random.seed(101)

    # Concentric growth layers: (count, stem_len, blade_len, width, stem_angle, arch, dist_from_center)
    layers = [
        # Outer layer - wide arching leaves reaching outward and high above rim
        (12, (0.18, 0.24), (0.32, 0.40), (0.13, 0.17), (35, 48), (30, 42), (0.05, 0.14)),
        # Middle layer - semi-upright leaves filling the main foliage canopy
        (10, (0.14, 0.19), (0.28, 0.35), (0.11, 0.15), (20, 35), (20, 32), (0.02, 0.08)),
        # Inner layer - central young upright shoots
        (6,  (0.10, 0.14), (0.20, 0.27), (0.08, 0.12), (8, 20),  (10, 20), (0.00, 0.04)),
    ]

    golden_angle = 137.508 * (math.pi / 180.0)
    leaf_index = 0

    for count, stem_r, blade_r, wid_r, ang_r, arch_r, dist_r in layers:
        for i in range(count):
            stem_len = random.uniform(*stem_r)
            blade_len = random.uniform(*blade_r)
            blade_wid = random.uniform(*wid_r)
            stem_ang = random.uniform(*ang_r)
            arch_deg = random.uniform(*arch_r)

            leaf_obj = build_leaf_mesh(
                length=blade_len,
                max_width=blade_wid,
                stem_length=stem_len,
                stem_angle=stem_ang,
                arch_deg=arch_deg,
                tilt_fold=random.uniform(0.25, 0.40)
            )

            # Natural spiral distribution around soil center
            angle = leaf_index * golden_angle + random.uniform(-0.1, 0.1)
            dist = random.uniform(*dist_r)

            loc_x = math.cos(angle) * dist
            loc_y = math.sin(angle) * dist
            loc_z = random.uniform(-0.005, 0.005)

            leaf_obj.location = Vector((loc_x, loc_y, loc_z))

            # Orient leaf radially pointing outward and upward
            pitch = math.radians(random.uniform(-4, 6))
            roll = math.radians(random.uniform(-10, 10))
            yaw = angle - (math.pi / 2.0)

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

# Set active object
bpy.ops.object.select_all(action='DESELECT')
planter_obj.select_set(True)
bpy.context.view_layer.objects.active = planter_obj
