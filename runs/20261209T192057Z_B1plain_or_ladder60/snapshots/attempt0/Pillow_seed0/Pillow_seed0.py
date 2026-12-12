import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, noise

# ------------------------------------------------------------------------------
# 1. Clear Default Scene
# ------------------------------------------------------------------------------
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# Remove orphan meshes, curves, materials, and lights
for block in [bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.lights, bpy.data.cameras]:
    for item in list(block):
        block.remove(item)

# ------------------------------------------------------------------------------
# 2. Geometry Parameters
# ------------------------------------------------------------------------------
W = 0.72            # Width (X dimension)
H = 0.52            # Length/Height (Y dimension)
D_half = 0.115      # Half thickness (Z total ~0.23m)
nx, ny = 110, 85    # High density grid for smooth sim & micro-folds

# Create Mesh and Object
pillow_mesh = bpy.data.meshes.new("PillowMesh")
pillow_obj = bpy.data.objects.new("SoftPillow", pillow_mesh)
bpy.context.collection.objects.link(pillow_obj)

bm = bmesh.new()

# Corner anchors for tension folds
corners = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]

def calculate_z_displacement(u, v, side):
    """
    Calculates height and realistic procedural cloth wrinkles for top/bottom cushion surfaces.
    u, v in [-1, 1], side = +1 (top) or -1 (bottom)
    """
    # Base plump pillow profile (smooth cosine falloff)
    cu = math.cos(u * math.pi * 0.5)
    cv = math.cos(v * math.pi * 0.5)
    base_plump = cu * cv
    shape = math.pow(max(0.0, base_plump), 0.62)
    z_base = side * D_half * shape

    # Corner stress tension folds (radial pull towards center)
    w_corner = 0.0
    for cx, cy in corners:
        du, dv = u - cx, v - cy
        dist = math.sqrt(du * du + dv * dv)
        if 0.001 < dist < 0.9:
            ang = math.atan2(dv, du)
            fold_wave = math.sin(ang * 5.0 + side * 0.5)
            w_corner += fold_wave * math.exp(-dist * 3.8) * 0.0095

    # Edge seam puckering (cloth gather wrinkles)
    p_edge = max(abs(u), abs(v))
    w_pucker = 0.0
    if p_edge > 0.55:
        edge_weight = math.pow((p_edge - 0.55) / 0.45, 1.8)
        pucker_wave = math.sin(u * 52.0 + v * 48.0 + side * 1.5)
        w_pucker = pucker_wave * edge_weight * 0.0045

    # Multi-scale surface noise for cloth creases
    p_vec = Vector((u * 3.2, v * 3.2, side * 0.7))
    n_large = noise.fractal(p_vec, 0.65, 2.1, 4) * 0.011
    n_fine = noise.fractal(p_vec * 2.8, 0.5, 2.0, 3) * 0.004

    # Natural asymmetrical resting distortion
    asym_sag = math.sin(u * 1.8 + v * 1.3) * 0.0055

    # Attenuate noise near seam line to maintain clean edge construction
    attenuation = math.pow(max(0.0, base_plump), 0.3)
    total_wrinkles = (w_corner + w_pucker + n_large + n_fine + asym_sag) * attenuation

    return z_base + total_wrinkles

# Generate Top and Bottom Vertices
top_verts = {}
bot_verts = {}

for i in range(nx + 1):
    u = -1.0 + 2.0 * i / nx
    x = u * (W * 0.5)
    for j in range(ny + 1):
        v = -1.0 + 2.0 * j / ny
        y = v * (H * 0.5)

        # Top vertex
        zt = calculate_z_displacement(u, v, 1.0)
        vt = bm.verts.new((x, y, zt))
        top_verts[(i, j)] = vt

        # Bottom vertex
        zb = calculate_z_displacement(u, v, -1.0)
        vb = bm.verts.new((x, y, zb))
        bot_verts[(i, j)] = vb

# Construct Top Faces
for i in range(nx):
    for j in range(ny):
        bm.faces.new((
            top_verts[(i, j)],
            top_verts[(i + 1, j)],
            top_verts[(i + 1, j + 1)],
            top_verts[(i, j + 1)]
        ))

