import bpy
import bmesh
import math
from mathutils import Vector, Euler

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_material(name, color, roughness=0.5, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat

def setup_materials():
    mats = {}
    # Salmon-pink beak
    mats['beak'] = create_material('BeakMat', (0.95, 0.45, 0.40, 1.0), roughness=0.3)
    # Glossy black eye
    mats['eye'] = create_material('EyeMat', (0.01, 0.01, 0.01, 1.0), roughness=0.05)
    # Orange-red feet & legs
    mats['foot'] = create_material('FootMat', (0.90, 0.25, 0.08, 1.0), roughness=0.4)
    # Body - Pale gray (chest and head)
    mats['body_pale'] = create_material('BodyPaleMat', (0.80, 0.82, 0.85, 1.0), roughness=0.75)
    # Body - Dark charcoal (back)
    mats['body_dark'] = create_material('BodyDarkMat', (0.12, 0.13, 0.15, 1.0), roughness=0.7)
    # Wings - Dark charcoal/black
    mats['wing_dark'] = create_material('WingDarkMat', (0.08, 0.09, 0.10, 1.0), roughness=0.6)
    # Wing highlights - White
    mats['wing_white'] = create_material('WingWhiteMat', (0.95, 0.95, 0.95, 1.0), roughness=0.6)
    return mats

def build_bird_body(mats):
    mesh = bpy.data.meshes.new('BirdBodyMesh')
    obj = bpy.data.objects.new('BirdBody', mesh)
    bpy.context.scene.collection.objects.link(obj)

    bm = bmesh.new()

    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=3, use_grid_fill=True)

    for v in bm.verts:
        v.co = v.co.normalized() * 0.5

        nx, ny, nz = v.co.x, v.co.y, v.co.z

        if nz > 0.05:
            # Head and neck tapering and slight forward shift
            neck_factor = 1.0 - 0.25 * math.exp(-((nz - 0.25)**2) / 0.02)
            nx *= neck_factor
            ny *= neck_factor
            ny += (nz - 0.05) * 0.25
            nz = 0.05 + (nz - 0.05) * 1.15
        else:
            # Plump chest and belly
            if ny > 0:
                ny *= 1.35
            nz *= 1.25
            nx *= 1.15

        # Extend rear lower body toward tail base
        if ny < 0 and nz < 0.2:
            ny *= 1.35
            nz *= 0.85

        v.co.x = nx * 0.75
        v.co.y = ny * 0.85
        v.co.z = nz * 0.9 + 0.65

    obj.data.materials.append(mats['body_pale'])
    obj.data.materials.append(mats['body_dark'])

    bm.faces.ensure_lookup_table()
    for f in bm.faces:
        f.smooth = True
        center = f.calc_center_median()
        if center.y < -0.05 and center.z < 0.8:
            f.material_index = 1
        else:
            f.material_index = 0

    bm.to_mesh(mesh)
    bm.free()

    subd = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subd.levels = 2
    subd.render_levels = 2

    return obj

