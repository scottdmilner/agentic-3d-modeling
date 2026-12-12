import math
import random
import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

# ------------------------------------------------------------------------------
# Scene Reset
# ------------------------------------------------------------------------------
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

# ------------------------------------------------------------------------------
# Materials Setup
# ------------------------------------------------------------------------------
# 1. Container Material: Satin Pastel Lavender
mat_container = bpy.data.materials.new(name="Pastel_Lavender")
mat_container.use_nodes = True
nodes_c = mat_container.node_tree.nodes
principled_c = nodes_c.get("Principled BSDF")
if principled_c:
    # Pastel lavender color in linear RGB space
    principled_c.inputs["Base Color"].default_value = (0.52, 0.45, 0.68, 1.0)
    principled_c.inputs["Roughness"].default_value = 0.25

# 2. Soil Material: Dark Organic Soil
mat_soil = bpy.data.materials.new(name="Dark_Soil")
mat_soil.use_nodes = True
nodes_s = mat_soil.node_tree.nodes
principled_s = nodes_s.get("Principled BSDF")
if principled_s:
    principled_s.inputs["Base Color"].default_value = (0.04, 0.025, 0.015, 1.0)
    principled_s.inputs["Roughness"].default_value = 0.90

# 3. Leaf Material: Rich Tropical Green
mat_leaf = bpy.data.materials.new(name="Lush_Green_Leaf")
mat_leaf.use_nodes = True
nodes_l = mat_leaf.node_tree.nodes
principled_l = nodes_l.get("Principled BSDF")
if principled_l:
    principled_l.inputs["Base Color"].default_value = (0.02, 0.18, 0.035, 1.0)
    principled_l.inputs["Roughness"].default_value = 0.28
    if "Subsurface Weight" in principled_l.inputs:
        principled_l.inputs["Subsurface Weight"].default_value = 0.12
    if "Subsurface Color" in principled_l.inputs:
        principled_l.inputs["Subsurface Color"].default_value = (0.05, 0.35, 0.05, 1.0)

# ------------------------------------------------------------------------------
# 1. Container Construction (Wide Shallow Bowl)
# ------------------------------------------------------------------------------
def build_bowl_mesh():
    bm = bmesh.new()

    res = 4
    size_base = 0.11
    grid_bottom = []

    # Outer base grid
    for i in range(res + 1):
        row = []
        y = -size_base + (2 * size_base * i / res)
        for j in range(res + 1):
            x = -size_base + (2 * size_base * j / res)
            v = bm.verts.new((x, y, 0.0))
            row.append(v)
        grid_bottom.append(row)

    for i in range(res):
        for j in range(res):
            bm.faces.new((grid_bottom[i][j], grid_bottom[i + 1][j], grid_bottom[i + 1][j + 1], grid_bottom[i][j + 1]))

    # Perimeter vertices order
    perim_bottom = []
    for j in range(res): perim_bottom.append(grid_bottom[0][j])
    for i in range(res): perim_bottom.append(grid_bottom[i][res])
    for j in range(res, 0, -1): perim_bottom.append(grid_bottom[res][j])
    for i in range(res, 0, -1): perim_bottom.append(grid_bottom[i][0])

    N = len(perim_bottom)
    r_base = 0.15
    for idx, v in enumerate(perim_bottom):
        ang = (idx / N) * 2 * math.pi
        v.co.x = r_base * math.cos(ang)
        v.co.y = r_base * math.sin(ang)
        v.co.z = 0.0

    # Curve profile (radius, z) for double-walled bowl
    profile = [
        (0.23, 0.025),
        (0.32, 0.065),
        (0.38, 0.105),
        (0.40, 0.130),   # Outer rim top
        (0.39, 0.138),   # Smooth rim curve
        (0.375, 0.130),  # Inner rim top
        (0.35, 0.090),
        (0.28, 0.045),
        (0.18, 0.020),
        (0.15, 0.015)    # Inner floor edge
    ]

    prev_ring = perim_bottom
    for r, z in profile:
        new_ring = []
        for idx in range(N):
            ang = (idx / N) * 2 * math.pi
            v = bm.verts.new((r * math.cos(ang), r * math.sin(ang), z))
            new_ring.append(v)

        for idx in range(N):
            idx_next = (idx + 1) % N
            bm.faces.new((prev_ring[idx], prev_ring[idx_next], new_ring[idx_next], new_ring[idx]))
        prev_ring = new_ring

    # Inner floor quad grid
    grid_inner = []
    size_inner = 0.11
    z_floor = 0.015
    for i in range(res + 1):
        row = []
        y = -size_inner + (2 * size_inner * i / res)
        for j in range(res + 1):
            x = -size_inner + (2 * size_inner * j / res)
            v = bm.verts.new((x, y, z_floor))
            row.append(v)
        grid_inner.append(row)

    for i in range(res):
        for j in range(res):
            bm.faces.new((grid_inner[i][j], grid_inner[i + 1][j], grid_inner[i + 1][j + 1], grid_inner[i][j + 1]))

    perim_inner = []
    for j in range(res): perim_inner.append(grid_inner[0][j])
    for i in range(res): perim_inner.append(grid_inner[i][res])
    for j in range(res, 0, -1): perim_inner.append(grid_inner[res][j])
    for i in range(res, 0, -1): perim_inner.append(grid_inner[i][0])

    r_inner = 0.15
    for idx, v in enumerate(perim_inner):
        ang = (idx / N) * 2 * math.pi
        v.co.x = r_inner * math.cos(ang)
        v.co.y = r_inner * math.sin(ang)

    for idx in range(N):
        idx_next = (idx + 1) % N
        bm.faces.new((prev_ring[idx], prev_ring[idx_next], perim_inner[idx_next], perim_inner[idx]))

    bm.verts.ensure_lookup_table()
    return bm

