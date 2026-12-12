import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    """Clear all existing objects and orphan data from the scene."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for block in bpy.data.meshes:
        if block.users == 0:
            bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        if block.users == 0:
            bpy.data.materials.remove(block)

def create_material(name, color, metallic=0.8, roughness=0.35):
    """Creates a Principled BSDF material with specified properties."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Metallic'].default_value = metallic
        bsdf.inputs['Roughness'].default_value = roughness
    return mat

def add_local_box(bm, center, size, rot_mat=None, offset=Vector((0,0,0))):
    """Adds a box to a bmesh with optional rotation matrix and translation offset."""
    dx, dy, dz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    local_verts = [
        Vector((-dx, -dy, -dz)) + offset,
        Vector(( dx, -dy, -dz)) + offset,
        Vector(( dx,  dy, -dz)) + offset,
        Vector((-dx,  dy, -dz)) + offset,
        Vector((-dx, -dy,  dz)) + offset,
        Vector(( dx, -dy,  dz)) + offset,
        Vector(( dx,  dy,  dz)) + offset,
        Vector((-dx,  dy,  dz)) + offset
    ]
    if rot_mat:
        world_verts = [center + rot_mat @ v for v in local_verts]
    else:
        world_verts = [center + v for v in local_verts]

    v_objs = [bm.verts.new(v) for v in world_verts]
    faces = [
        (v_objs[0], v_objs[1], v_objs[2], v_objs[3]),
        (v_objs[4], v_objs[7], v_objs[6], v_objs[5]),
        (v_objs[0], v_objs[4], v_objs[5], v_objs[1]),
        (v_objs[1], v_objs[5], v_objs[6], v_objs[2]),
        (v_objs[2], v_objs[6], v_objs[7], v_objs[3]),
        (v_objs[3], v_objs[7], v_objs[4], v_objs[0])
    ]
    created_faces = []
    for f in faces:
        created_faces.append(bm.faces.new(f))
    return created_faces

