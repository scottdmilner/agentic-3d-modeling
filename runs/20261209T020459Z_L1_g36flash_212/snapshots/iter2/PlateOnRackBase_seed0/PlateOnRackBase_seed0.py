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
    """Generates a detailed wooden plate rack with side rails, cross dowels, and vertical pegs."""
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
    dowel_xs = [-0.15, -0.05, 0.05, 0.15]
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
            segments=16,
            radius1=dowel_radius,
            radius2=dowel_radius,
            depth=y_spacing,
            matrix=mat
        )

    # 3. Vertical Supporting Wooden Pegs (Pairs along X axis)
    peg_xs = [-0.135, -0.081, -0.027, 0.027, 0.081, 0.135]
    peg_height = 0.11
    peg_base_r = 0.0065
    peg_top_r = 0.0055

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

    bevel = rack_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0015
    bevel.segments = 2
    bevel.limit_method = 'ANGLE'
    bevel.angle_limit = math.radians(40)

    for p in rack_obj.data.polygons:
        p.use_smooth = True

    return rack_obj


def create_plate(name="Plate", radius=0.138):
    """Generates a detailed ceramic plate mesh using a revolved 2D profile."""
    bm = bmesh.new()
    s = radius / 0.138

    # Profile curve (Radius, Height Z) representing cross-section of ceramic dish
    profile = [
        (0.000 * s, 0.0040 * s),   # center floor inner top
        (0.040 * s, 0.0045 * s),   # floor inner surface
        (0.080 * s, 0.0065 * s),   # floor to rim curve
        (0.115 * s, 0.0160 * s),   # flared rim inner surface
        (0.135 * s, 0.0240 * s),   # top lip inner
        (0.138 * s, 0.0220 * s),   # outer rim tip
        (0.135 * s, 0.0190 * s),   # top lip outer bottom
        (0.112 * s, 0.0110 * s),   # flared rim underside
        (0.082 * s, 0.0040 * s),   # floor underside
        (0.074 * s, 0.0030 * s),   # foot ring outer shoulder
        (0.072 * s, -0.0040 * s),  # foot ring outer bottom edge
        (0.064 * s, -0.0040 * s),  # foot ring inner bottom edge
        (0.062 * s, 0.0025 * s),   # foot ring inner shoulder
        (0.035 * s, 0.0028 * s),   # floor central bottom recess
        (0.000 * s, 0.0030 * s)    # center floor inner bottom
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

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0002)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name + "Mesh")
    bm.to_mesh(mesh)
    bm.free()

    plate_obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(plate_obj)
    plate_obj.data.materials.append(mat_purple)

    subsurf = plate_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    for p in plate_obj.data.polygons:
        p.use_smooth = True

    return plate_obj

# ---------------------------------------------------------
# Scene Construction & Placement
# ---------------------------------------------------------

# 1. Base Wooden Rack (at origin)
rack = create_wooden_rack()

# 2. Main Dark Purple Ceramic Plate
# Positioned upright in slot 3 (between pegs at X=-0.027 and X=0.027),
# tilted back 14 degrees from vertical (76 degrees from horizontal),
# with its bottom resting in the slot and back face resting against the pegs at X=0.027.
plate_main = create_plate("Main_Dark_Purple_Plate", radius=0.138)
plate_main.parent = rack
plate_main.location = (0.036, 0.0, 0.155)
plate_main.rotation_euler = (0, math.radians(-76), 0)

# 3. Secondary Dark Purple Plate (adds depth behind main plate in slot 4)
plate_bg = create_plate("Secondary_Purple_Plate", radius=0.125)
plate_bg.parent = rack
plate_bg.location = (0.090, 0.0, 0.145)
plate_bg.rotation_euler = (0, math.radians(-76), 0)

# 4. Orient complete assembly for direct three-quarter perspective view
rack.rotation_euler = (math.radians(14), math.radians(-16), math.radians(36))
rack.location = (-0.02, 0.0, -0.04)
