import math
import random
import bmesh
import bpy
from mathutils import Matrix, Vector

# ------------------------------------------------------------------------------
# Clear default scene
# ------------------------------------------------------------------------------
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

# ------------------------------------------------------------------------------
# Materials Setup
# ------------------------------------------------------------------------------
def create_material(name, color, roughness=0.3):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
    return mat

mat_container = create_material("Pastel_Lavender", (0.58, 0.50, 0.72, 1.0), roughness=0.32)
mat_soil = create_material("Dark_Soil", (0.04, 0.025, 0.015, 1.0), roughness=0.90)
mat_leaf = create_material("Lush_Green_Leaf", (0.03, 0.17, 0.04, 1.0), roughness=0.25)

# ------------------------------------------------------------------------------
# Helper: Create Squircle Quad Grid Disk in BMesh
# ------------------------------------------------------------------------------
def create_squircle_disk(bm, radius, z_height, res=8):
    """
    Creates a 100% quad circular disk using squircle mapping of a res x res grid.
    Returns the ordered perimeter vertices (4 * res verts).
    """
    grid = []
    for i in range(res + 1):
        row = []
        u = (i / res) * 2.0 - 1.0
        for j in range(res + 1):
            v = (j / res) * 2.0 - 1.0
            
            # Squircle mapping to map square [-1, 1]^2 smoothly to unit disk
            x = radius * u * math.sqrt(max(0.0, 1.0 - 0.5 * v * v))
            y = radius * v * math.sqrt(max(0.0, 1.0 - 0.5 * u * u))
            
            vert = bm.verts.new((x, y, z_height))
            row.append(vert)
        grid.append(row)
        
    for i in range(res):
        for j in range(res):
            bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
            
    # Collect boundary verts in perimeter loop order
    perim = []
    for j in range(res): perim.append(grid[0][j])
    for i in range(res): perim.append(grid[i][res])
    for j in range(res, 0, -1): perim.append(grid[res][j])
    for i in range(res, 0, -1): perim.append(grid[i][0])
    
    return perim

# ------------------------------------------------------------------------------
# 1. Container Construction (Wide Shallow Bowl)
# ------------------------------------------------------------------------------
def build_bowl():
    bm = bmesh.new()
    res = 8  # 4 * 8 = 32 boundary verts
    N = 4 * res
    
    # Bottom Base Disk
    r_base = 0.16
    perim_bottom = create_squircle_disk(bm, r_base, 0.000, res=res)
    
    # Outer & Inner profile rings (radius, z)
    profile = [
        (0.24, 0.012),   # Outer lower curve
        (0.32, 0.045),   # Outer mid curve
        (0.37, 0.088),   # Outer upper curve
        (0.39, 0.120),   # Outer rim lip
        (0.385, 0.132),  # Rim top peak
        (0.375, 0.128),  # Inner rim lip
        (0.355, 0.105),  # Inner upper wall
        (0.315, 0.060),  # Inner mid wall
        (0.250, 0.025),  # Inner floor edge
    ]
    
    prev_ring = perim_bottom
    for r, z in profile:
        new_ring = []
        for idx in range(N):
            ang = (idx / N) * 2.0 * math.pi
            v = bm.verts.new((r * math.cos(ang), r * math.sin(ang), z))
            new_ring.append(v)
            
        for idx in range(N):
            idx_next = (idx + 1) % N
            bm.faces.new((prev_ring[idx], prev_ring[idx_next], new_ring[idx_next], new_ring[idx]))
        prev_ring = new_ring
        
    # Inner Floor Disk
    perim_floor = create_squircle_disk(bm, 0.250, 0.025, res=res)
    
    # Bridge inner floor perimeter to inner wall bottom ring
    for idx in range(N):
        idx_next = (idx + 1) % N
        bm.faces.new((prev_ring[idx], prev_ring[idx_next], perim_floor[idx_next], perim_floor[idx]))
        
    return bm

