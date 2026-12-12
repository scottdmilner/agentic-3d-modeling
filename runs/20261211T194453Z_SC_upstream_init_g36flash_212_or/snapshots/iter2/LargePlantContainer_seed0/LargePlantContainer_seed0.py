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
# Materials
# -----------------------------------------------------------------------------
def create_materials():
    # Pastel Lavender Ceramic Planter
    mat_planter = bpy.data.materials.new(name="Pastel_Lavender_Ceramic")
    mat_planter.use_nodes = True
    nodes = mat_planter.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.62, 0.52, 0.78, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.25

    # Rich Dark Soil
    mat_soil = bpy.data.materials.new(name="Rich_Soil")
    mat_soil.use_nodes = True
    nodes = mat_soil.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.04, 0.025, 0.015, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.95

    # Lush Broad Leaf Green
    mat_leaf = bpy.data.materials.new(name="Broad_Leaf_Green")
    mat_leaf.use_nodes = True
    nodes = mat_leaf.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.04, 0.32, 0.08, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.28

    return mat_planter, mat_soil, mat_leaf

mat_planter, mat_soil, mat_leaf = create_materials()

# -----------------------------------------------------------------------------
# 1. Wide Shallow Planter Container
# -----------------------------------------------------------------------------
def create_planter():
    profile = [
        (0.00, 0.00),
        (0.28, 0.00),   # Flat bottom base
        (0.30, 0.01),   # Soft outer foot transition
        (0.52, 0.08),   # Wide shallow flared wall
        (0.58, 0.15),   # Outer rim curve
        (0.58, 0.17),   # Rim top outer height
        (0.55, 0.17),   # Rim top inner width
        (0.52, 0.14),   # Inner wall upper slope
        (0.38, 0.04),   # Inner wall lower slope
        (0.00, 0.03)    # Inner base floor
    ]

    bm = bmesh.new()
    verts = [bm.verts.new((p[0], 0, p[1])) for p in profile]
    edges = [bm.edges.new((verts[i], verts[i+1])) for i in range(len(verts)-1)]

    bmesh.ops.spin(
        bm,
        geom=verts + edges,
        angle=math.pi * 2,
        steps=64,
        axis=(0, 0, 1),
        cent=(0, 0, 0)
    )

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Planter_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Planter", mesh)
    bpy.context.collection.objects.link(obj)

    for poly in mesh.polygons:
        poly.use_smooth = True

    obj.data.materials.append(mat_planter)
    return obj

