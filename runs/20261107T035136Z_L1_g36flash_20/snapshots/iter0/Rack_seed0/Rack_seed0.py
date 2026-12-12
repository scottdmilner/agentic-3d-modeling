import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    """Clear all existing objects and materials from the scene."""
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)

def create_materials():
    """Create materials for dark steel frames, beams, and galvanized wire decks."""
    # Dark Steel (Perforated Uprights & Diagonal Bracing)
    mat_dark_steel = bpy.data.materials.new(name="Dark_Steel")
    mat_dark_steel.use_nodes = True
    bsdf = mat_dark_steel.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.05, 0.055, 0.065, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.88
        bsdf.inputs["Roughness"].default_value = 0.35

    # Horizontal Beams (Industrial Orange / Steel Beam Material)
    mat_beam = bpy.data.materials.new(name="Rack_Beam_Orange")
    mat_beam.use_nodes = True
    bsdf = mat_beam.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.78, 0.24, 0.03, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.75
        bsdf.inputs["Roughness"].default_value = 0.28

    # Galvanized Wire Decking Material
    mat_galvanized = bpy.data.materials.new(name="Galvanized_Steel")
    mat_galvanized.use_nodes = True
    bsdf = mat_galvanized.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.58, 0.60, 0.63, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.92
        bsdf.inputs["Roughness"].default_value = 0.22

    # Bright Hardware Detail (Safety Pins / Zinc Fasteners)
    mat_zinc = bpy.data.materials.new(name="Zinc_Hardware")
    mat_zinc.use_nodes = True
    bsdf = mat_zinc.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.85, 0.75, 0.15, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.90
        bsdf.inputs["Roughness"].default_value = 0.20

    return {
        "dark_steel": mat_dark_steel,
        "beam": mat_beam,
        "galvanized": mat_galvanized,
        "zinc": mat_zinc
    }

