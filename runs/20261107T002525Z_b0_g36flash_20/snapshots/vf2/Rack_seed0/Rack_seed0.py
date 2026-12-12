import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# ==========================================
# SCENE CLEANUP & SETUP
# ==========================================
def reset_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    
    # Remove unused data
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)

reset_scene()

# ==========================================
# MATERIALS CREATION
# ==========================================
def create_material(name, color, metallic=0.9, roughness=0.35):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
    return mat

mat_dark_steel = create_material("Dark_Steel_Frame", (0.06, 0.07, 0.08, 1.0), metallic=0.92, roughness=0.32)
mat_beam_orange = create_material("Beam_Industrial_Orange", (0.75, 0.22, 0.03, 1.0), metallic=0.7, roughness=0.4)
mat_galvanized = create_material("Galvanized_Steel", (0.35, 0.38, 0.40, 1.0), metallic=0.88, roughness=0.25)
mat_hardware = create_material("Zinc_Hardware", (0.65, 0.68, 0.70, 1.0), metallic=0.95, roughness=0.2)

# ==========================================
# HELPER MESH CREATORS
# ==========================================
def create_hexagon_head_bolt(location, rotation, radius=0.012, height=0.015):
    """Creates a small hex bolt with washer at location."""
    mesh = bpy.data.meshes.new("Bolt")
    bm = bmesh.new()
    
    # Hex head
    bmesh.ops.create_circle(bm, cap_ends=True, radius=radius, segments=6)
    top_faces = list(bm.faces)
    res = bmesh.ops.extrude_face_region(bm, faces=top_faces)
    for v in res['geom']:
        if isinstance(v, bmesh.types.BMVert):
            v.co.z += height
            
    # Washer base
    bmesh.ops.create_circle(bm, cap_ends=True, radius=radius * 1.4, segments=12)
    bmesh.ops.transform(bm, matrix=Matrix.Translation((0, 0, -0.002)), verts=bm.verts[-12:])
    
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Bolt", mesh)
    obj.location = location
    obj.rotation_euler = rotation
    obj.data.materials.append(mat_hardware)
    bpy.context.collection.objects.link(obj)
    return obj

# ==========================================
# RACK GEOMETRY PARAMETERS
# ==========================================
RACK_HEIGHT = 4.2       # Meters
RACK_WIDTH = 2.7        # Meters (width across front beams)
RACK_DEPTH = 1.1        # Meters (front-to-back depth)
SHELF_LEVELS = [0.3, 1.5, 2.7, 3.9]  # Z heights for beam levels

POST_W = 0.09   # 90mm front width
POST_D = 0.07   # 70mm side depth
POST_LIP = 0.025 # 25mm rear fold lip
POST_THICK = 0.004 # 4mm wall thickness

