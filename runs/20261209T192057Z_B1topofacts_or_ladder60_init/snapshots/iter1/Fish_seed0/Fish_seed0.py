import bpy
import bmesh
import mathutils
from mathutils import Vector
import math

# Clear existing objects and materials in the scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ---------------------------------------------------------
# Material Setups
# ---------------------------------------------------------

# 1. Periwinkle Blue-Gray Body Material
mat_body = bpy.data.materials.new(name="Periwinkle_Body")
mat_body.use_nodes = True
nodes_body = mat_body.node_tree.nodes
links_body = mat_body.node_tree.links
nodes_body.clear()

out_body = nodes_body.new(type="ShaderNodeOutputMaterial")
bsdf_body = nodes_body.new(type="ShaderNodeBsdfPrincipled")

tex_coord_body = nodes_body.new(type="ShaderNodeTexCoord")
noise_body = nodes_body.new(type="ShaderNodeTexNoise")
noise_body.inputs["Scale"].default_value = 3.5
noise_body.inputs["Detail"].default_value = 2.5
noise_body.inputs["Roughness"].default_value = 0.5

ramp_body = nodes_body.new(type="ShaderNodeValToRGB")
ramp_body.color_ramp.elements[0].position = 0.25
ramp_body.color_ramp.elements[0].color = (0.36, 0.42, 0.56, 1.0)
ramp_body.color_ramp.elements[1].position = 0.75
ramp_body.color_ramp.elements[1].color = (0.52, 0.58, 0.72, 1.0)

links_body.new(tex_coord_body.outputs["Generated"], noise_body.inputs["Vector"])
links_body.new(noise_body.outputs["Fac"], ramp_body.inputs["Fac"])
links_body.new(ramp_body.outputs["Color"], bsdf_body.inputs["Base Color"])
bsdf_body.inputs["Roughness"].default_value = 0.55

links_body.new(bsdf_body.outputs["BSDF"], out_body.inputs["Surface"])

# 2. Golden-Brown Striped Fin Ray Material
mat_ray = bpy.data.materials.new(name="GoldenBrown_Ray")
mat_ray.use_nodes = True
nodes_ray = mat_ray.node_tree.nodes
links_ray = mat_ray.node_tree.links
nodes_ray.clear()

out_ray = nodes_ray.new(type="ShaderNodeOutputMaterial")
bsdf_ray = nodes_ray.new(type="ShaderNodeBsdfPrincipled")

tex_coord_ray = nodes_ray.new(type="ShaderNodeTexCoord")
wave_ray = nodes_ray.new(type="ShaderNodeTexWave")
wave_ray.inputs["Scale"].default_value = 15.0
wave_ray.inputs["Distortion"].default_value = 1.2

ramp_ray = nodes_ray.new(type="ShaderNodeValToRGB")
ramp_ray.color_ramp.elements[0].position = 0.3
ramp_ray.color_ramp.elements[0].color = (0.75, 0.48, 0.16, 1.0)
ramp_ray.color_ramp.elements[1].position = 0.7
ramp_ray.color_ramp.elements[1].color = (0.42, 0.24, 0.08, 1.0)

links_ray.new(tex_coord_ray.outputs["Generated"], wave_ray.inputs["Vector"])
links_ray.new(wave_ray.outputs["Color"], ramp_ray.inputs["Fac"])
links_ray.new(ramp_ray.outputs["Color"], bsdf_ray.inputs["Base Color"])
bsdf_ray.inputs["Roughness"].default_value = 0.4

links_ray.new(bsdf_ray.outputs["BSDF"], out_ray.inputs["Surface"])

# 3. Fin Membrane Material
mat_memb = bpy.data.materials.new(name="Fin_Membrane")
mat_memb.use_nodes = True
nodes_memb = mat_memb.node_tree.nodes
links_memb = mat_memb.node_tree.links
nodes_memb.clear()

out_memb = nodes_memb.new(type="ShaderNodeOutputMaterial")
bsdf_memb = nodes_memb.new(type="ShaderNodeBsdfPrincipled")
bsdf_memb.inputs["Base Color"].default_value = (0.58, 0.46, 0.30, 1.0)
bsdf_memb.inputs["Roughness"].default_value = 0.45

