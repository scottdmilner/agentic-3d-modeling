import math
import bmesh
import bpy
from mathutils import Vector

# ---------------------------------------------------------
# 1. Clear Default Scene
# ---------------------------------------------------------
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# ---------------------------------------------------------
# 2. Material Definitions
# ---------------------------------------------------------
def create_materials():
    # --- Body Material: Periwinkle Blue-Gray with cloud-like variation ---
    mat_body = bpy.data.materials.new(name="Mat_PeriwinkleBody")
    mat_body.use_nodes = True
    tree_b = mat_body.node_tree
    nodes_b = tree_b.nodes
    bsdf_b = nodes_b.get("Principled BSDF")
    
    if bsdf_b:
        bsdf_b.inputs["Roughness"].default_value = 0.4

    # Procedural cloud texture for subtle color variation
    tex_noise = nodes_b.new("ShaderNodeTexNoise")
    tex_noise.inputs["Scale"].default_value = 3.5
    tex_noise.inputs["Detail"].default_value = 2.0

    color_ramp_b = nodes_b.new("ShaderNodeValToRGB")
    color_ramp_b.color_ramp.elements[0].position = 0.3
    # Base periwinkle blue-gray
    color_ramp_b.color_ramp.elements[0].color = (0.22, 0.27, 0.44, 1.0)
    # Lighter cloudy periwinkle accent
    color_ramp_b.color_ramp.elements[1].position = 0.7
    color_ramp_b.color_ramp.elements[1].color = (0.36, 0.42, 0.58, 1.0)

    tree_b.links.new(tex_noise.outputs["Factor"], color_ramp_b.inputs[0])
    if bsdf_b:
        tree_b.links.new(color_ramp_b.outputs["Color"], bsdf_b.inputs["Base Color"])

    # --- Fin Material: Golden-Brown Striped Ray Pattern ---
    mat_fin = bpy.data.materials.new(name="Mat_GoldenFin")
    mat_fin.use_nodes = True
    tree_f = mat_fin.node_tree
    nodes_f = tree_f.nodes
    bsdf_f = nodes_f.get("Principled BSDF")

    if bsdf_f:
        bsdf_f.inputs["Roughness"].default_value = 0.3

    tex_wave = nodes_f.new("ShaderNodeTexWave")
    tex_wave.inputs["Scale"].default_value = 14.0
    tex_wave.inputs["Distortion"].default_value = 1.2

    color_ramp_f = nodes_f.new("ShaderNodeValToRGB")
    color_ramp_f.color_ramp.elements[0].position = 0.25
    color_ramp_f.color_ramp.elements[0].color = (0.68, 0.42, 0.14, 1.0)  # Bright golden brown
    color_ramp_f.color_ramp.elements[1].position = 0.75
    color_ramp_f.color_ramp.elements[1].color = (0.35, 0.18, 0.05, 1.0)  # Darker brown stripe

    tree_f.links.new(tex_wave.outputs["Color"], color_ramp_f.inputs[0])
    if bsdf_f:
        tree_f.links.new(color_ramp_f.outputs["Color"], bsdf_f.inputs["Base Color"])

    # --- Eye Material: Glossy Black ---
    mat_eye = bpy.data.materials.new(name="Mat_EyeBlack")
    mat_eye.use_nodes = True
    nodes_e = mat_eye.node_tree.nodes
    bsdf_e = nodes_e.get("Principled BSDF")

    if bsdf_e:
        bsdf_e.inputs["Base Color"].default_value = (0.01, 0.01, 0.01, 1.0)
        bsdf_e.inputs["Roughness"].default_value = 0.05

    return mat_body, mat_fin, mat_eye

mat_body, mat_fin, mat_eye = create_materials()

# ---------------------------------------------------------
# 3. Geometry Helpers (Pure Quad Topology)
# ---------------------------------------------------------
def interp_pts(pts, t):
    """Smooth cubic interpolation along a control point array."""
    n = len(pts) - 1
    if n <= 0:
        return Vector(pts[0])
    st = max(0.0, min(1.0, t)) * n
    idx = int(st)
    if idx >= n:
        return Vector(pts[-1])
    lt = st - idx
    smt = lt * lt * (3.0 - 2.0 * lt)  # Smoothstep
    return Vector(pts[idx]).lerp(Vector(pts[idx + 1]), smt)

