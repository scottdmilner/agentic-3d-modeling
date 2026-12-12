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

    # Stem Material
    mat_stem = bpy.data.materials.new(name="Stem_Green")
    mat_stem.use_nodes = True
    nodes_st = mat_stem.node_tree.nodes
    bsdf_st = nodes_st.get("Principled BSDF")
    bsdf_st.inputs["Base Color"].default_value = (0.10, 0.36, 0.11, 1.0)
    bsdf_st.inputs["Roughness"].default_value = 0.35

    return mat_planter, mat_soil, mat_leaf, mat_stem

mat_planter, mat_soil, mat_leaf, mat_stem = create_materials()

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
    
    # Create vertices for profile curve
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

    # Weld overlapping vertices at center top/bottom
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Planter_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Planter", mesh)
    bpy.context.collection.objects.link(obj)

    # Apply Smooth Shading & Subdivision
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

    # Generate flat disc grid for top soil surface
    center_v = bm.verts.new((0, 0, soil_height))
    prev_ring = [center_v]

    for r in range(1, rings + 1):
        frac = r / rings
        curr_radius = frac * soil_radius
        curr_ring = []
        for s in range(segments):
            angle = (s / segments) * math.pi * 2
            # Add subtle organic surface noise to height
            r_noise = random.uniform(-0.006, 0.006) if r > 1 else 0.0
            x = math.cos(angle) * curr_radius
            y = math.sin(angle) * curr_radius
            z = soil_height + r_noise - (0.015 * (frac ** 2)) # Slightly concave soil bed
            curr_ring.append(bm.verts.new((x, y, z)))
        
        # Connect faces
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

    # Add soil clods / texture displacement
    random.seed(42)
    for v in bm.verts:
        if v != center_v:
            dist_center = math.sqrt(v.co.x**2 + v.co.y**2)
            if dist_center < soil_radius * 0.95:
                v.co.z += random.uniform(-0.004, 0.007)
                v.co.x += random.uniform(-0.003, 0.003)
                v.co.y += random.uniform(-0.003, 0.003)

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
# Geometry Generation: Procedural Broad Leaf & Petiole
# -----------------------------------------------------------------------------
def build_leaf_mesh(length=0.38, max_width=0.14, stem_length=0.22, arch_degree=45.0, tilt_fold=0.4):
    bm = bmesh.new()

    y_segments = 18
    x_segments = 8

    grid_verts = []

    # 1. Generate Leaf Blade Vertices
    for i in range(y_segments + 1):
        v_frac = i / y_segments  # 0 (leaf base) to 1 (leaf tip)
        y_pos = stem_length + (v_frac * length)

        # Broad leaf width curve: wide middle, elegant tapered tip
        if v_frac < 0.15:
            w_factor = (v_frac / 0.15) ** 0.7
        else:
            w_factor = math.sin(((1.0 - v_frac) / 0.85) * (math.pi / 2)) ** 0.65

        curr_width = max_width * w_factor

        # Longitudinal downward bending curve (arch)
        arch_rad = math.radians(arch_degree)
        sag = - (v_frac ** 1.7) * length * math.sin(arch_rad)
        forward_shift = (v_frac ** 1.2) * length * (1.0 - math.cos(arch_rad)) * 0.3

        row = []
        for j in range(x_segments + 1):
            u_frac = (j / x_segments) - 0.5  # -0.5 to 0.5
            x_pos = u_frac * curr_width

            # V-shaped cross section (folding upward from midrib)
            v_fold = abs(u_frac) * curr_width * tilt_fold

            # Edge subtle wave / ruffling effect
            edge_dist = abs(u_frac) * 2.0
            ripple = math.sin(v_frac * math.pi * 6.0 + u_frac * 3.0) * 0.003 * (edge_dist ** 2)

            z_pos = sag + v_fold + ripple

            # Position vertex relative to local origin (stem origin at 0,0,0)
            vert = bm.verts.new((x_pos, y_pos + forward_shift, z_pos))
            row.append(vert)
        grid_verts.append(row)

    # Create Leaf Blade Faces
    for i in range(y_segments):
        for j in range(x_segments):
            v1 = grid_verts[i][j]
            v2 = grid_verts[i][j + 1]
            v3 = grid_verts[i + 1][j + 1]
            v4 = grid_verts[i + 1][j]
            bm.faces.new([v1, v2, v3, v4])

    # 2. Add Leaf Midrib Ridge (Underneath Central Axis)
    midrib_verts = []
    for i in range(y_segments + 1):
        center_v = grid_verts[i][x_segments // 2]
        # Midrib sticks down slightly
        v_frac = i / y_segments
        thick = (1.0 - v_frac * 0.7) * 0.006
        rib_v = bm.verts.new((center_v.co.x, center_v.co.y, center_v.co.z - thick))
        midrib_verts.append(rib_v)

    for i in range(y_segments):
        v_top1 = grid_verts[i][x_segments // 2]
        v_top2 = grid_verts[i + 1][x_segments // 2]
        v_bot1 = midrib_verts[i]
        v_bot2 = midrib_verts[i + 1]
        bm.faces.new([v_top1, v_top2, v_bot2, v_bot1])

    # 3. Generate Curved Petiole (Stem Tube)
    stem_steps = 10
    stem_rad_base = 0.007
    stem_rad_top = 0.0045

    stem_rings = []
    for s in range(stem_steps + 1):
        t = s / stem_steps  # 0 at base (soil), 1 at leaf base
        sy = t * stem_length
        # Gentle curve outwards from vertical
        sz = (t ** 1.3) * (stem_length * 0.15)
        sx = 0.0

        r = stem_rad_base * (1.0 - t) + stem_rad_top * t

        ring = []
        c_steps = 6
        for c in range(c_steps):
            ang = (c / c_steps) * math.pi * 2
            rx = sx + math.cos(ang) * r
            rz = sz + math.sin(ang) * r
            ring.append(bm.verts.new((rx, sy, rz)))
        stem_rings.append(ring)

    for s in range(stem_steps):
        for c in range(6):
            v1 = stem_rings[s][c]
            v2 = stem_rings[s][(c + 1) % 6]
            v3 = stem_rings[s + 1][(c + 1) % 6]
            v4 = stem_rings[s + 1][c]
            bm.faces.new([v1, v2, v3, v4])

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
    plant_container.location = (0, 0, 0.145) # Stem base near upper soil surface

    # Plant foliage structure parameters
    # Layer 1: Outer large arching leaves
    # Layer 2: Middle filled leaves
    # Layer 3: Inner young upright leaves
    
    random.seed(101)

    leaf_layers = [
        # (count, length_range, width_range, arch_range, tilt_range, radial_dist, pitch_angle)
        (10, (0.34, 0.42), (0.13, 0.16), (50, 65), (0.12, 0.22), 0.16),
        (8,  (0.28, 0.35), (0.11, 0.14), (35, 50), (0.08, 0.15), 0.35),
        (6,  (0.20, 0.27), (0.08, 0.11), (20, 35), (0.02, 0.08), 0.55),
        (4,  (0.14, 0.19), (0.05, 0.08), (10, 20), (0.00, 0.04), 0.75),
    ]

    leaf_index = 0
    golden_angle = 137.508 * (math.pi / 180.0)

    for count, len_r, wid_r, arch_r, dist_r, pitch_factor in leaf_layers:
        for i in range(count):
            leaf_length = random.uniform(*len_r)
            leaf_width = random.uniform(*wid_r)
            arch_deg = random.uniform(*arch_r)
            stem_len = leaf_length * random.uniform(0.55, 0.70)

            leaf_obj = build_leaf_mesh(
                length=leaf_length,
                max_width=leaf_width,
                stem_length=stem_len,
                arch_degree=arch_deg,
                tilt_fold=random.uniform(0.30, 0.45)
            )

            # Spatial Placement using natural spiral distribution
            angle = leaf_index * golden_angle + random.uniform(-0.15, 0.15)
            radius_offset = random.uniform(0.01, 0.06)

            loc_x = math.cos(angle) * radius_offset
            loc_y = math.sin(angle) * radius_offset
            loc_z = random.uniform(-0.01, 0.01)

            leaf_obj.location = Vector((loc_x, loc_y, loc_z))

            # Orient leaf pointing outwards along radial line
            pitch = math.radians(random.uniform(15, 30) * pitch_factor)
            roll = math.radians(random.uniform(-12, 12))
            yaw = angle - (math.pi / 2) # Align Y+ of mesh radially outward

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

# Select planter as active object
bpy.ops.object.select_all(action='DESELECT')
planter_obj.select_set(True)
bpy.context.view_layer.objects.active = planter_obj
