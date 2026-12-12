import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix


def clear_scene():
    """Clear all existing objects and materials from the scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def create_succulent_material():
    """Create a procedural soft pale pink material with subtle surface detail."""
    mat = bpy.data.materials.new(name="PalePinkSucculentMat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    nodes.clear()

    # Output node
    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_out.location = (300, 0)

    # Principled BSDF
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (0, 0)

    # Soft pale pink color palette
    pale_pink = (0.94, 0.74, 0.78, 1.0)
    subsurface_pink = (0.96, 0.68, 0.73, 1.0)

    node_bsdf.inputs['Base Color'].default_value = pale_pink
    node_bsdf.inputs['Roughness'].default_value = 0.32

    # Set subsurface properties (Blender 5.0 Principled BSDF socket names)
    if 'Subsurface Weight' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface Weight'].default_value = 0.28
    elif 'Subsurface' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface'].default_value = 0.28

    if 'Subsurface Radius' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface Radius'].default_value = (0.95, 0.70, 0.75)

    # Procedural Noise for subtle surface texture (waxy micro-bumps)
    node_noise = nodes.new(type='ShaderNodeTexNoise')
    node_noise.location = (-400, -100)
    node_noise.inputs['Scale'].default_value = 50.0
    node_noise.inputs['Detail'].default_value = 3.0
    node_noise.inputs['Roughness'].default_value = 0.5

    node_bump = nodes.new(type='ShaderNodeBump')
    node_bump.location = (-200, -100)
    node_bump.inputs['Strength'].default_value = 0.02

    links.new(node_noise.outputs['Factor'], node_bump.inputs['Height'])
    links.new(node_bump.outputs['Normal'], node_bsdf.inputs['Normal'])
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

    return mat


def build_leaf_bmesh(length=1.0, max_width=0.42, max_thick=0.20):
    """Build a single fleshy succulent leaf low-poly quad cage."""
    bm = bmesh.new()

    x_segs = 4
    y_segs = 8
    z_segs = 2

    vert_grid = {}
    for iz in range(z_segs + 1):
        for iy in range(y_segs + 1):
            for ix in range(x_segs + 1):
                u_x = (ix / x_segs) - 0.5
                u_y = iy / y_segs
                u_z = (iz / z_segs) - 0.5
                v = bm.verts.new((u_x, u_y, u_z))
                vert_grid[(ix, iy, iz)] = v

    bm.verts.ensure_lookup_table()

    # Construct outer volume quad faces
    # Top faces
    iz = z_segs
    for iy in range(y_segs):
        for ix in range(x_segs):
            bm.faces.new([
                vert_grid[(ix, iy, iz)],
                vert_grid[(ix + 1, iy, iz)],
                vert_grid[(ix + 1, iy + 1, iz)],
                vert_grid[(ix, iy + 1, iz)]
            ])

    # Bottom faces
    iz = 0
    for iy in range(y_segs):
        for ix in range(x_segs):
            bm.faces.new([
                vert_grid[(ix, iy + 1, iz)],
                vert_grid[(ix + 1, iy + 1, iz)],
                vert_grid[(ix + 1, iy, iz)],
                vert_grid[(ix, iy, iz)]
            ])

    # Left faces
    ix = 0
    for iy in range(y_segs):
        for iz in range(z_segs):
            bm.faces.new([
                vert_grid[(ix, iy + 1, iz)],
                vert_grid[(ix, iy + 1, iz + 1)],
                vert_grid[(ix, iy, iz + 1)],
                vert_grid[(ix, iy, iz)]
            ])

    # Right faces
    ix = x_segs
    for iy in range(y_segs):
        for iz in range(z_segs):
            bm.faces.new([
                vert_grid[(ix, iy, iz)],
                vert_grid[(ix, iy, iz + 1)],
                vert_grid[(ix, iy + 1, iz + 1)],
                vert_grid[(ix, iy + 1, iz)]
            ])

    # Base end
    iy = 0
    for ix in range(x_segs):
        for iz in range(z_segs):
            bm.faces.new([
                vert_grid[(ix, iy, iz)],
                vert_grid[(ix + 1, iy, iz)],
                vert_grid[(ix + 1, iy, iz + 1)],
                vert_grid[(ix, iy, iz + 1)]
            ])

    # Tip end
    iy = y_segs
    for ix in range(x_segs):
        for iz in range(z_segs):
            bm.faces.new([
                vert_grid[(ix, iy, iz + 1)],
                vert_grid[(ix + 1, iy, iz + 1)],
                vert_grid[(ix + 1, iy, iz)],
                vert_grid[(ix, iy, iz)]
            ])

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Deform vertices into a fleshy succulent leaf shape
    for (ix, iy, iz), v in vert_grid.items():
        u_x = (ix / x_segs) - 0.5
        u_y = iy / y_segs
        u_z = (iz / z_segs) - 0.5

        # Width envelope (spade shape tapering to tip)
        if u_y < 0.55:
            w_factor = 0.35 + 0.65 * math.sin((u_y / 0.55) * (math.pi / 2))
        else:
            w_factor = math.cos(((u_y - 0.55) / 0.45) * (math.pi / 2))

        if iy == y_segs:
            w_factor = 0.01

        # Thickness envelope
        t_factor = math.sin(math.pi * (u_y ** 0.55)) * 0.9 + 0.1
        if iy == y_segs:
            t_factor = 0.01

        x_pos = u_x * max_width * w_factor * 2.0
        z_pos = u_z * max_thick * t_factor * 2.0

        # Keel on bottom surface, slight spoon on top surface
        if u_z < 0:
            keel = 1.0 + 0.45 * (1.0 - abs(u_x * 2.0))
            z_pos *= keel
        else:
            spoon = 1.0 - 0.20 * (1.0 - (u_x * 2.0) ** 2)
            z_pos *= spoon

        # Arching curvature along length
        z_bend = 0.07 * math.sin(u_y * math.pi) - 0.04 * (u_y ** 2)
        y_pos = u_y * length

        v.co = Vector((x_pos, y_pos, z_pos + z_bend))

    return bm


def create_filament_bmesh(height=0.30, base_radius=0.018, curve_angle=0.2):
    """Create a central filament structure with quad topology."""
    bm = bmesh.new()
    segments_z = 6
    sides = 6

    rings = []
    for i in range(segments_z + 1):
        t = i / segments_z
        z = t * height
        r = base_radius * (1.0 - 0.82 * (t ** 1.1))

        x_off = (t ** 1.4) * math.sin(curve_angle) * 0.07
        y_off = (t ** 1.4) * math.cos(curve_angle) * 0.07

        ring_verts = []
        for s in range(sides):
            angle = (s / sides) * 2.0 * math.pi
            vx = x_off + r * math.cos(angle)
            vy = y_off + r * math.sin(angle)
            vz = z
            ring_verts.append(bm.verts.new((vx, vy, vz)))
        rings.append(ring_verts)

    for i in range(segments_z):
        r1 = rings[i]
        r2 = rings[i + 1]
        for s in range(sides):
            s_next = (s + 1) % sides
            bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])

    # Quad caps for tip and base
    r_top = rings[-1]
    bm.faces.new([r_top[0], r_top[1], r_top[2], r_top[3]])
    bm.faces.new([r_top[3], r_top[4], r_top[5], r_top[0]])

    r_bot = rings[0]
    bm.faces.new([r_bot[3], r_bot[2], r_bot[1], r_bot[0]])
    bm.faces.new([r_bot[0], r_bot[5], r_bot[4], r_bot[3]])

    return bm


def generate_succulent():
    clear_scene()

    mat = create_succulent_material()
    main_bm = bmesh.new()

    # 1. Base Stem Core
    stem_bm = bmesh.new()
    bmesh.ops.create_cone(
        stem_bm,
        cap_ends=True,
        cap_tris=False,
        segments=16,
        radius1=0.22,
        radius2=0.06,
        depth=0.35
    )
    for v in stem_bm.verts:
        v.co.z += -0.12
    main_bm.from_mesh(stem_bm)
    stem_bm.free()

    # 2. Central Filaments
    random.seed(101)
    num_filaments = 12
    for i in range(num_filaments):
        angle = (i / num_filaments) * 2.0 * math.pi + random.uniform(-0.12, 0.12)
        r_dist = random.uniform(0.015, 0.040)
        h = random.uniform(0.20, 0.30)
        curve = random.uniform(0.15, 0.35)

        fil_bm = create_filament_bmesh(height=h, base_radius=0.016, curve_angle=curve)
        tf = Matrix.Translation(Vector((r_dist * math.cos(angle), r_dist * math.sin(angle), 0.03))) @ \
             Matrix.Rotation(angle, 4, 'Z')
        fil_bm.transform(tf)
        main_bm.from_mesh(fil_bm)
        fil_bm.free()

    # 3. Concentric Spiral Rosette Leaves
    num_leaves = 50
    golden_angle = 137.50776 * (math.pi / 180.0)
    base_leaf_bm = build_leaf_bmesh(length=1.0, max_width=0.42, max_thick=0.20)

    for i in range(num_leaves):
        t = i / float(num_leaves - 1)
        theta = i * golden_angle

        leaf_length = 0.28 + 1.15 * (t ** 0.65)
        leaf_width_scale = 0.68 + 0.55 * (t ** 0.5)
        leaf_thick_scale = 1.25 - 0.48 * t

        r_offset = 0.035 + 0.88 * (t ** 0.75)
        z_offset = 0.07 - 0.30 * (t ** 0.9)

        # Tilt angle: inner leaves stand upright (~82 deg), outer leaves spread horizontal (~12 deg)
        tilt_deg = 82.0 - 70.0 * (t ** 0.85)
        tilt_rad = math.radians(tilt_deg)

        jitter_rot = random.uniform(-0.03, 0.03)
        jitter_tilt = math.radians(random.uniform(-1.2, 1.2))

        scale_mat = Matrix.Scale(leaf_width_scale, 4, (1, 0, 0)) @ \
                    Matrix.Scale(leaf_length, 4, (0, 1, 0)) @ \
                    Matrix.Scale(leaf_thick_scale, 4, (0, 0, 1))

        tf_mat = Matrix.Translation(Vector((0, 0, z_offset))) @ \
                 Matrix.Rotation(theta + jitter_rot, 4, 'Z') @ \
                 Matrix.Translation(Vector((0, r_offset, 0))) @ \
                 Matrix.Rotation(tilt_rad + jitter_tilt, 4, 'X') @ \
                 scale_mat

        leaf_copy = base_leaf_bm.copy()
        leaf_copy.transform(tf_mat)
        main_bm.from_mesh(leaf_copy)
        leaf_copy.free()

    base_leaf_bm.free()

    # Build final mesh and object
    mesh = bpy.data.meshes.new("SucculentMesh")
    main_bm.to_mesh(mesh)
    main_bm.free()

    obj = bpy.data.objects.new("SucculentPlant", mesh)
    bpy.context.scene.collection.objects.link(obj)

    # Assign material
    obj.data.materials.append(mat)

    # Enable smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision Surface Modifier for smooth organic curves
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.render_levels = 2
    subsurf.levels = 2

    # Set active object at origin
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    return obj


# Generate the 3D Succulent Plant
generate_succulent()