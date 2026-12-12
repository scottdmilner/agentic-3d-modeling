import bpy
import bmesh
import mathutils
from mathutils import Vector
import math

# Clear existing scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ---------------------------------------------------------
# Materials
# ---------------------------------------------------------

# 1. Periwinkle Blue-Gray Body Material
mat_body = bpy.data.materials.new(name="Periwinkle_Body")
mat_body.use_nodes = True
nb = mat_body.node_tree.nodes
lb = mat_body.node_tree.links
nb.clear()

out_b = nb.new(type="ShaderNodeOutputMaterial")
bsdf_b = nb.new(type="ShaderNodeBsdfPrincipled")
tex_coord_b = nb.new(type="ShaderNodeTexCoord")
noise_b = nb.new(type="ShaderNodeTexNoise")
noise_b.inputs["Scale"].default_value = 4.0
noise_b.inputs["Detail"].default_value = 3.0

ramp_b = nb.new(type="ShaderNodeValToRGB")
ramp_b.color_ramp.elements[0].position = 0.3
ramp_b.color_ramp.elements[0].color = (0.28, 0.36, 0.58, 1.0) # Rich periwinkle
ramp_b.color_ramp.elements[1].position = 0.7
ramp_b.color_ramp.elements[1].color = (0.45, 0.54, 0.75, 1.0) # Light periwinkle

lb.new(tex_coord_b.outputs["Generated"], noise_b.inputs["Vector"])
lb.new(noise_b.outputs["Fac"], ramp_b.inputs["Fac"])
lb.new(ramp_b.outputs["Color"], bsdf_b.inputs["Base Color"])
bsdf_b.inputs["Roughness"].default_value = 0.5
lb.new(bsdf_b.outputs["BSDF"], out_b.inputs["Surface"])

# 2. Golden-Brown Striped Fin Material
mat_fin = bpy.data.materials.new(name="GoldenBrown_Fin")
mat_fin.use_nodes = True
nf = mat_fin.node_tree.nodes
lf = mat_fin.node_tree.links
nf.clear()

out_f = nf.new(type="ShaderNodeOutputMaterial")
bsdf_f = nf.new(type="ShaderNodeBsdfPrincipled")
tex_coord_f = nf.new(type="ShaderNodeTexCoord")
wave_f = nf.new(type="ShaderNodeTexWave")
wave_f.wave_type = 'RINGS'
wave_f.inputs["Scale"].default_value = 22.0
wave_f.inputs["Distortion"].default_value = 1.5

ramp_f = nf.new(type="ShaderNodeValToRGB")
ramp_f.color_ramp.elements[0].position = 0.25
ramp_f.color_ramp.elements[0].color = (0.85, 0.52, 0.12, 1.0) # Bright golden brown ray
ramp_f.color_ramp.elements[1].position = 0.65
ramp_f.color_ramp.elements[1].color = (0.38, 0.20, 0.05, 1.0) # Dark stripe boundary

lf.new(tex_coord_f.outputs["Object"], wave_f.inputs["Vector"])
lf.new(wave_f.outputs["Color"], ramp_f.inputs["Fac"])
lf.new(ramp_f.outputs["Color"], bsdf_f.inputs["Base Color"])
bsdf_f.inputs["Roughness"].default_value = 0.35
lf.new(bsdf_f.outputs["BSDF"], out_f.inputs["Surface"])

# 3. Eye Material
mat_eye = bpy.data.materials.new(name="Black_Eye")
mat_eye.use_nodes = True
ne = mat_eye.node_tree.nodes
le = mat_eye.node_tree.links
ne.clear()

out_e = ne.new(type="ShaderNodeOutputMaterial")
bsdf_e = ne.new(type="ShaderNodeBsdfPrincipled")
bsdf_e.inputs["Base Color"].default_value = (0.01, 0.01, 0.01, 1.0)
bsdf_e.inputs["Roughness"].default_value = 0.05
le.new(bsdf_e.outputs["BSDF"], out_e.inputs["Surface"])


# ---------------------------------------------------------
# Mesh Generation
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("FishMesh")
obj = bpy.data.objects.new("Fish", mesh)
bpy.context.collection.objects.link(obj)

obj.data.materials.append(mat_body) # 0
obj.data.materials.append(mat_fin)  # 1
obj.data.materials.append(mat_eye)  # 2

bm = bmesh.new()

# Body shape profiler: laterally compressed oval
def body_profile(t):
    # t from 0 (tail peduncle, Y=-1.4) to 1 (snout, Y=1.4)
    # returns (x_radius, z_radius, z_center)
    z_rad = 0.85 * math.sin(math.pi * (t**0.6)) * (1.0 - 0.25 * ((1.0 - t)**2)) + 0.08
    x_rad = 0.22 * math.sin(math.pi * (t**0.55)) * (1.0 - 0.3 * ((1.0 - t)**2)) + 0.02
    z_center = 0.10 * math.sin(math.pi * t) - 0.05
    return x_rad, z_rad, z_center

