import bpy
import bmesh
import math
import random
import numpy as np
from mathutils import Vector, kdtree

# Clean scene and reset cursor
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.cursor.location = (0, 0, 0)

# Create main collection if missing
if "Collection" not in bpy.data.collections:
    coll = bpy.data.collections.new("Collection")
    bpy.context.scene.collection.children.link(coll)

# ---------------------------------------------------------
# 1. PARAMETRIC TUB GEOMETRY GENERATION
# ---------------------------------------------------------
N = 64  # Radial resolution around oval loops

# Profile ring definitions: (z_height, semi_axis_x, semi_axis_y, region_tag)
ring_specs = [
    # Platform Base (Flat oval bottom pedestal)
    (0.000, 0.575, 0.310, "base_bottom"),
    (0.015, 0.580, 0.312, "base_lip"),
    (0.055, 0.550, 0.295, "base_top"),

    # Outer Curved Body (Organic flare upwards)
    (0.120, 0.670, 0.355, "outer"),
    (0.240, 0.770, 0.405, "outer"),
    (0.380, 0.850, 0.440, "outer"),
    (0.520, 0.890, 0.458, "outer"),
    (0.595, 0.900, 0.465, "rim_outer"),

    # Wide Flat Rim (Top surface transition)
    (0.595, 0.770, 0.360, "rim_inner"),

    # Inner Bowl (Smooth hollow cavity)
    (0.520, 0.750, 0.345, "inner"),
    (0.380, 0.690, 0.310, "inner"),
    (0.240, 0.600, 0.260, "inner"),
    (0.140, 0.480, 0.195, "inner"),
    (0.085, 0.380, 0.145, "inner_bottom"),
]

bm = bmesh.new()
all_rings = []

# Generate oval vertex loops
for z, rx, ry, tag in ring_specs:
    ring_verts = []
    for i in range(N):
        angle = 2.0 * math.pi * i / N
        x = rx * math.cos(angle)
        y = ry * math.sin(angle)
        
        # Add subtle organic height lift at head/foot ends (X-axis curvature)
        z_mod = z
        if tag in ["outer", "rim_outer", "rim_inner", "inner"]:
            end_factor = (x / 0.90) ** 2
            height_weight = max(0.0, (z - 0.10) / 0.50)
            z_mod += 0.03 * end_factor * height_weight

        v = bm.verts.new((x, y, z_mod))
        ring_verts.append(v)
    all_rings.append((ring_verts, tag))

# Bridge consecutive rings with quad faces
for r in range(len(all_rings) - 1):
    r1_verts, _ = all_rings[r]
    r2_verts, _ = all_rings[r + 1]
    for i in range(N):
        ni = (i + 1) % N
        v1 = r1_verts[i]
        v2 = r1_verts[ni]
        v3 = r2_verts[ni]
        v4 = r2_verts[i]
        bm.faces.new([v1, v2, v3, v4])

# Bottom face for platform base (Z=0.00)
base_bottom_verts = all_rings[0][0]
v_base_center = bm.verts.new((0, 0, 0.00))
for i in range(N):
    ni = (i + 1) % N
    bm.faces.new([base_bottom_verts[ni], base_bottom_verts[i], v_base_center])

# Inner bottom floor face (Z=0.085)
inner_bottom_verts = all_rings[-1][0]
v_drain_center = bm.verts.new((0, 0, 0.075))  # Slight slope toward drain
for i in range(N):
    ni = (i + 1) % N
    bm.faces.new([inner_bottom_verts[i], inner_bottom_verts[ni], v_drain_center])

bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

# Convert BMesh to mesh object
mesh = bpy.data.meshes.new("Bathtub_Mesh")
bm.to_mesh(mesh)
bm.free()

tub_obj = bpy.data.objects.new("Freestanding_Bathtub", mesh)
bpy.context.scene.collection.objects.link(tub_obj)
bpy.context.view_layer.objects.active = tub_obj
tub_obj.select_set(True)

# Smooth shading
bpy.ops.object.shade_smooth()

