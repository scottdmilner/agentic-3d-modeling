import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing scene completely
bpy.ops.wm.read_factory_settings(use_empty=True)

def bezier_sample(p0, p1, p2, p3, steps):
    """Samples points along a 2D cubic Bezier curve."""
    pts = []
    for i in range(steps):
        t = i / float(steps)
        u = 1.0 - t
        tt = t * t
        uu = u * u
        uuu = uu * u
        ttt = tt * t
        
        x = uuu * p0[0] + 3 * uu * t * p1[0] + 3 * u * tt * p2[0] + ttt * p3[0]
        z = uuu * p0[1] + 3 * uu * t * p1[1] + 3 * u * tt * p2[1] + ttt * p3[1]
        pts.append((x, z))
    return pts

# ----------------------------------------------------
# 1. Profile Generation for Deep Serving Bowl
# ----------------------------------------------------
full_profile = []

def add_points(pts, threshold=1e-4):
    for pt in pts:
        if not full_profile:
            full_profile.append(pt)
        else:
            last = full_profile[-1]
            dist = math.hypot(pt[0] - last[0], pt[1] - last[1])
            if dist > threshold:
                full_profile.append(pt)

# Segment 1: Interior bottom center (r=0, z=0.22) extending outwards
seg1 = bezier_sample((0.0, 0.22), (0.4, 0.22), (0.8, 0.25), (1.1, 0.38), 12)

# Segment 2: Deep inner wall rising to upper interior
seg2 = bezier_sample((1.1, 0.38), (1.55, 0.58), (2.05, 1.15), (2.30, 1.62), 24)

# Segment 3: Thick, wide rounded rim
seg3 = bezier_sample((2.30, 1.62), (2.42, 1.72), (2.40, 1.78), (2.26, 1.72), 14)

# Segment 4: Smooth curved exterior wall descending to base
seg4 = bezier_sample((2.26, 1.72), (2.12, 1.18), (1.48, 0.48), (0.98, 0.12), 24)

# Segment 5: Small circular foot ring outer curve
seg5 = bezier_sample((0.98, 0.12), (0.94, 0.04), (0.92, 0.0), (0.88, 0.0), 8)

# Segment 6: Flat contact base ring
seg6 = [(0.88 - i * 0.02, 0.0) for i in range(5)]

# Segment 7: Bottom central recess curving back to center base (r=0, z=0.09)
seg7 = bezier_sample((0.80, 0.0), (0.76, 0.07), (0.45, 0.09), (0.0, 0.09), 12)

# Assemble profile and track boundary between interior and exterior
add_points(seg1)
add_points(seg2)
rim_start_idx = len(full_profile) - 1

add_points(seg3)
rim_end_idx = len(full_profile) - 1
rim_split_idx = (rim_start_idx + rim_end_idx) // 2

add_points(seg4)
add_points(seg5)
add_points(seg6)
add_points(seg7)

# ----------------------------------------------------
# 2. Build BMesh and Lathe / Spin Geometry
# ----------------------------------------------------
bm = bmesh.new()

# Create profile vertices in XZ plane
profile_verts = []
vert_idx_layer = bm.verts.layers.int.new("prof_idx")

for idx, (r, z) in enumerate(full_profile):
    v = bm.verts.new((r, 0.0, z))
    v[vert_idx_layer] = idx
    profile_verts.append(v)

# Connect vertices with profile edges
profile_edges = []
for i in range(len(profile_verts) - 1):
    e = bm.edges.new((profile_verts[i], profile_verts[i+1]))
    profile_edges.append(e)

# Spin 360 degrees around Z axis (96 steps for ultra-smooth surface)
spin_result = bmesh.ops.spin(
    bm,
    geom=profile_verts + profile_edges,
    angle=math.radians(360.0),
    steps=96,
    axis=(0.0, 0.0, 1.0),
    cent=(0.0, 0.0, 0.0)
)

