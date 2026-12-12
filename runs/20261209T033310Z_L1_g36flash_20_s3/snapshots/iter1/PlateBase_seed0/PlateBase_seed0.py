import bpy
import bmesh
import math

# Clear existing scene completely
bpy.ops.wm.read_factory_settings(use_empty=True)

# --------------------------------------------------------------------
# Geometry Generation: Dinner Plate Profile & Lathe Spin
# --------------------------------------------------------------------

# Define 2D profile coordinates (radius, height) representing the cross-section
profile_coords = [
    (0.000,  0.0030),  # 0: Top center
    (0.040,  0.0028),  # 1: Inner well floor
    (0.080,  0.0025),  # 2: Well outer edge
    (0.095,  0.0040),  # 3: Transition curve to rim
    (0.115,  0.0100),  # 4: Rim inner slope
    (0.135,  0.0160),  # 5: Upper rim outer slope
    (0.140,  0.0165),  # 6: Outer rim lip top curve
    (0.142,  0.0150),  # 7: Outer rim apex tip
    (0.140,  0.0135),  # 8: Outer rim lip bottom curve
    (0.132,  0.0120),  # 9: Underside rim slope
    (0.110,  0.0070),  # 10: Underside transition
    (0.086,  0.0025),  # 11: Underside outer base curve
    (0.082,  0.0005),  # 12: Base ring outer top
    (0.080, -0.0035),  # 13: Base ring outer bottom corner (dark ring start)
    (0.074, -0.0040),  # 14: Base ring flat bottom face (dark ring)
    (0.068, -0.0035),  # 15: Base ring inner bottom corner (dark ring end)
    (0.066,  0.0005),  # 16: Base ring inner top
    (0.062,  0.0020),  # 17: Underside inner base curve
    (0.035,  0.0022),  # 18: Underside center well
    (0.000,  0.0022),  # 19: Bottom center
]

bm = bmesh.new()

# Create initial vertices from 2D profile along X-Z plane (Y = 0)
verts = [bm.verts.new((r, 0.0, z)) for r, z in profile_coords]

# Connect consecutive profile vertices into edges
edges = [bm.edges.new((verts[i], verts[i + 1])) for i in range(len(verts) - 1)]

# Revolve (spin) profile 360 degrees around Z axis to form full 3D plate
bmesh.ops.spin(
    bm,
    geom=verts + edges,
    axis=(0.0, 0.0, 1.0),
    cent=(0.0, 0.0, 0.0),
    angle=2.0 * math.pi,
    steps=96
)

# Merge central vertices at r=0 to ensure solid manifold topology
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)

# Update normals properly
bm.normal_update()
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Assign geometry to mesh object
mesh = bpy.data.meshes.new("DinnerPlateMesh")
bm.to_mesh(mesh)
bm.free()

plate_obj = bpy.data.objects.new("DinnerPlate", mesh)
bpy.context.scene.collection.objects.link(plate_obj)

# Set smooth shading on all faces
for poly in plate_obj.data.polygons:
    poly.use_smooth = True

# Add Subdivision Surface Modifier for pristine smooth edges
subsurf = plate_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# --------------------------------------------------------------------
# Material Assignments
# --------------------------------------------------------------------

# 1. Main Ceramic Material (Pale Mint Blue-Gray)
mat_mint = bpy.data.materials.new(name="Pale_Mint_Ceramic")
mat_mint.use_nodes = True
nodes_mint = mat_mint.node_tree.nodes
bsdf_mint = nodes_mint.get("Principled BSDF")
if bsdf_mint:
    # Mint-tinted pale blue-gray sRGB color
    bsdf_mint.inputs["Base Color"].default_value = (0.48, 0.65, 0.62, 1.0)
    bsdf_mint.inputs["Roughness"].default_value = 0.12

# 2. Dark Base Ring Material (Dark Slate / Charcoal Base Ring)
mat_dark = bpy.data.materials.new(name="Dark_Base_Ring")
mat_dark.use_nodes = True
nodes_dark = mat_dark.node_tree.nodes
bsdf_dark = nodes_dark.get("Principled BSDF")
if bsdf_dark:
    bsdf_dark.inputs["Base Color"].default_value = (0.06, 0.07, 0.08, 1.0)
    bsdf_dark.inputs["Roughness"].default_value = 0.45

# Attach materials to plate object
plate_obj.data.materials.append(mat_mint)  # Material index 0
plate_obj.data.materials.append(mat_dark)  # Material index 1

# Assign dark base material to bottom foot ring faces based on radius and height
for poly in plate_obj.data.polygons:
    c = poly.center
    r = math.sqrt(c.x**2 + c.y**2)
    # The foot ring is located between radius ~0.067 and 0.081, protruding at z < -0.001
    if 0.067 <= r <= 0.081 and c.z < -0.001:
        poly.material_index = 1
    else:
        poly.material_index = 0