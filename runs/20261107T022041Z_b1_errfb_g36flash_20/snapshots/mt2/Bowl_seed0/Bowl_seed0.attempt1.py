import math
import bmesh
import bpy
import mathutils


def clear_scene():
    """Removes default objects from the scene."""
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()


def eval_cubic_bezier(p0, p1, p2, p3, num_samples):
    """Evaluates a 2D cubic Bezier curve for given control points."""
    pts = []
    for i in range(num_samples):
        t = i / float(num_samples - 1)
        u = 1.0 - t
        x = u**3 * p0[0] + 3 * u**2 * t * p1[0] + 3 * u * t**2 * p2[0] + t**3 * p3[0]
        z = u**3 * p0[1] + 3 * u**2 * t * p1[1] + 3 * u * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, z))
    return pts


def generate_bowl_profile():
    """Generates the 2D cross-section profile of the deep serving bowl."""
    # Section 1: Inner bowl floor and curved wall
    sec1 = eval_cubic_bezier(
        (0.0, 0.08), (0.35, 0.08), (0.75, 0.22), (1.12, 0.58), 24
    )

    # Section 2: Wide rounded rim cap
    sec2 = eval_cubic_bezier(
        (1.12, 0.58), (1.18, 0.64), (1.22, 0.64), (1.20, 0.58), 12
    )

    # Section 3: Outer curved wall
    sec3 = eval_cubic_bezier(
        (1.20, 0.58), (1.12, 0.48), (0.75, 0.16), (0.45, 0.04), 24
    )

    # Section 4: Small foot ring (flat base)
    sec4 = eval_cubic_bezier(
        (0.45, 0.04), (0.44, 0.00), (0.38, 0.00), (0.36, 0.02), 10
    )

    # Section 5: Underneath base recess
    sec5 = eval_cubic_bezier(
        (0.36, 0.02), (0.30, 0.04), (0.12, 0.045), (0.0, 0.045), 12
    )

    profile_pts = []

    def append_sec(pts, is_first=False):
        start = 0 if is_first else 1
        for p in pts[start:]:
            profile_pts.append(p)

    append_sec(sec1, is_first=True)
    append_sec(sec2)
    append_sec(sec3)
    append_sec(sec4)
    append_sec(sec5)

    # Offset Z so minimum base height rests exactly at Z = 0
    min_z = min(p[1] for p in profile_pts)
    profile_pts = [(r, z - min_z) for (r, z) in profile_pts]

    return profile_pts


def setup_glaze_node_tree(mat):
    """Sets up procedural deep blue-gray glaze shader for interior."""
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out_node = nodes.new(type="ShaderNodeOutputMaterial")
    out_node.location = (400, 0)

    bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    bsdf.location = (100, 0)
    bsdf.inputs["Roughness"].default_value = 0.16
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.55

    tex_coord = nodes.new(type="ShaderNodeTexCoord")
    tex_coord.location = (-600, 0)

    noise = nodes.new(type="ShaderNodeTexNoise")
    noise.location = (-400, 0)
    noise.inputs["Scale"].default_value = 16.0
    noise.inputs["Detail"].default_value = 3.0

    ramp = nodes.new(type="ShaderNodeValToRGB")
    ramp.location = (-180, 0)
    ramp.color_ramp.elements[0].position = 0.15
    ramp.color_ramp.elements[0].color = (0.025, 0.07, 0.14, 1.0)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (0.06, 0.13, 0.20, 1.0)

    noise_fac = noise.outputs["Fac"] if "Fac" in noise.outputs else noise.outputs["Factor"]
    links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
    links.new(noise_fac, ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])


def setup_exterior_node_tree(mat):
    """Sets up procedural dark charcoal ceramic shader for exterior."""
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out_node = nodes.new(type="ShaderNodeOutputMaterial")
    out_node.location = (400, 0)

    bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    bsdf.location = (100, 0)
    bsdf.inputs["Roughness"].default_value = 0.45

    tex_coord = nodes.new(type="ShaderNodeTexCoord")
    tex_coord.location = (-600, 0)

    noise = nodes.new(type="ShaderNodeTexNoise")
    noise.location = (-400, 0)
    noise.inputs["Scale"].default_value = 28.0

    ramp = nodes.new(type="ShaderNodeValToRGB")
    ramp.location = (-180, 0)
    ramp.color_ramp.elements[0].position = 0.1
    ramp.color_ramp.elements[0].color = (0.015, 0.016, 0.018, 1.0)
    ramp.color_ramp.elements[1].position = 0.9
    ramp.color_ramp.elements[1].color = (0.040, 0.042, 0.045, 1.0)

    noise_fac = noise.outputs["Fac"] if "Fac" in noise.outputs else noise.outputs["Factor"]
    links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
    links.new(noise_fac, ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])


