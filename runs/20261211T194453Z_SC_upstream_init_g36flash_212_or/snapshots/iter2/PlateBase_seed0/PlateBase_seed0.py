import math
import bmesh
import bpy


def set_bsdf_input(bsdf, names, val):
    for name in names:
        if name in bsdf.inputs:
            bsdf.inputs[name].default_value = val
            break


def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)


def create_dinner_plate():
    clear_scene()

    # Materials setup
    mat_plate = bpy.data.materials.new(name="Mint_Porcelain_Glaze")
    mat_plate.use_nodes = True
    bsdf = mat_plate.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        # Uniform pale blue-gray (mint-tinted) surface color
        set_bsdf_input(bsdf, ["Base Color"], (0.60, 0.76, 0.72, 1.0))
        set_bsdf_input(bsdf, ["Roughness"], 0.15)
        set_bsdf_input(bsdf, ["IOR"], 1.52)
        set_bsdf_input(bsdf, ["Specular IOR Level", "Specular"], 0.5)

    mat_ring = bpy.data.materials.new(name="Dark_Base_Ring")
    mat_ring.use_nodes = True
    bsdf_ring = mat_ring.node_tree.nodes.get("Principled BSDF")
    if bsdf_ring:
        # Dark unglazed ceramic base foot ring
        set_bsdf_input(bsdf_ring, ["Base Color"], (0.14, 0.12, 0.11, 1.0))
        set_bsdf_input(bsdf_ring, ["Roughness"], 0.85)

    bm = bmesh.new()

    # Radial cross-section profile: (radius, z_height, is_dark_ring)
    # Traces from top-center -> well -> rim -> outer lip -> bottom rim -> base ring -> bottom-center
    profile = [
        # Top surface
        (0.000, 0.0060, False),  # Top center
        (0.030, 0.0060, False),  # Flat inner well
        (0.060, 0.0060, False),  # Well floor
        (0.085, 0.0062, False),  # Well transition
        (0.098, 0.0090, False),  # Cavetto / rim slope start
        (0.115, 0.0140, False),  # Upward rim slope
        (0.130, 0.0175, False),  # Upper rim
        (0.135, 0.0180, False),  # Lip top curve
        (0.137, 0.0170, False),  # Lip tip
        (0.136, 0.0150, False),  # Lip bottom curve
        # Bottom surface
        (0.130, 0.0130, False),  # Outer underside
        (0.110, 0.0090, False),  # Underside slope
        (0.090, 0.0055, False),  # Body underside
        (0.076, 0.0040, False),  # Base foot outer top
        (0.076, 0.0000, True),   # Base foot outer bottom (dark ring)
        (0.068, 0.0000, True),   # Base foot inner bottom (dark ring)
        (0.068, 0.0035, False),  # Base foot inner top
        (0.040, 0.0040, False),  # Recessed bottom center
        (0.000, 0.0042, False),  # Bottom center
    ]

    N = 64  # Radial resolution around Z axis
    ring_verts = []

    # Generate ring vertices
    for r, z, _ in profile:
        if r == 0.0:
            v = bm.verts.new((0.0, 0.0, z))
            ring_verts.append([v])
        else:
            level = []
            for i in range(N):
                angle = 2.0 * math.pi * i / N
                x = r * math.cos(angle)
                y = r * math.sin(angle)
                v = bm.verts.new((x, y, z))
                level.append(v)
            ring_verts.append(level)

    # Construct faces connecting consecutive rings
    for k in range(len(profile) - 1):
        v_curr = ring_verts[k]
        v_next = ring_verts[k + 1]

        # Dark base ring material for the bottom resting surface of the foot ring
        mat_idx = 1 if (profile[k][2] and profile[k + 1][2]) else 0

        if len(v_curr) == 1 and len(v_next) == N:
            # Top center fan
            c = v_curr[0]
            for i in range(N):
                v1 = v_next[i]
                v2 = v_next[(i + 1) % N]
                f = bm.faces.new((c, v1, v2))
                f.material_index = mat_idx
        elif len(v_curr) == N and len(v_next) == N:
            # Quad strip
            for i in range(N):
                v1 = v_curr[i]
                v2 = v_next[i]
                v3 = v_next[(i + 1) % N]
                v4 = v_curr[(i + 1) % N]
                f = bm.faces.new((v1, v2, v3, v4))
                f.material_index = mat_idx
        elif len(v_curr) == N and len(v_next) == 1:
            # Bottom center fan
            c = v_next[0]
            for i in range(N):
                v1 = v_curr[i]
                v2 = v_curr[(i + 1) % N]
                f = bm.faces.new((v1, v2, c))
                f.material_index = mat_idx

    # Recalculate face normals outward and smooth shade
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True

    # Build final mesh object
    mesh = bpy.data.meshes.new("DinnerPlate_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    plate_obj = bpy.data.objects.new("DinnerPlate", mesh)
    bpy.context.collection.objects.link(plate_obj)

    plate_obj.data.materials.append(mat_plate)
    plate_obj.data.materials.append(mat_ring)

    # Add Subdivision Surface modifier for smooth ceramic curvature
    subsurf = plate_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Make plate active and selected
    bpy.context.view_layer.objects.active = plate_obj
    plate_obj.select_set(True)


create_dinner_plate()