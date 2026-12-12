import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def create_claw_material():
    mat = bpy.data.materials.new(name="ClawMaterial")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.08, 0.08, 0.08, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.3
    return mat

def create_eye_material():
    mat = bpy.data.materials.new(name="EyeMaterial")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.95, 0.68, 0.08, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.15
        if 'Specular IOR Level' in bsdf.inputs:
            bsdf.inputs['Specular IOR Level'].default_value = 0.8
    return mat

def create_tiger_material():
    mat = bpy.data.materials.new(name="TigerFurMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out_node = nodes.new('ShaderNodeOutputMaterial')
    out_node.location = (900, 0)

    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.location = (650, 0)
    bsdf.inputs['Roughness'].default_value = 0.75
    links.new(bsdf.outputs['BSDF'], out_node.inputs['Surface'])

    tex_coord = nodes.new('ShaderNodeTexCoord')
    tex_coord.location = (-900, 0)

    sep_xyz = nodes.new('ShaderNodeSeparateXYZ')
    sep_xyz.location = (-700, 100)
    links.new(tex_coord.outputs['Object'], sep_xyz.inputs['Vector'])

    mapping = nodes.new('ShaderNodeMapping')
    mapping.location = (-700, -200)
    mapping.inputs['Scale'].default_value = (1.2, 7.5, 2.5)
    links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])

    noise = nodes.new('ShaderNodeTexNoise')
    noise.location = (-500, -200)
    noise.inputs['Scale'].default_value = 3.8
    noise.inputs['Detail'].default_value = 3.0
    noise.inputs['Distortion'].default_value = 1.8
    links.new(mapping.outputs['Vector'], noise.inputs['Vector'])

    wave = nodes.new('ShaderNodeTexWave')
    wave.location = (-300, -200)
    wave.wave_type = 'RINGS'
    wave.bands_direction = 'Y'
    wave.inputs['Scale'].default_value = 4.2
    wave.inputs['Distortion'].default_value = 2.0
    wave.inputs['Detail'].default_value = 2.0
    links.new(noise.outputs['Color'], wave.inputs['Vector'])

    ramp_stripes = nodes.new('ShaderNodeValToRGB')
    ramp_stripes.location = (-100, -200)
    ramp_stripes.color_ramp.elements[0].position = 0.44
    ramp_stripes.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp_stripes.color_ramp.elements[1].position = 0.54
    ramp_stripes.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    links.new(wave.outputs['Color'], ramp_stripes.inputs['Fac'])

    ramp_belly = nodes.new('ShaderNodeValToRGB')
    ramp_belly.location = (-400, 200)
    ramp_belly.color_ramp.elements[0].position = 0.35
    ramp_belly.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
    ramp_belly.color_ramp.elements[1].position = 0.52
    ramp_belly.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    links.new(sep_xyz.outputs['Z'], ramp_belly.inputs['Fac'])

    mix_base = nodes.new('ShaderNodeMixRGB')
    mix_base.location = (150, 150)
    mix_base.blend_type = 'MIX'
    mix_base.inputs['Color1'].default_value = (0.86, 0.30, 0.06, 1.0)
    mix_base.inputs['Color2'].default_value = (0.93, 0.90, 0.82, 1.0)
    links.new(ramp_belly.outputs['Color'], mix_base.inputs['Fac'])

    mix_stripes = nodes.new('ShaderNodeMixRGB')
    mix_stripes.location = (400, 0)
    mix_stripes.blend_type = 'MIX'
    mix_stripes.inputs['Color2'].default_value = (0.02, 0.02, 0.02, 1.0)
    links.new(mix_base.outputs['Color'], mix_stripes.inputs['Color1'])
    links.new(ramp_stripes.outputs['Color'], mix_stripes.inputs['Fac'])

    links.new(mix_stripes.outputs['Color'], bsdf.inputs['Base Color'])

    return mat

