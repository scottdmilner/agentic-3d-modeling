import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Quaternion

# ==============================================================================
# CLEAR EXISTING SCENE
# ==============================================================================
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for curve in list(bpy.data.curves):
    bpy.data.curves.remove(curve)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

# ==============================================================================
# MATERIALS DEFINITION
# ==============================================================================
# 1. Dark Navy-Blue Glossy Outer Surface
mat_outer = bpy.data.materials.new(name="NavyBlue_Glossy_Outer")
mat_outer.use_nodes = True
nodes_out = mat_outer.node_tree.nodes
bsdf_out = nodes_out.get("Principled BSDF")
if bsdf_out:
    bsdf_out.inputs["Base Color"].default_value = (0.008, 0.022, 0.085, 1.0)
    bsdf_out.inputs["Roughness"].default_value = 0.10
    bsdf_out.inputs["Metallic"].default_value = 0.20
    if "Coat Weight" in bsdf_out.inputs:
        bsdf_out.inputs["Coat Weight"].default_value = 0.90
        bsdf_out.inputs["Coat Roughness"].default_value = 0.03
    elif "Clearcoat" in bsdf_out.inputs:
        bsdf_out.inputs["Clearcoat"].default_value = 0.90
        bsdf_out.inputs["Clearcoat Roughness"].default_value = 0.03

# 2. Vivid Blue-Tinted Reflective Interior Surface
mat_inner = bpy.data.materials.new(name="VividBlue_Reflective_Inner")
mat_inner.use_nodes = True
nodes_in = mat_inner.node_tree.nodes
bsdf_in = nodes_in.get("Principled BSDF")
if bsdf_in:
    bsdf_in.inputs["Base Color"].default_value = (0.0, 0.45, 1.0, 1.0)
    bsdf_in.inputs["Roughness"].default_value = 0.05
    bsdf_in.inputs["Metallic"].default_value = 0.88
    if "Emission Color" in bsdf_in.inputs:
        bsdf_in.inputs["Emission Color"].default_value = (0.0, 0.22, 0.85, 1.0)
        bsdf_in.inputs["Emission Strength"].default_value = 0.45

# 3. Metallic Chrome Cable / Hardware
mat_chrome = bpy.data.materials.new(name="Chrome_Hardware")
mat_chrome.use_nodes = True
bsdf_ch = mat_chrome.node_tree.nodes.get("Principled BSDF")
if bsdf_ch:
    bsdf_ch.inputs["Base Color"].default_value = (0.75, 0.80, 0.85, 1.0)
    bsdf_ch.inputs["Metallic"].default_value = 0.95
    bsdf_ch.inputs["Roughness"].default_value = 0.12

# ==============================================================================
# HELPER FUNCTIONS FOR BALLOON DETAILS
# ==============================================================================
def create_weld_flange(letter_obj, mat):
    """Adds a thin welded seam flange ring along the mid-plane of the balloon letter."""
    bbox = letter_obj.bound_box
    min_x = min(b[0] for b in bbox)
    max_x = max(b[0] for b in bbox)
    min_y = min(b[1] for b in bbox)
    max_y = max(b[1] for b in bbox)
    
    cx = (min_x + max_x) / 2.0
    cy = (min_y + max_y) / 2.0
    rx = (max_x - min_x) / 2.0 + 0.03
    ry = (max_y - min_y) / 2.0 + 0.03

    # Construct rim loop geometry
    mesh = bpy.data.meshes.new(name="FlangeMesh")
    obj = bpy.data.objects.new("FlangeSeam", mesh)
    letter_obj.users_collection[0].objects.link(obj)
    obj.parent = letter_obj
    
    bm = bmesh.new()
    segments = 32
    outer_verts = []
    inner_verts = []
    
    for i in range(segments):
        angle = (2.0 * math.pi * i) / segments
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        
        # Outer ellipse edge
        ox = cx + rx * cos_a
        oy = cy + ry * sin_a
        # Inner ellipse edge
        ix = cx + (rx - 0.025) * cos_a
        iy = cy + (ry - 0.025) * sin_a
        
        v_out = bm.verts.new((ox, oy, 0.0))
        v_in = bm.verts.new((ix, iy, 0.0))
        outer_verts.append(v_out)
        inner_verts.append(v_in)
        
    bm.verts.ensure_lookup_table()
    
    for i in range(segments):
        ni = (i + 1) % segments
        bm.faces.new((outer_verts[i], outer_verts[ni], inner_verts[ni], inner_verts[i]))
        
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.008)
    bm.to_mesh(mesh)
    bm.free()
    
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.use_smooth = True