bm_bowl = build_bowl()
mesh_bowl = bpy.data.meshes.new("Bowl_Mesh")
bm_bowl.to_mesh(mesh_bowl)
bm_bowl.free()

obj_bowl = bpy.data.objects.new("Wide_Lavender_Bowl", mesh_bowl)
bpy.context.collection.objects.link(obj_bowl)
obj_bowl.data.materials.append(mat_container)

for p in mesh_bowl.polygons:
    p.use_smooth = True

mod_bowl = obj_bowl.modifiers.new(name="Subsurf", type='SUBSURF')
mod_bowl.levels = 2
mod_bowl.render_levels = 2

# ------------------------------------------------------------------------------
# 2. Soil Surface Construction
# ------------------------------------------------------------------------------
def build_soil():
    bm = bmesh.new()
    res = 10
    r_soil = 0.365
    z_base = 0.112
    
    grid = []
    random.seed(42)
    for i in range(res + 1):
        row = []
        u = (i / res) * 2.0 - 1.0
        for j in range(res + 1):
            v = (j / res) * 2.0 - 1.0
            
            x = r_soil * u * math.sqrt(max(0.0, 1.0 - 0.5 * v * v))
            y = r_soil * v * math.sqrt(max(0.0, 1.0 - 0.5 * u * u))
            
            # Center mounding and fine organic noise
            r_norm = math.sqrt((x / r_soil)**2 + (y / r_soil)**2)
            mound = 0.016 * max(0.0, 1.0 - r_norm**1.5)
            noise = random.uniform(-0.0015, 0.0015)
            
            vert = bm.verts.new((x, y, z_base + mound + noise))
            row.append(vert)
        grid.append(row)
        
    for i in range(res):
        for j in range(res):
            bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
            
    return bm

bm_soil = build_soil()
mesh_soil = bpy.data.meshes.new("Soil_Mesh")
bm_soil.to_mesh(mesh_soil)
bm_soil.free()

obj_soil = bpy.data.objects.new("Container_Soil", mesh_soil)
bpy.context.collection.objects.link(obj_soil)
obj_soil.data.materials.append(mat_soil)

for p in mesh_soil.polygons:
    p.use_smooth = True

mod_soil = obj_soil.modifiers.new(name="Subsurf", type='SUBSURF')
mod_soil.levels = 1
mod_soil.render_levels = 1