# -----------------------------------------------------------------------------
# 2. Soil Surface Fill
# -----------------------------------------------------------------------------
def create_soil():
    bm = bmesh.new()
    soil_radius = 0.535
    soil_base_z = 0.145
    rings = 12
    segments = 40

    center_v = bm.verts.new((0, 0, soil_base_z + 0.015))
    prev_ring = [center_v]

    random.seed(5678)

    for r in range(1, rings + 1):
        frac = r / rings
        curr_rad = frac * soil_radius
        curr_ring = []
        for s in range(segments):
            angle = (s / segments) * math.pi * 2
            # Subtle mound in center, lower at rim
            height_mound = (1.0 - (frac ** 1.5)) * 0.018
            bump = random.uniform(-0.003, 0.003) if r > 1 else 0
            x = math.cos(angle) * curr_rad
            y = math.sin(angle) * curr_rad
            z = soil_base_z + height_mound + bump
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
# 3. Unified Broad Leaf Foliage
# -----------------------------------------------------------------------------
def add_leaf_geometry(bm, root_pos, rad_angle, tilt_deg, leaf_len, leaf_width, stem_len):
    tilt_rad = math.radians(tilt_deg)
    
    # Direction vectors for leaf axis
    dir_x = math.cos(rad_angle)
    dir_y = math.sin(rad_angle)
    
    # Forward vector (tilted outward from vertical)
    fwd = Vector((
        dir_x * math.sin(tilt_rad),
        dir_y * math.sin(tilt_rad),
        math.cos(tilt_rad)
    )).normalized()
    
    # Right vector horizontal to leaf direction
    right = Vector((-dir_y, dir_x, 0.0)).normalized()
    
    # Up vector orthogonal to fwd and right
    up = right.cross(fwd).normalized()
    
    # --- Generate Stem (Petiole) ---
    stem_steps = 6
    stem_radius = 0.007
    stem_ring_verts = []
    
    for i in range(stem_steps + 1):
        t = i / stem_steps
        curr_pos = root_pos + fwd * (stem_len * t) + up * (0.015 * math.sin(t * math.pi * 0.5))
        r = stem_radius * (1.0 - t * 0.3)
        
        ring = []
        for c in range(6):
            ang = c * (2.0 * math.pi / 6.0)
            offset = (right * math.cos(ang) + up * math.sin(ang)) * r
            ring.append(bm.verts.new(curr_pos + offset))
        stem_ring_verts.append(ring)
        
    for i in range(stem_steps):
        for c in range(6):
            bm.faces.new([
                stem_ring_verts[i][c],
                stem_ring_verts[i][(c + 1) % 6],
                stem_ring_verts[i + 1][(c + 1) % 6],
                stem_ring_verts[i + 1][c]
            ])
            
    # --- Generate Leaf Blade ---
    blade_start = root_pos + fwd * stem_len
    rows = 14
    cols = 6
    grid = []
    
    for r in range(rows + 1):
        v = r / rows  # 0 to 1 along leaf length
        
        # Leaf width profile (elongated broad tropical leaf shape)
        if v < 0.35:
            w_factor = math.sin((v / 0.35) * (math.pi / 2.0)) ** 0.6
        else:
            w_factor = math.sin(((1.0 - v) / 0.65) * (math.pi / 2.0)) ** 0.75
            
        w = leaf_width * w_factor
        
        # Droop / arch curve downward towards tip
        droop = (v ** 1.7) * (leaf_len * 0.35)
        center_pt = blade_start + fwd * (leaf_len * v) - Vector((0, 0, droop))
        
        row_verts = []
        for c in range(cols + 1):
            u = (c / cols) - 0.5  # -0.5 to 0.5 across width
            
            # Central crease (V-shape along midrib)
            v_fold = abs(u) * w * 0.35
            # Mild edge wave ripple
            ripple = math.sin(v * math.pi * 3.5) * 0.003 * (abs(u) * 2.0)
            
            pos = center_pt + right * (u * w) + up * (v_fold + ripple)
            row_verts.append(bm.verts.new(pos))
        grid.append(row_verts)
        
    for r in range(rows):
        for c in range(cols):
            bm.faces.new([
                grid[r][c],
                grid[r][c + 1],
                grid[r + 1][c + 1],
                grid[r + 1][c]
            ])

def create_plant():
    bm = bmesh.new()
    random.seed(101)
    
    # Layer configs: (count, leaf_len_range, leaf_width_range, tilt_deg_range, rad_offset)
    layers = [
        # Outer ring - large leaves arching low over planter rim
        (10, (0.40, 0.48), (0.16, 0.20), (62, 75), 0.12),
        # Middle ring - medium leaves at balanced angle
        (9,  (0.32, 0.40), (0.13, 0.17), (42, 58), 0.08),
        # Inner ring - smaller upright leaves
        (7,  (0.24, 0.30), (0.10, 0.13), (22, 38), 0.04),
        # Core shoots - young central leaves
        (4,  (0.15, 0.20), (0.06, 0.09), (8, 18), 0.01),
    ]
    
    golden_angle = 137.508 * (math.pi / 180.0)
    leaf_counter = 0
    
    for count, l_range, w_range, tilt_range, rad_dist in layers:
        for _ in range(count):
            angle = leaf_counter * golden_angle + random.uniform(-0.08, 0.08)
            dist = rad_dist + random.uniform(-0.015, 0.015)
            
            # Base position firmly rooted inside soil Z (soil surface is ~0.15-0.16)
            root_x = math.cos(angle) * dist
            root_y = math.sin(angle) * dist
            root_z = 0.13 + random.uniform(-0.005, 0.005)
            root_pos = Vector((root_x, root_y, root_z))
            
            l_len = random.uniform(*l_range)
            l_wid = random.uniform(*w_range)
            stem_len = l_len * random.uniform(0.35, 0.45)
            tilt_deg = random.uniform(*tilt_range)
            
            add_leaf_geometry(bm, root_pos, angle, tilt_deg, l_len, l_wid, stem_len)
            leaf_counter += 1

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Plant_Foliage_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Plant_Foliage", mesh)
    bpy.context.collection.objects.link(obj)

    for poly in mesh.polygons:
        poly.use_smooth = True

    obj.data.materials.append(mat_leaf)
    return obj

# -----------------------------------------------------------------------------
# Build Scene Assemblies
# -----------------------------------------------------------------------------
planter_obj = create_planter()
soil_obj = create_soil()
plant_obj = create_plant()

# Set active object
bpy.ops.object.select_all(action='DESELECT')
planter_obj.select_set(True)
bpy.context.view_layer.objects.active = planter_obj