bm_bowl = build_bowl_mesh()
mesh_bowl = bpy.data.meshes.new("Bowl_Mesh")
bm_bowl.to_mesh(mesh_bowl)
bm_bowl.free()

obj_bowl = bpy.data.objects.new("Wide_Lavender_Bowl", mesh_bowl)
bpy.context.collection.objects.link(obj_bowl)
obj_bowl.data.materials.append(mat_container)

# Smooth shading & Subsurf modifier
for poly in mesh_bowl.polygons:
    poly.use_smooth = True

mod_sub_bowl = obj_bowl.modifiers.new(name="Subsurf", type='SUBSURF')
mod_sub_bowl.levels = 2
mod_sub_bowl.render_levels = 2

# ------------------------------------------------------------------------------
# 2. Soil Surface Construction
# ------------------------------------------------------------------------------
def build_soil_mesh():
    bm = bmesh.new()
    res = 6
    r_soil = 0.368
    z_soil_base = 0.118

    grid = []
    size = 0.25
    for i in range(res + 1):
        row = []
        y = -size + (2 * size * i / res)
        for j in range(res + 1):
            x = -size + (2 * size * j / res)
            v = bm.verts.new((x, y, z_soil_base))
            row.append(v)
        grid.append(row)

    for i in range(res):
        for j in range(res):
            bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))

    perim = []
    for j in range(res): perim.append(grid[0][j])
    for i in range(res): perim.append(grid[i][res])
    for j in range(res, 0, -1): perim.append(grid[res][j])
    for i in range(res, 0, -1): perim.append(grid[i][0])

    N = len(perim)
    for idx, v in enumerate(perim):
        ang = (idx / N) * 2 * math.pi
        v.co.x = r_soil * math.cos(ang)
        v.co.y = r_soil * math.sin(ang)

    random.seed(101)
    for v in bm.verts:
        r = math.sqrt(v.co.x ** 2 + v.co.y ** 2)
        factor = max(0.0, 1.0 - (r / r_soil) ** 1.4)
        v.co.z += 0.018 * factor + random.uniform(-0.002, 0.002)

    bm.verts.ensure_lookup_table()
    return bm

bm_soil = build_soil_mesh()
mesh_soil = bpy.data.meshes.new("Soil_Mesh")
bm_soil.to_mesh(mesh_soil)
bm_soil.free()

obj_soil = bpy.data.objects.new("Container_Soil", mesh_soil)
bpy.context.collection.objects.link(obj_soil)
obj_soil.data.materials.append(mat_soil)

for poly in mesh_soil.polygons:
    poly.use_smooth = True

