import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing objects in the scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# -------------------------------------------------------------------------
# 1. Build profile points for lathe (XZ plane)
# -------------------------------------------------------------------------

profile_points = []

# Section 1: Interior cavity profile (from center inside up to inner rim)
num_interior = 32
for i in range(num_interior + 1):
    t = i / num_interior
    # Smooth deep curved bowl interior
    r = 1.25 * (t ** 0.65)
    z = 0.12 + 1.05 * (t ** 1.55)
    profile_points.append((r, z, True)) # True = Interior face

# Section 2: Wide rounded rim arc
num_rim = 14
r_inner_top, z_inner_top = profile_points[-1][0], profile_points[-1][1]
for i in range(1, num_rim + 1):
    u = i / num_rim
    angle = math.pi * u
    # Wide rounded crest extending outward and slightly dropping
    r = r_inner_top + 0.10 * math.sin(angle * 0.85) + 0.01 * u
    z = z_inner_top + 0.04 * math.sin(angle) - 0.09 * (u ** 1.8)
    profile_points.append((r, z, False)) # False = Exterior/Rim face

# Section 3: Curved exterior wall (from outer rim down to base foot)
num_exterior = 32
r_ext_start, z_ext_start = profile_points[-1][0], profile_points[-1][1]
r_foot_top, z_foot_top = 0.52, 0.05
for i in range(1, num_exterior + 1):
    s = i / num_exterior
    # Elegant outward-bellied curve for deep serving bowl shape
    r = r_ext_start * ((1.0 - s) ** 0.55) + r_foot_top * (s ** 1.2)
    z = z_ext_start * (1.0 - s) + z_foot_top * s
    profile_points.append((r, z, False))

# Section 4: Small circular flat base and foot ring
profile_points.append((0.50, 0.00, False))  # Outer resting foot ring
profile_points.append((0.42, 0.00, False))  # Inner flat base rim
profile_points.append((0.40, 0.03, False))  # Recessed bottom step
profile_points.append((0.00, 0.03, False))  # Center bottom base

# -------------------------------------------------------------------------
# 2. Construct 3D Mesh using BMesh Spin
# -------------------------------------------------------------------------

bm = bmesh.new()

# Create profile vertices
bmesh_verts = []
for r, z, _ in profile_points:
    bmesh_verts.append(bm.verts.new(Vector((r, 0.0, z))))

# Create profile edges
profile_edges = []
for i in range(len(bmesh_verts) - 1):
    e = bm.edges.new((bmesh_verts[i], bmesh_verts[i + 1]))
    profile_edges.append((e, profile_points[i][2]))

# Revolve (spin) profile 360 degrees around Z-axis
spin_segments = 96
spin_result = bmesh.ops.spin(
    bm,
    geom=[v for v in bm.verts] + [e[0] for e in profile_edges],
    angle=2.0 * math.pi,
    steps=spin_segments,
    axis=(0.0, 0.0, 1.0),
    cent=(0.0, 0.0, 0.0)
)

# Merge duplicate vertices at the Z-axis center (r = 0)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)

# Calculate normals
bmesh.ops.normal_update(bm)

# Create object and mesh
mesh = bpy.data.meshes.new("ServingBowlMesh")
bm.to_mesh(mesh)
bm.free()

bowl_obj = bpy.data.objects.new("ServingBowl", mesh)
bpy.context.collection.objects.link(bowl_obj)
bpy.context.view_layer.objects.active = bowl_obj
bowl_obj.select_set(True)

# Smooth shading across all faces
for poly in mesh.polygons:
    poly.use_smooth = True

# -------------------------------------------------------------------------
# 3. Materials Assignment (Dark Exterior, Deep Blue-Gray Interior)
# -------------------------------------------------------------------------

# Exterior Material: Dark charcoal/black matte ceramic
mat_exterior = bpy.data.materials.new(name="Dark_Exterior_Ceramic")
mat_exterior.use_nodes = True
nodes_ext = mat_exterior.node_tree.nodes
bsdf_ext = nodes_ext.get("Principled BSDF")
if bsdf_ext:
    bsdf_ext.inputs['Base Color'].default_value = (0.025, 0.025, 0.03, 1.0)
    bsdf_ext.inputs['Roughness'].default_value = 0.55

# Interior Material: Deep blue-gray satin glaze
mat_interior = bpy.data.materials.new(name="Deep_BlueGray_Interior")
mat_interior.use_nodes = True
nodes_int = mat_interior.node_tree.nodes
bsdf_int = nodes_int.get("Principled BSDF")
if bsdf_int:
    bsdf_int.inputs['Base Color'].default_value = (0.04, 0.085, 0.14, 1.0)
    bsdf_int.inputs['Roughness'].default_value = 0.22

bowl_obj.data.materials.append(mat_exterior)  # Material Slot 0
bowl_obj.data.materials.append(mat_interior)  # Material Slot 1

# Assign face materials based on geometric position
for poly in mesh.polygons:
    c = poly.center
    r_center = math.hypot(c.x, c.y)
    z_center = c.z

    # Determine if face lies within the interior bowl cavity
    if z_center >= 0.11:
        # Expected interior radius at height z_center
        z_norm = max(0.0, min(1.0, (z_center - 0.12) / 1.05))
        r_interior_boundary = 1.25 * (z_norm ** (0.65 / 1.55)) + 0.025
        
        if r_center <= r_interior_boundary:
            poly.material_index = 1  # Deep Blue-Gray Interior
        else:
            poly.material_index = 0  # Dark Exterior / Rim
    else:
        poly.material_index = 0      # Dark Exterior / Base

# -------------------------------------------------------------------------
# 4. Modifiers for Smooth Surface Polish
# -------------------------------------------------------------------------

subsurf = bowl_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Final transform reset
bowl_obj.location = (0.0, 0.0, 0.0)
bowl_obj.rotation_euler = (0.0, 0.0, 0.0)
bowl_obj.scale = (1.0, 1.0, 1.0)