links_memb.new(bsdf_memb.outputs["BSDF"], out_memb.inputs["Surface"])

# 4. Black Circular Eye Material
mat_eye = bpy.data.materials.new(name="Black_Eye")
mat_eye.use_nodes = True
nodes_eye = mat_eye.node_tree.nodes
links_eye = mat_eye.node_tree.links
nodes_eye.clear()

out_eye = nodes_eye.new(type="ShaderNodeOutputMaterial")
bsdf_eye = nodes_eye.new(type="ShaderNodeBsdfPrincipled")
bsdf_eye.inputs["Base Color"].default_value = (0.01, 0.01, 0.01, 1.0)
bsdf_eye.inputs["Roughness"].default_value = 0.05

links_eye.new(bsdf_eye.outputs["BSDF"], out_eye.inputs["Surface"])

# ---------------------------------------------------------
# Object & Mesh Initialization
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("FishMesh")
obj = bpy.data.objects.new("Fish", mesh)
bpy.context.collection.objects.link(obj)

obj.data.materials.append(mat_body)  # Index 0
obj.data.materials.append(mat_ray)   # Index 1
obj.data.materials.append(mat_memb)  # Index 2
obj.data.materials.append(mat_eye)   # Index 3

bm = bmesh.new()

# Helper: Parametric Body Profile
def get_body_radii(t):
    z_rad = 0.82 * math.sin(math.pi * (t**0.65)) * (1.0 - 0.22 * ((1.0 - t)**2)) + 0.08
    x_rad = 0.25 * math.sin(math.pi * (t**0.60)) * (1.0 - 0.30 * ((1.0 - t)**2)) + 0.03
    z_center = 0.14 * math.sin(math.pi * t) - 0.06
    return x_rad, z_rad, z_center

# Helper: Quad-Grid Cap (Caps a 4*K ring using purely quad topology)
def cap_ring_with_grid(bm, ring_verts, K, mat_idx, reverse=False):
    V = [[None for _ in range(K + 1)] for _ in range(K + 1)]

    for c in range(K + 1):
        V[0][c] = ring_verts[c]

    for r in range(1, K + 1):
        V[r][K] = ring_verts[K + r]

    for c in range(K):
        V[K][c] = ring_verts[3 * K - c]

    for r in range(1, K):
        V[r][0] = ring_verts[(4 * K - r) % (4 * K)]

    C00 = ring_verts[0].co
    C10 = ring_verts[K].co
    C11 = ring_verts[2 * K].co
    C01 = ring_verts[3 * K].co

    for r in range(1, K):
        for c in range(1, K):
            u = c / K
            v = r / K

            P_bot = V[0][c].co
            P_top = V[K][c].co
            P_left = V[r][0].co
            P_right = V[r][K].co

            P = ((1.0 - v) * P_bot + v * P_top +
                 (1.0 - u) * P_left + u * P_right -
                 ((1.0 - u) * (1.0 - v) * C00 + u * (1.0 - v) * C10 +
                  u * v * C11 + (1.0 - u) * v * C01))

            V[r][c] = bm.verts.new(P)

    for r in range(K):
        for c in range(K):
            v00 = V[r][c]
            v10 = V[r][c + 1]
            v11 = V[r + 1][c + 1]
            v01 = V[r + 1][c]

            if reverse:
                f = bm.faces.new((v00, v01, v11, v10))
            else:
                f = bm.faces.new((v00, v10, v11, v01))
            f.material_index = mat_idx

# ---------------------------------------------------------
# 1. Build Fish Body Geometry (All-Quad Topology)
# ---------------------------------------------------------
K = 4
num_segments = 4 * K  # 16 vertices per ring
num_rings = 28
ring_verts = []

for i in range(num_rings):
    t = i / (num_rings - 1)
    y = -1.48 + t * 2.90
    if i == num_rings - 1:
        y = 1.42
        
    x_rad, z_rad, z_center = get_body_radii(t)
    
    r_verts = []
    for j in range(num_segments):
        angle = 2.0 * math.pi * j / num_segments
        x = x_rad * math.sin(angle)
        z = z_center + z_rad * math.cos(angle)
        v = bm.verts.new(Vector((x, y, z)))
        r_verts.append(v)
    ring_verts.append(r_verts)