# 1. Build Fish Body Rings
num_rings = 32
num_seg = 24
rings = []

for i in range(num_rings):
    t = i / (num_rings - 1)
    y = -1.4 + t * 2.8
    x_rad, z_rad, z_center = body_profile(t)
    
    r_verts = []
    for j in range(num_seg):
        ang = 2.0 * math.pi * j / num_seg
        x = x_rad * math.sin(ang)
        z = z_center + z_rad * math.cos(ang)
        v = bm.verts.new(Vector((x, y, z)))
        r_verts.append(v)
    rings.append(r_verts)

# Body faces
for i in range(num_rings - 1):
    for j in range(num_seg):
        jn = (j + 1) % num_seg
        f = bm.faces.new((rings[i][j], rings[i][jn], rings[i+1][jn], rings[i+1][j]))
        f.material_index = 0

# Tail Cap
tail_z = body_profile(0.0)[2]
tail_v = bm.verts.new(Vector((0, -1.4, tail_z)))
for j in range(num_seg):
    jn = (j + 1) % num_seg
    f = bm.faces.new((rings[0][jn], rings[0][j], tail_v))
    f.material_index = 0

# Pointed Open Mouth at Snout
mouth_z = body_profile(1.0)[2]
mouth_inner = []
for j in range(num_seg):
    ang = 2.0 * math.pi * j / num_seg
    x = 0.03 * math.sin(ang)
    z = mouth_z + 0.04 * math.cos(ang)
    v = bm.verts.new(Vector((x, 1.25, z)))
    mouth_inner.append(v)

for j in range(num_seg):
    jn = (j + 1) % num_seg
    f = bm.faces.new((rings[-1][j], rings[-1][jn], mouth_inner[jn], mouth_inner[j]))
    f.material_index = 0

mouth_back = bm.verts.new(Vector((0, 1.20, mouth_z)))
for j in range(num_seg):
    jn = (j + 1) % num_seg
    f = bm.faces.new((mouth_inner[j], mouth_inner[jn], mouth_back))
    f.material_index = 0

# 2. Add Eyes
def create_eye(center, radius):
    steps_u, steps_v = 12, 10
    grid = []
    for i in range(steps_v + 1):
        lat = math.pi * (i / steps_v - 0.5)
        r_lat = radius * math.cos(lat)
        z_lat = radius * math.sin(lat)
        row = []
        for j in range(steps_u):
            lon = 2.0 * math.pi * j / steps_u
            x = center.x + r_lat * math.cos(lon) * 0.4
            y = center.y + r_lat * math.sin(lon)
            z = center.z + z_lat
            row.append(bm.verts.new(Vector((x, y, z))))
        grid.append(row)
    for i in range(steps_v):
        for j in range(steps_u):
            jn = (j + 1) % steps_u
            f = bm.faces.new((grid[i][j], grid[i][jn], grid[i+1][jn], grid[i+1][j]))
            f.material_index = 2

create_eye(Vector((0.17, 0.88, 0.18)), 0.11)
create_eye(Vector((-0.17, 0.88, 0.18)), 0.11)

# ---------------------------------------------------------
# Fin Builders
# ---------------------------------------------------------
def create_ribbed_fin(ray_base_tips, thickness=0.012, mat_idx=1):
    # ray_base_tips: list of (base_pos, tip_pos)
    num_rays = len(ray_base_tips)
    ray_pairs = []
    
    for base, tip in ray_base_tips:
        dir_v = (tip - base)
        l = dir_v.length
        mid = (base + tip) * 0.5 + Vector((0, -0.05 * l, 0.05 * l))
        
        # Ray samples
        samples = []
        n_pts = 5
        for s in range(n_pts):
            u = s / (n_pts - 1)
            # Quadratic bezier
            p = (1-u)**2 * base + 2*(1-u)*u * mid + u**2 * tip
            samples.append(p)
        
        # Create small thick pair along X
        top_side = []
        bot_side = []
        for p in samples:
            top_side.append(bm.verts.new(p + Vector((thickness, 0, 0))))
            bot_side.append(bm.verts.new(p - Vector((thickness, 0, 0))))
        ray_pairs.append((top_side, bot_side))

    # Connect rays with ribbed surface
    for r in range(num_rays - 1):
        top_curr, bot_curr = ray_pairs[r]
        top_next, bot_next = ray_pairs[r+1]
        
        for s in range(len(top_curr) - 1):
            f1 = bm.faces.new((top_curr[s], top_curr[s+1], top_next[s+1], top_next[s]))
            f2 = bm.faces.new((bot_curr[s], bot_next[s], bot_next[s+1], bot_curr[s+1]))
            f1.material_index = mat_idx
            f2.material_index = mat_idx

    # Close outer edge
    for r in range(num_rays):
        top_curr, bot_curr = ray_pairs[r]
        tip_top = top_curr[-1]
        tip_bot = bot_curr[-1]
        if r < num_rays - 1:
            next_top = ray_pairs[r+1][0][-1]
            next_bot = ray_pairs[r+1][1][-1]
            f = bm.faces.new((tip_top, next_top, next_bot, tip_bot))
            f.material_index = mat_idx

