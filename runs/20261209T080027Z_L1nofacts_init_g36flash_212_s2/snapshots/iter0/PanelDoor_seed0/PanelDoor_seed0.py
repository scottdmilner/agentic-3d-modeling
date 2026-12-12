import math
import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    """Clear default objects from the scene."""
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)


def create_espresso_wood_material():
    """Create procedural dark espresso wood material."""
    mat = bpy.data.materials.new(name="Espresso_Wood")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    nodes.clear()

    node_out = nodes.new(type="ShaderNodeOutputMaterial")
    node_out.location = (400, 0)

    node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    node_bsdf.location = (100, 0)
    node_bsdf.inputs["Base Color"].default_value = (0.045, 0.022, 0.012, 1.0)
    node_bsdf.inputs["Roughness"].default_value = 0.38

    node_tex_coord = nodes.new(type="ShaderNodeTexCoord")
    node_tex_coord.location = (-800, 0)

    node_mapping = nodes.new(type="ShaderNodeMapping")
    node_mapping.location = (-600, 0)
    node_mapping.inputs["Scale"].default_value = (1.5, 1.5, 12.0)

    node_noise = nodes.new(type="ShaderNodeTexNoise")
    node_noise.location = (-400, 0)
    node_noise.inputs["Scale"].default_value = 35.0
    node_noise.inputs["Detail"].default_value = 4.0
    node_noise.inputs["Roughness"].default_value = 0.65

    node_ramp = nodes.new(type="ShaderNodeValToRGB")
    node_ramp.location = (-180, 100)
    node_ramp.color_ramp.elements[0].position = 0.3
    node_ramp.color_ramp.elements[0].color = (0.030, 0.014, 0.008, 1.0)
    node_ramp.color_ramp.elements[1].position = 0.7
    node_ramp.color_ramp.elements[1].color = (0.065, 0.035, 0.018, 1.0)

    node_bump = nodes.new(type="ShaderNodeBump")
    node_bump.location = (-180, -150)
    node_bump.inputs["Strength"].default_value = 0.06
    node_bump.inputs["Distance"].default_value = 0.01

    links.new(node_tex_coord.outputs["Object"], node_mapping.inputs["Vector"])
    links.new(node_mapping.outputs["Vector"], node_noise.inputs["Vector"])
    links.new(node_noise.outputs["Fac"], node_ramp.inputs["Fac"])
    links.new(node_ramp.outputs["Color"], node_bsdf.inputs["Base Color"])
    links.new(node_noise.outputs["Fac"], node_bump.inputs["Height"])
    links.new(node_bump.outputs["Normal"], node_bsdf.inputs["Normal"])
    links.new(node_bsdf.outputs["BSDF"], node_out.inputs["Surface"])

    return mat


def create_metallic_handle_material():
    """Create warm brushed metallic material for handle and hardware."""
    mat = bpy.data.materials.new(name="Metallic_Brass")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    nodes.clear()

    node_out = nodes.new(type="ShaderNodeOutputMaterial")
    node_out.location = (300, 0)

    node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    node_bsdf.location = (0, 0)
    node_bsdf.inputs["Base Color"].default_value = (0.72, 0.60, 0.42, 1.0)
    node_bsdf.inputs["Metallic"].default_value = 1.0
    node_bsdf.inputs["Roughness"].default_value = 0.22

    links.new(node_bsdf.outputs["BSDF"], node_out.inputs["Surface"])

    return mat


def create_frame_material():
    """Create dark matching wood/trim material for outer frame."""
    mat = bpy.data.materials.new(name="Frame_Espresso_Dark")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    nodes.clear()

    node_out = nodes.new(type="ShaderNodeOutputMaterial")
    node_out.location = (300, 0)

    node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    node_bsdf.location = (0, 0)
    node_bsdf.inputs["Base Color"].default_value = (0.035, 0.018, 0.010, 1.0)
    node_bsdf.inputs["Roughness"].default_value = 0.45

    links.new(node_bsdf.outputs["BSDF"], node_out.inputs["Surface"])

    return mat


