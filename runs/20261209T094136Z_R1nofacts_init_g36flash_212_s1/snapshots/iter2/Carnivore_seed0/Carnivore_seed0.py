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

def create_shaped_ring(bm, center, rx, rz, tilt=0.0, segments_count=16, 
                       top_flatten=0.0, socket_indent=0.0, jaw_flare=0.0):
    """Creates a ring of vertices with customizable anatomical features (brow, socket, jaw flare)."""
    ring = []
    cos_t = math.cos(tilt)
    sin_t = math.sin(tilt)
    
    for i in range(segments_count):
        angle = 2.0 * math.pi * i / segments_count
        dx = math.cos(angle) * rx
        dz_raw = math.sin(angle) * rz

        # Anatomical deformation tweaks based on angle position
        # Top flattening (bridge of snout/head)
        if dz_raw > 0 and top_flatten > 0.0:
            dz_raw *= (1.0 - top_flatten * math.sin(angle))
            
        # Socket indentation (around upper-outer corners, angle near pi/4 and 3*pi/4)
        if socket_indent > 0.0 and dz_raw > 0:
            indent_fac = math.sin(2.0 * angle)**2 if angle < math.pi else 0.0
            dx *= (1.0 - socket_indent * 0.35 * indent_fac)
            dz_raw *= (1.0 - socket_indent * 0.25 * indent_fac)

        # Jaw muscular flare (lower sides, angle near -pi/4 and -3*pi/4)
        if jaw_flare > 0.0 and dz_raw < 0:
            flare_fac = math.sin(angle)**2
            dx *= (1.0 + jaw_flare * 0.45 * flare_fac)

        dy = -dz_raw * sin_t
        dz = dz_raw * cos_t
        v = bm.verts.new((center.x + dx, center.y + dy, center.z + dz))
        ring.append(v)
    return ring

