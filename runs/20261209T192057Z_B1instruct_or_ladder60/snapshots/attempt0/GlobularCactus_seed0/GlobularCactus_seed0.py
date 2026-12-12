import math
import random
import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

# Set deterministic random seed
random.seed(42)

# -----------------------------------------------------------------------------
# 1. SCENE CLEANUP
# -----------------------------------------------------------------------------
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

# -----------------------------------------------------------------------------
# 2. MATERIALS SETUP
# -----------------------------------------------------------------------------
def create_material(name, color, roughness=0.4, subsurface=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = None
    for n in nodes:
        if n.type == "BSDF_PRINCIPLED":
            bsdf = n
            break
    if bsdf:
        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = color
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = roughness
        if subsurface > 0 and "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = subsurface
    return mat

mat_body = create_material("Cactus_Body_Mat", (0.11, 0.36, 0.15, 1.0), roughness=0.35, subsurface=0.08)
mat_spines = create_material("Spines_Mat", (0.95, 0.93, 0.85, 1.0), roughness=0.25)
mat_wool = create_material("Wool_Mat", (0.88, 0.85, 0.76, 1.0), roughness=0.90)

# -----------------------------------------------------------------------------
# 3. MESH GENERATION HELPERS
# -----------------------------------------------------------------------------
def cap_ring_with_quads(bm, ring_verts, center_z_offset=0.0):
    """Caps a closed loop of 2M vertices using an inset ring and quad strips (0 triangles)."""
    num_v = len(ring_verts)
    if num_v % 2 != 0:
        return

    center = Vector((0.0, 0.0, 0.0))
    for v in ring_verts:
        center += v.co
    center /= num_v
    center.z += center_z_offset

    # Inset ring
    inset_verts = []
    for v in ring_verts:
        pos = center + (v.co - center) * 0.35
        iv = bm.verts.new(pos)
        inset_verts.append(iv)

    # Bridge outer ring to inset ring with quads
    for k in range(num_v):
        k_next = (k + 1) % num_v
        v1 = ring_verts[k]
        v2 = ring_verts[k_next]
        v3 = inset_verts[k_next]
        v4 = inset_verts[k]
        bm.faces.new((v1, v2, v3, v4))

    # Fill inner ring with parallel quad strips
    M = num_v // 2
    for k in range(M - 1):
        v1 = inset_verts[k]
        v2 = inset_verts[k + 1]
        v3 = inset_verts[2 * M - 2 - k]
        v4 = inset_verts[2 * M - 1 - k]
        bm.faces.new((v1, v2, v3, v4))

def add_spine(bm, origin, dir_vec, curve_vec, length, r_base, r_tip, num_sides=4, num_seg=3):
    """Creates a curved tapered spine with pure quad topology."""
    dir_vec = dir_vec.normalized()
    if abs(dir_vec.z) < 0.9:
        u_vec = dir_vec.cross(Vector((0, 0, 1))).normalized()
    else:
        u_vec = dir_vec.cross(Vector((1, 0, 0))).normalized()
    v_vec = dir_vec.cross(u_vec).normalized()

    rings = []
    for s in range(num_seg + 1):
        t = s / num_seg
        r = r_base * (1.0 - t) + r_tip * t
        pos = origin + dir_vec * (length * t) + curve_vec * (t ** 1.5)

        ring_v = []
        for k in range(num_sides):
            angle = 2.0 * math.pi * k / num_sides + math.pi / 4.0
            off = (u_vec * math.cos(angle) + v_vec * math.sin(angle)) * r
            v = bm.verts.new(pos + off)
            ring_v.append(v)
        rings.append(ring_v)

    # Side quads
    for s in range(num_seg):
        for k in range(num_sides):
            k_next = (k + 1) % num_sides
            v1 = rings[s][k]
            v2 = rings[s][k_next]
            v3 = rings[s + 1][k_next]
            v4 = rings[s + 1][k]
            bm.faces.new((v1, v2, v3, v4))

    # Base cap (1 quad)
    bm.faces.new((rings[0][3], rings[0][2], rings[0][1], rings[0][0]))
    # Tip cap (1 quad)
    bm.faces.new((rings[num_seg][0], rings[num_seg][1], rings[num_seg][2], rings[num_seg][3]))

def add_wool_cushion(bm, origin, normal, radius=0.022, height=0.010):
    """Adds a small woolly pad cushion at an areole (3x3 quads)."""
    n = normal.normalized()
    if abs(n.z) < 0.9:
        u = n.cross(Vector((0, 0, 1))).normalized()
    else:
        u = n.cross(Vector((1, 0, 0))).normalized()
    v = n.cross(u).normalized()

    grid_size = 3
    verts_grid = []
    for row in range(grid_size + 1):
        row_v = []
        fy = (row / grid_size - 0.5) * 2.0
        for col in range(grid_size + 1):
            fx = (col / grid_size - 0.5) * 2.0
            dist = math.sqrt(fx * fx + fy * fy)
            dist_factor = math.cos(min(dist, 1.0) * math.pi * 0.5)

            pos = origin + u * (fx * radius) + v * (fy * radius) + n * (height * dist_factor)
            jitter = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))) * 0.0015
            vert = bm.verts.new(pos + jitter)
            row_v.append(vert)
        verts_grid.append(row_v)

    for row in range(grid_size):
        for col in range(grid_size):
            v1 = verts_grid[row][col]
            v2 = verts_grid[row][col + 1]
            v3 = verts_grid[row + 1][col + 1]
            v4 = verts_grid[row + 1][col]
            bm.faces.new((v1, v2, v3, v4))

