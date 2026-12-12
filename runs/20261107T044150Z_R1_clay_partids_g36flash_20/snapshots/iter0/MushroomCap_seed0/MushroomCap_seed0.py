import bpy
import bmesh
import math
from mathutils import Vector, noise

# Clear existing scene objects
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Setup Materials
def create_material(name, base_color, roughness=0.6):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = base_color
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = roughness
    return mat

mat_cap = create_material("Cap_Top_Beige", (0.74, 0.62, 0.48, 1.0), roughness=0.55)
mat_gills = create_material("Cap_Gills_Dark", (0.16, 0.11, 0.08, 1.0), roughness=0.80)

# Create Mesh and Object
mesh = bpy.data.meshes.new("MushroomCapMesh")
obj = bpy.data.objects.new("MushroomCap", mesh)
bpy.context.collection.objects.link(obj)

obj.data.materials.append(mat_cap)   # Material index 0
obj.data.materials.append(mat_gills) # Material index 1

bm = bmesh.new()

# Parameters
R_MAX = 1.65
H_CAP = 0.78
R_INNER = 0.16

def get_cap_top_z(r, theta):
    u = min(r / R_MAX, 1.0)
    
    # Primary smooth dome curve
    z = H_CAP * math.pow(max(0.0, 1.0 - u**2.2), 0.52)
    
    # Organic asymmetrical noise
    n_val = noise.fractal(Vector((r * math.cos(theta) * 0.75, r * math.sin(theta) * 0.75, 0.3)), 1.8, 2.0, 4)
    z += n_val * 0.11 * (1.0 - u**3)
    
    # Rim waviness
    rim_w = math.sin(theta * 6.0 + n_val * 2.5) * 0.035 * (u**2)
    z += rim_w
    
    # Organic wavy line patterns and grooves across upper surface
    wave_concentric = math.sin(r * 30.0 + math.sin(theta * 7.0) * 2.0) * 0.016
    wave_radial = math.sin(theta * 22.0 + math.cos(r * 14.0) * 3.0 + n_val * 4.0) * 0.012
    wave_fine = math.sin(r * 60.0 + theta * 10.0) * 0.004
    
    wavy_pattern = (wave_concentric + wave_radial + wave_fine) * (1.0 - u**5)
    
    return z + wavy_pattern

def get_cap_under_z(r, theta):
    u = min(r / R_MAX, 1.0)
    z_top = get_cap_top_z(r, theta)
    thickness = 0.045 + (1.0 - u)**1.5 * 0.22
    return z_top - thickness

# Build Cap Upper Surface
N_RINGS = 36
N_SECTORS = 96

top_vert_grid = {}
v_top_center = bm.verts.new((0.0, 0.0, get_cap_top_z(0.0, 0.0)))

for i in range(1, N_RINGS + 1):
    u = i / N_RINGS
    r = u * R_MAX
    for j in range(N_SECTORS):
        theta = j * 2.0 * math.pi / N_SECTORS
        x = r * math.cos(theta)
        y = r * math.sin(theta)
        z = get_cap_top_z(r, theta)
        
        dx = noise.noise(Vector((x * 2.5, y * 2.5, 1.0))) * 0.008
        dy = noise.noise(Vector((x * 2.5, y * 2.5, 2.0))) * 0.008
        
        v = bm.verts.new((x + dx, y + dy, z))
        top_vert_grid[(i, j)] = v

# Connect Top Cap Faces
for j in range(N_SECTORS):
    j_next = (j + 1) % N_SECTORS
    f = bm.faces.new([v_top_center, top_vert_grid[(1, j)], top_vert_grid[(1, j_next)]])
    f.material_index = 0

for i in range(1, N_RINGS):
    for j in range(N_SECTORS):
        j_next = (j + 1) % N_SECTORS
        v1 = top_vert_grid[(i, j)]
        v2 = top_vert_grid[(i, j_next)]
        v3 = top_vert_grid[(i + 1, j_next)]
        v4 = top_vert_grid[(i + 1, j)]
        f = bm.faces.new([v1, v2, v3, v4])
        f.material_index = 0

# Build Cap Underside Cavity Surface
under_vert_grid = {}

for i in range(N_RINGS + 1):
    u = i / N_RINGS
    r = R_INNER + u * (R_MAX - R_INNER)
    for j in range(N_SECTORS):
        theta = j * 2.0 * math.pi / N_SECTORS
        x = r * math.cos(theta)
        y = r * math.sin(theta)
        z = get_cap_under_z(r, theta)
        
        v = bm.verts.new((x, y, z))
        under_vert_grid[(i, j)] = v

# Connect Cap Outer Rim
for j in range(N_SECTORS):
    j_next = (j + 1) % N_SECTORS
    v_top1 = top_vert_grid[(N_RINGS, j)]
    v_top2 = top_vert_grid[(N_RINGS, j_next)]
    v_und2 = under_vert_grid[(N_RINGS, j_next)]
    v_und1 = under_vert_grid[(N_RINGS, j)]
    f = bm.faces.new([v_top1, v_top2, v_und2, v_und1])
    f.material_index = 0

