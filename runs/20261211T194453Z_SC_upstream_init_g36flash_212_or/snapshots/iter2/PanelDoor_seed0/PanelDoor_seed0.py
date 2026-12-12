import math
import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    """Clear default objects from the scene."""
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)


def create_espresso_wood_material():
    """Create rich dark espresso wood procedural material."""
    mat = bpy.data.materials.new(name="Espresso_Wood")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new(type="ShaderNodeOutputMaterial")
    node_out.location = (400, 0)

    node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    node_bsdf.location = (100, 0)
    node_bsdf.inputs["Roughness"].default_value = 0.32

    node_tex_coord = nodes.new(type="ShaderNodeTexCoord")
    node_tex_coord.location = (-800, 0)

    node_mapping = nodes.new(type="ShaderNodeMapping")
    node_mapping.location = (-600, 0)
    node_mapping.inputs["Scale"].default_value = (1.5, 1.5, 18.0)

    node_noise = nodes.new(type="ShaderNodeTexNoise")
    node_noise.location = (-400, 0)
    node_noise.inputs["Scale"].default_value = 25.0
    node_noise.inputs["Detail"].default_value = 4.0
    node_noise.inputs["Roughness"].default_value = 0.6

    node_ramp = nodes.new(type="ShaderNodeValToRGB")
    node_ramp.location = (-180, 100)
    node_ramp.color_ramp.elements[0].position = 0.2
    node_ramp.color_ramp.elements[0].color = (0.015, 0.007, 0.003, 1.0)
    node_ramp.color_ramp.elements[1].position = 0.8
    node_ramp.color_ramp.elements[1].color = (0.038, 0.020, 0.010, 1.0)

    node_bump = nodes.new(type="ShaderNodeBump")
    node_bump.location = (-180, -150)
    node_bump.inputs["Strength"].default_value = 0.04
    node_bump.inputs["Distance"].default_value = 0.005

    links.new(node_tex_coord.outputs["Object"], node_mapping.inputs["Vector"])
    links.new(node_mapping.outputs["Vector"], node_noise.inputs["Vector"])
    links.new(node_noise.outputs["Fac"], node_ramp.inputs["Fac"])
    links.new(node_ramp.outputs["Color"], node_bsdf.inputs["Base Color"])
    links.new(node_noise.outputs["Fac"], node_bump.inputs["Height"])
    links.new(node_bump.outputs["Normal"], node_bsdf.inputs["Normal"])
    links.new(node_bsdf.outputs["BSDF"], node_out.inputs["Surface"])

    return mat


def create_metallic_handle_material():
    """Create warm metallic brass/bronze material for handle hardware."""
    mat = bpy.data.materials.new(name="Metallic_Brass")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new(type="ShaderNodeOutputMaterial")
    node_out.location = (300, 0)

    node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    node_bsdf.location = (0, 0)
    node_bsdf.inputs["Base Color"].default_value = (0.75, 0.62, 0.42, 1.0)
    node_bsdf.inputs["Metallic"].default_value = 1.0
    node_bsdf.inputs["Roughness"].default_value = 0.22

    links.new(node_bsdf.outputs["BSDF"], node_out.inputs["Surface"])
    return mat


def create_frame_material():
    """Create matching dark espresso material for outer casing/frame."""
    mat = bpy.data.materials.new(name="Frame_Espresso_Dark")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new(type="ShaderNodeOutputMaterial")
    node_out.location = (300, 0)

    node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    node_bsdf.location = (0, 0)
    node_bsdf.inputs["Base Color"].default_value = (0.012, 0.006, 0.003, 1.0)
    node_bsdf.inputs["Roughness"].default_value = 0.40

    links.new(node_bsdf.outputs["BSDF"], node_out.inputs["Surface"])
    return mat


def add_cylinder(
    bm,
    radius,
    height,
    segments=32,
    axis="Z",
    offset=(0, 0, 0),
    mat_index=1,
    smooth=True,
):
    """Generates cylinder geometry in BMesh."""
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
    """Generates axis-aligned box in BMesh."""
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


