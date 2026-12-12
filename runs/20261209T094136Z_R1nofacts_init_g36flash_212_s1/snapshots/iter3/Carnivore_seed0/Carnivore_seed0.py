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

def create_nose_material():
    mat = bpy.data.materials.new(name="NoseMaterial")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        if 'Base Color' in bsdf.inputs:
            bsdf.inputs['Base Color'].default_value = (0.12, 0.08, 0.08, 1.0)
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.4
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

def create_feline_ring(bm, center, rx, rz, tilt=0.0, segments_count=16, shape_type='body'):
    """Creates a ring with specialized facial feature deformations (eye sockets, boxy muzzle, brow, jaw)."""
    ring = []
    cos_t = math.cos(tilt)
    sin_t = math.sin(tilt)

    for i in range(segments_count):
        angle = 2.0 * math.pi * i / segments_count
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        dx = cos_a * rx
        dz_raw = sin_a * rz
        dy_local = 0.0

        if shape_type == 'snout_front':
            # Boxy, flat-topped feline nose plane and flat chin step
            dx = rx * math.copysign(abs(cos_a)**0.75, cos_a)
            dz_raw = rz * math.copysign(abs(sin_a)**0.75, sin_a)
            if sin_a > 0:
                dz_raw *= 0.85 # Flat top nose bridge
            else:
                dz_raw *= 0.90 # Flat chin

        elif shape_type == 'muzzle':
            # Broad boxy upper snout, indented lateral mouth crease, firm chin
            dx = rx * math.copysign(abs(cos_a)**0.8, cos_a)
            if sin_a > 0.3:
                dz_raw *= 0.90 # Defined nose bridge
            elif -0.5 < sin_a < 0.2:
                dx *= 0.88 # Mouth corner indentation
            elif sin_a < -0.5:
                dz_raw *= 1.05 # Chin bulge

        elif shape_type == 'socket':
            # Defined brow ridge, carved eye socket recesses, flaring cheekbones
            if sin_a > 0.4:
                dz_raw *= 1.15 # Prominent brow ridge
                dx *= 1.05
            elif 0.0 <= sin_a <= 0.6:
                dx *= 0.76 # Deep eye socket pocket indentation
                dy_local = -0.025 # Recess socket backward
            elif sin_a < 0.0:
                dx *= 1.10 # Cheek structure
                if sin_a < -0.5:
                    dz_raw *= 0.85 # Throat tuck

        elif shape_type == 'skull':
            # Broad cranium, wide zygomatic arches, massive jaw muscles
            if sin_a > 0.5:
                dz_raw *= 1.05
            elif -0.4 <= sin_a <= 0.4:
                dx *= 1.25 # Zygomatic arch flare
            elif sin_a < -0.4:
                dx *= 1.15 # Masseter muscle flare
                dz_raw *= 0.90

        dy = dy_local - dz_raw * sin_t
        dz = dz_raw * cos_t
        v = bm.verts.new((center.x + dx, center.y + dy, center.z + dz))
        ring.append(v)

    return ring

