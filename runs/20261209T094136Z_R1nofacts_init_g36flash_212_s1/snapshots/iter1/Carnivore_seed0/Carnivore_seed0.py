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
            bsdf.inputs['Base Color'].default_value = (0.05, 0.05, 0.05, 1.0)
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.25
    return mat

def create_eye_material():
    mat = bpy.data.materials.new(name="EyeMaterial")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        if 'Base Color' in bsdf.inputs:
            bsdf.inputs['Base Color'].default_value = (0.92, 0.65, 0.08, 1.0)
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.1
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
        bsdf.inputs['Roughness'].default_value = 0.8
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
    ramp_belly.color_ramp.elements[0].position = 0.32
    ramp_belly.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
    ramp_belly.color_ramp.elements[1].position = 0.50
    ramp_belly.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    links.new(sep_xyz.outputs['Z'], ramp_belly.inputs['Fac'])

    try:
        mix_base = nodes.new('ShaderNodeMixRGB')
        mix_base.blend_type = 'MIX'
        mix_base.location = (150, 150)
        mix_base.inputs['Color1'].default_value = (0.88, 0.30, 0.05, 1.0)
        mix_base.inputs['Color2'].default_value = (0.94, 0.90, 0.82, 1.0)
        links.new(ramp_belly.outputs['Color'], mix_base.inputs['Fac'])
        out_base_col = mix_base.outputs['Color']
    except Exception:
        mix_base = nodes.new('ShaderNodeMix')
        mix_base.data_type = 'RGBA'
        mix_base.blend_type = 'MIX'
        mix_base.location = (150, 150)
        mix_base.inputs['A'].default_value = (0.88, 0.30, 0.05, 1.0)
        mix_base.inputs['B'].default_value = (0.94, 0.90, 0.82, 1.0)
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

def create_ring_verts(bm, center, rx, rz, tilt=0.0, segments_count=16):
    ring = []
    cos_t = math.cos(tilt)
    sin_t = math.sin(tilt)
    for i in range(segments_count):
        angle = 2.0 * math.pi * i / segments_count
        dx = math.cos(angle) * rx
        dz_raw = math.sin(angle) * rz
        dy = -dz_raw * sin_t
        dz = dz_raw * cos_t
        v = bm.verts.new((center.x + dx, center.y + dy, center.z + dz))
        ring.append(v)
    return ring