def add_raised_rectangular_panel(
    bm, x_min, x_max, z_min, z_max, sign_y=1.0, mat_index=0
):
    """Creates a 3D raised rectangular panel moulding."""
    base_y = 0.0225 * sign_y

    # Bevel profile steps (inset_x_z, Y_protrusion)
    profile = [
        (0.000, 0.0000),  # Edge flush with door
        (0.006, -0.0060 * sign_y),  # Bevel recess channel
        (0.018, 0.0050 * sign_y),  # Raised field slope
        (0.025, 0.0065 * sign_y),  # Central raised plateau
    ]

    rings = []
    for inset, dy in profile:
        x0, x1 = x_min + inset, x_max - inset
        z0, z1 = z_min + inset, z_max - inset
        y_val = base_y + dy

        v0 = bm.verts.new((x0, y_val, z0))
        v1 = bm.verts.new((x1, y_val, z0))
        v2 = bm.verts.new((x1, y_val, z1))
        v3 = bm.verts.new((x0, y_val, z1))
        rings.append([v0, v1, v2, v3])

    flip = sign_y < 0

    for r in range(len(rings) - 1):
        r1, r2 = rings[r], rings[r + 1]
        for i in range(4):
            i_next = (i + 1) % 4
            v1, v2, v3, v4 = r1[i], r1[i_next], r2[i_next], r2[i]
            f = (
                bm.faces.new((v4, v3, v2, v1))
                if flip
                else bm.faces.new((v1, v2, v3, v4))
            )
            f.material_index = mat_index

    inner_ring = rings[-1]
    f = bm.faces.new(reversed(inner_ring)) if flip else bm.faces.new(inner_ring)
    f.material_index = mat_index


