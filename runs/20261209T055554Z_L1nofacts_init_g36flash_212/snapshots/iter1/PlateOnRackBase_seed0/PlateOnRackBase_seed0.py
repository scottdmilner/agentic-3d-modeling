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
    """Generates a wooden plate rack sitting flat on ground Z=0."""
    bm = bmesh.new()

    rail_length = 0.36
    rail_width = 0.022
    rail_height = 0.020
    y_spacing = 0.13

    # 1. Base Side Rails (Left & Right) sitting flat on Z=0
    for y_sign in [-1, 1]:
        y_pos = y_sign * (y_spacing / 2.0)
        mat = make_transform(
            loc=(0, y_pos, rail_height / 2.0),
            scale=(rail_length, rail_width, rail_height)
        )
        bmesh.ops.create_cube(bm, size=1.0, matrix=mat)

    # 2. Transverse Connecting Cross Dowels
    dowel_xs = [-0.14, -0.07, 0.0, 0.07, 0.14]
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

    # 3. Vertical Supporting Wooden Pegs (Mounted into base rails)
    peg_xs = [-0.135, -0.090, -0.045, 0.000, 0.045, 0.090, 0.135]
    peg_height = 0.110
    peg_base_r = 0.006
    peg_top_r = 0.005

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

    # Soft bevel for realistic wooden carpentry
    bevel = rack_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0015
    bevel.segments = 2

    for p in rack_obj.data.polygons:
        p.use_smooth = True

    return rack_obj


def create_plate(name="Plate", radius=0.135):
    """Generates a ceramic plate mesh using a revolved 2D profile."""
    bm = bmesh.new()
    s = radius / 0.135

    # Revolved cross-section profile (Radius, Height Z)
    profile_coords = [
        (0.000 * s, 0.0045 * s),
        (0.050 * s, 0.0038 * s),
        (0.064 * s, 0.0010 * s),
        (0.066 * s, 0.0000 * s),  # Foot ring inner contact
        (0.071 * s, 0.0000 * s),  # Foot ring outer contact
        (0.074 * s, 0.0030 * s),
        (0.095 * s, 0.0085 * s),
        (0.118 * s, 0.0165 * s),
        (0.133 * s, 0.0235 * s),
        (0.135 * s, 0.0230 * s),  # Outer rim tip
        (0.133 * s, 0.0200 * s),  # Outer rim underside
        (0.116 * s, 0.0130 * s),
        (0.093 * s, 0.0055 * s),
        (0.073 * s, 0.0025 * s),
        (0.071 * s, 0.0000 * s),
        (0.050 * s, 0.0020 * s),
        (0.000 * s, 0.0030 * s),
    ]

    verts = [bm.verts.new((r, 0, z)) for r, z in profile_coords]
    for i in range(len(verts) - 1):
        bm.edges.new((verts[i], verts[i + 1]))
    bm.edges.new((verts[-1], verts[0]))

    # Revolve 360 degrees around Z axis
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

    # Smooth subdivision
    subsurf = plate_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    for p in plate_obj.data.polygons:
        p.use_smooth = True

    return plate_obj

# ---------------------------------------------------------
# Scene Construction & Placement
# ---------------------------------------------------------

# 1. Base Wooden Rack (Flat on ground plane Z=0)
rack = create_wooden_rack()

# 2. Main Large Dark Purple Circular Plate
# Leaning upright (~72 degrees from horizontal) inside rack slot, back resting against pegs
plate_main = create_plate("Main_Dark_Purple_Plate", radius=0.135)
plate_main.rotation_euler = (0, math.radians(-72), 0)
plate_main.location = (0.0716, 0.0, 0.1413)

# 3. Secondary Dark Purple Plate in Adjacent Slot (Adds depth to display)
plate_bg = create_plate("Secondary_Purple_Plate", radius=0.130)
plate_bg.rotation_euler = (0, math.radians(-72), 0)
plate_bg.location = (0.1166, 0.0, 0.1413)

# 4. Third Dark Purple Plate in Front Slot
plate_fg = create_plate("Front_Purple_Plate", radius=0.130)
plate_fg.rotation_euler = (0, math.radians(-72), 0)
plate_fg.location = (0.0266, 0.0, 0.1413)