# -----------------------------------------------------------------------------
# 4. CACTUS BODY CREATION
# -----------------------------------------------------------------------------
num_ribs = 22
sub_per_rib = 4
num_cols = num_ribs * sub_per_rib
num_rings = 36
r_max = 0.55
height = 0.72

bm_body = bmesh.new()
vert_grid = []
areole_data = []  # List of (position, normal, tangent, bitangent)

for i in range(num_rings):
    t = i / (num_rings - 1)
    theta = math.pi * (0.07 + 0.86 * t)
    base_r = r_max * (math.sin(theta) ** 0.55)
    z = (t - 0.5) * height

    # Sunken crown at top
    if t > 0.85:
        factor = (t - 0.85) / 0.15
        z -= 0.05 * (factor ** 2)
        base_r *= (1.0 - 0.12 * (factor ** 1.5))
    # Slight inward curve at bottom
    if t < 0.12:
        factor = (0.12 - t) / 0.12
        z += 0.02 * (factor ** 2)
        base_r *= (1.0 - 0.08 * (factor ** 1.5))

    ring_verts = []
    for j in range(num_cols):
        phi = (2.0 * math.pi * j) / num_cols
        rib_phase = num_ribs * phi
        cos_val = math.cos(rib_phase)

        # Sharp crests, rounded valleys
        if cos_val >= 0:
            mod = cos_val ** 0.65
        else:
            mod = -((-cos_val) ** 0.65)

        rib_amp = 0.075 * base_r * (math.sin(theta) ** 0.5)
        r = base_r + rib_amp * mod

        x = r * math.cos(phi)
        y = r * math.sin(phi)
        v = bm_body.verts.new((x, y, z))
        ring_verts.append(v)

    vert_grid.append(ring_verts)

# Quads between rings
for i in range(num_rings - 1):
    for j in range(num_cols):
        j_next = (j + 1) % num_cols
        v1 = vert_grid[i][j]
        v2 = vert_grid[i][j_next]
        v3 = vert_grid[i + 1][j_next]
        v4 = vert_grid[i + 1][j]
        bm_body.faces.new((v1, v2, v3, v4))

# Quad caps for poles
cap_ring_with_quads(bm_body, vert_grid[0], center_z_offset=0.01)
cap_ring_with_quads(bm_body, vert_grid[-1], center_z_offset=-0.01)

# Recalculate normals
bmesh.ops.recalc_face_normals(bm_body, faces=bm_body.faces)

# Extract Areole Locations along Rib Crests (j = 0, 4, 8, ...)
for rib in range(num_ribs):
    j_crest = rib * sub_per_rib
    for i in range(4, num_rings - 4, 2):
        pos = vert_grid[i][j_crest].co.copy()
        
        # Tangents for frame calculation
        pos_up = vert_grid[i + 1][j_crest].co
        pos_down = vert_grid[i - 1][j_crest].co
        j_left = (j_crest - 1) % num_cols
        j_right = (j_crest + 1) % num_cols
        pos_left = vert_grid[i][j_left].co
        pos_right = vert_grid[i][j_right].co

        tangent_v = (pos_up - pos_down).normalized()
        tangent_h = (pos_right - pos_left).normalized()
        normal = tangent_h.cross(tangent_v).normalized()
        bitangent = normal.cross(tangent_v).normalized()

        areole_data.append((pos, normal, tangent_v, bitangent))

# Create Body Object
mesh_body = bpy.data.meshes.new("Cactus_Body_Mesh")
bm_body.to_mesh(mesh_body)
bm_body.free()

obj_body = bpy.data.objects.new("Cactus_Body", mesh_body)
bpy.context.scene.collection.objects.link(obj_body)
obj_body.data.materials.append(mat_body)

# Set smooth shading
for f in mesh_body.polygons:
    f.use_smooth = True