# ------------------------------------------------------------------------------
# 3. Foliage Generation (Broad Elongated Leaves)
# ------------------------------------------------------------------------------
def build_leaf_blade_bmesh(length, width, fold_deg, arch_amount, wave_amp):
    bm = bmesh.new()
    nx, ny = 8, 16

    verts_grid = []
    for i in range(ny + 1):
        v_frac = i / ny
        row = []

        # Elongated broad leaf profile
        w = width * math.sin(math.pi * (v_frac ** 0.55)) * (1.0 - (v_frac ** 3.8))
        if v_frac < 0.06:
            w *= (v_frac / 0.06)

        # Longitudinal arching
        z_arch = -arch_amount * (v_frac ** 1.7) + 0.025 * math.sin(math.pi * v_frac)
        y_pos = v_frac * length

        for j in range(nx + 1):
            u_frac = (j / nx) * 2.0 - 1.0
            x_pos = u_frac * w

            # Midrib V-fold
            fold_rad = math.radians(fold_deg * (1.0 - 0.5 * v_frac))
            z_fold = -abs(u_frac) * w * math.tan(fold_rad)

            # Edge ruffles
            z_wave = wave_amp * math.sin(i * 1.5 + j * 0.8) * (abs(u_frac) ** 1.3)

            z_pos = z_arch + z_fold + z_wave
            v = bm.verts.new((x_pos, y_pos, z_pos))
            row.append(v)
        verts_grid.append(row)

    for i in range(ny):
        for j in range(nx):
            bm.faces.new((verts_grid[i][j], verts_grid[i + 1][j], verts_grid[i + 1][j + 1], verts_grid[i][j + 1]))

    bm.verts.ensure_lookup_table()
    return bm

def build_petiole_bmesh(p_start, p_end, control_bend, r_start=0.007, r_end=0.004, segments=8, sides=6):
    bm = bmesh.new()
    rings_verts = []

    for i in range(segments + 1):
        t = i / segments
        pos = (1 - t)**2 * p_start + 2 * (1 - t) * t * control_bend + t**2 * p_end

        tangent = 2 * (1 - t) * (control_bend - p_start) + 2 * t * (p_end - control_bend)
        if tangent.length < 1e-5:
            tangent = Vector((0, 0, 1))
        else:
            tangent.normalize()

        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.92:
            up = Vector((1, 0, 0))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()

        radius = r_start * (1 - t) + r_end * t

        ring = []
        for s in range(sides):
            angle = (s / sides) * 2 * math.pi
            v_offset = (math.cos(angle) * normal + math.sin(angle) * binormal) * radius
            v = bm.verts.new(pos + v_offset)
            ring.append(v)
        rings_verts.append(ring)

    for i in range(segments):
        for s in range(sides):
            s_next = (s + 1) % sides
            bm.faces.new((rings_verts[i][s], rings_verts[i + 1][s], rings_verts[i + 1][s_next], rings_verts[i][s_next]))

    bm.verts.ensure_lookup_table()
    return bm

# Assemble full plant foliage mesh
bm_plant = bmesh.new()
random.seed(55)

