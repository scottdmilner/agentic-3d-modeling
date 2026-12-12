import bpy
import bmesh
import mathutils
from mathutils import Vector
import math

# Clear existing objects in the scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ---------------------------------------------------------
# Material Setups
# ---------------------------------------------------------

# 1. Periwinkle Blue-Gray Body Material (with subtle cloud-like noise)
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
# Object and Mesh Creation
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("FishMesh")
obj = bpy.data.objects.new("Fish", mesh)
bpy.context.collection.objects.link(obj)

# Append material slots
obj.data.materials.append(mat_body)  # Index 0
obj.data.materials.append(mat_ray)   # Index 1
obj.data.materials.append(mat_memb)  # Index 2
obj.data.materials.append(mat_eye)   # Index 3

bm = bmesh.new()

# Helper: Parametric Body Profile with sturdy caudal peduncle and smooth snout transition
def get_body_radii(t):
    # t in [0, 1]: 0 = tail peduncle (Y = -1.48), 1 = snout base (Y = 1.38)
    # Z radius: tall middle, sturdy caudal peduncle base, tapered snout
    z_base = 0.78 * math.sin(math.pi * (t**0.65))
    tail_boost_z = 0.20 * ((1.0 - t)**1.8)
    snout_taper_z = 0.08 * t
    z_rad = z_base + tail_boost_z + snout_taper_z

    # X radius: laterally compressed
    x_base = 0.24 * math.sin(math.pi * (t**0.60))
    tail_boost_x = 0.058 * ((1.0 - t)**1.8)
    snout_taper_x = 0.045 * t
    x_rad = x_base + tail_boost_x + snout_taper_x

    z_center = 0.12 * math.sin(math.pi * t) - 0.05
    return x_rad, z_rad, z_center

# ---------------------------------------------------------
# Topology Helper: Pure Quad Grid Cap for 24-vert Rings
# ---------------------------------------------------------
def cap_ring_with_quad_grid(bm, ring_verts, mat_idx, flip_normal=False):
    S = 6  # 24 verts / 4 sides = 6 segments per side
    grid = [[None for _ in range(S + 1)] for _ in range(S + 1)]
    
    # Map boundary ring vertices
    for j in range(S):
        grid[0][j] = ring_verts[j]
    for i in range(S):
        grid[i][S] = ring_verts[S + i]
    for j in range(S):
        grid[S][S - j] = ring_verts[2 * S + j]
    for i in range(S):
        grid[S - i][0] = ring_verts[3 * S + i]
    grid[0][0] = ring_verts[0]
    
    # Bilinear interpolation for internal grid positions
    for i in range(1, S):
        u = i / S
        for j in range(1, S):
            v = j / S
            p0j = grid[0][j].co
            pSj = grid[S][j].co
            pi0 = grid[i][0].co
            piS = grid[i][S].co
            p_interp = 0.5 * ((1.0 - u) * p0j + u * pSj + (1.0 - v) * pi0 + v * piS)
            grid[i][j] = bm.verts.new(p_interp)
            
    # Build 6x6 quad faces
    for i in range(S):
        for j in range(S):
            v00 = grid[i][j]
            v10 = grid[i + 1][j]
            v11 = grid[i + 1][j + 1]
            v01 = grid[i][j + 1]
            if not flip_normal:
                f = bm.faces.new((v00, v10, v11, v01))
            else:
                f = bm.faces.new((v00, v01, v11, v10))
            f.material_index = mat_idx

# ---------------------------------------------------------
# 1. Build Fish Body Geometry
# ---------------------------------------------------------
num_rings = 32
num_segments = 24
ring_verts = []

for i in range(num_rings):
    t = i / (num_rings - 1)
    y = -1.48 + t * 2.86  # Body extends up to Y = 1.38
    x_rad, z_rad, z_center = get_body_radii(t)
    
    r_verts = []
    for j in range(num_segments):
        angle = 2.0 * math.pi * j / num_segments
        x = x_rad * math.sin(angle)
        z = z_center + z_rad * math.cos(angle)
        v = bm.verts.new(Vector((x, y, z)))
        r_verts.append(v)
    ring_verts.append(r_verts)

# Body quad faces
for i in range(num_rings - 1):
    for j in range(num_segments):
        j_next = (j + 1) % num_segments
        v1 = ring_verts[i][j]
        v2 = ring_verts[i][j_next]
        v3 = ring_verts[i+1][j_next]
        v4 = ring_verts[i+1][j]
        f = bm.faces.new((v1, v2, v3, v4))
        f.material_index = 0

