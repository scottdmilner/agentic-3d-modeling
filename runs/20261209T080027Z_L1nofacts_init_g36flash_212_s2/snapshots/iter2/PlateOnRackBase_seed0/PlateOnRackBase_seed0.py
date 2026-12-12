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
    bsdf_p.inputs["Base Color"].default_value = (0.055, 0.005, 0.11, 1.0)
    bsdf_p.inputs["Roughness"].default_value = 0.10
    if "Coat Weight" in bsdf_p.inputs:
        bsdf_p.inputs["Coat Weight"].default_value = 1.0
    elif "Clearcoat" in bsdf_p.inputs:
        bsdf_p.inputs["Clearcoat"].default_value = 1.0

# Warm Wood Material for the rack
mat_wood = bpy.data.materials.new(name="WarmWood")
mat_wood.use_nodes = True
nodes_w = mat_wood.node_tree.nodes
bsdf_w = nodes_w.get("Principled BSDF")
if bsdf_w:
    bsdf_w.inputs["Base Color"].default_value = (0.28, 0.13, 0.04, 1.0)
    bsdf_w.inputs["Roughness"].default_value = 0.35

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
    """Generates a unified wooden plate rack with parallel rails, cross dowels, and vertical pegs."""
    bm = bmesh.new()

    rail_length = 0.38
    rail_width = 0.024
    rail_height = 0.022
    y_dist = 0.08  # Distance of side rail center from Y=0

    # 1. Parallel Base Side Rails (Left & Right along X)
    for y_sign in [-1, 1]:
        y_pos = y_sign * y_dist
        mat = make_transform(
            loc=(0, y_pos, rail_height / 2.0),
            scale=(rail_length, rail_width, rail_height)
        )
        bmesh.ops.create_cube(bm, size=1.0, matrix=mat)

    # 2. Transverse Connecting Cross Dowels
    cross_xs = [-0.15, 0.0, 0.15]
    cross_r = 0.0065
    for cx in cross_xs:
        mat = make_transform(
            loc=(cx, 0, rail_height / 2.0),
            rot_euler=(math.pi / 2.0, 0, 0)
        )
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=16,
            radius1=cross_r,
            radius2=cross_r,
            depth=y_dist * 2.0 + rail_width,
            matrix=mat
        )

    # 3. Vertical Supporting Wooden Pegs (Pairs along left & right rails)
    peg_xs = [-0.15, -0.10, -0.05, 0.0, 0.05, 0.10, 0.15]
    peg_h = 0.105
    r_base = 0.0055
    r_top = 0.0045

    for px in peg_xs:
        for y_sign in [-1, 1]:
            py = y_sign * y_dist
            pz = rail_height + (peg_h / 2.0)
            mat = make_transform(loc=(px, py, pz))
            bmesh.ops.create_cone(
                bm,
                cap_ends=True,
                cap_tris=False,
                segments=16,
                radius1=r_base,
                radius2=r_top,
                depth=peg_h,
                matrix=mat
            )

    mesh = bpy.data.meshes.new("WoodenRackMesh")
    bm.to_mesh(mesh)
    bm.free()

    rack_obj = bpy.data.objects.new("WoodenRack", mesh)
    bpy.context.collection.objects.link(rack_obj)
    rack_obj.data.materials.append(mat_wood)

    # Soft bevel for realistic woodworking finish
    bevel = rack_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0015
    bevel.segments = 2
    bevel.limit_method = 'ANGLE'

    for p in rack_obj.data.polygons:
        p.use_smooth = True

    return rack_obj


def create_plate(name="Plate", radius=0.138, mat=None):
    """Generates a detailed ceramic plate mesh oriented vertically in the Y-Z plane."""
    bm = bmesh.new()
    s = radius / 0.138

    # Profile curve in (X, Z) plane where X is plate depth axis and Z is radial distance
    profile = [
        (-0.004 * s, 0.000 * s),
        (-0.005 * s, 0.030 * s),
        (-0.008 * s, 0.070 * s),
        (-0.013 * s, 0.105 * s),
        (-0.018 * s, 0.130 * s),  # Upper inner rim edge
        (-0.019 * s, 0.138 * s),  # Outer rim tip
        (-0.016 * s, 0.137 * s),  # Outer lower rim edge
        (-0.008 * s, 0.110 * s),
        (0.001 * s, 0.080 * s),
        (0.006 * s, 0.075 * s),   # Foot ring outer bottom
        (0.006 * s, 0.068 * s),   # Foot ring inner bottom
        (0.000 * s, 0.063 * s),
        (-0.001 * s, 0.035 * s),
        (-0.002 * s, 0.000 * s)
    ]

    # Create profile vertices in X-Z plane
    verts = [bm.verts.new((x, 0, z)) for x, z in profile]
    for i in range(len(verts) - 1):
        bm.edges.new((verts[i], verts[i + 1]))

    # Revolve profile around X axis to produce vertical circular dish
    bmesh.ops.spin(
        bm,
        geom=bm.verts[:] + bm.edges[:],
        angle=2 * math.pi,
        steps=64,
        axis=(1, 0, 0),
        cent=(0, 0, 0)
    )

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0002)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name + "Mesh")
    bm.to_mesh(mesh)
    bm.free()

    plate_obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(plate_obj)
    if mat:
        plate_obj.data.materials.append(mat)

    # Subsurf modifier for smooth ceramic curvature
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

# 2. Primary Large Dark Purple Ceramic Plate
# Positioned upright in slot between pegs at X=-0.05 and X=0.0, leaning back gently against pegs at X=0.0
plate_main = create_plate("Main_Dark_Purple_Plate", radius=0.138, mat=mat_purple)
plate_main.rotation_euler = (0, math.radians(16.0), 0)
plate_main.location = (-0.027, 0.0, 0.148)
plate_main.parent = rack

# 3. Secondary Dark Purple Plate in adjacent rack slot (adds realistic depth)
plate_sec = create_plate("Secondary_Purple_Plate", radius=0.130, mat=mat_purple)
plate_sec.rotation_euler = (0, math.radians(16.0), 0)
plate_sec.location = (0.023, 0.0, 0.144)
plate_sec.parent = rack

# 4. Overall rack rotation for immediate three-quarter perspective presentation
rack.rotation_euler = (math.radians(12.0), math.radians(-8.0), math.radians(35.0))
rack.location = (0.0, 0.0, 0.0)