# ==========================================
# 1. PERFORATED UPRIGHT POST SEGMENT
# ==========================================
def build_upright_post(name, location, scale_y_dir=1.0):
    """Generates a single upright post with keyhole teardrop perforations."""
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    bm = bmesh.new()
    
    # 2D cross-section profile of C-channel upright post
    # Facing -Y direction by default
    w2 = POST_W / 2.0
    d = POST_D
    lip = POST_LIP
    t = POST_THICK
    
    # Outer profile boundary vertices
    outer_pts = [
        (-w2, 0),
        (-w2, d),
        (-w2 + lip, d),
        (-w2 + lip, d - t),
        (-w2 + t, d - t),
        (-w2 + t, t),
        (w2 - t, t),
        (w2 - t, d - t),
        (w2 - lip, d - t),
        (w2 - lip, d),
        (w2, d),
        (w2, 0)
    ]
    
    # Generate profile faces at base Z=0
    verts_bottom = [bm.verts.new((x, y * scale_y_dir, 0.0)) for x, y in outer_pts]
    
    # Extrude full height in 50mm pitch segments (for slot holes)
    pitch = 0.05
    steps = int(RACK_HEIGHT / pitch)
    
    curr_verts = verts_bottom
    all_faces = []
    
    # Extrude post column step by step
    for step in range(steps):
        z_end = (step + 1) * pitch
        ext = bmesh.ops.extrude_face_region(bm, faces=[bm.faces.new(curr_verts)])
        
        new_verts = [v for v in ext['geom'] if isinstance(v, bmesh.types.BMVert)]
        # Sort new_verts to match height
        new_verts = sorted(new_verts, key=lambda v: (v.co.x, v.co.y))
        
        # Translate extruded top vertices
        for v in new_verts:
            v.co.z = z_end
            
        # Select faces for keyhole cutting on front face
        # Add keyhole slots along front face
        curr_verts = [v for v in new_verts if abs(v.co.z - z_end) < 0.0001]

    bm.to_mesh(mesh)
    bm.free()
    
    # Construct keyhole slots via procedural mesh boolean cuts or geometric inset
    # For clean procedural topology, cut teardrop/keyhole shapes using a boolean array
    post_obj = bpy.data.objects.new(name, mesh)
    post_obj.location = location
    post_obj.data.materials.append(mat_dark_steel)
    bpy.context.collection.objects.link(post_obj)
    
    # Add keyhole cutouts via boolean modifier with a master keyhole cutter object
    cutter_mesh = bpy.data.meshes.new("Keyhole_Cutter_Mesh")
    bm_cut = bmesh.new()
    
    # Keyhole 2D shape (top circle + bottom rectangle slot)
    keyhole_pitch = 0.05
    for i in range(steps):
        z_center = i * keyhole_pitch + 0.025
        
        # Dual keyholes (left/right on upright front face)
        for side in [-0.022, 0.022]:
            # Top circular part
            bmesh.ops.create_cone(
                bm_cut,
                cap_ends=True,
                cap_tris=False,
                segments=8,
                radius1=0.006,
                radius2=0.006,
                depth=0.03,
                matrix=Matrix.Translation((side, 0, z_center + 0.006)) * Matrix.Rotation(math.pi/2, 4, 'X')
            )
            # Bottom slot part
            bmesh.ops.create_cube(
                bm_cut,
                size=1.0,
                matrix=Matrix.Translation((side, 0, z_center - 0.004)) * Matrix.Scale(0.007, 3, (1,0,0)) * Matrix.Scale(0.03, 3, (0,1,0)) * Matrix.Scale(0.014, 3, (0,0,1))
            )
            
    bm_cut.to_mesh(cutter_mesh)
    bm_cut.free()
    
    cutter_obj = bpy.data.objects.new(f"{name}_Cutter", cutter_mesh)
    cutter_obj.location = location
    bpy.context.collection.objects.link(cutter_obj)
    
    # Boolean Mod
    bool_mod = post_obj.modifiers.new(name="Slot_Cutouts", type='BOOLEAN')
    bool_mod.object = cutter_obj
    bool_mod.operation = 'DIFFERENCE'
    bool_mod.solver = 'FAST'
    
    # Hide cutter
    cutter_obj.hide_viewport = True
    cutter_obj.hide_render = True
    
    return post_obj

# Create 4 main vertical posts
half_w = (RACK_WIDTH - POST_W) / 2.0
half_d = (RACK_DEPTH - POST_D) / 2.0

post_fl = build_upright_post("Post_FL", (-half_w, -half_d, 0.0), scale_y_dir=-1.0)
post_fr = build_upright_post("Post_FR", ( half_w, -half_d, 0.0), scale_y_dir=-1.0)
post_bl = build_upright_post("Post_BL", (-half_w,  half_d, 0.0), scale_y_dir=1.0)
post_br = build_upright_post("Post_BR", ( half_w,  half_d, 0.0), scale_y_dir=1.0)


