import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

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
    mats['beak'] = create_material('BeakMat', (0.95, 0.42, 0.38, 1.0), roughness=0.3)
    # Glossy black eye
    mats['eye'] = create_material('EyeMat', (0.01, 0.01, 0.01, 1.0), roughness=0.05)
    # Orange-red feet
    mats['foot'] = create_material('FootMat', (0.88, 0.22, 0.08, 1.0), roughness=0.4)
    # Dark claws
    mats['claw'] = create_material('ClawMat', (0.1, 0.09, 0.08, 1.0), roughness=0.3)
    # Body - Pale gray (head/chest)
    mats['body_pale'] = create_material('BodyPaleMat', (0.75, 0.77, 0.80, 1.0), roughness=0.8)
    # Body - Dark charcoal (back)
    mats['body_dark'] = create_material('BodyDarkMat', (0.12, 0.13, 0.15, 1.0), roughness=0.7)
    # Wings - Dark charcoal/black
    mats['wing_dark'] = create_material('WingDarkMat', (0.08, 0.09, 0.10, 1.0), roughness=0.6)
    # Wing highlights - White
    mats['wing_white'] = create_material('WingWhiteMat', (0.92, 0.93, 0.95, 1.0), roughness=0.6)
    return mats

def build_bird_body(mats):
    # Base quad sphere for body/head integration
    mesh = bpy.data.meshes.new('BirdBodyMesh')
    obj = bpy.data.objects.new('BirdBody', mesh)
    bpy.context.scene.collection.objects.link(obj)

    bm = bmesh.new()

    # Create a base cube and subdivide for clean quad sphere structure
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide(bm, verts=bm.verts, edges=bm.edges, faces=bm.faces, cuts=3)

    # Deform vertices into a plump perching shorebird/gull body & head
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        
        # Spherize base shape slightly
        v.co = v.co.normalized() * 0.5

        # Re-read normalized components
        nx, ny, nz = v.co.x, v.co.y, v.co.z

        # Shape proportions
        # Head vs Body taper along Z
        if nz > 0.1:
            # Head and neck
            # Taper inward slightly at neck, expand at head
            neck_factor = 1.0 - 0.25 * math.exp(-((nz - 0.25)**2) / 0.02)
            nx *= neck_factor
            ny *= neck_factor
            # Shift head slightly forward (+Y)
            ny += (nz - 0.1) * 0.25
            nz = 0.1 + (nz - 0.1) * 1.1
        else:
            # Plump belly and chest
            # Chest bulges forward (+Y), belly bulges down (-Z)
            if ny > 0:
                ny *= 1.35  # Prominent rounded chest
            nz *= 1.25
            nx *= 1.15  # Plump width

        # Extend back towards tail in lower rear
        if ny < 0 and nz < 0.2:
            ny *= 1.4
            nz *= 0.85

        v.co.x = nx * 0.75
        v.co.y = ny * 0.85
        v.co.z = nz * 0.9 + 0.65  # Center height off ground

    # Assign materials based on vertex position (Pale chest/head, Dark back)
    obj.data.materials.append(mats['body_pale'])
    obj.data.materials.append(mats['body_dark'])

    bm.faces.ensure_lookup_table()
    for f in bm.faces:
        center = f.calc_center_median()
        # Back region gets dark charcoal, chest/head gets pale gray
        if center.y < -0.05 and center.z < 0.8:
            f.material_index = 1
        else:
            f.material_index = 0

    bm.to_mesh(mesh)
    bm.free()

    # Add Subdivision Surface for organic smoothness
    subd = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subd.levels = 2
    subd.render_levels = 2

    # Shade smooth
    for p in mesh.polygons:
        p.use_smooth = True

    return obj

