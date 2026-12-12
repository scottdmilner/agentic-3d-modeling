import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    # Remove existing orphan data
    for block in bpy.data.meshes:
        if block.users == 0:
            bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        if block.users == 0:
            bpy.data.materials.remove(block)

def create_material(name, color, metallic=0.8, roughness=0.35):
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
    """Adds a box to a bmesh with optional rotation and offset."""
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

def build_column_cutter_mesh(height):
    """Creates a single mesh containing all perforation cutters for an upright column."""
    bm = bmesh.new()
    
    # Front face teardrop/rectangular slots (2 rows)
    z_slot = 0.08
    while z_slot < height - 0.05:
        for x_off in [-0.020, 0.020]:
            add_local_box(bm, Vector((x_off, 0.035, z_slot)), Vector((0.009, 0.030, 0.022)))
        z_slot += 0.05

    # Side face round/oblong mounting holes
    z_side = 0.12
    while z_side < height - 0.08:
        for x_side in [-0.040, 0.040]:
            add_local_box(bm, Vector((x_side, 0.0, z_side)), Vector((0.030, 0.012, 0.012)))
        z_side += 0.15

    mesh = bpy.data.meshes.new("ColumnCutterMesh")
    bm.to_mesh(mesh)
    bm.free()
    cutter_obj = bpy.data.objects.new("ColumnCutter", mesh)
    bpy.context.collection.objects.link(cutter_obj)
    return cutter_obj

def create_upright_column(name, x, y, height, cutter_obj, mat):
    """Generates a roll-formed perforated C-channel column."""
    bm = bmesh.new()
    
    # 2D profile vertices of roll-formed C-channel
    profile_2d = [
        Vector((-0.018, -0.022, 0)),
        Vector((-0.018, -0.035, 0)),
        Vector((-0.040, -0.035, 0)),
        Vector((-0.040,  0.035, 0)),
        Vector(( 0.040,  0.035, 0)),
        Vector(( 0.040, -0.035, 0)),
        Vector(( 0.018, -0.035, 0)),
        Vector(( 0.018, -0.022, 0))
    ]
    
    # Create bottom vertices
    v_bottom = [bm.verts.new(p) for p in profile_2d]
    edges_bottom = []
    for i in range(len(v_bottom) - 1):
        edges_bottom.append(bm.edges.new((v_bottom[i], v_bottom[i+1])))

    # Extrude along Z
    res = bmesh.ops.extrude_edge_only(bm, edges=edges_bottom)
    v_extruded = [v for v in res['geom'] if isinstance(v, bmesh.types.BMVert)]
    for v in v_extruded:
        v.co.z += height

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    col_obj = bpy.data.objects.new(name, mesh)
    col_obj.location = Vector((x, y, 0))
    bpy.context.collection.objects.link(col_obj)

    # Add Solidify modifier for wall thickness
    mod_solid = col_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.003
    mod_solid.offset = -1.0
    
    # Add Boolean modifier for slot perforations
    mod_bool = col_obj.modifiers.new(name="Perforations", type='BOOLEAN')
    mod_bool.object = cutter_obj
    mod_bool.operation = 'DIFFERENCE'
    mod_bool.solver = 'FAST'

    # Assign material
    col_obj.data.materials.append(mat)
    
    return col_obj

def build_footplate(bm, pos, mat_index=0):
    """Adds a steel baseplate with anchor bolt holes and gussets at column base."""
    # Base plate
    add_local_box(bm, pos + Vector((0, 0, 0.004)), Vector((0.11, 0.13, 0.008)))
    
    # Anchor bolts
    for bx in [-0.042, 0.042]:
        for by in [-0.050, 0.050]:
            add_local_box(bm, pos + Vector((bx, by, 0.012)), Vector((0.014, 0.014, 0.016)))
            add_local_box(bm, pos + Vector((bx, by, 0.022)), Vector((0.010, 0.010, 0.010)))

    # Triangular side gusset plates
    for side_x in [-0.042, 0.042]:
        add_local_box(bm, pos + Vector((side_x, 0, 0.040)), Vector((0.004, 0.080, 0.065)))

def add_brace_strut(bm, p1, p2, width=0.032, depth=0.022, thick=0.0025):
    """Adds a C-channel bracing strut connecting p1 and p2."""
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
    
    # Back web
    add_local_box(bm, mid, Vector((width, thick, length)), rot_mat, offset=Vector((0, -half_d + thick/2, 0)))
    # Left flange
    add_local_box(bm, mid, Vector((thick, depth, length)), rot_mat, offset=Vector((-half_w + thick/2, 0, 0)))
    # Right flange
    add_local_box(bm, mid, Vector((thick, depth, length)), rot_mat, offset=Vector((half_w - thick/2, 0, 0)))