# Body Quad Faces
for i in range(num_rings - 1):
    for j in range(num_segments):
        j_next = (j + 1) % num_segments
        v1 = ring_verts[i][j]
        v2 = ring_verts[i][j_next]
        v3 = ring_verts[i+1][j_next]
        v4 = ring_verts[i+1][j]
        f = bm.faces.new((v1, v2, v3, v4))
        f.material_index = 0

# Tail Cap (Quad Grid)
cap_ring_with_grid(bm, ring_verts[0], K=K, mat_idx=0, reverse=True)

# Recessed Mouth Opening (Pointed Snout, All-Quad)
mouth_z_center = get_body_radii(1.0)[2]
inner_mouth_verts = []
for j in range(num_segments):
    angle = 2.0 * math.pi * j / num_segments
    x = 0.04 * math.sin(angle)
    z = mouth_z_center + 0.045 * math.cos(angle)
    v = bm.verts.new(Vector((x, 1.28, z)))
    inner_mouth_verts.append(v)

for j in range(num_segments):
    j_next = (j + 1) % num_segments
    v1 = ring_verts[-1][j]
    v2 = ring_verts[-1][j_next]
    v3 = inner_mouth_verts[j_next]
    v4 = inner_mouth_verts[j]
    f = bm.faces.new((v1, v2, v3, v4))
    f.material_index = 0

# Mouth Cavity Quad-Grid Cap
cap_ring_with_grid(bm, inner_mouth_verts, K=K, mat_idx=0, reverse=False)

# ---------------------------------------------------------
# 2. Build Eyes (Subdivided Cube / Quad Box Sphere)
# ---------------------------------------------------------
def add_eye_box_sphere(bm, center, radius, scale_x, mat_idx, subdivisions=2):
    verts_before = set(bm.verts)
    bmesh.ops.create_cube(bm, size=2.0)
    new_verts = [v for v in bm.verts if v not in verts_before]
    new_edges = list(set(e for v in new_verts for e in v.link_edges))
    
    bmesh.ops.subdivide_edges(bm, edges=new_edges, cuts=subdivisions, use_grid_fill=True)
    eye_verts = set(bm.verts) - verts_before
    
    for v in eye_verts:
        dir_vec = v.co.normalized()
        v.co = center + Vector((dir_vec.x * radius * scale_x, dir_vec.y * radius, dir_vec.z * radius))
        
    eye_faces = set(f for v in eye_verts for f in v.link_faces)
    for f in eye_faces:
        f.material_index = mat_idx

add_eye_box_sphere(bm, Vector((0.21, 0.92, 0.20)), radius=0.115, scale_x=0.55, mat_idx=3, subdivisions=2)
add_eye_box_sphere(bm, Vector((-0.21, 0.92, 0.20)), radius=0.115, scale_x=0.55, mat_idx=3, subdivisions=2)

# ---------------------------------------------------------
# 3. Procedural Fin Generator (Watertight 3D Quad Sheet Manifold)
# ---------------------------------------------------------
def generate_ray_path(p_base, p_tip, curve_vec, num_samples=6):
    path = []
    for s in range(num_samples):
        v = s / (num_samples - 1)
        p = p_base.lerp(p_tip, v) + curve_vec * math.sin(math.pi * v)
        path.append(p)
    return path

