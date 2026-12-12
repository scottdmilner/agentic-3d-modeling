import bpy
import bmesh
import math
from mathutils import Vector, noise

# ------------------------------------------------------------------------------
# 1. Clear Default Scene
# ------------------------------------------------------------------------------
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for block in [bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.lights, bpy.data.cameras]:
    for item in list(block):
        block.remove(item)

# ------------------------------------------------------------------------------
# 2. Parameters & Multi-Octave Noise
# ------------------------------------------------------------------------------
W = 0.70       # Width (X dimension)
H = 0.50       # Depth (Y dimension)
D = 0.11       # Half thickness (Z dimension ~0.22m)
nx, ny = 75, 55 # High density grid for smooth wrinkles

def multi_noise(vec, octaves=4, roughness=0.5, lacunarity=2.0):
    val = 0.0
    amp = 1.0
    freq = 1.0
    total_amp = 0.0
    for _ in range(octaves):
        val += noise.noise(vec * freq) * amp
        total_amp += amp
        amp *= roughness
        freq *= lacunarity
    return val / total_amp if total_amp > 0 else 0.0

def get_pillow_point(u, v, side):
    """
    u, v in [-1, 1], side = +1 (top surface) or -1 (bottom surface)
    Generates realistic plump cushion form with procedural cloth wrinkles.
    """
    # Smooth cosine falloff for plump pillow profile
    cu = math.cos(u * math.pi * 0.5)
    cv = math.cos(v * math.pi * 0.5)
    bulge = math.pow(max(0.0, cu * cv), 0.65)
    
    # Plump Z height
    z = side * D * bulge
    
    # Slightly pull X/Y inward at center where cushion swells
    x = u * (W * 0.5) * (1.0 - 0.02 * bulge)
    y = v * (H * 0.5) * (1.0 - 0.02 * bulge)
    
    # 1. Diagonal tension wrinkles radiating from corners
    w_corners = 0.0
    corners = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]
    for cx, cy in corners:
        du, dv = u - cx, v - cy
        dist = math.sqrt(du * du + dv * dv)
        if 0.01 < dist < 1.1:
            ang = math.atan2(dv, du)
            wave = math.sin(ang * 5.0 + side * 0.5)
            w_corners += wave * math.exp(-dist * 3.5) * 0.0075

    # 2. Edge puckering along seam gathers
    p_edge = max(abs(u), abs(v))
    w_pucker = 0.0
    if p_edge > 0.45:
        edge_weight = math.pow((p_edge - 0.45) / 0.55, 1.6)
        pucker_wave = math.sin(u * 42.0 + v * 34.0 + side * 1.2)
        w_pucker = pucker_wave * edge_weight * 0.004

    # 3. Organic multi-scale cloth folds and creases
    np = Vector((u * 2.8, v * 2.8, side * 0.7))
    n_large = multi_noise(np, octaves=4, roughness=0.5) * 0.013
    n_medium = multi_noise(np * 2.4 + Vector((1.3, 2.7, 0.4)), octaves=3) * 0.005
    n_fine = multi_noise(np * 5.2, octaves=2) * 0.002

    # 4. Central soft resting depression
    r = math.sqrt(u * u + v * v)
    indent = -0.012 * math.exp(-r * 2.2) if side > 0 else -0.004 * math.exp(-r * 2.2)

    # Fade noise smoothly toward seam edges
    edge_damp = math.pow(max(0.0, cu * cv), 0.22)
    total_z_offset = (w_corners + w_pucker + n_large + n_medium + n_fine + indent) * edge_damp

    z += total_z_offset

    # Subtle lateral mesh warping for organic look
    dx = multi_noise(np + Vector((3.3, 0, 0)), octaves=3) * 0.004 * edge_damp
    dy = multi_noise(np + Vector((0, 4.1, 0)), octaves=3) * 0.004 * edge_damp

    return Vector((x + dx, y + dy, z))

# ------------------------------------------------------------------------------
# 3. Construct Cushion Mesh via BMesh
# ------------------------------------------------------------------------------
pillow_mesh = bpy.data.meshes.new("PillowMesh")
pillow_obj = bpy.data.objects.new("SoftPillow", pillow_mesh)
bpy.context.collection.objects.link(pillow_obj)

bm = bmesh.new()

top_verts = {}
bot_verts = {}

# Generate Top and Bottom Grid Vertices
for i in range(nx + 1):
    u = -1.0 + 2.0 * i / nx
    for j in range(ny + 1):
        v = -1.0 + 2.0 * j / ny

        vt = bm.verts.new(get_pillow_point(u, v, 1.0))
        vb = bm.verts.new(get_pillow_point(u, v, -1.0))

        top_verts[(i, j)] = vt
        bot_verts[(i, j)] = vb

# Create Top Faces
for i in range(nx):
    for j in range(ny):
        f = bm.faces.new((
            top_verts[(i, j)],
            top_verts[(i + 1, j)],
            top_verts[(i + 1, j + 1)],
            top_verts[(i, j + 1)]
        ))
        f.smooth = True

# Create Bottom Faces (reversed winding for correct normals)
for i in range(nx):
    for j in range(ny):
        f = bm.faces.new((
            bot_verts[(i, j)],
            bot_verts[(i, j + 1)],
            bot_verts[(i + 1, j + 1)],
            bot_verts[(i + 1, j)]
        ))
        f.smooth = True

# Perimeter Seam Rim Loop
boundary_pairs = []
for i in range(nx):
    boundary_pairs.append(((i, 0), (i + 1, 0)))