def build_upright_frame_bracing(bm, depth, height):
    """Constructs diagonal and horizontal bracing between front and rear columns of an upright frame."""
    y_front = depth / 2.0 - 0.035
    y_rear = -depth / 2.0 + 0.035
    
    # Horizontal bottom & top braces
    add_brace_strut(bm, Vector((0, y_rear, 0.12)), Vector((0, y_front, 0.12)))
    add_brace_strut(bm, Vector((0, y_rear, height - 0.12)), Vector((0, y_front, height - 0.12)))
    
    # Zig-zag diagonal bracing
    z_nodes = []
    z_curr = 0.12
    step_z = 0.58
    while z_curr < height - 0.20:
        z_nodes.append(z_curr)
        z_curr += step_z
    z_nodes.append(height - 0.12)
    
    for i in range(len(z_nodes) - 1):
        z1 = z_nodes[i]
        z2 = z_nodes[i+1]
        if i % 2 == 0:
            p1 = Vector((0, y_rear, z1))
            p2 = Vector((0, y_front, z2))
        else:
            p1 = Vector((0, y_front, z1))
            p2 = Vector((0, y_rear, z2))
        
        add_brace_strut(bm, p1, p2)
        
        # Connection bolt hardware at nodes
        for node_p in [p1, p2]:
            add_local_box(bm, node_p, Vector((0.045, 0.008, 0.016)))
            add_local_box(bm, node_p + Vector((0.024, 0, 0)), Vector((0.008, 0.018, 0.014)))

def build_load_beam(name, x1, x2, y, z, mat_beam, mat_clip):
    """Builds a horizontal step beam with heavy-duty end connectors and safety clips."""
    bm = bmesh.new()
    beam_len = x2 - x1
    center_x = (x1 + x2) / 2.0
    
    # Beam Step Profile
    beam_h = 0.095
    beam_w = 0.045
    step_d = 0.018
    step_h = 0.018
    
    # Main outer box
    add_local_box(bm, Vector((center_x, y, z)), Vector((beam_len, beam_w, beam_h)))
    
    # Step cutout representation (inner top ledge for wire mesh deck)
    inner_sign = -1.0 if y > 0 else 1.0
    step_y_offset = inner_sign * (beam_w / 2.0 - step_d / 2.0)
    step_z_offset = (beam_h / 2.0 - step_h / 2.0)
    add_local_box(bm, Vector((center_x, y + step_y_offset, z + step_z_offset)), Vector((beam_len + 0.002, step_d, step_h)))

    # End Connectors (Hook brackets welded to beam ends)
    for end_x, dir_sign in [(x1 + 0.006, -1), (x2 - 0.006, 1)]:
        # Vertical connector plate wrapping upright front face
        add_local_box(bm, Vector((end_x, y, z)), Vector((0.012, 0.052, 0.160)))
        # Side wrapping flange
        add_local_box(bm, Vector((end_x - dir_sign * 0.020, y + inner_sign * 0.026, z)), Vector((0.040, 0.006, 0.160)))
        
        # Locking hooks inserted into column perforations
        for hz in [z - 0.05, z, z + 0.05]:
            add_local_box(bm, Vector((end_x + dir_sign * 0.010, y + inner_sign * 0.032, hz)), Vector((0.016, 0.012, 0.018)))

        # Safety lock pin (accent color element)
        add_local_box(bm, Vector((end_x, y + inner_sign * 0.028, z + 0.065)), Vector((0.016, 0.016, 0.016)))

    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    beam_obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(beam_obj)
    beam_obj.data.materials.append(mat_beam)
    return beam_obj