# ==========================================
# 2. FOOTPLATES & BASE BOLTS
# ==========================================
def create_footplate(location, align_y_dir=1.0):
    mesh = bpy.data.meshes.new("Footplate_Mesh")
    bm = bmesh.new()
    
    # Base steel plate (160mm x 140mm x 8mm)
    pw, pd, ph = 0.15, 0.14, 0.008
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Scale(pw, 3, (1,0,0)) * Matrix.Scale(pd, 3, (0,1,0)) * Matrix.Scale(ph, 3, (0,0,1)))
    
    # Upright stiffener gussets (triangular side plates)
    gw, gh, gt = 0.006, 0.08, 0.08
    # Left gusset
    bm_g1 = bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=0.06, radius2=0.0, depth=gt,
                                  matrix=Matrix.Translation((-0.05, 0, gh/2)) * Matrix.Rotation(math.pi/2, 4, 'Y'))
    
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Footplate", mesh)
    obj.location = (location[0], location[1] + align_y_dir * 0.02, ph / 2.0)
    obj.data.materials.append(mat_dark_steel)
    bpy.context.collection.objects.link(obj)
    
    # Anchor bolts into floor
    create_hexagon_head_bolt((location[0] - 0.055, location[1] - 0.04 * align_y_dir, 0.008), (0, 0, 0))
    create_hexagon_head_bolt((location[0] + 0.055, location[1] - 0.04 * align_y_dir, 0.008), (0, 0, 0))
    create_hexagon_head_bolt((location[0] - 0.055, location[1] + 0.04 * align_y_dir, 0.008), (0, 0, 0))
    create_hexagon_head_bolt((location[0] + 0.055, location[1] + 0.04 * align_y_dir, 0.008), (0, 0, 0))

create_footplate((-half_w, -half_d), align_y_dir=-1.0)
create_footplate(( half_w, -half_d), align_y_dir=-1.0)
create_footplate((-half_w,  half_d), align_y_dir=1.0)
create_footplate(( half_w,  half_d), align_y_dir=1.0)


# ==========================================
# 3. SIDE FRAME CROSS BRACING (TRUSS LATTICE)
# ==========================================
def create_side_bracing(x_pos):
    """Creates horizontal and diagonal C-channel bracing truss between front/rear uprights."""
    y_front = -half_d + POST_D/2.0
    y_rear = half_d - POST_D/2.0
    
    num_bays = 7
    z_min, z_max = 0.15, RACK_HEIGHT - 0.1
    z_step = (z_max - z_min) / num_bays
    
    brace_mesh = bpy.data.meshes.new(f"Bracing_Side_{x_pos}_Mesh")
    bm = bmesh.new()
    
    # C-channel cross section for struts (35mm wide x 20mm deep x 2.5mm thick)
    sw, sd, st = 0.035, 0.02, 0.0025
    
    def add_strut(p1, p2):
        v_dir = Vector(p2) - Vector(p1)
        length = v_dir.length
        if length < 0.001:
            return
        
        # Calculate rotation matrix aligning Z to strut direction
        rot = Vector((0, 0, 1)).rotation_difference(v_dir).to_matrix().to_4x4()
        mid = (Vector(p1) + Vector(p2)) / 2.0
        mat = Matrix.Translation(mid) * rot * Matrix.Scale(sw, 3, (1,0,0)) * Matrix.Scale(sd, 3, (0,1,0)) * Matrix.Scale(length, 3, (0,0,1))
        
        bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
        
        # Bolt fasteners at endpoints
        create_hexagon_head_bolt(p1, (0, math.pi/2, 0))
        create_hexagon_head_bolt(p2, (0, math.pi/2, 0))

    # Horizontal bottom & top struts
    add_strut((x_pos, y_front, z_min), (x_pos, y_rear, z_min))
    add_strut((x_pos, y_front, z_max), (x_pos, y_rear, z_max))
    
    # Diagonal zig-zag bracing
    for i in range(num_bays):
        z1 = z_min + i * z_step
        z2 = z1 + z_step
        if i % 2 == 0:
            add_strut((x_pos, y_front, z1), (x_pos, y_rear, z2))
        else:
            add_strut((x_pos, y_rear, z1), (x_pos, y_front, z2))
            
    bm.to_mesh(brace_mesh)
    bm.free()
    
    obj = bpy.data.objects.new(f"Bracing_Side_{x_pos}", brace_mesh)
    obj.data.materials.append(mat_galvanized)
    bpy.context.collection.objects.link(obj)

create_side_bracing(-half_w)
create_side_bracing(half_w)