def offset_polygon_2d(verts_2d, offset_distance):
    """Offsets a 2D counter-clockwise simple polygon inward by offset_distance."""
    n = len(verts_2d)
    if n < 3 or offset_distance == 0.0:
        return verts_2d

    edges = []
    inward_normals = []

    for i in range(n):
        v1 = Vector(verts_2d[i])
        v2 = Vector(verts_2d[(i + 1) % n])
        e = v2 - v1
        length = e.length
        dir_e = e / length if length > 1e-7 else Vector((1.0, 0.0))
        edges.append((v1, dir_e))
        inward_normals.append(Vector((-dir_e.y, dir_e.x)))

    new_verts = []
    for i in range(n):
        prev_i = (i - 1) % n

        p1 = edges[prev_i][0] + inward_normals[prev_i] * offset_distance
        d1 = edges[prev_i][1]

        p2 = edges[i][0] + inward_normals[i] * offset_distance
        d2 = edges[i][1]

        denom = d1.x * d2.y - d1.y * d2.x
        if abs(denom) < 1e-6:
            new_v = p2
        else:
            dp = p2 - p1
            t1 = (dp.x * d2.y - dp.y * d2.x) / denom
            new_v = p1 + d1 * t1

        new_verts.append((new_v.x, new_v.y))

    return new_verts


def get_panel_boundary_2d(col, row):
    """Generates 2D CCW boundary for each of the 6 panels."""
    if col == 0:
        x_min, x_max = -0.38, -0.06
    else:
        x_min, x_max = 0.06, 0.38

    if row == 0:  # Bottom row
        z_min, z_max = 0.16, 0.68
        return [(x_min, z_min), (x_max, z_min), (x_max, z_max), (x_min, z_max)]
    elif row == 1:  # Middle row
        z_min, z_max = 0.80, 1.32
        return [(x_min, z_min), (x_max, z_min), (x_max, z_max), (x_min, z_max)]
    else:  # Top row (Arched top)
        z_min = 1.44
        arch_r = 0.38
        arch_cz = 1.70
        n_sub = 14

        pts = [(x_min, z_min), (x_max, z_min)]
        for i in range(n_sub + 1):
            t = i / float(n_sub)
            x = x_max + t * (x_min - x_max)
            z = arch_cz + math.sqrt(max(0.0, arch_r**2 - x**2))
            pts.append((x, z))

        return pts


# Profile steps for traditional raised moulding (offset_distance, Y_position)
PROFILE_STEPS = [
    (0.000, 0.0225),  # Flush door surface
    (0.005, 0.0150),  # Bevel step
    (0.011, 0.0060),  # Deepest recess channel
    (0.022, 0.0180),  # Raised field slope
    (0.030, 0.0200),  # Raised central field plateau
]


def create_raised_panel_bmesh(bm, poly_2d, sign_y=1.0, mat_index=0):
    """Creates a 3D raised panel on front (+Y) or back (-Y) face of door."""
    rings = []

    for d_offset, y_val in PROFILE_STEPS:
        curr_poly = offset_polygon_2d(poly_2d, d_offset)
        ring_verts = []
        for x, z in curr_poly:
            v = bm.verts.new((x, y_val * sign_y, z))
            ring_verts.append(v)
        rings.append(ring_verts)

    flip_faces = sign_y < 0

    for r in range(len(rings) - 1):
        r1 = rings[r]
        r2 = rings[r + 1]
        n_v = len(r1)
        for i in range(n_v):
            i_next = (i + 1) % n_v
            v1, v2, v3, v4 = r1[i], r1[i_next], r2[i_next], r2[i]
            f = (
                bm.faces.new((v4, v3, v2, v1))
                if flip_faces
                else bm.faces.new((v1, v2, v3, v4))
            )
            f.material_index = mat_index

    inner_ring = rings[-1]
    f = (
        bm.faces.new(reversed(inner_ring))
        if flip_faces
        else bm.faces.new(inner_ring)
    )
    f.material_index = mat_index


def add_cylinder(
    bm,
    radius,
    height,
    segments=16,
    axis="Z",
    offset=(0, 0, 0),
    mat_index=1,
    smooth=True,
):
    """Helper to generate cylinders in BMesh."""
    circle_pts = []
    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        circle_pts.append((radius * math.cos(angle), radius * math.sin(angle)))

    v_bottom, v_top = [], []
    ox, oy, oz = offset

    for u, v in circle_pts:
        if axis == "Z":
            v_bottom.append(bm.verts.new((ox + u, oy + v, oz - height / 2.0)))
            v_top.append(bm.verts.new((ox + u, oy + v, oz + height / 2.0)))
        elif axis == "X":
            v_bottom.append(bm.verts.new((ox - height / 2.0, oy + u, oz + v)))
            v_top.append(bm.verts.new((ox + height / 2.0, oy + u, oz + v)))
        elif axis == "Y":
            v_bottom.append(bm.verts.new((ox + u, oy - height / 2.0, oz + v)))
            v_top.append(bm.verts.new((ox + u, oy + height / 2.0, oz + v)))

    for i in range(segments):
        i_next = (i + 1) % segments
        f = bm.faces.new((
            v_bottom[i],
            v_bottom[i_next],
            v_top[i_next],
            v_top[i],
        ))
        f.material_index = mat_index
        f.smooth = smooth

    fb = bm.faces.new(reversed(v_bottom))
    fb.material_index = mat_index
    ft = bm.faces.new(v_top)
    ft.material_index = mat_index


