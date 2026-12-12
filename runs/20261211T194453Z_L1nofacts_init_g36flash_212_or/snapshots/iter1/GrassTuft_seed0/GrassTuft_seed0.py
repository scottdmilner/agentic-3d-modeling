import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix


def clear_scene():
    """Remove all default objects, meshes, and materials from the scene."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')

    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)


def create_grass_material():
    """Create a dark green procedural material with vertex color support."""
    mat = bpy.data.materials.new(name="DarkGrassMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    nodes.clear()

    output_node = nodes.new(type='ShaderNodeOutputMaterial')
    output_node.location = (400, 0)

    bsdf_node = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf_node.location = (0, 0)

    attr_node = nodes.new(type='ShaderNodeAttribute')
    attr_node.attribute_name = "Color"
    attr_node.location = (-300, 0)

    if "Base Color" in bsdf_node.inputs:
        bsdf_node.inputs["Base Color"].default_value = (0.025, 0.10, 0.02, 1.0)
    if "Roughness" in bsdf_node.inputs:
        bsdf_node.inputs["Roughness"].default_value = 0.35
    if "Subsurface Weight" in bsdf_node.inputs:
        bsdf_node.inputs["Subsurface Weight"].default_value = 0.15
    elif "Subsurface" in bsdf_node.inputs:
        bsdf_node.inputs["Subsurface"].default_value = 0.15

    if "Subsurface Color" in bsdf_node.inputs:
        bsdf_node.inputs["Subsurface Color"].default_value = (0.05, 0.20, 0.03, 1.0)

    links.new(attr_node.outputs["Color"], bsdf_node.inputs["Base Color"])
    links.new(bsdf_node.outputs["BSDF"], output_node.inputs["Surface"])

    return mat


def get_blade_color(t, is_outer):
    """Return an (R, G, B, A) color tuple based on position along blade t [0..1]."""
    if t < 0.12:
        factor = t / 0.12
        r = 0.08 * (1.0 - factor) + 0.02 * factor
        g = 0.18 * (1.0 - factor) + 0.10 * factor
        b = 0.03 * (1.0 - factor) + 0.015 * factor
    elif t > 0.85:
        factor = (t - 0.85) / 0.15
        if is_outer:
            r = 0.02 * (1.0 - factor) + 0.10 * factor
            g = 0.10 * (1.0 - factor) + 0.11 * factor
            b = 0.015 * (1.0 - factor) + 0.025 * factor
        else:
            r = 0.02 * (1.0 - factor) + 0.04 * factor
            g = 0.10 * (1.0 - factor) + 0.14 * factor
            b = 0.015 * (1.0 - factor) + 0.02 * factor
    else:
        r, g, b = 0.02, 0.10, 0.015

    return (r, g, b, 1.0)


def generate_grass_blade(bm, color_layer, base_pos, dir_angle, tilt_start, tilt_end,
                         length, width_max, twist_total, is_outer=False):
    """Generate a single curved grass blade with V-channel cross section."""
    num_segments = 14

    positions = []
    tangents = []
    widths = []

    dir_h = Vector((math.cos(dir_angle), math.sin(dir_angle), 0.0))
    dir_v = Vector((0.0, 0.0, 1.0))

    curr_pos = base_pos.copy()
    step_len = length / num_segments

    # Calculate spine curve trajectory
    for i in range(num_segments + 1):
        t = i / num_segments

        tilt = tilt_start + (tilt_end - tilt_start) * (t ** 1.35)
        D = (dir_h * math.sin(tilt) + dir_v * math.cos(tilt)).normalized()

        positions.append(curr_pos.copy())
        tangents.append(D.copy())

        # Width profile along length
        if t < 0.12:
            w = width_max * (0.4 + 0.6 * (t / 0.12))
        elif t < 0.65:
            w = width_max * (1.0 - 0.2 * ((t - 0.12) / 0.53))
        else:
            w = width_max * 0.8 * (1.0 - (t - 0.65) / 0.35) ** 1.5
            w = max(w, 0.0002)

        widths.append(w)
        curr_pos += D * step_len

    # Generate V-channel cross sections
    ring_verts = []

    for i in range(num_segments + 1):
        t = i / num_segments
        pos = positions[i]
        T = tangents[i]
        w = widths[i]
        k = w * 0.26  # Keel depth
        tw = twist_total * (t ** 1.1)

        up = Vector((0.0, 0.0, 1.0))
        if abs(T.z) > 0.92:
            up = Vector((1.0, 0.0, 0.0))

        S = T.cross(up).normalized()
        N = T.cross(S).normalized()

        rot_mat = Matrix.Rotation(tw, 3, T)
        S_prime = rot_mat @ S
        N_prime = rot_mat @ N

        v_left = pos - S_prime * (w * 0.5)
        v_mid = pos - N_prime * k
        v_right = pos + S_prime * (w * 0.5)

        bm_vl = bm.verts.new(v_left)
        bm_vm = bm.verts.new(v_mid)
        bm_vr = bm.verts.new(v_right)

        ring_verts.append((bm_vl, bm_vm, bm_vr))

    # Connect rings into quad faces
    for i in range(num_segments):
        r0 = ring_verts[i]
        r1 = ring_verts[i + 1]

        t_mid = (i + 0.5) / num_segments
        face_col = get_blade_color(t_mid, is_outer)

        f1 = bm.faces.new((r0[0], r1[0], r1[1], r0[1]))
        f2 = bm.faces.new((r0[1], r1[1], r1[2], r0[2]))

        for f in (f1, f2):
            for loop in f.loops:
                loop[color_layer] = face_col

    # Tip closure faces
    tip_pt = positions[-1] + tangents[-1] * (step_len * 0.5)
    bm_tip = bm.verts.new(tip_pt)
    r_last = ring_verts[-1]

    tip_col = get_blade_color(1.0, is_outer)
    f_tip1 = bm.faces.new((r_last[0], bm_tip, r_last[1]))
    f_tip2 = bm.faces.new((r_last[1], bm_tip, r_last[2]))

    for f in (f_tip1, f_tip2):
        for loop in f.loops:
            loop[color_layer] = tip_col


def generate_root_base(bm, color_layer):
    """Generate a central soil/root crown at origin connecting blade bases."""
    ico_res = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.045)
    verts = ico_res['verts']
    root_col = (0.04, 0.06, 0.025, 1.0)

    for v in verts:
        v.co.z = v.co.z * 0.30 - 0.008
        noise = math.sin(v.co.x * 35.0) * math.cos(v.co.y * 35.0) * 0.002
        v.co.z += noise

    for face in bm.faces:
        if any(v in verts for v in face.verts):
            for loop in face.loops:
                loop[color_layer] = root_col


def build_grass_tuft():
    """Build the complete grass tuft clump geometry."""
    clear_scene()
    random.seed(101)

    bm = bmesh.new()
    color_layer = bm.loops.layers.color.new("Color")

    generate_root_base(bm, color_layer)

    # Layer 1: Inner upright shoots (young central growth)
    num_inner = 45
    for _ in range(num_inner):
        r = random.uniform(0.001, 0.020)
        angle = random.uniform(0.0, 2.0 * math.pi)
        base_pos = Vector((r * math.cos(angle), r * math.sin(angle), random.uniform(-0.002, 0.006)))

        tilt_start = math.radians(random.uniform(4.0, 15.0))
        tilt_end = math.radians(random.uniform(30.0, 52.0))
        length = random.uniform(0.14, 0.24)
        width = random.uniform(0.0035, 0.0055)
        twist = random.uniform(-0.4, 0.4)

        generate_grass_blade(bm, color_layer, base_pos, angle, tilt_start, tilt_end,
                             length, width, twist, is_outer=False)

    # Layer 2: Main body arching blades
    num_main = 95
    for _ in range(num_main):
        r = random.uniform(0.012, 0.050)
        angle = random.uniform(0.0, 2.0 * math.pi)
        base_pos = Vector((r * math.cos(angle), r * math.sin(angle), random.uniform(-0.005, 0.004)))

        tilt_start = math.radians(random.uniform(15.0, 32.0))
        tilt_end = math.radians(random.uniform(65.0, 95.0))
        length = random.uniform(0.24, 0.38)
        width = random.uniform(0.005, 0.008)
        twist = random.uniform(-0.85, 0.85)

        generate_grass_blade(bm, color_layer, base_pos, angle, tilt_start, tilt_end,
                             length, width, twist, is_outer=False)

    # Layer 3: Outer sweeping/drooping blades
    num_outer = 60
    for _ in range(num_outer):
        r = random.uniform(0.035, 0.072)
        angle = random.uniform(0.0, 2.0 * math.pi)
        base_pos = Vector((r * math.cos(angle), r * math.sin(angle), random.uniform(-0.008, 0.002)))

        tilt_start = math.radians(random.uniform(35.0, 55.0))
        tilt_end = math.radians(random.uniform(95.0, 125.0))
        length = random.uniform(0.18, 0.32)
        width = random.uniform(0.0055, 0.009)
        twist = random.uniform(-1.2, 1.2)

        generate_grass_blade(bm, color_layer, base_pos, angle, tilt_start, tilt_end,
                             length, width, twist, is_outer=True)

    # Layer 4: Short basal sheath leaves wrapping lower base
    num_sheath = 30
    for _ in range(num_sheath):
        r = random.uniform(0.018, 0.060)
        angle = random.uniform(0.0, 2.0 * math.pi)
        base_pos = Vector((r * math.cos(angle), r * math.sin(angle), random.uniform(-0.01, 0.001)))

        tilt_start = math.radians(random.uniform(40.0, 65.0))
        tilt_end = math.radians(random.uniform(70.0, 105.0))
        length = random.uniform(0.05, 0.11)
        width = random.uniform(0.007, 0.012)
        twist = random.uniform(-0.3, 0.3)

        generate_grass_blade(bm, color_layer, base_pos, angle, tilt_start, tilt_end,
                             length, width, twist, is_outer=True)

    # Finalize Mesh and Object
    mesh = bpy.data.meshes.new("GrassTuftMesh")
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new("GrassTuft", mesh)
    bpy.context.collection.objects.link(obj)

    # Modifiers for physical volume & smoothing
    solid_mod = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid_mod.thickness = 0.0003
    solid_mod.use_even_offset = True

    subsurf_mod = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf_mod.levels = 1
    subsurf_mod.render_levels = 1

    # Material assignment
    material = create_grass_material()
    obj.data.materials.append(material)

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


build_grass_tuft()
