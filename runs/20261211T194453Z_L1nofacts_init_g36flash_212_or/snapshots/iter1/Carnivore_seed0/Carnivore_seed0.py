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
    if bsdf and 'Base Color' in bsdf.inputs:
        bsdf.inputs['Base Color'].default_value = (0.05, 0.05, 0.05, 1.0)
    if bsdf and 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.25
    return mat

def create_eye_material():
    mat = bpy.data.materials.new(name="EyeMaterial")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf and 'Base Color' in bsdf.inputs:
        bsdf.inputs['Base Color'].default_value = (0.92, 0.65, 0.08, 1.0)
    if bsdf and 'Roughness' in bsdf.inputs:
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

def create_ring_verts(bm, center, rx, rz, tilt=0.0, num_verts=12, flatten_bottom=False):
    ring = []
    cos_t = math.cos(tilt)
    sin_t = math.sin(tilt)
    for i in range(num_verts):
        angle = 2.0 * math.pi * i / num_verts
        dx = math.cos(angle) * rx
        dz_raw = math.sin(angle) * rz
        if flatten_bottom and dz_raw < 0:
            dz_raw *= 0.75
        dy = -dz_raw * sin_t
        dz = dz_raw * cos_t
        v = bm.verts.new((center.x + dx, center.y + dy, center.z + dz))
        ring.append(v)
    return ring

def loft_rings(bm, rings_def, num_verts=12, flatten_bottom=False, cap_ends=True):
    prev_ring = None
    all_rings = []
    for item in rings_def:
        center, rx, rz, tilt = item
        ring = create_ring_verts(bm, center, rx, rz, tilt, num_verts, flatten_bottom)
        all_rings.append(ring)
        if prev_ring:
            for i in range(num_verts):
                i_next = (i + 1) % num_verts
                bm.faces.new((prev_ring[i], prev_ring[i_next], ring[i_next], ring[i]))
        prev_ring = ring

    if cap_ends and len(all_rings) > 0:
        bm.faces.new(all_rings[0])
        bm.faces.new(reversed(all_rings[-1]))
    return all_rings

def create_ear_object(side=1.0):
    bm = bmesh.new()
    ear_x = 0.12 * side
    base_center = Vector((ear_x, 0.93, 0.80))
    mid_center = Vector((ear_x + 0.03 * side, 0.94, 0.87))
    tip_pos = Vector((ear_x + 0.01 * side, 0.95, 0.94))
    
    num_v = 8
    base_ring = []
    mid_ring = []
    for i in range(num_v):
        angle = 2.0 * math.pi * i / num_v
        dx = math.cos(angle) * 0.045
        dz = math.sin(angle) * 0.040
        bv = bm.verts.new((base_center.x + dx, base_center.y, base_center.z + dz))
        base_ring.append(bv)
        
        dx_m = math.cos(angle) * 0.032
        dz_m = math.sin(angle) * 0.030
        mv = bm.verts.new((mid_center.x + dx_m, mid_center.y, mid_center.z + dz_m))
        mid_ring.append(mv)

    tip_v = bm.verts.new(tip_pos)

    for i in range(num_v):
        i_next = (i + 1) % num_v
        bm.faces.new((base_ring[i], base_ring[i_next], mid_ring[i_next], mid_ring[i]))
        bm.faces.new((mid_ring[i], mid_ring[i_next], tip_v))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("EarMesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Ear", mesh)
    bpy.context.collection.objects.link(obj)
    return obj

def create_paw_object(paw_center, side_sign=1.0):
    bm = bmesh.new()
    
    # Paw main pad
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.06)
    for v in bm.verts:
        v.co.x *= 1.25
        v.co.y *= 1.35
        v.co.z *= 0.5
        v.co += paw_center

    toe_offsets = [-0.038, -0.013, 0.013, 0.038]
    for i, dx in enumerate(toe_offsets):
        dy = 0.055 if (i == 1 or i == 2) else 0.045
        toe_center = Vector((paw_center.x + dx * side_sign, paw_center.y + dy, paw_center.z - 0.01))
        
        toe_bm = bmesh.new()
        bmesh.ops.create_icosphere(toe_bm, subdivisions=2, radius=0.022)
        for v in toe_bm.verts:
            v.co.x *= 0.95
            v.co.y *= 1.25
            v.co.z *= 0.8
            v.co += toe_center
        
        temp_mesh = bpy.data.meshes.new("temp")
        toe_bm.to_mesh(temp_mesh)
        toe_bm.free()
        bm.from_mesh(temp_mesh)
        bpy.data.meshes.remove(temp_mesh)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("PawMesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Paw", mesh)
    bpy.context.collection.objects.link(obj)
    return obj

