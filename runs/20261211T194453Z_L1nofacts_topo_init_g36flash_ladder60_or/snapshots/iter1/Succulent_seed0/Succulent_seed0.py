import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear all existing objects in scene safely
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)


# ------------------------------------------------------------------------------
# 1. Procedural Quad Mesh Builders
# ------------------------------------------------------------------------------

def build_leaf_mesh(name="LeafMesh"):
    """
    Constructs a smooth 3D box-like manifold mesh for a fleshy succulent leaf.
    The leaf extends along the +Y axis with width along X and thickness along Z.
    """
    bm = bmesh.new()
    nu = 6   # Segments across width
    nv = 14  # Segments along length

    top_verts = {}
    bot_verts = {}

    for i in range(nu + 1):
        u = (i / nu) * 2.0 - 1.0  # Normalized cross-section position [-1, 1]
        u_clamped = max(-1.0, min(1.0, u))

        for j in range(nv + 1):
            v = j / nv  # Normalized length position [0, 1]

            # Fleshy leaf width profile (narrow base, wide mid-section, pointed tip)
            w = math.sin(math.pi * (v ** 0.65)) * (1.0 - 0.22 * v) * 0.44 + 0.04 * ((1.0 - v) ** 2) + 0.012

            # Leaf thickness profile
            thick = 0.18 * (1.0 - 0.82 * (v ** 1.3)) + 0.02

            # Base coordinates
            x = u_clamped * w
            y = v * 1.0

            # Upward curve along length
            z_curve = 0.09 * math.sin(math.pi * (v ** 0.85)) - 0.03 * (v ** 2)

            # Surface cross-sections: slight concave spoon effect on top, convex keel below
            cross = math.sqrt(max(0.0, 1.0 - u_clamped ** 2))
            z_top = z_curve + thick * cross * (0.75 + 0.25 * (u_clamped ** 2))
            z_bot = z_curve - thick * cross * 1.1

            top_verts[(i, j)] = bm.verts.new((x, y, z_top))
            bot_verts[(i, j)] = bm.verts.new((x, y, z_bot))

    # Construct faces with outwards-oriented normals
    # 1. Top surface
    for i in range(nu):
        for j in range(nv):
            bm.faces.new([
                top_verts[(i, j)],
                top_verts[(i + 1, j)],
                top_verts[(i + 1, j + 1)],
                top_verts[(i, j + 1)]
            ])

    # 2. Bottom surface
    for i in range(nu):
        for j in range(nv):
            bm.faces.new([
                bot_verts[(i, j)],
                bot_verts[(i, j + 1)],
                bot_verts[(i + 1, j + 1)],
                bot_verts[(i + 1, j)]
            ])

    # 3. Left side wall
    for j in range(nv):
        bm.faces.new([
            top_verts[(0, j)],
            top_verts[(0, j + 1)],
            bot_verts[(0, j + 1)],
            bot_verts[(0, j)]
        ])

    # 4. Right side wall
    for j in range(nv):
        bm.faces.new([
            top_verts[(nu, j)],
            bot_verts[(nu, j)],
            bot_verts[(nu, j + 1)],
            top_verts[(nu, j + 1)]
        ])

    # 5. Base end cap
    for i in range(nu):
        bm.faces.new([
            top_verts[(i, 0)],
            bot_verts[(i, 0)],
            bot_verts[(i + 1, 0)],
            top_verts[(i + 1, 0)]
        ])

    # 6. Tip end cap
    for i in range(nu):
        bm.faces.new([
            top_verts[(i, nv)],
            top_verts[(i + 1, nv)],
            bot_verts[(i + 1, nv)],
            bot_verts[(i, nv)]
        ])

    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def build_filament_mesh(name="FilamentMesh"):
    """
    Constructs a slender, curved central filament/tendril mesh.
    """
    bm = bmesh.new()
    nu = 4
    nv = 8

    top_verts = {}
    bot_verts = {}

    for i in range(nu + 1):
        u = (i / nu) * 2.0 - 1.0
        u_c = max(-1.0, min(1.0, u))
        for j in range(nv + 1):
            v = j / nv

            r = 0.014 * (1.0 - 0.75 * v) + 0.002
            x = u_c * r + 0.012 * (v ** 1.7)
            y = v * 0.16
            z_curve = 0.008 * math.sin(v * math.pi)

            cross = math.sqrt(max(0.0, 1.0 - u_c ** 2))
            z_top = z_curve + r * cross
            z_bot = z_curve - r * cross

            top_verts[(i, j)] = bm.verts.new((x, y, z_top))
            bot_verts[(i, j)] = bm.verts.new((x, y, z_bot))

    for i in range(nu):
        for j in range(nv):
            bm.faces.new([top_verts[(i, j)], top_verts[(i + 1, j)], top_verts[(i + 1, j + 1)], top_verts[(i, j + 1)]])
            bm.faces.new([bot_verts[(i, j)], bot_verts[(i, j + 1)], bot_verts[(i + 1, j + 1)], bot_verts[(i + 1, j)]])

    for j in range(nv):
        bm.faces.new([top_verts[(0, j)], top_verts[(0, j + 1)], bot_verts[(0, j + 1)], bot_verts[(0, j)]])
        bm.faces.new([top_verts[(nu, j)], bot_verts[(nu, j)], bot_verts[(nu, j + 1)], top_verts[(nu, j + 1)]])

    for i in range(nu):
        bm.faces.new([top_verts[(i, 0)], bot_verts[(i, 0)], bot_verts[(i + 1, 0)], top_verts[(i + 1, 0)]])
        bm.faces.new([top_verts[(i, nv)], top_verts[(i + 1, nv)], bot_verts[(i + 1, nv)], bot_verts[(i, nv)]])

    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh


# ------------------------------------------------------------------------------
# 2. Material Creation (Soft Pale Pink with Subsurface Scattering)
# ------------------------------------------------------------------------------

def create_succulent_material():
    mat = bpy.data.materials.new(name="SoftPalePinkSucculent")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_output = nodes.new(type='ShaderNodeOutputMaterial')
    node_output.location = (400, 0)

    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (0, 0)

    base_pink = (0.95, 0.77, 0.82, 1.0)

    def set_input(node, name, val):
        if name in node.inputs:
            node.inputs[name].default_value = val

    set_input(node_bsdf, 'Base Color', base_pink)
    set_input(node_bsdf, 'Roughness', 0.28)
    set_input(node_bsdf, 'Specular IOR Level', 0.5)
    set_input(node_bsdf, 'Specular', 0.5)
    set_input(node_bsdf, 'Subsurface Weight', 0.38)
    set_input(node_bsdf, 'Subsurface', 0.38)
    set_input(node_bsdf, 'Subsurface Radius', (1.0, 0.55, 0.55))

    links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])
    return mat


# ------------------------------------------------------------------------------
# 3. Compact Rosette Assembly
# ------------------------------------------------------------------------------

def generate_succulent():
    leaf_mesh = build_leaf_mesh("BaseLeafMesh")
    filament_mesh = build_filament_mesh("BaseFilamentMesh")
    mat = create_succulent_material()

    collection = bpy.context.collection
    created_objects = []

    GOLDEN_ANGLE = 2.39996323  # ~137.507 degrees
    TOTAL_LEAVES = 92

    random.seed(101)

    for k in range(TOTAL_LEAVES):
        t = k / (TOTAL_LEAVES - 1)  # 0.0 (center innermost) to 1.0 (outermost)

        phi = k * GOLDEN_ANGLE + random.uniform(-0.02, 0.02)

        # Radial displacement forming tight spiral layers
        r = 0.005 + 0.58 * (t ** 0.75)

        # Height profile creating a low dome rosette structure
        z = 0.038 * (1.0 - t ** 0.85) - 0.09 * (t ** 1.4)

        # Tilt angle progression: inner leaves stand near vertical (78 deg), outer leaves spread open (14 deg)
        tilt_deg = 78.0 - 64.0 * (t ** 0.65) + random.uniform(-1.2, 1.2)
        tilt_rad = math.radians(tilt_deg)

        # Progressive scaling from small center leaves to full outer leaves
        scale_y = 0.14 + 0.86 * (t ** 0.54)
        scale_x = scale_y * (1.0 + 0.14 * t)
        scale_z = scale_y * (1.0 - 0.18 * t)

        obj = bpy.data.objects.new(f"Leaf_{k:02d}", leaf_mesh)
        collection.objects.link(obj)

        pos_x = r * math.cos(phi)
        pos_y = r * math.sin(phi)

        rot_z = Matrix.Rotation(phi - math.pi / 2.0, 4, 'Z')
        rot_x = Matrix.Rotation(tilt_rad, 4, 'X')
        rot_twist = Matrix.Rotation(random.uniform(-0.03, 0.03), 4, 'Y')

        obj.matrix_world = Matrix.Translation((pos_x, pos_y, z)) @ rot_z @ rot_x @ rot_twist
        obj.scale = Vector((scale_x, scale_y, scale_z))

        created_objects.append(obj)

    # Central Filaments (Cluster of fine tendrils at the rosette core)
    NUM_FILAMENTS = 24
    for i in range(NUM_FILAMENTS):
        f_t = i / (NUM_FILAMENTS - 1) if NUM_FILAMENTS > 1 else 0
        f_phi = i * GOLDEN_ANGLE * 1.5 + random.uniform(-0.06, 0.06)
        f_r = 0.001 + 0.020 * f_t
        f_z = 0.028 + 0.018 * (1.0 - f_t)

        f_tilt = math.radians(72.0 + 12.0 * f_t + random.uniform(-2.0, 2.0))

        obj = bpy.data.objects.new(f"Filament_{i:02d}", filament_mesh)
        collection.objects.link(obj)

        pos_x = f_r * math.cos(f_phi)
        pos_y = f_r * math.sin(f_phi)

        rot_z = Matrix.Rotation(f_phi - math.pi / 2.0, 4, 'Z')
        rot_x = Matrix.Rotation(f_tilt, 4, 'X')

        obj.matrix_world = Matrix.Translation((pos_x, pos_y, f_z)) @ rot_z @ rot_x
        f_scale = 0.65 + 0.35 * (1.0 - f_t)
        obj.scale = Vector((f_scale, f_scale * 1.1, f_scale))

        created_objects.append(obj)

    # Join into single unified object
    bpy.ops.object.select_all(action='DESELECT')
    for o in created_objects:
        o.select_set(True)

    bpy.context.view_layer.objects.active = created_objects[0]
    bpy.ops.object.join()

    succulent_obj = bpy.context.view_layer.objects.active
    succulent_obj.name = "Succulent_Plant"

    # Apply Subdivision Surface modifier for smooth organic curvature
    subsurf = succulent_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    for poly in succulent_obj.data.polygons:
        poly.use_smooth = True

    if succulent_obj.data.materials:
        succulent_obj.data.materials[0] = mat
    else:
        succulent_obj.data.materials.append(mat)

    # Clean up base template mesh data blocks
    if leaf_mesh.users == 0:
        bpy.data.meshes.remove(leaf_mesh)
    if filament_mesh.users == 0:
        bpy.data.meshes.remove(filament_mesh)

    succulent_obj.location = (0, 0, 0)
    return succulent_obj


# Run scene creation
generate_succulent()