# ------------------------------------------------------------------------------
# 3. Live Plant Foliage Construction
# ------------------------------------------------------------------------------
def add_leaf_structure(bm, crown_pos, length, max_width, yaw_deg, pitch_deg, roll_deg, arch_amt, fold_amt, wave_amt):
    nx = 8
    ny = 16
    
    yaw = math.radians(yaw_deg)
    pitch = math.radians(pitch_deg)
    roll = math.radians(roll_deg)
    rot_mat = Matrix.Rotation(yaw, 4, 'Z') @ Matrix.Rotation(pitch, 4, 'X') @ Matrix.Rotation(roll, 4, 'Y')
    
    stem_len = length * 0.40
    petiole_end_local = Vector((0.0, stem_len, 0.04 * length))
    petiole_end_world = crown_pos + rot_mat @ petiole_end_local
    
    # --- Petiole (Stem Tube) ---
    stem_segments = 8
    stem_sides = 6
    stem_rings = []
    
    for i in range(stem_segments + 1):
        t = i / stem_segments
        ctrl = crown_pos + rot_mat @ Vector((0.0, stem_len * 0.45, stem_len * 0.55))
        pos = (1 - t)**2 * crown_pos + 2 * (1 - t) * t * ctrl + t**2 * petiole_end_world
        
        tangent = 2 * (1 - t) * (ctrl - crown_pos) + 2 * t * (petiole_end_world - ctrl)
        if tangent.length < 1e-5:
            tangent = Vector((0, 0, 1))
        else:
            tangent.normalize()
            
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.9:
            up = Vector((1, 0, 0))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()
        
        radius = (0.006 * (1.0 - 0.35 * t)) * (length / 0.30)
        
        ring = []
        for s in range(stem_sides):
            ang = s * 2.0 * math.pi / stem_sides
            v_off = (math.cos(ang) * normal + math.sin(ang) * binormal) * radius
            v = bm.verts.new(pos + v_off)
            ring.append(v)
        stem_rings.append(ring)
        
    for i in range(stem_segments):
        for s in range(stem_sides):
            s_next = (s + 1) % stem_sides
            bm.faces.new((stem_rings[i][s], stem_rings[i + 1][s], stem_rings[i + 1][s_next], stem_rings[i][s_next]))
            
    # --- Leaf Blade ---
    blade_grid = []
    for i in range(ny + 1):
        v_frac = i / ny
        row = []
        
        # Broad elongated leaf width envelope
        w_factor = math.sin(math.pi * (v_frac ** 0.55)) * (1.0 - v_frac ** 3.2)
        if v_frac < 0.06:
            w_factor *= (v_frac / 0.06)
        w = max_width * w_factor
        
        y_loc = stem_len + v_frac * length
        z_arch = -arch_amt * (v_frac ** 1.7) * length
        
        for j in range(nx + 1):
            u_frac = (j / nx) * 2.0 - 1.0
            x_loc = u_frac * w
            
            # Midrib V-fold
            z_fold = fold_amt * (abs(u_frac) - 0.5) * w
            # Edge wave ripple
            z_wave = wave_amt * math.sin(v_frac * 14.0 + u_frac * 2.5) * (abs(u_frac) ** 1.4) * w
            
            z_loc = z_arch + z_fold + z_wave
            
            p_world = crown_pos + rot_mat @ Vector((x_loc, y_loc, z_loc))
            v = bm.verts.new(p_world)
            row.append(v)
        blade_grid.append(row)
        
    for i in range(ny):
        for j in range(nx):
            bm.faces.new((blade_grid[i][j], blade_grid[i + 1][j], blade_grid[i + 1][j + 1], blade_grid[i][j + 1]))

bm_plant = bmesh.new()
random.seed(77)

num_leaves = 22
golden_angle = 137.508

for i in range(num_leaves):
    t = i / (num_leaves - 1)  # 0 (center/youngest) to 1 (outer/oldest)
    
    yaw = i * golden_angle + random.uniform(-8.0, 8.0)
    
    # Crown anchor offset in soil center
    r_anchor = 0.01 + 0.08 * math.sqrt(t)
    yaw_rad = math.radians(yaw)
    crown_pos = Vector((r_anchor * math.cos(yaw_rad), r_anchor * math.sin(yaw_rad), 0.120))
    
    # Proportions according to leaf age
    length = 0.20 + 0.22 * (t ** 0.75)
    max_width = 0.075 + 0.095 * (t ** 0.75)
    
    pitch = 18.0 + 58.0 * (t ** 0.85) + random.uniform(-3.0, 3.0)
    roll = random.uniform(-10.0, 10.0)
    
    arch_amt = 0.25 + 0.35 * t
    fold_amt = 0.35 - 0.15 * t
    wave_amt = 0.08 + 0.12 * t
    
    add_leaf_structure(bm_plant, crown_pos, length, max_width, yaw, pitch, roll, arch_amt, fold_amt, wave_amt)

mesh_plant = bpy.data.meshes.new("Plant_Mesh")
bm_plant.to_mesh(mesh_plant)
bm_plant.free()

obj_plant = bpy.data.objects.new("Live_Plant_Foliage", mesh_plant)
bpy.context.collection.objects.link(obj_plant)
obj_plant.data.materials.append(mat_leaf)

for p in mesh_plant.polygons:
    p.use_smooth = True

mod_plant = obj_plant.modifiers.new(name="Subsurf", type='SUBSURF')
mod_plant.levels = 1
mod_plant.render_levels = 1

# Select bowl as active object
bpy.ops.object.select_all(action='DESELECT')
obj_bowl.select_set(True)
bpy.context.view_layer.objects.active = obj_bowl
