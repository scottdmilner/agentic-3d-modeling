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
# Geometry Generation: Parametric Petiole & Broad Leaf Blade
# -----------------------------------------------------------------------------
def build_leaf_mesh(stem_height=0.20, stem_reach=0.08, stem_radius=0.006, 
                    leaf_length=0.30, max_width=0.13, blade_angle=30.0, 
                    arch_drop=0.10, tilt_fold=0.25, wave_amp=0.003):
    bm = bmesh.new()

    # 1. Generate Curved Petiole (Stem) growing upward and slightly outward
    stem_steps = 12
    stem_rings = []
    
    for s in range(stem_steps + 1):
        t = s / stem_steps
        sy = (t ** 1.3) * stem_reach
        sz = stem_height * (1.05 * t - 0.05 * (t ** 2))
        sx = 0.0
        
        # Tangent for circle orientation
        if s < stem_steps:
            t_next = (s + 1) / stem_steps
            ny = ((t_next ** 1.3) * stem_reach) - sy
            nz = (stem_height * (1.05 * t_next - 0.05 * (t_next ** 2))) - sz
        else:
            t_prev = (s - 1) / stem_steps
            ny = sy - ((t_prev ** 1.3) * stem_reach)
            nz = sz - (stem_height * (1.05 * t_prev - 0.05 * (t_prev ** 2)))
        
        tangent = Vector((0, ny, nz)).normalized()
        normal = Vector((1, 0, 0))
        binormal = tangent.cross(normal).normalized()
        
        r = stem_radius * (1.0 - 0.4 * t)
        
        c_steps = 8
        ring_verts = []
        for c in range(c_steps):
            ang = (c / c_steps) * math.pi * 2
            offset = (math.cos(ang) * normal + math.sin(ang) * binormal) * r
            pos = Vector((sx, sy, sz)) + offset
            ring_verts.append(bm.verts.new(pos))
        stem_rings.append(ring_verts)

    for s in range(stem_steps):
        for c in range(8):
            v1 = stem_rings[s][c]
            v2 = stem_rings[s][(c + 1) % 8]
            v3 = stem_rings[s + 1][(c + 1) % 8]
            v4 = stem_rings[s + 1][c]
            bm.faces.new([v1, v2, v3, v4])

    # 2. Generate Leaf Blade attached at top of petiole
    y_segments = 20
    x_segments = 10
    grid_verts = []

    rad_blade_angle = math.radians(blade_angle)

    for i in range(y_segments + 1):
        v_frac = i / y_segments
        
        y_mid = stem_reach + v_frac * leaf_length * math.cos(rad_blade_angle)
        z_mid = stem_height + v_frac * leaf_length * math.sin(rad_blade_angle) - (v_frac ** 1.8) * arch_drop
        
        # Broad leaf shape curve
        if v_frac < 0.15:
            w_factor = (v_frac / 0.15) ** 0.6
        else:
            w_factor = math.sin(((1.0 - v_frac) / 0.85) * (math.pi / 2)) ** 0.7
        
        curr_width = max_width * w_factor

        row = []
        for j in range(x_segments + 1):
            u_frac = (j / x_segments) - 0.5
            x_pos = u_frac * curr_width
            
            # V-fold cross section
            v_fold = abs(u_frac) * curr_width * tilt_fold
            
            # Subtle natural edge wave
            edge_dist = abs(u_frac) * 2.0
            ripple = math.sin(v_frac * math.pi * 5.0 + u_frac * 4.0) * wave_amp * (edge_dist ** 2)
            
            z_pos = z_mid + v_fold + ripple
            y_pos = y_mid
            
            vert = bm.verts.new((x_pos, y_pos, z_pos))
            row.append(vert)
        grid_verts.append(row)

    for i in range(y_segments):
        for j in range(x_segments):
            v1 = grid_verts[i][j]
            v2 = grid_verts[i][j + 1]
            v3 = grid_verts[i + 1][j + 1]
            v4 = grid_verts[i + 1][j]
            bm.faces.new([v1, v2, v3, v4])

    # 3. Leaf Midrib (Underneath central axis)
    midrib_verts = []
    mid_col = x_segments // 2
    for i in range(y_segments + 1):
        center_v = grid_verts[i][mid_col]
        v_frac = i / y_segments
        thick = (1.0 - v_frac * 0.7) * 0.005
        rib_v = bm.verts.new((center_v.co.x, center_v.co.y, center_v.co.z - thick))
        midrib_verts.append(rib_v)

    for i in range(y_segments):
        v_top1 = grid_verts[i][mid_col]
        v_top2 = grid_verts[i + 1][mid_col]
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
    plant_container.location = (0, 0, 0.16) # Stem origins set at soil surface level

    random.seed(101)

    # Multi-tiered leaf layers (inner upright crown -> outer arching perimeter)
    leaf_layers = [
        # (count, stem_h_range, stem_reach_range, leaf_length_range, width_range, blade_angle_range, arch_drop_range)
        # Tier 1: Young central upright leaves
        (4,  (0.26, 0.32), (0.02, 0.04), (0.20, 0.25), (0.08, 0.11), (55, 70), (0.03, 0.06)),
        # Tier 2: Mid-inner leaves extending upward and outward
        (6,  (0.22, 0.27), (0.04, 0.07), (0.26, 0.30), (0.11, 0.13), (35, 50), (0.06, 0.10)),
        # Tier 3: Mid-outer spreading leaves
        (8,  (0.17, 0.22), (0.07, 0.10), (0.30, 0.35), (0.13, 0.15), (20, 35), (0.09, 0.13)),
        # Tier 4: Outer perimeter leaves arching gracefully over bowl rim
        (8,  (0.13, 0.17), (0.09, 0.13), (0.32, 0.38), (0.14, 0.17), (10, 25), (0.11, 0.15)),
    ]

    leaf_index = 0
    golden_angle = 137.508 * (math.pi / 180.0)

    for count, stem_h_r, stem_r_r, leaf_l_r, wid_r, angle_r, arch_r in leaf_layers:
        for i in range(count):
            stem_h  = random.uniform(*stem_h_r)
            stem_r  = random.uniform(*stem_r_r)
            leaf_l  = random.uniform(*leaf_l_r)
            max_w   = random.uniform(*wid_r)
            b_angle = random.uniform(*angle_r)
            arch_d  = random.uniform(*arch_r)

            leaf_obj = build_leaf_mesh(
                stem_height=stem_h,
                stem_reach=stem_r,
                stem_radius=0.0055,
                leaf_length=leaf_l,
                max_width=max_w,
                blade_angle=b_angle,
                arch_drop=arch_d,
                tilt_fold=random.uniform(0.25, 0.38),
                wave_amp=random.uniform(0.002, 0.004)
            )

            angle = leaf_index * golden_angle + random.uniform(-0.1, 0.1)
            radial_dist = random.uniform(0.01, 0.05)

            loc_x = math.cos(angle) * radial_dist
            loc_y = math.sin(angle) * radial_dist
            loc_z = random.uniform(0.00, 0.01)

            leaf_obj.location = Vector((loc_x, loc_y, loc_z))

            pitch = math.radians(random.uniform(-4, 4))
            roll  = math.radians(random.uniform(-8, 8))
            yaw   = angle - (math.pi / 2)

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
