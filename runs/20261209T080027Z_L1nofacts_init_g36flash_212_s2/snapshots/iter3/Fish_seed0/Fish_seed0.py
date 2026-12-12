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
ramp_body.color_ramp.elements[0].color = (0.36, 0.42, 0.56, 1.0)  # Darker periwinkle
ramp_body.color_ramp.elements[1].position = 0.75
ramp_body.color_ramp.elements[1].color = (0.52, 0.58, 0.72, 1.0)  # Lighter periwinkle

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
ramp_ray.color_ramp.elements[0].color = (0.75, 0.48, 0.16, 1.0)  # Bright golden brown
ramp_ray.color_ramp.elements[1].position = 0.7
ramp_ray.color_ramp.elements[1].color = (0.42, 0.24, 0.08, 1.0)  # Deep stripe brown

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

# Helper: Parametric Body Profile
def get_body_radii(t):
    # t in [0, 1]: 0 = tail peduncle (Y = -1.48), 1 = snout tip (Y = 1.45)
    t = max(0.0, min(1.0, t))
    # Height (Z radius): substantial base at tail (0.22) so peduncle is solid and smooth
    z_rad = 0.88 * math.sin(math.pi * (t**0.65)) * (1.0 - 0.20 * ((1.0 - t)**2)) + 0.22 * (1.0 - t) + 0.06 * t
    # Width (X radius): laterally compressed, smooth peduncle width (0.07)
    x_rad = 0.28 * math.sin(math.pi * (t**0.60)) * (1.0 - 0.25 * ((1.0 - t)**2)) + 0.07 * (1.0 - t) + 0.04 * t
    # Vertical offset profile
    z_center = 0.12 * math.sin(math.pi * t) - 0.04 * (1.0 - t)
    return x_rad, z_rad, z_center

# ---------------------------------------------------------
# 1. Build Fish Body Geometry
# ---------------------------------------------------------
num_rings = 36
num_segments = 28
ring_verts = []

for i in range(num_rings):
    t = i / (num_rings - 1)
    y = -1.48 + t * 2.93
    x_rad, z_rad, z_center = get_body_radii(t)
    
    r_verts = []
    for j in range(num_segments):
        angle = 2.0 * math.pi * j / num_segments
        x = x_rad * math.sin(angle)
        z = z_center + z_rad * math.cos(angle)
        v = bm.verts.new(Vector((x, y, z)))
        r_verts.append(v)
    ring_verts.append(r_verts)

# Body faces
for i in range(num_rings - 1):
    for j in range(num_segments):
        j_next = (j + 1) % num_segments
        v1 = ring_verts[i][j]
        v2 = ring_verts[i][j_next]
        v3 = ring_verts[i+1][j_next]
        v4 = ring_verts[i+1][v_idx if 'v_idx' in locals() else j]
        v4 = ring_verts[i+1][j]
        f = bm.faces.new((v1, v2, v3, v4))
        f.material_index = 0

# Tail end cap (smooth quad-capped caudal peduncle base connection)
tail_center_z = get_body_radii(0.0)[2]
tail_z_rad = get_body_radii(0.0)[1]
tail_x_rad = get_body_radii(0.0)[0]

inner_ring_verts = []
for j in range(num_segments):
    angle = 2.0 * math.pi * j / num_segments
    x = tail_x_rad * 0.50 * math.sin(angle)
    z = tail_center_z + tail_z_rad * 0.90 * math.cos(angle)
    v = bm.verts.new(Vector((x, -1.49, z)))
    inner_ring_verts.append(v)

# Bridge outer ring to inner ring
for j in range(num_segments):
    j_next = (j + 1) % num_segments
    v1 = ring_verts[0][j]
    v2 = ring_verts[0][j_next]
    v3 = inner_ring_verts[j_next]
    v4 = inner_ring_verts[j]
    f = bm.faces.new((v1, v2, v3, v4))
    f.material_index = 0

