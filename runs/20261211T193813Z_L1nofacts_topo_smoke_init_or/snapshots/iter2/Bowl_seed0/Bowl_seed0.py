import bpy
import bmesh
import math

# Clear existing objects, meshes, and materials
bpy.ops.wm.read_factory_settings(use_empty=True)

def get_bowl_profile(r_cap=0.25):
    """
    Generates a 2D cross-section profile of the deep serving bowl.
    The profile starts at r = r_cap on the inner floor and ends at r = r_cap on the outer floor,
    leaving clean circular boundary loops that are seamlessly capped with pure quad grids.
    Returns a list of tuples: (radius, height, material_index)
    Material Index 0: Deep Blue-Gray Interior Glaze
    Material Index 1: Dark Slate/Charcoal Exterior
    """
    pts = []
    
    # 1. Inner floor (radius: r_cap -> 0.8)
    n_floor = 8
    for i in range(n_floor + 1):
        t = i / n_floor
        r = r_cap + (0.8 - r_cap) * t
        z = 0.25 + 0.07 * ((r / 0.8) ** 2)
        pts.append((r, z, 0))
        
    # 2. Inner deep wall curve (radius: 0.8 -> 2.12, height: 0.32 -> 1.95)
    n_in_wall = 24
    for i in range(1, n_in_wall + 1):
        t = i / n_in_wall
        r = 0.8 + (2.12 - 0.8) * (0.4 * t + 0.6 * (t ** 1.6))
        z = 0.32 + (1.95 - 0.32) * (0.25 * t + 0.75 * (t ** 1.35))
        pts.append((r, z, 0))
        
    # 3. Wide rounded rim transition (arc curving over the lip)
    n_rim = 14
    center_r = 2.12
    center_z = 1.93
    rim_radius_r = 0.15
    rim_radius_z = 0.16
    for i in range(1, n_rim + 1):
        t = i / n_rim
        angle = math.radians(125 - t * 160)
        r = center_r + rim_radius_r * math.cos(angle)
        z = center_z + rim_radius_z * math.sin(angle)
        mat = 0 if t <= 0.7 else 1
        pts.append((r, z, mat))
        
    # 4. Outer smooth curved wall (radius: 2.24 -> 0.90, height: 1.83 -> 0.08)
    n_out_wall = 28
    for i in range(1, n_out_wall + 1):
        t = i / n_out_wall
        r = 2.24 - (2.24 - 0.90) * (0.30 * t + 0.70 * (t ** 0.85))
        z = 1.83 - (1.83 - 0.08) * t
        pts.append((r, z, 1))
        
    # 5. Small circular flat base (foot ring profile)
    pts.append((0.86, 0.0, 1))   # Outer foot edge drop
    pts.append((0.76, 0.0, 1))   # Flat contact ring bottom
    pts.append((0.72, 0.05, 1))  # Recessed inner foot step
    
    # 6. Recessed bottom floor (radius: 0.72 -> r_cap)
    n_recess = 8
    for i in range(1, n_recess + 1):
        t = i / n_recess
        r = 0.72 - (0.72 - r_cap) * t
        z = 0.05 + 0.01 * (r / 0.72)
        pts.append((r, z, 1))
        
    return pts

def grid_to_ring_index(i, j, K):
    """
    Maps boundary coordinates (i, j) of a (K+1)x(K+1) quad grid to a continuous 
    ring vertex index m in [0, 4K - 1]. Returns None for interior grid points.
    """
    half_K = K // 2
    if i == K and j >= half_K:
        return j - half_K
    elif j == K:
        return 3 * half_K - i
    elif i == 0:
        return 5 * half_K - j
    elif j == 0:
        return i + 5 * half_K
    elif i == K and j < half_K:
        return j + 7 * half_K
    return None

def build_quad_cap(bm, boundary_ring, r_cap, z_func, K, mat_id, flip_normals=False):
    """
    Fills a circular boundary loop with an all-quad grid cap using squircle mapping.
    Ensures 100% quad faces, perfect manifold continuity, and no high-valence poles.
    """
    cap_verts = [[None for _ in range(K + 1)] for _ in range(K + 1)]
    
    for i in range(K + 1):
        for j in range(K + 1):
            m = grid_to_ring_index(i, j, K)
            if m is not None:
                cap_verts[i][j] = boundary_ring[m]
            else:
                u = -1.0 + 2.0 * i / K
                v = -1.0 + 2.0 * j / K
                x = u * math.sqrt(max(0.0, 1.0 - 0.5 * v * v)) * r_cap
                y = v * math.sqrt(max(0.0, 1.0 - 0.5 * u * u)) * r_cap
                r = math.sqrt(x * x + y * y)
                z = z_func(r)
                cap_verts[i][j] = bm.verts.new((x, y, z))
                
    for i in range(K):
        for j in range(K):
            v00 = cap_verts[i][j]
            v10 = cap_verts[i + 1][j]
            v11 = cap_verts[i + 1][j + 1]
            v01 = cap_verts[i][j + 1]
            
            if not flip_normals:
                f = bm.faces.new((v00, v10, v11, v01))
            else:
                f = bm.faces.new((v00, v01, v11, v10))
            f.material_index = mat_id