def cap_ring_grid(bm, ring_verts, mat_idx=0, reverse_normal=False):
    """Caps a 16-vertex ring using a clean 4x4 quad grid."""
    if len(ring_verts) != 16:
        return
    
    g = [[None for _ in range(5)] for _ in range(5)]
    
    # Boundary vertices
    g[0][0] = ring_verts[0]
    g[0][1] = ring_verts[1]
    g[0][2] = ring_verts[2]
    g[0][3] = ring_verts[3]
    g[0][4] = ring_verts[4]
    
    g[1][4] = ring_verts[5]
    g[2][4] = ring_verts[6]
    g[3][4] = ring_verts[7]
    g[4][4] = ring_verts[8]
    
    g[4][3] = ring_verts[9]
    g[4][2] = ring_verts[10]
    g[4][1] = ring_verts[11]
    g[4][0] = ring_verts[12]
    
    g[3][0] = ring_verts[13]
    g[2][0] = ring_verts[14]
    g[1][0] = ring_verts[15]
    
    # Bilinear interpolation for internal vertices
    for r in range(1, 4):
        for c in range(1, 4):
            u = c / 4.0
            v = r / 4.0
            p_top = g[0][c].co
            p_bot = g[4][c].co
            p_left = g[r][0].co
            p_right = g[r][4].co
            
            p_horiz = p_left.lerp(p_right, u)
            p_vert = p_top.lerp(p_bot, v)
            pos = (p_horiz + p_vert) * 0.5
            
            g[r][c] = bm.verts.new(pos)
            
    # Build quad faces
    for r in range(4):
        for c in range(4):
            if reverse_normal:
                verts = (g[r][c], g[r+1][c], g[r+1][c+1], g[r][c+1])
            else:
                verts = (g[r][c], g[r][c+1], g[r+1][c+1], g[r+1][c])
            f = bm.faces.new(verts)
            f.material_index = mat_idx

def add_fin(bm, base_curve, tip_curve, num_rays, num_samples, rib_height, default_normal, mat_idx=1):
    """Generates a fan fin with physically 3D ribbed fin rays and quad topology."""
    grid = []
    
    for r in range(num_rays):
        t_r = r / max(1, num_rays - 1)
        p_base = interp_pts(base_curve, t_r)
        p_tip = interp_pts(tip_curve, t_r)
        
        norm = default_normal.normalized()
        is_ray = (r % 2 == 0)
        ray_verts = []
        
        for s in range(num_samples):
            t_s = s / max(1, num_samples - 1)
            pos = p_base.lerp(p_tip, t_s)
            
            # Apply 3D ribbed ray displacement along rays
            if is_ray and 0 < s < num_samples:
                disp_amount = rib_height * math.sin(t_s * math.pi)
                pos += norm * disp_amount
                
            v = bm.verts.new(pos)
            ray_verts.append(v)
            
        grid.append(ray_verts)
        
    # Construct clean quad faces across rays and webbing
    for r in range(num_rays - 1):
        for s in range(num_samples - 1):
            v1 = grid[r][s]
            v2 = grid[r + 1][s]
            v3 = grid[r + 1][s + 1]
            v4 = grid[r][s + 1]
            f = bm.faces.new((v1, v2, v3, v4))
            f.material_index = mat_idx

def add_eye(bm, center_pos, radius=0.06, segments=12, mat_idx=2):
    """Constructs a quad UV sphere for the eye."""
    grid = []
    stacks = segments
    slices = segments
    
    for i in range(stacks + 1):
        lat = math.pi * (i / stacks - 0.5)
        sin_lat = math.sin(lat)
        cos_lat = math.cos(lat)
        
        row = []
        for j in range(slices):
            lon = 2.0 * math.pi * j / slices
            sin_lon = math.sin(lon)
            cos_lon = math.cos(lon)
            
            vx = center_pos.x + radius * cos_lat * cos_lon
            vy = center_pos.y + radius * cos_lat * sin_lon
            vz = center_pos.z + radius * sin_lat
            
            v = bm.verts.new((vx, vy, vz))
            row.append(v)
        grid.append(row)
        
    for i in range(stacks):
        for j in range(slices):
            j_next = (j + 1) % slices
            v1 = grid[i][j]
            v2 = grid[i][j_next]
            v3 = grid[i + 1][j_next]
            v4 = grid[i + 1][j]
            f = bm.faces.new((v1, v2, v3, v4))
            f.material_index = mat_idx