# Connect Underside Cavity Faces
for i in range(N_RINGS):
    for j in range(N_SECTORS):
        j_next = (j + 1) % N_SECTORS
        v1 = under_vert_grid[(i, j)]
        v2 = under_vert_grid[(i + 1, j)]
        v3 = under_vert_grid[(i + 1, j_next)]
        v4 = under_vert_grid[(i, j_next)]
        f = bm.faces.new([v1, v2, v3, v4])
        f.material_index = 1

# Stem attachment socket (center cavity socket)
v_socket_center = bm.verts.new((0.0, 0.0, get_cap_under_z(R_INNER, 0.0) + 0.07))
for j in range(N_SECTORS):
    j_next = (j + 1) % N_SECTORS
    v1 = under_vert_grid[(0, j)]
    v2 = under_vert_grid[(0, j_next)]
    f = bm.faces.new([v_socket_center, v2, v1])
    f.material_index = 1

# Dense Gill Mesh Generation (Primary, Secondary, Tertiary Tiers)
N_PRIMARY = 96
N_SECONDARY = 96
N_TERTIARY = 192

gills_list = []

# Primary gills (full length)
for k in range(N_PRIMARY):
    angle = k * 2.0 * math.pi / N_PRIMARY
    gills_list.append((angle, R_INNER + 0.02, R_MAX - 0.03, 0.22))

# Secondary gills (mid length)
for k in range(N_SECONDARY):
    angle = (k + 0.5) * 2.0 * math.pi / N_SECONDARY
    gills_list.append((angle, 0.65, R_MAX - 0.03, 0.16))

# Tertiary gills (outer margin length)
for k in range(N_TERTIARY):
    angle = (k + 0.25) * 2.0 * math.pi / N_TERTIARY
    gills_list.append((angle, 1.12, R_MAX - 0.03, 0.10))

N_GILL_SEGS = 8
half_thick = 0.0035

for angle_g, r_start, r_end, max_depth in gills_list:
    dir_x = math.cos(angle_g)
    dir_y = math.sin(angle_g)
    perp_x = -dir_y
    perp_y = dir_x
    
    lt_verts, rt_verts, lb_verts, rb_verts = [], [], [], []
    
    for s in range(N_GILL_SEGS + 1):
        t_seg = s / N_GILL_SEGS
        r_curr = r_start + t_seg * (r_end - r_start)
        
        z_top = get_cap_under_z(r_curr, angle_g) - 0.004
        
        depth_profile = math.sin(t_seg * math.pi) ** 0.65
        g_depth = max_depth * depth_profile
        
        ripple = math.sin(r_curr * 34.0 + angle_g * 10.0) * 0.007
        z_bot = z_top - g_depth + ripple
        
        lat_w = math.sin(r_curr * 20.0 + angle_g * 5.0) * 0.005
        cx = r_curr * dir_x + perp_x * lat_w
        cy = r_curr * dir_y + perp_y * lat_w
        
        v_lt = bm.verts.new((cx + perp_x * half_thick, cy + perp_y * half_thick, z_top))
        v_rt = bm.verts.new((cx - perp_x * half_thick, cy - perp_y * half_thick, z_top))
        v_lb = bm.verts.new((cx + perp_x * half_thick, cy + perp_y * half_thick, z_bot))
        v_rb = bm.verts.new((cx - perp_x * half_thick, cy - perp_y * half_thick, z_bot))
        
        lt_verts.append(v_lt)
        rt_verts.append(v_rt)
        lb_verts.append(v_lb)
        rb_verts.append(v_rb)
    
    for s in range(N_GILL_SEGS):
        # Left side face
        fl = bm.faces.new([lt_verts[s], lt_verts[s+1], lb_verts[s+1], lb_verts[s]])
        fl.material_index = 1
        
        # Right side face
        fr = bm.faces.new([rt_verts[s+1], rt_verts[s], rb_verts[s], rb_verts[s+1]])
        fr.material_index = 1
        
        # Bottom edge face
        fb = bm.faces.new([lb_verts[s], lb_verts[s+1], rb_verts[s+1], rb_verts[s]])
        fb.material_index = 1

    # End caps
    f_start = bm.faces.new([lt_verts[0], rt_verts[0], rb_verts[0], lb_verts[0]])
    f_start.material_index = 1
    
    f_end = bm.faces.new([rt_verts[-1], lt_verts[-1], lb_verts[-1], rb_verts[-1]])
    f_end.material_index = 1

# Finalize Mesh
bm.to_mesh(mesh)
bm.free()

# Set Smooth Shading across all faces
for p in mesh.polygons:
    p.use_smooth = True

mesh.update()
