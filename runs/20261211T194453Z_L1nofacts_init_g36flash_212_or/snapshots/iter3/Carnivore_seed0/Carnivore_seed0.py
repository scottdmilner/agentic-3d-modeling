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
            dz_raw *= 0.80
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

def create_head_mesh():
    bm = bmesh.new()
    
    # 1. Broad Cranium (Skull)
    cr_res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.16)
    for v in cr_res['verts']:
        v.co.x *= 1.15
        v.co.y *= 1.05
        v.co.z *= 0.90
        v.co += Vector((0.0, 0.88, 0.58))
        
    # 2. Defined Upper Muzzle / Snout Box
    mz_res = bmesh.ops.create_cube(bm, size=1.0)
    for v in mz_res['verts']:
        x = v.co.x * 0.15
        y = (v.co.y + 0.5) * 0.22 + 0.94
        z = v.co.z * 0.12 + 0.54
        if v.co.y > 0:
            x *= 0.75
            z *= 0.85
        v.co = Vector((x, y, z))

    # 3. Lower Jaw / Mandible
    jw_res = bmesh.ops.create_cube(bm, size=1.0)
    for v in jw_res['verts']:
        x = v.co.x * 0.12
        y = (v.co.y + 0.5) * 0.20 + 0.94
        z = v.co.z * 0.08 + 0.45
        if v.co.y > 0:
            x *= 0.70
        v.co = Vector((x, y, z))

    # 4. Nose Pad Tip
    ns_res = bmesh.ops.create_cube(bm, size=1.0)
    for v in ns_res['verts']:
        x = v.co.x * 0.06
        y = (v.co.y + 0.5) * 0.04 + 1.15
        z = v.co.z * 0.04 + 0.58
        v.co = Vector((x, y, z))

    # 5. Distinct Feline Ears (Left & Right)
    for side in [1.0, -1.0]:
        ear_bm = bmesh.new()
        bmesh.ops.create_cone(ear_bm, cap_ends=True, segments=8, radius1=0.06, radius2=0.01, depth=0.12)
        for v in ear_bm.verts:
            v.co.y *= 0.4
            if v.co.z > 0:
                v.co.y += (v.co.z / 0.12) * 0.02
        
        rot = Euler((math.radians(15), math.radians(-20 * side), math.radians(-15 * side)), 'XYZ').to_matrix().to_4x4()
        trans = Matrix.Translation(Vector((0.14 * side, 0.87, 0.69)))
        ear_bm.transform(trans @ rot)
        
        temp_m = bpy.data.meshes.new("temp_ear")
        ear_bm.to_mesh(temp_m)
        ear_bm.free()
        bm.from_mesh(temp_m)
        bpy.data.meshes.remove(temp_m)

    # 6. Eye Orbs in sockets
    for side in [1.0, -1.0]:
        eye_bm = bmesh.new()
        bmesh.ops.create_icosphere(eye_bm, subdivisions=2, radius=0.028)
        trans = Matrix.Translation(Vector((0.095 * side, 1.01, 0.60)))
        eye_bm.transform(trans)
        temp_m = bpy.data.meshes.new("temp_eye")
        eye_bm.to_mesh(temp_m)
        eye_bm.free()
        bm.from_mesh(temp_m)
        bpy.data.meshes.remove(temp_m)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("HeadMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_torso_mesh():
    bm = bmesh.new()
    torso_rings = [
        (Vector((0.0, -0.75, 0.50)), 0.17, 0.18, -0.15),
        (Vector((0.0, -0.58, 0.52)), 0.24, 0.23, -0.05),
        (Vector((0.0, -0.32, 0.50)), 0.21, 0.21,  0.00),
        (Vector((0.0, -0.05, 0.49)), 0.26, 0.26,  0.05),
        (Vector((0.0,  0.22, 0.51)), 0.29, 0.31,  0.08),
        (Vector((0.0,  0.48, 0.53)), 0.24, 0.27,  0.05),
        (Vector((0.0,  0.68, 0.55)), 0.18, 0.21, -0.10),
        (Vector((0.0,  0.82, 0.57)), 0.15, 0.17, -0.15),
    ]
    loft_rings(bm, torso_rings, num_verts=14, flatten_bottom=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("TorsoMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_leg_mesh(is_front, side):
    bm = bmesh.new()
    if is_front:
        rings_def = [
            (Vector((0.24 * side, 0.45, 0.51)), 0.11, 0.13, 0.0),
            (Vector((0.27 * side, 0.42, 0.40)), 0.095, 0.10, 0.0),
            (Vector((0.26 * side, 0.36, 0.28)), 0.075, 0.075, 0.0),
            (Vector((0.25 * side, 0.40, 0.17)), 0.065, 0.065, 0.0),
            (Vector((0.25 * side, 0.44, 0.07)), 0.05, 0.05, 0.0),
        ]
    else:
        rings_def = [
            (Vector((0.22 * side, -0.58, 0.49)), 0.13, 0.14, 0.0),
            (Vector((0.26 * side, -0.38, 0.34)), 0.11, 0.10, 0.0),
            (Vector((0.24 * side, -0.52, 0.22)), 0.075, 0.075, 0.0),
            (Vector((0.23 * side, -0.62, 0.13)), 0.058, 0.058, 0.0),
            (Vector((0.22 * side, -0.59, 0.07)), 0.05, 0.05, 0.0),
        ]
    
    loft_rings(bm, rings_def, num_verts=10, cap_ends=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("LegMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_paw_mesh(paw_center, side_sign=1.0):
    bm = bmesh.new()
    pad_res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.065)
    for v in pad_res['verts']:
        v.co.x *= 1.20
        v.co.y *= 1.25
        v.co.z *= 0.45
        v.co += paw_center

    toe_offsets = [-0.040, -0.014, 0.014, 0.040]
    for i, dx in enumerate(toe_offsets):
        dy = 0.055 if (i == 1 or i == 2) else 0.045
        toe_c = Vector((paw_center.x + dx * side_sign, paw_center.y + dy, paw_center.z - 0.008))
        
        toe_bm = bmesh.new()
        bmesh.ops.create_icosphere(toe_bm, subdivisions=2, radius=0.024)
        for v in toe_bm.verts:
            v.co.x *= 0.90
            v.co.y *= 1.20
            v.co.z *= 0.70
            v.co += toe_c
        
        claw_bm = bmesh.new()
        bmesh.ops.create_cone(claw_bm, cap_ends=True, segments=8, radius1=0.008, radius2=0.001, depth=0.038)
        for v in claw_bm.verts:
            f = (v.co.z + 0.019) / 0.038
            v.co.y += f * f * 0.018
            v.co.z -= f * f * 0.015
        
        c_trans = Matrix.Translation(Vector((toe_c.x, toe_c.y + 0.022, toe_c.z - 0.004)))
        c_rot = Euler((math.radians(65), 0, math.radians(6 * side_sign * (1 if dx > 0 else -1))), 'XYZ').to_matrix().to_4x4()
        claw_bm.transform(c_trans @ c_rot)

        temp_m2 = bpy.data.meshes.new("temp_c")
        claw_bm.to_mesh(temp_m2)
        claw_bm.free()
        toe_bm.from_mesh(temp_m2)
        bpy.data.meshes.remove(temp_m2)

        temp_m = bpy.data.meshes.new("temp_t")
        toe_bm.to_mesh(temp_m)
        toe_bm.free()
        bm.from_mesh(temp_m)
        bpy.data.meshes.remove(temp_m)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("PawMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_tail_mesh():
    bm = bmesh.new()
    tail_rings = [
        (Vector((0.0, -0.75, 0.50)), 0.075, 0.075, 0.0),
        (Vector((0.0, -0.95, 0.42)), 0.060, 0.060, 0.0),
        (Vector((0.0, -1.15, 0.30)), 0.048, 0.048, 0.0),
        (Vector((0.0, -1.35, 0.20)), 0.040, 0.040, 0.0),
        (Vector((0.0, -1.55, 0.18)), 0.032, 0.032, 0.0),
        (Vector((0.0, -1.72, 0.24)), 0.025, 0.025, 0.0),
    ]
    loft_rings(bm, tail_rings, num_verts=8, cap_ends=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("TailMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_tiger():
    clear_scene()

    created_objects = []

    # Head
    head_mesh = create_head_mesh()
    head_obj = bpy.data.objects.new("TigerHead", head_mesh)
    bpy.context.collection.objects.link(head_obj)
    created_objects.append(head_obj)

    # Torso
    torso_mesh = create_torso_mesh()
    torso_obj = bpy.data.objects.new("TigerTorso", torso_mesh)
    bpy.context.collection.objects.link(torso_obj)
    created_objects.append(torso_obj)

    # Tail
    tail_mesh = create_tail_mesh()
    tail_obj = bpy.data.objects.new("TigerTail", tail_mesh)
    bpy.context.collection.objects.link(tail_obj)
    created_objects.append(tail_obj)

    # EXACTLY 4 Legs & Paws (2 Front, 2 Rear)
    front_paws = [
        (Vector((0.25, 0.48, 0.03)), 1.0),
        (Vector((-0.25, 0.48, 0.03)), -1.0)
    ]
    for paw_pos, side in front_paws:
        leg_mesh = create_leg_mesh(is_front=True, side=side)
        leg_obj = bpy.data.objects.new("FrontLeg", leg_mesh)
        bpy.context.collection.objects.link(leg_obj)
        created_objects.append(leg_obj)

        paw_mesh = create_paw_mesh(paw_pos, side_sign=side)
        paw_obj = bpy.data.objects.new("FrontPaw", paw_mesh)
        bpy.context.collection.objects.link(paw_obj)
        created_objects.append(paw_obj)

    rear_paws = [
        (Vector((0.23, -0.59, 0.03)), 1.0),
        (Vector((-0.23, -0.59, 0.03)), -1.0)
    ]
    for paw_pos, side in rear_paws:
        leg_mesh = create_leg_mesh(is_front=False, side=side)
        leg_obj = bpy.data.objects.new("RearLeg", leg_mesh)
        bpy.context.collection.objects.link(leg_obj)
        created_objects.append(leg_obj)

        paw_mesh = create_paw_mesh(paw_pos, side_sign=side)
        paw_obj = bpy.data.objects.new("RearPaw", paw_mesh)
        bpy.context.collection.objects.link(paw_obj)
        created_objects.append(paw_obj)

    # Combine into single unified mesh
    bpy.ops.object.select_all(action='DESELECT')
    for obj in created_objects:
        obj.select_set(True)

    main_obj = torso_obj
    bpy.context.view_layer.objects.active = main_obj
    bpy.ops.object.join()
    main_obj.name = "Tiger"

    # Smooth shading
    for poly in main_obj.data.polygons:
        poly.use_smooth = True

    # Subdivision Surface Modifier
    subsurf = main_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Material & Particle Hair Fur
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
