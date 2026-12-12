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
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)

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
noise_b.inputs["Scale"].default_value = 4.5
noise_b.inputs["Detail"].default_value = 2.5

ramp_b = nb.new(type="ShaderNodeValToRGB")
ramp_b.color_ramp.elements[0].position = 0.25
ramp_b.color_ramp.elements[0].color = (0.32, 0.40, 0.62, 1.0)
ramp_b.color_ramp.elements[1].position = 0.75
ramp_b.color_ramp.elements[1].color = (0.55, 0.62, 0.78, 1.0)

lb.new(tex_coord_b.outputs["Generated"], noise_b.inputs["Vector"])
lb.new(noise_b.outputs["Fac"], ramp_b.inputs["Fac"])
lb.new(ramp_b.outputs["Color"], bsdf_b.inputs["Base Color"])
bsdf_b.inputs["Roughness"].default_value = 0.5
lb.new(bsdf_b.outputs["BSDF"], out_b.inputs["Surface"])

# 2. Golden-Brown Striped Fin Material (UV-mapped directional rays)
mat_fin = bpy.data.materials.new(name="GoldenBrown_Fin")
mat_fin.use_nodes = True
nf = mat_fin.node_tree.nodes
lf = mat_fin.node_tree.links
nf.clear()

out_f = nf.new(type="ShaderNodeOutputMaterial")
bsdf_f = nf.new(type="ShaderNodeBsdfPrincipled")
tex_coord_f = nf.new(type="ShaderNodeTexCoord")
wave_f = nf.new(type="ShaderNodeTexWave")
wave_f.wave_type = 'BANDS'
wave_f.bands_direction = 'X'
wave_f.inputs["Scale"].default_value = 22.0
wave_f.inputs["Distortion"].default_value = 0.6
wave_f.inputs["Detail"].default_value = 2.0

ramp_f = nf.new(type="ShaderNodeValToRGB")
ramp_f.color_ramp.elements[0].position = 0.2
ramp_f.color_ramp.elements[0].color = (0.35, 0.18, 0.04, 1.0) # Dark golden brown
ramp_f.color_ramp.elements[1].position = 0.75
ramp_f.color_ramp.elements[1].color = (0.88, 0.56, 0.16, 1.0) # Bright golden amber

bump_f = nf.new(type="ShaderNodeBump")
bump_f.inputs["Strength"].default_value = 0.45
bump_f.inputs["Distance"].default_value = 0.02

lf.new(tex_coord_f.outputs["UV"], wave_f.inputs["Vector"])
lf.new(wave_f.outputs["Color"], ramp_f.inputs["Fac"])
lf.new(wave_f.outputs["Color"], bump_f.inputs["Height"])
lf.new(ramp_f.outputs["Color"], bsdf_f.inputs["Base Color"])
lf.new(bump_f.outputs["Normal"], bsdf_f.inputs["Normal"])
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
uv_layer = bm.loops.layers.uv.new("UVMap")

# Body profile: laterally compressed oval shape
def body_profile(t):
    # t from 0 (tail end) to 1 (snout tip)
    z_rad = 0.88 * math.sin(math.pi * (t**0.6)) * (1.0 - 0.2 * ((1.0 - t)**2)) + 0.05
    x_rad = 0.24 * math.sin(math.pi * (t**0.55)) * (1.0 - 0.25 * ((1.0 - t)**2)) + 0.015
    z_center = 0.08 * math.sin(math.pi * t) - 0.04
    return x_rad, z_rad, z_center

num_rings = 36
num_seg = 24
rings = []

for i in range(num_rings):
    t = i / (num_rings - 1)
    y = -1.4 + t * 2.7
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

# Tail cap
tail_z = body_profile(0.0)[2]
tail_v = bm.verts.new(Vector((0, -1.4, tail_z)))
for j in range(num_seg):
    jn = (j + 1) % num_seg
    f = bm.faces.new((rings[0][jn], rings[0][j], tail_v))
    f.material_index = 0

# Pointed Snout Tip
mouth_z = body_profile(1.0)[2]
mouth_v = bm.verts.new(Vector((0, 1.32, mouth_z)))
for j in range(num_seg):
    jn = (j + 1) % num_seg
    f = bm.faces.new((rings[-1][j], rings[-1][jn], mouth_v))
    f.material_index = 0