def build_tiger():
    clear_scene()

    bm = bmesh.new()

    # Detailed Anatomical Head & Body Spine Definition
    # Formats: (Center Vector, Radius X, Radius Z, Tilt Angle, top_flatten, socket_indent, jaw_flare)
    spine_rings_def = [
        # Snout front / Nose pad (blocky, flat top feline muzzle tip)
        (Vector((0.0, 0.72, 0.52)), 0.070, 0.060, 0.22, 0.30, 0.00, 0.00),
        # Muzzle / Canines & Upper Lips (boxy front with firm chin underneath)
        (Vector((0.0, 0.63, 0.54)), 0.115, 0.095, 0.12, 0.25, 0.00, 0.00),
        # Forehead Stop & Eye Sockets (indentation for eyes, defined brow ridge)
        (Vector((0.0, 0.51, 0.57)), 0.155, 0.135, -0.05, 0.10, 0.60, 0.00),
        # Broad Skull & Zygomatic Arches / Jaw (flared cheekbones and heavy masseter jowls)
        (Vector((0.0, 0.39, 0.60)), 0.225, 0.170, -0.15, 0.15, 0.00, 0.55),
        # Rear Cranium & Upper Throat
        (Vector((0.0, 0.27, 0.60)), 0.195, 0.165, -0.20, 0.10, 0.00, 0.20),
        # Upper Neck (thick, muscular crest)
        (Vector((0.0, 0.14, 0.57)), 0.180, 0.180, -0.10, 0.00, 0.00, 0.00),
        # Lower Neck Base
        (Vector((0.0, 0.02, 0.54)), 0.220, 0.220, 0.00, 0.00, 0.00, 0.00),
        # Withers / High Muscular Shoulder Hump
        (Vector((0.0, -0.12, 0.59)), 0.260, 0.255, 0.05, 0.00, 0.00, 0.00),
        # Deep Ribcage & Thorax
        (Vector((0.0, -0.34, 0.52)), 0.250, 0.270, 0.10, 0.00, 0.00, 0.00),
        # Mid Body / Abdomen
        (Vector((0.0, -0.56, 0.49)), 0.210, 0.235, 0.05, 0.00, 0.00, 0.00),
        # Flank / Tucked Waist
        (Vector((0.0, -0.76, 0.50)), 0.195, 0.215, -0.05, 0.00, 0.00, 0.00),
        # Pelvis / Powerful Muscular Hips
        (Vector((0.0, -0.94, 0.52)), 0.220, 0.220, -0.15, 0.00, 0.00, 0.00),
        # Rump / Base of Tail
        (Vector((0.0, -1.10, 0.47)), 0.120, 0.120, -0.25, 0.00, 0.00, 0.00),
        # Tail Segment 1
        (Vector((0.0, -1.26, 0.36)), 0.065, 0.065, -0.35, 0.00, 0.00, 0.00),
        # Tail Segment 2
        (Vector((0.0, -1.42, 0.24)), 0.048, 0.048, -0.15, 0.00, 0.00, 0.00),
        # Tail Segment 3
        (Vector((0.0, -1.56, 0.19)), 0.038, 0.038, 0.20, 0.00, 0.00, 0.00),
        # Tail Tip (curving upward)
        (Vector((0.0, -1.68, 0.27)), 0.026, 0.026, 0.65, 0.00, 0.00, 0.00),
    ]

    segments_count = 16
    prev_ring = None
    all_body_rings = []

    for center, rx, rz, tilt, top_fl, socket_ind, jaw_fl in spine_rings_def:
        ring = create_shaped_ring(bm, center, rx, rz, tilt, segments_count, top_fl, socket_ind, jaw_fl)
        all_body_rings.append(ring)

        if prev_ring:
            for i in range(segments_count):
                i_next = (i + 1) % segments_count
                bm.faces.new((prev_ring[i], prev_ring[i_next], ring[i_next], ring[i]))
        prev_ring = ring

    bm.faces.new(all_body_rings[0])
    bm.faces.new(reversed(all_body_rings[-1]))

    # Distinct Cupped Feline Ears on top-sides of skull with realistic pinna depth
    for side in [1.0, -1.0]:
        v_front_base = bm.verts.new((0.13 * side, 0.37, 0.64))
        v_outer_base = bm.verts.new((0.19 * side, 0.32, 0.65))
        v_back_base  = bm.verts.new((0.13 * side, 0.26, 0.64))
        v_inner_base = bm.verts.new((0.07 * side, 0.33, 0.67))
        base_ring = [v_front_base, v_outer_base, v_back_base, v_inner_base]

        v_front_mid = bm.verts.new((0.14 * side, 0.36, 0.73))
        v_outer_mid = bm.verts.new((0.20 * side, 0.32, 0.74))
        v_back_mid  = bm.verts.new((0.14 * side, 0.28, 0.73))
        v_inner_mid = bm.verts.new((0.09 * side, 0.33, 0.75))
        mid_ring = [v_front_mid, v_outer_mid, v_back_mid, v_inner_mid]

        v_tip = bm.verts.new((0.15 * side, 0.31, 0.82))

        for i in range(4):
            i_next = (i + 1) % 4
            bm.faces.new((base_ring[i], base_ring[i_next], mid_ring[i_next], mid_ring[i]))
            bm.faces.new((mid_ring[i], mid_ring[i_next], v_tip))

    # Muscular Feline Legs with Anatomical Joints (Shoulders, Elbows, Forearm bulge, Stifles, Muscular Calves, Hocks, Pasterns)
    # Leg ring definition format: (Center Vector, Radius X, Radius Y, Center Offset Y for muscle bulge)
    front_leg_def_left = [
        # Scapular / Muscular Shoulder Attachment (heavy deltoids & pectorals)
        (Vector((0.22, -0.06, 0.50)), 0.125, 0.140, 0.02),
        # Upper Arm / Bent Elbow (bulging triceps muscle extending backward)
        (Vector((0.21, -0.18, 0.34)), 0.095, 0.115, -0.04),
        # Forearm / Flexor Muscle Belly (muscular upper forearm)
        (Vector((0.19, -0.03, 0.20)), 0.080, 0.085, 0.02),
        # Carpus / Sleek Wrist & Pastern
        (Vector((0.18, 0.02, 0.08)), 0.062, 0.065, 0.00),
        # Front Paw Base (broad, low pad)
        (Vector((0.18, 0.06, 0.025)), 0.100, 0.090, 0.01),
    ]

    rear_leg_def_left = [
        # Pelvic Attachment & Massive Upper Thigh (Gluteals & Quadriceps)
        (Vector((0.21, -0.88, 0.49)), 0.145, 0.155, 0.00),
        # Stifle / Knee Joint (protruding forward with prominent knee cap)
        (Vector((0.21, -0.66, 0.31)), 0.105, 0.120, 0.05),
        # Muscular Calf / Gastrocnemius (heavy muscle bulge extending back toward hock)
        (Vector((0.20, -0.84, 0.22)), 0.085, 0.105, -0.04),
        # Hock Joint / High Ankle (sharp backward heel projection)
        (Vector((0.19, -0.96, 0.15)), 0.068, 0.078, -0.03),
        # Rear Metatarsus / Rear Pastern (angled forward into foot)
        (Vector((0.18, -0.90, 0.07)), 0.062, 0.065, 0.00),
        # Rear Paw Base
        (Vector((0.18, -0.85, 0.025)), 0.095, 0.085, 0.01),
    ]

    all_leg_defs = []

    # Left Front
    all_leg_defs.append(front_leg_def_left)
    # Right Front (mirror X)
    all_leg_defs.append([(Vector((-c.x, c.y, c.z)), rx, ry, off_y) for c, rx, ry, off_y in front_leg_def_left])
    # Left Rear
    all_leg_defs.append(rear_leg_def_left)
    # Right Rear (mirror X)
    all_leg_defs.append([(Vector((-c.x, c.y, c.z)), rx, ry, off_y) for c, rx, ry, off_y in rear_leg_def_left])

    leg_seg_count = 12
    paw_centers = []

    for leg_rings in all_leg_defs:
        prev_leg_ring = None
        for center, rx, ry, off_y in leg_rings:
            lring = []
            for i in range(leg_seg_count):
                angle = 2.0 * math.pi * i / leg_seg_count
                dx = math.cos(angle) * rx
                dy = (math.sin(angle) * ry) + off_y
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

    # Eyes positioned into the indented eye sockets
    eye_material = create_eye_material()
    eye_mesh = bpy.data.meshes.new("EyeMesh")
    eye_bm = bmesh.new()
    bmesh.ops.create_uvsphere(eye_bm, u_segments=16, v_segments=16, radius=0.026)
    eye_bm.to_mesh(eye_mesh)
    eye_bm.free()

    for eye_x in [0.090, -0.090]:
        eye_obj = bpy.data.objects.new("TigerEye", eye_mesh)
        bpy.context.collection.objects.link(eye_obj)
        eye_obj.location = Vector((eye_x, 0.52, 0.57))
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