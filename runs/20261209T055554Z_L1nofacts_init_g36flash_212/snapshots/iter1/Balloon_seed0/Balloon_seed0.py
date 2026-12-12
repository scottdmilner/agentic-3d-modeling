import bpy
import bmesh
import math
from mathutils import Vector, Matrix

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
def set_bsdf_val(bsdf, input_name, val):
    if not bsdf:
        return
    if input_name in bsdf.inputs:
        bsdf.inputs[input_name].default_value = val
    elif input_name == "Clearcoat" and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = val
    elif input_name == "Coat Weight" and "Clearcoat" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = val
    elif input_name == "Emission" and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = val

# 1. Dark Navy-Blue Glossy Outer Surface
mat_outer = bpy.data.materials.new(name="NavyBlue_Glossy_Outer")
mat_outer.use_nodes = True
bsdf_out = mat_outer.node_tree.nodes.get("Principled BSDF")
if bsdf_out:
    set_bsdf_val(bsdf_out, "Base Color", (0.005, 0.015, 0.07, 1.0))
    set_bsdf_val(bsdf_out, "Roughness", 0.08)
    set_bsdf_val(bsdf_out, "Metallic", 0.25)
    set_bsdf_val(bsdf_out, "Coat Weight", 1.0)
    set_bsdf_val(bsdf_out, "Clearcoat", 1.0)

# 2. Vivid Blue-Tinted Reflective Interior Surface
mat_inner = bpy.data.materials.new(name="VividBlue_Reflective_Inner")
mat_inner.use_nodes = True
bsdf_in = mat_inner.node_tree.nodes.get("Principled BSDF")
if bsdf_in:
    set_bsdf_val(bsdf_in, "Base Color", (0.0, 0.45, 1.0, 1.0))
    set_bsdf_val(bsdf_in, "Roughness", 0.05)
    set_bsdf_val(bsdf_in, "Metallic", 0.88)
    set_bsdf_val(bsdf_in, "Emission Color", (0.0, 0.25, 0.9, 1.0))

# 3. Metallic Chrome Cable / Hardware
mat_chrome = bpy.data.materials.new(name="Chrome_Hardware")
mat_chrome.use_nodes = True
bsdf_ch = mat_chrome.node_tree.nodes.get("Principled BSDF")
if bsdf_ch:
    set_bsdf_val(bsdf_ch, "Base Color", (0.80, 0.83, 0.88, 1.0))
    set_bsdf_val(bsdf_ch, "Metallic", 0.95)
    set_bsdf_val(bsdf_ch, "Roughness", 0.10)

# ==============================================================================
# HELPER FUNCTIONS FOR BALLOON CONSTRUCTION DETAILS
# ==============================================================================
def get_world_bounds(obj):
    bbox_world = [obj.matrix_world @ Vector(b) for b in obj.bound_box]
    min_x = min(b.x for b in bbox_world)
    max_x = max(b.x for b in bbox_world)
    min_y = min(b.y for b in bbox_world)
    max_y = max(b.y for b in bbox_world)
    min_z = min(b.z for b in bbox_world)
    max_z = max(b.z for b in bbox_world)
    return min_x, max_x, min_y, max_y, min_z, max_z

def create_weld_flange(letter_obj, mat):
    """Adds a thin welded seam flange ring along the mid-plane of the balloon letter."""
    min_x, max_x, min_y, max_y, min_z, max_z = get_world_bounds(letter_obj)
    cx = (min_x + max_x) / 2.0
    cy = (min_y + max_y) / 2.0
    cz = (min_z + max_z) / 2.0
    rx = (max_x - min_x) / 2.0 + 0.015
    rz = (max_z - min_z) / 2.0 + 0.015

    mesh = bpy.data.meshes.new(name="FlangeMesh")
    obj = bpy.data.objects.new("FlangeSeam", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    segments = 32
    outer_verts = []
    inner_verts = []
    
    for i in range(segments):
        angle = (2.0 * math.pi * i) / segments
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        
        ox = cx + rx * cos_a
        oz = cz + rz * sin_a
        ix = cx + (rx - 0.015) * cos_a
        iz = cz + (rz - 0.015) * sin_a
        
        v_out = bm.verts.new((ox, cy, oz))
        v_in = bm.verts.new((ix, cy, iz))
        outer_verts.append(v_out)
        inner_verts.append(v_in)
        
    bm.verts.ensure_lookup_table()
    
    for i in range(segments):
        ni = (i + 1) % segments
        bm.faces.new((outer_verts[i], outer_verts[ni], inner_verts[ni], inner_verts[i]))
        
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.005)
    bm.to_mesh(mesh)
    bm.free()
    
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.use_smooth = True

