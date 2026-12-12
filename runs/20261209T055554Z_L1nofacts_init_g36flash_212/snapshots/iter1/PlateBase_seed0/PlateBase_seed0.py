import math
import bmesh
import bpy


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
        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = (0.58, 0.74, 0.70, 1.0)
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = 0.14
        if "IOR" in bsdf.inputs:
            bsdf.inputs["IOR"].default_value = 1.52

    mat_ring = bpy.data.materials.new(name="Dark_Base_Ring")
    mat_ring.use_nodes = True
    bsdf_ring = mat_ring.node_tree.nodes.get("Principled BSDF")
    if bsdf_ring:
        if "Base Color" in bsdf_ring.inputs:
            bsdf_ring.inputs["Base Color"].default_value = (0.12, 0.11, 0.10, 1.0)
        if "Roughness" in bsdf_ring.inputs:
            bsdf_ring.inputs["Roughness"].default_value = 0.82

    bm = bmesh.new()

    # Continuous cross-section profile (radius r, height z) from top center to bottom center.
    profile_pts = [
        (0.000, 0.0030),  # 0: Top center (well bottom)
        (0.025, 0.0030),  # 1: Inner well floor
        (0.055, 0.0035),  # 2: Mid well floor
        (0.080, 0.0045),  # 3: Well floor edge / cavetto start
        (0.098, 0.0100),  # 4: Cavetto wall
        (0.112, 0.0160),  # 5: Rim inner edge
        (0.130, 0.0200),  # 6: Outer rim top crest
        (0.133, 0.0185),  # 7: Lip upper curvature
        (0.134, 0.0150),  # 8: Lip outer edge tip
        (0.132, 0.0115),  # 9: Lip lower curvature
        (0.112, 0.0105),  # 10: Underside rim slope
        (0.095, 0.0075),  # 11: Underside body transition
        (0.078, 0.0045),  # 12: Base ring outer top junction
        (0.076, 0.0005),  # 13: Base ring outer wall
        (0.074, 0.0000),  # 14: Base ring foot outer edge (ground contact)
        (0.068, 0.0000),  # 15: Base ring foot inner edge (ground contact)
        (0.066, 0.0005),  # 16: Base ring inner wall
        (0.064, 0.0040),  # 17: Base ring inner top junction
        (0.035, 0.0028),  # 18: Recessed bottom center floor
        (0.000, 0.0028),  # 19: Bottom center axis
    ]

    segments = 64
    ring_verts = []

    # Generate vertex rings
    for r, z in profile_pts:
        if r == 0.0:
            v = bm.verts.new((0.0, 0.0, z))
            ring_verts.append([v])
        else:
            ring = []
            for i in range(segments):
                angle = 2.0 * math.pi * i / segments
                x = r * math.cos(angle)
                y = r * math.sin(angle)
                v = bm.verts.new((x, y, z))
                ring.append(v)
            ring_verts.append(ring)

    # Build polygon faces connecting adjacent rings with consistent outward winding
    for i in range(len(profile_pts) - 1):
        r_curr = profile_pts[i][0]
        r_next = profile_pts[i + 1][0]
        verts_curr = ring_verts[i]
        verts_next = ring_verts[i + 1]

        # Base ring foot area assigned to dark ceramic material
        mat_idx = 1 if 12 <= i <= 16 else 0

        if r_curr == 0.0:
            # Top center cap (triangle fan)
            v_center = verts_curr[0]
            for j in range(segments):
                v1 = verts_next[j]
                v2 = verts_next[(j + 1) % segments]
                face = bm.faces.new((v_center, v1, v2))
                face.material_index = mat_idx
        elif r_next == 0.0:
            # Bottom center cap (triangle fan)
            v_center = verts_next[0]
            for j in range(segments):
                v1 = verts_curr[j]
                v2 = verts_curr[(j + 1) % segments]
                face = bm.faces.new((v1, v_center, v2))
                face.material_index = mat_idx
        else:
            # Quad rings
            for j in range(segments):
                v1 = verts_curr[j]
                v2 = verts_next[j]
                v3 = verts_next[(j + 1) % segments]
                v4 = verts_curr[(j + 1) % segments]
                face = bm.faces.new((v1, v2, v3, v4))
                face.material_index = mat_idx

    # Enable smooth shading on faces
    for f in bm.faces:
        f.smooth = True

    bm.normal_update()

    # Finalize mesh and object creation
    mesh = bpy.data.meshes.new("DinnerPlate_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    plate_obj = bpy.data.objects.new("DinnerPlate", mesh)
    bpy.context.collection.objects.link(plate_obj)

    plate_obj.data.materials.append(mat_plate)
    plate_obj.data.materials.append(mat_ring)

    # Smooth subdivision modifier for ceramic finish
    subsurf = plate_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Make plate active and selected
    bpy.context.view_layer.objects.active = plate_obj
    plate_obj.select_set(True)


create_dinner_plate()