# Merge redundant vertices along central axis (r=0)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)

# Recalculate face normals for consistent orientation
bmesh.ops.recalc_face_normals(bm)

# Set smooth shading on all generated faces
for f in bm.faces:
    f.smooth = True

# Assign Material Slots (0 = Interior Blue-Gray, 1 = Exterior Dark)
for f in bm.faces:
    avg_prof_idx = sum(v[vert_idx_layer] for v in f.verts) / len(f.verts)
    if avg_prof_idx <= rim_split_idx:
        f.material_index = 0
    else:
        f.material_index = 1

# Create Blender Mesh and Object
mesh = bpy.data.meshes.new("ServingBowlMesh")
bm.to_mesh(mesh)
bm.free()

bowl_obj = bpy.data.objects.new("ServingBowl", mesh)
scene = bpy.context.scene
scene.collection.objects.link(bowl_obj)

# Add Subdivision Surface Modifier for high curvature fidelity
subsurf = bowl_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.render_levels = 2
subsurf.levels = 2

# ----------------------------------------------------
# 3. Shader Materials
# ----------------------------------------------------
# Interior Material: Deep Blue-Gray Ceramic Glaze
mat_int = bpy.data.materials.new(name="Mat_Interior_BlueGray")
mat_int.use_nodes = True
nodes_int = mat_int.node_tree.nodes
bsdf_int = nodes_int.get("Principled BSDF")

if bsdf_int:
    def set_val(node, name, val):
        if name in node.inputs:
            node.inputs[name].default_value = val

    set_val(bsdf_int, "Base Color", (0.07, 0.13, 0.18, 1.0))
    set_val(bsdf_int, "Roughness", 0.18)
    set_val(bsdf_int, "Coat Weight", 0.4)
    set_val(bsdf_int, "Coat Roughness", 0.08)

# Exterior Material: Matte Dark Stoneware
mat_ext = bpy.data.materials.new(name="Mat_Exterior_Dark")
mat_ext.use_nodes = True
nodes_ext = mat_ext.node_tree.nodes
bsdf_ext = nodes_ext.get("Principled BSDF")

if bsdf_ext:
    set_val(bsdf_ext, "Base Color", (0.025, 0.025, 0.028, 1.0))
    set_val(bsdf_ext, "Roughness", 0.45)
    set_val(bsdf_ext, "Coat Weight", 0.05)

bowl_obj.data.materials.append(mat_int)
bowl_obj.data.materials.append(mat_ext)

# ----------------------------------------------------
# 4. Camera & Lighting Setup (Elevated 3/4 Perspective)
# ----------------------------------------------------
cam_data = bpy.data.cameras.new("Camera")
cam_data.lens = 55
cam_obj = bpy.data.objects.new("Camera", cam_data)
scene.collection.objects.link(cam_obj)

# Position camera for an elevated three-quarter perspective
cam_obj.location = (3.8, -3.8, 3.0)
target = Vector((0.0, 0.0, 0.75))
direction = target - cam_obj.location
cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
scene.camera = cam_obj

# Key Light
key_light_data = bpy.data.lights.new(name="KeyLight", type='AREA')
key_light_data.energy = 400.0
key_light_data.size = 3.0
key_light = bpy.data.objects.new("KeyLight", key_light_data)
scene.collection.objects.link(key_light)
key_light.location = (3.2, -2.2, 4.2)
key_light.rotation_euler = (target - key_light.location).to_track_quat('-Z', 'Y').to_euler()

# Soft Fill Light
fill_light_data = bpy.data.lights.new(name="FillLight", type='AREA')
fill_light_data.energy = 120.0
fill_light_data.size = 4.0
fill_light = bpy.data.objects.new("FillLight", fill_light_data)
scene.collection.objects.link(fill_light)
fill_light.location = (-3.0, 2.5, 3.5)
fill_light.rotation_euler = (target - fill_light.location).to_track_quat('-Z', 'Y').to_euler()