# Construct Bottom Faces (reversed winding for correct normals)
for i in range(nx):
    for j in range(ny):
        bm.faces.new((
            bot_verts[(i, j)],
            bot_verts[(i, j + 1)],
            bot_verts[(i + 1, j + 1)],
            bot_verts[(i + 1, j)]
        ))

# Stitch Perimeter Rim Band
boundary_pairs = []
for i in range(nx):
    boundary_pairs.append(((i, 0), (i + 1, 0)))
for j in range(ny):
    boundary_pairs.append(((nx, j), (nx, j + 1)))
for i in range(nx - 1, -1, -1):
    boundary_pairs.append(((i + 1, ny), (i, ny)))
for j in range(ny - 1, -1, -1):
    boundary_pairs.append(((0, j + 1), (0, j)))

for p1, p2 in boundary_pairs:
    v_t1, v_t2 = top_verts[p1], top_verts[p2]
    v_b1, v_b2 = bot_verts[p1], bot_verts[p2]
    bm.faces.new((v_t1, v_b1, v_b2, v_t2))

bm.to_mesh(pillow_mesh)
bm.free()

# Set smooth shading
for poly in pillow_mesh.polygons:
    poly.use_smooth = True

# ------------------------------------------------------------------------------
# 3. Cloth Simulation Pass for Natural Sag and Folding
# ------------------------------------------------------------------------------
cloth_mod = pillow_obj.modifiers.new(name="ClothSim", type='CLOTH')
cs = cloth_mod.settings

cs.quality = 8
cs.mass = 0.28
cs.air_damping = 0.8
cs.tension_stiffness = 12.0
cs.compression_stiffness = 12.0
cs.shear_stiffness = 10.0
cs.bending_stiffness = 0.35  # Low bending stiffness promotes organic folds
cs.use_pressure = True
cs.uniform_pressure_force = 14.0
cs.shrink_factor = -0.012
cs.effector_weights.gravity = 0.12  # Subtle settling weight

# Evaluate physics frames
scene = bpy.context.scene
for f in range(1, 26):
    scene.frame_set(f)

# Apply cloth simulation mesh state
bpy.context.view_layer.objects.active = pillow_obj
pillow_obj.select_set(True)
bpy.ops.object.modifier_apply(modifier="ClothSim")

# ------------------------------------------------------------------------------
# 4. Add Outer Stitched Piping Welt
# ------------------------------------------------------------------------------
piping_curve = bpy.data.curves.new('PipingCurve', type='CURVE')
piping_curve.dimensions = '3D'
piping_curve.bevel_depth = 0.0065
piping_curve.bevel_resolution = 5

spline = piping_curve.splines.new('POLY')
num_piping_pts = 160
spline.points.add(num_piping_pts - 1)

w2, h2 = W * 0.502, H * 0.502
for idx in range(num_piping_pts):
    t = idx / num_piping_pts
    if t < 0.25:
        p = t / 0.25
        px, py = -w2 + p * 2 * w2, -h2
    elif t < 0.50:
        p = (t - 0.25) / 0.25
        px, py = w2, -h2 + p * 2 * h2
    elif t < 0.75:
        p = (t - 0.50) / 0.25
        px, py = w2 - p * 2 * w2, h2
    else:
        p = (t - 0.75) / 0.25
        px, py = -w2, h2 - p * 2 * h2

    # Match edge pucker oscillation on piping
    pz = math.sin(t * math.pi * 2 * 36) * 0.002
    spline.points[idx].co = (px, py, pz, 1.0)

spline.use_cyclic_u = True

piping_obj = bpy.data.objects.new("PipingWelt", piping_curve)
bpy.collection.objects.link(piping_obj)

# Smooth pillow further
subsurf_mod = pillow_obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf_mod.levels = 1
subsurf_mod.render_levels = 2

# Give pillow a slight realistic tilt & resting angle
pillow_obj.rotation_euler = (math.radians(-2.5), math.radians(1.8), math.radians(-4.0))
piping_obj.rotation_euler = pillow_obj.rotation_euler