# Fill inner ring vertically with quads and end-triangles
f_top = bm.faces.new((inner_ring_verts[0], inner_ring_verts[1], inner_ring_verts[27]))
f_top.material_index = 0

for k in range(1, 13):
    v_r = inner_ring_verts[k]
    v_r_next = inner_ring_verts[k + 1]
    v_l_next = inner_ring_verts[28 - (k + 1)]
    v_l = inner_ring_verts[28 - k]
    f = bm.faces.new((v_r, v_r_next, v_l_next, v_l))
    f.material_index = 0

f_bot = bm.faces.new((inner_ring_verts[13], inner_ring_verts[14], inner_ring_verts[15]))
f_bot.material_index = 0

# Integrated Pointed Mouth Cavity
mouth_z_center = get_body_radii(1.0)[2]
inner_mouth_verts = []
for j in range(num_segments):
    angle = 2.0 * math.pi * j / num_segments
    x = 0.025 * math.sin(angle)
    z = mouth_z_center + 0.038 * math.cos(angle)
    v = bm.verts.new(Vector((x, 1.37, z)))
    inner_mouth_verts.append(v)

for j in range(num_segments):
    j_next = (j + 1) % num_segments
    v1 = ring_verts[-1][j]
    v2 = ring_verts[-1][j_next]
    v3 = inner_mouth_verts[j_next]
    v4 = inner_mouth_verts[j]
    f = bm.faces.new((v1, v2, v3, v4))
    f.material_index = 0

mouth_back = bm.verts.new(Vector((0, 1.34, mouth_z_center)))
for j in range(num_segments):
    j_next = (j + 1) % num_segments
    f = bm.faces.new((inner_mouth_verts[j], inner_mouth_verts[j_next], mouth_back))
    f.material_index = 0

# ---------------------------------------------------------
# 2. Build Embedded Eyes
# ---------------------------------------------------------
def add_eye_sphere(bm, center, radius, mat_idx):
    u_steps = 16
    v_steps = 12
    sphere_verts = []
    for i in range(v_steps + 1):
        lat = math.pi * (i / v_steps - 0.5)
        r_lat = radius * math.cos(lat)
        z_lat = radius * math.sin(lat)
        row = []
        for j in range(u_steps):
            lon = 2.0 * math.pi * j / u_steps
            x = center.x + r_lat * math.cos(lon) * 0.35
            y = center.y + r_lat * math.sin(lon)
            z = center.z + z_lat
            row.append(bm.verts.new(Vector((x, y, z))))
        sphere_verts.append(row)
    
    for i in range(v_steps):
        for j in range(u_steps):
            j_next = (j + 1) % u_steps
            v1 = sphere_verts[i][j]
            v2 = sphere_verts[i][j_next]
            v3 = sphere_verts[i+1][j_next]
            v4 = sphere_verts[i+1][j]
            f = bm.faces.new((v1, v2, v3, v4))
            f.material_index = mat_idx

add_eye_sphere(bm, Vector((0.155, 0.92, 0.15)), 0.085, mat_idx=3)
add_eye_sphere(bm, Vector((-0.155, 0.92, 0.15)), 0.085, mat_idx=3)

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
        
    # Build 3D Tube Rays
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
                
    # Build Inter-Ray Membrane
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
    y_base = 0.50 - u * 1.25
    t_body = (y_base + 1.48) / 2.93
    _, z_rad, z_center = get_body_radii(t_body)
    z_base = z_center + z_rad - 0.015
    
    h = 0.78 * math.sin(math.pi * (u**0.42)) + 0.15 * (1.0 - u)
    y_tip = y_base - 0.18 - 0.25 * u
    z_tip = z_base + h
    
    p_base = Vector((0, y_base, z_base))
    p_tip = Vector((0, y_tip, z_tip))
    curve_vec = Vector((0, -0.12, 0.05))
    
    dorsal_rays.append(generate_ray_path(p_base, p_tip, curve_vec))