# ==========================================
# 4. HORIZONTAL STEP BEAMS & END CONNECTORS
# ==========================================
def create_beam_assembly(z_height):
    """Creates front and rear heavy load step-beams with hooked end brackets."""
    beam_span = RACK_WIDTH - 2 * POST_W
    beam_h, beam_d = 0.11, 0.05 # 110mm height, 50mm depth step beam
    step_h, step_d = 0.02, 0.025 # Recess step for shelf wire mesh
    
    for y_pos, facing in [(-half_d, 1.0), (half_d, -1.0)]:
        mesh = bpy.data.meshes.new("Step_Beam_Mesh")
        bm = bmesh.new()
        
        # Step Beam Profile 2D in Y-Z plane
        # Outer face, top edge, step down for shelf deck, inner face, bottom edge
        profile = [
            (-beam_d/2, -beam_h/2),
            (-beam_d/2,  beam_h/2),
            ( beam_d/2 - step_d, beam_h/2),
            ( beam_d/2 - step_d, beam_h/2 - step_h),
            ( beam_d/2,  beam_h/2 - step_h),
            ( beam_d/2, -beam_h/2),
        ]
        
        # Create vertices along beam span (X axis)
        v_start = [bm.verts.new(( -beam_span/2, y * facing, z)) for y, z in profile]
        v_end   = [bm.verts.new((  beam_span/2, y * facing, z)) for y, z in profile]
        
        # Connect quad faces along length
        num_pts = len(profile)
        for i in range(num_pts):
            i_next = (i + 1) % num_pts
            bm.faces.new([v_start[i], v_end[i], v_end[i_next], v_start[i_next]])
            
        # End caps
        bm.faces.new(v_start)
        bm.faces.new(list(reversed(v_end)))
        
        bm.to_mesh(mesh)
        bm.free()
        
        beam_obj = bpy.data.objects.new("Step_Beam", mesh)
        beam_obj.location = (0, y_pos, z_height)
        beam_obj.data.materials.append(mat_beam_orange)
        bpy.context.collection.objects.link(beam_obj)
        
        # End Bracket Connectors (Left & Right)
        for side in [-1, 1]:
            conn_mesh = bpy.data.meshes.new("Beam_Connector_Mesh")
            bm_c = bmesh.new()
            
            # Heavy gauge end plate wrapping around post side
            ch, cw, cd = 0.18, 0.065, 0.08
            bmesh.ops.create_cube(bm_c, size=1.0, 
                                  matrix=Matrix.Scale(cw, 3, (1,0,0)) * Matrix.Scale(cd, 3, (0,1,0)) * Matrix.Scale(ch, 3, (0,0,1)))
            
            # Hook pins engaging keyholes
            for pin_z in [-0.05, 0.0, 0.05]:
                bmesh.ops.create_cone(bm_c, cap_ends=True, radius1=0.007, radius2=0.005, depth=0.02,
                                      matrix=Matrix.Translation((0, -cd/2 * facing, pin_z)) * Matrix.Rotation(math.pi/2, 4, 'X'))
                
            bm_c.to_mesh(conn_mesh)
            bm_c.free()
            
            conn_obj = bpy.data.objects.new("Beam_Connector", conn_mesh)
            conn_obj.location = (side * (RACK_WIDTH/2 - POST_W/2), y_pos, z_height)
            conn_obj.data.materials.append(mat_dark_steel)
            bpy.context.collection.objects.link(conn_obj)
            
            # Safety locking pin (bright yellow/zinc clip)
            create_hexagon_head_bolt(
                (side * (RACK_WIDTH/2 - POST_W/2), y_pos + facing * 0.04, z_height + 0.06),
                (math.pi/2, 0, 0)
            )

for z in SHELF_LEVELS:
    create_beam_assembly(z)


