import bpy
import bmesh
import math
from mathutils import Matrix, Vector, Euler

# Clear existing objects
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ---------------------------------------------------------
# Materials
# ---------------------------------------------------------
# Dark Purple Ceramic
mat_purple = bpy.data.materials.new(name="DarkPurpleCeramic")
mat_purple.use_nodes = True
bsdf_p = mat_purple.node_tree.nodes.get("Principled BSDF")
if bsdf_p:
    bsdf_p.inputs["Base Color"].default_value = (0.05, 0.005, 0.10, 1.0) # Deep rich dark purple
    bsdf_p.inputs["Roughness"].default_value = 0.15
    if "Coat Weight" in bsdf_p.inputs:
        bsdf_p.inputs["Coat Weight"].default_value = 0.8

# Warm Natural Wood
mat_wood = bpy.data.materials.new(name="WarmWood")
mat_wood.use_nodes = True
bsdf_w = mat_wood.node_tree.nodes.get("Principled BSDF")
if bsdf_w:
    bsdf_w.inputs["Base Color"].default_value = (0.25, 0.12, 0.04, 1.0) # Warm oak/beech
    bsdf_w.inputs["Roughness"].default_value = 0.35

# ---------------------------------------------------------
# Helper Transform Matrix
# ---------------------------------------------------------
def make_transform(loc=(0, 0, 0), rot_euler=(0, 0, 0), scale=(1, 1, 1)):
    t = Matrix.Translation(loc)
    r = Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
    s = Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
    return t @ r @ s

# ---------------------------------------------------------
# Create Wooden Plate Rack
# ---------------------------------------------------------
def create_wooden_rack():
    bm = bmesh.new()

    rail_len = 0.32
    rail_w = 0.025
    rail_h = 0.022
    spacing_y = 0.16

    # 1. Base Rails (Left & Right along X axis)
    for y_sign in [-1, 1]:
        py = y_sign * (spacing_y / 2.0)
        mat = make_transform(loc=(0, py, rail_h / 2.0), scale=(rail_len, rail_w, rail_h))
        bmesh.ops.create_cube(bm, size=1.0, matrix=mat)

    # 2. Cross Dowels (Connecting rails along Y axis)
    dowel_xs = [-0.11, 0.0, 0.11]
    dowel_r = 0.007
    for dx in dowel_xs:
        mat = make_transform(loc=(dx, 0, rail_h / 2.0), rot_euler=(math.pi / 2.0, 0, 0))
        bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=16,
            radius1=dowel_r, radius2=dowel_r, depth=spacing_y, matrix=mat
        )

    # 3. Vertical Wooden Pegs (Standing up along Z axis)
    peg_xs = [-0.12, -0.07, -0.02, 0.03, 0.08, 0.13]
    peg_h = 0.11
    peg_r = 0.0065

    for px in peg_xs:
        for y_sign in [-1, 1]:
            py = y_sign * (spacing_y / 2.0)
            pz = rail_h + (peg_h / 2.0)
            mat = make_transform(loc=(px, py, pz))
            bmesh.ops.create_cone(
                bm, cap_ends=True, cap_tris=False, segments=16,
                radius1=peg_r, radius2=peg_r * 0.9, depth=peg_h, matrix=mat
            )

    mesh = bpy.data.meshes.new("WoodenRackMesh")
    bm.to_mesh(mesh)
    bm.free()

    rack_obj = bpy.data.objects.new("WoodenRack", mesh)
    bpy.context.collection.objects.link(rack_obj)
    rack_obj.data.materials.append(mat_wood)

    bevel = rack_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0015
    bevel.segments = 2

    for p in rack_obj.data.polygons:
        p.use_smooth = True

    return rack_obj

# ---------------------------------------------------------
# Create Dark Purple Plate
# ---------------------------------------------------------
def create_plate(radius=0.135):
    bm = bmesh.new()
    s = radius / 0.135

    # Cross section profile (r, z) from center to outer rim
    profile = [
        (0.000 * s, 0.005 * s),
        (0.040 * s, 0.005 * s),
        (0.080 * s, 0.007 * s),
        (0.115 * s, 0.016 * s),
        (0.133 * s, 0.025 * s),
        (0.135 * s, 0.024 * s),
        (0.132 * s, 0.020 * s),
        (0.110 * s, 0.010 * s),
        (0.075 * s, 0.003 * s),
        (0.072 * s, -0.003 * s),  # Foot ring outer
        (0.065 * s, -0.003 * s),  # Foot ring inner
        (0.063 * s, 0.002 * s),
        (0.000 * s, 0.003 * s)
    ]

    verts = [bm.verts.new((r, 0, z)) for r, z in profile]
    for i in range(len(verts) - 1):
        bm.edges.new((verts[i], verts[i + 1]))
    bm.edges.new((verts[-1], verts[0]))

    bmesh.ops.spin(
        bm, geom=bm.verts[:] + bm.edges[:],
        angle=2 * math.pi, steps=64, axis=(0, 0, 1), cent=(0, 0, 0)
    )

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0002)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("PlateMesh")
    bm.to_mesh(mesh)
    bm.free()

    plate_obj = bpy.data.objects.new("DarkPurplePlate", mesh)
    bpy.context.collection.objects.link(plate_obj)
    plate_obj.data.materials.append(mat_purple)

    subsurf = plate_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    for p in plate_obj.data.polygons:
        p.use_smooth = True

    return plate_obj

# ---------------------------------------------------------
# Scene Assembly & Placement
# ---------------------------------------------------------
rack = create_wooden_rack()
plate = create_plate(radius=0.135)

# Orient the plate leaning upright in the rack slot
# Tilt backward slightly (~75 degrees from horizontal / 15 degrees from vertical)
plate.rotation_euler = (math.radians(76), math.radians(0), math.radians(0))

# Position plate resting inside the slot between front and rear pegs
# Base rail height is 0.022, peg top is ~0.132. Plate radius ~0.135.
plate.location = (0.005, 0.01, 0.125)

# Slight rotation of rack so three-quarter camera sees depth nicely
rack.rotation_euler = (0, 0, math.radians(-25))

# Combine into single clean hierarchy at origin
plate.parent = rack