def create_feline_ear_mesh(bm, side):
    """
    Creates a large, cupped, forward-angled big-cat ear with rounded tip.
    side: +1.0 for Left, -1.0 for Right
    """
    base_pos = Vector((side * 0.155, 0.34, 0.64))
    
    # Angles: forward tilt, outward roll, slight outward turn
    pitch = math.radians(-18.0)
    roll  = math.radians(side * 24.0)
    yaw   = math.radians(side * 12.0)
    rot_mat = Euler((pitch, roll, yaw), 'XYZ').to_matrix().to_3x3()

    # (height_w, u_width_radius, v_back_depth, v_front_dish)
    levels = [
        (0.00, 0.060, -0.035,  0.030), # Base attachment ring
        (0.05, 0.075, -0.050,  0.015), # Broad mid-ear cup expansion
        (0.10, 0.060, -0.040,  0.005), # Upper ear narrowing
        (0.14, 0.035, -0.028, -0.005), # Near apex
    ]

    rings = []

    for w, u_rad, v_back, v_front in levels:
        ring_verts = []
        # 8-vertex contour around cupped ear (concave front, convex back)
        coords_2d = [
            ( u_rad, (v_front + v_back)*0.5 ),
            ( u_rad * 0.7, v_front ),
            ( 0.0, v_front ),               # Front center inner cup (recessed)
            ( -u_rad * 0.7, v_front ),
            ( -u_rad, (v_front + v_back)*0.5 ),
            ( -u_rad * 0.7, v_back ),
            ( 0.0, v_back ),                # Back center outer shell (convex)
            ( u_rad * 0.7, v_back ),
        ]

        for u_loc, v_loc in coords_2d:
            local_vec = Vector((u_loc, v_loc, w))
            world_vec = base_pos + (rot_mat @ local_vec)
            v = bm.verts.new(world_vec)
            ring_verts.append(v)
            
        rings.append(ring_verts)

    # Rounded top apex crest (3 vertices forming smooth rounded tip, avoiding sharp spike)
    w_tip = 0.168
    tip_coords = [
        ( 0.020 * side, v_back * 0.6 ),
        ( 0.0, v_back * 0.7 ),
        ( -0.020 * side, v_back * 0.6 ),
    ]
    tip_verts = []
    for u_loc, v_loc in tip_coords:
        local_vec = Vector((u_loc, v_loc, w_tip))
        world_vec = base_pos + (rot_mat @ local_vec)
        v = bm.verts.new(world_vec)
        tip_verts.append(v)

    # Stitch ear rings
    for r in range(len(rings) - 1):
        r1 = rings[r]
        r2 = rings[r + 1]
        for i in range(8):
            i_next = (i + 1) % 8
            bm.faces.new((r1[i], r1[i_next], r2[i_next], r2[i]))

    # Stitch top ring to rounded tip crest
    top_r = rings[-1]
    bm.faces.new((top_r[0], top_r[1], tip_verts[0]))
    bm.faces.new((top_r[1], top_r[2], tip_verts[1], tip_verts[0]))
    bm.faces.new((top_r[2], top_r[3], tip_verts[2], tip_verts[1]))
    bm.faces.new((top_r[3], top_r[4], tip_verts[2]))
    bm.faces.new((top_r[4], top_r[5], tip_verts[2]))
    bm.faces.new((top_r[5], top_r[6], tip_verts[1], tip_verts[2]))
    bm.faces.new((top_r[6], top_r[7], tip_verts[0], tip_verts[1]))
    bm.faces.new((top_r[7], top_r[0], tip_verts[0]))