def create_inflation_valve(letter_obj, mat_balloon, mat_hardware):
    """Creates an inflation valve stem and tie tab at the bottom of a balloon letter."""
    bbox = letter_obj.bound_box
    cx = (min(b[0] for b in bbox) + max(b[0] for b in bbox)) / 2.0
    min_y = min(b[1] for b in bbox)
    
    # Valve Tab mesh
    mesh = bpy.data.meshes.new(name="ValveMesh")
    obj = bpy.data.objects.new("ValveStem", mesh)
    letter_obj.users_collection[0].objects.link(obj)
    obj.parent = letter_obj
    
    bm = bmesh.new()
    # Create small trapezoidal foil tab
    w_top, w_bot, h, th = 0.045, 0.03, 0.07, 0.01
    
    v0 = bm.verts.new((cx - w_top, min_y + 0.01, -th/2))
    v1 = bm.verts.new((cx + w_top, min_y + 0.01, -th/2))
    v2 = bm.verts.new((cx + w_bot, min_y - h, -th/2))
    v3 = bm.verts.new((cx - w_bot, min_y - h, -th/2))
    
    v4 = bm.verts.new((cx - w_top, min_y + 0.01, th/2))
    v5 = bm.verts.new((cx + w_top, min_y + 0.01, th/2))
    v6 = bm.verts.new((cx + w_bot, min_y - h, th/2))
    v7 = bm.verts.new((cx - w_bot, min_y - h, th/2))
    
    # Front/back faces
    bm.faces.new((v0, v1, v2, v3))
    bm.faces.new((v7, v6, v5, v4))
    # Side faces
    bm.faces.new((v0, v3, v7, v4))
    bm.faces.new((v1, v5, v6, v2))
    bm.faces.new((v3, v2, v6, v7))
    
    # Heat seam crimp rings
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2)
    bm.to_mesh(mesh)
    bm.free()
    
    obj.data.materials.append(mat_balloon)
    for p in obj.data.polygons:
        p.use_smooth = True
        
    # Tied knot tube
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.018, minor_radius=0.007,
        location=(cx, min_y - h, 0),
        rotation=(math.radians(90), 0, 0)
    )
    knot = bpy.context.active_object
    knot.name = "ValveKnot"
    knot.parent = letter_obj
    knot.data.materials.append(mat_hardware)

def create_hanging_tabs(letter_obj, mat_hardware):
    """Creates top eyelet loops for threading the horizontal support wire."""
    bbox = letter_obj.bound_box
    min_x = min(b[0] for b in bbox)
    max_x = max(b[0] for b in bbox)
    max_y = max(b[1] for b in bbox)
    
    x_positions = [min_x + 0.12, max_x - 0.12]
    for x_pos in x_positions:
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.028, minor_radius=0.006,
            location=(x_pos, max_y + 0.025, 0),
            rotation=(0, math.radians(90), 0)
        )
        tab = bpy.context.active_object
        tab.name = "HangingEyelet"
        tab.parent = letter_obj
        tab.data.materials.append(mat_hardware)

# ==============================================================================
# TEXT GENERATION & BALLOON CONSTRUCTION
# ==============================================================================
TEXT_STRING = "BALLOONS"

# 1. Font Curve
font_curve = bpy.data.curves.new(name="BalloonFontCurve", type='FONT')
font_curve.body = TEXT_STRING
font_curve.size = 1.5
font_curve.space_character = 1.15
font_curve.align_x = 'CENTER'
font_curve.align_y = 'MIDDLE'