# Tail end cap with quad grid
cap_ring_with_quad_grid(bm, ring_verts[0], mat_idx=0, flip_normal=False)

# --- Prominent Open Mouth Cavity at Tip of Snout ---
mouth_z_center = get_body_radii(1.0)[2]

# Outer Lip Rim Ring (Y = 1.43)
lip_outer_verts = []
for j in range(num_segments):
    angle = 2.0 * math.pi * j / num_segments
    x = 0.058 * math.sin(angle)
    z = mouth_z_center + 0.042 * math.cos(angle)
    v = bm.verts.new(Vector((x, 1.43, z)))
    lip_outer_verts.append(v)

for j in range(num_segments):
    j_next = (j + 1) % num_segments
    f = bm.faces.new((ring_verts[-1][j], ring_verts[-1][j_next], lip_outer_verts[j_next], lip_outer_verts[j]))
    f.material_index = 0

# Lip Inner Rim Ring (Y = 1.42, tight loop creating sharp lip contour)
lip_inner_verts = []
for j in range(num_segments):
    angle = 2.0 * math.pi * j / num_segments
    x = 0.050 * math.sin(angle)
    z = mouth_z_center + 0.035 * math.cos(angle)
    v = bm.verts.new(Vector((x, 1.42, z)))
    lip_inner_verts.append(v)

for j in range(num_segments):
    j_next = (j + 1) % num_segments
    f = bm.faces.new((lip_outer_verts[j], lip_outer_verts[j_next], lip_inner_verts[j_next], lip_inner_verts[j]))
    f.material_index = 0

# Recessed Inner Mouth Cavity Ring (Y = 1.22)
inner_mouth_verts = []
for j in range(num_segments):
    angle = 2.0 * math.pi * j / num_segments
    x = 0.038 * math.sin(angle)
    z = mouth_z_center + 0.025 * math.cos(angle)
    v = bm.verts.new(Vector((x, 1.22, z)))
    inner_mouth_verts.append(v)

for j in range(num_segments):
    j_next = (j + 1) % num_segments
    f = bm.faces.new((lip_inner_verts[j], lip_inner_verts[j_next], inner_mouth_verts[j_next], inner_mouth_verts[j]))
    f.material_index = 0

# Quad cap for back of inner mouth cavity facing inward
cap_ring_with_quad_grid(bm, inner_mouth_verts, mat_idx=0, flip_normal=True)

# ---------------------------------------------------------
# 2. Build Embedded Quad-Sphere Eyes
# ---------------------------------------------------------
def add_quad_eye_sphere(bm, center, radius, mat_idx, scale_x=0.65, N=3):
    vert_map = {}
    for i in range(-N, N + 1):
        for j in range(-N, N + 1):
            for k in range(-N, N + 1):
                if max(abs(i), abs(j), abs(k)) == N:
                    v_raw = Vector((i / N, j / N, k / N)).normalized()
                    v_pos = Vector((
                        center.x + v_raw.x * radius * scale_x,
                        center.y + v_raw.y * radius,
                        center.z + v_raw.z * radius
                    ))
                    vert_map[(i, j, k)] = bm.verts.new(v_pos)

    faces_def = [
        (0,  N, 1, 2,  1),
        (0, -N, 1, 2, -1),
        (1,  N, 0, 2, -1),
        (1, -N, 0, 2,  1),
        (2,  N, 0, 1,  1),
        (2, -N, 0, 1, -1),
    ]

    for dim, val, u_dim, v_dim, direction in faces_def:
        for u in range(-N, N):
            for v in range(-N, N):
                c0 = [0, 0, 0]; c0[dim] = val; c0[u_dim] = u;     c0[v_dim] = v
                c1 = [0, 0, 0]; c1[dim] = val; c1[u_dim] = u + 1; c1[v_dim] = v
                c2 = [0, 0, 0]; c2[dim] = val; c2[u_dim] = u + 1; c2[v_dim] = v + 1
                c3 = [0, 0, 0]; c3[dim] = val; c3[u_dim] = u;     c3[v_dim] = v + 1

                v0 = vert_map[tuple(c0)]
                v1 = vert_map[tuple(c1)]
                v2 = vert_map[tuple(c2)]
                v3 = vert_map[tuple(c3)]

                if direction == 1:
                    f = bm.faces.new((v0, v1, v2, v3))
                else:
                    f = bm.faces.new((v0, v3, v2, v1))
                f.material_index = mat_idx

