import math
import random
import bpy
import bmesh
from mathutils import Vector

# Clear default scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for collection in (bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.curves):
    for block in collection:
        collection.remove(block)

# Materials setup
mat_body = bpy.data.materials.new(name="Cactus_Body")
mat_body.use_nodes = True
bsdf_body = mat_body.node_tree.nodes.get("Principled BSDF")
if bsdf_body:
    bsdf_body.inputs["Base Color"].default_value = (0.09, 0.28, 0.11, 1.0)
    bsdf_body.inputs["Roughness"].default_value = 0.35

mat_wool = bpy.data.materials.new(name="Cactus_Wool")
mat_wool.use_nodes = True
bsdf_wool = mat_wool.node_tree.nodes.get("Principled BSDF")
if bsdf_wool:
    bsdf_wool.inputs["Base Color"].default_value = (0.92, 0.90, 0.84, 1.0)
    bsdf_wool.inputs["Roughness"].default_value = 0.95

mat_spine = bpy.data.materials.new(name="Cactus_Spine")
mat_spine.use_nodes = True
bsdf_spine = mat_spine.node_tree.nodes.get("Principled BSDF")
if bsdf_spine:
    bsdf_spine.inputs["Base Color"].default_value = (0.96, 0.96, 0.92, 1.0)
    bsdf_spine.inputs["Roughness"].default_value = 0.2

random.seed(42)

mesh = bpy.data.meshes.new(name="BarrelCactusMesh")
obj = bpy.data.objects.new(name="BarrelCactus", object_data=mesh)
bpy.context.scene.collection.objects.link(obj)

obj.data.materials.append(mat_body)   # Material 0: Green Body
obj.data.materials.append(mat_wool)   # Material 1: Areole Wool
obj.data.materials.append(mat_spine)  # Material 2: White Spines

bm = bmesh.new()

NUM_RIBS = 20
RINGS = 40
SECTORS_PER_RIB = 10
TOTAL_SECTORS = NUM_RIBS * SECTORS_PER_RIB

def get_body_point(u, v):
    sin_v = math.sin(v)
    cos_v = math.cos(v)
    
    c_v = max(0.0001, cos_v)
    r_base = 1.35 * (c_v ** 0.52)
    
    cos_rib = math.cos(NUM_RIBS * u)
    rib_shape = math.copysign(abs(cos_rib) ** 0.75, cos_rib)
    
    r = r_base * (1.0 + 0.13 * rib_shape)
    z = 1.0 * sin_v
    
    if v > 0.42 * math.pi:
        factor = (v - 0.42 * math.pi) / (0.08 * math.pi)
        z -= 0.18 * (factor ** 2)
        r *= (1.0 - 0.1 * factor)
        
    return Vector((r * math.cos(u), r * math.sin(u), z))

# Construct body tube with quad topology
v_min = -0.47 * math.pi
v_max = 0.47 * math.pi

grid_verts = []
for i in range(RINGS + 1):
    v_val = v_min + (v_max - v_min) * i / RINGS
    row = []
    for j in range(TOTAL_SECTORS):
        u_val = 2.0 * math.pi * j / TOTAL_SECTORS
        p = get_body_point(u_val, v_val)
        vert = bm.verts.new(p)
        row.append(vert)
    grid_verts.append(row)

for i in range(RINGS):
    for j in range(TOTAL_SECTORS):
        next_j = (j + 1) % TOTAL_SECTORS
        v1 = grid_verts[i][j]
        v2 = grid_verts[i][next_j]
        v3 = grid_verts[i+1][next_j]
        v4 = grid_verts[i+1][j]
        
        f = bm.faces.new([v1, v2, v3, v4])
        f.material_index = 0
        f.smooth = True

CAP_GRID_N = TOTAL_SECTORS // 4  # 50x50 quad grid matching 200 perimeter vertices exactly