font_obj = bpy.data.objects.new("BalloonFontObj", font_curve)
bpy.context.collection.objects.link(font_obj)

# 2. Convert Text to Mesh
bpy.context.view_layer.objects.active = font_obj
font_obj.select_set(True)
bpy.ops.object.convert(target='MESH')

# 3. Separate into Loose Mesh Parts
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.separate(type='LOOSE')
bpy.ops.object.mode_set(mode='OBJECT')

parts = [o for o in bpy.context.selected_objects if o.type == 'MESH']

# 4. Group loose islands by X-center into individual character objects
parts_info = []
for p in parts:
    bbox_x = sum((p.matrix_world @ Vector(b))[0] for b in p.bound_box) / 8.0
    parts_info.append({'obj': p, 'x': bbox_x})

parts_info.sort(key=lambda item: item['x'])

clusters = []
for item in parts_info:
    px = item['x']
    added = False
    for cl in clusters:
        cl_x = sum(i['x'] for i in cl) / len(cl)
        if abs(px - cl_x) < 0.45:
            cl.append(item)
            added = True
            break
    if not added:
        clusters.append([item])

clusters.sort(key=lambda cl: sum(i['x'] for i in cl) / len(cl))

letter_objs = []
for i, cl in enumerate(clusters):
    cl_objs = [item['obj'] for item in cl]
    bpy.ops.object.select_all(action='DESELECT')
    for o in cl_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = cl_objs[0]
    if len(cl_objs) > 1:
        bpy.ops.object.join()
    char_obj = bpy.context.active_object
    char_obj.name = f"BalloonLetter_{i}_{TEXT_STRING[i] if i < len(TEXT_STRING) else 'X'}"
    letter_objs.append(char_obj)

# ==============================================================================
# INFLATE AND PROCESS EACH LETTER
# ==============================================================================
for char_obj in letter_objs:
    bpy.context.view_layer.objects.active = char_obj
    char_obj.select_set(True)
    
    # Assign Outer and Inner materials
    char_obj.data.materials.append(mat_outer)
    char_obj.data.materials.append(mat_inner)
    
    # Recenter origin to local median
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='MEDIAN')
    
    bm = bmesh.new()
    bm.from_mesh(char_obj.data)
    
    # Center Z
    z_coords = [v.co.z for v in bm.verts]
    z_mid = (min(z_coords) + max(z_coords)) / 2.0 if z_coords else 0.0
    for v in bm.verts:
        v.co.z -= z_mid
        
    # Find 2D centroid of character
    center_xy = Vector((
        sum(v.co.x for v in bm.verts) / len(bm.verts),
        sum(v.co.y for v in bm.verts) / len(bm.verts)
    ))

    # Extrude flat 2D profile into 3D volume
    initial_faces = list(bm.faces)
    extruded = bmesh.ops.extrude_face_region(bm, faces=initial_faces)
    extruded_verts = [v for v in extruded['geom'] if isinstance(v, bmesh.types.BMVert)]
    
    # Move front faces to +Z, back faces to -Z
    half_depth = 0.075 # Slim balloon cross-section depth
    for v in extruded_verts:
        v.co.z += half_depth
    for v in set(bm.verts) - set(extruded_verts):
        v.co.z -= half_depth
        
    bm.normal_update()

    # Identify front, back, and side faces
    front_faces = [f for f in bm.faces if f.normal.z > 0.7]
    back_faces = [f for f in bm.faces if f.normal.z < -0.7]
    
    # Inset front and back caps to create puffed bubbly cushion shapes
    res_front = bmesh.ops.inset_individual(bm, faces=front_faces, thickness=0.04, depth=0.045)
    res_back = bmesh.ops.inset_individual(bm, faces=back_faces, thickness=0.04, depth=-0.045)
    
    # Secondary inset for open letter interiors / recessed vivid blue core
    inner_front = [f for f in res_front['faces'] if f.is_valid]
    inner_back = [f for f in res_back['faces'] if f.is_valid]
    
    res_front_core = bmesh.ops.inset_individual(bm, faces=inner_front, thickness=0.03, depth=-0.025)
    res_back_core = bmesh.ops.inset_individual(bm, faces=inner_back, thickness=0.03, depth=0.025)
    
    # Assign Material Index 1 (Vivid Blue Reflective) to interior/recessed faces
    for f in res_front_core['faces']:
        f.material_index = 1
    for f in res_back_core['faces']:
        f.material_index = 1
        
    # Also assign Material Index 1 to inner hole tunnel walls (faces with normal pointing inward)
    for f in bm.faces:
        if abs(f.normal.z) < 0.5:
            fc = f.calc_center_median()
            rel_pos = Vector((fc.x - center_xy.x, fc.y - center_xy.y, 0))
            norm_xy = Vector((f.normal.x, f.normal.y, 0))
            if rel_pos.length > 0.02 and norm_xy.length > 0.02:
                # If face normal points towards character center, it lines an open interior hole
                if norm_xy.dot(rel_pos) < -0.05:
                    f.material_index = 1
                    
    bm.to_mesh(char_obj.data)
    bm.free()

    # Add realistic balloon construction details
    create_weld_flange(char_obj, mat_outer)
    create_inflation_valve(char_obj, mat_outer, mat_chrome)
    create_hanging_tabs(char_obj, mat_chrome)

    # Bevel Modifier for smooth rounded edges
    bev = char_obj.modifiers.new(name="BalloonBevel", type='BEVEL')
    bev.width = 0.028
    bev.segments = 3
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(32)
    
    # Subdivision Surface Modifier for bubbly inflation
    subd = char_obj.modifiers.new(name="BalloonSubsurf", type='SUBSURF')
    subd.levels = 2
    subd.render_levels = 2
    
    # Enable smooth shading
    for poly in char_obj.data.polygons:
        poly.use_smooth = True