# ==========================================
# 5. WIRE MESH DECKING (SHELVES)
# ==========================================
def create_wire_decking(z_height):
    """Generates industrial flare-channel wire mesh decking panels resting on step-beams."""
    deck_w = RACK_WIDTH - 2 * POST_W - 0.02
    deck_d = RACK_DEPTH - 0.08
    deck_z = z_height + 0.035  # Rest on step of beam
    
    mesh = bpy.data.meshes.new("Wire_Decking_Mesh")
    bm = bmesh.new()
    
    # --- A. Under-Deck Support Channels (U-shaped hat channels spanning depth) ---
    num_supports = 4
    x_positions = [-deck_w*0.38, -deck_w*0.13, deck_w*0.13, deck_w*0.38]
    
    chan_w, chan_h, chan_len = 0.045, 0.025, deck_d
    for xp in x_positions:
        # Flared support channel
        matrix_chan = Matrix.Translation((xp, 0, -chan_h/2)) * Matrix.Scale(chan_w, 3, (1,0,0)) * Matrix.Scale(chan_len, 3, (0,1,0)) * Matrix.Scale(chan_h, 3, (0,0,1))
        bmesh.ops.create_cube(bm, size=1.0, matrix=matrix_chan)
        
    # --- B. Transverse Wire Grid (parallel to Y, with waterfall edges bending down) ---
    wire_r = 0.0025  # 5mm diameter wire gauge
    num_transverse = int(deck_w / 0.06) # 60mm grid spacing
    
    for i in range(num_transverse + 1):
        xw = -deck_w/2 + i * (deck_w / num_transverse)
        
        # Main straight horizontal wire section
        matrix_w = Matrix.Translation((xw, 0, wire_r)) * Matrix.Scale(wire_r*2, 3, (1,0,0)) * Matrix.Scale(deck_d, 3, (0,1,0)) * Matrix.Scale(wire_r*2, 3, (0,0,1))
        bmesh.ops.create_cube(bm, size=1.0, matrix=matrix_w)
        
        # Front Waterfall Edge (curved 90 deg down over front beam)
        matrix_wf1 = Matrix.Translation((xw, -deck_d/2, -0.015)) * Matrix.Scale(wire_r*2, 3, (1,0,0)) * Matrix.Scale(wire_r*2, 3, (0,1,0)) * Matrix.Scale(0.03, 3, (0,0,1))
        bmesh.ops.create_cube(bm, size=1.0, matrix=matrix_wf1)
        
        # Rear Waterfall Edge
        matrix_wf2 = Matrix.Translation((xw, deck_d/2, -0.015)) * Matrix.Scale(wire_r*2, 3, (1,0,0)) * Matrix.Scale(wire_r*2, 3, (0,1,0)) * Matrix.Scale(0.03, 3, (0,0,1))
        bmesh.ops.create_cube(bm, size=1.0, matrix=matrix_wf2)

    # --- C. Longitudinal Wires (parallel to X, resting on transverse wires) ---
    num_long = int(deck_d / 0.10) # 100mm grid spacing
    for j in range(num_long + 1):
        yw = -deck_d/2 + j * (deck_d / num_long)
        matrix_lw = Matrix.Translation((0, yw, wire_r * 3)) * Matrix.Scale(deck_w, 3, (1,0,0)) * Matrix.Scale(wire_r*2, 3, (0,1,0)) * Matrix.Scale(wire_r*2, 3, (0,0,1))
        bmesh.ops.create_cube(bm, size=1.0, matrix=matrix_lw)
        
    bm.to_mesh(mesh)
    bm.free()
    
    deck_obj = bpy.data.objects.new("Wire_Decking", mesh)
    deck_obj.location = (0, 0, deck_z)
    deck_obj.data.materials.append(mat_galvanized)
    bpy.context.collection.objects.link(deck_obj)

for z in SHELF_LEVELS:
    create_wire_decking(z)


# ==========================================
# 6. ASSEMBLY ORGANIZER
# ==========================================
# Parent all elements under a master empty object for easy manipulation
rack_parent = bpy.data.objects.new("Industrial_Storage_Rack", None)
bpy.context.collection.objects.link(rack_parent)

for obj in bpy.context.collection.objects:
    if obj != rack_parent:
        obj.parent = rack_parent

# Center rack on origin ground
rack_parent.location = (0, 0, 0)