def create_column_segment_mesh():
    """
    Creates a single 0.05m repeating segment of a roll-formed perforated C-channel column.
    Features dual front slot cutouts and side mounting holes built directly into the quad topology.
    """
    bm = bmesh.new()

    # Z Keypoints for 5cm segment
    zs = [0.000, 0.010, 0.040, 0.050]

    # 1. Front Face Grid (at Y = 0.035)
    xs_front = [-0.040, -0.026, -0.014, 0.0, 0.014, 0.026, 0.040]
    v_front = {}
    for i, x in enumerate(xs_front):
        for j, z in enumerate(zs):
            v_front[(i, j)] = bm.verts.new(Vector((x, 0.035, z)))

    for i in range(len(xs_front) - 1):
        for j in range(len(zs) - 1):
            # Skip quads to create teardrop/rectangular slots
            if (i == 1 and j == 1) or (i == 4 and j == 1):
                continue
            bm.faces.new((
                v_front[(i, j)],
                v_front[(i + 1, j)],
                v_front[(i + 1, j + 1)],
                v_front[(i, j + 1)]
            ))

    # 2. Side Flanges (Y from 0.035 down to -0.035)
    ys_side = [0.035, 0.012, -0.012, -0.035]
    
    # Left Side Flange (X = -0.040)
    v_left = {}
    for m, y in enumerate(ys_side):
        for n, z in enumerate(zs):
            if m == 0:
                v_left[(m, n)] = v_front[(0, n)]
            else:
                v_left[(m, n)] = bm.verts.new(Vector((-0.040, y, z)))

    for m in range(len(ys_side) - 1):
        for n in range(len(zs) - 1):
            if m == 1 and n == 1:
                continue  # Oblong side hole
            bm.faces.new((
                v_left[(m, n)],
                v_left[(m + 1, n)],
                v_left[(m + 1, n + 1)],
                v_left[(m, n + 1)]
            ))

    # Right Side Flange (X = 0.040)
    v_right = {}
    for m, y in enumerate(ys_side):
        for n, z in enumerate(zs):
            if m == 0:
                v_right[(m, n)] = v_front[(len(xs_front) - 1, n)]
            else:
                v_right[(m, n)] = bm.verts.new(Vector((0.040, y, z)))

    for m in range(len(ys_side) - 1):
        for n in range(len(zs) - 1):
            if m == 1 and n == 1:
                continue  # Oblong side hole
            bm.faces.new((
                v_right[(m, n)],
                v_right[(m + 1, n)],
                v_right[(m + 1, n + 1)],
                v_right[(m, n + 1)]
            ))

    # 3. Rear Return Lips (Turning inwards at Y = -0.035)
    # Left Lip (X from -0.040 to -0.026)
    v_lip_l = {}
    for n, z in enumerate(zs):
        v_lip_l[(0, n)] = v_left[(len(ys_side) - 1, n)]
        v_lip_l[(1, n)] = bm.verts.new(Vector((-0.026, -0.035, z)))

    for n in range(len(zs) - 1):
        bm.faces.new((
            v_lip_l[(0, n)],
            v_lip_l[(1, n)],
            v_lip_l[(1, n + 1)],
            v_lip_l[(0, n + 1)]
        ))

    # Right Lip (X from 0.040 to 0.026)
    v_lip_r = {}
    for n, z in enumerate(zs):
        v_lip_r[(0, n)] = v_right[(len(ys_side) - 1, n)]
        v_lip_r[(1, n)] = bm.verts.new(Vector((0.026, -0.035, z)))

    for n in range(len(zs) - 1):
        bm.faces.new((
            v_lip_r[(0, n)],
            v_lip_r[(1, n)],
            v_lip_r[(1, n + 1)],
            v_lip_r[(0, n + 1)]
        ))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("ColumnSegmentMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_upright_column(name, x, y, total_height, seg_mesh, mat):
    """Instantiates a full-height column object using vertical array of perforated segments."""
    obj = bpy.data.objects.new(name, seg_mesh.copy())
    obj.location = Vector((x, y, 0))
    bpy.context.collection.objects.link(obj)

    # Array modifier for repeating vertical perforations
    count = max(1, int(round(total_height / 0.05)))
    mod_arr = obj.modifiers.new(name="Array", type='ARRAY')
    mod_arr.count = count
    mod_arr.use_relative_offset = True
    mod_arr.relative_offset_displace = (0.0, 0.0, 1.0)
    if hasattr(mod_arr, "use_merge_vertices"):
        mod_arr.use_merge_vertices = True
    elif hasattr(mod_arr, "use_merge"):
        mod_arr.use_merge = True

    # Solidify modifier for sheet metal thickness
    mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.003
    mod_solid.offset = -1.0

    obj.data.materials.append(mat)
    return obj

def build_footplate(bm, pos):
    """Adds a steel baseplate with anchor bolts and corner gussets at the column base."""
    # Base plate
    add_local_box(bm, pos + Vector((0, 0, 0.005)), Vector((0.13, 0.13, 0.010)))
    
    # 4 Anchor bolts with hex heads
    for bx in [-0.048, 0.048]:
        for by in [-0.048, 0.048]:
            add_local_box(bm, pos + Vector((bx, by, 0.014)), Vector((0.016, 0.016, 0.012)))
            add_local_box(bm, pos + Vector((bx, by, 0.024)), Vector((0.010, 0.010, 0.012)))

    # Triangular gusset plates
    for side_x in [-0.045, 0.045]:
        add_local_box(bm, pos + Vector((side_x, 0, 0.045)), Vector((0.004, 0.090, 0.070)))

def add_brace_strut(bm, p1, p2, width=0.035, depth=0.025, thick=0.003):
    """Adds a C-channel structural bracing strut between two points."""
    vec = p2 - p1
    length = vec.length
    if length < 0.001:
        return
    mid = (p1 + p2) * 0.5
    
    z_axis = vec.normalized()
    up = Vector((1, 0, 0)) if abs(z_axis.x) < 0.9 else Vector((0, 1, 0))
    x_axis = up.cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    
    rot_mat = Matrix((
        (x_axis.x, y_axis.x, z_axis.x),
        (x_axis.y, y_axis.y, z_axis.y),
        (x_axis.z, y_axis.z, z_axis.z)
    )).to_4x4()
    
    half_w = width / 2.0
    half_d = depth / 2.0
    
    # Web plate
    add_local_box(bm, mid, Vector((width, thick, length)), rot_mat, offset=Vector((0, -half_d + thick/2, 0)))
    # Side flanges
    add_local_box(bm, mid, Vector((thick, depth, length)), rot_mat, offset=Vector((-half_w + thick/2, 0, 0)))
    add_local_box(bm, mid, Vector((thick, depth, length)), rot_mat, offset=Vector((half_w - thick/2, 0, 0)))

def build_upright_frame_bracing(bm, frame_x, depth, height):
    """Constructs diagonal and horizontal bracing lattice inside an upright frame."""
    y_front = depth / 2.0
    y_rear = -depth / 2.0
    
    # Bottom & top horizontal tie braces
    add_brace_strut(bm, Vector((frame_x, y_rear, 0.10)), Vector((frame_x, y_front, 0.10)))
    add_brace_strut(bm, Vector((frame_x, y_rear, height - 0.10)), Vector((frame_x, y_front, height - 0.10)))
    
    # K-bracing / Zig-zag nodes along frame height
    z_nodes = []
    z_curr = 0.10
    step_z = 0.55
    while z_curr < height - 0.25:
        z_nodes.append(z_curr)
        z_curr += step_z
    z_nodes.append(height - 0.10)
    
    for i in range(len(z_nodes) - 1):
        z1 = z_nodes[i]
        z2 = z_nodes[i+1]
        if i % 2 == 0:
            p1 = Vector((frame_x, y_rear, z1))
            p2 = Vector((frame_x, y_front, z2))
        else:
            p1 = Vector((frame_x, y_front, z1))
            p2 = Vector((frame_x, y_rear, z2))
        
        add_brace_strut(bm, p1, p2)
        
        # Connection plates and hardware bolts at nodes
        for node in [p1, p2]:
            add_local_box(bm, node, Vector((0.050, 0.008, 0.024)))
            add_local_box(bm, node + Vector((0.026, 0, 0)), Vector((0.008, 0.020, 0.016)))

def build_load_beam(name, x1, x2, y, z, mat_beam, mat_clip):
    """Builds a horizontal orange step beam with end connector brackets and safety pins."""
    bm = bmesh.new()
    beam_len = x2 - x1
    center_x = (x1 + x2) / 2.0
    
    beam_h = 0.100
    beam_w = 0.048
    step_d = 0.020
    step_h = 0.020
    
    # Main outer box beam body
    add_local_box(bm, Vector((center_x, y, z)), Vector((beam_len, beam_w, beam_h)))
    
    # Step cutout ledge for holding wire mesh deck
    inner_sign = -1.0 if y > 0 else 1.0
    step_y_offset = inner_sign * (beam_w / 2.0 - step_d / 2.0)
    step_z_offset = (beam_h / 2.0 - step_h / 2.0)
    add_local_box(bm, Vector((center_x, y + step_y_offset, z + step_z_offset)), Vector((beam_len + 0.002, step_d, step_h)))

    # Heavy-duty end connector brackets (wrapping around uprights)
    for end_x, dir_sign in [(x1 + 0.006, -1), (x2 - 0.006, 1)]:
        # Connector plate
        add_local_box(bm, Vector((end_x, y, z)), Vector((0.014, 0.056, 0.170)))
        # Wrap flange
        add_local_box(bm, Vector((end_x - dir_sign * 0.020, y + inner_sign * 0.028, z)), Vector((0.042, 0.006, 0.170)))
        
        # Locking hooks
        for hz in [z - 0.05, z, z + 0.05]:
            add_local_box(bm, Vector((end_x + dir_sign * 0.010, y + inner_sign * 0.034, hz)), Vector((0.018, 0.012, 0.018)))

        # Yellow/silver safety locking pin
        add_local_box(bm, Vector((end_x, y + inner_sign * 0.030, z + 0.068)), Vector((0.016, 0.016, 0.016)))

    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    beam_obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(beam_obj)
    beam_obj.data.materials.append(mat_beam)
    return beam_obj

def build_wire_deck_panel(bm, x_min, x_max, y_min, y_max, z_base):
    """Builds an industrial wire mesh decking panel with support channels and waterfall edges."""
    width = x_max - x_min
    depth = y_max - y_min
    center_x = (x_min + x_max) / 2.0
    center_y = (y_min + y_max) / 2.0
    
    # Under-mesh structural support hat-channels (3 per panel)
    for chan_x in [center_x - width * 0.30, center_x, center_x + width * 0.30]:
        add_local_box(bm, Vector((chan_x, center_y, z_base - 0.012)), Vector((0.045, depth - 0.02, 0.024)))
        add_local_box(bm, Vector((chan_x, center_y, z_base - 0.002)), Vector((0.068, depth, 0.003)))

    # Main wire mesh grid
    z_wire = z_base + 0.003
    wire_r = 0.0025
    
    # Transverse wires (Front-to-Back) with waterfall ends over beams
    num_y_wires = max(4, int(width / 0.055))
    for i in range(num_y_wires + 1):
        wx = x_min + i * (width / num_y_wires)
        add_local_box(bm, Vector((wx, center_y, z_wire)), Vector((wire_r * 2, depth, wire_r * 2)))
        
        # Front/rear waterfall bend lips
        add_local_box(bm, Vector((wx, y_min - 0.008, z_wire - 0.015)), Vector((wire_r * 2, wire_r * 2, 0.030)))
        add_local_box(bm, Vector((wx, y_max + 0.008, z_wire - 0.015)), Vector((wire_r * 2, wire_r * 2, 0.030)))

    # Longitudinal wires (Left-to-Right)
    num_x_wires = max(4, int(depth / 0.10))
    for j in range(num_x_wires + 1):
        wy = y_min + j * (depth / num_x_wires)
        add_local_box(bm, Vector((center_x, wy, z_wire + wire_r * 2)), Vector((width, wire_r * 2, wire_r * 2)))

def build_pallet_with_cargo(x, y, z, mat_wood, mat_box, stack_variant=0):
    """Generates a wooden Euro-pallet loaded with stacked cardboard boxes."""
    bm_wood = bmesh.new()
    bm_box = bmesh.new()
    
    p_w, p_d = 1.20, 0.80
    
    # Bottom boards (3)
    for by in [-0.35, 0.0, 0.35]:
        add_local_box(bm_wood, Vector((x, y + by, z + 0.010)), Vector((p_w, 0.10, 0.020)))

    # Wooden Blocks (9)
    for bx in [-0.52, 0.0, 0.52]:
        for by in [-0.35, 0.0, 0.35]:
            add_local_box(bm_wood, Vector((x + bx, y + by, z + 0.060)), Vector((0.10, 0.10, 0.080)))

    # Stringer Boards (3)
    for bx in [-0.52, 0.0, 0.52]:
        add_local_box(bm_wood, Vector((x + bx, y, z + 0.110)), Vector((0.10, p_d, 0.020)))

    # Top Deck Boards (5)
    for by in [-0.35, -0.175, 0.0, 0.175, 0.35]:
        add_local_box(bm_wood, Vector((x, y + by, z + 0.134)), Vector((p_w, 0.14, 0.022)))

    # Stacked Cargo Boxes on Top
    z_cargo = z + 0.145
    if stack_variant == 0:
        boxes_config = [
            (Vector((-0.28, -0.19, z_cargo + 0.20)), Vector((0.55, 0.36, 0.40))),
            (Vector(( 0.28, -0.19, z_cargo + 0.20)), Vector((0.55, 0.36, 0.40))),
            (Vector((-0.28,  0.19, z_cargo + 0.20)), Vector((0.55, 0.36, 0.40))),
            (Vector(( 0.28,  0.19, z_cargo + 0.20)), Vector((0.55, 0.36, 0.40))),
            (Vector((-0.28,  0.0,  z_cargo + 0.55)), Vector((0.55, 0.74, 0.30))),
            (Vector(( 0.28,  0.0,  z_cargo + 0.55)), Vector((0.55, 0.74, 0.30))),
            (Vector(( 0.0,   0.0,  z_cargo + 0.80)), Vector((0.90, 0.60, 0.20))),
        ]
    else:
        boxes_config = [
            (Vector((-0.30, 0.0, z_cargo + 0.25)), Vector((0.56, 0.76, 0.50))),
            (Vector(( 0.30, 0.0, z_cargo + 0.25)), Vector((0.56, 0.76, 0.50))),
            (Vector((-0.30, 0.0, z_cargo + 0.65)), Vector((0.56, 0.76, 0.30))),
            (Vector(( 0.30, 0.0, z_cargo + 0.65)), Vector((0.56, 0.76, 0.30))),
        ]
    
    for b_pos, b_size in boxes_config:
        add_local_box(bm_box, Vector((x, y, 0)) + b_pos, b_size)

    # Convert Pallet Wood BMesh
    mesh_w = bpy.data.meshes.new("PalletWoodMesh")
    bm_wood.to_mesh(mesh_w)
    bm_wood.free()
    obj_w = bpy.data.objects.new("PalletWood", mesh_w)
    bpy.context.collection.objects.link(obj_w)
    obj_w.data.materials.append(mat_wood)

    # Convert Cargo Box BMesh
    mesh_b = bpy.data.meshes.new("CargoBoxesMesh")
    bm_box.to_mesh(mesh_b)
    bm_box.free()
    obj_b = bpy.data.objects.new("CargoBoxes", mesh_b)
    bpy.context.collection.objects.link(obj_b)
    obj_b.data.materials.append(mat_box)

def main():
    clear_scene()

    # Define High-Quality Materials
    mat_dark_steel  = create_material("UprightDarkSteel", (0.09, 0.11, 0.14, 1.0), metallic=0.88, roughness=0.32)
    mat_orange_beam = create_material("BeamSafetyOrange", (0.88, 0.24, 0.02, 1.0), metallic=0.60, roughness=0.38)
    mat_galvanized  = create_material("GalvanizedWire", (0.68, 0.70, 0.72, 1.0), metallic=0.92, roughness=0.22)
    mat_hardware    = create_material("HardwareZinc", (0.82, 0.84, 0.86, 1.0), metallic=0.95, roughness=0.18)
    mat_wood        = create_material("PalletPine", (0.54, 0.40, 0.23, 1.0), metallic=0.0, roughness=0.75)
    mat_cardboard   = create_material("CardboardBrown", (0.48, 0.34, 0.20, 1.0), metallic=0.0, roughness=0.85)

    # Rack Overall Dimensions
    rack_height = 4.10      # 4.1 meters tall upright columns
    rack_depth = 1.05       # 1.05 meters deep frame
    bay_width = 2.40        # 2.4 meters wide per shelf bay
    num_bays = 2            # 2 bays = 3 upright frames

    frame_x_positions = [-bay_width, 0.0, bay_width]
    
    # 1. Create Base Column Perforated Segment Mesh
    col_seg_mesh = create_column_segment_mesh()

    # 2. Build Upright Frames (Columns + Baseplates + Diagonal Bracing)
    for idx, fx in enumerate(frame_x_positions):
        # Perforated Column Posts (Front & Rear)
        build_upright_column(f"Column_Rear_{idx}", fx, -rack_depth/2.0, rack_height, col_seg_mesh, mat_dark_steel)
        build_upright_column(f"Column_Front_{idx}", fx, rack_depth/2.0, rack_height, col_seg_mesh, mat_dark_steel)
        
        # Base Footplates & Frame Cross-Bracing lattice inside single BMesh
        bm_frame_acc = bmesh.new()
        build_footplate(bm_frame_acc, Vector((fx, -rack_depth/2.0, 0.0)))
        build_footplate(bm_frame_acc, Vector((fx,  rack_depth/2.0, 0.0)))
        build_upright_frame_bracing(bm_frame_acc, fx, rack_depth, rack_height)

        mesh_frame_acc = bpy.data.meshes.new(f"UprightFrame_Acc_{idx}_Mesh")
        bm_frame_acc.to_mesh(mesh_frame_acc)
        bm_frame_acc.free()
        
        obj_frame_acc = bpy.data.objects.new(f"UprightFrame_Acc_{idx}", mesh_frame_acc)
        bpy.context.collection.objects.link(obj_frame_acc)
        obj_frame_acc.data.materials.append(mat_dark_steel)

    # 3. Build Horizontal Load Beams & Wire Mesh Decking
    beam_levels_z = [0.45, 1.45, 2.45, 3.45]  # 4 storage levels
    
    bm_all_decks = bmesh.new()

    for level_idx, bz in enumerate(beam_levels_z):
        for bay in range(num_bays):
            x_start = frame_x_positions[bay] + 0.042
            x_end = frame_x_positions[bay + 1] - 0.042
            
            # Front Step Beam
            build_load_beam(f"Beam_L{level_idx}_Bay{bay}_F", x_start, x_end, rack_depth/2.0, bz, mat_orange_beam, mat_hardware)
            # Rear Step Beam
            build_load_beam(f"Beam_L{level_idx}_Bay{bay}_R", x_start, x_end, -rack_depth/2.0, bz, mat_orange_beam, mat_hardware)

            # Wire Mesh Decking Panels (3 panels per bay level)
            bay_span = x_end - x_start
            panel_w = bay_span / 3.0
            z_deck_surface = bz + 0.050 - 0.020
            
            for p in range(3):
                px_min = x_start + p * panel_w + 0.006
                px_max = px_min + panel_w - 0.012
                py_min = -rack_depth/2.0 + 0.022
                py_max =  rack_depth/2.0 - 0.022
                
                build_wire_deck_panel(bm_all_decks, px_min, px_max, py_min, py_max, z_deck_surface)

    # Convert Combined Wire Decks BMesh to Object
    mesh_decks = bpy.data.meshes.new("WireMeshDecksMesh")
    bm_all_decks.to_mesh(mesh_decks)
    bm_all_decks.free()
    obj_decks = bpy.data.objects.new("WireMeshDecks", mesh_decks)
    bpy.context.collection.objects.link(obj_decks)
    obj_decks.data.materials.append(mat_galvanized)

    # 4. Add Cargo / Loaded Pallets on Shelf Levels
    build_pallet_with_cargo(-1.70, 0.0, 0.45 + 0.03, mat_wood, mat_cardboard, stack_variant=0)
    build_pallet_with_cargo(-0.70, 0.0, 0.45 + 0.03, mat_wood, mat_cardboard, stack_variant=1)
    build_pallet_with_cargo( 1.20, 0.0, 0.45 + 0.03, mat_wood, mat_cardboard, stack_variant=0)
    
    build_pallet_with_cargo(-1.20, 0.0, 1.45 + 0.03, mat_wood, mat_cardboard, stack_variant=1)
    build_pallet_with_cargo( 0.70, 0.0, 1.45 + 0.03, mat_wood, mat_cardboard, stack_variant=0)
    build_pallet_with_cargo( 1.70, 0.0, 1.45 + 0.03, mat_wood, mat_cardboard, stack_variant=1)

    build_pallet_with_cargo(-1.70, 0.0, 2.45 + 0.03, mat_wood, mat_cardboard, stack_variant=0)
    build_pallet_with_cargo( 0.70, 0.0, 2.45 + 0.03, mat_wood, mat_cardboard, stack_variant=1)

if __name__ == "__main__":
    main()
