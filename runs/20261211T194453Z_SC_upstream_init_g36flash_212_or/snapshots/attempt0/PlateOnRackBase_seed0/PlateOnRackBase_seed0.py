import bpy
import bmesh
import math
from mathutils import Matrix, Vector

# Clear existing scene objects and data
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ---------------------------------------------------------
# Material Definitions
# ---------------------------------------------------------

# Dark Purple Ceramic Material for the plate
mat_purple = bpy.data.materials.new(name="DarkPurpleCeramic")
mat_purple.use_nodes = True
nodes_p = mat_purple.node_tree.nodes
bsdf_p = nodes_p.get("Principled BSDF")
if bsdf_p:
    # Deep rich dark purple (sRGB linear: ~ R:0.04, G:0.003, B:0.07)
    bsdf_p.inputs["Base Color"].default_value = (0.04, 0.003, 0.07, 1.0)
    bsdf_p.inputs["Roughness"].default_value = 0.12  # Smooth glazed porcelain finish
    if "Coat Weight" in bsdf_p.inputs:
        bsdf_p.inputs["Coat Weight"].default_value = 0.8  # Clear glaze coat (Blender 4+)
    elif "Clearcoat" in bsdf_p.inputs:
        bsdf_p.inputs["Clearcoat"].default_value = 0.8

# Natural Warm Wood Material for the rack
mat_wood = bpy.data.materials.new(name="WarmWood")
mat_wood.use_nodes = True
nodes_w = mat_wood.node_tree.nodes
bsdf_w = nodes_w.get("Principled BSDF")
if bsdf_w:
    # Warm oak/walnut timber color
    bsdf_w.inputs["Base Color"].default_value = (0.28, 0.13, 0.04, 1.0)
    bsdf_w.inputs["Roughness"].default_value = 0.42

# ---------------------------------------------------------
# Geometry Construction Helpers
# ---------------------------------------------------------

def create_wooden_rack():
    """Generates a detailed wooden plate rack with side rails, dowels, and pegs."""
    bm = bmesh.new()

    rail_length = 0.38
    rail_width = 0.024
    rail_height = 0.022
    y_spacing = 0.15  # Distance between side rail centers

    # 1. Longitudinal Base Rails (Left & Right)
    for y_sign in [-1, 1]:
        y_pos = y_sign * (y_spacing / 2.0)
        mat = (
            Matrix.Translation((0, y_pos, rail_height / 2.0))
            @ Matrix.Scale(rail_length, 4, (1, 0, 0))
            @ Matrix.Scale(rail_width, 4, (0, 1, 0))
            @ Matrix.Scale(rail_height, 4, (0, 0, 1))
        )
        bmesh.ops.create_cube(bm, size=1.0, matrix=mat)

    # 2. Transverse Connecting Dowels
    dowel_xs = [-0.13, 0.0, 0.13]
    dowel_radius = 0.006
    for dx in dowel_xs:
        rot = Matrix.Rotation(math.pi / 2.0, 4, 'X')
        trans = Matrix.Translation((dx, 0, rail_height / 2.0))
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_triangles=False,
            segments=16,
            radius1=dowel_radius,
            radius2=dowel_radius,
            depth=y_spacing,
            matrix=trans @ rot
        )

    # 3. Vertical Supporting Wooden Pegs
    peg_xs = [-0.135, -0.081, -0.027, 0.027, 0.081, 0.135]
    peg_height = 0.105
    peg_radius = 0.0065

    for px in peg_xs:
        for y_sign in [-1, 1]:
            py = y_sign * (y_spacing / 2.0)
            pz = rail_height + (peg_height / 2.0)
            trans = Matrix.Translation((px, py, pz))
            bmesh.ops.create_cone(
                bm,
                cap_ends=True,
                cap_triangles=False,
                segments=16,
                radius1=peg_radius,
                radius2=peg_radius * 0.8,  # Slight top chamfer/taper
                depth=peg_height,
                matrix=trans
            )

    mesh = bpy.data.meshes.new("WoodenRackMesh")
    bm.to_mesh(mesh)
    bm.free()

    rack_obj = bpy.data.objects.new("WoodenRack", mesh)
    bpy.context.collection.objects.link(rack_obj)
    rack_obj.data.materials.append(mat_wood)

    # Apply bevel modifier for smooth rounded timber edges
    bevel = rack_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0015
    bevel.segments = 2

    for p in rack_obj.data.polygons:
        p.use_smooth = True

    return rack_obj


def create_plate(name="Plate", radius=0.135):
    """Generates a detailed ceramic plate mesh using a revolved 2D profile."""
    bm = bmesh.new()
    s = radius / 0.135  # Scale factor

    # Revolved cross-section profile (Radius, Height Z)
    profile = [
        (0.000 * s, 0.006 * s),
        (0.030 * s, 0.0055 * s),
        (0.060 * s, 0.0050 * s),
        (0.090 * s, 0.0070 * s),
        (0.110 * s, 0.0130 * s),
        (0.130 * s, 0.0230 * s),
        (0.135 * s, 0.0260 * s),  # Inner rim top
        (0.137 * s, 0.0240 * s),  # Outer rim tip
        (0.135 * s, 0.0210 * s),  # Outer rim bottom
        (0.110 * s, 0.0100 * s),
        (0.085 * s, 0.0040 * s),
        (0.076 * s, 0.0030 * s),
        (0.075 * s, -0.0040 * s), # Foot ring outer bottom
        (0.067 * s, -0.0040 * s), # Foot ring inner bottom
        (0.066 * s, 0.0020 * s),
        (0.035 * s, 0.0030 * s),
        (0.000 * s, 0.0035 * s)
    ]

    # Create profile vertices and edges
    verts = [bm.verts.new((r, 0, z)) for r, z in profile]
    for i in range(len(verts) - 1):
        bm.edges.new((verts[i], verts[i + 1]))
    bm.edges.new((verts[-1], verts[0]))

    # Revolve profile 360 degrees around Z axis
    bmesh.ops.spin(
        bm,
        geom=bm.verts[:] + bm.edges[:],
        angle=2 * math.pi,
        steps=64,
        axis=(0, 0, 1),
        cent=(0, 0, 0)
    )

    # Weld vertices at center axis
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)

    mesh = bpy.data.meshes.new(name + "Mesh")
    bm.to_mesh(mesh)
    bm.free()

    plate_obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(plate_obj)
    plate_obj.data.materials.append(mat_purple)

    # Subdivision surface for realistic smooth ceramic curvature
    subsurf = plate_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    for p in plate_obj.data.polygons:
        p.use_smooth = True

    return plate_obj


# ---------------------------------------------------------
# Scene Assembly and Placement
# ---------------------------------------------------------

# 1. Create Rack
rack = create_wooden_rack()

# 2. Create Hero Dark Purple Plate
plate_hero = create_plate("Large_Dark_Purple_Plate", radius=0.14)

# Lean the main plate upright against vertical pegs in slot 3
plate_hero.rotation_euler = (0, math.radians(17.5), 0)
plate_hero.location = (-0.005, 0.0, 0.126)
plate_hero.parent = rack

# 3. Create Secondary Plate behind it for visual depth
plate_secondary = create_plate("Secondary_Purple_Plate", radius=0.125)
plate_secondary.rotation_euler = (0, math.radians(16.0), 0)
plate_secondary.location = (0.048, 0.0, 0.116)
plate_secondary.parent = rack

# 4. Orient the main assembly to present a natural three-quarter perspective view
rack.rotation_euler = (math.radians(12), math.radians(-10), math.radians(38))
rack.location = (0.0, 0.0, -0.04)