def build_tiger():
    clear_scene()

    bm = bmesh.new()

    # Detailed Anatomical Feline Spine Rings Definition
    spine_rings_def = [
        # Snout front / Nose pad plane (flat top, boxy muzzle tip)
        (Vector((0.0, 0.74, 0.51)), 0.080, 0.065, 0.20, 'snout_front'),
        # Mid Muzzle / Upper lips & canines
        (Vector((0.0, 0.64, 0.53)), 0.125, 0.095, 0.10, 'muzzle'),
        # Rear Muzzle / Snout step transition
        (Vector((0.0, 0.55, 0.55)), 0.145, 0.115, 0.00, 'muzzle'),
        # Forehead Stop & Eye Sockets (recessed sockets, brow ridge)
        (Vector((0.0, 0.46, 0.57)), 0.165, 0.140, -0.08, 'socket'),
        # Broad Skull & Zygomatic Arches / Heavy Jaw Muscles
        (Vector((0.0, 0.35, 0.59)), 0.210, 0.165, -0.15, 'skull'),
        # Rear Cranium & Upper Throat
        (Vector((0.0, 0.24, 0.59)), 0.190, 0.160, -0.20, 'skull'),
        # Upper Neck
        (Vector((0.0, 0.12, 0.56)), 0.185, 0.180, -0.10, 'body'),
        # Lower Neck Base
        (Vector((0.0, 0.00, 0.53)), 0.225, 0.220, 0.00, 'body'),
        # Withers / Muscular Shoulder Hump
        (Vector((0.0, -0.14, 0.58)), 0.265, 0.255, 0.05, 'body'),
        # Deep Ribcage
        (Vector((0.0, -0.36, 0.51)), 0.255, 0.270, 0.10, 'body'),
        # Mid Body / Abdomen
        (Vector((0.0, -0.58, 0.48)), 0.215, 0.235, 0.05, 'body'),
        # Flank / Tucked Waist
        (Vector((0.0, -0.78, 0.49)), 0.200, 0.215, -0.05, 'body'),
        # Pelvis / Hips
        (Vector((0.0, -0.96, 0.51)), 0.225, 0.220, -0.15, 'body'),
        # Rump / Base of Tail
        (Vector((0.0, -1.12, 0.46)), 0.125, 0.120, -0.25, 'body'),
        # Tail Segment 1
        (Vector((0.0, -1.28, 0.35)), 0.065, 0.065, -0.35, 'body'),
        # Tail Segment 2
        (Vector((0.0, -1.44, 0.23)), 0.048, 0.048, -0.15, 'body'),
        # Tail Segment 3
        (Vector((0.0, -1.58, 0.18)), 0.038, 0.038, 0.20, 'body'),
        # Tail Tip
        (Vector((0.0, -1.70, 0.26)), 0.026, 0.026, 0.65, 'body'),
    ]

    segments_count = 16
    prev_ring = None
    all_body_rings = []

    for center, rx, rz, tilt, stype in spine_rings_def:
        ring = create_feline_ring(bm, center, rx, rz, tilt, segments_count, shape_type=stype)
        all_body_rings.append(ring)

        if prev_ring:
            for i in range(segments_count):
                i_next = (i + 1) % segments_count
                bm.faces.new((prev_ring[i], prev_ring[i_next], ring[i_next], ring[i]))
        prev_ring = ring

    bm.faces.new(all_body_rings[0])
    bm.faces.new(reversed(all_body_rings[-1]))

    # Add Cupped Forward-Angled Feline Ears (Left and Right)
    create_feline_ear_mesh(bm, side=1.0)
    create_feline_ear_mesh(bm, side=-1.0)

    # Muscular Feline Legs with Anatomical Joints
    front_leg_def_left = [
        (Vector((0.22, -0.06, 0.50)), 0.125, 0.140, 0.02),
        (Vector((0.21, -0.18, 0.34)), 0.095, 0.115, -0.04),
        (Vector((0.19, -0.03, 0.20)), 0.080, 0.085, 0.02),
        (Vector((0.18, 0.02, 0.08)), 0.062, 0.065, 0.00),
        (Vector((0.18, 0.06, 0.025)), 0.100, 0.090, 0.01),
    ]

    rear_leg_def_left = [
        (Vector((0.21, -0.88, 0.49)), 0.145, 0.155, 0.00),
        (Vector((0.21, -0.66, 0.31)), 0.105, 0.120, 0.05),
        (Vector((0.20, -0.84, 0.22)), 0.085, 0.105, -0.04),
        (Vector((0.19, -0.96, 0.15)), 0.068, 0.078, -0.03),
        (Vector((0.18, -0.90, 0.07)), 0.062, 0.065, 0.00),
        (Vector((0.18, -0.85, 0.025)), 0.095, 0.085, 0.01),
    ]

    all_leg_defs = [
        front_leg_def_left,
        [(Vector((-c.x, c.y, c.z)), rx, ry, off_y) for c, rx, ry, off_y in front_leg_def_left],
        rear_leg_def_left,
        [(Vector((-c.x, c.y, c.z)), rx, ry, off_y) for c, rx, ry, off_y in rear_leg_def_left],
    ]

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

    # Nose Leather (Nose Pad)
    nose_mat = create_nose_material()
    nose_mesh = bpy.data.meshes.new("NosePadMesh")
    nose_bm = bmesh.new()
    bmesh.ops.create_cone(
        nose_bm,
        cap_ends=True,
        segments=8,
        radius1=0.038,
        radius2=0.015,
        depth=0.025
    )
    for v in nose_bm.verts:
        v.co.x *= 1.3 # Flatten into feline nose leather shield shape
    nose_bm.to_mesh(nose_mesh)
    nose_bm.free()

    nose_obj = bpy.data.objects.new("TigerNose", nose_mesh)
    bpy.context.collection.objects.link(nose_obj)
    nose_obj.location = Vector((0.0, 0.742, 0.515))
    nose_obj.rotation_euler = Euler((math.radians(70), 0, 0), 'XYZ')
    nose_obj.data.materials.append(nose_mat)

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

    # Eyes positioned into recessed eye sockets
    eye_material = create_eye_material()
    eye_mesh = bpy.data.meshes.new("EyeMesh")
    eye_bm = bmesh.new()
    bmesh.ops.create_uvsphere(eye_bm, u_segments=16, v_segments=16, radius=0.028)
    eye_bm.to_mesh(eye_mesh)
    eye_bm.free()

    for eye_x in [0.095, -0.095]:
        eye_obj = bpy.data.objects.new("TigerEye", eye_mesh)
        bpy.context.collection.objects.link(eye_obj)
        eye_obj.location = Vector((eye_x, 0.47, 0.57))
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
