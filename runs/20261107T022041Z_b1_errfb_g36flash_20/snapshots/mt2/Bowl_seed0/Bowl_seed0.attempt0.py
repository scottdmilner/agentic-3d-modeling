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
        one_minus_t = 1.0 - t
        x = (
            one_minus_t**3 * p0[0]
            + 3 * one_minus_t**2 * t * p1[0]
            + 3 * one_minus_t * t**2 * p2[0]
            + t**3 * p3[0]
        )
        z = (
            one_minus_t**3 * p0[1]
            + 3 * one_minus_t**2 * t * p1[1]
            + 3 * one_minus_t * t**2 * p2[1]
            + t**3 * p3[1]
        )
        pts.append((x, z))
    return pts


def generate_bowl_profile():
    """Generates the 2D cross-section profile of the deep serving bowl."""
    # Section 1: Inner bowl floor and curved wall
    sec1 = eval_cubic_bezier(
        (0.0, 0.06), (0.35, 0.06), (0.75, 0.20), (1.12, 0.58), 24
    )

    # Section 2: Wide rounded rim cap
    sec2 = eval_cubic_bezier(
        (1.12, 0.58), (1.18, 0.64), (1.21, 0.65), (1.20, 0.62), 12
    )

    # Section 3: Outer curved wall
    sec3 = eval_cubic_bezier(
        (1.20, 0.62), (1.14, 0.50), (0.78, 0.18), (0.46, 0.05), 24
    )

    # Section 4: Small foot ring (base)
    sec4 = eval_cubic_bezier(
        (0.46, 0.05), (0.44, 0.002), (0.40, 0.002), (0.38, 0.01), 10
    )

    # Section 5: Underneath base recess
    sec5 = eval_cubic_bezier(
        (0.38, 0.01), (0.35, 0.038), (0.15, 0.042), (0.0, 0.042), 12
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

    # Normalize base level so minimum Z is exactly 0.0
    min_z = min(p[1] for p in profile_pts)
    profile_pts = [(r, z - min_z) for (r, z) in profile_pts]

    return profile_pts


def create_interior_material():
    """Creates the deep blue-gray ceramic glaze material for the bowl interior."""
    mat = bpy.data.materials.new(name="Interior_BlueGray_Glaze")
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
        bsdf.inputs["Coat Weight"].default_value = 0.45
        if "Coat Roughness" in bsdf.inputs:
            bsdf.inputs["Coat Roughness"].default_value = 0.06

    tex_coord = nodes.new(type="ShaderNodeTexCoord")
    tex_coord.location = (-600, 0)

    noise = nodes.new(type="ShaderNodeTexNoise")
    noise.location = (-400, 0)
    noise.inputs["Scale"].default_value = 16.0
    noise.inputs["Detail"].default_value = 3.0
    noise.inputs["Roughness"].default_value = 0.5

    ramp = nodes.new(type="ShaderNodeValToRGB")
    ramp.location = (-200, 100)
    ramp.color_ramp.elements[0].position = 0.2
    ramp.color_ramp.elements[0].color = (0.025, 0.08, 0.15, 1.0)
    ramp.color_ramp.elements[1].position = 0.8
    ramp.color_ramp.elements[1].color = (0.065, 0.15, 0.23, 1.0)

    bump = nodes.new(type="ShaderNodeBump")
    bump.location = (-200, -150)
    bump.inputs["Strength"].default_value = 0.02
    bump.inputs["Distance"].default_value = 0.01

    links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    return mat


def create_exterior_material():
    """Creates the dark charcoal ceramic material for the bowl exterior."""
    mat = bpy.data.materials.new(name="Exterior_Dark_Ceramic")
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
    noise.inputs["Scale"].default_value = 32.0
    noise.inputs["Detail"].default_value = 4.0
    noise.inputs["Roughness"].default_value = 0.65

    ramp = nodes.new(type="ShaderNodeValToRGB")
    ramp.location = (-200, 100)
    ramp.color_ramp.elements[0].position = 0.1
    ramp.color_ramp.elements[0].color = (0.018, 0.020, 0.024, 1.0)
    ramp.color_ramp.elements[1].position = 0.9
    ramp.color_ramp.elements[1].color = (0.045, 0.048, 0.052, 1.0)

    bump = nodes.new(type="ShaderNodeBump")
    bump.location = (-200, -150)
    bump.inputs["Strength"].default_value = 0.05
    bump.inputs["Distance"].default_value = 0.005

    links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    return mat


def build_bowl_mesh(profile_pts, n_radial=64):
    """Revolves the 2D profile into a 3D bowl mesh and sets up materials."""
    bm = bmesh.new()
    num_pts = len(profile_pts)

    # Find maximum radius point (rim apex) to split interior/exterior materials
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

    # Create quad/triangle faces between profile rings
    for i in range(num_pts - 1):
        ringA = ring_verts[i]
        ringB = ring_verts[i + 1]

        # Material 0 = Interior Deep Blue-Gray, Material 1 = Exterior Dark
        mat_idx = 0 if i < max_r_idx else 1

        is_centerA = len(ringA) == 1
        is_centerB = len(ringB) == 1

        if is_centerA and not is_centerB:
            cA = ringA[0]
            for j in range(n_radial):
                j_next = (j + 1) % n_radial
                f = bm.faces.new((cA, ringB[j], ringB[j_next]))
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

    bmesh.ops.reorient_faces(bm, faces=bm.faces)
    bm.normal_update()

    mesh = bpy.data.meshes.new("DeepServingBowlMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("DeepServingBowl", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Assign materials
    mat_int = create_interior_material()
    mat_ext = create_exterior_material()
    obj.data.materials.append(mat_int)
    obj.data.materials.append(mat_ext)

    # Subdivision surface modifier for smooth ceramic curves
    subsurf = obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    return obj


def setup_camera_and_lighting():
    """Sets up an elevated three-quarter view camera and three-point studio lighting."""
    # Camera setup
    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = 65
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    bpy.context.collection.objects.link(cam_obj)

    # Elevated 3/4 perspective positioning
    cam_obj.location = (2.5, -2.5, 1.95)

    # Point camera toward bowl interior center
    target = mathutils.Vector((0.0, 0.0, 0.28))
    direction = target - cam_obj.location
    rot_quat = direction.to_track_quat("-Z", "Y")
    cam_obj.rotation_euler = rot_quat.to_euler()

    bpy.context.scene.camera = cam_obj

    # Studio Lighting Setup
    # Key Light (Main soft light showing interior color and rim)
    key_light = bpy.data.lights.new("KeyLight", type="AREA")
    key_light.energy = 300
    key_light.size = 1.8
    key_obj = bpy.data.objects.new("KeyLight", key_light)
    key_obj.location = (2.2, -1.8, 3.2)
    key_dir = target - key_obj.location
    key_obj.rotation_euler = key_dir.to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(key_obj)

    # Fill Light (Softer fill for outer wall shadow side)
    fill_light = bpy.data.lights.new("FillLight", type="AREA")
    fill_light.energy = 120
    fill_light.size = 2.5
    fill_obj = bpy.data.objects.new("FillLight", fill_light)
    fill_obj.location = (-2.8, -1.2, 2.0)
    fill_dir = target - fill_obj.location
    fill_obj.rotation_euler = fill_dir.to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(fill_obj)

    # Rim / Accent Light (Highlights rounded rim contour)
    rim_light = bpy.data.lights.new("RimLight", type="AREA")
    rim_light.energy = 180
    rim_light.size = 1.2
    rim_obj = bpy.data.objects.new("RimLight", rim_light)
    rim_obj.location = (-1.2, 2.8, 2.8)
    rim_dir = target - rim_obj.location
    rim_obj.rotation_euler = rim_dir.to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(rim_obj)


def main():
    clear_scene()
    profile_pts = generate_bowl_profile()
    bowl_obj = build_bowl_mesh(profile_pts, n_radial=64)
    setup_camera_and_lighting()

    # Re-select main object
    bpy.context.view_layer.objects.active = bowl_obj
    bowl_obj.select_set(True)


main()