# ---------------------------------------------------------
# 4. Construct Fish Mesh
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("FishMesh")
fish_obj = bpy.data.objects.new("Fish", mesh)
bpy.context.collection.objects.link(fish_obj)

# Assign material slots
fish_obj.data.materials.append(mat_body)  # Slot 0: Body
fish_obj.data.materials.append(mat_fin)   # Slot 1: Fins
fish_obj.data.materials.append(mat_eye)   # Slot 2: Eyes

bm = bmesh.new()

# --- 4A. Laterally Compressed Oval Body ---
# Define profile cross-sections along length X (X, Z_center, Y_radius, Z_radius)
body_rings_data = [
    (0.96,  0.00, 0.030, 0.040),  # Snout Tip / Mouth opening
    (0.90,  0.01, 0.070, 0.090),  # Snout front
    (0.80,  0.03, 0.120, 0.180),  # Snout back
    (0.65,  0.05, 0.170, 0.320),  # Head / Eye region
    (0.45,  0.06, 0.210, 0.460),  # Fore-body
    (0.20,  0.05, 0.230, 0.550),  # Mid-body Maximum Height
    (-0.05, 0.03, 0.210, 0.540),  # Mid-rear
    (-0.30, 0.02, 0.170, 0.460),  # Flank
    (-0.55, 0.01, 0.120, 0.320),  # Rear body
    (-0.75, 0.00, 0.070, 0.190),  # Tail peduncle start
    (-0.88, 0.00, 0.045, 0.110),  # Tail peduncle end
]

num_rings = len(body_rings_data)
num_ring_verts = 16  # Quads around ring circumference

ring_vert_grid = []

for i, (px, pz, ry, rz) in enumerate(body_rings_data):
    ring = []
    for j in range(num_ring_verts):
        angle = 2.0 * math.pi * j / num_ring_verts
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        
        vy = ry * sin_a
        vz = pz + rz * cos_a
        vx = px
        
        v = bm.verts.new((vx, vy, vz))
        ring.append(v)
    ring_vert_grid.append(ring)

# Connect body cross-sectional rings into quad faces
for i in range(num_rings - 1):
    r1 = ring_vert_grid[i]
    r2 = ring_vert_grid[i + 1]
    for j in range(num_ring_verts):
        j_next = (j + 1) % num_ring_verts
        v1 = r1[j]
        v2 = r1[j_next]
        v3 = r2[j_next]
        v4 = r2[j]
        f = bm.faces.new((v1, v2, v3, v4))
        f.material_index = 0

# --- 4B. Mouth Cavity & Tail Caps ---
# Build internal mouth cavity at snout tip (ring 0)
inner_mouth_ring = []
for j in range(num_ring_verts):
    angle = 2.0 * math.pi * j / num_ring_verts
    vy = 0.018 * math.sin(angle)
    vz = 0.024 * math.cos(angle)
    vx = 0.86  # Recessed inside snout
    v = bm.verts.new((vx, vy, vz))
    inner_mouth_ring.append(v)

for j in range(num_ring_verts):
    j_next = (j + 1) % num_ring_verts
    v1 = ring_vert_grid[0][j]
    v2 = inner_mouth_ring[j]
    v3 = inner_mouth_ring[j_next]
    v4 = ring_vert_grid[0][j_next]
    f = bm.faces.new((v1, v2, v3, v4))
    f.material_index = 0

# Quad cap for the back of mouth cavity
cap_ring_grid(bm, inner_mouth_ring, mat_idx=0, reverse_normal=True)

# Quad cap for the tail peduncle end
cap_ring_grid(bm, ring_vert_grid[-1], mat_idx=0, reverse_normal=False)

# --- 4C. Prominent Ribbed Fins ---

# 1. Large Fan-shaped Dorsal Fin
dorsal_base = [
    (0.45, 0.0, 0.52),
    (0.20, 0.0, 0.61),
    (-0.10, 0.0, 0.57),
    (-0.35, 0.0, 0.45),
    (-0.58, 0.0, 0.28)
]
dorsal_tip = [
    (0.40, 0.0, 0.82),
    (0.18, 0.0, 1.05),
    (-0.12, 0.0, 0.98),
    (-0.42, 0.0, 0.76),
    (-0.65, 0.0, 0.38)
]
add_fin(bm, dorsal_base, dorsal_tip, num_rays=17, num_samples=6, rib_height=0.015, default_normal=Vector((0, 1, 0)), mat_idx=1)

