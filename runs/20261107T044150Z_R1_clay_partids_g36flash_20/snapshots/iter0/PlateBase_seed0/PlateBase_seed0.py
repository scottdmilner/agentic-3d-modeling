import bpy
import bmesh
import math

# Clear existing scene geometry and objects
bpy.ops.wm.read_factory_settings(use_empty=True)

# Create Mint Glaze Material (pale blue-gray with mint tint)
mat_mint = bpy.data.materials.new(name="MintGlaze")
mat_mint.use_nodes = True
bsdf_mint = mat_mint.node_tree.nodes.get("Principled BSDF")
if bsdf_mint:
    bsdf_mint.inputs['Base Color'].default_value = (0.60, 0.75, 0.72, 1.0)
    bsdf_mint.inputs['Roughness'].default_value = 0.15

# Create Dark Base Ring Material (dark unglazed ceramic foot)
mat_dark = bpy.data.materials.new(name="DarkBaseRing")
mat_dark.use_nodes = True
bsdf_dark = mat_dark.node_tree.nodes.get("Principled BSDF")
if bsdf_dark:
    bsdf_dark.inputs['Base Color'].default_value = (0.14, 0.13, 0.12, 1.0)
    bsdf_dark.inputs['Roughness'].default_value = 0.75

# Create plate mesh and object
mesh = bpy.data.meshes.new("DinnerPlateMesh")
obj = bpy.data.objects.new("DinnerPlate", mesh)
bpy.context.collection.objects.link(obj)

# Assign material slots (0: Mint surface, 1: Dark base ring)
obj.data.materials.append(mat_mint)
obj.data.materials.append(mat_dark)

bm = bmesh.new()

# Cross-section profile coordinates in XZ plane (radius r, height z)
profile_coords = [
    (0.0000, 0.0075),  # Top surface center
    (0.0200, 0.0072),  # Well inner dip
    (0.0500, 0.0070),  # Well middle
    (0.0750, 0.0073),  # Well outer edge
    (0.0900, 0.0088),  # Rim inner curve
    (0.1100, 0.0140),  # Rim mid slope
    (0.1280, 0.0200),  # Outer rim top
    (0.1350, 0.0215),  # Rim lip peak
    (0.1370, 0.0205),  # Outer rim lip edge
    (0.1355, 0.0185),  # Outer rim underside curve
    (0.1250, 0.0155),  # Underside rim slope
    (0.1000, 0.0095),  # Underside inner slope
    (0.0820, 0.0055),  # Foot ring outer shoulder
    (0.0780, 0.0048),  # Foot ring outer top
    (0.0760, 0.0018),  # Foot ring outer wall
    (0.0740, 0.0000),  # Foot ring bottom contact outer
    (0.0700, 0.0000),  # Foot ring bottom contact inner
    (0.0680, 0.0018),  # Foot ring inner wall
    (0.0660, 0.0048),  # Foot ring inner top
    (0.0500, 0.0052),  # Underside central recess
    (0.0250, 0.0056),  # Underside center mid
    (0.0000, 0.0058),  # Underside center
]

# Create profile vertices
profile_verts = [bm.verts.new((r, 0.0, z)) for r, z in profile_coords]

# Create profile edges
profile_edges = [
    bm.edges.new((profile_verts[i], profile_verts[i + 1]))
    for i in range(len(profile_verts) - 1)
]

# Revolve (spin) profile around Z-axis
bmesh.ops.spin(
    bm,
    geom=profile_verts + profile_edges,
    angle=2 * math.pi,
    steps=64,
    axis=(0.0, 0.0, 1.0),
    cent=(0.0, 0.0, 0.0)
)

# Merge central axis vertices to ensure clean topology at r=0
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)

# Set face properties: smooth shading and material assignment
for f in bm.faces:
    f.smooth = True
    center = f.calc_center_median()
    r = math.hypot(center.x, center.y)
    z = center.z
    if 0.066 <= r <= 0.078 and z <= 0.0049:
        f.material_index = 1
    else:
        f.material_index = 0

# Recalculate face and vertex normals
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.normal_update()

bm.to_mesh(mesh)
bm.free()

# Add Subdivision Surface modifier for smooth ceramic surface
subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.render_levels = 2
subsurf.levels = 2