def add_fin_3d(bm, ray_paths, ray_radius, mat_ray_idx, mat_memb_idx, fin_normal):
    num_rays = len(ray_paths)
    num_samples = len(ray_paths[0])
    num_cols = 2 * num_rays - 1

    top_grid = []
    bot_grid = []

    for s in range(num_samples):
        top_row = []
        bot_row = []
        for c in range(num_cols):
            if c % 2 == 0:
                r = c // 2
                P = ray_paths[r][s]
                is_ray = True
            else:
                r = c // 2
                P = 0.5 * (ray_paths[r][s] + ray_paths[r + 1][s])
                is_ray = False

            if s < num_samples - 1:
                if c % 2 == 0:
                    P_next = ray_paths[c // 2][s + 1]
                else:
                    P_next = 0.5 * (ray_paths[c // 2][s + 1] + ray_paths[c // 2 + 1][s + 1])
                T = (P_next - P).normalized()
            else:
                if c % 2 == 0:
                    P_prev = ray_paths[c // 2][s - 1]
                else:
                    P_prev = 0.5 * (ray_paths[c // 2][s - 1] + ray_paths[c // 2 + 1][s - 1])
                T = (P - P_prev).normalized()

            N = fin_normal.normalized()
            B = T.cross(N)
            if B.length < 1e-4:
                B = Vector((0, 0, 1))
            else:
                B.normalize()
            N = B.cross(T).normalized()

            s_factor = s / (num_samples - 1)
            th = (ray_radius * (1.0 - 0.35 * s_factor)) if is_ray else (ray_radius * 0.22)

            v_top = bm.verts.new(P + N * th)
            v_bot = bm.verts.new(P - N * th)

            top_row.append(v_top)
            bot_row.append(v_bot)

        top_grid.append(top_row)
        bot_grid.append(bot_row)

    # Top Surface
    for s in range(num_samples - 1):
        for c in range(num_cols - 1):
            v0, v1 = top_grid[s][c], top_grid[s][c + 1]
            v2, v3 = top_grid[s + 1][c + 1], top_grid[s + 1][c]
            f = bm.faces.new((v0, v1, v2, v3))
            f.material_index = mat_ray_idx if (c % 2 == 0) else mat_memb_idx

    # Bottom Surface
    for s in range(num_samples - 1):
        for c in range(num_cols - 1):
            v0, v1 = bot_grid[s][c], bot_grid[s + 1][c]
            v2, v3 = bot_grid[s + 1][c + 1], bot_grid[s][c + 1]
            f = bm.faces.new((v0, v1, v2, v3))
            f.material_index = mat_ray_idx if (c % 2 == 0) else mat_memb_idx

    # Left Side Cap (c = 0)
    for s in range(num_samples - 1):
        v0, v1 = bot_grid[s][0], top_grid[s][0]
        v2, v3 = top_grid[s + 1][0], bot_grid[s + 1][0]
        f = bm.faces.new((v0, v1, v2, v3))
        f.material_index = mat_ray_idx

    # Right Side Cap (c = last)
    c_last = num_cols - 1
    for s in range(num_samples - 1):
        v0, v1 = top_grid[s][c_last], bot_grid[s][c_last]
        v2, v3 = bot_grid[s + 1][c_last], top_grid[s + 1][c_last]
        f = bm.faces.new((v0, v1, v2, v3))
        f.material_index = mat_ray_idx

    # Tip Cap (s = last)
    s_last = num_samples - 1
    for c in range(num_cols - 1):
        v0, v1 = top_grid[s_last][c], bot_grid[s_last][c]
        v2, v3 = bot_grid[s_last][c + 1], top_grid[s_last][c + 1]
        f = bm.faces.new((v0, v1, v2, v3))
        f.material_index = mat_ray_idx if (c % 2 == 0) else mat_memb_idx

    # Base Cap (s = 0)
    for c in range(num_cols - 1):
        v0, v1 = bot_grid[0][c], top_grid[0][c]
        v2, v3 = top_grid[0][c + 1], bot_grid[0][c + 1]
        f = bm.faces.new((v0, v1, v2, v3))
        f.material_index = mat_ray_idx if (c % 2 == 0) else mat_memb_idx

# --- Dorsal Fin ---
dorsal_rays = []
num_d_rays = 12
for r in range(num_d_rays):
    u = r / (num_d_rays - 1)
    y_base = 0.55 - u * 1.25
    t_body = (y_base + 1.48) / 2.90
    _, z_rad, z_center = get_body_radii(t_body)
    z_base = z_center + z_rad - 0.02
    
    h = 0.78 * math.sin(math.pi * (u**0.42)) + 0.15 * (1.0 - u)
    y_tip = y_base - 0.18 - 0.25 * u
    z_tip = z_base + h
    
    p_base = Vector((0, y_base, z_base))
    p_tip = Vector((0, y_tip, z_tip))
    curve_vec = Vector((0, -0.12, 0.05))
    dorsal_rays.append(generate_ray_path(p_base, p_tip, curve_vec))

add_fin_3d(bm, dorsal_rays, ray_radius=0.016, mat_ray_idx=1, mat_memb_idx=2, fin_normal=Vector((1, 0, 0)))

# --- Caudal Fin ---
caudal_rays = []
num_c_rays = 14
for r in range(num_c_rays):
    u = r / (num_c_rays - 1)
    y_base = -1.48
    z_base = 0.14 - u * 0.28
    
    angle = (u - 0.5) * 1.85
    length = 0.95 + 0.40 * (abs(u - 0.5) * 2.0)**1.6
    
    y_tip = y_base - length * math.cos(angle * 0.6)
    z_tip = z_base + length * math.sin(angle)
    
    p_base = Vector((0, y_base, z_base))
    p_tip = Vector((0, y_tip, z_tip))
    curve_vec = Vector((0, -0.08 * (u - 0.5), 0))
    caudal_rays.append(generate_ray_path(p_base, p_tip, curve_vec))

add_fin_3d(bm, caudal_rays, ray_radius=0.015, mat_ray_idx=1, mat_memb_idx=2, fin_normal=Vector((1, 0, 0)))

# --- Anal Fin ---
anal_rays = []
num_a_rays = 9
for r in range(num_a_rays):
    u = r / (num_a_rays - 1)
    y_base = -0.35 - u * 0.65
    t_body = (y_base + 1.48) / 2.90
    _, z_rad, z_center = get_body_radii(t_body)
    z_base = z_center - z_rad + 0.02
    
    h = 0.48 * math.sin(math.pi * (u**0.6))
    y_tip = y_base - 0.12 - 0.15 * u
    z_tip = z_base - h
    
    p_base = Vector((0, y_base, z_base))
    p_tip = Vector((0, y_tip, z_tip))
    curve_vec = Vector((0, -0.08, -0.04))
    anal_rays.append(generate_ray_path(p_base, p_tip, curve_vec))

add_fin_3d(bm, anal_rays, ray_radius=0.014, mat_ray_idx=1, mat_memb_idx=2, fin_normal=Vector((1, 0, 0)))

# --- Paired Pectoral Fins ---
for side in [1.0, -1.0]:
    pectoral_rays = []
    num_p_rays = 7
    p_base_center = Vector((side * 0.24, 0.45, -0.15))
    
    for r in range(num_p_rays):
        u = r / (num_p_rays - 1)
        spread = (u - 0.5) * 0.5
        dir_vec = Vector((side * (0.65 + 0.15 * u), -0.60 + spread, -0.35 - 0.30 * u)).normalized()
        length = 0.52 + 0.12 * math.sin(math.pi * u)
        
        p_base = p_base_center + Vector((side * 0.02 * u, -0.03 * u, 0.02 * u))
        p_tip = p_base + dir_vec * length
        curve_vec = Vector((side * 0.05, -0.04, -0.03))
        pectoral_rays.append(generate_ray_path(p_base, p_tip, curve_vec))
        
    fin_norm = Vector((side * 0.3, 0.8, -0.5)).normalized()
    add_fin_3d(bm, pectoral_rays, ray_radius=0.012, mat_ray_idx=1, mat_memb_idx=2, fin_normal=fin_norm)

# --- Paired Pelvic Fins ---
for side in [1.0, -1.0]:
    pelvic_rays = []
    num_pv_rays = 5
    pv_base_center = Vector((side * 0.08, 0.15, -0.62))
    
    for r in range(num_pv_rays):
        u = r / (num_pv_rays - 1)
        dir_vec = Vector((side * (0.20 + 0.15 * u), -0.45, -0.80)).normalized()
        length = 0.45 + 0.08 * math.sin(math.pi * u)
        
        p_base = pv_base_center + Vector((side * 0.01 * u, -0.02 * u, 0))
        p_tip = p_base + dir_vec * length
        curve_vec = Vector((side * 0.03, -0.03, -0.04))
        pelvic_rays.append(generate_ray_path(p_base, p_tip, curve_vec))
        
    fin_norm = Vector((side * 0.9, 0.2, 0.0)).normalized()
    add_fin_3d(bm, pelvic_rays, ray_radius=0.011, mat_ray_idx=1, mat_memb_idx=2, fin_normal=fin_norm)

# ---------------------------------------------------------
# Finalize Mesh and Modifiers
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