# 2. Large Fan-shaped Caudal (Tail) Fin
caudal_base = [
    (-0.88, 0.0, 0.11),
    (-0.88, 0.0, 0.04),
    (-0.88, 0.0, 0.0),
    (-0.88, 0.0, -0.04),
    (-0.88, 0.0, -0.11)
]
caudal_tip = [
    (-1.50, 0.0, 0.58),
    (-1.62, 0.0, 0.35),
    (-1.48, 0.0, 0.0),
    (-1.62, 0.0, -0.35),
    (-1.50, 0.0, -0.58)
]
add_fin(bm, caudal_base, caudal_tip, num_rays=19, num_samples=6, rib_height=0.015, default_normal=Vector((0, 1, 0)), mat_idx=1)

# 3. Anal Fin
anal_base = [
    (-0.15, 0.0, -0.52),
    (-0.35, 0.0, -0.45),
    (-0.55, 0.0, -0.32)
]
anal_tip = [
    (-0.25, 0.0, -0.80),
    (-0.46, 0.0, -0.74),
    (-0.62, 0.0, -0.46)
]
add_fin(bm, anal_base, anal_tip, num_rays=13, num_samples=5, rib_height=0.012, default_normal=Vector((0, 1, 0)), mat_idx=1)

# 4. Paired Pectoral Fins (Left & Right)
pectoral_left_base = [
    (0.42, 0.18, -0.02),
    (0.38, 0.19, -0.08),
    (0.34, 0.18, -0.14)
]
pectoral_left_tip = [
    (0.20, 0.42, -0.18),
    (0.10, 0.46, -0.28),
    (0.04, 0.40, -0.32)
]
add_fin(bm, pectoral_left_base, pectoral_left_tip, num_rays=11, num_samples=5, rib_height=0.010, default_normal=Vector((0.5, 0.5, 0.7)), mat_idx=1)

pectoral_right_base = [(x, -y, z) for (x, y, z) in pectoral_left_base]
pectoral_right_tip = [(x, -y, z) for (x, y, z) in pectoral_left_tip]
add_fin(bm, pectoral_right_base, pectoral_right_tip, num_rays=11, num_samples=5, rib_height=0.010, default_normal=Vector((0.5, -0.5, 0.7)), mat_idx=1)

# 5. Paired Pelvic Fins (Left & Right)
pelvic_left_base = [
    (0.18, 0.07, -0.52),
    (0.10, 0.06, -0.54)
]
pelvic_left_tip = [
    (0.02, 0.15, -0.82),
    (-0.08, 0.12, -0.86)
]
add_fin(bm, pelvic_left_base, pelvic_left_tip, num_rays=9, num_samples=4, rib_height=0.008, default_normal=Vector((0.7, 0.4, 0.2)), mat_idx=1)

pelvic_right_base = [(x, -y, z) for (x, y, z) in pelvic_left_base]
pelvic_right_tip = [(x, -y, z) for (x, y, z) in pelvic_left_tip]
add_fin(bm, pelvic_right_base, pelvic_right_tip, num_rays=9, num_samples=4, rib_height=0.008, default_normal=Vector((0.7, -0.4, 0.2)), mat_idx=1)

# --- 4D. Circular Black Eyes ---
add_eye(bm, Vector((0.64, 0.165, 0.12)), radius=0.06, segments=12, mat_idx=2)
add_eye(bm, Vector((0.64, -0.165, 0.12)), radius=0.06, segments=12, mat_idx=2)

# ---------------------------------------------------------
# 5. Finalize Object & Modifiers
# ---------------------------------------------------------
bm.to_mesh(mesh)
bm.free()

# Set smooth shading for all faces
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Solidify modifier to give thin fin geometry realistic 3D thickness
solid_mod = fish_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
solid_mod.thickness = 0.004
solid_mod.offset = 0.0

# Add Subdivision Surface modifier for smooth organic curvature
subsurf_mod = fish_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf_mod.levels = 2
subsurf_mod.render_levels = 2