# Eyes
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
            x = center.x + r_lat * math.cos(lon) * 0.35
            y = center.y + r_lat * math.sin(lon)
            z = center.z + z_lat
            row.append(bm.verts.new(Vector((x, y, z))))
        grid.append(row)
    for i in range(steps_v):
        for j in range(steps_u):
            jn = (j + 1) % steps_u
            f = bm.faces.new((grid[i][j], grid[i][jn], grid[i+1][jn], grid[i+1][j]))
            f.material_index = 2

create_eye(Vector((0.18, 0.85, 0.16)), 0.10)
create_eye(Vector((-0.18, 0.85, 0.16)), 0.10)

# ---------------------------------------------------------
# Fin Builders with explicit UV coordinates
# ---------------------------------------------------------
def get_fin_normal(ray_base_tips):
    v_base = ray_base_tips[-1][0] - ray_base_tips[0][0]
    v_span = ray_base_tips[len(ray_base_tips)//2][1] - ray_base_tips[len(ray_base_tips)//2][0]
    norm = v_span.cross(v_base)
    if norm.length < 1e-5:
        return Vector((1, 0, 0))
    return norm.normalized()

def create_ribbed_fin(bm, uv_layer, ray_base_tips, thickness=0.008, mat_idx=1):
    num_rays = len(ray_base_tips)
    n_pts = 6
    norm = get_fin_normal(ray_base_tips)
    off = norm * thickness
    
    side1_grid = []
    side2_grid = []
    
    for r, (base, tip) in enumerate(ray_base_tips):
        dir_v = tip - base
        l = dir_v.length
        mid = (base + tip) * 0.5 + Vector((0, -0.04 * l, 0.04 * l))
        
        row1, row2 = [], []
        for s in range(n_pts):
            u_val = s / (n_pts - 1)
            p = (1 - u_val)**2 * base + 2 * (1 - u_val) * u_val * mid + u_val**2 * tip
            row1.append(bm.verts.new(p + off))
            row2.append(bm.verts.new(p - off))
        side1_grid.append(row1)
        side2_grid.append(row2)
        
    for r in range(num_rays - 1):
        r0_u = r / (num_rays - 1)
        r1_u = (r + 1) / (num_rays - 1)
        for s in range(n_pts - 1):
            s0_v = s / (n_pts - 1)
            s1_v = (s + 1) / (n_pts - 1)
            
            # Side 1
            v00 = side1_grid[r][s]
            v10 = side1_grid[r+1][s]
            v11 = side1_grid[r+1][s+1]
            v01 = side1_grid[r][s+1]
            f1 = bm.faces.new((v00, v10, v11, v01))
            f1.material_index = mat_idx
            for loop in f1.loops:
                if loop.vert == v00: loop[uv_layer].uv = (r0_u, s0_v)
                elif loop.vert == v10: loop[uv_layer].uv = (r1_u, s0_v)
                elif loop.vert == v11: loop[uv_layer].uv = (r1_u, s1_v)
                elif loop.vert == v01: loop[uv_layer].uv = (r0_u, s1_v)
                
            # Side 2
            v00_2 = side2_grid[r][s]
            v10_2 = side2_grid[r+1][s]
            v11_2 = side2_grid[r+1][s+1]
            v01_2 = side2_grid[r][s+1]
            f2 = bm.faces.new((v00_2, v01_2, v11_2, v10_2))
            f2.material_index = mat_idx
            for loop in f2.loops:
                if loop.vert == v00_2: loop[uv_layer].uv = (r0_u, s0_v)
                elif loop.vert == v10_2: loop[uv_layer].uv = (r1_u, s0_v)
                elif loop.vert == v11_2: loop[uv_layer].uv = (r1_u, s1_v)
                elif loop.vert == v01_2: loop[uv_layer].uv = (r0_u, s1_v)

    # Tip boundary
    for r in range(num_rays - 1):
        r0_u = r / (num_rays - 1)
        r1_u = (r + 1) / (num_rays - 1)
        v1_0 = side1_grid[r][-1]
        v1_1 = side1_grid[r+1][-1]
        v2_1 = side2_grid[r+1][-1]
        v2_0 = side2_grid[r][-1]
        f_tip = bm.faces.new((v1_0, v1_1, v2_1, v2_0))
        f_tip.material_index = mat_idx
        for loop in f_tip.loops:
            if loop.vert == v1_0: loop[uv_layer].uv = (r0_u, 1.0)
            elif loop.vert == v1_1: loop[uv_layer].uv = (r1_u, 1.0)
            elif loop.vert == v2_1: loop[uv_layer].uv = (r1_u, 1.0)
            elif loop.vert == v2_0: loop[uv_layer].uv = (r0_u, 1.0)

# Large Fan Dorsal Fin
dorsal_pairs = []
n_dorsal = 16
for r in range(n_dorsal):
    u = r / (n_dorsal - 1)
    y_b = 0.55 - u * 1.25
    t_b = (y_b + 1.4) / 2.7
    _, z_rad, z_c = body_profile(t_b)
    base = Vector((0, y_b, z_c + z_rad - 0.02))
    h = 0.85 * math.sin(math.pi * (u**0.45)) + 0.12 * (1.0 - u)
    y_t = y_b - 0.2 - 0.22 * u
    z_t = base.z + h
    dorsal_pairs.append((base, Vector((0, y_t, z_t))))

create_ribbed_fin(bm, uv_layer, dorsal_pairs, thickness=0.008, mat_idx=1)

# Tail / Caudal Fin
caudal_pairs = []
n_caudal = 18
for r in range(n_caudal):
    u = r / (n_caudal - 1)
    z_b = tail_z + (u - 0.5) * 0.45
    base = Vector((0, -1.4, z_b))
    ang = (u - 0.5) * 1.65
    dist = 0.95 + 0.38 * (abs(u - 0.5) * 2.0)**1.5
    y_t = -1.4 - dist * math.cos(ang * 0.5)
    z_t = z_b + dist * math.sin(ang)
    caudal_pairs.append((base, Vector((0, y_t, z_t))))

create_ribbed_fin(bm, uv_layer, caudal_pairs, thickness=0.008, mat_idx=1)

# Anal Fin
anal_pairs = []
n_anal = 12
for r in range(n_anal):
    u = r / (n_anal - 1)
    y_b = -0.3 - u * 0.7
    t_b = (y_b + 1.4) / 2.7
    _, z_rad, z_c = body_profile(t_b)
    base = Vector((0, y_b, z_c - z_rad + 0.02))
    h = 0.5 * math.sin(math.pi * (u**0.65))
    y_t = y_b - 0.15 - 0.15 * u
    z_t = base.z - h
    anal_pairs.append((base, Vector((0, y_t, z_t))))

create_ribbed_fin(bm, uv_layer, anal_pairs, thickness=0.007, mat_idx=1)

# Paired Pectoral Fins
for side in [1.0, -1.0]:
    pec_pairs = []
    n_pec = 10
    base_c = Vector((side * 0.22, 0.4, -0.10))
    for r in range(n_pec):
        u = r / (n_pec - 1)
        base = base_c + Vector((side * 0.01 * u, -0.04 * u, -0.02 * u))
        dir_v = Vector((side * (0.65 + 0.1 * u), -0.65, -0.35 - 0.2 * u)).normalized()
        length = 0.55 + 0.10 * math.sin(math.pi * u)
        pec_pairs.append((base, base + dir_v * length))
    create_ribbed_fin(bm, uv_layer, pec_pairs, thickness=0.006, mat_idx=1)

# Paired Pelvic Fins
for side in [1.0, -1.0]:
    pel_pairs = []
    n_pel = 8
    base_c = Vector((side * 0.08, 0.1, -0.62))
    for r in range(n_pel):
        u = r / (n_pel - 1)
        base = base_c + Vector((side * 0.005 * u, -0.02 * u, 0))
        dir_v = Vector((side * (0.2 + 0.1 * u), -0.45, -0.85)).normalized()
        length = 0.48 + 0.06 * math.sin(math.pi * u)
        pel_pairs.append((base, base + dir_v * length))
    create_ribbed_fin(bm, uv_layer, pel_pairs, thickness=0.006, mat_idx=1)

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