def create_post_segment_mesh(seg_h):
    """Creates a single 2D-profile hollow segment of a C-channel teardrop rack post."""
    w = 0.04
    d = 0.06
    lip = 0.015
    t = 0.004

    profile = [
        (-w + lip, -d),
        (-w, -d),
        (-w, 0.0),
        (w, 0.0),
        (w, -d),
        (w - lip, -d),
        (w - lip, -d + t),
        (w - t, -d + t),
        (w - t, -t),
        (-w + t, -t),
        (-w + t, -d + t),
        (-w + lip, -d + t)
    ]

    bm = bmesh.new()
    bot_verts = [bm.verts.new((pt[0], pt[1], 0.0)) for pt in profile]
    top_verts = [bm.verts.new((pt[0], pt[1], seg_h)) for pt in profile]

    n = len(profile)
    for i in range(n):
        i_next = (i + 1) % n
        bm.faces.new([
            bot_verts[i],
            bot_verts[i_next],
            top_verts[i_next],
            top_verts[i]
        ])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()

    mesh = bpy.data.meshes.new("PostSegmentMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_perforated_upright_post(height, materials, seg_h=0.08):
    """Builds a full-height perforated vertical post using Array duplication of a slotted segment."""
    # 1. Base segment mesh
    seg_mesh = create_post_segment_mesh(seg_h)
    seg_obj = bpy.data.objects.new("UprightPost", seg_mesh)
    seg_obj.data.materials.append(materials["dark_steel"])
    bpy.context.collection.objects.link(seg_obj)
    
    # 2. Perforation Cutters for 1 segment
    cutter_bm = bmesh.new()
    z_mid = seg_h / 2.0
    
    # Front teardrop/keyhole slots
    for x_pos in [-0.018, 0.018]:
        bmesh.ops.create_cube(
            cutter_bm,
            size=1.0,
            matrix=Matrix.Translation((x_pos, 0.0, z_mid)) @
                   Matrix.Scale(0.010, 4, (1,0,0)) @
                   Matrix.Scale(0.030, 4, (0,1,0)) @
                   Matrix.Scale(0.032, 4, (0,0,1))
        )
        bmesh.ops.create_cone(
            cutter_bm,
            cap_ends=True,
            radius1=0.007,
            radius2=0.007,
            depth=0.030,
            segments=12,
            matrix=Matrix.Translation((x_pos, 0.0, z_mid + 0.014)) @
                   Matrix.Rotation(math.pi / 2.0, 4, 'X')
        )

    # Side mounting bolt hole for frame bracing
    bmesh.ops.create_cone(
        cutter_bm,
        cap_ends=True,
        radius1=0.005,
        radius2=0.005,
        depth=0.10,
        segments=12,
        matrix=Matrix.Translation((-0.04, -0.03, z_mid)) @
               Matrix.Rotation(math.pi / 2.0, 4, 'Y')
    )

    cutter_mesh = bpy.data.meshes.new("PostCutter")
    cutter_bm.to_mesh(cutter_mesh)
    cutter_bm.free()
    
    cutter_obj = bpy.data.objects.new("PostCutter", cutter_mesh)
    bpy.context.collection.objects.link(cutter_obj)
    
    # 3. Apply Boolean difference cut to the segment
    bpy.context.view_layer.objects.active = seg_obj
    seg_obj.select_set(True)
    
    mod = seg_obj.modifiers.new(name="SlotCut", type='BOOLEAN')
    mod.operand_type = 'OBJECT'
    mod.object = cutter_obj
    mod.operation = 'DIFFERENCE'
    bpy.ops.object.modifier_apply(modifier=mod.name)
    
    bpy.data.objects.remove(cutter_obj, do_unlink=True)
    
    # 4. Repeat segment to reach total height via Array Modifier
    count = max(1, int(round(height / seg_h)))
    arr_mod = seg_obj.modifiers.new(name="StackPost", type='ARRAY')
    arr_mod.count = count
    arr_mod.use_relative_offset = True
    arr_mod.relative_offset_displace = (0.0, 0.0, 1.0)
    
    bpy.ops.object.modifier_apply(modifier=arr_mod.name)
    
    return seg_obj

def build_base_footplate(materials):
    """Creates a steel footing plate with corner anchor bolts."""
    bm = bmesh.new()
    
    pw, pd, pt = 0.12, 0.14, 0.008
    bmesh.ops.create_cube(
        bm,
        size=1.0,
        matrix=Matrix.Translation((0, -0.03, pt / 2.0)) @
               Matrix.Scale(pw, 4, (1,0,0)) @
               Matrix.Scale(pd, 4, (0,1,0)) @
               Matrix.Scale(pt, 4, (0,0,1))
    )
    
    # Anchor bolts & nuts
    for bx in [-0.045, 0.045]:
        for by in [-0.08, 0.02]:
            # Washer
            bmesh.ops.create_cone(
                bm, cap_ends=True, radius1=0.011, radius2=0.011, depth=0.003, segments=12,
                matrix=Matrix.Translation((bx, by, pt + 0.0015))
            )
            # Hex Nut
            bmesh.ops.create_cone(
                bm, cap_ends=True, radius1=0.008, radius2=0.008, depth=0.008, segments=6,
                matrix=Matrix.Translation((bx, by, pt + 0.007))
            )
            # Stud Top
            bmesh.ops.create_cone(
                bm, cap_ends=True, radius1=0.005, radius2=0.005, depth=0.014, segments=12,
                matrix=Matrix.Translation((bx, by, pt + 0.010))
            )

    bm.normal_update()
    mesh = bpy.data.meshes.new("BaseFootplate")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("BaseFootplate", mesh)
    obj.data.materials.append(materials["dark_steel"])
    return obj

def build_upright_frame(height, depth, materials):
    """Builds a complete side upright frame assembly (Front/Rear Posts, Baseplates, Truss Bracing)."""
    frame_obj = bpy.data.objects.new("UprightFrame", None)
    bpy.context.collection.objects.link(frame_obj)
    
    # 1. Front and Rear Perforated Posts
    front_post = build_perforated_upright_post(height, materials)
    front_post.location = (0, 0, 0)
    front_post.parent = frame_obj
    
    rear_post = build_perforated_upright_post(height, materials)
    rear_post.location = (0, -depth, 0)
    rear_post.rotation_euler = (0, 0, math.pi)
    rear_post.parent = frame_obj
    
    # 2. Footplates
    bp_front = build_base_footplate(materials)
    bp_front.location = (0, 0, 0)
    bp_front.parent = frame_obj
    bpy.context.collection.objects.link(bp_front)
    
    bp_rear = build_base_footplate(materials)
    bp_rear.location = (0, -depth, 0)
    bp_rear.rotation_euler = (0, 0, math.pi)
    bp_rear.parent = frame_obj
    bpy.context.collection.objects.link(bp_rear)
    
    # 3. Diagonal & Horizontal C-Channel Frame Bracing
    bm_brace = bmesh.new()
    
    z_nodes = []
    z_curr = 0.15
    z_nodes.append(z_curr)
    diag_step = 0.55
    while z_curr < height - 0.35:
        z_curr += diag_step
        z_nodes.append(min(z_curr, height - 0.15))
        
    y_front = -0.03
    y_rear = -depth + 0.03
    
    # Bottom Horizontal Tie Bar
    bmesh.ops.create_cube(
        bm_brace,
        size=1.0,
        matrix=Matrix.Translation((0, -depth / 2.0, 0.15)) @
               Matrix.Scale(0.025, 4, (1,0,0)) @
               Matrix.Scale(depth - 0.06, 4, (0,1,0)) @
               Matrix.Scale(0.035, 4, (0,0,1))
    )
    
    # Top Horizontal Tie Bar
    bmesh.ops.create_cube(
        bm_brace,
        size=1.0,
        matrix=Matrix.Translation((0, -depth / 2.0, height - 0.15)) @
               Matrix.Scale(0.025, 4, (1,0,0)) @
               Matrix.Scale(depth - 0.06, 4, (0,1,0)) @
               Matrix.Scale(0.035, 4, (0,0,1))
    )
    
    # Diagonal Struts
    for i in range(len(z_nodes) - 1):
        z1 = z_nodes[i]
        z2 = z_nodes[i+1]
        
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
            bm_brace,
            size=1.0,
            matrix=matrix @ Matrix.Scale(0.022, 4, (1,0,0)) @ Matrix.Scale(0.032, 4, (0,1,0))
        )
        
        # Connection Bolt Hardware
        for bp in [p1, p2]:
            bmesh.ops.create_cone(
                bm_brace, cap_ends=True, radius1=0.007, radius2=0.007, depth=0.08, segments=12,
                matrix=Matrix.Translation(bp) @ Matrix.Rotation(math.pi / 2.0, 4, 'X')
            )

    bm_brace.normal_update()
    brace_mesh = bpy.data.meshes.new("FrameBracing")
    bm_brace.to_mesh(brace_mesh)
    bm_brace.free()
    
    brace_obj = bpy.data.objects.new("FrameBracing", brace_mesh)
    brace_obj.data.materials.append(materials["dark_steel"])
    brace_obj.parent = frame_obj
    bpy.context.collection.objects.link(brace_obj)
    
    return frame_obj

