import bpy
import bmesh
import math
import random
from mathutils import Vector, Quaternion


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

    # Create nodes
    output_node = nodes.new(type='ShaderNodeOutputMaterial')
    output_node.location = (400, 0)

    bsdf_node = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf_node.location = (0, 0)

    attr_node = nodes.new(type='ShaderNodeAttribute')
    attr_node.attribute_name = "Color"
    attr_node.location = (-300, 0)

    # Set default BSDF properties
    if "Base Color" in bsdf_node.inputs:
        bsdf_node.inputs["Base Color"].default_value = (0.035, 0.14, 0.025, 1.0)
    if "Roughness" in bsdf_node.inputs:
        bsdf_node.inputs["Roughness"].default_value = 0.35
    if "Subsurface Weight" in bsdf_node.inputs:
        bsdf_node.inputs["Subsurface Weight"].default_value = 0.20
    elif "Subsurface" in bsdf_node.inputs:
        bsdf_node.inputs["Subsurface"].default_value = 0.20

    if "Subsurface Color" in bsdf_node.inputs:
        bsdf_node.inputs["Subsurface Color"].default_value = (0.08, 0.25, 0.04, 1.0)

    # Connect attribute to Base Color
    links.new(attr_node.outputs["Color"], bsdf_node.inputs["Base Color"])
    links.new(bsdf_node.outputs["BSDF"], output_node.inputs["Surface"])

    return mat


def get_blade_color(t, is_outer):
    """Return an (R, G, B, A) color tuple based on position along blade t [0..1]."""
    if t < 0.12:
        # Root sheath base (slightly lighter/yellowish green)
        factor = t / 0.12
        r = 0.11 * (1.0 - factor) + 0.03 * factor
        g = 0.20 * (1.0 - factor) + 0.14 * factor
        b = 0.04 * (1.0 - factor) + 0.02 * factor
    elif t > 0.82:
        # Tip (rich green to subtle dry tip on outer leaves)
        factor = (t - 0.82) / 0.18
        if is_outer:
            r = 0.03 * (1.0 - factor) + 0.12 * factor
            g = 0.14 * (1.0 - factor) + 0.13 * factor
            b = 0.02 * (1.0 - factor) + 0.03 * factor
        else:
            r = 0.03 * (1.0 - factor) + 0.05 * factor
            g = 0.14 * (1.0 - factor) + 0.17 * factor
            b = 0.02 * (1.0 - factor) + 0.025 * factor
    else:
        # Main body: deep dark forest green
        r, g, b = 0.03, 0.14, 0.022

    return (r, g, b, 1.0)


def generate_grass_blade(bm, color_layer, base_pos, dir_angle, tilt_angle, length,
                         width_max, curve_droop, twist_total, is_outer=False):
    """Generate a single curved grass blade with V-channel cross section in bmesh."""
    num_segments = 14

    points = []
    tangents = []
    widths = []
    keel_depths = []
    twists = []

    dir_h = Vector((math.cos(dir_angle), math.sin(dir_angle), 0.0))
    dir_v = Vector((0.0, 0.0, 1.0))
    init_dir = (dir_h * math.sin(tilt_angle) + dir_v * math.cos(tilt_angle)).normalized()

    curr_pos = base_pos.copy()
    curr_dir = init_dir.copy()
    step_len = length / num_segments

    # Precalculate blade trajectory spline points and parameters
    for i in range(num_segments + 1):
        t = i / num_segments

        points.append(curr_pos.copy())

        # Width profile: taper up at base, maintain body, taper to point at tip
        if t < 0.15:
            w = width_max * (0.5 + 0.5 * (t / 0.15))
        elif t < 0.7:
            w = width_max * (1.0 - 0.15 * ((t - 0.15) / 0.55))
        else:
            w = width_max * 0.85 * (1.0 - (t - 0.7) / 0.3) ** 1.4
            w = max(w, 0.0003)

        widths.append(w)
        keel_depths.append(w * 0.28)  # V-crease depth
        twists.append(twist_total * (t ** 1.2))

        # Vector deflection (droop under gravity and natural outward bending)
        droop_force = Vector((
            dir_h.x * curve_droop * (t ** 1.1),
            dir_h.y * curve_droop * (t ** 1.1),
            -curve_droop * (t ** 1.35)
        ))
        curr_dir = (curr_dir + droop_force * 0.14).normalized()
        tangents.append(curr_dir.copy())

        curr_pos += curr_dir * step_len

    # Build V-channel cross sections
    ring_verts = []
    for i in range(num_segments + 1):
        pos = points[i]
        T = tangents[i]
        w = widths[i]
        k = keel_depths[i]
        tw = twists[i]

        ref_up = Vector((0.0, 0.0, 1.0))
        if abs(T.z) > 0.95:
            ref_up = Vector((1.0, 0.0, 0.0))

        S = T.cross(ref_up).normalized()
        N = T.cross(S).normalized()

        rot_quat = Quaternion(T, tw)
        S_prime = rot_quat @ S
        N_prime = rot_quat @ N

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

    # Blade tip triangle closing
    tip_pt = points[-1] + tangents[-1] * (step_len * 0.4)
    bm_tip = bm.verts.new(tip_pt)
    r_last = ring_verts[-1]

    tip_col = get_blade_color(1.0, is_outer)
    f_tip1 = bm.faces.new((r_last[0], bm_tip, r_last[1]))
    f_tip2 = bm.faces.new((r_last[1], bm_tip, r_last[2]))

    for f in (f_tip1, f_tip2):
        for loop in f.loops:
            loop[color_layer] = tip_col