def add_box(bm, x_range, y_range, z_range, mat_index=0):
    """Helper to generate aligned box geometry in BMesh."""
    x0, x1 = x_range
    y0, y1 = y_range
    z0, z1 = z_range

    v000 = bm.verts.new((x0, y0, z0))
    v100 = bm.verts.new((x1, y0, z0))
    v110 = bm.verts.new((x1, y1, z0))
    v010 = bm.verts.new((x0, y1, z0))
    v001 = bm.verts.new((x0, y0, z1))
    v101 = bm.verts.new((x1, y0, z1))
    v111 = bm.verts.new((x1, y1, z1))
    v011 = bm.verts.new((x0, y1, z1))

    faces_data = [
        (v000, v010, v110, v100),
        (v001, v101, v111, v011),
        (v000, v100, v101, v001),
        (v010, v011, v111, v110),
        (v000, v001, v011, v010),
        (v100, v110, v111, v101),
    ]

    for f_verts in faces_data:
        f = bm.faces.new(f_verts)
        f.material_index = mat_index


def build_door_model():
    clear_scene()

    # Materials
    mat_wood = create_espresso_wood_material()
    mat_metal = create_metallic_handle_material()
    mat_frame = create_frame_material()

    mesh = bpy.data.meshes.new("Arched_Door_Mesh")
    obj = bpy.data.objects.new("Arched_Six_Panel_Door", mesh)

    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    obj.data.materials.append(mat_wood)  # Index 0
    obj.data.materials.append(mat_metal)  # Index 1
    obj.data.materials.append(mat_frame)  # Index 2

    bm = bmesh.new()

    # -------------------------------------------------------------
    # 1. DOOR SLAB & 6 RAISED PANELS
    # -------------------------------------------------------------
    panels_2d = []
    for r in range(3):
        for c in range(2):
            panels_2d.append((c, r, get_panel_boundary_2d(c, r)))

    for c, r, poly in panels_2d:
        create_raised_panel_bmesh(
            bm, poly, sign_y=1.0, mat_index=0
        )  # Front panel
        create_raised_panel_bmesh(
            bm, poly, sign_y=-1.0, mat_index=0
        )  # Back panel

    # Door Outer Boundary (Arched Slab)
    n_arch = 32
    outer_2d = [(-0.50, 0.00), (0.50, 0.00), (0.50, 1.70)]
    for i in range(1, n_arch):
        t = i / float(n_arch)
        x = 0.50 - t * 1.00
        z = 1.70 + math.sqrt(max(0.0, 0.50**2 - x**2))
        outer_2d.append((x, z))
    outer_2d.append((-0.50, 1.70))

    v_front_outer = [bm.verts.new((x, 0.0225, z)) for x, z in outer_2d]
    v_back_outer = [bm.verts.new((x, -0.0225, z)) for x, z in outer_2d]

    # Side outer rim of the door slab
    n_out = len(outer_2d)
    for i in range(n_out):
        i_next = (i + 1) % n_out
        f = bm.faces.new((
            v_front_outer[i],
            v_front_outer[i_next],
            v_back_outer[i_next],
            v_back_outer[i],
        ))
        f.material_index = 0
        if i >= 2 and i < n_out - 1:
            f.smooth = True  # Smooth top arch side

    # Connect front stiles and rails across panel cutouts
    front_edges = [
        e
        for e in bm.edges
        if abs(e.verts[0].co.y - 0.0225) < 1e-4
        and abs(e.verts[1].co.y - 0.0225) < 1e-4
    ]
    bmesh.ops.triangle_fill(
        bm, edges=front_edges, normal=Vector((0, 1, 0)), use_dissolve=True
    )

    back_edges = [
        e
        for e in bm.edges
        if abs(e.verts[0].co.y - (-0.0225)) < 1e-4
        and abs(e.verts[1].co.y - (-0.0225)) < 1e-4
    ]
    bmesh.ops.triangle_fill(
        bm, edges=back_edges, normal=Vector((0, -1, 0)), use_dissolve=True
    )

    # -------------------------------------------------------------
    # 2. HORIZONTAL METALLIC BAR HANDLE & HARDWARE
    # -------------------------------------------------------------
    # Main horizontal tubular bar across middle rail
    add_cylinder(
        bm,
        radius=0.015,
        height=0.68,
        segments=20,
        axis="X",
        offset=(0.0, 0.082, 1.05),
        mat_index=1,
    )

    # Decorative end caps for handle bar
    add_cylinder(
        bm,
        radius=0.018,
        height=0.015,
        segments=20,
        axis="X",
        offset=(-0.34, 0.082, 1.05),
        mat_index=1,
    )
    add_cylinder(
        bm,
        radius=0.018,
        height=0.015,
        segments=20,
        axis="X",
        offset=(0.34, 0.082, 1.05),
        mat_index=1,
    )

    # Mount standoffs (posts connecting bar to door face)
    add_cylinder(
        bm,
        radius=0.011,
        height=0.057,
        segments=16,
        axis="Y",
        offset=(-0.24, 0.0535, 1.05),
        mat_index=1,
    )
    add_cylinder(
        bm,
        radius=0.011,
        height=0.057,
        segments=16,
        axis="Y",
        offset=(0.24, 0.0535, 1.05),
        mat_index=1,
    )

    # Mounting escutcheon backplates on door surface
    add_box(
        bm,
        (-0.27, -0.21),
        (0.0225, 0.028),
        (1.02, 1.08),
        mat_index=1,
    )
    add_box(
        bm,
        (0.21, 0.27),
        (0.0225, 0.028),
        (1.02, 1.08),
        mat_index=1,
    )

    # Lock cylinder plate on right stile
    add_box(
        bm,
        (0.40, 0.44),
        (0.0225, 0.028),
        (0.96, 1.04),
        mat_index=1,
    )
    add_cylinder(
        bm,
        radius=0.007,
        height=0.01,
        segments=12,
        axis="Y",
        offset=(0.42, 0.030, 1.01),
        mat_index=1,
    )

    # -------------------------------------------------------------
    # 3. OUTER DOOR FRAME, CASING TRIM & SILL
    # -------------------------------------------------------------
    # Threshold / Sill at bottom
    add_box(
        bm,
        (-0.62, 0.62),
        (-0.07, 0.08),
        (-0.04, 0.00),
        mat_index=2,
    )

    # Outer Arched Frame (Jamb & Beveled Architrave Casing)
    n_farch = 32
    # Profile points for casing (X_offset_from_door_edge, Y_coord)
    casing_profile = [
        (0.006, 0.023),   # Clearance edge
        (0.006, 0.065),   # Inner jamb depth
        (0.045, 0.065),   # Outer jamb edge
        (0.045, 0.085),   # Casing front protrusion
        (0.095, 0.070),   # Casing bevel slope
        (0.115, 0.045),   # Outer wall edge
        (0.115, -0.065),  # Back wall depth
        (0.006, -0.065),  # Inner back jamb edge
    ]

    # Create left, right, and top arched frame profile sweep
    # Construct inner & outer boundary curves for frame
    for side in [-1, 1]:  # Left & Right vertical frame posts
        x_base = side * 0.50
        for p in range(len(casing_profile) - 1):
            dx1, y1 = casing_profile[p]
            dx2, y2 = casing_profile[p + 1]

            x1_a = x_base + side * dx1
            x2_a = x_base + side * dx2

            v1 = bm.verts.new((x1_a, y1, 0.00))
            v2 = bm.verts.new((x2_a, y2, 0.00))
            v3 = bm.verts.new((x2_a, y2, 1.70))
            v4 = bm.verts.new((x1_a, y1, 1.70))

            f = (
                bm.faces.new((v1, v2, v3, v4))
                if side > 0
                else bm.faces.new((v4, v3, v2, v1))
            )
            f.material_index = 2

    # Top Arch Casing Sweep
    for i in range(n_farch):
        t1 = i / float(n_farch)
        t2 = (i + 1) / float(n_farch)

        ang1 = math.pi * (1.0 - t1)  # from pi down to 0
        ang2 = math.pi * (1.0 - t2)

        sin1, cos1 = math.sin(ang1), math.cos(ang1)
        sin2, cos2 = math.sin(ang2), math.cos(ang2)

        for p in range(len(casing_profile) - 1):
            dx1, y1 = casing_profile[p]
            dx2, y2 = casing_profile[p + 1]

            r1 = 0.50 + dx1
            r2 = 0.50 + dx2

            v1 = bm.verts.new((r1 * cos1, y1, 1.70 + r1 * sin1))
            v2 = bm.verts.new((r2 * cos1, y2, 1.70 + r2 * sin1))
            v3 = bm.verts.new((r2 * cos2, y2, 1.70 + r2 * sin2))
            v4 = bm.verts.new((r1 * cos2, y1, 1.70 + r1 * sin2))

            f = bm.faces.new((v1, v2, v3, v4))
            f.material_index = 2
            f.smooth = True

    # Finalize Mesh
    bm.to_mesh(mesh)
    bm.free()

    mesh.update()


# Run generator
build_door_model()