# Embed eyes naturally flush into head sides
add_quad_eye_sphere(bm, Vector((0.11, 0.88, 0.14)), radius=0.09, mat_idx=3, scale_x=0.65, N=3)
add_quad_eye_sphere(bm, Vector((-0.11, 0.88, 0.14)), radius=0.09, mat_idx=3, scale_x=0.65, N=3)

# ---------------------------------------------------------
# 3. Procedural Fin Generator (3D Ribbed Rays & Membrane)
# ---------------------------------------------------------
def generate_ray_path(p_base, p_tip, curve_vec, num_samples=6):
    path = []
    for s in range(num_samples):
        v = s / (num_samples - 1)
        p = p_base.lerp(p_tip, v)
        p += curve_vec * math.sin(math.pi * v)
        path.append(p)
    return path

def add_fin_to_bmesh(bm, ray_paths, ray_radius, mat_ray_idx, mat_memb_idx, fin_normal):
    num_rays = len(ray_paths)
    num_samples = len(ray_paths[0])
    
    ray_verts = []
    for r in range(num_rays):
        path = ray_paths[r]
        r_nodes = []
        for s in range(num_samples):
            P = path[s]
            if s < num_samples - 1:
                T = (path[s+1] - P).normalized()
            else:
                T = (P - path[s-1]).normalized()
            
            N = fin_normal.normalized()
            B = T.cross(N)
            if B.length < 1e-4:
                B = Vector((0, 0, 1))
            else:
                B.normalize()
            N = B.cross(T).normalized()
            
            r_t = ray_radius * (1.0 - 0.35 * (s / (num_samples - 1)))
            
            v0 = bm.verts.new(P + N * r_t + B * (r_t * 0.35))
            v1 = bm.verts.new(P - N * r_t + B * (r_t * 0.35))
            v2 = bm.verts.new(P - N * r_t - B * (r_t * 0.35))
            v3 = bm.verts.new(P + N * r_t - B * (r_t * 0.35))
            r_nodes.append((v0, v1, v2, v3))
        ray_verts.append(r_nodes)
        
    # Build 3D Tube Rays (Quads)
    for r in range(num_rays):
        for s in range(num_samples - 1):
            v0_a, v1_a, v2_a, v3_a = ray_verts[r][s]
            v0_b, v1_b, v2_b, v3_b = ray_verts[r][s+1]
            
            f1 = bm.faces.new((v0_a, v0_b, v1_b, v1_a))
            f2 = bm.faces.new((v1_a, v1_b, v2_b, v2_a))
            f3 = bm.faces.new((v2_a, v2_b, v3_b, v3_a))
            f4 = bm.faces.new((v3_a, v3_b, v0_b, v0_a))
            
            for f in (f1, f2, f3, f4):
                f.material_index = mat_ray_idx
                
    # Build Inter-Ray Membrane (Quads)
    for r in range(num_rays - 1):
        for s in range(num_samples - 1):
            curr_r = ray_verts[r]
            next_r = ray_verts[r+1]
            
            v_r_top_a, v_r_bot_a = curr_r[s][0], curr_r[s][3]
            v_r_top_b, v_r_bot_b = curr_r[s+1][0], curr_r[s+1][3]
            
            v_nr_top_a, v_nr_bot_a = next_r[s][1], next_r[s][2]
            v_nr_top_b, v_nr_bot_b = next_r[s+1][1], next_r[s+1][2]
            
            fm1 = bm.faces.new((v_r_top_a, v_r_top_b, v_nr_top_b, v_nr_top_a))
            fm2 = bm.faces.new((v_r_bot_a, v_nr_bot_a, v_nr_bot_b, v_r_bot_b))
            
            fm1.material_index = mat_memb_idx
            fm2.material_index = mat_memb_idx

# --- Dorsal Fin (Large Fan-Shaped Top Fin) ---
dorsal_rays = []
num_d_rays = 14
for r in range(num_d_rays):
    u = r / (num_d_rays - 1)
    y_base = 0.55 - u * 1.25
    t_body = (y_base + 1.48) / 2.86
    _, z_rad, z_center = get_body_radii(t_body)
    z_base = z_center + z_rad - 0.02
    
    h = 0.78 * math.sin(math.pi * (u**0.42)) + 0.15 * (1.0 - u)
    y_tip = y_base - 0.18 - 0.25 * u
    z_tip = z_base + h
    
    p_base = Vector((0, y_base, z_base))
    p_tip = Vector((0, y_tip, z_tip))
    curve_vec = Vector((0, -0.12, 0.05))
    
    dorsal_rays.append(generate_ray_path(p_base, p_tip, curve_vec))