def create_claw_object(claw_pos, side_sign=1.0):
    mesh = bpy.data.meshes.new("ClawMesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, segments=8, radius1=0.007, radius2=0.001, depth=0.036
    )
    for v in bm.verts:
        f = (v.co.z + 0.018) / 0.036
        v.co.y += f * f * 0.016
        v.co.z -= f * f * 0.012

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Claw", mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = claw_pos
    obj.rotation_euler = Euler((math.radians(75), 0, math.radians(8 * side_sign)), 'XYZ')
    return obj

def build_tiger():
    clear_scene()

    created_objects = []

    # 1. Main Torso + Neck + Skull + Muzzle Loft
    bm_body = bmesh.new()
    body_rings_def = [
        # Pelvis / Rump
        (Vector((0.0, -0.80, 0.58)), 0.16, 0.17, -0.25),
        (Vector((0.0, -0.62, 0.58)), 0.25, 0.23, -0.10),
        # Flank & Waist
        (Vector((0.0, -0.36, 0.57)), 0.21, 0.22, 0.00),
        # Chest & Ribcage
        (Vector((0.0, -0.10, 0.57)), 0.25, 0.27, 0.05),
        (Vector((0.0, 0.18, 0.59)), 0.29, 0.31, 0.10),
        # Shoulders & Withers Hump
        (Vector((0.0, 0.42, 0.62)), 0.27, 0.30, 0.05),
        # Upper Chest & Neck
        (Vector((0.0, 0.60, 0.64)), 0.21, 0.23, -0.15),
        (Vector((0.0, 0.74, 0.69)), 0.16, 0.19, -0.20),
        # Jaw Base & Skull
        (Vector((0.0, 0.88, 0.73)), 0.16, 0.17, -0.10),
        (Vector((0.0, 1.00, 0.75)), 0.17, 0.15, 0.00),
        # Snout Base & Muzzle
        (Vector((0.0, 1.12, 0.72)), 0.12, 0.12, 0.10),
        (Vector((0.0, 1.25, 0.69)), 0.08, 0.08, 0.20),
    ]
    loft_rings(bm_body, body_rings_def, num_verts=12, flatten_bottom=True)

    # Add Lower Jaw structure
    jaw_rings = [
        (Vector((0.0, 0.92, 0.66)), 0.11, 0.08, 0.0),
        (Vector((0.0, 1.08, 0.65)), 0.09, 0.06, 0.0),
        (Vector((0.0, 1.20, 0.64)), 0.06, 0.04, 0.0),
    ]
    loft_rings(bm_body, jaw_rings, num_verts=8)

    bmesh.ops.recalc_face_normals(bm_body, faces=bm_body.faces)
    mesh_body = bpy.data.meshes.new("BodyMesh")
    bm_body.to_mesh(mesh_body)
    bm_body.free()
    obj_body = bpy.data.objects.new("TigerBody", mesh_body)
    bpy.context.collection.objects.link(obj_body)
    created_objects.append(obj_body)

    # 2. Tail Loft
    bm_tail = bmesh.new()
    tail_rings = [
        (Vector((0.0, -0.80, 0.58)), 0.075, 0.075, 0.0),
        (Vector((0.0, -0.98, 0.46)), 0.060, 0.060, 0.0),
        (Vector((0.0, -1.18, 0.33)), 0.048, 0.048, 0.0),
        (Vector((0.0, -1.38, 0.24)), 0.038, 0.038, 0.0),
        (Vector((0.0, -1.56, 0.23)), 0.030, 0.030, 0.0),
        (Vector((0.0, -1.70, 0.30)), 0.022, 0.022, 0.0),
    ]
    loft_rings(bm_tail, tail_rings, num_verts=8)
    bmesh.ops.recalc_face_normals(bm_tail, faces=bm_tail.faces)
    mesh_tail = bpy.data.meshes.new("TailMesh")
    bm_tail.to_mesh(mesh_tail)
    bm_tail.free()
    obj_tail = bpy.data.objects.new("Tail", mesh_tail)
    bpy.context.collection.objects.link(obj_tail)
    created_objects.append(obj_tail)

    # 3. Muscular Anatomical Legs (Front & Rear, Left & Right)
    leg_paw_positions = []

    for side in [1.0, -1.0]:
        # Front Leg (Shoulder girdle -> Upper Arm -> Elbow -> Forearm -> Wrist -> Pastern)
        bm_fleg = bmesh.new()
        fleg_rings = [
            (Vector((0.24 * side, 0.38, 0.60)), 0.12, 0.14, 0.0),   # Shoulder root (merges seamlessly)
            (Vector((0.27 * side, 0.38, 0.48)), 0.10, 0.11, 0.0),   # Upper arm muscle
            (Vector((0.25 * side, 0.28, 0.35)), 0.08, 0.08, 0.0),   # Elbow joint (angled back)
            (Vector((0.23 * side, 0.32, 0.22)), 0.07, 0.07, 0.0),   # Forearm muscle
            (Vector((0.22 * side, 0.36, 0.11)), 0.055, 0.055, 0.0), # Wrist joint
            (Vector((0.22 * side, 0.40, 0.05)), 0.05, 0.05, 0.0),   # Front Pastern
        ]
        loft_rings(bm_fleg, fleg_rings, num_verts=10)
        bmesh.ops.recalc_face_normals(bm_fleg, faces=bm_fleg.faces)
        mesh_fleg = bpy.data.meshes.new("FLegMesh")
        bm_fleg.to_mesh(mesh_fleg)
        bm_fleg.free()
        obj_fleg = bpy.data.objects.new("FLeg", mesh_fleg)
        bpy.context.collection.objects.link(obj_fleg)
        created_objects.append(obj_fleg)
        leg_paw_positions.append((Vector((0.22 * side, 0.40, 0.025)), side))

        # Rear Leg (Hip / Rump root -> Thigh Knee -> Calf -> Hock Joint -> Rear Pastern)
        bm_rleg = bmesh.new()
        rleg_rings = [
            (Vector((0.21 * side, -0.62, 0.56)), 0.14, 0.15, 0.0),  # Hip root
            (Vector((0.25 * side, -0.40, 0.36)), 0.12, 0.11, 0.0),  # Stifle / Knee (angled forward)
            (Vector((0.23 * side, -0.52, 0.24)), 0.08, 0.08, 0.0),  # Calf muscle
            (Vector((0.22 * side, -0.64, 0.15)), 0.06, 0.06, 0.0),  # Hock joint (high rear ankle)
            (Vector((0.21 * side, -0.60, 0.05)), 0.05, 0.05, 0.0),  # Rear Pastern
        ]
        loft_rings(bm_rleg, rleg_rings, num_verts=10)
        bmesh.ops.recalc_face_normals(bm_rleg, faces=bm_rleg.faces)
        mesh_rleg = bpy.data.meshes.new("RLegMesh")
        bm_rleg.to_mesh(mesh_rleg)
        bm_rleg.free()
        obj_rleg = bpy.data.objects.new("RLeg", mesh_rleg)
        bpy.context.collection.objects.link(obj_rleg)
        created_objects.append(obj_rleg)
        leg_paw_positions.append((Vector((0.21 * side, -0.60, 0.025)), side))

    # 4. Paws & Claws
    claw_mat = create_claw_material()
    toe_offsets = [-0.038, -0.013, 0.013, 0.038]

    for paw_pos, side_sign in leg_paw_positions:
        paw_obj = create_paw_object(paw_pos, side_sign)
        created_objects.append(paw_obj)

        for i, dx in enumerate(toe_offsets):
            dy = 0.055 if (i == 1 or i == 2) else 0.045
            c_pos = Vector((paw_pos.x + dx * side_sign, paw_pos.y + dy + 0.015, paw_pos.z - 0.005))
            claw_obj = create_claw_object(c_pos, side_sign)
            claw_obj.data.materials.append(claw_mat)
            created_objects.append(claw_obj)

    # 5. Ears (Cupped Feline Structure)
    for side in [1.0, -1.0]:
        ear_obj = create_ear_object(side)
        created_objects.append(ear_obj)

    # 6. Eyes (Spheres set in head sockets)
    eye_mat = create_eye_material()
    eye_mesh = bpy.data.meshes.new("EyeMesh")
    bm_eye = bmesh.new()
    bmesh.ops.create_uvsphere(bm_eye, u_segments=16, v_segments=16, radius=0.026)
    bm_eye.to_mesh(eye_mesh)
    bm_eye.free()

    for side in [1.0, -1.0]:
        eye_obj = bpy.data.objects.new("TigerEye", eye_mesh)
        bpy.context.collection.objects.link(eye_obj)
        eye_obj.location = Vector((0.092 * side, 1.05, 0.74))
        eye_obj.rotation_euler = Euler((math.radians(15), 0, 0), 'XYZ')
        eye_obj.data.materials.append(eye_mat)
        created_objects.append(eye_obj)

    # 7. Combine into a unified single model
    bpy.ops.object.select_all(action='DESELECT')
    for obj in created_objects:
        obj.select_set(True)

    main_obj = obj_body
    bpy.context.view_layer.objects.active = main_obj
    bpy.ops.object.join()

    # Apply Smooth Shading
    for poly in main_obj.data.polygons:
        poly.use_smooth = True

    # Subdivision Surface Modifier
    subsurf = main_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Material & Particle Fur System
    tiger_mat = create_tiger_material()
    main_obj.data.materials.append(tiger_mat)

    fur_mod = main_obj.modifiers.new(name="TigerFur", type='PARTICLE_SYSTEM')
    if main_obj.particle_systems:
        psys = main_obj.particle_systems[-1]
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