def build_tail(mats, parent):
    mesh = bpy.data.meshes.new('TailMesh')
    obj = bpy.data.objects.new('Tail', mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent

    bm = bmesh.new()
    
    # Create flattened tail feathers extending from lower rear body
    grid = bmesh.ops.create_grid(bm, x_segments=4, y_segments=6, size=0.2)
    
    for v in bm.verts:
        # Orient along Y (length) and X (width)
        # Shift origin to base of tail
        y = v.co.y + 0.2
        x = v.co.x
        
        # Fan out towards tip
        x *= (1.0 + y * 1.2)
        
        # Curving slightly downwards at tip
        z = -0.15 * (y ** 1.8)
        
        # Taper thick base to thin edge
        v.co = Vector((x * 0.8, -y * 1.6 - 0.35, z + 0.52))

    # Extrude slightly for thickness
    res = bmesh.ops.extrude_face_region(bm, faces=bm.faces)
    extruded_verts = [v for v in res['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=Vector((0, 0, -0.015)), verts=extruded_verts)

    obj.data.materials.append(mats['body_dark'])
    
    bm.to_mesh(mesh)
    bm.free()

    subd = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subd.levels = 2
    for p in mesh.polygons:
        p.use_smooth = True

    return obj

def build_beak(mats, parent):
    mesh = bpy.data.meshes.new('BeakMesh')
    obj = bpy.data.objects.new('Beak', mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent

    bm = bmesh.new()

    # Cone profile for short, slightly curved beak
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=8, radius1=0.055, radius2=0.005, depth=0.18)

    # Curve beak downwards slightly
    for v in bm.verts:
        # Align along Y axis
        x, y, z = v.co.x, v.co.z, v.co.y
        
        # Progress along length (0 at base, 1 at tip)
        t = (z + 0.09) / 0.18
        
        # Slight downward hook near tip
        y -= 0.04 * (t ** 2.2)
        # Flatten side-to-side slightly
        x *= (1.0 - 0.2 * t)

        # Reposition relative to bird head
        v.co = Vector((x, z + 0.22, y + 0.84))

    obj.data.materials.append(mats['beak'])

    bm.to_mesh(mesh)
    bm.free()

    subd = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subd.levels = 2
    for p in mesh.polygons:
        p.use_smooth = True

    return obj

def build_eyes(mats, parent):
    for side in [-1, 1]:
        mesh = bpy.data.meshes.new(f'EyeMesh_{side}')
        obj = bpy.data.objects.new(f'Eye_{side}', mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = parent

        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=12, radius=0.028)
        
        # Scale slightly horizontally
        bmesh.ops.scale(bm, vec=Vector((0.8, 1.0, 1.0)), verts=bm.verts)
        
        bm.to_mesh(mesh)
        bm.free()

        obj.location = Vector((side * 0.105, 0.14, 0.85))
        obj.rotation_euler = Euler((0, 0, math.radians(side * 15)))
        obj.data.materials.append(mats['eye'])

        for p in mesh.polygons:
            p.use_smooth = True

def build_wing(mats, parent, side=1):
    # Model one folded wing hugging the side/back
    mesh = bpy.data.meshes.new(f'WingMesh_{side}')
    obj = bpy.data.objects.new(f'Wing_{side}', mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent

    bm = bmesh.new()

    # Create folded wing body using structured extruded layers for feathers
    # Base wing shoulder pad
    grid = bmesh.ops.create_grid(bm, x_segments=5, y_segments=8, size=0.25)
    
    for v in bm.verts:
        x = v.co.x
        y = v.co.y
        
        # Curve grid around bird's body flank
        # y goes from -0.25 to 0.25 -> map to wing length (shoulder to tip behind back)
        len_t = (y + 0.25) / 0.5  # 0 at front shoulder, 1 at wingtip
        
        wing_x = side * (0.22 + 0.08 * math.sin(len_t * math.pi) - 0.12 * len_t)
        wing_y = 0.18 - len_t * 0.62  # Extends back past body
        wing_z = 0.72 - 0.22 * len_t + 0.08 * math.cos(x * 4.0)
        
        # Thickness/curvature
        wing_x += x * 0.15 * (1.0 - len_t * 0.5)
        
        v.co = Vector((wing_x, wing_y, wing_z))

    # Extrude wing to give volume
    res = bmesh.ops.extrude_face_region(bm, faces=bm.faces)
    extruded_verts = [v for v in res['geom'] if isinstance(v, bmesh.types.BMVert)]
    # Push inward towards body
    bmesh.ops.translate(bm, vec=Vector((-side * 0.02, 0, 0)), verts=extruded_verts)

    # Assign base wing material (Dark charcoal)
    obj.data.materials.append(mats['wing_dark'])
    # Highlight material (White feather tips/highlights)
    obj.data.materials.append(mats['wing_white'])

    # Assign white highlights scattered along wing coverts and edges
    bm.faces.ensure_lookup_table()
    for f in bm.faces:
        center = f.calc_center_median()
        # Edge highlights and scattered spots
        if (abs(center.x) > 0.23 and center.y < -0.05) or (center.y < -0.25 and f.index % 3 == 0):
            f.material_index = 1
        else:
            f.material_index = 0

    bm.to_mesh(mesh)
    bm.free()

    subd = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subd.levels = 2
    for p in mesh.polygons:
        p.use_smooth = True

    return obj

def build_single_toe(bm, start_pos, direction, length, radius, segments=3):
    # Generates a toe with knuckle joints and an end claw
    curr_pos = start_pos.copy()
    dir_norm = direction.normalized()
    seg_len = length / segments
    
    prev_ring = []
    
    # Build ring loops along toe direction
    for i in range(segments + 1):
        t = i / segments
        # Knuckle swelling
        r = radius * (1.0 + 0.28 * math.sin(t * math.pi * (segments - 1)))
        if i == segments:
            r = radius * 0.4  # Taper to tip before claw
            
        ring = []
        # Construct circular cross section
        up = Vector((0, 0, 1))
        side = dir_norm.cross(up).normalized()
        if side.length < 0.001:
            side = Vector((1, 0, 0))
        actual_up = side.cross(dir_norm).normalized()
        
        num_verts = 6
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
        
        # Slight downward bend per segment for natural grip pose
        step_dir = dir_norm + Vector((0, 0, -0.15 * t))
        curr_pos += step_dir.normalized() * seg_len

    # Add claw at tip
    claw_start = curr_pos
    claw_dir = (dir_norm + Vector((0, 0, -0.5))).normalized()
    claw_len = length * 0.35
    
    claw_tip = claw_start + claw_dir * claw_len + Vector((0, 0, -0.015))
    
    # Simple quad tip connection for claw
    tip_v = bm.verts.new(claw_tip)
    for j in range(num_verts):
        j_next = (j + 1) % num_verts
        bm.faces.new([prev_ring[j], prev_ring[j_next], tip_v])

    return claw_start

def build_legs_and_feet(mats, parent):
    # Combined leg + feet mesh with clean topology
    mesh = bpy.data.meshes.new('LegsFeetMesh')
    obj = bpy.data.objects.new('LegsFeet', mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent

    bm = bmesh.new()

    for side in [-1, 1]:
        # Upper leg attachment (thigh/tarsus joint)
        hip_pos = Vector((side * 0.12, 0.02, 0.45))
        foot_center = Vector((side * 0.13, 0.05, 0.02))
        
        # Tarsus (lower leg shaft)
        leg_dir = (foot_center - hip_pos).normalized()
        leg_len = (foot_center - hip_pos).length
        
        # Model lower leg cylinder
        segments = 6
        prev_ring = []
        for i in range(segments + 1):
            t = i / segments
            pos = hip_pos + leg_dir * (leg_len * t)
            r = 0.022 * (1.1 - 0.2 * t)  # Slightly tapered leg
            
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

        # Ankle / Foot hub
        ankle_pos = foot_center
        
        # 3 Forward Toes + 1 Hind Toe (Hallux)
        toe_configs = [
            # (Direction Vector, Length, Radius)
            (Vector((side * 0.3, 0.9, -0.1)), 0.15, 0.015),   # Outer forward toe
            (Vector((0.0, 1.0, -0.1)), 0.18, 0.016),          # Middle forward toe
            (Vector((-side * 0.3, 0.9, -0.1)), 0.14, 0.015),  # Inner forward toe
            (Vector((0.0, -0.9, -0.1)), 0.11, 0.014)          # Hind toe (hallux)
        ]
        
        for dir_vec, length, radius in toe_configs:
            build_single_toe(bm, ankle_pos, dir_vec.normalized(), length, radius)

    obj.data.materials.append(mats['foot'])

    bm.to_mesh(mesh)
    bm.free()

    subd = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subd.levels = 1
    for p in mesh.polygons:
        p.use_smooth = True

    return obj

def main():
    clear_scene()
    
    # Material library setup
    mats = setup_materials()
    
    # Construct complete bird assembly
    body = build_bird_body(mats)
    tail = build_tail(mats, body)
    beak = build_beak(mats, body)
    build_eyes(mats, body)
    
    wing_left = build_wing(mats, body, side=-1)
    wing_right = build_wing(mats, body, side=1)
    
    legs_feet = build_legs_and_feet(mats, body)

    # Ensure all objects are properly transformed and updated
    bpy.context.view_layer.update()

if __name__ == '__main__':
    main()