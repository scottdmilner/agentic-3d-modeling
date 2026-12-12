import bpy
import math
from mathutils import Vector

# Clear existing objects, meshes, and materials
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# Grid resolution for smooth parametric base cage
NX = 12  # Cross-sectional segments across width
NY = 64  # Longitudinal segments along length

TOTAL_LENGTH = 0.200  # 20 cm total length
NECK_Y = 0.115        # Transition line between handle and bowl

def get_spoon_geometry(y):
    """
    Returns (half_width, z_center, z_rim, thickness) for position y along spoon length.
    """
    if y < NECK_Y:
        # --- HANDLE REGION ---
        t = y / NECK_Y  # 0 at tail end, 1 at neck
        
        # Flared, rounded tail tapering to slender neck
        w_tail_tip = 0.0035
        w_tail_flare = 0.0075  # 15mm max handle width near back
        w_neck = 0.0032        # 6.4mm neck width
        
        if t < 0.15:
            # Rounding at back end of handle
            f = t / 0.15
            half_w = w_tail_tip + (w_tail_flare - w_tail_tip) * math.sin(f * math.pi * 0.5)
        else:
            # Smooth taper from flare down to neck waist
            f = (t - 0.15) / 0.85
            half_w = w_neck + (w_tail_flare - w_neck) * 0.5 * (1.0 + math.cos(f * math.pi))
            
        # Ergonomic longitudinal arch along handle
        z_center = 0.0045 * math.sin(t * math.pi) - 0.0010 * t
        z_rim = z_center
        
        # Solid handle thickness
        thickness = 0.0024 + 0.0006 * math.sin(t * math.pi)
        
    else:
        # --- BOWL REGION ---
        t = (y - NECK_Y) / (TOTAL_LENGTH - NECK_Y)  # 0 at neck, 1 at bowl tip
        
        w_neck = 0.0032
        w_bowl_max = 0.0215  # 43mm widest part of bowl
        
        if t > 0.85:
            # Smooth rounding toward tip of bowl
            f = (1.0 - t) / 0.15
            half_w = 0.0030 + (w_bowl_max - 0.0030) * math.sin(f * math.pi * 0.5)
        else:
            # Oval shape expansion
            oval_shape = math.sin((t / 0.85) ** 0.75 * math.pi * 0.5)
            half_w = w_neck + (w_bowl_max - w_neck) * oval_shape
            
        # Bowl rim profile (curves up gently along sides/tip)
        z_rim = -0.0010 + 0.0040 * math.sin(t * math.pi * 0.9)
        
        # Deep concave dish dip
        bowl_depth = 0.0095 * math.sin(t ** 0.80 * math.pi)
        z_center = z_rim - bowl_depth
        
        # Thin wall for bowl rim
        thickness = 0.0018 * (1.0 - 0.45 * t)
        
    return half_w, z_center, z_rim, thickness


# Generate 3D Vertices (Layer 0 = Top surface, Layer 1 = Bottom surface)
verts = []
for k in range(2):  # 0: top, 1: bottom
    for j in range(NY + 1):
        y = (j / NY) * TOTAL_LENGTH
        half_w, z_center, z_rim, thickness = get_spoon_geometry(y)
        
        for i in range(NX + 1):
            u = (i / NX) * 2.0 - 1.0  # Normalized x across profile: -1 to 1
            x = u * half_w
            
            if y <= NECK_Y:
                # Convex top profile on handle
                z_top = z_center + 0.0007 * (1.0 - u * u)
            else:
                # Dish shaped parabolic curve for bowl interior
                z_top = z_center + (z_rim - z_center) * (abs(u) ** 2.0)
                
            if k == 0:
                z = z_top
            else:
                z = z_top - thickness
                
            verts.append((x, y, z))

# Center spoon around local origin
y_center = TOTAL_LENGTH * 0.5
z_center_avg = sum(v[2] for v in verts) / len(verts)

verts_centered = [
    (v[0], v[1] - y_center, v[2] - z_center_avg)
    for v in verts
]

# Build watertight, manifold quad topology face list
faces = []

N_layer = (NX + 1) * (NY + 1)

def get_idx(k, j, i):
    return k * N_layer + j * (NX + 1) + i

# 1. Top surface quads (facing UP)
for j in range(NY):
    for i in range(NX):
        v0 = get_idx(0, j, i)
        v1 = get_idx(0, j + 1, i)
        v2 = get_idx(0, j + 1, i + 1)
        v3 = get_idx(0, j, i + 1)
        faces.append((v0, v1, v2, v3))

# 2. Bottom surface quads (facing DOWN)
for j in range(NY):
    for i in range(NX):
        v0 = get_idx(1, j, i)
        v1 = get_idx(1, j, i + 1)
        v2 = get_idx(1, j + 1, i + 1)
        v3 = get_idx(1, j + 1, i)
        faces.append((v0, v1, v2, v3))

# 3. Handle tail end cap (j = 0)
for i in range(NX):
    v0 = get_idx(1, 0, i)
    v1 = get_idx(1, 0, i + 1)
    v2 = get_idx(0, 0, i + 1)
    v3 = get_idx(0, 0, i)
    faces.append((v0, v1, v2, v3))

# 4. Bowl tip end cap (j = NY)
for i in range(NX):
    v0 = get_idx(0, NY, i + 1)
    v1 = get_idx(0, NY, i)
    v2 = get_idx(1, NY, i)
    v3 = get_idx(1, NY, i + 1)
    faces.append((v0, v1, v2, v3))

# 5. Left side seam wall (i = 0)
for j in range(NY):
    v0 = get_idx(1, j, 0)
    v1 = get_idx(1, j + 1, 0)
    v2 = get_idx(0, j + 1, 0)
    v3 = get_idx(0, j, 0)
    faces.append((v0, v1, v2, v3))

# 6. Right side seam wall (i = NX)
for j in range(NY):
    v0 = get_idx(1, j + 1, NX)
    v1 = get_idx(1, j, NX)
    v2 = get_idx(0, j, NX)
    v3 = get_idx(0, j + 1, NX)
    faces.append((v0, v1, v2, v3))

# Construct Mesh Data directly in Blender
mesh_data = bpy.data.meshes.new("DiningSpoonMesh")
mesh_data.from_pydata(verts_centered, [], faces)
mesh_data.update(calc_edges=True)

spoon_obj = bpy.data.objects.new("DiningSpoon", mesh_data)
bpy.context.collection.objects.link(spoon_obj)
bpy.context.view_layer.objects.active = spoon_obj
spoon_obj.select_set(True)

# Smooth shading across geometry
for poly in mesh_data.polygons:
    poly.use_smooth = True
bpy.ops.object.shade_smooth()

# Subdivision Surface Modifier for silky smooth cutlery profile
subdiv_mod = spoon_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subdiv_mod.levels = 2
subdiv_mod.render_levels = 3

# Material creation: Dark Blue-Gray satin finish
mat = bpy.data.materials.new(name="DarkBlueGray_Satin")
mat.use_nodes = True
nodes = mat.node_tree.nodes

bsdf = nodes.get("Principled BSDF")
if bsdf:
    # Set dark blue-gray color profile
    bsdf.inputs["Base Color"].default_value = (0.035, 0.052, 0.078, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.85
    bsdf.inputs["Roughness"].default_value = 0.25

spoon_obj.data.materials.append(mat)