def generate_root_base(bm, color_layer):
    """Generate a central soil/root core at origin connecting the blade bases."""
    ico_res = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.045)
    verts = ico_res['verts']

    root_col = (0.05, 0.07, 0.03, 1.0)

    for v in verts:
        v.co.z = v.co.z * 0.35 - 0.008
        noise = math.sin(v.co.x * 40.0) * math.cos(v.co.y * 40.0) * 0.0025
        v.co.z += noise

    for face in bm.faces:
        if any(v in verts for v in face.verts):
            for loop in face.loops:
                loop[color_layer] = root_col


def build_grass_tuft():
    """Build the complete grass tuft clump geometry."""
    clear_scene()
    random.seed(101)  # Fixed seed for deterministic high-quality output

    bm = bmesh.new()
    color_layer = bm.loops.layers.color.new("Color")

    generate_root_base(bm, color_layer)

    # Layer 1: Inner upright shoots (young growth center)
    num_inner = 45
    for _ in range(num_inner):
        r = random.uniform(0.001, 0.022)
        angle = random.uniform(0.0, 2.0 * math.pi)
        base_pos = Vector((r * math.cos(angle), r * math.sin(angle), random.uniform(-0.003, 0.008)))

        tilt = math.radians(random.uniform(6.0, 24.0))
        length = random.uniform(0.14, 0.24)
        width = random.uniform(0.0035, 0.0055)
        droop = random.uniform(0.15, 0.35)
        twist = random.uniform(-0.4, 0.4)

        generate_grass_blade(bm, color_layer, base_pos, angle, tilt, length, width, droop, twist, is_outer=False)

    # Layer 2: Main body arching blades
    num_main = 90
    for _ in range(num_main):
        r = random.uniform(0.015, 0.052)
        angle = random.uniform(0.0, 2.0 * math.pi)
        base_pos = Vector((r * math.cos(angle), r * math.sin(angle), random.uniform(-0.005, 0.005)))

        tilt = math.radians(random.uniform(22.0, 52.0))
        length = random.uniform(0.24, 0.38)
        width = random.uniform(0.005, 0.008)
        droop = random.uniform(0.45, 0.85)
        twist = random.uniform(-0.85, 0.85)

        generate_grass_blade(bm, color_layer, base_pos, angle, tilt, length, width, droop, twist, is_outer=False)

    # Layer 3: Outer sweeping/drooping blades
    num_outer = 55
    for _ in range(num_outer):
        r = random.uniform(0.038, 0.075)
        angle = random.uniform(0.0, 2.0 * math.pi)
        base_pos = Vector((r * math.cos(angle), r * math.sin(angle), random.uniform(-0.008, 0.002)))

        tilt = math.radians(random.uniform(48.0, 78.0))
        length = random.uniform(0.18, 0.33)
        width = random.uniform(0.0055, 0.009)
        droop = random.uniform(0.85, 1.45)
        twist = random.uniform(-1.2, 1.2)

        generate_grass_blade(bm, color_layer, base_pos, angle, tilt, length, width, droop, twist, is_outer=True)

    # Layer 4: Short basal sheath leaves (wrapping around the lower base)
    num_sheath = 25
    for _ in range(num_sheath):
        r = random.uniform(0.02, 0.065)
        angle = random.uniform(0.0, 2.0 * math.pi)
        base_pos = Vector((r * math.cos(angle), r * math.sin(angle), random.uniform(-0.01, 0.002)))

        tilt = math.radians(random.uniform(40.0, 70.0))
        length = random.uniform(0.05, 0.10)
        width = random.uniform(0.007, 0.012)
        droop = random.uniform(0.3, 0.6)
        twist = random.uniform(-0.3, 0.3)

        generate_grass_blade(bm, color_layer, base_pos, angle, tilt, length, width, droop, twist, is_outer=True)

    # Finalize Mesh and Object
    mesh = bpy.data.meshes.new("GrassTuftMesh")
    bm.to_mesh(mesh)
    bm.free()

    # Enable Smooth Shading across all polygon faces
    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new("GrassTuft", mesh)
    bpy.context.collection.objects.link(obj)

    # Add Modifiers for physical realism
    solid_mod = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid_mod.thickness = 0.0004
    solid_mod.use_even_offset = True

    subsurf_mod = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf_mod.levels = 1
    subsurf_mod.render_levels = 1

    # Assign Material
    material = create_grass_material()
    obj.data.materials.append(material)

    # Set as active selected object
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


build_grass_tuft()