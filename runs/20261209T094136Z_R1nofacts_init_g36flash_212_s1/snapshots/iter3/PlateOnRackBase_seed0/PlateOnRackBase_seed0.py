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

# Dark Purple Ceramic Material (Glazed porcelain finish)
mat_purple = bpy.data.materials.new(name="DarkPurpleCeramic")
mat_purple.use_nodes = True
nodes_p = mat_purple.node_tree.nodes
bsdf_p = nodes_p.get("Principled BSDF")
if bsdf_p:
    bsdf_p.inputs["Base Color"].default_value = (0.045, 0.004, 0.085, 1.0)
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
    bsdf_w.inputs["Base Color"].default_value = (0.28, 0.13, 0.04, 1.0)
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
    """Generates a detailed wooden plate rack with side rails, dowels, and vertical pegs."""
    bm = bmesh.new()

    rail_length = 0.38
    rail_width = 0.024
    rail_height = 0.022
    y_spacing = 0.15

    # 1. Side Rails (Left & Right along X axis)
    for y_sign in [-1, 1]:
        y_pos = y_sign * (y_spacing / 2.0)
        mat = make_transform(
            loc=(0, y_pos, rail_height / 2.0),
            scale=(rail_length, rail_width, rail_height)
        )
        bmesh.ops.create_cube(bm, size=1.0, matrix=mat)

    # 2. Transverse Connecting Cross Dowels
    dowel_xs = [-0.13, 0.0, 0.13]
    dowel_radius = 0.0065
    for dx in dowel_xs:
        mat = make_transform(
            loc=(dx, 0, rail_height / 2.0),
            rot_euler=(math.pi / 2.0, 0, 0)
        )
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=24,
            radius1=dowel_radius,
            radius2=dowel_radius,
            depth=y_spacing,
            matrix=mat
        )

    # 3. Vertical Supporting Wooden Pegs (Solidly inserted into the base rails)
    peg_xs = [-0.135, -0.081, -0.027, 0.027, 0.081, 0.135]
    peg_height = 0.105
    peg_base_r = 0.0065
    peg_top_r = 0.0055

    # Lower peg center slightly so the base inserts 0.008 units deep into the rail
    pz = (rail_height - 0.008) + (peg_height / 2.0)

    for px in peg_xs:
        for y_sign in [-1, 1]:
            py = y_sign * (y_spacing / 2.0)
            mat = make_transform(loc=(px, py, pz))
            bmesh.ops.create_cone(
                bm,
                cap_ends=True,
                cap_tris=False,
                segments=24,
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

    # Soft bevel for wooden edges using Angle limit to prevent cylinder peg geometry distortion
    bevel = rack_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0012
    bevel.segments = 2
    bevel.limit_method = 'ANGLE'
    bevel.angle_limit = math.radians(40)

    for p in rack_obj.data.polygons:
        p.use_smooth = True

    return rack_obj


def create_plate(name="Plate", radius=0.14):
    """Generates a detailed ceramic plate mesh using a revolved 2D profile."""
    bm = bmesh.new()
    s = radius / 0.135

    # Profile curve (Radius, Height Z) representing cross-section of ceramic dish
    profile = [
        (0.000 * s, 0.0060 * s),
        (0.030 * s, 0.0055 * s),
        (0.060 * s, 0.0050 * s),
        (0.090 * s, 0.0070 * s),
        (0.110 * s, 0.0130 * s),
        (0.130 * s, 0.0230 * s),
        (0.135 * s, 0.0260 * s),  # Outer upper rim edge
        (0.137 * s, 0.0240 * s),  # Outer rim tip
        (0.135 * s, 0.0210 * s),  # Outer lower rim edge
        (0.110 * s, 0.0100 * s),
        (0.085 * s, 0.0040 * s),
        (0.076 * s, 0.0030 * s),
        (0.075 * s, -0.0040 * s), # Foot ring outer bottom
        (0.067 * s, -0.0040 * s), # Foot ring inner bottom
        (0.066 * s, 0.0020 * s),
        (0.035 * s, 0.0030 * s),
        (0.000 * s, 0.0035 * s)
    ]

    # Create profile vertices & edges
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

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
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
# Scene Construction & Placement
# ---------------------------------------------------------

# 1. Base Wooden Rack
rack = create_wooden_rack()

# 2. Main Dark Purple Ceramic Plate
# Positioned upright in Slot C (between pegs at x=-0.027 and x=+0.027),
# leaning naturally backwards (11.5 degrees from vertical) against the rear pegs without geometry intersection.
plate_main = create_plate("Main_Dark_Purple_Plate", radius=0.14)
plate_main.rotation_euler = (0, math.radians(101.5), 0)
plate_main.location = (0.006, 0.0, 0.130)
plate_main.parent = rack

# 3. Secondary Purple Plate
# Positioned in Slot D (between pegs at x=+0.027 and x=+0.081) to complete the rack display.
plate_bg = create_plate("Secondary_Purple_Plate", radius=0.13)
plate_bg.rotation_euler = (0, math.radians(101.5), 0)
plate_bg.location = (0.060, 0.0, 0.126)
plate_bg.parent = rack

# 4. Overall assembly orientation for optimal three-quarter perspective display
rack.rotation_euler = (math.radians(14), math.radians(-10), math.radians(38))
rack.location = (0.0, 0.0, -0.03)