def build_door_model():
    clear_scene()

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

    # Dimensions
    door_w = 0.90  # Width 0.90m (-0.45 to +0.45)
    door_h_straight = 1.70  # Straight height up to spring line
    arch_r = 0.45  # Arch radius
    door_y = 0.0225  # Half thickness (total 0.045m)
    n_arch = 64  # Smooth arch resolution

    # -------------------------------------------------------------
    # 1. SIX RAISED RECTANGULAR PANELS (2-by-3 Grid)
    # -------------------------------------------------------------
    # 2 columns, 3 rows - all clean rectangular panels fitting inside door slab
    col_x_bounds = [(-0.37, -0.06), (0.06, 0.37)]
    row_z_bounds = [
        (0.14, 0.58),  # Bottom row
        (0.70, 1.14),  # Middle row
        (1.26, 1.66),  # Top row (rectangular, below arch spring line)
    ]

    for col in range(2):
        x_min, x_max = col_x_bounds[col]
        for row in range(3):
            z_min, z_max = row_z_bounds[row]
            # Front face panel
            add_raised_rectangular_panel(
                bm, x_min, x_max, z_min, z_max, sign_y=1.0, mat_index=0
            )
            # Back face panel
            add_raised_rectangular_panel(
                bm, x_min, x_max, z_min, z_max, sign_y=-1.0, mat_index=0
            )

    # -------------------------------------------------------------
    # 2. DOOR SLAB BODY & ARCHED TOP
    # -------------------------------------------------------------
    # Build 2D boundary curve for outer door slab
    outer_pts_2d = [(-arch_r, 0.0), (arch_r, 0.0), (arch_r, door_h_straight)]
    for i in range(1, n_arch):
        t = i / float(n_arch)
        angle = math.pi * (0.5 - t)  # From pi/2 down to -pi/2
        x = arch_r * math.sin(angle)
        z = door_h_straight + arch_r * math.cos(angle)
        outer_pts_2d.append((x, z))
    outer_pts_2d.append((-arch_r, door_h_straight))

    v_front_outer = [bm.verts.new((x, door_y, z)) for x, z in outer_pts_2d]
    v_back_outer = [bm.verts.new((x, -door_y, z)) for x, z in outer_pts_2d]

    # Outer perimeter edge faces (thickness rim of door)
    n_pts = len(outer_pts_2d)
    for i in range(n_pts):
        i_next = (i + 1) % n_pts
        f = bm.faces.new((
            v_front_outer[i],
            v_front_outer[i_next],
            v_back_outer[i_next],
            v_back_outer[i],
        ))
        f.material_index = 0
        if i >= 2 and i < n_pts - 1:
            f.smooth = True

    # Fill front and back face flat regions (stiles and rails)
    front_edges = [
        e
        for e in bm.edges
        if abs(e.verts[0].co.y - door_y) < 1e-4
        and abs(e.verts[1].co.y - door_y) < 1e-4
    ]
    bmesh.ops.triangle_fill(
        bm, edges=front_edges, normal=Vector((0, 1, 0)), use_dissolve=True
    )

    back_edges = [
        e
        for e in bm.edges
        if abs(e.verts[0].co.y - (-door_y)) < 1e-4
        and abs(e.verts[1].co.y - (-door_y)) < 1e-4
    ]
    bmesh.ops.triangle_fill(
        bm, edges=back_edges, normal=Vector((0, -1, 0)), use_dissolve=True
    )

    # -------------------------------------------------------------
    # 3. HORIZONTAL METALLIC BAR HANDLE & HARDWARE
    # -------------------------------------------------------------
    # Mounted horizontally across middle rail (Z = 1.20m)
    handle_z = 1.20
    handle_y = 0.082

    # Tubular horizontal handle bar
    add_cylinder(
        bm,
        radius=0.016,
        height=0.68,
        segments=24,
        axis="X",
        offset=(0.0, handle_y, handle_z),
        mat_index=1,
    )

    # Decorative end caps on handle bar
    add_cylinder(
        bm,
        radius=0.020,
        height=0.018,
        segments=24,
        axis="X",
        offset=(-0.34, handle_y, handle_z),
        mat_index=1,
    )
    add_cylinder(
        bm,
        radius=0.020,
        height=0.018,
        segments=24,
        axis="X",
        offset=(0.34, handle_y, handle_z),
        mat_index=1,
    )

    # Mounting posts connecting bar to door surface
    add_cylinder(
        bm,
        radius=0.012,
        height=0.058,
        segments=20,
        axis="Y",
        offset=(-0.24, 0.052, handle_z),
        mat_index=1,
    )
    add_cylinder(
        bm,
        radius=0.012,
        height=0.058,
        segments=20,
        axis="Y",
        offset=(0.24, 0.052, handle_z),
        mat_index=1,
    )

    # Rectangular mounting escutcheon backplates
    add_box(
        bm,
        (-0.27, -0.21),
        (0.0225, 0.028),
        (handle_z - 0.035, handle_z + 0.035),
        mat_index=1,
    )
    add_box(
        bm,
        (0.21, 0.27),
        (0.0225, 0.028),
        (handle_z - 0.035, handle_z + 0.035),
        mat_index=1,
    )

    # Keyhole/latch hardware on right stile
    add_box(
        bm,
        (0.38, 0.42),
        (0.0225, 0.027),
        (handle_z - 0.08, handle_z - 0.01),
        mat_index=1,
    )
    add_cylinder(
        bm,
        radius=0.007,
        height=0.010,
        segments=16,
        axis="Y",
        offset=(0.40, 0.029, handle_z - 0.045),
        mat_index=1,
    )

    # -------------------------------------------------------------
    # 4. OUTER ARCHED DOOR FRAME, CASING & SILL
    # -------------------------------------------------------------
    # Threshold sill at base
    add_box(
        bm,
        (-0.58, 0.58),
        (-0.065, 0.075),
        (-0.035, 0.000),
        mat_index=2,
    )

    # Casing profile points: (X_offset_from_door_edge, Y_coord)
    casing_profile = [
        (0.005, 0.023),   # Door reveal gap
        (0.005, 0.060),   # Inner jamb depth
        (0.040, 0.060),   # Outer jamb edge
        (0.040, 0.080),   # Casing front protrusion
        (0.085, 0.068),   # Beveled casing face
        (0.105, 0.045),   # Outer molding step
        (0.105, -0.060),  # Back wall depth
        (0.005, -0.060),  # Inner back jamb
    ]

    # Vertical frame posts (left & right)
    for side in [-1, 1]:
        x_base = side * arch_r
        for p in range(len(casing_profile) - 1):
            dx1, y1 = casing_profile[p]
            dx2, y2 = casing_profile[p + 1]

            x1_a = x_base + side * dx1
            x2_a = x_base + side * dx2

            v1 = bm.verts.new((x1_a, y1, 0.00))
            v2 = bm.verts.new((x2_a, y2, 0.00))
            v3 = bm.verts.new((x2_a, y2, door_h_straight))
            v4 = bm.verts.new((x1_a, y1, door_h_straight))

            f = (
                bm.faces.new((v1, v2, v3, v4))
                if side > 0
                else bm.faces.new((v4, v3, v2, v1))
            )
            f.material_index = 2

    # Top Arch Casing Sweep (high resolution for ultra smooth curve)
    n_farch = 64
    for i in range(n_farch):
        t1 = i / float(n_farch)
        t2 = (i + 1) / float(n_farch)

        ang1 = math.pi * (0.5 - t1)
        ang2 = math.pi * (0.5 - t2)

        sin1, cos1 = math.sin(ang1), math.cos(ang1)
        sin2, cos2 = math.sin(ang2), math.cos(ang2)

        for p in range(len(casing_profile) - 1):
            dx1, y1 = casing_profile[p]
            dx2, y2 = casing_profile[p + 1]

            r1 = arch_r + dx1
            r2 = arch_r + dx2

            v1 = bm.verts.new((
                r1 * sin1,
                y1,
                door_h_straight + r1 * cos1,
            ))
            v2 = bm.verts.new((
                r2 * sin1,
                y2,
                door_h_straight + r2 * cos1,
            ))
            v3 = bm.verts.new((
                r2 * sin2,
                y2,
                door_h_straight + r2 * cos2,
            ))
            v4 = bm.verts.new((
                r1 * sin2,
                y1,
                door_h_straight + r1 * cos2,
            ))

            f = bm.faces.new((v1, v2, v3, v4))
            f.material_index = 2
            f.smooth = True

    # Finalize Mesh
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


# Run generator
build_door_model()