# Boundary traversal sequence mapping the 4 edges of CAP_GRID_N to TOTAL_SECTORS perimeter
perimeter_coords = []
for j in range(CAP_GRID_N // 2, CAP_GRID_N):
    perimeter_coords.append((CAP_GRID_N, j))
for i in range(CAP_GRID_N, 0, -1):
    perimeter_coords.append((i, CAP_GRID_N))
for j in range(CAP_GRID_N, 0, -1):
    perimeter_coords.append((0, j))
for i in range(0, CAP_GRID_N):
    perimeter_coords.append((i, 0))
for j in range(0, CAP_GRID_N // 2):
    perimeter_coords.append((CAP_GRID_N, j))

# Seamless top quad grid cap
top_grid_verts = [[None] * (CAP_GRID_N + 1) for _ in range(CAP_GRID_N + 1)]
for step, (pi_i, pj_j) in enumerate(perimeter_coords):
    top_grid_verts[pi_i][pj_j] = grid_verts[RINGS][step]

for i in range(CAP_GRID_N + 1):
    for j in range(CAP_GRID_N + 1):
        if top_grid_verts[i][j] is None:
            x_norm = -1.0 + 2.0 * i / CAP_GRID_N
            y_norm = -1.0 + 2.0 * j / CAP_GRID_N
            
            X = x_norm * math.sqrt(max(0.0, 1.0 - y_norm**2 / 2.0))
            Y = y_norm * math.sqrt(max(0.0, 1.0 - x_norm**2 / 2.0))
            
            r_disk = math.sqrt(X**2 + Y**2)
            u = math.atan2(Y, X) % (2.0 * math.pi)
            
            p_perim = get_body_point(u, v_max)
            pos = Vector((p_perim.x * r_disk, p_perim.y * r_disk, p_perim.z + 0.12 * (1.0 - r_disk**2)))
            top_grid_verts[i][j] = bm.verts.new(pos)

for i in range(CAP_GRID_N):
    for j in range(CAP_GRID_N):
        f = bm.faces.new([top_grid_verts[i][j], top_grid_verts[i+1][j], top_grid_verts[i+1][j+1], top_grid_verts[i][j+1]])
        f.material_index = 0
        f.smooth = True

# Seamless bottom quad grid cap
bot_grid_verts = [[None] * (CAP_GRID_N + 1) for _ in range(CAP_GRID_N + 1)]
for step, (pi_i, pj_j) in enumerate(perimeter_coords):
    bot_grid_verts[pi_i][pj_j] = grid_verts[0][step]

for i in range(CAP_GRID_N + 1):
    for j in range(CAP_GRID_N + 1):
        if bot_grid_verts[i][j] is None:
            x_norm = -1.0 + 2.0 * i / CAP_GRID_N
            y_norm = -1.0 + 2.0 * j / CAP_GRID_N
            
            X = x_norm * math.sqrt(max(0.0, 1.0 - y_norm**2 / 2.0))
            Y = y_norm * math.sqrt(max(0.0, 1.0 - x_norm**2 / 2.0))
            
            r_disk = math.sqrt(X**2 + Y**2)
            u = math.atan2(Y, X) % (2.0 * math.pi)
            
            p_perim = get_body_point(u, v_min)
            pos = Vector((p_perim.x * r_disk, p_perim.y * r_disk, p_perim.z - 0.12 * (1.0 - r_disk**2)))
            bot_grid_verts[i][j] = bm.verts.new(pos)

for i in range(CAP_GRID_N):
    for j in range(CAP_GRID_N):
        f = bm.faces.new([bot_grid_verts[i][j], bot_grid_verts[i][j+1], bot_grid_verts[i+1][j+1], bot_grid_verts[i+1][j]])
        f.material_index = 0
        f.smooth = True

def get_surface_frame(u, v):
    eps = 0.002
    p = get_body_point(u, v)
    p_u = get_body_point(u + eps, v)
    p_v = get_body_point(u, min(math.pi/2 - 0.001, v + eps))
    
    du = (p_u - p) / eps
    dv = (p_v - p) / eps
    
    normal = du.cross(dv).normalized()
    tangent_v = dv.normalized()
    tangent_u = normal.cross(tangent_v).normalized()
    return p, normal, tangent_u, tangent_v

def add_wool_tuft(bm, pos, normal, radius=0.065, material_index=1):
    up = normal.normalized()
    ref = Vector((0,0,1)) if abs(up.z) < 0.9 else Vector((1,0,0))
    right = up.cross(ref).normalized()
    forward = up.cross(right).normalized()
    
    GRID_SIZE = 4
    grid_verts = []
    for i in range(GRID_SIZE + 1):
        x_n = -1.0 + 2.0 * i / GRID_SIZE
        row = []
        for j in range(GRID_SIZE + 1):
            y_n = -1.0 + 2.0 * j / GRID_SIZE
            
            X = x_n * math.sqrt(max(0.0, 1.0 - y_n**2 / 2.0))
            Y = y_n * math.sqrt(max(0.0, 1.0 - x_n**2 / 2.0))
            
            r2 = min(1.0, X**2 + Y**2)
            Z = math.sqrt(max(0.0, 1.0 - r2)) * 0.5
            
            rx = X * radius + random.uniform(-0.08, 0.08) * radius
            ry = Y * radius + random.uniform(-0.08, 0.08) * radius
            rz = Z * radius + random.uniform(-0.05, 0.08) * radius
            
            p = pos + right * rx + forward * ry + up * rz
            row.append(bm.verts.new(p))
        grid_verts.append(row)
        
    for i in range(GRID_SIZE):
        for j in range(GRID_SIZE):
            f = bm.faces.new([grid_verts[i][j], grid_verts[i+1][j], grid_verts[i+1][j+1], grid_verts[i][j+1]])
            f.material_index = material_index
            f.smooth = True

def add_spine(bm, origin, direction, length, r_base=0.014, curve=0.08, material_index=2):
    dir_n = direction.normalized()
    ref = Vector((0,0,1)) if abs(dir_n.z) < 0.9 else Vector((1,0,0))
    x_ax = dir_n.cross(ref).normalized()
    y_ax = dir_n.cross(x_ax).normalized()
    
    curve_dir = (x_ax * random.uniform(-1, 1) + y_ax * random.uniform(-1, 1)).normalized()
    
    sides = 4
    segments = 3
    rings = []
    
    for seg in range(segments + 1):
        t = seg / segments
        rad = r_base * (1.0 - 0.95 * t)
        disp = curve_dir * (curve * (t ** 1.6) * length)
        center = origin + dir_n * (length * t) + disp
        
        ring = []
        for s in range(sides):
            ang = 2.0 * math.pi * s / sides + math.pi / 4.0
            offset = (x_ax * math.cos(ang) + y_ax * math.sin(ang)) * rad
            v = bm.verts.new(center + offset)
            ring.append(v)
        rings.append(ring)
            
    for seg in range(segments):
        r1 = rings[seg]
        r2 = rings[seg+1]
        for s in range(sides):
            ns = (s + 1) % sides
            f = bm.faces.new([r1[s], r1[ns], r2[ns], r2[s]])
            f.material_index = material_index
            f.smooth = True
            
    r_tip = rings[segments]
    f_tip = bm.faces.new([r_tip[0], r_tip[1], r_tip[2], r_tip[3]])
    f_tip.material_index = material_index
    f_tip.smooth = True

AREOLES_PER_RIB = 15

for r_idx in range(NUM_RIBS):
    u_rib = 2.0 * math.pi * r_idx / NUM_RIBS
    
    for a_idx in range(AREOLES_PER_RIB):
        t_v = (a_idx + 0.5) / AREOLES_PER_RIB
        v_val = -0.58 * (math.pi / 2.0) + t_v * 1.32 * (math.pi / 2.0)
        
        pos, normal, tu, tv = get_surface_frame(u_rib, v_val)
        
        add_wool_tuft(bm, pos, normal, radius=random.uniform(0.055, 0.075), material_index=1)
        
        num_radials = random.randint(8, 11)
        base_angle_offset = random.uniform(0, math.pi)
        for rad_i in range(num_radials):
            angle = base_angle_offset + 2.0 * math.pi * rad_i / num_radials
            jitter_ang = angle + random.uniform(-0.15, 0.15)
            
            radial_dir = (math.cos(jitter_ang) * tu + math.sin(jitter_ang) * tv) * 0.92 + normal * random.uniform(0.15, 0.35)
            sp_len = random.uniform(0.25, 0.42)
            add_spine(bm, pos, radial_dir, length=sp_len, r_base=random.uniform(0.012, 0.016), curve=0.06, material_index=2)
            
        num_centrals = random.randint(1, 3)
        for c_i in range(num_centrals):
            c_angle = random.uniform(0, 2.0 * math.pi)
            c_dir = normal * 0.90 + (math.cos(c_angle) * tu + math.sin(c_angle) * tv) * random.uniform(0.15, 0.35)
            sp_len = random.uniform(0.38, 0.55)
            add_spine(bm, pos, c_dir, length=sp_len, r_base=random.uniform(0.016, 0.022), curve=0.10, material_index=2)

CROWN_TUFT_COUNT = 35
for _ in range(CROWN_TUFT_COUNT):
    theta_crown = random.uniform(0, 2.0 * math.pi)
    
    u_c = theta_crown
    v_c = (math.pi / 2.0) - random.uniform(0.05, 0.25)
    
    pos, normal, tu, tv = get_surface_frame(u_c, v_c)
    
    add_wool_tuft(bm, pos, normal, radius=random.uniform(0.06, 0.09), material_index=1)
    
    num_crown_spines = random.randint(4, 7)
    for _ in range(num_crown_spines):
        sp_angle = random.uniform(0, 2.0 * math.pi)
        sp_dir = normal * 0.85 + (math.cos(sp_angle) * tu + math.sin(sp_angle) * tv) * 0.4
        add_spine(bm, pos, sp_dir, length=random.uniform(0.20, 0.35), r_base=0.012, curve=0.05, material_index=2)

bm.to_mesh(mesh)
bm.free()

mod_subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
mod_subsurf.levels = 1
mod_subsurf.render_levels = 1
