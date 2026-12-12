import bpy
import bmesh
import math

# Clear existing objects, meshes, and materials
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

# Define 2D cross-section profile points in (radius_r, height_z) in meters.
# Features:
# 1. Deep inner well floor (Z = 6mm)
# 2. Steep well wall transition rising to a wide elevated rim (Z = 26.5mm)
# 3. Curved outer lip rim border
# 4. Sloping underside wall
# 5. Prominent circular foot ring base protruding down to Z = 0.0m
# 6. Recessed underside center floor (Z = 3.5mm)
profile_pts = [
    # Top center
    (0.0000, 0.0060),
    # Inner well floor
    (0.0250, 0.0060),
    (0.0500, 0.0060),
    (0.0700, 0.0062),
    # Well wall curve & transition to rim
    (0.0800, 0.0075),
    (0.0880, 0.0120),
    (0.0950, 0.0180),
    # Wide angled rim border
    (0.1050, 0.0215),
    (0.1180, 0.0245),
    (0.1300, 0.0265),
    # Outer lip profile
    (0.1350, 0.0260),
    (0.1370, 0.0230),
    (0.1350, 0.0180),
    # Underside outer slope
    (0.1250, 0.0155),
    (0.1050, 0.0120),
    (0.1880 * 0.468, 0.0080),  # (0.0880, 0.0080)
    # Underside foot ring base (protruding downward to Z=0)
    (0.0840, 0.0040),
    (0.0820, 0.0000),  # Foot ring outer bottom
    (0.0760, 0.0000),  # Foot ring inner bottom
    (0.0740, 0.0040),
    (0.0700, 0.0060),  # Inner fillet
    # Underside central floor (elevated above table plane)
    (0.0500, 0.0035),
    (0.0250, 0.0035),
    # Bottom center
    (0.0000, 0.0035),
]

SECTORS = 64
verts = []
faces = []

# Top center vertex (Index 0)
verts.append((0.0, 0.0, profile_pts[0][1]))

# Generate concentric rings for profile points with R > 0
ring_indices = []
vert_count = 1

for r, z in profile_pts[1:-1]:
    current_ring = []
    for k in range(SECTORS):
        angle = 2.0 * math.pi * k / SECTORS
        x = r * math.cos(angle)
        y = r * math.sin(angle)
        verts.append((x, y, z))
        current_ring.append(vert_count)
        vert_count += 1
    ring_indices.append(current_ring)

# Bottom center vertex
bottom_center_idx = vert_count
verts.append((0.0, 0.0, profile_pts[-1][1]))

# 1. Top center cap (triangles fan from center to ring 0)
r0 = ring_indices[0]
for k in range(SECTORS):
    k_next = (k + 1) % SECTORS
    faces.append([0, r0[k], r0[k_next]])

# 2. Quad rings between ring i and ring i+1
for i in range(len(ring_indices) - 1):
    r_curr = ring_indices[i]
    r_next = ring_indices[i + 1]
    for k in range(SECTORS):
        k_next = (k + 1) % SECTORS
        faces.append([r_curr[k], r_next[k], r_next[k_next], r_curr[k_next]])

# 3. Bottom center cap (triangles fan from ring -1 to bottom center)
r_last = ring_indices[-1]
for k in range(SECTORS):
    k_next = (k + 1) % SECTORS
    faces.append([bottom_center_idx, r_last[k_next], r_last[k]])

# Create mesh data
mesh = bpy.data.meshes.new("DinnerPlateMesh")
mesh.from_pydata(verts, [], faces)
mesh.update()

# Recalculate face normals via BMesh to guarantee outward orientation
bm = bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(mesh)
bm.free()

# Create plate object and link to active collection
plate_obj = bpy.data.objects.new("DinnerPlate", mesh)
bpy.context.collection.objects.link(plate_obj)
bpy.context.view_layer.objects.active = plate_obj
plate_obj.select_set(True)

# Set smooth shading for all faces
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Subdivision Surface modifier for smooth ceramic surface geometry
subsurf = plate_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2