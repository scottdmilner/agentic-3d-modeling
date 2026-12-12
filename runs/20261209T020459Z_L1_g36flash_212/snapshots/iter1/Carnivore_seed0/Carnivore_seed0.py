import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

def set_safe_attr(obj, attr, value):
    if hasattr(obj, attr):
        try:
            setattr(obj, attr, value)
        except Exception:
            pass

def create_claw_material():
    mat = bpy.data.materials.new(name="ClawMaterial")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        if 'Base Color' in bsdf.inputs:
            bsdf.inputs['Base Color'].default_value = (0.04, 0.04, 0.04, 1.0)
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.2
    return mat

def create_eye_material():
    mat = bpy.data.materials.new(name="EyeMaterial")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        if 'Base Color' in bsdf.inputs:
            bsdf.inputs['Base Color'].default_value = (0.92, 0.60, 0.05, 1.0)
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.05
    return mat

def create_nose_material():
    mat = bpy.data.materials.new(name="NoseMaterial")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        if 'Base Color' in bsdf.inputs:
            bsdf.inputs['Base Color'].default_value = (0.15, 0.08, 0.08, 1.0)
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.5
    return mat

def create_tiger_material():
    mat = bpy.data.materials.new(name="TigerFurMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out_node = nodes.new('ShaderNodeOutputMaterial')
    out_node.location = (1000, 0)

    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.location = (750, 0)
    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.75
    links.new(bsdf.outputs['BSDF'], out_node.inputs['Surface'])

    tex_coord = nodes.new('ShaderNodeTexCoord')
    tex_coord.location = (-1000, 0)

    sep_xyz = nodes.new('ShaderNodeSeparateXYZ')
    sep_xyz.location = (-750, 200)
    links.new(tex_coord.outputs['Object'], sep_xyz.inputs['Vector'])

    mapping = nodes.new('ShaderNodeMapping')
    mapping.location = (-750, -150)
    set_safe_attr(mapping.inputs['Scale'], 'default_value', (1.2, 8.0, 2.5))
    links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])

    noise = nodes.new('ShaderNodeTexNoise')
    noise.location = (-550, -150)
    if 'Scale' in noise.inputs:
        noise.inputs['Scale'].default_value = 3.5
    if 'Detail' in noise.inputs:
        noise.inputs['Detail'].default_value = 3.0
    if 'Distortion' in noise.inputs:
        noise.inputs['Distortion'].default_value = 1.5
    links.new(mapping.outputs['Vector'], noise.inputs['Vector'])

    wave = nodes.new('ShaderNodeTexWave')
    wave.location = (-350, -150)
    wave.wave_type = 'RINGS'
    wave.bands_direction = 'Y'
    if 'Scale' in wave.inputs:
        wave.inputs['Scale'].default_value = 4.5
    if 'Distortion' in wave.inputs:
        wave.inputs['Distortion'].default_value = 2.2
    if 'Detail' in wave.inputs:
        wave.inputs['Detail'].default_value = 2.0
    links.new(noise.outputs['Color'], wave.inputs['Vector'])

    ramp_stripes = nodes.new('ShaderNodeValToRGB')
    ramp_stripes.location = (-150, -150)
    ramp_stripes.color_ramp.elements[0].position = 0.45
    ramp_stripes.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp_stripes.color_ramp.elements[1].position = 0.55
    ramp_stripes.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    links.new(wave.outputs['Color'], ramp_stripes.inputs['Fac'])

    ramp_belly = nodes.new('ShaderNodeValToRGB')
    ramp_belly.location = (-450, 200)
    ramp_belly.color_ramp.elements[0].position = 0.30
    ramp_belly.color_ramp.elements[0].color = (0.95, 0.92, 0.86, 1.0)
    ramp_belly.color_ramp.elements[1].position = 0.48
    ramp_belly.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    links.new(sep_xyz.outputs['Z'], ramp_belly.inputs['Fac'])

    try:
        mix_base = nodes.new('ShaderNodeMixRGB')
        mix_base.blend_type = 'MIX'
        mix_base.location = (150, 150)
        mix_base.inputs['Color1'].default_value = (0.85, 0.28, 0.04, 1.0)
        mix_base.inputs['Color2'].default_value = (0.95, 0.92, 0.86, 1.0)
        links.new(ramp_belly.outputs['Color'], mix_base.inputs['Fac'])
        out_base_col = mix_base.outputs['Color']
    except Exception:
        mix_base = nodes.new('ShaderNodeMix')
        mix_base.data_type = 'RGBA'
        mix_base.blend_type = 'MIX'
        mix_base.location = (150, 150)
        mix_base.inputs['A'].default_value = (0.85, 0.28, 0.04, 1.0)
        mix_base.inputs['B'].default_value = (0.95, 0.92, 0.86, 1.0)
        links.new(ramp_belly.outputs['Color'], mix_base.inputs['Factor'])
        out_base_col = mix_base.outputs['Result']

    try:
        mix_stripes = nodes.new('ShaderNodeMixRGB')
        mix_stripes.blend_type = 'MIX'
        mix_stripes.location = (450, 0)
        mix_stripes.inputs['Color2'].default_value = (0.015, 0.015, 0.015, 1.0)
        links.new(out_base_col, mix_stripes.inputs['Color1'])
        links.new(ramp_stripes.outputs['Color'], mix_stripes.inputs['Fac'])
        out_final_col = mix_stripes.outputs['Color']
    except Exception:
        mix_stripes = nodes.new('ShaderNodeMix')
        mix_stripes.data_type = 'RGBA'
        mix_stripes.blend_type = 'MIX'
        mix_stripes.location = (450, 0)
        mix_stripes.inputs['B'].default_value = (0.015, 0.015, 0.015, 1.0)
        links.new(out_base_col, mix_stripes.inputs['A'])
        links.new(ramp_stripes.outputs['Color'], mix_stripes.inputs['Factor'])
        out_final_col = mix_stripes.outputs['Result']

    if 'Base Color' in bsdf.inputs:
        links.new(out_final_col, bsdf.inputs['Base Color'])

    return mat

