import math
import bmesh
import bpy

# Clear existing scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)


def create_side_table():
    bm = bmesh.new()

    # Table dimensions
    table_height = 0.46
    top_size = 0.42
    top_thick = 0.022
    corner_r = 0.04

    z_top = table_height
    z_bottom_top = z_top - top_thick

    # 1. TABLETOP (Square with rounded corners)
    cx = top_size / 2.0 - corner_r
    cy = top_size / 2.0 - corner_r

    corner_centers = [
        (cx, cy, 0.0, math.pi / 2.0),
        (-cx, cy, math.pi / 2.0, math.pi),
        (-cx, -cy, math.pi, 3.0 * math.pi / 2.0),
        (cx, -cy, 3.0 * math.pi / 2.0, 2.0 * math.pi),
    ]

    segments_per_corner = 8
    perimeter_2d = []

    for center_x, center_y, a_start, a_end in corner_centers:
        for i in range(segments_per_corner):
            t = i / float(segments_per_corner)
            ang = a_start + t * (a_end - a_start)
            px = center_x + corner_r * math.cos(ang)
            py = center_y + corner_r * math.sin(ang)
            perimeter_2d.append((px, py))

    bot_verts = [bm.verts.new((x, y, z_bottom_top)) for x, y in perimeter_2d]
    top_verts = [bm.verts.new((x, y, z_top)) for x, y in perimeter_2d]

    n_perim = len(perimeter_2d)

    # Side faces (smooth)
    for i in range(n_perim):
        ni = (i + 1) % n_perim
        f = bm.faces.new([bot_verts[i], bot_verts[ni], top_verts[ni], top_verts[i]])
        f.smooth = True

    # Top & Bottom faces (flat)
    f_bot = bm.faces.new(bot_verts)
    f_top = bm.faces.new(list(reversed(top_verts)))
    f_bot.smooth = False
    f_top.smooth = False

    # 2. TWO LEGS WITH FLARED BASES
    leg_x_offset = 0.11
    leg_r = 0.013
    base_r = 0.09
    flare_h = 0.035
    n_circ = 32

    # Profile from bottom of flared base up to tabletop underside
    profile = []
    profile.append((base_r, 0.0))
    profile.append((base_r, 0.003))

    n_flare_steps = 10
    for i in range(1, n_flare_steps + 1):
        t = i / float(n_flare_steps)
        z = 0.003 + t * (flare_h - 0.003)
        # Smooth trumpet curve
        r = leg_r + (base_r - leg_r) * ((1.0 - t) ** 2.5)
        profile.append((r, z))

    profile.append((leg_r, z_bottom_top))

    for x_pos in [-leg_x_offset, leg_x_offset]:
        rings = []
        for r, z in profile:
            ring = []
            for j in range(n_circ):
                ang = 2.0 * math.pi * j / n_circ
                vx = x_pos + r * math.cos(ang)
                vy = r * math.sin(ang)
                ring.append(bm.verts.new((vx, vy, z)))
            rings.append(ring)

        # Connect profile rings (smooth cylindrical surface)
        for i in range(len(rings) - 1):
            r1 = rings[i]
            r2 = rings[i + 1]
            for j in range(n_circ):
                jn = (j + 1) % n_circ
                f = bm.faces.new([r1[j], r1[jn], r2[jn], r2[j]])
                f.smooth = True

        # Bottom flat cap for base
        v_base_center = bm.verts.new((x_pos, 0.0, 0.0))
        for j in range(n_circ):
            jn = (j + 1) % n_circ
            f = bm.faces.new([v_base_center, rings[0][jn], rings[0][j]])
            f.smooth = False

    # Recalculate all face normals outward
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

    # Center model at origin along Z
    bmesh.ops.translate(bm, vec=(0.0, 0.0, -table_height / 2.0), verts=bm.verts)

    # Finalize Mesh
    mesh = bpy.data.meshes.new("SideTableMesh")
    bm.to_mesh(mesh)
    bm.free()

    table_obj = bpy.data.objects.new("SideTable", mesh)
    bpy.context.collection.objects.link(table_obj)

    # Material setup
    mat = bpy.data.materials.new(name="TableMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.15, 0.16, 0.18, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.4
        bsdf.inputs["Metallic"].default_value = 0.1

    table_obj.data.materials.append(mat)

    # Add subtle Bevel modifier
    bevel_mod = table_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.002
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(40)

    return table_obj


create_side_table()