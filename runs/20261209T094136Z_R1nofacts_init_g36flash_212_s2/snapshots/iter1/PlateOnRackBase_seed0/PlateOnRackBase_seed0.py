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

# Secondary lighter accent purple ceramic material for background plate
mat_purple_bg = bpy.data.materials.new(name="DarkPurpleCeramicBg")
mat_purple_bg.use_nodes = True
nodes_pbg = mat_purple_bg.node_tree.nodes
bsdf_pbg = nodes_pbg.get("Principled BSDF")
if bsdf_pbg:
    bsdf_pbg.inputs["Base Color"].default_value = (0.055, 0.006, 0.095, 1.0)
    bsdf_pbg.inputs["Roughness"].default_value = 0.14
    if "Coat Weight" in bsdf_pbg.inputs:
        bsdf_pbg.inputs["Coat Weight"].default_value = 0.90

# Warm Wood Material for the plate rack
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
    """Generates a detailed wooden plate rack with side rails, support slats, cross dowels, and vertical pegs."""
    bm = bmesh.new()

    rail_length = 0.36
    rail_width = 0.022
    rail_height = 0.022
    y_spacing = 0.23  # Distance between front and back side rails

    # 1. Main Side Rails (Front & Back along X-axis)
    for y_sign in [-1, 1]:
        y_pos = y_sign * (y_spacing / 2.0)
        mat = make_transform(
            loc=(0, y_pos, rail_height / 2.0),
            scale=(rail_length, rail_width, rail_height)
        )
        bmesh.ops.create_cube(bm, size=1.0, matrix=mat)

    # 2. Longitudinal Bottom Rest Slats (inside frame for plates to rest on)
    for y_rest in [-0.045, 0.045]:
        mat_rest = make_transform(
            loc=(0, y_rest, rail_height + 0.004),
            scale=(rail_length - 0.03, 0.014, 0.008)
        )
        bmesh.ops.create_cube(bm, size=1.0, matrix=mat_rest)

    # 3. Transverse Connecting Cross Dowels (along Y-axis)
    dowel_xs = [-0.15, 0.0, 0.15]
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

    # 4. Vertical Supporting Wooden Pegs (on Front and Back Rails)
    # Spaced along X to create defined slots for ceramic plates
    peg_xs = [-0.15, -0.09, -0.03, 0.03, 0.09, 0.15]
    peg_height = 0.10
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

    # Soft bevel modifier for realistic wooden edges
    bevel = rack_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0012
    bevel.segments = 2

    for p in rack_obj.data.polygons:
        p.use_smooth = True

    return rack_obj


def create_plate(name="Plate", radius=0.100, material=mat_purple):
    """Generates a detailed ceramic plate mesh using a revolved 2D profile with rim and foot ring."""
    bm = bmesh.new()
    s = radius / 0.100

    # Profile curve (Radius, Height Z) representing cross-section of ceramic dish
    profile = [
        (0.000 * s, 0.0055 * s),
        (0.025 * s, 0.0050 * s),
        (0.050 * s, 0.0045 * s),
        (0.070 * s, 0.0065 * s),
        (0.085 * s, 0.0115 * s),
        (0.096 * s, 0.0180 * s),
        (0.100 * s, 0.0210 * s),  # Outer upper rim edge
        (0.1015 * s, 0.0195 * s), # Outer rim tip
        (0.100 * s, 0.0170 * s),  # Outer lower rim edge
        (0.082 * s, 0.0080 * s),
        (0.062 * s, 0.0035 * s),
        (0.055 * s, 0.0025 * s),
        (0.054 * s, -0.0035 * s), # Foot ring outer bottom
        (0.048 * s, -0.0035 * s), # Foot ring inner bottom
        (0.047 * s, 0.0020 * s),
        (0.025 * s, 0.0028 * s),
        (0.000 * s, 0.0032 * s)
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

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0003)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name + "Mesh")
    bm.to_mesh(mesh)
    bm.free()

    plate_obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(plate_obj)
    plate_obj.data.materials.append(material)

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
# Positioned cleanly in slot 3 (between pegs at x = -0.03 and x = +0.03)
# Tilted back against rear peg without intersecting any pegs
plate_main = create_plate("Main_Dark_Purple_Plate", radius=0.100, material=mat_purple)
plate_main.rotation_euler = (0, math.radians(14.0), 0)
plate_main.location = (0.001, 0.0, 0.108)
plate_main.parent = rack

# 3. Secondary Purple Plate (stacked in slot 4 behind main plate)
plate_bg = create_plate("Secondary_Purple_Plate", radius=0.098, material=mat_purple_bg)
plate_bg.rotation_euler = (0, math.radians(14.0), 0)
plate_bg.location = (0.061, 0.0, 0.108)
plate_bg.parent = rack

# 4. Third Purple Plate (stacked in slot 2 in front of main plate)
plate_front = create_plate("Front_Purple_Plate", radius=0.096, material=mat_purple_bg)
plate_front.rotation_euler = (0, math.radians(14.0), 0)
plate_front.location = (-0.059, 0.0, 0.108)
plate_front.parent = rack

# 5. Overall assembly presentation angle (Three-Quarter Perspective View)
rack.rotation_euler = (math.radians(14), math.radians(-12), math.radians(35))
rack.location = (0.0, 0.0, -0.02)
