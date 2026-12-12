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
SECTORS_PER_RIB = 4
TOTAL_SECTORS = NUM_RIBS * SECTORS_PER_RIB  # 80 sectors
RINGS = 36

def get_body_point(u, v):
    cos_v = math.cos(v)
    r_base = 1.35 * (max(0.01, cos_v) ** 0.52)
    
    cos_rib = math.cos(NUM_RIBS * u)
    rib_shape = math.copysign(abs(cos_rib) ** 0.75, cos_rib)
    
    r = r_base * (1.0 + 0.13 * rib_shape)
    z = 1.0 * math.sin(v)
    
    if v > 0.40 * math.pi:
        factor = (v - 0.40 * math.pi) / (0.07 * math.pi)
        z -= 0.18 * (factor ** 2)
        r *= (1.0 - 0.12 * factor)
        
    return Vector((r * math.cos(u), r * math.sin(u), z))

# Generate body side wall (quad grid cylinder)
grid_verts = []
for i in range(RINGS + 1):
    v_val = -0.46 * (math.pi / 2.0) + (0.92 * math.pi / 2.0) * i / RINGS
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

def fill_loop_with_quad_grid(bm, loop_verts, center_z, material_index=0, invert=False):
    N = len(loop_verts)
    M = N // 4  # 20 for 80 sectors
    
    grid = [[None for _ in range(M + 1)] for _ in range(M + 1)]
    
    for r in range(M + 1):
        for c in range(M + 1):
            idx = None
            if r == 0:
                idx = c
            elif c == M:
                idx = M + r
            elif r == M:
                idx = 3 * M - c
            elif c == 0:
                idx = 4 * M - r
                
            if idx is not None and idx < N:
                grid[r][c] = loop_verts[idx % N]
            else:
                x_norm = -1.0 + 2.0 * c / M
                y_norm = -1.0 + 2.0 * r / M
                u = x_norm * math.sqrt(max(0.0, 1.0 - 0.5 * y_norm**2))
                v = y_norm * math.sqrt(max(0.0, 1.0 - 0.5 * x_norm**2))
                
                rad = math.sqrt(u*u + v*v)
                z_offset = (1.0 - rad**2) * 0.05
                p = Vector((u * 0.25, v * 0.25, center_z + (z_offset if not invert else -z_offset)))
                grid[r][c] = bm.verts.new(p)
                
    for r in range(M):
        for c in range(M):
            v1 = grid[r][c]
            v2 = grid[r][c+1]
            v3 = grid[r+1][c+1]
            v4 = grid[r+1][c]
            if invert:
                f = bm.faces.new([v1, v4, v3, v2])
            else:
                f = bm.faces.new([v1, v2, v3, v4])
            f.material_index = material_index
            f.smooth = True

# Fill top and bottom caps with pure quad grids
fill_loop_with_quad_grid(bm, grid_verts[RINGS], center_z=0.62, material_index=0, invert=False)
fill_loop_with_quad_grid(bm, grid_verts[0], center_z=-0.65, material_index=0, invert=True)

def get_surface_frame(u, v):
    eps = 0.002
    p = get_body_point(u, v)
    p_u = get_body_point(u + eps, v)
    p_v = get_body_point(u, min(0.46 * math.pi, v + eps))
    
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
    
    # Pure quad grid dome (3x3 quads = 4x4 verts)
    M = 3
    grid = [[None for _ in range(M + 1)] for _ in range(M + 1)]
    
    for r in range(M + 1):
        for c in range(M + 1):
            x_norm = -1.0 + 2.0 * c / M
            y_norm = -1.0 + 2.0 * r / M
            
            u = x_norm * math.sqrt(max(0.0, 1.0 - 0.5 * y_norm**2))
            v = y_norm * math.sqrt(max(0.0, 1.0 - 0.5 * x_norm**2))
            
            rad = math.sqrt(u*u + v*v)
            z_factor = max(0.0, 1.0 - rad**1.8) * 0.45
            
            u_dist = u + random.uniform(-0.08, 0.08) * rad
            v_dist = v + random.uniform(-0.08, 0.08) * rad
            z_dist = z_factor + random.uniform(-0.04, 0.06)
            
            p = pos + (right * u_dist + forward * v_dist + up * z_dist) * radius
            grid[r][c] = bm.verts.new(p)
            
    for r in range(M):
        for c in range(M):
            v1 = grid[r][c]
            v2 = grid[r][c+1]
            v3 = grid[r+1][c+1]
            v4 = grid[r+1][c]
            f = bm.faces.new([v1, v2, v3, v4])
            f.material_index = material_index
            f.smooth = True