# Add Subdivision Surface Modifier for clean high-fidelity curves
subsurf = obj_body.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 2

# -----------------------------------------------------------------------------
# 5. AREOLE WOOL CUSHIONS GENERATION
# -----------------------------------------------------------------------------
bm_wool = bmesh.new()

for pos, normal, tangent, bitangent in areole_data:
    add_wool_cushion(bm_wool, pos, normal, radius=0.024, height=0.011)

# Crown Wool (dense felt tufts in top sunken crown)
crown_z = (num_rings - 5) / (num_rings - 1) * height - 0.5 * height
for k in range(32):
    angle = random.uniform(0, 2.0 * math.pi)
    dist = random.uniform(0.02, 0.14)
    c_x = dist * math.cos(angle)
    c_y = dist * math.sin(angle)
    c_z = crown_z - (dist * 0.25) ** 1.5 + random.uniform(-0.01, 0.01)

    c_pos = Vector((c_x, c_y, c_z))
    c_norm = Vector((c_x, c_y, 0.3)).normalized()
    add_wool_cushion(bm_wool, c_pos, c_norm, radius=0.030, height=0.015)

mesh_wool = bpy.data.meshes.new("Cactus_Wool_Mesh")
bm_wool.to_mesh(mesh_wool)
bm_wool.free()

obj_wool = bpy.data.objects.new("Cactus_Wool", mesh_wool)
bpy.context.scene.collection.objects.link(obj_wool)
obj_wool.data.materials.append(mat_wool)

for f in mesh_wool.polygons:
    f.use_smooth = True

# -----------------------------------------------------------------------------
# 6. SPINES GENERATION
# -----------------------------------------------------------------------------
bm_spines = bmesh.new()

for pos, normal, tangent, bitangent in areole_data:
    # 1. Central Spines (Thicker, longer, pointing outward)
    # Spine 1: Upper Central
    dir_c1 = (normal * 0.9 + tangent * 0.3 + bitangent * 0.1).normalized()
    curve_c1 = -tangent * 0.035 + normal * 0.01
    add_spine(bm_spines, pos, dir_c1, curve_c1, length=0.17, r_base=0.009, r_tip=0.0008)

    # Spine 2: Lower Central
    dir_c2 = (normal * 0.95 - tangent * 0.2 - bitangent * 0.1).normalized()
    curve_c2 = tangent * 0.025
    add_spine(bm_spines, pos, dir_c2, curve_c2, length=0.14, r_base=0.008, r_tip=0.0008)

    # 2. Radial Spines (Fan radiating outwards, hugging surface)
    num_radials = 9
    for r_idx in range(num_radials):
        angle = (2.0 * math.pi * r_idx / num_radials) + random.uniform(-0.15, 0.15)
        rad_dir_local = (bitangent * math.cos(angle) + tangent * math.sin(angle)).normalized()

        dir_r = (normal * 0.35 + rad_dir_local * 0.92).normalized()
        curve_r = -rad_dir_local * 0.025 - normal * 0.015
        length_r = random.uniform(0.10, 0.14)

        add_spine(bm_spines, pos, dir_r, curve_r, length=length_r, r_base=0.005, r_tip=0.0006)

# Young dense crown spines
for k in range(24):
    angle = (2.0 * math.pi * k / 24) + random.uniform(-0.1, 0.1)
    dist = random.uniform(0.04, 0.12)
    c_x = dist * math.cos(angle)
    c_y = dist * math.sin(angle)
    c_z = crown_z - (dist * 0.2) + random.uniform(-0.005, 0.005)

    pos = Vector((c_x, c_y, c_z))
    dir_spin = Vector((c_x * 0.5, c_y * 0.5, 0.8)).normalized()
    curve_spin = Vector((-c_x * 0.1, -c_y * 0.1, 0.02))

    add_spine(bm_spines, pos, dir_spin, curve_spin, length=0.11, r_base=0.006, r_tip=0.0006)

mesh_spines = bpy.data.meshes.new("Cactus_Spines_Mesh")
bm_spines.to_mesh(mesh_spines)
bm_spines.free()

obj_spines = bpy.data.objects.new("Cactus_Spines", mesh_spines)
bpy.context.scene.collection.objects.link(obj_spines)
obj_spines.data.materials.append(mat_spines)

for f in mesh_spines.polygons:
    f.use_smooth = True

# -----------------------------------------------------------------------------
# 7. HIERARCHY ASSEMBLY
# -----------------------------------------------------------------------------
obj_wool.parent = obj_body
obj_spines.parent = obj_body

bpy.context.view_layer.objects.active = obj_body
obj_body.select_set(True)
obj_wool.select_set(True)
obj_spines.select_set(True)