# Apply subdivision surface for dense organic base mesh
subsurf = tub_obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2
bpy.ops.object.modifier_apply(modifier="Subsurf")

# ---------------------------------------------------------
# 2. PROCEDURAL HAMMERED EXTERIOR TEXTURE
# ---------------------------------------------------------
# Distribute random seed points across an outer bounding shell for Voronoi dimpling
np.random.seed(101)
num_seeds = 320
seeds = []

for _ in range(num_seeds):
    theta = np.random.uniform(0, 2 * math.pi)
    z_s = np.random.uniform(0.06, 0.58)
    # Approximate outer radius
    rx_s = 0.55 + (0.90 - 0.55) * ((z_s - 0.055) / 0.54) ** 0.65
    ry_s = 0.295 + (0.465 - 0.295) * ((z_s - 0.055) / 0.54) ** 0.65
    sx = rx_s * math.cos(theta)
    sy = ry_s * math.sin(theta)
    seeds.append(Vector((sx, sy, z_s)))

# Build KDTree for quick spatial queries
kd = kdtree.KDTree(len(seeds))
for i, s in enumerate(seeds):
    kd.insert(s, i)
kd.balance()

# Access mesh data to deform exterior vertices
mesh = tub_obj.data
mesh.update()

verts = mesh.vertices
r_dimple = 0.048  # Dimple radius in meters

for v in verts:
    co = v.co
    norm = v.normal
    
    # Identify outer hull vertices (exclude rim top and inner bowl)
    radial_dist_sq = (co.x / 0.89)**2 + (co.y / 0.46)**2
    is_outer_body = (radial_dist_sq > 0.72) and (co.z < 0.59) and (co.z > 0.052) and (norm.z < 0.60)

    if is_outer_body:
        # Query 2 nearest seed centers to create cell boundary dimpling
        nearest = kd.find_n(co, 2)
        d1 = nearest[0][1]
        d2 = nearest[1][1]

        if d1 < r_dimple:
            # Concave spherical indentation curve
            indent = 0.0035 * (1.0 - (d1 / r_dimple)**2)**1.5
            # Soft facet ridge near Voronoi cell edges
            edge_facet = 0.0008 * max(0.0, 1.0 - (d2 - d1) / 0.018)
            
            total_displacement = indent + edge_facet
            # Displace inward along vertex normal
            v.co -= norm * total_displacement

mesh.update()

# ---------------------------------------------------------
# 3. DRAIN & OVERFLOW FITTINGS (COHERENT ASSEMBLY)
# ---------------------------------------------------------
# Drain fitting at inner bowl floor
bpy.ops.mesh.primitive_cylinder_add(
    radius=0.038, depth=0.006, location=(0, 0, 0.076)
)
drain = bpy.context.active_object
drain.name = "Bathtub_Drain"
bpy.ops.object.shade_smooth()

# Drain stopper center plug
bpy.ops.mesh.primitive_cylinder_add(
    radius=0.024, depth=0.004, location=(0, 0, 0.080)
)
drain_plug = bpy.context.active_object
drain_plug.name = "Bathtub_Drain_Plug"
bpy.ops.object.shade_smooth()

# Overflow plate on upper inner wall end
bpy.ops.mesh.primitive_cylinder_add(
    radius=0.022, depth=0.004, location=(-0.71, 0, 0.49)
)
overflow = bpy.context.active_object
overflow.name = "Bathtub_Overflow"
overflow.rotation_euler = (0, math.radians(76), 0)
bpy.ops.object.shade_smooth()

# Join all elements into one single final object
tub_obj.select_set(True)
drain.select_set(True)
drain_plug.select_set(True)
overflow.select_set(True)
bpy.context.view_layer.objects.active = tub_obj
bpy.ops.object.join()

# Ensure object is grounded at Z=0
min_z = min(v.co.z for v in tub_obj.data.vertices)
tub_obj.location.z -= min_z
bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

# Final smooth update
tub_obj.data.update()
tub_obj.select_set(True)
bpy.context.view_layer.objects.active = tub_obj
