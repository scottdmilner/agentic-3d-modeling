import bpy
import bmesh
import math
from mathutils import Vector

# Reset scene to empty
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# Spoon overall dimensions (meters)
TOTAL_LENGTH = 0.205     # 20.5 cm
NECK_Y = 0.125           # Transition from handle to bowl
BOWL_MAX_Y = 0.170       # Widest part of the bowl

# Mesh grid resolution
NX = 8                   # Grid segments across width (must be even)
NY = 44                  # Grid segments along length

def get_spoon_profile(y):
    """
    Computes parametric spoon cross-section attributes at a given position y along length.
    Returns: (half_width, z_center, z_rim, thickness)
    """
    if y <= NECK_Y:
        # --- HANDLE REGION ---
        t = y / NECK_Y  # 0.0 at tail to 1.0 at neck
        
        # Width profile: flared rounded tail, slight narrowing, tapers to neck
        w_tail = 0.0055   # 11mm wide at bottom
        w_flare = 0.0068  # 13.6mm wide flare near bottom
        w_neck = 0.00325  # 6.5mm wide at neck
        
        if t < 0.2:
            f = t / 0.2
            half_w = w_tail + (w_flare - w_tail) * math.sin(f * math.pi * 0.5)
        else:
            f = (t - 0.2) / 0.8
            half_w = w_neck + (w_flare - w_neck) * 0.5 * (1.0 + math.cos(f * math.pi))
            
        # Vertical curve (ergonomic side profile)
        # Gently arches up along handle then drops slightly at the neck
        z_center = 0.005 * math.cos(t * math.pi) + 0.0025 * math.sin(t * math.pi * 1.5) - 0.001
        z_rim = z_center
        
        # Thickness along handle (thicker near neck for structural strength)
        thickness = 0.0020 + 0.0009 * math.sin(t * math.pi)
        
    else:
        # --- BOWL REGION ---
        t = (y - NECK_Y) / (TOTAL_LENGTH - NECK_Y)  # 0.0 at neck to 1.0 at tip
        
        w_neck = 0.00325
        w_bowl_max = 0.0210  # 42mm max bowl width
        
        # Oval bowl expansion
        oval_shape = math.sin(t ** 0.65 * math.pi)
        half_w = w_neck * ((1.0 - t) ** 2) + w_bowl_max * oval_shape
        half_w = max(half_w, 0.0035)  # Retain width at tip for smooth quad rounding
        
        # Rim height profile
        z_rim = -0.002 + 0.0055 * math.sin(t * math.pi)
        
        # Bowl depression depth
        max_depth = 0.0105  # 10.5mm deep bowl
        bowl_dip = max_depth * math.sin(t ** 0.75 * math.pi)
        z_center = z_rim - bowl_dip
        
        # Thickness tapers toward the edge/tip
        thickness = 0.0025 * (1.0 - 0.5 * t)

    return half_w, z_center, z_rim, thickness


# Create BMesh for procedural construction
bm = bmesh.new()

# Generate 3D grid vertices (2 layers: 0 = top surface, 1 = bottom surface)
verts_3d = []  # Index structure: [k][j][i]
for k in range(2):  # k=0 top, k=1 bottom
    layer = []
    for j in range(NY + 1):
        y_frac = j / NY
        y = y_frac * TOTAL_LENGTH
        
        half_w, z_center, z_rim, thickness = get_spoon_profile(y)
        
        row = []
        for i in range(NX + 1):
            x_frac = (i / NX) * 2.0 - 1.0  # Normalized x from -1.0 to 1.0
            x = x_frac * half_w
            
            # Cross-sectional curve calculation
            if y <= NECK_Y:
                # Slight convex crown on handle surface
                z_top = z_center + 0.0006 * (1.0 - x_frac ** 2)
            else:
                # Smooth parabolic dish curve for bowl head
                z_top = z_center + (z_rim - z_center) * (abs(x_frac) ** 1.85)
            
            if k == 0:
                z = z_top
            else:
                z = z_top - thickness
                
            v = bm.verts.new((x, y, z))
            row.append(v)
        layer.append(row)
    verts_3d.append(layer)

# Construct Quads with outward-facing normals

# 1. Top surface faces
for j in range(NY):
    for i in range(NX):
        v0 = verts_3d[0][j][i]
        v1 = verts_3d[0][j][i + 1]
        v2 = verts_3d[0][j + 1][i + 1]
        v3 = verts_3d[0][j + 1][i]
        bm.faces.new((v0, v1, v2, v3))

# 2. Bottom surface faces (reversed winding for downward normal)
for j in range(NY):
    for i in range(NX):
        v0 = verts_3d[1][j][i]
        v1 = verts_3d[1][j + 1][i]
        v2 = verts_3d[1][j + 1][i + 1]
        v3 = verts_3d[1][j][i + 1]
        bm.faces.new((v0, v1, v2, v3))

# 3. Handle end cap faces (j = 0)
for i in range(NX):
    v0 = verts_3d[0][0][i]
    v1 = verts_3d[0][0][i + 1]
    v2 = verts_3d[1][0][i + 1]
    v3 = verts_3d[1][0][i]
    bm.faces.new((v0, v1, v2, v3))

# 4. Bowl tip cap faces (j = NY)
for i in range(NX):
    v0 = verts_3d[0][NY][i]
    v1 = verts_3d[1][NY][i]
    v2 = verts_3d[1][NY][i + 1]
    v3 = verts_3d[0][NY][i + 1]
    bm.faces.new((v0, v1, v2, v3))

# 5. Left side edge faces (i = 0)
for j in range(NY):
    v0 = verts_3d[0][j][0]
    v1 = verts_3d[0][j + 1][0]
    v2 = verts_3d[1][j + 1][0]
    v3 = verts_3d[1][j][0]
    bm.faces.new((v0, v1, v2, v3))

# 6. Right side edge faces (i = NX)
for j in range(NY):
    v0 = verts_3d[0][j][NX]
    v1 = verts_3d[1][j][NX]
    v2 = verts_3d[1][j + 1][NX]
    v3 = verts_3d[0][j + 1][NX]
    bm.faces.new((v0, v1, v2, v3))

# Clean up topology normals
bmesh.ops.reorient_faces(bm, faces=bm.faces)

# Center spoon mesh around local origin
center_offset = Vector((0.0, TOTAL_LENGTH * 0.5, 0.0))
for v in bm.verts:
    v.co -= center_offset

# Finalize mesh
mesh_data = bpy.data.meshes.new("SpoonMesh")
bm.to_mesh(mesh_data)
bm.free()

spoon_obj = bpy.data.objects.new("DiningSpoon", mesh_data)
bpy.context.collection.objects.link(spoon_obj)
bpy.context.view_layer.objects.active = spoon_obj
spoon_obj.select_set(True)

# Smooth shading across all faces
for poly in mesh_data.polygons:
    poly.use_smooth = True

# Add Subdivision Surface Modifier for silk-smooth curvature
subdiv_mod = spoon_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subdiv_mod.levels = 2
subdiv_mod.render_levels = 3

# Material creation: Dark Blue-Gray satin finish
mat = bpy.data.materials.new(name="DarkBlueGray_Satin")
mat.use_nodes = True
nodes = mat.node_tree.nodes

# Locate Principled BSDF node
bsdf = nodes.get("Principled BSDF")
if bsdf:
    # Set dark blue-gray color (linear values)
    bsdf.inputs["Base Color"].default_value = (0.040, 0.058, 0.085, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.82
    bsdf.inputs["Roughness"].default_value = 0.28

# Assign material to object
spoon_obj.data.materials.append(mat)
