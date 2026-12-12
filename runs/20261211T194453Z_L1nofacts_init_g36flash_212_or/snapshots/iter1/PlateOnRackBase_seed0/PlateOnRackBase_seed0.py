import bpy
import bmesh
import math
from mathutils import Matrix, Vector, Euler

# ---------------------------------------------------------
# Scene Cleanup
# ---------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ---------------------------------------------------------
# Material Definitions
# ---------------------------------------------------------

# Dark Purple Ceramic Material (Glazed porcelain look)
mat_purple = bpy.data.materials.new(name="DarkPurpleCeramic")
mat_purple.use_nodes = True
nodes_p = mat_purple.node_tree.nodes
bsdf_p = nodes_p.get("Principled BSDF")
if bsdf_p:
    bsdf_p.inputs["Base Color"].default_value = (0.045, 0.005, 0.085, 1.0)
    bsdf_p.inputs["Roughness"].default_value = 0.12
    if "Coat Weight" in bsdf_p.inputs:
        bsdf_p.inputs["Coat Weight"].default_value = 0.95
    elif "Clearcoat" in bsdf_p.inputs:
        bsdf_p.inputs["Clearcoat"].default_value = 0.95

# Warm Wood Material for the rack
mat_wood = bpy.data.materials.new(name="WarmWood")
mat_wood.use_nodes = True
nodes_w = mat_wood.node_tree.nodes
bsdf_w = nodes_w.get("Principled BSDF")
if bsdf_w:
    bsdf_w.inputs["Base Color"].default_value = (0.26, 0.12, 0.04, 1.0)
    bsdf_w.inputs["Roughness"].default_value = 0.38

# ---------------------------------------------------------
# Helper Functions
# ---------------------------------------------------------

def make_transform(loc=(0, 0, 0), rot_euler=(0, 0, 0), scale=(1, 1, 1)):
    """Creates a 4x4 transformation matrix from location, rotation (radians), and scale."""
    t = Matrix.Translation(loc)
    r = Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
    s = Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
    return t @ r @ s

def create_wooden_rack():
    """Generates a detailed wooden plate rack with base rails, cross dowels, and vertical pegs."""
    bm = bmesh.new()

    rail_length = 0.36
    rail_width = 0.022
    rail_height = 0.022
    y_spacing = 0.15  # Distance between front and rear rail centers

    # 1. Base Side Rails (Front & Rear along X axis)
    for y_sign in [-1, 1]:
        y_pos = y_sign * (y_spacing / 2.0)
        mat = make_transform(
            loc=(0, y_pos, rail_height / 2.0),
            scale=(rail_length, rail_width, rail_height)
        )
        bmesh.ops.create_cube(bm, size=1.0, matrix=mat)

    # 2. Cross Dowels (Connecting front and rear rails)
    dowel_xs = [-0.13, -0.043, 0.043, 0.13]
    dowel_radius = 0.006
    for dx in dowel_xs:
        mat = make_transform(
            loc=(dx, 0, rail_height / 2.0),
            rot_euler=(math.pi / 2.0, 0, 0)
        )
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=16,
            radius1=dowel_radius,
            radius2=dowel_radius,
            depth=y_spacing,
            matrix=mat
        )

    # 3. Vertical Supporting Wooden Pegs
    # Pegs spaced at 0.06m intervals along X to form distinct holding slots
    peg_xs = [-0.12, -0.06, 0.0, 0.06, 0.12]
    peg_height = 0.095
    peg_base_r = 0.0055
    peg_top_r = 0.0045

    for px in peg_xs:
        for y_sign in [-1, 1]:
            py = y_sign * (y_spacing / 2.0)
            pz = rail_height + (peg_height / 2.0)
            mat = make_transform(loc=(px, py, pz))
            bmesh.ops.create_cone(
                bm,
                cap_ends=True,
                cap_tris=False,
                segments=16,
                radius1=peg_base_r,
                radius2=peg_top_r,
                depth=peg_height,
                matrix=mat
            )

    mesh = bpy.data.meshes.new("WoodenRackMesh")
    bm.to_mesh(mesh)
    bm.free()

    rack_obj = bpy.data.objects.new("WoodenRack", mesh)
    bpy.context.collection.objects.link(rack_obj)
    rack_obj.data.materials.append(mat_wood)

    # Soft bevel for realistic wooden edges
    bevel = rack_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0012
    bevel.segments = 2

    for p in rack_obj.data.polygons:
        p.use_smooth = True

    return rack_obj


def create_plate(name="Plate", radius=0.135):
    """Generates a detailed ceramic plate mesh using a revolved profile."""
    bm = bmesh.new()
    s = radius / 0.135

    # Cross-section profile (Radius R, Height Z) of ceramic dish
    profile = [
        (0.000 * s, 0.004 * s),
        (0.040 * s, 0.003 * s),
        (0.080 * s, 0.005 * s),
        (0.115 * s, 0.012 * s),
        (0.133 * s, 0.020 * s),
        (0.138 * s, 0.021 * s),
        (0.140 * s, 0.019 * s),
        (0.136 * s, 0.016 * s),
        (0.115 * s, 0.008 * s),
        (0.085 * s, 0.003 * s),
        (0.080 * s, 0.002 * s),
        (0.078 * s, -0.003 * s),  # Foot ring outer bottom
        (0.072 * s, -0.003 * s),  # Foot ring inner bottom
        (0.070 * s, 0.002 * s),
        (0.040 * s, 0.002 * s),
        (0.000 * s, 0.0025 * s)
    ]

    # Create profile vertices & edges
    verts = [bm.verts.new((r, 0, z)) for r, z in profile]
    for i in range(len(verts) - 1):
        bm.edges.new((verts[i], verts[i + 1]))
    bm.edges.new((verts[-1], verts[0]))

    # Revolve profile 360 degrees around local Z axis
    bmesh.ops.spin(
        bm,
        geom=bm.verts[:] + bm.edges[:],
        angle=2 * math.pi,
        steps=64,
        axis=(0, 0, 1),
        cent=(0, 0, 0)
    )

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0003)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name + "Mesh")
    bm.to_mesh(mesh)
    bm.free()

    plate_obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(plate_obj)
    plate_obj.data.materials.append(mat_purple)

    # Subsurf modifier for smooth porcelain curvature
    subsurf = plate_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    for p in plate_obj.data.polygons:
        p.use_smooth = True

    return plate_obj

# ---------------------------------------------------------
# Scene Construction & Accurate Placement
# ---------------------------------------------------------

# 1. Wooden Display Rack
rack = create_wooden_rack()

# 2. Primary Large Dark Purple Ceramic Plate
# Positioned inside Slot 3 (between pegs at X=0.0 and X=0.06).
# The plate stands leaning upright inside the slot, resting its lower rim on the base rails.
plate_main = create_plate("Main_Dark_Purple_Plate", radius=0.135)
plate_main.rotation_euler = (0, math.radians(-74.0), 0)
plate_main.location = (0.028, 0.0, 0.118)
plate_main.parent = rack

# 3. Secondary Dark Purple Plate (sitting in adjacent slot behind main plate for depth)
plate_bg = create_plate("Secondary_Purple_Plate", radius=0.128)
plate_bg.rotation_euler = (0, math.radians(-74.0), 0)
plate_bg.location = (-0.032, 0.0, 0.114)
plate_bg.parent = rack

# 4. Presentation orientation (three-quarter perspective angle)
rack.rotation_euler = (math.radians(12), math.radians(-8), math.radians(32))
rack.location = (0.0, 0.0, 0.0)