def build_tiger():
    clear_scene()

    bm = bmesh.new()

    # Parametric spine rings for broad, compact tiger head, powerful body, and tail
    spine_rings_def = [
        # Snout / Nose pad (short, blunt feline muzzle front)
        (Vector((0.0, 0.68, 0.51)), 0.075, 0.065, 0.20),
        # Muzzle / Jowls
        (Vector((0.0, 0.60, 0.53)), 0.125, 0.105, 0.10),
        # Forehead Stop / Brow transition
        (Vector((0.0, 0.51, 0.57)), 0.165, 0.140, -0.05),
        # Broad Skull / Cheeks (Zygomatic arches - broad feline head)
        (Vector((0.0, 0.40, 0.60)), 0.215, 0.170, -0.15),
        # Rear Skull / Cranium
        (Vector((0.0, 0.28, 0.60)), 0.190, 0.165, -0.20),
        # Upper Neck (thick, muscular)
        (Vector((0.0, 0.16, 0.56)), 0.175, 0.175, -0.10),
        # Lower Neck Base
        (Vector((0.0, 0.04, 0.54)), 0.210, 0.210, 0.00),
        # Withers / High Muscular Shoulder Hump
        (Vector((0.0, -0.10, 0.58)), 0.250, 0.250, 0.05),
        # Chest / Deep Ribcage
        (Vector((0.0, -0.32, 0.52)), 0.245, 0.265, 0.10),
        # Mid Body / Abdomen
        (Vector((0.0, -0.54, 0.49)), 0.205, 0.230, 0.05),
        # Flank / Tucked Waist
        (Vector((0.0, -0.74, 0.50)), 0.190, 0.210, -0.05),
        # Pelvis / Powerful Muscular Hips
        (Vector((0.0, -0.92, 0.52)), 0.215, 0.215, -0.15),
        # Rump / Base of Tail
        (Vector((0.0, -1.08, 0.47)), 0.115, 0.115, -0.25),
        # Tail Segment 1
        (Vector((0.0, -1.24, 0.36)), 0.065, 0.065, -0.35),
        # Tail Segment 2
        (Vector((0.0, -1.40, 0.24)), 0.048, 0.048, -0.15),
        # Tail Segment 3
        (Vector((0.0, -1.54, 0.19)), 0.038, 0.038, 0.20),
        # Tail Tip (curving upward)
        (Vector((0.0, -1.66, 0.27)), 0.026, 0.026, 0.65),
    ]

    segments_count = 16
    prev_ring = None
    all_body_rings = []

    for center, rx, rz, tilt in spine_rings_def:
        ring = create_ring_verts(bm, center, rx, rz, tilt, segments_count)
        all_body_rings.append(ring)

        if prev_ring:
            for i in range(segments_count):
                i_next = (i + 1) % segments_count
                bm.faces.new((prev_ring[i], prev_ring[i_next], ring[i_next], ring[i]))
        prev_ring = ring

    bm.faces.new(all_body_rings[0])
    bm.faces.new(reversed(all_body_rings[-1]))

    # Distinct Cupped Feline Ears on top-sides of skull
    for side in [1.0, -1.0]:
        v_front_base = bm.verts.new((0.13 * side, 0.37, 0.64))
        v_outer_base = bm.verts.new((0.18 * side, 0.33, 0.65))
        v_back_base  = bm.verts.new((0.13 * side, 0.28, 0.64))
        v_inner_base = bm.verts.new((0.08 * side, 0.34, 0.67))
        base_ring = [v_front_base, v_outer_base, v_back_base, v_inner_base]

        v_front_mid = bm.verts.new((0.14 * side, 0.36, 0.73))
        v_outer_mid = bm.verts.new((0.19 * side, 0.33, 0.74))
        v_back_mid  = bm.verts.new((0.14 * side, 0.30, 0.73))
        v_inner_mid = bm.verts.new((0.10 * side, 0.34, 0.75))
        mid_ring = [v_front_mid, v_outer_mid, v_back_mid, v_inner_mid]

        v_tip = bm.verts.new((0.15 * side, 0.33, 0.81))

        for i in range(4):
            i_next = (i + 1) % 4
            bm.faces.new((base_ring[i], base_ring[i_next], mid_ring[i_next], mid_ring[i]))
            bm.faces.new((mid_ring[i], mid_ring[i_next], v_tip))

    # Muscular legs directly UNDER body in low crouching posture
    # Leg joints form feline articulation: elbow backward, knee forward, hock backward
    leg_configs = [
        # Front Left Leg
        [
            (Vector((0.18, -0.05, 0.48)), 0.110, 0.120),  # Shoulder attachment
            (Vector((0.18, -0.16, 0.32)), 0.085, 0.085),  # Elbow (bent back)
            (Vector((0.18, -0.02, 0.18)), 0.070, 0.070),  # Forearm / Knee
            (Vector((0.18, 0.02, 0.07)), 0.065, 0.065),   # Pastern
            (Vector((0.18, 0.05, 0.025)), 0.095, 0.085),  # Paw Pad
        ],
        # Front Right Leg
        [
            (Vector((-0.18, -0.05, 0.48)), 0.110, 0.120),
            (Vector((-0.18, -0.16, 0.32)), 0.085, 0.085),
            (Vector((-0.18, -0.02, 0.18)), 0.070, 0.070),
            (Vector((-0.18, 0.02, 0.07)), 0.065, 0.065),
            (Vector((-0.18, 0.05, 0.025)), 0.095, 0.085),
        ],
        # Rear Left Leg
        [
            (Vector((0.17, -0.88, 0.48)), 0.130, 0.130),  # Hip / Upper Thigh
            (Vector((0.18, -0.68, 0.30)), 0.100, 0.095),  # Stifle / Knee (bent forward)
            (Vector((0.18, -0.92, 0.18)), 0.075, 0.075),  # Hock (bent back)
            (Vector((0.18, -0.90, 0.07)), 0.065, 0.065),  # Rear Pastern
            (Vector((0.18, -0.86, 0.025)), 0.090, 0.080), # Rear Paw
        ],
        # Rear Right Leg
        [
            (Vector((-0.17, -0.88, 0.48)), 0.130, 0.130),
            (Vector((-0.18, -0.68, 0.30)), 0.100, 0.095),
            (Vector((-0.18, -0.92, 0.18)), 0.075, 0.075),
            (Vector((-0.18, -0.90, 0.07)), 0.065, 0.065),
            (Vector((-0.18, -0.86, 0.025)), 0.090, 0.080),
        ],
    ]

    leg_seg_count = 12
    paw_centers = []

    for leg_rings in leg_configs:
        prev_leg_ring = None
        for center, rx, ry in leg_rings:
            lring = []
            for i in range(leg_seg_count):
                angle = 2.0 * math.pi * i / leg_seg_count
                dx = math.cos(angle) * rx
                dy = math.sin(angle) * ry
                v = bm.verts.new((center.x + dx, center.y + dy, center.z))
                lring.append(v)
            if prev_leg_ring:
                for i in range(leg_seg_count):
                    i_next = (i + 1) % leg_seg_count
                    bm.faces.new((prev_leg_ring[i], prev_leg_ring[i_next], lring[i_next], lring[i]))
            prev_leg_ring = lring
        
        bm.faces.new(reversed(prev_leg_ring))
        paw_centers.append(leg_rings[-1][0])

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

    # Claws on Paws
    claw_mesh = bpy.data.meshes.new("ClawMesh")
    claw_bm = bmesh.new()
    bmesh.ops.create_cone(
        claw_bm,
        cap_ends=True,
        segments=8,
        radius1=0.009,
        radius2=0.001,
        depth=0.035
    )
    for v in claw_bm.verts:
        factor = (v.co.z + 0.0175) / 0.035
        v.co.y += factor * factor * 0.015
        v.co.z -= factor * factor * 0.010

    claw_bm.to_mesh(claw_mesh)
    claw_bm.free()

    claw_material = create_claw_material()
    toe_offsets = [
        (-0.045, 0.04, -0.01),
        (-0.018, 0.06, -0.01),
        (0.018, 0.06, -0.01),
        (0.045, 0.04, -0.01),
    ]

    for paw_pos in paw_centers:
        side_sign = 1.0 if paw_pos.x > 0 else -1.0
        for dx, dy, dz in toe_offsets:
            claw_obj = bpy.data.objects.new("Claw", claw_mesh)
            bpy.context.collection.objects.link(claw_obj)
            claw_x = paw_pos.x + dx
            claw_y = paw_pos.y + dy
            claw_z = paw_pos.z + dz
            claw_obj.location = Vector((claw_x, claw_y, claw_z))
            claw_obj.rotation_euler = Euler((math.radians(70), 0, math.radians(10 * side_sign)), 'XYZ')
            claw_obj.data.materials.append(claw_material)

    # Eyes
    eye_material = create_eye_material()
    eye_mesh = bpy.data.meshes.new("EyeMesh")
    eye_bm = bmesh.new()
    bmesh.ops.create_uvsphere(eye_bm, u_segments=16, v_segments=16, radius=0.026)
    eye_bm.to_mesh(eye_mesh)
    eye_bm.free()

    for eye_x in [0.095, -0.095]:
        eye_obj = bpy.data.objects.new("TigerEye", eye_mesh)
        bpy.context.collection.objects.link(eye_obj)
        eye_obj.location = Vector((eye_x, 0.52, 0.58))
        eye_obj.rotation_euler = Euler((math.radians(15), 0, 0), 'XYZ')
        eye_obj.data.materials.append(eye_material)

    # Materials & Particle Hair System
    tiger_mat = create_tiger_material()
    body_obj.data.materials.append(tiger_mat)

    fur_mod = body_obj.modifiers.new(name="TigerFur", type='PARTICLE_SYSTEM')
    if body_obj.particle_systems:
        psys = body_obj.particle_systems[-1]
        pset = psys.settings

        set_safe_attr(pset, 'type', 'HAIR')
        set_safe_attr(pset, 'count', 6500)
        set_safe_attr(pset, 'hair_step', 4)
        set_safe_attr(pset, 'hair_length', 0.040)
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