def build_wire_deck_panel(bm, x_min, x_max, y_min, y_max, z_base):
    """Builds a realistic industrial wire mesh decking panel with support channels and waterfall edges."""
    width = x_max - x_min
    depth = y_max - y_min
    center_x = (x_min + x_max) / 2.0
    center_y = (y_min + y_max) / 2.0
    
    # 1. Under-mesh Support Hat-Channels (3 channels front-to-back)
    for chan_x in [center_x - width * 0.28, center_x, center_x + width * 0.28]:
        add_local_box(bm, Vector((chan_x, center_y, z_base - 0.012)), Vector((0.042, depth - 0.02, 0.022)))
        # Flanges resting on beam step
        add_local_box(bm, Vector((chan_x, center_y, z_base - 0.002)), Vector((0.065, depth, 0.003)))

    # 2. Main Wire Grid (Transverse and Longitudinal Rods)
    z_wire = z_base + 0.003
    wire_r = 0.0025
    
    # Transverse wires (Front-to-Back, Y-direction)
    num_y_wires = max(4, int(width / 0.05))
    for i in range(num_y_wires + 1):
        wx = x_min + i * (width / num_y_wires)
        add_local_box(bm, Vector((wx, center_y, z_wire)), Vector((wire_r * 2, depth, wire_r * 2)))
        
        # Front and rear waterfall bends (curving down over beam step)
        add_local_box(bm, Vector((wx, y_min - 0.008, z_wire - 0.015)), Vector((wire_r * 2, wire_r * 2, 0.030)))
        add_local_box(bm, Vector((wx, y_max + 0.008, z_wire - 0.015)), Vector((wire_r * 2, wire_r * 2, 0.030)))

    # Longitudinal wires (Left-to-Right, X-direction)
    num_x_wires = max(4, int(depth / 0.10))
    for j in range(num_x_wires + 1):
        wy = y_min + j * (depth / num_x_wires)
        add_local_box(bm, Vector((center_x, wy, z_wire + wire_r * 2)), Vector((width, wire_r * 2, wire_r * 2)))

