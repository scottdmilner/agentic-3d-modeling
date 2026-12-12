import bpy
import bmesh
import math

# Clear existing objects, meshes, and materials
bpy.ops.wm.read_factory_settings(use_empty=True)

def create_quad_disk(bm, R, z_func, N=24, mat_id=0):
    """
    Creates an N x N quad grid mapped onto a disk of radius R.
    z_func(r) supplies the height z at radius r.
    Returns boundary vertices in counter-clockwise order aligned to angle 0 (x=R, y=0).
    Total perimeter vertices = 4 * N.
    """
    grid_verts = [[None for _ in range(N + 1)] for _ in range(N + 1)]

    for i in range(N + 1):
        u = -1.0 + 2.0 * i / N
        for j in range(N + 1):
            v = -1.0 + 2.0 * j / N

            if u == 0.0 and v == 0.0:
                x, y = 0.0, 0.0
            else:
                x = u * math.sqrt(max(0.0, 1.0 - (v ** 2) / 2.0)) * R
                y = v * math.sqrt(max(0.0, 1.0 - (u ** 2) / 2.0)) * R

            r = math.hypot(x, y)
            z = z_func(r)
            grid_verts[i][j] = bm.verts.new((x, y, z))

    # Create quad faces across the grid
    for i in range(N):
        for j in range(N):
            v00 = grid_verts[i][j]
            v10 = grid_verts[i + 1][j]
            v11 = grid_verts[i + 1][j + 1]
            v01 = grid_verts[i][j + 1]

            f = bm.faces.new((v00, v10, v11, v01))
            f.material_index = mat_id

    # Collect perimeter vertices in counter-clockwise order
    boundary = []
    for i in range(N):
        boundary.append(grid_verts[i][0])
    for j in range(N):
        boundary.append(grid_verts[N][j])
    for i in range(N, 0, -1):
        boundary.append(grid_verts[i][N])
    for j in range(N, 0, -1):
        boundary.append(grid_verts[0][j])

    # Cyclic shift so index 0 aligns with angle 0 (x=R, y=0)
    shift = 3 * N // 2
    shifted = [boundary[(k + shift) % (4 * N)] for k in range(4 * N)]
    return shifted

# Set up parameters
N_grid = 24
N_theta = 4 * N_grid  # 96 angular divisions around Z axis

bm = bmesh.new()

# 1. Inner center floor quad cap (Radius 0.5)
def z_inner(r):
    return 0.25 + 0.07 * ((r / 0.8) ** 2)

inner_boundary = create_quad_disk(bm, R=0.5, z_func=z_inner, N=N_grid, mat_id=0)

# 2. Outer bottom recessed cap (Radius 0.65)
def z_outer(r):
    return 0.05 + 0.01 * (1.0 - r / 0.65)

outer_boundary = create_quad_disk(bm, R=0.65, z_func=z_outer, N=N_grid, mat_id=1)

# Generate profile points between inner cap edge and outer cap edge
# Profile format: (radius, height, material_index)
profile_pts = []

# Inner deep wall curve
n_in_wall = 28
r_start, z_start = 0.5, z_inner(0.5)
for i in range(1, n_in_wall + 1):
    t = i / n_in_wall
    r = r_start + (2.12 - r_start) * (0.4 * t + 0.6 * (t ** 1.6))
    z = z_start + (1.95 - z_start) * (0.25 * t + 0.75 * (t ** 1.35))
    profile_pts.append((r, z, 0))

# Wide rounded rim transition
n_rim = 16
center_r, center_z = 2.12, 1.93
rim_radius_r, rim_radius_z = 0.15, 0.16
for i in range(1, n_rim + 1):
    t = i / n_rim
    angle = math.radians(125.0 - t * 160.0)
    r = center_r + rim_radius_r * math.cos(angle)
    z = center_z + rim_radius_z * math.sin(angle)
    mat = 0 if t <= 0.6 else 1
    profile_pts.append((r, z, mat))

# Outer smooth curved wall
n_out_wall = 32
for i in range(1, n_out_wall + 1):
    t = i / n_out_wall
    r = 2.24 - (2.24 - 0.86) * (0.30 * t + 0.70 * (t ** 0.85))
    z = 1.83 - (1.83 - 0.08) * t
    profile_pts.append((r, z, 1))

# Small circular flat base (foot ring profile)
profile_pts.append((0.86, 0.0, 1))   # Outer foot edge drop
profile_pts.append((0.76, 0.0, 1))   # Flat contact ring bottom
# Note: profile connects directly to outer_boundary ring at (0.65, 0.05)

# Build rotational vertex rings for lathe section
all_rings = [inner_boundary]
profile_mats = [0]  # Material index for quad bands between rings

for r, z, mat in profile_pts:
    ring = []
    for i in range(N_theta):
        angle = 2.0 * math.pi * i / N_theta
        x = r * math.cos(angle)
        y = r * math.sin(angle)
        v = bm.verts.new((x, y, z))
        ring.append(v)
    all_rings.append(ring)
    profile_mats.append(mat)

all_rings.append(outer_boundary)

# Connect consecutive rings with quad bands
for k in range(len(all_rings) - 1):
    ring_curr = all_rings[k]
    ring_next = all_rings[k + 1]
    mat_id = profile_mats[k]

    for i in range(N_theta):
        i_next = (i + 1) % N_theta
        v1 = ring_curr[i]
        v2 = ring_curr[i_next]
        v3 = ring_next[i_next]
        v4 = ring_next[i]
        f = bm.faces.new((v1, v2, v3, v4))
        f.material_index = mat_id

# Recalculate face normals for clean consistent orientation
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Transfer BMesh to object mesh
mesh = bpy.data.meshes.new("DeepServingBowlMesh")
bm.to_mesh(mesh)
bm.free()

bowl_obj = bpy.data.objects.new("DeepServingBowl", mesh)
bpy.context.scene.collection.objects.link(bowl_obj)

# Set smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Subdivision Surface modifier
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
