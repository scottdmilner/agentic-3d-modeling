import math
import bmesh
import bpy


def set_bsdf_input(bsdf, name, val):
    if name in bsdf.inputs:
        bsdf.inputs[name].default_value = val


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
    bsdf_plate = mat_plate.node_tree.nodes.get("Principled BSDF")
    if bsdf_plate:
        # Uniform pale blue-gray (mint-tinted) surface color
        set_bsdf_input(bsdf_plate, "Base Color", (0.62, 0.78, 0.74, 1.0))
        set_bsdf_input(bsdf_plate, "Roughness", 0.12)
        set_bsdf_input(bsdf_plate, "IOR", 1.52)

    mat_ring = bpy.data.materials.new(name="Dark_Base_Ring")
    mat_ring.use_nodes = True
    bsdf_ring = mat_ring.node_tree.nodes.get("Principled BSDF")
    if bsdf_ring:
        # Dark matte unglazed ceramic base ring
        set_bsdf_input(bsdf_ring, "Base Color", (0.12, 0.11, 0.10, 1.0))
        set_bsdf_input(bsdf_ring, "Roughness", 0.80)

    bm = bmesh.new()

    # 2D Profile points (Radius R, Height Z) defining cross-section
    profile_pts = [
        # --- Top surface well and sloped rim ---
        (0.000, 0.0050),  # 0: Center top well floor
        (0.035, 0.0051),  # 1: Inner well floor
        (0.070, 0.0055),  # 2: Mid well floor
        (0.090, 0.0075),  # 3: Cavetto curve start (transition to rim)
        (0.105, 0.0120),  # 4: Mid rim slope
        (0.125, 0.0190),  # 5: Upper rim slope
        (0.138, 0.0235),  # 6: Rim crest inner
        (0.140, 0.0240),  # 7: Rim crest peak
        # --- Outer rounded lip edge ---
        (0.142, 0.0220),  # 8: Outer lip apex
        (0.140, 0.0190),  # 9: Outer lip bottom curve
        # --- Underside outer slope ---
        (0.125, 0.0140),  # 10: Underside outer slope
        (0.105, 0.0095),  # 11: Underside mid slope
        (0.092, 0.0065),  # 12: Foot ring outer upper fillet
        # --- Base foot ring (extending down to Z=0) ---
        (0.088, 0.0000),  # 13: Foot ring outer bottom corner (ground contact)
        (0.076, 0.0000),  # 14: Foot ring inner bottom corner (ground contact)
        (0.072, 0.0055),  # 15: Foot ring inner upper fillet
        # --- Recessed central bottom floor ---
        (0.050, 0.0042),  # 16: Recessed bottom floor outer
        (0.000, 0.0040),  # 17: Center bottom floor
    ]

    steps = 64  # Radial resolution around Z axis

    ring_verts = []
    v_top_center = None
    v_bot_center = None

    for p_idx, (r, z) in enumerate(profile_pts):
        if p_idx == 0:
            v_top_center = bm.verts.new((0.0, 0.0, z))
            ring_verts.append([v_top_center])
        elif p_idx == len(profile_pts) - 1:
            v_bot_center = bm.verts.new((0.0, 0.0, z))
            ring_verts.append([v_bot_center])
        else:
            ring = []
            for step in range(steps):
                angle = (2.0 * math.pi * step) / steps
                x = r * math.cos(angle)
                y = r * math.sin(angle)
                ring.append(bm.verts.new((x, y, z)))
            ring_verts.append(ring)

    # 1. Top center triangle fan
    for j in range(steps):
        j_next = (j + 1) % steps
        bm.faces.new((v_top_center, ring_verts[1][j_next], ring_verts[1][j]))

    # 2. Quad rings along profile
    for i in range(1, len(profile_pts) - 2):
        r_curr = ring_verts[i]
        r_next = ring_verts[i + 1]
        for j in range(steps):
            j_next = (j + 1) % steps
            v1 = r_curr[j]
            v2 = r_curr[j_next]
            v3 = r_next[j_next]
            v4 = r_next[j]
            bm.faces.new((v1, v2, v3, v4))

    # 3. Bottom center triangle fan
    last_ring = ring_verts[-2]
    for j in range(steps):
        j_next = (j + 1) % steps
        bm.faces.new((v_bot_center, last_ring[j], last_ring[j_next]))

    bm.normal_update()

    # Enable smooth shading for all faces
    for f in bm.faces:
        f.smooth = True

    # Assign materials (material slot 1 for dark base ring at Z near 0)
    for f in bm.faces:
        center = f.calc_center_median()
        radius = math.sqrt(center.x**2 + center.y**2)
        if 0.074 <= radius <= 0.090 and center.z < 0.003:
            f.material_index = 1
        else:
            f.material_index = 0

    # Build Mesh and Object
    mesh = bpy.data.meshes.new("DinnerPlate_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    plate_obj = bpy.data.objects.new("DinnerPlate", mesh)
    bpy.context.collection.objects.link(plate_obj)

    plate_obj.data.materials.append(mat_plate)
    plate_obj.data.materials.append(mat_ring)

    # Subdivision surface modifier for smooth porcelain curvature
    subsurf = plate_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Set object active and selected
    bpy.context.view_layer.objects.active = plate_obj
    plate_obj.select_set(True)


create_dinner_plate()