num_leaves = 18
for i in range(num_leaves):
    t = i / (num_leaves - 1)  # 0 (center/young) to 1 (outer/older)

    # Phyllotaxis angle + noise
    golden_angle = 137.508
    yaw = math.radians(i * golden_angle + random.uniform(-10, 10))

    # Radial distance from soil center
    r_soil_anchor = 0.01 + 0.12 * math.sqrt(t)
    soil_anchor = Vector((r_soil_anchor * math.cos(yaw), r_soil_anchor * math.sin(yaw), 0.125))

    # Proportions based on leaf age
    leaf_length = 0.22 + 0.24 * (t ** 0.7)
    leaf_width = 0.08 + 0.09 * (t ** 0.7)
    stem_length = 0.10 + 0.18 * t

    # Orientation angles
    tilt = math.radians(20.0 + 62.0 * (t ** 0.8) + random.uniform(-4, 4))
    roll = math.radians(random.uniform(-12, 12))

    # 1. Generate Leaf Blade
    fold_angle = 24.0 - 10.0 * t
    arch_amount = 0.04 + 0.10 * t
    wave_amp = 0.003 + 0.006 * t
    bm_leaf = build_leaf_blade_bmesh(leaf_length, leaf_width, fold_angle, arch_amount, wave_amp)

    # Transformation Matrix for Leaf
    rot_mat = Matrix.Rotation(yaw, 4, 'Z') @ Matrix.Rotation(tilt, 4, 'X') @ Matrix.Rotation(roll, 4, 'Y')
    
    # Petiole end connects to leaf base
    petiole_end = soil_anchor + rot_mat @ Vector((0, stem_length * 0.25, 0.02))

    for v in bm_leaf.verts:
        v.co = petiole_end + rot_mat @ v.co

    # 2. Generate Petiole Tube
    ctrl_bend = soil_anchor + Vector((0, 0, stem_length * 0.5)) + rot_mat @ Vector((0, stem_length * 0.3, 0)) * 0.4
    bm_stem = build_petiole_bmesh(soil_anchor, petiole_end, ctrl_bend, r_start=0.007, r_end=0.004)

    # Merge into main plant bmesh
    for v in bm_leaf.verts:
        bm_plant.verts.new(v.co)
    bm_leaf.verts.ensure_lookup_table()
    for f in bm_leaf.faces:
        try:
            bm_plant.faces.new([bm_plant.verts[v.index + len(bm_plant.verts) - len(bm_leaf.verts)] for v in f.verts])
        except ValueError:
            pass

    offset_v = len(bm_plant.verts)
    for v in bm_stem.verts:
        bm_plant.verts.new(v.co)
    bm_stem.verts.ensure_lookup_table()
    for f in bm_stem.faces:
        try:
            bm_plant.faces.new([bm_plant.verts[v.index + offset_v] for v in f.verts])
        except ValueError:
            pass

    bm_leaf.free()
    bm_stem.free()

mesh_plant = bpy.data.meshes.new("Plant_Mesh")
bm_plant.to_mesh(mesh_plant)
bm_plant.free()

obj_plant = bpy.data.objects.new("Live_Plant_Foliage", mesh_plant)
bpy.context.collection.objects.link(obj_plant)
obj_plant.data.materials.append(mat_leaf)

for poly in mesh_plant.polygons:
    poly.use_smooth = True

mod_sub_plant = obj_plant.modifiers.new(name="Subsurf", type='SUBSURF')
mod_sub_plant.levels = 1
mod_sub_plant.render_levels = 1

# ------------------------------------------------------------------------------
# 4. Camera & Lighting Setup (Elevated 3/4 View)
# ------------------------------------------------------------------------------
# Camera
cam_data = bpy.data.cameras.new("ViewCamera")
cam_data.lens = 50
cam_obj = bpy.data.objects.new("ViewCamera", cam_data)
bpy.context.collection.objects.link(cam_obj)

cam_obj.location = (1.15, -1.15, 0.82)
target = Vector((0.0, 0.0, 0.20))
direction = target - cam_obj.location
rot_quat = direction.to_track_quat('-Z', 'Y')
cam_obj.rotation_euler = rot_quat.to_euler()
bpy.context.scene.camera = cam_obj

# Key Light
key_light_data = bpy.data.lights.new("KeyLight", type='AREA')
key_light_data.energy = 140.0
key_light_data.size = 1.2
key_light_obj = bpy.data.objects.new("KeyLight", key_light_data)
key_light_obj.location = (1.4, -1.1, 1.8)
key_light_obj.rotation_euler = (math.radians(45), math.radians(10), math.radians(40))
bpy.context.collection.objects.link(key_light_obj)

# Soft Fill Light
fill_light_data = bpy.data.lights.new("FillLight", type='AREA')
fill_light_data.energy = 45.0
fill_light_data.size = 2.0
fill_light_obj = bpy.data.objects.new("FillLight", fill_light_data)
fill_light_obj.location = (-1.3, -0.9, 1.1)
fill_light_obj.rotation_euler = (math.radians(55), math.radians(-10), math.radians(-50))
bpy.context.collection.objects.link(fill_light_obj)

# Subtle Back/Rim Light
rim_light_data = bpy.data.lights.new("RimLight", type='SPOT')
rim_light_data.energy = 90.0
rim_light_obj = bpy.data.objects.new("RimLight", rim_light_data)
rim_light_obj.location = (0.2, 1.4, 1.6)
rim_light_obj.rotation_euler = (math.radians(-45), 0, 0)
bpy.context.collection.objects.link(rim_light_obj)

# Ensure plant container assembly is selected and active
bpy.ops.object.select_all(action='DESELECT')
obj_bowl.select_set(True)
bpy.context.view_layer.objects.active = obj_bowl