# Grid division resolution parameters (N_theta = 4 * K = 48)
K = 12
N_theta = 4 * K
r_cap = 0.25

profile_pts = get_bowl_profile(r_cap)
M = len(profile_pts)

bm = bmesh.new()

# Create rotational rings for the bowl body
ring_verts = []
for k, (r, z, mat) in enumerate(profile_pts):
    ring = []
    for m in range(N_theta):
        angle = 2.0 * math.pi * m / N_theta
        x = r * math.cos(angle)
        y = r * math.sin(angle)
        v = bm.verts.new((x, y, z))
        ring.append(v)
    ring_verts.append(ring)

bm.verts.ensure_lookup_table()

# Create quad faces between profile rings
for k in range(M - 1):
    mat_id = profile_pts[k][2]
    for m in range(N_theta):
        m_next = (m + 1) % N_theta
        v1 = ring_verts[k][m]
        v2 = ring_verts[k][m_next]
        v3 = ring_verts[k + 1][m_next]
        v4 = ring_verts[k + 1][m]
        f = bm.faces.new((v1, v2, v3, v4))
        f.material_index = mat_id

# Cap inner floor with pure quad topology
build_quad_cap(
    bm,
    ring_verts[0],
    r_cap,
    lambda r: 0.25 + 0.07 * ((r / 0.8) ** 2),
    K,
    mat_id=0,
    flip_normals=False
)

# Cap recessed bottom floor with pure quad topology
build_quad_cap(
    bm,
    ring_verts[-1],
    r_cap,
    lambda r: 0.05 + 0.01 * (r / 0.72),
    K,
    mat_id=1,
    flip_normals=True
)

# Recalculate face normals for consistent orientation
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Transfer BMesh to new mesh object
mesh = bpy.data.meshes.new("DeepServingBowlMesh")
bm.to_mesh(mesh)
bm.free()

bowl_obj = bpy.data.objects.new("DeepServingBowl", mesh)
bpy.context.scene.collection.objects.link(bowl_obj)

# Set smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Subdivision Surface modifier for refined smooth finish
subsurf = bowl_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.render_levels = 2
subsurf.levels = 1

# Material 0: Deep Blue-Gray Interior Ceramic Glaze
mat_int = bpy.data.materials.new(name="Interior_BlueGray_Glaze")
mat_int.use_nodes = True
nodes_int = mat_int.node_tree.nodes
bsdf_int = nodes_int.get("Principled BSDF")
if bsdf_int:
    bsdf_int.inputs["Base Color"].default_value = (0.05, 0.12, 0.20, 1.0)
    bsdf_int.inputs["Roughness"].default_value = 0.16
    if "Coat Weight" in bsdf_int.inputs:
        bsdf_int.inputs["Coat Weight"].default_value = 0.4

# Material 1: Dark Slate/Charcoal Matte Exterior
mat_ext = bpy.data.materials.new(name="Exterior_Dark_Slate")
mat_ext.use_nodes = True
nodes_ext = mat_ext.node_tree.nodes
bsdf_ext = nodes_ext.get("Principled BSDF")
if bsdf_ext:
    bsdf_ext.inputs["Base Color"].default_value = (0.03, 0.032, 0.038, 1.0)
    bsdf_ext.inputs["Roughness"].default_value = 0.55

# Assign materials to bowl object
bowl_obj.data.materials.append(mat_int)
bowl_obj.data.materials.append(mat_ext)

# Set up elevated three-quarter perspective camera view
cam_data = bpy.data.cameras.new("Camera")
cam_data.lens = 50
cam_obj = bpy.data.objects.new("Camera", cam_data)
bpy.context.scene.collection.objects.link(cam_obj)

cam_obj.location = (3.8, -4.6, 3.4)
cam_obj.rotation_euler = (math.radians(56), math.radians(0), math.radians(40))
bpy.context.scene.camera = cam_obj

# Add three-point directional sun lights
key_light_data = bpy.data.lights.new(name="Key_Light", type='SUN')
key_light_data.energy = 3.5
key_light_data.color = (1.0, 0.96, 0.90)
key_light_obj = bpy.data.objects.new("Key_Light", key_light_data)
key_light_obj.location = (4.0, -3.0, 5.0)
key_light_obj.rotation_euler = (math.radians(45), math.radians(15), math.radians(30))
bpy.context.scene.collection.objects.link(key_light_obj)

fill_light_data = bpy.data.lights.new(name="Fill_Light", type='SUN')
fill_light_data.energy = 1.2
fill_light_data.color = (0.85, 0.92, 1.0)
fill_light_obj = bpy.data.objects.new("Fill_Light", fill_light_data)
fill_light_obj.location = (-4.0, -2.0, 4.0)
fill_light_obj.rotation_euler = (math.radians(50), math.radians(-30), math.radians(-40))
bpy.context.scene.collection.objects.link(fill_light_obj)

# Make bowl the active selected object
bpy.context.view_layer.objects.active = bowl_obj
bowl_obj.select_set(True)