def generate_ring_verts(bm, y, z_center, width_x, height_z, top_hump=0.0, bottom_depth=0.0, cheek_flare=0.0, jaw_tuck=0.0, count=16):
    verts = []
    for i in range(count):
        a = math.pi / 2.0 - 2.0 * math.pi * i / count
        ca = math.cos(a)
        sa = math.sin(a)

        rx = width_x
        rz = height_z

        if sa > 0:
            rz += top_hump * (sa ** 2)
        if sa < 0:
            rz += bottom_depth * ((-sa) ** 1.5)
        if cheek_flare > 0:
            side_factor = (1.0 - abs(sa)) ** 2
            rx += cheek_flare * side_factor
        if jaw_tuck > 0 and sa < -0.2:
            rx *= (1.0 - jaw_tuck * (-sa))

        vx = ca * rx
        vz = z_center + sa * rz
        v = bm.verts.new((vx, y, vz))
        verts.append(v)
    return verts

def generate_limb_ring(bm, center, rx, ry, tilt_x=0.0, count=10):
    verts = []
    cos_t = math.cos(tilt_x)
    sin_t = math.sin(tilt_x)
    for i in range(count):
        angle = 2.0 * math.pi * i / count
        dx = math.cos(angle) * rx
        dy_raw = math.sin(angle) * ry
        dy = dy_raw * cos_t
        dz = dy_raw * sin_t
        v = bm.verts.new((center.x + dx, center.y + dy, center.z + dz))
        verts.append(v)
    return verts

def build_feline_ear(bm, side_sign):
    # Cupped 3D ear structure attached to skull
    b0 = bm.verts.new((side_sign * 0.08, 0.77, 0.73))   # Inner front
    b1 = bm.verts.new((side_sign * 0.16, 0.75, 0.72))   # Outer front
    b2 = bm.verts.new((side_sign * 0.15, 0.69, 0.72))   # Outer back
    b3 = bm.verts.new((side_sign * 0.07, 0.71, 0.73))   # Inner back

    m0 = bm.verts.new((side_sign * 0.09, 0.78, 0.82))   # Inner mid front
    m1 = bm.verts.new((side_sign * 0.17, 0.76, 0.81))   # Outer mid front
    m2 = bm.verts.new((side_sign * 0.15, 0.71, 0.81))   # Outer mid back
    m3 = bm.verts.new((side_sign * 0.08, 0.73, 0.82))   # Inner mid back

    tip = bm.verts.new((side_sign * 0.14, 0.74, 0.90))

    bm.faces.new((b0, b1, m1, m0))
    bm.faces.new((b1, b2, m2, m1))
    bm.faces.new((b2, b3, m3, m2))
    bm.faces.new((b3, b0, m0, m3))

    bm.faces.new((m0, m1, tip))
    bm.faces.new((m1, m2, tip))
    bm.faces.new((m2, m3, tip))
    bm.faces.new((m3, m0, tip))