def build_bowl_mesh(profile_pts, n_radial=64):
    """Revolves the 2D profile into a solid 3D bowl mesh with interior/exterior materials."""
    bm = bmesh.new()
    num_pts = len(profile_pts)

    # Maximum radius point corresponds to the rim apex
    max_r_idx = max(range(num_pts), key=lambda i: profile_pts[i][0])

    ring_verts = []
    for i, (r, z) in enumerate(profile_pts):
        if abs(r) < 1e-5:
            v = bm.verts.new((0.0, 0.0, z))
            ring_verts.append([v])
        else:
            ring = []
            for j in range(n_radial):
                angle = 2.0 * math.pi * j / n_radial
                x = r * math.cos(angle)
                y = r * math.sin(angle)
                v = bm.verts.new((x, y, z))
                ring.append(v)
            ring_verts.append(ring)

    bm.verts.ensure_lookup_table()

    # Create quad and triangle faces
    for i in range(num_pts - 1):
        ringA = ring_verts[i]
        ringB = ring_verts[i + 1]

        # Material index 0 = Interior Deep Blue-Gray, 1 = Exterior Dark
        mat_idx = 0 if i < max_r_idx else 1

        is_centerA = len(ringA) == 1
        is_centerB = len(ringB) == 1

        if is_centerA and not is_centerB:
            cA = ringA[0]
            for j in range(n_radial):
                j_next = (j + 1) % n_radial
                f = bm.faces.new((cA, ringB[j_next], ringB[j]))
                f.material_index = mat_idx
                f.smooth = True
        elif not is_centerA and is_centerB:
            cB = ringB[0]
            for j in range(n_radial):
                j_next = (j + 1) % n_radial
                f = bm.faces.new((ringA[j], ringA[j_next], cB))
                f.material_index = mat_idx
                f.smooth = True
        elif not is_centerA and not is_centerB:
            for j in range(n_radial):
                j_next = (j + 1) % n_radial
                v1 = ringA[j]
                v2 = ringA[j_next]
                v3 = ringB[j_next]
                v4 = ringB[j]
                f = bm.faces.new((v1, v2, v3, v4))
                f.material_index = mat_idx
                f.smooth = True

    bmesh.ops.normals_make_consistent(bm, faces=bm.faces, inside=False)
    bm.normal_update()

    mesh = bpy.data.meshes.new("DeepServingBowlMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("DeepServingBowl", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Assign materials
    mat_int = bpy.data.materials.new(name="Interior_BlueGray_Glaze")
    setup_glaze_node_tree(mat_int)

    mat_ext = bpy.data.materials.new(name="Exterior_Dark_Ceramic")
    setup_exterior_node_tree(mat_ext)

    obj.data.materials.append(mat_int)
    obj.data.materials.append(mat_ext)

    # Smooth curve subdivision
    subsurf = obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    return obj


def setup_camera_and_lighting():
    """Sets up an elevated three-quarter view camera and soft studio lighting."""
    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = 55
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    bpy.context.collection.objects.link(cam_obj)

    # Position for elevated three-quarter perspective
    cam_obj.location = (2.3, -2.3, 1.85)

    target = mathutils.Vector((0.0, 0.0, 0.25))
    direction = target - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    bpy.context.scene.camera = cam_obj

    # Key light
    key_light = bpy.data.lights.new("KeyLight", type="AREA")
    key_light.energy = 250
    key_light.size = 1.6
    key_obj = bpy.data.objects.new("KeyLight", key_light)
    key_obj.location = (2.2, -1.5, 3.0)
    key_obj.rotation_euler = (target - key_obj.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(key_obj)

    # Fill light
    fill_light = bpy.data.lights.new("FillLight", type="AREA")
    fill_light.energy = 100
    fill_light.size = 2.2
    fill_obj = bpy.data.objects.new("FillLight", fill_light)
    fill_obj.location = (-2.5, -1.2, 2.0)
    fill_obj.rotation_euler = (target - fill_obj.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(fill_obj)

    # Rim light
    rim_light = bpy.data.lights.new("RimLight", type="AREA")
    rim_light.energy = 160
    rim_light.size = 1.2
    rim_obj = bpy.data.objects.new("RimLight", rim_light)
    rim_obj.location = (-1.2, 2.5, 2.6)
    rim_obj.rotation_euler = (target - rim_obj.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(rim_obj)


def main():
    clear_scene()
    profile_pts = generate_bowl_profile()
    bowl_obj = build_bowl_mesh(profile_pts, n_radial=64)
    setup_camera_and_lighting()

    bpy.context.view_layer.objects.active = bowl_obj
    bowl_obj.select_set(True)


main()