# Parent piping to main pillow cushion
piping_obj.parent = pillow_obj

# ------------------------------------------------------------------------------
# 5. Light Lavender Soft Fabric Material Creation
# ------------------------------------------------------------------------------
lavender_mat = bpy.data.materials.new(name="LightLavenderFabric")
lavender_mat.use_nodes = True
nodes = lavender_mat.node_tree.nodes

bsdf = nodes.get("Principled BSDF")

# Soft pastel lavender linear color
lavender_color = (0.54, 0.46, 0.72, 1.0)
subsurface_color = (0.64, 0.54, 0.78, 1.0)

def safe_set_node_input(node, posibles_names, val):
    for name in posibles_names:
        if name in node.inputs:
            node.inputs[name].default_value = val
            return True
    return False

safe_set_node_input(bsdf, ["Base Color"], lavender_color)
safe_set_node_input(bsdf, ["Roughness"], 0.84)
safe_set_node_input(bsdf, ["Sheen Weight", "Sheen"], 0.80)
safe_set_node_input(bsdf, ["Sheen Tint"], (0.88, 0.82, 0.98, 1.0))
safe_set_node_input(bsdf, ["Subsurface Weight", "Subsurface"], 0.15)
safe_set_node_input(bsdf, ["Subsurface Color"], subsurface_color)

# Assign material to both cushion and piping welt
pillow_obj.data.materials.append(lavender_mat)
piping_obj.data.materials.append(lavender_mat)

# ------------------------------------------------------------------------------
# 6. Elevated Three-Quarter Perspective Camera & Studio Lighting
# ------------------------------------------------------------------------------
# Camera
cam_data = bpy.data.curves.new('CameraData', type='CURVE') if False else bpy.data.cameras.new("PillowCamera")
cam_data.lens = 85  # Portrait focal length to minimize distortion
cam_obj = bpy.data.objects.new("Camera", cam_data)
bpy.collection.objects.link(cam_obj)

# Elevated 3/4 perspective positioning
cam_obj.location = Vector((1.75, -1.75, 1.35))
cam_target = Vector((0.0, 0.0, 0.02))

# Direction calculation to look at center
direction = cam_target - cam_obj.location
rot_quat = direction.to_track_quat('-Z', 'Y')
cam_obj.rotation_euler = rot_quat.to_euler()

scene.camera = cam_obj

# Key Light (Soft main directional light)
key_light_data = bpy.data.lights.new(name="KeyLight", type='AREA')
key_light_data.energy = 180.0
key_light_data.size = 1.4
key_light_data.color = (1.0, 0.96, 0.92)
key_light = bpy.data.objects.new("KeyLight", key_light_data)
key_light.location = (1.6, -1.2, 2.2)
key_light.rotation_euler = (math.radians(38), math.radians(18), math.radians(-32))
bpy.collection.objects.link(key_light)

# Fill Light (Soft ambient bounce)
fill_light_data = bpy.data.lights.new(name="FillLight", type='AREA')
fill_light_data.energy = 60.0
fill_light_data.size = 2.0
fill_light_data.color = (0.85, 0.88, 1.0)
fill_light = bpy.data.objects.new("FillLight", fill_light_data)
fill_light.location = (-1.8, -0.8, 1.2)
fill_light.rotation_euler = (math.radians(50), math.radians(-30), math.radians(60))
bpy.collection.objects.link(fill_light)

# Rim Light (Edge highlights to define form)
rim_light_data = bpy.data.lights.new(name="RimLight", type='AREA')
rim_light_data.energy = 90.0
rim_light_data.size = 1.0
rim_light_data.color = (0.9, 0.85, 1.0)
rim_light = bpy.data.objects.new("RimLight", rim_light_data)
rim_light.location = (-0.4, 1.8, 1.6)
rim_light.rotation_euler = (math.radians(-40), math.radians(10), math.radians(160))
bpy.collection.objects.link(rim_light)

# Deselect all and focus active pillow object
bpy.ops.object.select_all(action='DESELECT')
pillow_obj.select_set(True)
bpy.context.view_layer.objects.active = pillow_obj