for j in range(ny):
    boundary_pairs.append(((nx, j), (nx, j + 1)))
for i in range(nx - 1, -1, -1):
    boundary_pairs.append(((i + 1, ny), (i, ny)))
for j in range(ny - 1, -1, -1):
    boundary_pairs.append(((0, j + 1), (0, j)))

# Connect Top and Bottom Edges along Seam Rim
seam_points = []
for p1, p2 in boundary_pairs:
    vt1, vt2 = top_verts[p1], top_verts[p2]
    vb1, vb2 = bot_verts[p1], bot_verts[p2]
    f = bm.faces.new((vt1, vb1, vb2, vt2))
    f.smooth = True

    mid_pos = (vt1.co + vb1.co) * 0.5
    seam_points.append(mid_pos)

bm.to_mesh(pillow_mesh)
bm.free()

# ------------------------------------------------------------------------------
# 4. Construct Stitched Piping Welt Geometry
# ------------------------------------------------------------------------------
piping_curve = bpy.data.curves.new('PipingCurve', type='CURVE')
piping_curve.dimensions = '3D'
piping_curve.bevel_depth = 0.0055
piping_curve.bevel_resolution = 4
spline = piping_curve.splines.new('POLY')
spline.points.add(len(seam_points) - 1)

for idx, pt in enumerate(seam_points):
    dir_xy = Vector((pt.x, pt.y, 0.0))
    if dir_xy.length > 0.001:
        dir_xy.normalize()
    else:
        dir_xy = Vector((1.0, 0.0, 0.0))
    
    offset_pt = pt + dir_xy * 0.0025
    spline.points[idx].co = (offset_pt.x, offset_pt.y, offset_pt.z, 1.0)

spline.use_cyclic_u = True

piping_obj = bpy.data.objects.new("PipingWelt", piping_curve)
bpy.context.collection.objects.link(piping_obj)

# Convert piping curve to mesh geometry
bpy.context.view_layer.objects.active = piping_obj
piping_obj.select_set(True)
bpy.ops.object.convert(target='MESH')

# Join piping mesh into main cushion object
bpy.ops.object.select_all(action='DESELECT')
piping_obj.select_set(True)
pillow_obj.select_set(True)
bpy.context.view_layer.objects.active = pillow_obj
bpy.ops.object.join()

# Apply Subdivision Surface modifier for smooth finish
subsurf = pillow_obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Give pillow a slight realistic resting tilt on a flat surface
pillow_obj.rotation_euler = (math.radians(-3.0), math.radians(2.0), math.radians(-12.0))

# ------------------------------------------------------------------------------
# 5. Light Lavender Material Creation
# ------------------------------------------------------------------------------
mat = bpy.data.materials.new(name="LightLavenderFabric")
mat.use_nodes = True
bsdf = mat.node_tree.nodes.get("Principled BSDF")

if bsdf:
    # Light pastel lavender color
    lavender_color = (0.56, 0.48, 0.74, 1.0)
    if "Base Color" in bsdf.inputs:
        bsdf.inputs["Base Color"].default_value = lavender_color
    if "Roughness" in bsdf.inputs:
        bsdf.inputs["Roughness"].default_value = 0.80

pillow_obj.data.materials.append(mat)

# ------------------------------------------------------------------------------
# 6. Camera & Lighting Setup (Elevated 3/4 Perspective)
# ------------------------------------------------------------------------------
# Camera
cam_data = bpy.data.cameras.new("PillowCamera")
cam_data.lens = 75
cam_obj = bpy.data.objects.new("Camera", cam_data)
bpy.context.collection.objects.link(cam_obj)

cam_obj.location = Vector((1.35, -1.35, 0.95))
target = Vector((0.0, 0.0, 0.0))
direction = target - cam_obj.location
cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()

bpy.context.scene.camera = cam_obj

# Key Light (Soft primary light source)
key_light_data = bpy.data.lights.new(name="KeyLight", type='AREA')
key_light_data.energy = 160.0
key_light_data.size = 1.3
key_light_data.color = (1.0, 0.97, 0.94)
key_light = bpy.data.objects.new("KeyLight", key_light_data)
key_light.location = (1.4, -1.0, 1.8)
key_light.rotation_euler = (math.radians(40), math.radians(20), math.radians(-30))
bpy.context.collection.objects.link(key_light)

# Fill Light (Soft cool ambient shadow fill)
fill_light_data = bpy.data.lights.new(name="FillLight", type='AREA')
fill_light_data.energy = 55.0
fill_light_data.size = 1.8
fill_light_data.color = (0.88, 0.90, 1.0)
fill_light = bpy.data.objects.new("FillLight", fill_light_data)
fill_light.location = (-1.5, -0.7, 1.0)
fill_light.rotation_euler = (math.radians(50), math.radians(-25), math.radians(55))
bpy.context.collection.objects.link(fill_light)

# Rim Light (Edge highlights)
rim_light_data = bpy.data.lights.new(name="RimLight", type='AREA')
rim_light_data.energy = 85.0
rim_light_data.size = 0.9
rim_light_data.color = (0.92, 0.88, 1.0)
rim_light = bpy.data.objects.new("RimLight", rim_light_data)
rim_light.location = (-0.3, 1.5, 1.4)
rim_light.rotation_euler = (math.radians(-35), math.radians(12), math.radians(165))
bpy.context.collection.objects.link(rim_light)

# Select pillow object as active
bpy.ops.object.select_all(action='DESELECT')
pillow_obj.select_set(True)
bpy.context.view_layer.objects.active = pillow_obj