# --- Dorsal Fin (Large Fan-Shaped Top) ---
dorsal_pairs = []
n_dorsal = 14
for r in range(n_dorsal):
    u = r / (n_dorsal - 1)
    y_b = 0.5 - u * 1.2
    t_b = (y_b + 1.4) / 2.8
    _, z_rad, z_c = body_profile(t_b)
    base = Vector((0, y_b, z_c + z_rad - 0.02))
    
    h = 0.82 * math.sin(math.pi * (u**0.45)) + 0.12 * (1.0 - u)
    y_t = y_b - 0.2 - 0.22 * u
    z_t = base.z + h
    tip = Vector((0, y_t, z_t))
    dorsal_pairs.append((base, tip))

create_ribbed_fin(dorsal_pairs, thickness=0.010, mat_idx=1)

# --- Caudal Fin (Tail Fin - Fan Shape attached across vertical tail stem) ---
caudal_pairs = []
n_caudal = 16
for r in range(n_caudal):
    u = r / (n_caudal - 1)
    # Spread bases vertically along the tail stem end
    z_b = tail_z + (u - 0.5) * 0.45
    base = Vector((0, -1.4, z_b))
    
    ang = (u - 0.5) * 1.6
    dist = 0.9 + 0.35 * (abs(u - 0.5) * 2.0)**1.5
    y_t = -1.4 - dist * math.cos(ang * 0.5)
    z_t = z_b + dist * math.sin(ang)
    tip = Vector((0, y_t, z_t))
    caudal_pairs.append((base, tip))

create_ribbed_fin(caudal_pairs, thickness=0.010, mat_idx=1)

# --- Anal Fin (Bottom Rear Fin) ---
anal_pairs = []
n_anal = 10
for r in range(n_anal):
    u = r / (n_anal - 1)
    y_b = -0.3 - u * 0.7
    t_b = (y_b + 1.4) / 2.8
    _, z_rad, z_c = body_profile(t_b)
    base = Vector((0, y_b, z_c - z_rad + 0.02))
    
    h = 0.48 * math.sin(math.pi * (u**0.65))
    y_t = y_b - 0.15 - 0.15 * u
    z_t = base.z - h
    tip = Vector((0, y_t, z_t))
    anal_pairs.append((base, tip))

create_ribbed_fin(anal_pairs, thickness=0.009, mat_idx=1)

# --- Paired Pectoral Fins ---
for side in [1.0, -1.0]:
    pec_pairs = []
    n_pec = 8
    base_c = Vector((side * 0.21, 0.4, -0.12))
    for r in range(n_pec):
        u = r / (n_pec - 1)
        base = base_c + Vector((side * 0.01 * u, -0.04 * u, -0.02 * u))
        dir_v = Vector((side * (0.65 + 0.1 * u), -0.65, -0.35 - 0.25 * u)).normalized()
        length = 0.55 + 0.10 * math.sin(math.pi * u)
        tip = base + dir_v * length
        pec_pairs.append((base, tip))
    create_ribbed_fin(pec_pairs, thickness=0.008, mat_idx=1)

# --- Paired Pelvic Fins ---
for side in [1.0, -1.0]:
    pel_pairs = []
    n_pel = 6
    base_c = Vector((side * 0.07, 0.1, -0.60))
    for r in range(n_pel):
        u = r / (n_pel - 1)
        base = base_c + Vector((side * 0.005 * u, -0.02 * u, 0))
        dir_v = Vector((side * (0.2 + 0.1 * u), -0.45, -0.85)).normalized()
        length = 0.48 + 0.06 * math.sin(math.pi * u)
        tip = base + dir_v * length
        pel_pairs.append((base, tip))
    create_ribbed_fin(pel_pairs, thickness=0.007, mat_idx=1)

# ---------------------------------------------------------
# Finalize Mesh & Modifiers
# ---------------------------------------------------------
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(mesh)
bm.free()

for poly in mesh.polygons:
    poly.use_smooth = True

subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

bpy.context.view_layer.objects.active = obj
obj.select_set(True)