def build_tiger():
    clear_scene()

    bm = bmesh.new()

    # Central anatomical spine rings (crouching posture)
    spine_rings_def = [
        (Vector((0.0, 1.16, 0.58)), 0.075, 0.065, 0.1),
        (Vector((0.0, 1.04, 0.62)), 0.125, 0.105, 0.0),
        (Vector((0.0, 0.88, 0.66)), 0.165, 0.145, -0.1),
        (Vector((0.0, 0.74, 0.65)), 0.150, 0.135, -0.2),
        (Vector((0.0, 0.60, 0.62)), 0.135, 0.135, -0.1),
        (Vector((0.0, 0.44, 0.64)), 0.200, 0.215, 0.0),
        (Vector((0.0, 0.20, 0.60)), 0.225, 0.235, 0.1),
        (Vector((0.0, -0.08, 0.55)), 0.185, 0.205, 0.1),
        (Vector((0.0, -0.34, 0.56)), 0.195, 0.205, 0.0),
        (Vector((0.0, -0.56, 0.57)), 0.185, 0.195, -0.1),
        (Vector((0.0, -0.74, 0.53)), 0.095, 0.095, -0.2),
        (Vector((0.0, -0.94, 0.42)), 0.068, 0.068, -0.4),
        (Vector((0.0, -1.16, 0.32)), 0.052, 0.052, -0.2),
        (Vector((0.0, -1.36, 0.30)), 0.040, 0.040, 0.2),
        (Vector((0.0, -1.52, 0.38)), 0.028, 0.028, 0.5),
    ]

    segments_count = 14
    prev_ring = None
    all_body_rings = []

    for center, rx, rz, tilt in spine_rings_def:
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
        all_body_rings.append(ring)

        if prev_ring:
            for i in range(segments_count):
                i_next = (i + 1) % segments_count
                bm.faces.new((prev_ring[i], prev_ring[i_next], ring[i_next], ring[i]))
        prev_ring = ring

    bm.faces.new(all_body_rings[0])
    bm.faces.new(reversed(all_body_rings[-1]))

    # Thick muscular legs in crouched stance
    leg_configs = [
        # Front Left
        [
            (Vector((0.21, 0.42, 0.54)), 0.12, 0.13),
            (Vector((0.23, 0.35, 0.36)), 0.095, 0.095),
            (Vector((0.21, 0.42, 0.20)), 0.075, 0.075),
            (Vector((0.20, 0.46, 0.08)), 0.065, 0.065),
            (Vector((0.20, 0.48, 0.02)), 0.09, 0.05),
        ],
        # Front Right
        [
            (Vector((-0.21, 0.42, 0.54)), 0.12, 0.13),
            (Vector((-0.23, 0.35, 0.36)), 0.095, 0.095),
            (Vector((-0.21, 0.42, 0.20)), 0.075, 0.075),
            (Vector((-0.20, 0.46, 0.08)), 0.065, 0.065),
            (Vector((-0.20, 0.48, 0.02)), 0.09, 0.05),
        ],
        # Rear Left
        [
            (Vector((0.19, -0.45, 0.52)), 0.14, 0.14),
            (Vector((0.24, -0.28, 0.32)), 0.11, 0.10),
            (Vector((0.21, -0.48, 0.18)), 0.075, 0.075),
            (Vector((0.20, -0.46, 0.08)), 0.065, 0.065),
            (Vector((0.20, -0.48, 0.02)), 0.09, 0.05),
        ],
        # Rear Right
        [
            (Vector((-0.19, -0.45, 0.52)), 0.14, 0.14),
            (Vector((-0.24, -0.28, 0.32)), 0.11, 0.10),
            (Vector((-0.21, -0.48, 0.18)), 0.075, 0.075),
            (Vector((-0.20, -0.46, 0.08)), 0.065, 0.065),
            (Vector((-0.20, -0.48, 0.02)), 0.09, 0.05),
        ],
    ]

    leg_seg_count = 10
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

    # Cupped feline ears
    for side in [1.0, -1.0]:
        ear_base_x = 0.11 * side
        ear_base = [
            bm.verts.new((ear_base_x - 0.03*side, 0.74, 0.72)),
            bm.verts.new((ear_base_x + 0.04*side, 0.73, 0.71)),
            bm.verts.new((ear_base_x + 0.02*side, 0.79, 0.70)),
            bm.verts.new((ear_base_x - 0.03*side, 0.79, 0.71)),
        ]
        ear_tip = bm.verts.new((ear_base_x + 0.03*side, 0.75, 0.82))
        for i in range(4):
            i_next = (i + 1) % 4
            bm.faces.new((ear_base[i], ear_base[i_next], ear_tip))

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

    # Claws on paws
    claw_mesh = bpy.data.meshes.new("ClawMesh")
    claw_bm = bmesh.new()
    bmesh.ops.create_cone(
        claw_bm,
        cap_ends=True,
        segments=8,
        radius1=0.007,
        radius2=0.001,
        depth=0.032
    )
    for v in claw_bm.verts:
        factor = (v.co.z + 0.016) / 0.032
        v.co.y += factor * factor * 0.012
        v.co.z -= factor * factor * 0.008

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
    bmesh.ops.create_uvsphere(eye_bm, u_segments=16, v_segments=16, radius=0.024)
    eye_bm.to_mesh(eye_mesh)
    eye_bm.free()

    for eye_x in [0.092, -0.092]:
        eye_obj = bpy.data.objects.new("TigerEye", eye_mesh)
        bpy.context.collection.objects.link(eye_obj)
        eye_obj.location = Vector((eye_x, 0.94, 0.67))
        eye_obj.rotation_euler = Euler((math.radians(15), 0, 0), 'XYZ')
        eye_obj.data.materials.append(eye_material)

    # Materials & Particle Hair System
    tiger_mat = create_tiger_material()
    body_obj.data.materials.append(tiger_mat)

    fur_mod = body_obj.modifiers.new(name="TigerFur", type='PARTICLE_SYSTEM')
    psys = body_obj.particle_systems[-1]
    pset = psys.settings

    pset.type = 'HAIR'
    pset.count = 7500
    pset.hair_step = 4
    pset.hair_length = 0.048
    pset.child_type = 'INTERPOLATED'
    pset.rendered_child_count = 10
    pset.child_nbr = 5
    pset.clump_factor = 0.15
    pset.clump_shape = 0.4
    pset.rough_uniform = 0.012
    pset.rough_endpoint = 0.018
    pset.rough_random = 0.008

if __name__ == "__main__":
    build_tiger()