add_fin_to_bmesh(bm, dorsal_rays, ray_radius=0.016, mat_ray_idx=1, mat_memb_idx=2, fin_normal=Vector((1, 0, 0)))

# --- Caudal Fin (Anchored in Thickened Tail Peduncle) ---
caudal_rays = []
num_c_rays = 18
for r in range(num_c_rays):
    u = r / (num_c_rays - 1)
    
    y_base = -1.41 - 0.04 * math.sin(math.pi * u)
    t_base = (y_base + 1.48) / 2.86
    _, z_rad_p, z_center_p = get_body_radii(t_base)
    
    z_base = z_center_p + (0.5 - u) * (1.85 * z_rad_p)
    
    angle = (u - 0.5) * 1.85
    length = 0.95 + 0.40 * (abs(u - 0.5) * 2.0)**1.6
    
    y_tip = y_base - length * math.cos(angle * 0.6)
    z_tip = z_base + length * math.sin(angle)
    
    p_base = Vector((0, y_base, z_base))
    p_tip = Vector((0, y_tip, z_tip))
    curve_vec = Vector((0, -0.08 * (u - 0.5), 0))
    
    caudal_rays.append(generate_ray_path(p_base, p_tip, curve_vec))

add_fin_to_bmesh(bm, caudal_rays, ray_radius=0.018, mat_ray_idx=1, mat_memb_idx=2, fin_normal=Vector((1, 0, 0)))

# --- Anal Fin (Small Rear Bottom Fin) ---
anal_rays = []
num_a_rays = 10
for r in range(num_a_rays):
    u = r / (num_a_rays - 1)
    y_base = -0.35 - u * 0.65
    t_body = (y_base + 1.48) / 2.86
    _, z_rad, z_center = get_body_radii(t_body)
    z_base = z_center - z_rad + 0.02
    
    h = 0.48 * math.sin(math.pi * (u**0.6))
    y_tip = y_base - 0.12 - 0.15 * u
    z_tip = z_base - h
    
    p_base = Vector((0, y_base, z_base))
    p_tip = Vector((0, y_tip, z_tip))
    curve_vec = Vector((0, -0.08, -0.04))
    
    anal_rays.append(generate_ray_path(p_base, p_tip, curve_vec))

add_fin_to_bmesh(bm, anal_rays, ray_radius=0.014, mat_ray_idx=1, mat_memb_idx=2, fin_normal=Vector((1, 0, 0)))

# --- Paired Pectoral Fins ---
for side in [1.0, -1.0]:
    pectoral_rays = []
    num_p_rays = 8
    p_base_center = Vector((side * 0.16, 0.45, -0.12))
    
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
    add_fin_to_bmesh(bm, pectoral_rays, ray_radius=0.012, mat_ray_idx=1, mat_memb_idx=2, fin_normal=fin_norm)

# --- Paired Pelvic Fins ---
for side in [1.0, -1.0]:
    pelvic_rays = []
    num_pv_rays = 6
    pv_base_center = Vector((side * 0.06, 0.15, -0.50))
    
    for r in range(num_pv_rays):
        u = r / (num_pv_rays - 1)
        dir_vec = Vector((side * (0.20 + 0.15 * u), -0.45, -0.80)).normalized()
        length = 0.45 + 0.08 * math.sin(math.pi * u)
        
        p_base = pv_base_center + Vector((side * 0.01 * u, -0.02 * u, 0))
        p_tip = p_base + dir_vec * length
        curve_vec = Vector((side * 0.03, -0.03, -0.04))
        
        pelvic_rays.append(generate_ray_path(p_base, p_tip, curve_vec))
        
    fin_norm = Vector((side * 0.9, 0.2, 0.0)).normalized()
    add_fin_to_bmesh(bm, pelvic_rays, ray_radius=0.011, mat_ray_idx=1, mat_memb_idx=2, fin_normal=fin_norm)

# ---------------------------------------------------------
# Finalize Mesh and Modifiers
# ---------------------------------------------------------
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(mesh)
bm.free()

# Set Smooth Shading
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Subdivision Surface Modifier for organic smoothness
subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Set active object
bpy.context.view_layer.objects.active = obj
obj.select_set(True)