def build_horizontal_beam(length, materials):
    """Creates a heavy industrial step beam with end connector brackets and safety pins."""
    bm = bmesh.new()
    
    bh = 0.095  # Beam height
    bd = 0.045  # Beam depth
    sh = 0.020  # Shelf step height
    sw = 0.018  # Shelf step width
    
    # Step beam cross section profile (2D)
    profile = [
        (0.0, 0.0),
        (bd, 0.0),
        (bd, -sh),
        (sw, -sh),
        (sw, -bh),
        (0.0, -bh)
    ]
    
    # Extrude along X from 0 to length
    verts_start = [bm.verts.new((0.0, pt[0], pt[1])) for pt in profile]
    verts_end = [bm.verts.new((length, pt[0], pt[1])) for pt in profile]
    
    n = len(profile)
    for i in range(n):
        i_next = (i + 1) % n
        bm.faces.new([
            verts_start[i],
            verts_start[i_next],
            verts_end[i_next],
            verts_end[i]
        ])
        
    bm.faces.new(verts_start)
    bm.faces.new(reversed(verts_end))
    
    # End Connector Brackets (welded vertical flanges that hook into posts)
    bracket_h = 0.22
    bracket_d = 0.055
    bracket_t = 0.006
    
    for end_x in [0.0, length]:
        is_right = (end_x == length)
        x_dir = 1.0 if is_right else -1.0
        x_pos = end_x + (0.003 if is_right else -0.003)
        
        # Flange Plate
        bmesh.ops.create_cube(
            bm,
            size=1.0,
            matrix=Matrix.Translation((x_pos, bd / 2.0 - 0.005, -bh / 2.0)) @
                   Matrix.Scale(bracket_t, 4, (1,0,0)) @
                   Matrix.Scale(bracket_d, 4, (0,1,0)) @
                   Matrix.Scale(bracket_h, 4, (0,0,1))
        )
        
        # Hook Studs / Rivet Pins
        for z_off in [-0.075, -0.025, 0.025, 0.075]:
            bmesh.ops.create_cone(
                bm, cap_ends=True, radius1=0.007, radius2=0.007, depth=0.018, segments=12,
                matrix=Matrix.Translation((x_pos + x_dir * 0.006, -0.015, -bh / 2.0 + z_off)) @
                       Matrix.Rotation(math.pi / 2.0, 4, 'Y')
            )
            
        # Bright Yellow / Zinc Safety Lock Pin
        bmesh.ops.create_cone(
            bm, cap_ends=True, radius1=0.005, radius2=0.005, depth=0.035, segments=12,
            matrix=Matrix.Translation((x_pos, 0.015, -bh / 2.0 - 0.05)) @
                   Matrix.Rotation(math.pi / 2.0, 4, 'Z')
        )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    
    mesh = bpy.data.meshes.new("HorizontalBeam")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("HorizontalBeam", mesh)
    obj.data.materials.append(materials["beam"])
    return obj