def create_inflation_valve(letter_obj, mat_balloon, mat_hardware):
    """Creates an inflation valve stem and tie tab at the bottom of a balloon letter."""
    min_x, max_x, min_y, max_y, min_z, max_z = get_world_bounds(letter_obj)
    cx = (min_x + max_x) / 2.0
    cy = (min_y + max_y) / 2.0
    
    mesh = bpy.data.meshes.new(name="ValveMesh")
    obj = bpy.data.objects.new("ValveStem", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    w_top, w_bot, h, th = 0.035, 0.022, 0.065, 0.008
    
    v0 = bm.verts.new((cx - w_top, cy - th/2, min_z + 0.01))
    v1 = bm.verts.new((cx + w_top, cy - th/2, min_z + 0.01))
    v2 = bm.verts.new((cx + w_bot, cy - th/2, min_z - h))
    v3 = bm.verts.new((cx - w_bot, cy - th/2, min_z - h))
    
    v4 = bm.verts.new((cx - w_top, cy + th/2, min_z + 0.01))
    v5 = bm.verts.new((cx + w_top, cy + th/2, min_z + 0.01))
    v6 = bm.verts.new((cx + w_bot, cy + th/2, min_z - h))
    v7 = bm.verts.new((cx - w_bot, cy + th/2, min_z - h))
    
    bm.faces.new((v0, v1, v2, v3))
    bm.faces.new((v7, v6, v5, v4))
    bm.faces.new((v0, v3, v7, v4))
    bm.faces.new((v1, v5, v6, v2))
    bm.faces.new((v3, v2, v6, v7))
    
    bm.to_mesh(mesh)
    bm.free()
    
    obj.data.materials.append(mat_balloon)
    for p in obj.data.polygons:
        p.use_smooth = True
        
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.016, minor_radius=0.006,
        location=(cx, cy, min_z - h),
        rotation=(0, 0, 0)
    )
    knot = bpy.context.active_object
    knot.name = "ValveKnot"
    knot.data.materials.append(mat_hardware)

def create_hanging_tabs(letter_obj, mat_hardware):
    """Creates top eyelet loops for threading the horizontal support cable."""
    min_x, max_x, min_y, max_y, min_z, max_z = get_world_bounds(letter_obj)
    cy = (min_y + max_y) / 2.0
    width = max_x - min_x
    if width > 0.2:
        x_positions = [min_x + 0.08, max_x - 0.08]
    else:
        x_positions = [(min_x + max_x) / 2.0]
        
    for x_pos in x_positions:
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.022, minor_radius=0.005,
            location=(x_pos, cy, max_z + 0.02),
            rotation=(math.radians(90), 0, 0)
        )
        tab = bpy.context.active_object
        tab.name = "HangingEyelet"
        tab.data.materials.append(mat_hardware)

# ==============================================================================
# TEXT GENERATION & BALLOON CONSTRUCTION
# ==============================================================================
TEXT_STRING = "BALLOONS"

# 1. Font Curve Setup
font_curve = bpy.data.curves.new(name="BalloonFontCurve", type='FONT')
font_curve.body = TEXT_STRING
font_curve.size = 1.3
font_curve.space_character = 1.15
font_curve.align_x = 'CENTER'
font_curve.align_y = 'CENTER'
font_curve.extrude = 0.035
font_curve.bevel_depth = 0.045
font_curve.bevel_resolution = 4

font_obj = bpy.data.objects.new("BalloonFontObj", font_curve)
bpy.context.collection.objects.link(font_obj)
font_obj.rotation_euler = (math.radians(90), 0, 0)

# 2. Convert Text Curve to Mesh
bpy.context.view_layer.objects.active = font_obj
font_obj.select_set(True)
bpy.ops.object.convert(target='MESH')
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

# 3. Separate into Loose Mesh Parts
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.separate(type='LOOSE')
bpy.ops.object.mode_set(mode='OBJECT')

parts = [o for o in bpy.data.objects if o.type == 'MESH' and "BalloonFontObj" in o.name]