def add_spine(bm, origin, direction, length, r_base=0.014, curve=0.08, material_index=2):
    dir_n = direction.normalized()
    ref = Vector((0,0,1)) if abs(dir_n.z) < 0.9 else Vector((1,0,0))
    x_ax = dir_n.cross(ref).normalized()
    y_ax = dir_n.cross(x_ax).normalized()
    
    curve_dir = (x_ax * random.uniform(-1, 1) + y_ax * random.uniform(-1, 1)).normalized()
    
    sides = 4  # Pure quad cross-section
    segments = 3
    rings = []
    
    for seg in range(segments + 1):
        t = seg / segments
        if seg == segments:
            rad = r_base * 0.08
        else:
            rad = r_base * ((1.0 - t * 0.9) ** 0.85)
            
        disp = curve_dir * (curve * (t ** 1.6) * length)
        center = origin + dir_n * (length * t) + disp
        
        ring = []
        for s in range(sides):
            ang = (2.0 * math.pi * s / sides) + math.pi / 4.0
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
            
    top_ring = rings[segments]
    f_tip = bm.faces.new([top_ring[0], top_ring[1], top_ring[2], top_ring[3]])
    f_tip.material_index = material_index
    f_tip.smooth = True

AREOLES_PER_RIB = 12

for r_idx in range(NUM_RIBS):
    u_rib = 2.0 * math.pi * r_idx / NUM_RIBS
    
    for a_idx in range(AREOLES_PER_RIB):
        t_v = (a_idx + 0.5) / AREOLES_PER_RIB
        v_val = -0.52 * (math.pi / 2.0) + t_v * 1.22 * (math.pi / 2.0)
        
        pos, normal, tu, tv = get_surface_frame(u_rib, v_val)
        
        add_wool_tuft(bm, pos, normal, radius=random.uniform(0.055, 0.075), material_index=1)
        
        num_radials = random.randint(8, 10)
        base_angle_offset = random.uniform(0, math.pi)
        for rad_i in range(num_radials):
            angle = base_angle_offset + 2.0 * math.pi * rad_i / num_radials
            jitter_ang = angle + random.uniform(-0.15, 0.15)
            
            radial_dir = (math.cos(jitter_ang) * tu + math.sin(jitter_ang) * tv) * 0.92 + normal * random.uniform(0.15, 0.35)
            sp_len = random.uniform(0.25, 0.40)
            add_spine(bm, pos, radial_dir, length=sp_len, r_base=random.uniform(0.012, 0.016), curve=0.06, material_index=2)
            
        num_centrals = random.randint(1, 2)
        for c_i in range(num_centrals):
            c_angle = random.uniform(0, 2.0 * math.pi)
            c_dir = normal * 0.90 + (math.cos(c_angle) * tu + math.sin(c_angle) * tv) * random.uniform(0.15, 0.35)
            sp_len = random.uniform(0.38, 0.52)
            add_spine(bm, pos, c_dir, length=sp_len, r_base=random.uniform(0.016, 0.020), curve=0.10, material_index=2)

CROWN_TUFT_COUNT = 30
for _ in range(CROWN_TUFT_COUNT):
    theta_crown = random.uniform(0, 2.0 * math.pi)
    
    u_c = theta_crown
    v_c = 0.42 * (math.pi / 2.0) + random.uniform(0.0, 0.03 * math.pi)
    
    pos, normal, tu, tv = get_surface_frame(u_c, v_c)
    
    add_wool_tuft(bm, pos, normal, radius=random.uniform(0.06, 0.085), material_index=1)
    
    num_crown_spines = random.randint(4, 6)
    for _ in range(num_crown_spines):
        sp_angle = random.uniform(0, 2.0 * math.pi)
        sp_dir = normal * 0.85 + (math.cos(sp_angle) * tu + math.sin(sp_angle) * tv) * 0.4
        add_spine(bm, pos, sp_dir, length=random.uniform(0.20, 0.32), r_base=0.012, curve=0.05, material_index=2)

bm.to_mesh(mesh)
bm.free()

mod_subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
mod_subsurf.levels = 1
mod_subsurf.render_levels = 1