def build_tiger():
    clear_scene()

    bm = bmesh.new()

    # Define main body cross-sections with realistic big-cat anatomy:
    # Sculpts broad skull, zygomatic cheeks, defined jaws, deep ribcage, shoulder blades, flank tuck, muscular hips
    torso_stations = [
        # (Y, Z, WidthX, HeightZ, top_hump, bottom_depth, cheek_flare, jaw_tuck)
        (1.35, 0.62, 0.050, 0.045, 0.00, 0.00, 0.000, 0.00), # Snout Tip
        (1.23, 0.62, 0.092, 0.075, 0.00, 0.01, 0.020, 0.05), # Whisker Pads / Muzzle
        (1.09, 0.64, 0.118, 0.095, 0.01, 0.02, 0.025, 0.18), # Rear Muzzle / Jaws
        (0.93, 0.68, 0.165, 0.125, 0.03, 0.02, 0.050, 0.10), # Eyebrow / Zygomatic Cheeks
        (0.77, 0.71, 0.148, 0.135, 0.01, 0.01, 0.010, 0.00), # Cranium / Back Head
        (0.61, 0.67, 0.155, 0.150, 0.01, 0.03, 0.000, 0.00), # Upper Neck
        (0.45, 0.66, 0.190, 0.190, 0.02, 0.06, 0.000, 0.00), # Base of Neck / Shoulders start
        (0.28, 0.67, 0.235, 0.220, 0.09, 0.09, 0.020, 0.00), # Withers / Prominent Shoulder Blades
        (0.04, 0.61, 0.245, 0.230, 0.03, 0.11, 0.010, 0.00), # Deep Muscular Ribcage
        (-0.20, 0.58, 0.205, 0.200, 0.01, 0.04, 0.000, 0.00), # Spine Curve Dip
        (-0.44, 0.59, 0.185, 0.190, 0.00, 0.01, 0.000, 0.12), # Tucked Flank / Waist
        (-0.66, 0.61, 0.225, 0.210, 0.05, 0.02, 0.035, 0.00), # Muscular Hindquarters / Hips
        (-0.84, 0.56, 0.130, 0.130, 0.01, 0.00, 0.000, 0.00), # Rump / Croup
        (-1.02, 0.44, 0.068, 0.068, 0.00, 0.00, 0.000, 0.00), # Tail 1
        (-1.22, 0.32, 0.052, 0.052, 0.00, 0.00, 0.000, 0.00), # Tail 2
        (-1.40, 0.26, 0.040, 0.040, 0.00, 0.00, 0.000, 0.00), # Tail 3
        (-1.55, 0.35, 0.026, 0.026, 0.00, 0.00, 0.000, 0.00), # Curved Tail Tip
    ]

    segments_count = 16
    prev_ring = None
    all_body_rings = []

    for y, z, wx, hz, th, bd, cf, jt in torso_stations:
        ring = generate_ring_verts(bm, y, z, wx, hz, th, bd, cf, jt, count=segments_count)
        all_body_rings.append(ring)
        if prev_ring:
            for i in range(segments_count):
                i_next = (i + 1) % segments_count
                bm.faces.new((prev_ring[i], prev_ring[i_next], ring[i_next], ring[i]))
        prev_ring = ring

    bm.faces.new(all_body_rings[0])
    bm.faces.new(reversed(all_body_rings[-1]))

    # Sculpt Cupped Feline Ears
    build_feline_ear(bm, side_sign=1.0)
    build_feline_ear(bm, side_sign=-1.0)

    # Anatomical Leg Joint Pipelines (Front & Rear Legs with realistic bends)
    # Front Leg: Scapula -> Shoulder Joint -> Elbow (angled back) -> Forearm -> Wrist -> Metacarpus -> Paw Base
    front_leg_left = [
        (Vector((0.22, 0.28, 0.68)), 0.120, 0.140, 0.0),
        (Vector((0.24, 0.36, 0.52)), 0.100, 0.110, math.radians(-15)),
        (Vector((0.25, 0.22, 0.36)), 0.085, 0.090, math.radians(25)),   # Elbow
        (Vector((0.24, 0.26, 0.24)), 0.075, 0.080, math.radians(-10)),
        (Vector((0.22, 0.32, 0.14)), 0.065, 0.065, math.radians(-20)),  # Carpus / Wrist
        (Vector((0.22, 0.35, 0.06)), 0.060, 0.060, math.radians(0)),
        (Vector((0.22, 0.37, 0.02)), 0.085, 0.085, math.radians(0)),
    ]

    # Rear Leg: Hip -> Thigh (angled forward) -> Stifle/Knee (forward) -> Calf -> Hock Joint (angled high back) -> Rear Cannon -> Paw Base
    rear_leg_left = [
        (Vector((0.20, -0.66, 0.61)), 0.140, 0.150, 0.0),
        (Vector((0.25, -0.48, 0.45)), 0.120, 0.135, math.radians(30)),  # Thigh Muscle
        (Vector((0.26, -0.40, 0.34)), 0.090, 0.095, math.radians(-25)), # Knee / Stifle
        (Vector((0.24, -0.56, 0.27)), 0.080, 0.085, math.radians(20)),  # Calf
        (Vector((0.22, -0.72, 0.20)), 0.062, 0.068, math.radians(-30)), # Hock / Ankle
        (Vector((0.21, -0.63, 0.08)), 0.055, 0.058, math.radians(15)),
        (Vector((0.21, -0.58, 0.02)), 0.080, 0.080, math.radians(0)),
    ]

    leg_seg_count = 10
    paw_info = [] # (center_pos, is_front, side_sign)

    for leg_def, is_front, side_sign in [
        (front_leg_left, True, 1.0),
        ([(Vector((-c[0].x, c[0].y, c[0].z)), c[1], c[2], c[3]) for c in front_leg_left], True, -1.0),
        (rear_leg_left, False, 1.0),
        ([(Vector((-c[0].x, c[0].y, c[0].z)), c[1], c[2], c[3]) for c in rear_leg_left], False, -1.0),
    ]:
        prev_leg_ring = None
        for center, rx, ry, tilt_x in leg_def:
            lring = generate_limb_ring(bm, center, rx, ry, tilt_x, count=leg_seg_count)
            if prev_leg_ring:
                for i in range(leg_seg_count):
                    i_next = (i + 1) % leg_seg_count
                    bm.faces.new((prev_leg_ring[i], prev_leg_ring[i_next], lring[i_next], lring[i]))
            prev_leg_ring = lring

        bm.faces.new(reversed(prev_leg_ring))
        paw_info.append((leg_def[-1][0], is_front, side_sign))

    # Add 4-toed Feline Digital Toe Bulges to each paw
    for paw_center, is_front, side_sign in paw_info:
        pw = 0.055 if is_front else 0.048
        pl = 0.065 if is_front else 0.055

        toes_rel = [
            (-side_sign * pw * 0.75, pl * 0.55, -0.01),
            (-side_sign * pw * 0.25, pl * 0.95, -0.01),
            (side_sign * pw * 0.25, pl * 0.95, -0.01),
            (side_sign * pw * 0.75, pl * 0.55, -0.01),
        ]

        for dx, dy, dz in toes_rel:
            toe_loc = Vector((paw_center.x + dx, paw_center.y + dy, paw_center.z + dz))
            bmesh.ops.create_icosphere(
                bm,
                subdivisions=2,
                radius=0.024 if is_front else 0.021,
                matrix=Matrix.Translation(toe_loc)
            )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("TigerBodyMesh")
    bm.to_mesh(mesh)
    bm.free()

    body_obj = bpy.data.objects.new("TigerBody", mesh)
    bpy.context.collection.objects.link(body_obj)
    bpy.context.view_layer.objects.active = body_obj
    body_obj.select_set(True)

    for poly in mesh.polygons:
        poly.use_smooth = True

    subsurf = body_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Detailed Curved Claws
    claw_mesh = bpy.data.meshes.new("ClawMesh")
    claw_bm = bmesh.new()
    bmesh.ops.create_cone(
        claw_bm,
        cap_ends=True,
        segments=8,
        radius1=0.009,
        radius2=0.001,
        depth=0.040
    )
    for v in claw_bm.verts:
        factor = (v.co.z + 0.020) / 0.040
        v.co.y += factor * factor * 0.018
        v.co.z -= factor * factor * 0.012

    claw_bm.to_mesh(claw_mesh)
    claw_bm.free()

    claw_material = create_claw_material()

    for paw_center, is_front, side_sign in paw_info:
        pw = 0.055 if is_front else 0.048
        pl = 0.065 if is_front else 0.055

        toes_rel = [
            (-side_sign * pw * 0.75, pl * 0.70, -0.012),
            (-side_sign * pw * 0.25, pl * 1.15, -0.012),
            (side_sign * pw * 0.25, pl * 1.15, -0.012),
            (side_sign * pw * 0.75, pl * 0.70, -0.012),
        ]

        for dx, dy, dz in toes_rel:
            claw_obj = bpy.data.objects.new("Claw", claw_mesh)
            bpy.context.collection.objects.link(claw_obj)
            claw_x = paw_center.x + dx
            claw_y = paw_center.y + dy
            claw_z = paw_center.z + dz
            claw_obj.location = Vector((claw_x, claw_y, claw_z))
            claw_obj.rotation_euler = Euler((math.radians(75), 0, math.radians(12 * side_sign)), 'XYZ')
            claw_obj.data.materials.append(claw_material)

    # Eyeballs recessed into orbital sockets
    eye_material = create_eye_material()
    eye_mesh = bpy.data.meshes.new("EyeMesh")
    eye_bm = bmesh.new()
    bmesh.ops.create_uvsphere(eye_bm, u_segments=16, v_segments=16, radius=0.028)
    eye_bm.to_mesh(eye_mesh)
    eye_bm.free()

    for eye_x in [0.095, -0.095]:
        eye_obj = bpy.data.objects.new("TigerEye", eye_mesh)
        bpy.context.collection.objects.link(eye_obj)
        eye_obj.location = Vector((eye_x, 0.94, 0.67))
        eye_obj.rotation_euler = Euler((math.radians(12), 0, 0), 'XYZ')
        eye_obj.data.materials.append(eye_material)

    # Protruding Feline Nose Pad
    nose_material = create_nose_material()
    nose_mesh = bpy.data.meshes.new("NoseMesh")
    nose_bm = bmesh.new()
    bmesh.ops.create_cone(
        nose_bm,
        cap_ends=True,
        segments=8,
        radius1=0.026,
        radius2=0.008,
        depth=0.025
    )
    nose_bm.to_mesh(nose_mesh)
    nose_bm.free()

    nose_obj = bpy.data.objects.new("TigerNose", nose_mesh)
    bpy.context.collection.objects.link(nose_obj)
    nose_obj.location = Vector((0.0, 1.355, 0.625))
    nose_obj.rotation_euler = Euler((math.radians(-70), 0, 0), 'XYZ')
    nose_obj.data.materials.append(nose_material)

    # Materials & Particle Hair System setup
    tiger_mat = create_tiger_material()
    body_obj.data.materials.append(tiger_mat)

    fur_mod = body_obj.modifiers.new(name="TigerFur", type='PARTICLE_SYSTEM')
    if body_obj.particle_systems:
        psys = body_obj.particle_systems[-1]
        pset = psys.settings

        set_safe_attr(pset, 'type', 'HAIR')
        set_safe_attr(pset, 'count', 6000)
        set_safe_attr(pset, 'hair_step', 4)
        set_safe_attr(pset, 'hair_length', 0.045)
        set_safe_attr(pset, 'child_type', 'INTERPOLATED')
        set_safe_attr(pset, 'rendered_child_count', 8)
        set_safe_attr(pset, 'display_child_count', 4)
        set_safe_attr(pset, 'child_nbr', 4)
        set_safe_attr(pset, 'clump_factor', 0.15)
        set_safe_attr(pset, 'clump_shape', 0.4)
        set_safe_attr(pset, 'rough_uniform', 0.012)
        set_safe_attr(pset, 'rough_endpoint', 0.018)
        set_safe_attr(pset, 'rough_random', 0.008)

if __name__ == "__main__":
    build_tiger()