# 4. Group loose parts into individual character objects based on X-centroid
parts_info = []
for p in parts:
    verts_x = [(p.matrix_world @ v.co).x for v in p.data.vertices]
    cx = sum(verts_x) / len(verts_x) if verts_x else 0.0
    parts_info.append({'obj': p, 'x': cx})

parts_info.sort(key=lambda item: item['x'])

clusters = []
for item in parts_info:
    px = item['x']
    added = False
    for cl in clusters:
        cl_x = sum(i['x'] for i in cl) / len(cl)
        if abs(px - cl_x) < 0.35:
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
    
    # Assign Outer (slot 0) and Inner (slot 1) materials
    char_obj.data.materials.append(mat_outer)
    char_obj.data.materials.append(mat_inner)
    
    # Recenter origin to local median
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='MEDIAN')
    
    bm = bmesh.new()
    bm.from_mesh(char_obj.data)
    bm.faces.ensure_lookup_table()
    bm.verts.ensure_lookup_table()
    
    # Identify front caps (+Y) and back caps (-Y)
    front_faces = [f for f in bm.faces if f.normal.y > 0.6]
    back_faces = [f for f in bm.faces if f.normal.y < -0.6]
    
    # Inset cap faces to create sunken vivid blue reflective core
    if front_faces:
        try:
            res_f = bmesh.ops.inset_faces(bm, faces=front_faces, thickness=0.035, depth=-0.02, use_even_offset=True)
            for f in res_f['faces']:
                f.material_index = 1
        except Exception:
            pass

    if back_faces:
        try:
            res_b = bmesh.ops.inset_faces(bm, faces=back_faces, thickness=0.035, depth=0.02, use_even_offset=True)
            for f in res_b['faces']:
                f.material_index = 1
        except Exception:
            pass

    # Assign vivid blue inner material to open letter holes / inner tunnel walls
    center_x = sum(v.co.x for v in bm.verts) / len(bm.verts)
    center_z = sum(v.co.z for v in bm.verts) / len(bm.verts)

    for f in bm.faces:
        if abs(f.normal.y) < 0.5:
            fc = f.calc_center_median()
            rel_x = fc.x - center_x
            rel_z = fc.z - center_z
            rel_len = math.hypot(rel_x, rel_z)
            norm_len = math.hypot(f.normal.x, f.normal.z)
            if rel_len > 0.05 and norm_len > 0.05:
                # If face normal points inward towards local letter centroid, line inner hole
                dot = rel_x * f.normal.x + rel_z * f.normal.z
                if dot < -0.1:
                    f.material_index = 1

    bm.to_mesh(char_obj.data)
    bm.free()

    # Add welded seam flange ring, valve stem, and hanging eyelets
    create_weld_flange(char_obj, mat_outer)
    create_inflation_valve(char_obj, mat_outer, mat_chrome)
    create_hanging_tabs(char_obj, mat_chrome)

    # Subdivision modifier for smooth puffy balloon geometry
    subd = char_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subd.levels = 1
    subd.render_levels = 1

    # Enable smooth shading
    for poly in char_obj.data.polygons:
        poly.use_smooth = True

# ==============================================================================
# HORIZONTAL SIGN ASSEMBLY & SUPPORT RIG
# ==============================================================================
all_min_x = min(get_world_bounds(o)[0] for o in letter_objs)
all_max_x = max(get_world_bounds(o)[1] for o in letter_objs)
all_max_z = max(get_world_bounds(o)[5] for o in letter_objs)

wire_span = (all_max_x - all_min_x) + 1.2
wire_radius = 0.006
wire_y = 0.0
wire_z = all_max_z + 0.02

# 1. Main Tension Support Cable (Horizontal along X)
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
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.03, depth=0.12,
        location=(end_x, wire_y, wire_z),
        rotation=(0, math.radians(90), 0)
    )
    socket = bpy.context.active_object
    socket.name = "EndCableSocket"
    socket.data.materials.append(mat_chrome)
    for p in socket.data.polygons:
        p.use_smooth = True

    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.075, depth=0.018,
        location=(end_x + (0.06 if end_x > 0 else -0.06), wire_y, wire_z),
        rotation=(0, math.radians(90), 0)
    )
    flange = bpy.context.active_object
    flange.name = "MountingFlange"
    flange.data.materials.append(mat_chrome)
    for p in flange.data.polygons:
        p.use_smooth = True

# Deselect all objects for clean final scene state
bpy.ops.object.select_all(action='DESELECT')
for obj in bpy.data.objects:
    obj.select_set(False)
