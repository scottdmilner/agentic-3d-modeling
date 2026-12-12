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

def create_ring_verts(bm, center, rx, rz, tilt, segments_count=16):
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

    # Short, broad feline head, defined neck, deep chest, muscular pelvis, tail
    spine_rings_def = [
        # Nose Pad / Front Muzzle
        (Vector((0.0, 0.98, 0.58)), 0.105, 0.085, 0.15),
        # Boxy Feline Muzzle / Jaw
        (Vector((0.0, 0.90, 0.60)), 0.135, 0.105, 0.10),
        # Brow / Eyes / Broad Zygomatic Cheeks
        (Vector((0.0, 0.81, 0.64)), 0.185, 0.140, -0.05),
        # Top Skull / Back of Head
        (Vector((0.0, 0.72, 0.65)), 0.170, 0.145, -0.20),
        # Distinct Upper Neck (Throat Indentation)
        (Vector((0.0, 0.58, 0.59)), 0.135, 0.135, -0.15),
        # Shoulder Withers / Broad Muscular Crest
        (Vector((0.0, 0.42, 0.63)), 0.220, 0.230, 0.05),
        # Deep Chest / Ribcage
        (Vector((0.0, 0.20, 0.58)), 0.250, 0.260, 0.10),
        # Mid Body / Belly
        (Vector((0.0, -0.08, 0.54)), 0.210, 0.225, 0.05),
        # Flank / Tuck-up
        (Vector((0.0, -0.34, 0.54)), 0.200, 0.210, -0.05),
        # Muscular Pelvis / Hips
        (Vector((0.0, -0.56, 0.56)), 0.215, 0.210, -0.10),
        # Rump / Tail Root
        (Vector((0.0, -0.72, 0.52)), 0.120, 0.120, -0.20),
        # Tail segment 1
        (Vector((0.0, -0.90, 0.42)), 0.065, 0.065, -0.35),
        # Tail segment 2
        (Vector((0.0, -1.10, 0.32)), 0.050, 0.050, -0.15),
        # Tail segment 3
        (Vector((0.0, -1.30, 0.27)), 0.038, 0.038, 0.25),
        # Tail Tip
        (Vector((0.0, -1.45, 0.35)), 0.025, 0.025, 0.60),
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

    # Muscular feline limbs with defined shoulder humps, knees, high hocks, and wide paws
    leg_configs = [
        # Front Left Leg
        [
            (Vector((0.23, 0.38, 0.54)), 0.130, 0.150),  # Shoulder muscle bulge
            (Vector((0.24, 0.33, 0.34)), 0.095, 0.100),  # Elbow joint
            (Vector((0.23, 0.37, 0.20)), 0.080, 0.085),  # Forearm muscle
            (Vector((0.22, 0.40, 0.08)), 0.068, 0.070),  # Wrist / Pastern
            (Vector((0.22, 0.42, 0.025)), 0.105, 0.115), # Broad Paw
        ],
        # Front Right Leg
        [
            (Vector((-0.23, 0.38, 0.54)), 0.130, 0.150),
            (Vector((-0.24, 0.33, 0.34)), 0.095, 0.100),
            (Vector((-0.23, 0.37, 0.20)), 0.080, 0.085),
            (Vector((-0.22, 0.40, 0.08)), 0.068, 0.070),
            (Vector((-0.22, 0.42, 0.025)), 0.105, 0.115),
        ],
        # Rear Left Leg (with pronounced stifle/knee and high back hock)
        [
            (Vector((0.22, -0.52, 0.53)), 0.150, 0.170), # Hip / Powerful thigh
            (Vector((0.25, -0.36, 0.36)), 0.110, 0.110), # Forward Stifle / Knee
            (Vector((0.23, -0.54, 0.21)), 0.080, 0.085), # Backward Hock joint
            (Vector((0.22, -0.50, 0.08)), 0.068, 0.070), # Metatarsal
            (Vector((0.22, -0.48, 0.025)), 0.100, 0.115),# Broad Rear Paw
        ],
        # Rear Right Leg
        [
            (Vector((-0.22, -0.52, 0.53)), 0.150, 0.170),
            (Vector((-0.25, -0.36, 0.36)), 0.110, 0.110),
            (Vector((-0.23, -0.54, 0.21)), 0.080, 0.085),
            (Vector((-0.22, -0.50, 0.08)), 0.068, 0.070),
            (Vector((-0.22, -0.48, 0.025)), 0.100, 0.115),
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

    # Well-defined, cupped feline ears set on sides of top skull
    for side in [1.0, -1.0]:
        ear_base_center = Vector((0.13 * side, 0.73, 0.69))
        ear_ring_low = []
        ear_ring_high = []
        ear_seg = 6
        for i in range(ear_seg):
            ang = 2.0 * math.pi * i / ear_seg
            dx = math.cos(ang) * 0.045
            dy = math.sin(ang) * 0.035
            v1 = bm.verts.new((ear_base_center.x + dx, ear_base_center.y + dy, ear_base_center.z))
            v2 = bm.verts.new((ear_base_center.x + dx * 0.5 + 0.01 * side, ear_base_center.y + dy * 0.4 - 0.015, ear_base_center.z + 0.09))
            ear_ring_low.append(v1)
            ear_ring_high.append(v2)

        tip_v = bm.verts.new((ear_base_center.x + 0.01 * side, ear_base_center.y - 0.01, ear_base_center.z + 0.125))

        for i in range(ear_seg):
            i_next = (i + 1) % ear_seg
            bm.faces.new((ear_ring_low[i], ear_ring_low[i_next], ear_ring_high[i_next], ear_ring_high[i]))
            bm.faces.new((ear_ring_high[i], ear_ring_high[i_next], tip_v))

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
        depth=0.036
    )
    for v in claw_bm.verts:
        factor = (v.co.z + 0.018) / 0.036
        v.co.y += factor * factor * 0.016
        v.co.z -= factor * factor * 0.010

    claw_bm.to_mesh(claw_mesh)
    claw_bm.free()

    claw_material = create_claw_material()
    toe_offsets = [
        (-0.048, 0.05, -0.01),
        (-0.018, 0.07, -0.01),
        (0.018, 0.07, -0.01),
        (0.048, 0.05, -0.01),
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

    # Forward-facing Feline Eyes
    eye_material = create_eye_material()
    eye_mesh = bpy.data.meshes.new("EyeMesh")
    eye_bm = bmesh.new()
    bmesh.ops.create_uvsphere(eye_bm, u_segments=16, v_segments=16, radius=0.026)
    eye_bm.to_mesh(eye_mesh)
    eye_bm.free()

    for eye_x in [0.095, -0.095]:
        eye_obj = bpy.data.objects.new("TigerEye", eye_mesh)
        bpy.context.collection.objects.link(eye_obj)
        eye_obj.location = Vector((eye_x, 0.85, 0.65))
        eye_obj.rotation_euler = Euler((math.radians(15), 0, 0), 'XYZ')
        eye_obj.data.materials.append(eye_material)

    # Procedural Tiger Fur Material
    tiger_mat = create_tiger_material()
    body_obj.data.materials.append(tiger_mat)

    # Particle Hair System with safe attribute assignment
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
