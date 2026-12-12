import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)

def create_materials():
    mat_dark_steel = bpy.data.materials.new(name="Dark_Steel")
    mat_dark_steel.use_nodes = True
    bsdf = mat_dark_steel.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.08, 0.09, 0.10, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.85
        bsdf.inputs["Roughness"].default_value = 0.35

    mat_beam = bpy.data.materials.new(name="Rack_Beam_Orange")
    mat_beam.use_nodes = True
    bsdf = mat_beam.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.80, 0.22, 0.02, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.70
        bsdf.inputs["Roughness"].default_value = 0.30

    mat_galvanized = bpy.data.materials.new(name="Galvanized_Steel")
    mat_galvanized.use_nodes = True
    bsdf = mat_galvanized.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.65, 0.67, 0.70, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.90
        bsdf.inputs["Roughness"].default_value = 0.25

    return {
        "steel": mat_dark_steel,
        "beam": mat_beam,
        "galvanized": mat_galvanized
    }

def create_perforated_post_obj(height=3.6, seg_h=0.06, post_w=0.06, post_d=0.05, lip=0.015, materials=None):
    bm = bmesh.new()
    num_segs = int(height / seg_h)
    half_w = post_w / 2.0
    
    for s in range(num_segs):
        z0 = s * seg_h
        z1 = z0 + 0.008
        z2 = z0 + 0.036
        z3 = z0 + 0.048
        z4 = z0 + seg_h
        
        # Front face grid rows across height
        r0 = [bm.verts.new((-half_w, 0, z0)), bm.verts.new((-0.016, 0, z0)), bm.verts.new((-0.006, 0, z0)),
              bm.verts.new((0.0, 0, z0)), bm.verts.new((0.006, 0, z0)), bm.verts.new((0.016, 0, z0)), bm.verts.new((half_w, 0, z0))]
        
        r1 = [bm.verts.new((-half_w, 0, z1)), bm.verts.new((-0.016, 0, z1)), bm.verts.new((-0.006, 0, z1)),
              bm.verts.new((0.0, 0, z1)), bm.verts.new((0.006, 0, z1)), bm.verts.new((0.016, 0, z1)), bm.verts.new((half_w, 0, z1))]
        
        r2 = [bm.verts.new((-half_w, 0, z2)), bm.verts.new((-0.020, 0, z2)), bm.verts.new((-0.004, 0, z2)),
              bm.verts.new((0.0, 0, z2)), bm.verts.new((0.004, 0, z2)), bm.verts.new((0.020, 0, z2)), bm.verts.new((half_w, 0, z2))]
        
        r3 = [bm.verts.new((-half_w, 0, z3)), bm.verts.new((-0.020, 0, z3)), bm.verts.new((-0.004, 0, z3)),
              bm.verts.new((0.0, 0, z3)), bm.verts.new((0.004, 0, z3)), bm.verts.new((0.020, 0, z3)), bm.verts.new((half_w, 0, z3))]
        
        r4 = [bm.verts.new((-half_w, 0, z4)), bm.verts.new((-0.016, 0, z4)), bm.verts.new((-0.006, 0, z4)),
              bm.verts.new((0.0, 0, z4)), bm.verts.new((0.006, 0, z4)), bm.verts.new((0.016, 0, z4)), bm.verts.new((half_w, 0, z4))]
        
        # Bottom solid strip
        for i in range(len(r0)-1):
            bm.faces.new([r0[i], r0[i+1], r1[i+1], r1[i]])
            
        # Narrow keyhole section (leave slot gaps between indices 1..2 and 4..5)
        bm.faces.new([r1[0], r1[1], r2[1], r2[0]])
        bm.faces.new([r1[2], r1[3], r2[3], r2[2]])
        bm.faces.new([r1[3], r1[4], r2[4], r2[3]])
        bm.faces.new([r1[5], r1[6], r2[6], r2[5]])
        
        # Wide keyhole section
        bm.faces.new([r2[0], r2[1], r3[1], r3[0]])
        bm.faces.new([r2[2], r2[3], r3[3], r3[2]])
        bm.faces.new([r2[3], r2[4], r3[4], r3[3]])
        bm.faces.new([r2[5], r2[6], r3[6], r3[5]])
        
        # Top solid strip
        for i in range(len(r3)-1):
            bm.faces.new([r3[i], r3[i+1], r4[i+1], r4[i]])
            
        # Side walls & Rear Flanges
        v_l_bot_front, v_l_top_front = r0[0], r4[0]
        v_l_bot_rear = bm.verts.new((-half_w, -post_d, z0))
        v_l_top_rear = bm.verts.new((-half_w, -post_d, z4))
        bm.faces.new([v_l_bot_front, v_l_bot_rear, v_l_top_rear, v_l_top_front])
        
        v_lf_bot_inner = bm.verts.new((-half_w + lip, -post_d, z0))
        v_lf_top_inner = bm.verts.new((-half_w + lip, -post_d, z4))
        bm.faces.new([v_l_bot_rear, v_lf_bot_inner, v_lf_top_inner, v_l_top_rear])
        
        v_r_bot_front, v_r_top_front = r0[6], r4[6]
        v_r_bot_rear = bm.verts.new((half_w, -post_d, z0))
        v_r_top_rear = bm.verts.new((half_w, -post_d, z4))
        bm.faces.new([v_r_bot_front, v_r_top_front, v_r_top_rear, v_r_bot_rear])
        
        v_rf_bot_inner = bm.verts.new((half_w - lip, -post_d, z0))
        v_rf_top_inner = bm.verts.new((half_w - lip, -post_d, z4))
        bm.faces.new([v_r_bot_rear, v_r_top_rear, v_rf_top_inner, v_rf_bot_inner])

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("PerforatedPostMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    post_obj = bpy.data.objects.new("PerforatedPost", mesh)
    if materials:
        post_obj.data.materials.append(materials["steel"])
        
    mod_sol = post_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.003
    mod_sol.offset = -1.0
    
    return post_obj

def build_base_footplate(materials):
    bm = bmesh.new()
    pw, pd, pt = 0.12, 0.14, 0.008
    bmesh.ops.create_cube(
        bm, size=1.0,
        matrix=Matrix.Translation((0, -0.025, pt / 2.0)) @
               Matrix.Scale(pw, 4, (1,0,0)) @
               Matrix.Scale(pd, 4, (0,1,0)) @
               Matrix.Scale(pt, 4, (0,0,1))
    )
    # Anchor bolts
    for bx in [-0.045, 0.045]:
        for by in [-0.075, 0.025]:
            bmesh.ops.create_cone(
                bm, cap_ends=True, radius1=0.010, radius2=0.010, depth=0.004, segments=12,
                matrix=Matrix.Translation((bx, by, pt + 0.002))
            )
            bmesh.ops.create_cone(
                bm, cap_ends=True, radius1=0.008, radius2=0.008, depth=0.008, segments=6,
                matrix=Matrix.Translation((bx, by, pt + 0.008))
            )
            bmesh.ops.create_cone(
                bm, cap_ends=True, radius1=0.005, radius2=0.005, depth=0.014, segments=12,
                matrix=Matrix.Translation((bx, by, pt + 0.012))
            )

    mesh = bpy.data.meshes.new("BaseFootplate")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("BaseFootplate", mesh)
    if materials:
        obj.data.materials.append(materials["steel"])
    return obj

def build_upright_frame(height, depth, materials):
    frame_obj = bpy.data.objects.new("UprightFrame", None)
    bpy.context.collection.objects.link(frame_obj)
    
    # Front Post
    front_post = create_perforated_post_obj(height=height, materials=materials)
    front_post.location = (0, 0, 0)
    front_post.parent = frame_obj
    bpy.context.collection.objects.link(front_post)
    
    # Rear Post
    rear_post = create_perforated_post_obj(height=height, materials=materials)
    rear_post.location = (0, -depth, 0)
    rear_post.rotation_euler = (0, 0, math.pi)
    rear_post.parent = frame_obj
    bpy.context.collection.objects.link(rear_post)
    
    # Base footplates
    bp_front = build_base_footplate(materials)
    bp_front.location = (0, 0, 0)
    bp_front.parent = frame_obj
    bpy.context.collection.objects.link(bp_front)
    
    bp_rear = build_base_footplate(materials)
    bp_rear.location = (0, -depth, 0)
    bp_rear.rotation_euler = (0, 0, math.pi)
    bp_rear.parent = frame_obj
    bpy.context.collection.objects.link(bp_rear)
    
    # Truss Bracing
    bm_brace = bmesh.new()
    num_panels = 7
    z_min, z_max = 0.15, height - 0.15
    z_nodes = [z_min + i * (z_max - z_min) / num_panels for i in range(num_panels + 1)]
    
    y_front = -0.025
    y_rear = -depth + 0.025
    
    # Horizontal ties
    for z_tie in [z_nodes[0], z_nodes[num_panels // 2], z_nodes[-1]]:
        bmesh.ops.create_cube(
            bm_brace, size=1.0,
            matrix=Matrix.Translation((0, -depth / 2.0, z_tie)) @
                   Matrix.Scale(0.025, 4, (1,0,0)) @
                   Matrix.Scale(depth - 0.05, 4, (0,1,0)) @
                   Matrix.Scale(0.035, 4, (0,0,1))
        )
        
    # Diagonal struts
    for i in range(num_panels):
        z1, z2 = z_nodes[i], z_nodes[i+1]
        y1 = y_front if i % 2 == 0 else y_rear
        y2 = y_rear if i % 2 == 0 else y_front
        
        p1 = Vector((0, y1, z1))
        p2 = Vector((0, y2, z2))
        vec = p2 - p1
        dist = vec.length
        center = (p1 + p2) * 0.5
        rot = vec.to_track_quat('Z', 'Y').to_euler()
        
        matrix = Matrix.Translation(center) @ rot.to_matrix().to_4x4() @ Matrix.Scale(dist, 4, (0,0,1))
        bmesh.ops.create_cube(
            bm_brace, size=1.0,
            matrix=matrix @ Matrix.Scale(0.020, 4, (1,0,0)) @ Matrix.Scale(0.030, 4, (0,1,0))
        )
        
        # Hardware bolts
        for bp in [p1, p2]:
            bmesh.ops.create_cone(
                bm_brace, cap_ends=True, radius1=0.006, radius2=0.006, depth=0.06, segments=10,
                matrix=Matrix.Translation(bp) @ Matrix.Rotation(math.pi / 2.0, 4, 'X')
            )

    mesh_brace = bpy.data.meshes.new("FrameBracing")
    bm_brace.to_mesh(mesh_brace)
    bm_brace.free()
    
    brace_obj = bpy.data.objects.new("FrameBracing", mesh_brace)
    if materials:
        brace_obj.data.materials.append(materials["steel"])
    brace_obj.parent = frame_obj
    bpy.context.collection.objects.link(brace_obj)
    
    return frame_obj

def build_horizontal_beam(length, materials):
    bm = bmesh.new()
    
    # Step beam profile
    bh = 0.090
    bd = 0.045
    sh = 0.020
    sw = 0.020
    
    profile = [
        (0.0, 0.0),
        (bd, 0.0),
        (bd, -sh),
        (sw, -sh),
        (sw, -bh),
        (0.0, -bh)
    ]
    
    v_start = [bm.verts.new((0.0, pt[0], pt[1])) for pt in profile]
    v_end = [bm.verts.new((length, pt[0], pt[1])) for pt in profile]
    
    n = len(profile)
    for i in range(n):
        i_next = (i + 1) % n
        bm.faces.new([v_start[i], v_start[i_next], v_end[i_next], v_end[i]])
        
    bm.faces.new(v_start)
    bm.faces.new(reversed(v_end))
    
    # End connector brackets
    bracket_h = 0.20
    bracket_d = 0.055
    bracket_t = 0.006
    
    for end_x in [0.0, length]:
        is_right = (end_x == length)
        x_dir = 1.0 if is_right else -1.0
        x_pos = end_x + (0.003 if is_right else -0.003)
        
        bmesh.ops.create_cube(
            bm, size=1.0,
            matrix=Matrix.Translation((x_pos, bd / 2.0 - 0.005, -bh / 2.0)) @
                   Matrix.Scale(bracket_t, 4, (1,0,0)) @
                   Matrix.Scale(bracket_d, 4, (0,1,0)) @
                   Matrix.Scale(bracket_h, 4, (0,0,1))
        )
        
        # Connector hooks / rivets
        for z_off in [-0.06, -0.01, 0.04]:
            bmesh.ops.create_cone(
                bm, cap_ends=True, radius1=0.007, radius2=0.005, depth=0.016, segments=10,
                matrix=Matrix.Translation((x_pos + x_dir * 0.005, -0.012, -bh / 2.0 + z_off)) @
                       Matrix.Rotation(math.pi / 2.0, 4, 'Y')
            )
            
        # Safety locking pin
        bmesh.ops.create_cone(
            bm, cap_ends=True, radius1=0.004, radius2=0.004, depth=0.030, segments=8,
            matrix=Matrix.Translation((x_pos, 0.015, -bh / 2.0 - 0.04)) @
                   Matrix.Rotation(math.pi / 2.0, 4, 'Z')
        )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("HorizontalBeam")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("HorizontalBeam", mesh)
    if materials:
        obj.data.materials.append(materials["beam"])
    return obj

def build_wire_deck_panel(width, depth, materials):
    bm = bmesh.new()
    
    # Under-deck support channels
    num_supports = 3
    support_spacing = width / (num_supports + 1)
    for i in range(num_supports):
        sx = (i + 1) * support_spacing - width / 2.0
        bmesh.ops.create_cube(
            bm, size=1.0,
            matrix=Matrix.Translation((sx, 0, -0.010)) @
                   Matrix.Scale(0.030, 4, (1,0,0)) @
                   Matrix.Scale(depth - 0.02, 4, (0,1,0)) @
                   Matrix.Scale(0.016, 4, (0,0,1))
        )
        
    # Cross wire rods (X axis)
    num_transverse = 7
    for j in range(num_transverse):
        sy = -depth / 2.0 + (j + 0.5) * (depth / num_transverse)
        bmesh.ops.create_cone(
            bm, cap_ends=True, radius1=0.0025, radius2=0.0025, depth=width - 0.008, segments=8,
            matrix=Matrix.Translation((0, sy, 0.0025)) @ Matrix.Rotation(math.pi / 2.0, 4, 'Y')
        )

    # Longitudinal wire rods (Y axis) with waterfall drop edges
    num_longitudinal = 16
    for k in range(num_longitudinal):
        wx = -width / 2.0 + (k + 0.5) * (width / num_longitudinal)
        
        # Main top wire
        bmesh.ops.create_cone(
            bm, cap_ends=True, radius1=0.0025, radius2=0.0025, depth=depth, segments=8,
            matrix=Matrix.Translation((wx, 0, 0.0075)) @ Matrix.Rotation(math.pi / 2.0, 4, 'X')
        )
        
        # Front/rear waterfall edge drop bends
        bmesh.ops.create_cone(
            bm, cap_ends=True, radius1=0.0025, radius2=0.0025, depth=0.028, segments=8,
            matrix=Matrix.Translation((wx, depth / 2.0, -0.0065))
        )
        bmesh.ops.create_cone(
            bm, cap_ends=True, radius1=0.0025, radius2=0.0025, depth=0.028, segments=8,
            matrix=Matrix.Translation((wx, -depth / 2.0, -0.0065))
        )

    mesh = bpy.data.meshes.new("WireDeckPanel")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("WireDeckPanel", mesh)
    if materials:
        obj.data.materials.append(materials["galvanized"])
    return obj

def build_warehouse_rack():
    clear_scene()
    materials = create_materials()
    
    rack_height = 3.6
    rack_depth = 1.05
    rack_width = 2.7
    
    rack_assembly = bpy.data.objects.new("Warehouse_Storage_Rack", None)
    bpy.context.collection.objects.link(rack_assembly)
    
    # Upright side frames
    left_frame = build_upright_frame(rack_height, rack_depth, materials)
    left_frame.location = (0, 0, 0)
    left_frame.parent = rack_assembly
    
    right_frame = build_upright_frame(rack_height, rack_depth, materials)
    right_frame.location = (rack_width, 0, 0)
    right_frame.parent = rack_assembly
    
    # Beams & Wire Decking levels
    beam_levels = [0.45, 1.30, 2.15, 3.00]
    deck_panels_per_level = 3
    panel_width = (rack_width - 0.02) / deck_panels_per_level
    
    for level_z in beam_levels:
        # Front Beam
        front_beam = build_horizontal_beam(rack_width, materials)
        front_beam.location = (0, 0.02, level_z)
        front_beam.parent = rack_assembly
        bpy.context.collection.objects.link(front_beam)
        
        # Rear Beam
        rear_beam = build_horizontal_beam(rack_width, materials)
        rear_beam.location = (rack_width, -rack_depth - 0.02, level_z)
        rear_beam.rotation_euler = (0, 0, math.pi)
        rear_beam.parent = rack_assembly
        bpy.context.collection.objects.link(rear_beam)
        
        # Deck panels
        for p in range(deck_panels_per_level):
            px = (p + 0.5) * panel_width
            deck = build_wire_deck_panel(panel_width - 0.01, rack_depth + 0.01, materials)
            deck.location = (px, -rack_depth / 2.0, level_z - 0.002)
            deck.parent = rack_assembly
            bpy.context.collection.objects.link(deck)

    # Center rack assembly at origin
    rack_assembly.location = (-rack_width / 2.0, rack_depth / 2.0, 0.0)
    
    bpy.ops.object.select_all(action='DESELECT')
    rack_assembly.select_set(True)
    bpy.context.view_layer.objects.active = rack_assembly

build_warehouse_rack()