def build_wire_deck_panel(width, depth, materials):
    """Creates a heavy-duty wire mesh decking panel with U-channel under-supports and waterfall edges."""
    bm = bmesh.new()
    
    # 1. Under-deck U-Channel Support Bars
    num_supports = 3
    support_spacing = width / (num_supports + 1)
    
    for i in range(num_supports):
        sx = (i + 1) * support_spacing - width / 2.0
        bmesh.ops.create_cube(
            bm,
            size=1.0,
            matrix=Matrix.Translation((sx, 0, -0.012)) @
                   Matrix.Scale(0.032, 4, (1,0,0)) @
                   Matrix.Scale(depth - 0.02, 4, (0,1,0)) @
                   Matrix.Scale(0.018, 4, (0,0,1))
        )
        
    # 2. Transverse Wires (X Direction)
    num_transverse = 7
    for j in range(num_transverse):
        sy = -depth / 2.0 + (j + 0.5) * (depth / num_transverse)
        bmesh.ops.create_cone(
            bm, cap_ends=True, radius1=0.0025, radius2=0.0025, depth=width - 0.008, segments=8,
            matrix=Matrix.Translation((0, sy, 0.0025)) @ Matrix.Rotation(math.pi / 2.0, 4, 'Y')
        )

    # 3. Longitudinal Wires (Y Direction) with Waterfall Edge Drops
    num_longitudinal = 16
    for k in range(num_longitudinal):
        wx = -width / 2.0 + (k + 0.5) * (width / num_longitudinal)
        
        # Center Wire
        bmesh.ops.create_cone(
            bm, cap_ends=True, radius1=0.0025, radius2=0.0025, depth=depth, segments=8,
            matrix=Matrix.Translation((wx, 0, 0.0075)) @ Matrix.Rotation(math.pi / 2.0, 4, 'X')
        )
        
        # Front Waterfall Drop
        bmesh.ops.create_cone(
            bm, cap_ends=True, radius1=0.0025, radius2=0.0025, depth=0.028, segments=8,
            matrix=Matrix.Translation((wx, depth / 2.0, -0.0065))
        )
        # Rear Waterfall Drop
        bmesh.ops.create_cone(
            bm, cap_ends=True, radius1=0.0025, radius2=0.0025, depth=0.028, segments=8,
            matrix=Matrix.Translation((wx, -depth / 2.0, -0.0065))
        )

    bm.normal_update()
    mesh = bpy.data.meshes.new("WireDeckPanel")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("WireDeckPanel", mesh)
    obj.data.materials.append(materials["galvanized"])
    return obj

def build_warehouse_rack():
    """Main assembly function to generate the complete industrial warehouse storage rack."""
    clear_scene()
    materials = create_materials()
    
    # Overall Dimensions
    rack_height = 3.6    # 3.6 meters tall
    rack_depth = 1.05    # 1.05 meters depth
    rack_width = 2.7     # 2.7 meters clear beam span width
    
    # Main Assembly Root
    rack_assembly = bpy.data.objects.new("Warehouse_Storage_Rack", None)
    bpy.context.collection.objects.link(rack_assembly)
    
    # 1. Side Upright Frames (Left & Right)
    left_frame = build_upright_frame(rack_height, rack_depth, materials)
    left_frame.location = (0, 0, 0)
    left_frame.parent = rack_assembly
    
    right_frame = build_upright_frame(rack_height, rack_depth, materials)
    right_frame.location = (rack_width, 0, 0)
    right_frame.parent = rack_assembly
    
    # 2. Horizontal Beam Shelf Levels & Wire Decking Panels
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
        
        # Wire Mesh Deck Panels for this level
        for p in range(deck_panels_per_level):
            px = (p + 0.5) * panel_width
            deck = build_wire_deck_panel(panel_width - 0.01, rack_depth + 0.01, materials)
            deck.location = (px, -rack_depth / 2.0, level_z - 0.002)
            deck.parent = rack_assembly
            bpy.context.collection.objects.link(deck)

    # Offset entire assembly to center it at the origin
    rack_assembly.location = (-rack_width / 2.0, rack_depth / 2.0, 0.0)
    
    # Select root assembly
    bpy.ops.object.select_all(action='DESELECT')
    rack_assembly.select_set(True)
    bpy.context.view_layer.objects.active = rack_assembly

# Run the geometry generation script
build_warehouse_rack()