def build_pallet_with_cargo(x, y, z, mat_wood, mat_box):
    """Generates a standard wooden pallet loaded with stacked cardboard boxes."""
    bm_wood = bmesh.new()
    bm_box = bmesh.new()
    
    # Wooden Euro-Pallet (1.2m x 0.8m x 0.144m)
    p_w, p_d = 1.20, 0.80
    
    # Bottom boards (3)
    for by in [-0.35, 0.0, 0.35]:
        add_local_box(bm_wood, Vector((x, y + by, z + 0.010)), Vector((p_w, 0.10, 0.020)))

    # Solid Blocks (9)
    for bx in [-0.52, 0.0, 0.52]:
        for by in [-0.35, 0.0, 0.35]:
            add_local_box(bm_wood, Vector((x + bx, y + by, z + 0.060)), Vector((0.10, 0.10, 0.080)))

    # Top Stringer Boards (3)
    for bx in [-0.52, 0.0, 0.52]:
        add_local_box(bm_wood, Vector((x + bx, y, z + 0.110)), Vector((0.10, p_d, 0.020)))

    # Top Deck Boards (5)
    for by in [-0.35, -0.175, 0.0, 0.175, 0.35]:
        add_local_box(bm_wood, Vector((x, y + by, z + 0.134)), Vector((p_w, 0.14, 0.022)))

    # Cargo Boxes Stacked on Top
    z_cargo_base = z + 0.145
    boxes_config = [
        # Layer 1
        (Vector((-0.28, -0.19, z_cargo_base + 0.20)), Vector((0.55, 0.36, 0.40))),
        (Vector(( 0.28, -0.19, z_cargo_base + 0.20)), Vector((0.55, 0.36, 0.40))),
        (Vector((-0.28,  0.19, z_cargo_base + 0.20)), Vector((0.55, 0.36, 0.40))),
        (Vector(( 0.28,  0.19, z_cargo_base + 0.20)), Vector((0.55, 0.36, 0.40))),
        # Layer 2
        (Vector((-0.28,  0.0,  z_cargo_base + 0.55)), Vector((0.55, 0.74, 0.30))),
        (Vector(( 0.28,  0.0,  z_cargo_base + 0.55)), Vector((0.55, 0.74, 0.30))),
        # Top Layer
        (Vector(( 0.0,   0.0,  z_cargo_base + 0.80)), Vector((0.90, 0.60, 0.20))),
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

    # Define Materials
    mat_dark_steel = create_material("UprightDarkSteel", (0.08, 0.10, 0.13, 1.0), metallic=0.88, roughness=0.35)
    mat_orange_beam = create_material("BeamOrange", (0.85, 0.22, 0.02, 1.0), metallic=0.65, roughness=0.40)
    mat_galvanized  = create_material("GalvanizedWire", (0.65, 0.67, 0.70, 1.0), metallic=0.92, roughness=0.25)
    mat_hardware    = create_material("HardwareZinc", (0.82, 0.84, 0.86, 1.0), metallic=0.95, roughness=0.18)
    mat_wood        = create_material("PalletPine", (0.52, 0.38, 0.22, 1.0), metallic=0.0, roughness=0.75)
    mat_cardboard   = create_material("CardboardBrown", (0.48, 0.35, 0.20, 1.0), metallic=0.0, roughness=0.85)

    # Rack Overall Dimensions
    rack_height = 4.20      # 4.2 meters tall
    rack_depth = 1.10       # 1.1 meters deep
    bay_width = 2.50        # 2.5 meters wide per bay
    num_bays = 2            # 2 bays = 3 upright frames

    frame_x_positions = [-bay_width, 0.0, bay_width]
    
    # 1. Generate Perforated Cutter Object
    cutter_obj = build_column_cutter_mesh(rack_height)

    # 2. Build Upright Frames (Columns + Footplates + Cross Bracing)
    for idx, fx in enumerate(frame_x_positions):
        # Front & Rear Columns
        col_rear = create_upright_column(f"Column_Rear_{idx}", fx, -rack_depth/2.0, rack_height, cutter_obj, mat_dark_steel)
        col_front = create_upright_column(f"Column_Front_{idx}", fx, rack_depth/2.0, rack_height, cutter_obj, mat_dark_steel)
        
        # Frame Base Footplates and Bracing Lattice inside single BMesh object per frame
        bm_frame_acc = bmesh.new()
        build_footplate(bm_frame_acc, Vector((fx, -rack_depth/2.0, 0.0)))
        build_footplate(bm_frame_acc, Vector((fx,  rack_depth/2.0, 0.0)))
        
        # Diagonal & Horizontal Bracing between front and rear columns
        # Move bracing to frame local space
        bm_bracing = bmesh.new()
        build_upright_frame_bracing(bm_bracing, rack_depth, rack_height)
        
        # Transform bracing to fx position
        for v in bm_bracing.verts:
            v.co.x += fx
            bm_frame_acc.verts.new(v.co)
        bm_bracing.free()

        mesh_frame_acc = bpy.data.meshes.new(f"UprightFrame_Acc_{idx}_Mesh")
        bm_frame_acc.to_mesh(mesh_frame_acc)
        bm_frame_acc.free()
        
        obj_frame_acc = bpy.data.objects.new(f"UprightFrame_Acc_{idx}", mesh_frame_acc)
        bpy.context.collection.objects.link(obj_frame_acc)
        obj_frame_acc.data.materials.append(mat_dark_steel)

    # Hide/unlink the temporary cutter object
    bpy.context.collection.objects.unlink(cutter_obj)

    # 3. Build Horizontal Load Beams & Wire Decking
    beam_levels_z = [0.45, 1.45, 2.45, 3.45]  # 4 storage shelf levels
    
    # Combined wire mesh deck BMesh for high efficiency
    bm_all_decks = bmesh.new()

    for level_idx, bz in enumerate(beam_levels_z):
        for bay in range(num_bays):
            x_start = frame_x_positions[bay] + 0.040
            x_end = frame_x_positions[bay + 1] - 0.040
            
            # Front Beam
            build_load_beam(f"Beam_L{level_idx}_Bay{bay}_F", x_start, x_end, rack_depth/2.0, bz, mat_orange_beam, mat_hardware)
            # Rear Beam
            build_load_beam(f"Beam_L{level_idx}_Bay{bay}_R", x_start, x_end, -rack_depth/2.0, bz, mat_orange_beam, mat_hardware)

            # Wire Mesh Decking Panels (3 panels per bay level)
            bay_span = x_end - x_start
            panel_w = bay_span / 3.0
            z_deck_surface = bz + 0.045 - 0.018  # Seated inside beam step
            
            for p in range(3):
                px_min = x_start + p * panel_w + 0.005
                px_max = px_min + panel_w - 0.010
                py_min = -rack_depth/2.0 + 0.020
                py_max =  rack_depth/2.0 - 0.020
                
                build_wire_deck_panel(bm_all_decks, px_min, px_max, py_min, py_max, z_deck_surface)

    # Convert Wire Decks BMesh to Object
    mesh_decks = bpy.data.meshes.new("WireMeshDecksMesh")
    bm_all_decks.to_mesh(mesh_decks)
    bm_all_decks.free()
    obj_decks = bpy.data.objects.new("WireMeshDecks", mesh_decks)
    bpy.context.collection.objects.link(obj_decks)
    obj_decks.data.materials.append(mat_galvanized)

    # 4. Add Cargo / Loaded Pallets on Select Shelf Levels
    # Level 1 Pallets
    build_pallet_with_cargo(-1.75, 0.0, 0.45 + 0.03, mat_wood, mat_cardboard)
    build_pallet_with_cargo(-0.75, 0.0, 0.45 + 0.03, mat_wood, mat_cardboard)
    build_pallet_with_cargo( 1.25, 0.0, 0.45 + 0.03, mat_wood, mat_cardboard)
    
    # Level 2 Pallet
    build_pallet_with_cargo(-1.25, 0.0, 1.45 + 0.03, mat_wood, mat_cardboard)
    build_pallet_with_cargo( 0.75, 0.0, 1.45 + 0.03, mat_wood, mat_cardboard)

if __name__ == "__main__":
    main()