add_fin_to_bmesh(bm, dorsal_rays, ray_radius=0.016, mat_ray_idx=1, mat_memb_idx=2, fin_normal=Vector((1, 0, 0)))

# --- Caudal Fin (Broad Fan/Forked Tail Fin solidly embedded into caudal peduncle) ---
caudal_rays = []
num_c_rays = 18
for r in range(num_c_rays):
    u = r / (num_c_rays - 1)
    
    # Deeply embed ray bases inside the body caudal peduncle to prevent gap/pinching
    y_base = -1.35 - 0.08 * (1.0 - math.cos(math.pi * (u - 0.5)))
    t_body = (y_base + 1.48) / 2.93
    _, z_rad_b, z_center_b = get_body_radii(t_body)
    
    # Vertically span across the full peduncle height
    z_base = z_center_b + (0.5 - u) * (2.0 * z_rad_b * 0.82)
    
    angle = (u - 0.5) * 1.75
    length = 0.95 + 0.38 * (abs(u - 0.5) * 2.0)**1.5
    
    y_tip = -1.48 - length * math.cos(angle * 0.52)
    z_tip = z_center_b + length * math.sin(angle)
    
    p_base = Vector((0, y_base, z_base))
    p_tip = Vector((0, y_tip, z_tip))
    curve_vec = Vector((0, -0.06 * (u - 0.5), 0))
    
    caudal_rays.append(generate_ray_path(p_base, p_tip, curve_vec))

add_fin_to_bmesh(bm, caudal_rays, ray_radius=0.016, mat_ray_idx=1, mat_memb_idx=2, fin_normal=Vector((1, 0, 0)))

# --- Anal Fin (Small Rear Bottom Fin) ---
anal_rays = []
num_a_rays = 10
for r in range(num_a_rays):
    u = r / (num_a_rays - 1)
    y_base = -0.30 - u * 0.65
    t_body = (y_base + 1.48) / 2.93
    _, z_rad, z_center = get_body_radii(t_body)
    z_base = z_center - z_rad + 0.015
    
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
    p_base_center = Vector((side * 0.23, 0.45, -0.10))
    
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

# --- Paired Pelvic Fins (Fan/Blade Shape with Ribbed Fin Rays) ---
for side in [1.0, -1.0]:
    pelvic_rays = []
    num_pv_rays = 8
    
    for r in range(num_pv_rays):
        u = r / (num_pv_rays - 1)
        # Base distributed along the lower ventral profile
        y_b = 0.28 - u * 0.18
        t_body = (y_b + 1.48) / 2.93
        x_rad_b, z_rad_b, z_center_b = get_body_radii(t_body)
        
        x_b = side * (x_rad_b * 0.65)
        z_b = z_center_b - z_rad_b + 0.02
        p_base = Vector((x_b, y_b, z_b))
        
        # Fan direction: rays spread outwards and backwards in a distinct blade shape
        dir_x = side * (0.35 - 0.20 * u)
        dir_y = -0.35 - 0.55 * u
        dir_z = -0.75 + 0.40 * u
        dir_vec = Vector((dir_x, dir_y, dir_z)).normalized()
        
        # Blade length contour matching fin structure
        length = 0.54 * math.sin(0.2 + 0.7 * math.pi * (1.0 - u)) + 0.10
        
        p_tip = p_base + dir_vec * length
        curve_vec = Vector((side * 0.04 * (1.0 - u), -0.04, -0.03))
        
        pelvic_rays.append(generate_ray_path(p_base, p_tip, curve_vec))
        
    fin_norm = Vector((side * 0.7, 0.4, -0.5)).normalized()
    add_fin_to_bmesh(bm, pelvic_rays, ray_radius=0.013, mat_ray_idx=1, mat_memb_idx=2, fin_normal=fin_norm)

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