def build_tail(mats, parent):
    mesh = bpy.data.meshes.new('TailMesh')
    obj = bpy.data.objects.new('Tail', mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent

    bm = bmesh.new()
    
    grid = bmesh.ops.create_grid(bm, x_segments=6, y_segments=8, size=0.2)
    
    for v in bm.verts:
        # Normalize y coordinate from [-0.1, 0.1] to param t in [0.0, 1.0]
        t = max(0.0, min(1.0, (v.co.y + 0.1) / 0.2))
        x = v.co.x
        
        fan_x = x * (1.0 + t * 0.8)
        curve_z = -0.08 * (t ** 1.8)
        
        tail_y = -0.30 - t * 0.45
        tail_z = 0.55 + curve_z
        
        v.co = Vector((fan_x * 0.7, tail_y, tail_z))

    res = bmesh.ops.extrude_face_region(bm, faces=bm.faces)
    extruded_verts = [v for v in res['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=Vector((0, 0, -0.012)), verts=extruded_verts)

    for f in bm.faces:
        f.smooth = True

    obj.data.materials.append(mats['body_dark'])
    
    bm.to_mesh(mesh)
    bm.free()

    subd = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subd.levels = 2

    return obj

def build_beak(mats, parent):
    mesh = bpy.data.meshes.new('BeakMesh')
    obj = bpy.data.objects.new('Beak', mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent

    bm = bmesh.new()

    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=8, radius1=0.045, radius2=0.005, depth=0.16)

    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        t = max(0.0, min(1.0, (z + 0.08) / 0.16))
        
        y_offset = -0.035 * (t ** 2.0)
        x_scale = (1.0 - 0.15 * t)

        v.co = Vector((x * x_scale, z + 0.20, y + y_offset + 0.82))

    for f in bm.faces:
        f.smooth = True

    obj.data.materials.append(mats['beak'])

    bm.to_mesh(mesh)
    bm.free()

    subd = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subd.levels = 2

    return obj

def build_eyes(mats, parent):
    for side in [-1, 1]:
        mesh = bpy.data.meshes.new(f'EyeMesh_{side}')
        obj = bpy.data.objects.new(f'Eye_{side}', mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = parent

        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=12, radius=0.028)
        
        bmesh.ops.scale(bm, vec=Vector((0.8, 1.0, 1.0)), verts=bm.verts)

        for f in bm.faces:
            f.smooth = True
        
        bm.to_mesh(mesh)
        bm.free()

        obj.location = Vector((side * 0.105, 0.13, 0.84))
        obj.rotation_euler = Euler((0, 0, math.radians(side * 15)))
        obj.data.materials.append(mats['eye'])

def build_wing(mats, parent, side=1):
    mesh = bpy.data.meshes.new(f'WingMesh_{side}')
    obj = bpy.data.objects.new(f'Wing_{side}', mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent

    bm = bmesh.new()

    grid = bmesh.ops.create_grid(bm, x_segments=6, y_segments=10, size=0.25)
    
    for v in bm.verts:
        len_t = max(0.0, min(1.0, (v.co.y + 0.125) / 0.25))
        x_norm = v.co.x / 0.125
        
        wing_x = side * (0.22 + 0.06 * math.sin(len_t * math.pi) - 0.10 * len_t)
        wing_y = 0.15 - len_t * 0.65
        wing_z = 0.70 - 0.22 * len_t + 0.05 * math.cos(x_norm * 1.5)
        
        wing_x += side * x_norm * 0.04 * (1.0 - len_t * 0.6)
        
        v.co = Vector((wing_x, wing_y, wing_z))

    res = bmesh.ops.extrude_face_region(bm, faces=bm.faces)
    extruded_verts = [v for v in res['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=Vector((-side * 0.018, 0, -0.005)), verts=extruded_verts)

    obj.data.materials.append(mats['wing_dark'])
    obj.data.materials.append(mats['wing_white'])

    bm.faces.ensure_lookup_table()
    for f in bm.faces:
        f.smooth = True
        center = f.calc_center_median()
        # White feather highlight spots across wing covert/tip region
        if (len_t > 0.35 and (f.index % 5 == 0 or f.index % 7 == 0)) or center.y < -0.38:
            f.material_index = 1
        else:
            f.material_index = 0

    bm.to_mesh(mesh)
    bm.free()

    subd = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subd.levels = 2

    return obj

def build_single_toe(bm, start_pos, direction, length, radius, segments=4):
    curr_pos = start_pos.copy()
    dir_norm = direction.normalized()
    seg_len = length / segments
    
    prev_ring = []
    
    up = Vector((0, 0, 1))
    side = dir_norm.cross(up)
    if side.length < 0.001:
        side = Vector((1, 0, 0))
    else:
        side.normalize()
    actual_up = side.cross(dir_norm).normalized()

    num_verts = 6
    for i in range(segments + 1):
        t = i / segments
        r = radius * (1.0 - 0.3 * t)
        if i == segments:
            r = radius * 0.35
            
        ring = []
        for j in range(num_verts):
            angle = (2.0 * math.pi * j) / num_verts
            offset = (side * math.cos(angle) + actual_up * math.sin(angle)) * r
            v = bm.verts.new(curr_pos + offset)
            ring.append(v)
            
        if prev_ring:
            for j in range(num_verts):
                j_next = (j + 1) % num_verts
                bm.faces.new([prev_ring[j], prev_ring[j_next], ring[j_next], ring[j]])
                
        prev_ring = ring
        
        step_dir = dir_norm + Vector((0, 0, -0.12 * t))
        curr_pos += step_dir.normalized() * seg_len

    # Add claw tip
    claw_dir = (dir_norm + Vector((0, 0, -0.6))).normalized()
    claw_len = length * 0.3
    claw_tip = curr_pos + claw_dir * claw_len
    tip_v = bm.verts.new(claw_tip)
    for j in range(num_verts):
        j_next = (j + 1) % num_verts
        bm.faces.new([prev_ring[j], prev_ring[j_next], tip_v])

def build_legs_and_feet(mats, parent):
    mesh = bpy.data.meshes.new('LegsFeetMesh')
    obj = bpy.data.objects.new('LegsFeet', mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent

    bm = bmesh.new()

    for side in [-1, 1]:
        hip_pos = Vector((side * 0.11, 0.02, 0.42))
        foot_center = Vector((side * 0.12, 0.04, 0.03))
        
        leg_dir = (foot_center - hip_pos).normalized()
        leg_len = (foot_center - hip_pos).length
        
        segments = 5
        prev_ring = []
        for i in range(segments + 1):
            t = i / segments
            pos = hip_pos + leg_dir * (leg_len * t)
            r = 0.020 * (1.1 - 0.25 * t)
            
            ring = []
            for j in range(6):
                angle = (2.0 * math.pi * j) / 6
                offset = Vector((math.cos(angle) * r, math.sin(angle) * r, 0))
                v = bm.verts.new(pos + offset)
                ring.append(v)
                
            if prev_ring:
                for j in range(6):
                    j_next = (j + 1) % 6
                    bm.faces.new([prev_ring[j], prev_ring[j_next], ring[j_next], ring[j]])
            prev_ring = ring

        ankle_pos = foot_center
        
        toe_configs = [
            (Vector((side * 0.35, 0.9, -0.1)), 0.14, 0.014),
            (Vector((0.0, 1.0, -0.1)), 0.17, 0.015),
            (Vector((-side * 0.35, 0.9, -0.1)), 0.13, 0.014),
            (Vector((0.0, -0.9, -0.1)), 0.10, 0.013)
        ]
        
        for dir_vec, length, radius in toe_configs:
            build_single_toe(bm, ankle_pos, dir_vec.normalized(), length, radius)

    for f in bm.faces:
        f.smooth = True

    obj.data.materials.append(mats['foot'])

    bm.to_mesh(mesh)
    bm.free()

    subd = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subd.levels = 1

    return obj

def main():
    clear_scene()
    
    mats = setup_materials()
    
    body = build_bird_body(mats)
    tail = build_tail(mats, body)
    beak = build_beak(mats, body)
    build_eyes(mats, body)
    
    build_wing(mats, body, side=-1)
    build_wing(mats, body, side=1)
    
    build_legs_and_feet(mats, body)

    bpy.context.view_layer.update()

if __name__ == '__main__':
    main()