# ==============================================================================
# HORIZONTAL SIGN ASSEMBLY & SUPPORT RIG
# ==============================================================================
# Compute global sign bounds
all_objs = list(letter_objs)
all_min_x = min(o.matrix_world @ Vector(b) for o in all_objs for b in o.bound_box)[0]
all_max_x = max(o.matrix_world @ Vector(b) for o in all_objs for b in o.bound_box)[0]
all_max_y = max(o.matrix_world @ Vector(b) for o in all_objs for b in o.bound_box)[1]

wire_span = (all_max_x - all_min_x) + 1.2
wire_radius = 0.006
wire_y = all_max_y + 0.025
wire_z = 0.0

# 1. Main Tension Support Cable
bpy.ops.mesh.primitive_cylinder_add(
    radius=wire_radius, depth=wire_span,
    location=((all_min_x + all_max_x) / 2.0, wire_y, wire_z),
    rotation=(0, math.radians(90), 0)
)
support_cable = bpy.context.active_object
support_cable.name = "SignSupportCable"
support_cable.data.materials.append(mat_chrome)
for p in support_cable.data.polygons:
    p.use_smooth = True

# 2. Left and Right End Wall Mount Hardware
for end_x in [all_min_x - 0.6, all_max_x + 0.6]:
    # End Tension Socket
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.035, depth=0.15,
        location=(end_x, wire_y, wire_z),
        rotation=(0, math.radians(90), 0)
    )
    socket = bpy.context.active_object
    socket.name = "EndCableSocket"
    socket.data.materials.append(mat_chrome)
    
    # Wall Mounting Flange Plate
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.09, depth=0.02,
        location=(end_x + (0.08 if end_x > 0 else -0.08), wire_y, wire_z),
        rotation=(0, math.radians(90), 0)
    )
    flange = bpy.context.active_object
    flange.name = "MountingFlange"
    flange.data.materials.append(mat_chrome)

# Deselect all and leave geometry clean at origin
bpy.ops.object.select_all(action='DESELECT')
for obj in bpy.data.objects:
    obj.select_set(False)