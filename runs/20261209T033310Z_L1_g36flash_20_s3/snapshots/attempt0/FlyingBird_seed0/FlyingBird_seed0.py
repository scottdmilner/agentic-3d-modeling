import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

# ==========================================
# 1. SCENE CLEANUP
# ==========================================
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)

# ==========================================
# 2. PROCEDURAL MATERIALS SETUP
# ==========================================

def create_feather_material():
    mat = bpy.data.materials.new(name="Feather_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    # Output node
    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_out.location = (800, 0)

    # Principled BSDF
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (500, 0)
    node_bsdf.inputs['Roughness'].default_value = 0.6
    node_bsdf.inputs['Specular IOR Level'].default_value = 0.3

    # Attribute node for feather local UV/coords
    node_attr = nodes.new(type='ShaderNodeAttribute')
    node_attr.attribute_name = "FeatherCoord"
    node_attr.location = (-800, 200)

    # Object coordinates for position along wingspan (X axis)
    node_coord = nodes.new(type='ShaderNodeTexCoord')
    node_coord.location = (-800, -200)

    # Separate XYZ for Feather Local Coords
    sep_f = nodes.new(type='ShaderNodeSeparateXYZ')
    sep_f.location = (-600, 200)
    links.new(node_attr.outputs['Vector'], sep_f.inputs['Vector'])

    # Separate XYZ for Object Coords (Span gradient)
    sep_obj = nodes.new(type='ShaderNodeSeparateXYZ')
    sep_obj.location = (-600, -200)
    links.new(node_coord.outputs['Object'], sep_obj.inputs['Vector'])

    # Absolute value of X for symmetric wing distance from body center
    math_abs_x = nodes.new(type='ShaderNodeMath')
    math_abs_x.operation = 'ABSOLUTE'
    math_abs_x.location = (-400, -200)
    links.new(sep_obj.outputs['X'], math_abs_x.inputs[0])

    # Map Range for Wing Span Distance (0 near body, 1 at wingtip ~1.8m)
    map_span = nodes.new(type='ShaderNodeMapRange')
    map_span.location = (-200, -200)
    map_span.inputs['From Min'].default_value = 0.15
    map_span.inputs['From Max'].default_value = 1.75
    map_span.inputs['To Min'].default_value = 0.0
    map_span.inputs['To Max'].default_value = 1.0
    links.new(math_abs_x.outputs['Value'], map_span.inputs['Value'])

    # Noise texture for feather barb details
    noise = nodes.new(type='ShaderNodeTexNoise')
    noise.location = (-600, 0)
    noise.inputs['Scale'].default_value = 35.0
    noise.inputs['Detail'].default_value = 4.0

    # Color Ramp for Feather Length Gradient (Base to Tip)
    ramp_feather = nodes.new(type='ShaderNodeValToRGB')
    ramp_feather.location = (-200, 200)
    ramp_feather.color_ramp.interpolation = 'LINEAR'
    # Base: Off-white/cream, Mid: Reddish Brown, Tip: Dark Brown/Black
    ramp_feather.color_ramp.elements[0].position = 0.0
    ramp_feather.color_ramp.elements[0].color = (0.85, 0.82, 0.78, 1.0)
    
    ramp_feather.color_ramp.elements.new(0.35)
    ramp_feather.color_ramp.elements[1].color = (0.32, 0.14, 0.06, 1.0) # Reddish Brown
    
    ramp_feather.color_ramp.elements.new(0.75)
    ramp_feather.color_ramp.elements[2].color = (0.12, 0.06, 0.03, 1.0) # Dark Brown
    
    ramp_feather.color_ramp.elements.new(1.0)
    ramp_feather.color_ramp.elements[3].color = (0.03, 0.02, 0.02, 1.0) # Black tip
    links.new(sep_f.outputs['Y'], ramp_feather.inputs['Factor'])

    # Color Ramp for Wing Underside vs Upper Coloration Blend
    ramp_span_color = nodes.new(type='ShaderNodeValToRGB')
    ramp_span_color.location = (0, -200)
    ramp_span_color.color_ramp.elements[0].position = 0.0
    ramp_span_color.color_ramp.elements[0].color = (0.9, 0.88, 0.85, 1.0) # Inner Wing White/Gray
    ramp_span_color.color_ramp.elements[1].position = 0.7
    ramp_span_color.color_ramp.elements[1].color = (0.15, 0.08, 0.04, 1.0) # Outer Wing Dark
    links.new(map_span.outputs['Result'], ramp_span_color.inputs['Factor'])

    # Mix Feather Pattern with Wing Span Gradient
    mix_color = nodes.new(type='ShaderNodeMix')
    mix_color.data_type = 'RGBA'
    mix_color.blend_type = 'MULTIPLY'
    mix_color.inputs['Factor'].default_value = 0.65
    mix_color.location = (250, 0)
    links.new(ramp_feather.outputs['Color'], mix_color.inputs['A'])
    links.new(ramp_span_color.outputs['Color'], mix_color.inputs['B'])

    links.new(mix_color.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

    return mat

def create_head_material():
    mat = bpy.data.materials.new(name="Head_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.inputs['Base Color'].default_value = (0.92, 0.93, 0.95, 1.0) # Crisp Eagle White
    node_bsdf.inputs['Roughness'].default_value = 0.8
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    return mat

def create_body_material():
    mat = bpy.data.materials.new(name="Body_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.inputs['Roughness'].default_value = 0.7

    # Gradient from Gray-White Chest (-Z) to Dark Brown Back (+Z)
    node_coord = nodes.new(type='ShaderNodeTexCoord')
    sep = nodes.new(type='ShaderNodeSeparateXYZ')
    links.new(node_coord.outputs['Object'], sep.inputs['Vector'])

    ramp = nodes.new(type='ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = -0.1
    ramp.color_ramp.elements[0].color = (0.75, 0.75, 0.78, 1.0) # Fluffy gray-white chest
    ramp.color_ramp.elements[1].position = 0.1
    ramp.color_ramp.elements[1].color = (0.18, 0.09, 0.04, 1.0) # Dark brown back
    links.new(sep.outputs['Z'], ramp.inputs['Factor'])

    links.new(ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    return mat

def create_beak_material():
    mat = bpy.data.materials.new(name="Beak_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.inputs['Base Color'].default_value = (0.95, 0.65, 0.05, 1.0) # Bright raptor yellow
    node_bsdf.inputs['Roughness'].default_value = 0.25
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    return mat

def create_eye_material():
    mat = bpy.data.materials.new(name="Eye_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.inputs['Base Color'].default_value = (0.05, 0.03, 0.01, 1.0) # Dark glossy pupil
    node_bsdf.inputs['Roughness'].default_value = 0.05
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    return mat


feather_mat = create_feather_material()
head_mat = create_head_material()
body_mat = create_body_material()
beak_mat = create_beak_material()
eye_mat = create_eye_material()

# ==========================================
# 3. PROCEDURAL FEATHER MESH GENERATOR
# ==========================================

def build_feather_mesh(name, length=0.4, width=0.08, curve_z=0.02, notch=False, asymmetry=0.0):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    
    segments_y = 12
    segments_x = 4  
    
    verts_grid = []
    for i in range(segments_y + 1):
        v_row = []
        t_y = i / segments_y  # 0 to 1 along length
        
        # Emarginated tip shape for primary feathers
        if notch and t_y > 0.55:
            w_factor = math.sin(t_y * math.pi) * (1.0 - 0.45 * ((t_y - 0.55) / 0.45))
        else:
            w_factor = math.sin(math.pow(t_y, 0.65) * math.pi)
        
        z_offset = -curve_z * math.sin(t_y * math.pi)
        current_width = width * w_factor
        
        for j in range(-2, 3):
            t_x = j / 2.0  # -1 to +1 across width
            if t_x < 0:
                x_pos = t_x * current_width * (1.0 - asymmetry * 0.35)
            else:
                x_pos = t_x * current_width * (1.0 + asymmetry * 0.35)
            
            # Curved cross-section for realism
            z_arch = z_offset - 0.12 * current_width * (1.0 - abs(t_x)**2)
            
            v = bm.verts.new((x_pos, t_y * length, z_arch))
            v_row.append(v)
        verts_grid.append(v_row)
    
    bm.verts.ensure_lookup_table()
    
    # Create quad faces
    for i in range(segments_y):
        for j in range(4):
            v1 = verts_grid[i][j]
            v2 = verts_grid[i][j+1]
            v3 = verts_grid[i+1][j+1]
            v4 = verts_grid[i+1][j]
            bm.faces.new((v1, v4, v3, v2))
    
    bm.to_mesh(mesh)
    bm.free()
    
    # Store normalized coordinates in vertex attributes for shader calculations
    color_layer = mesh.color_attributes.new(name="FeatherCoord", type='FLOAT_COLOR', domain='POINT')
    for i, v in enumerate(mesh.vertices):
        ny = max(0.0, min(1.0, v.co.y / length))
        nx = max(0.0, min(1.0, (v.co.x / (width + 1e-5)) * 0.5 + 0.5))
        color_layer.data[i].color = (ny, nx, 0.0, 1.0)
        
    mesh.update()
    return mesh

# Generate distinct feather types
mesh_primary_notch = build_feather_mesh("Feather_Primary_Notch", length=0.55, width=0.09, curve_z=0.025, notch=True, asymmetry=0.3)
mesh_primary_std   = build_feather_mesh("Feather_Primary_Std", length=0.48, width=0.085, curve_z=0.02, notch=False, asymmetry=0.2)
mesh_secondary     = build_feather_mesh("Feather_Secondary", length=0.36, width=0.09, curve_z=0.015, notch=False, asymmetry=0.05)
mesh_covert        = build_feather_mesh("Feather_Covert", length=0.18, width=0.065, curve_z=0.01, notch=False, asymmetry=0.0)
mesh_tail          = build_feather_mesh("Feather_Tail", length=0.45, width=0.10, curve_z=0.015, notch=False, asymmetry=0.0)

# ==========================================
# 4. WING STRUCTURE GENERATION
# ==========================================

def build_wing_assembly():
    wing_container = bpy.data.objects.new("Wing_Assembly", None)
    bpy.context.collection.objects.link(wing_container)

    # 1. Primary Feathers (P10 to P1 - Outer wing to carpus)
    # P10 is outermost tip, P1 is near wrist/carpus
    primaries_data = [
        # (mesh, x_pos, y_pos, z_pos, rot_z_deg, rot_x_deg, scale)
        (mesh_primary_notch, 1.75, -0.32, 0.06, -78, 4, 1.05), # P10
        (mesh_primary_notch, 1.62, -0.30, 0.05, -73, 4, 1.08), # P9
        (mesh_primary_notch, 1.48, -0.28, 0.04, -67, 3, 1.06), # P8
        (mesh_primary_notch, 1.34, -0.25, 0.04, -60, 3, 1.02), # P7
        (mesh_primary_notch, 1.20, -0.22, 0.03, -52, 2, 0.98), # P6
        (mesh_primary_std,   1.08, -0.19, 0.03, -44, 2, 0.92), # P5
        (mesh_primary_std,   0.98, -0.16, 0.02, -37, 2, 0.86), # P4
        (mesh_primary_std,   0.89, -0.14, 0.02, -31, 1, 0.82), # P3
        (mesh_primary_std,   0.81, -0.12, 0.01, -25, 1, 0.78), # P2
        (mesh_primary_std,   0.74, -0.10, 0.01, -20, 1, 0.75), # P1
    ]

    for idx, (m, x, y, z, rz, rx, s) in enumerate(primaries_data):
        obj = bpy.data.objects.new(f"Primary_{10-idx}", m)
        obj.data.materials.append(feather_mat)
        obj.location = (x, y, z)
        obj.rotation_euler = (math.radians(rx), math.radians(2), math.radians(rz - 90))
        obj.scale = (s, s, s)
        obj.parent = wing_container
        bpy.context.collection.objects.link(obj)

    # 2. Secondary Feathers (S1 to S14 - Wrist to Body)
    num_secondaries = 14
    for i in range(num_secondaries):
        t = i / (num_secondaries - 1)
        x = 0.70 * (1.0 - t) + 0.16 * t
        y = -0.09 * (1.0 - t) + -0.04 * t
        z = 0.01 * (1.0 - t) + 0.00 * t
        
        rz = -16.0 + t * 4.0
        rx = 1.0 + math.sin(t * math.pi) * 2.0
        s = 0.88 - t * 0.12

        obj = bpy.data.objects.new(f"Secondary_{i+1}", mesh_secondary)
        obj.data.materials.append(feather_mat)
        obj.location = (x, y, z)
        obj.rotation_euler = (math.radians(rx), math.radians(1), math.radians(rz - 90))
        obj.scale = (s, s, s)
        obj.parent = wing_container
        bpy.context.collection.objects.link(obj)

    # 3. Upper Coverts (3 Layered Rows for Smooth Wing Volume)
    # Row 1: Greater Coverts (Over feather bases)
    num_coverts_g = 22
    for i in range(num_coverts_g):
        t = i / (num_coverts_g - 1)
        x = 1.60 * (1.0 - t) + 0.15 * t
        y = -0.18 * (1.0 - t) + 0.01 * t
        z = 0.045 * (1.0 - t) + 0.015 * t
        
        rz = -70.0 * (1.0 - t) + -10.0 * t
        s = 0.95 - abs(t - 0.5) * 0.2

        obj = bpy.data.objects.new(f"Greater_Covert_{i+1}", mesh_covert)
        obj.data.materials.append(feather_mat)
        obj.location = (x, y, z)
        obj.rotation_euler = (math.radians(3), math.radians(0), math.radians(rz - 90))
        obj.scale = (s, s * 1.2, s)
        obj.parent = wing_container
        bpy.context.collection.objects.link(obj)

    # Row 2: Median Coverts (Leading edge layer)
    num_coverts_m = 18
    for i in range(num_coverts_m):
        t = i / (num_coverts_m - 1)
        x = 1.45 * (1.0 - t) + 0.14 * t
        y = -0.08 * (1.0 - t) + 0.05 * t
        z = 0.055 * (1.0 - t) + 0.025 * t
        
        rz = -65.0 * (1.0 - t) + -5.0 * t
        s = 0.75 - abs(t - 0.5) * 0.15

        obj = bpy.data.objects.new(f"Median_Covert_{i+1}", mesh_covert)
        obj.data.materials.append(feather_mat)
        obj.location = (x, y, z)
        obj.rotation_euler = (math.radians(5), math.radians(0), math.radians(rz - 90))
        obj.scale = (s, s * 1.1, s)
        obj.parent = wing_container
        bpy.context.collection.objects.link(obj)

    # 4. Wing Bone Core Base Mesh (Solid leading edge mesh)
    bm_core = bmesh.new()
    spline_pts = [
        Vector((0.15, 0.06, 0.01)),
        Vector((0.65, -0.02, 0.02)),
        Vector((1.15, -0.12, 0.03)),
        Vector((1.70, -0.28, 0.04))
    ]
    
    # Loft smooth leading edge tube
    prev_verts = None
    sections = 12
    for s_idx in range(sections + 1):
        t = s_idx / sections
        # Cubic bezier point along wing leading edge curve
        p = (1-t)**3 * spline_pts[0] + 3*(1-t)**2*t * spline_pts[1] + 3*(1-t)*t**2 * spline_pts[2] + t**3 * spline_pts[3]
        
        rx = 0.08 * (1.0 - t*0.5)
        ry = 0.04 * (1.0 - t*0.6)
        
        curr_verts = []
        for a_idx in range(8):
            ang = a_idx / 8.0 * math.pi * 2.0
            vx = p.x + math.sin(ang) * rx * 0.4
            vy = p.y + math.cos(ang) * rx
            vz = p.z + math.sin(ang) * ry
            curr_verts.append(bm_core.verts.new((vx, vy, vz)))
            
        if prev_verts:
            for a_idx in range(8):
                v1 = prev_verts[a_idx]
                v2 = prev_verts[(a_idx+1)%8]
                v3 = curr_verts[(a_idx+1)%8]
                v4 = curr_verts[a_idx]
                bm_core.faces.new((v1, v2, v3, v4))
        prev_verts = curr_verts

    mesh_core = bpy.data.meshes.new("Wing_Core")
    bm_core.to_mesh(mesh_core)
    bm_core.free()

    # Color attributes for core mesh
    color_layer = mesh_core.color_attributes.new(name="FeatherCoord", type='FLOAT_COLOR', domain='POINT')
    for i, v in enumerate(mesh_core.vertices):
        color_layer.data[i].color = (0.2, 0.5, 0.0, 1.0)
    mesh_core.update()

    obj_core = bpy.data.objects.new("Wing_Core", mesh_core)
    obj_core.data.materials.append(feather_mat)
    obj_core.parent = wing_container
    bpy.context.collection.objects.link(obj_core)

    return wing_container

# Create Right Wing Assembly
right_wing = build_wing_assembly()

# Mirror Right Wing to Create Left Wing
left_wing = build_wing_assembly()
left_wing.name = "Wing_Assembly_Left"
left_wing.scale = (-1, 1, 1)

# ==========================================
# 5. BODY, HEAD, BEAK & TAIL MODELING
# ==========================================

# --- A. BODY (TORSO) ---
bm_body = bmesh.new()
bmesh.ops.create_uvsphere(bm_body, u_segments=24, v_segments=16, radius=0.25)

# Shape body into aerodynamic bird torso
for v in bm_body.verts:
    # Stretch Y along body axis
    v.co.y *= 2.2
    # Taper toward rear
    if v.co.y < 0:
        t = abs(v.co.y) / 0.55
        v.co.x *= max(0.2, 1.0 - t * 0.6)
        v.co.z *= max(0.2, 1.0 - t * 0.6)
    # Slight chest curvature
    else:
        v.co.z *= 0.95
        v.co.x *= 1.05

mesh_body = bpy.data.meshes.new("Body_Mesh")
bm_body.to_mesh(mesh_body)
bm_body.free()

obj_body = bpy.data.objects.new("Bird_Body", mesh_body)
obj_body.data.materials.append(body_mat)
bpy.context.collection.objects.link(obj_body)

# --- B. HEAD & NECK ---
bm_head = bmesh.new()
bmesh.ops.create_uvsphere(bm_head, u_segments=20, v_segments=14, radius=0.11)

for v in bm_head.verts:
    # Sleek raptor head shape (flatten brow, extend snout)
    if v.co.y > 0:
        v.co.y *= 1.35
        v.co.z *= 0.88
    if v.co.z > 0.04:
        v.co.z *= 0.90 # Brow ridge

mesh_head = bpy.data.meshes.new("Head_Mesh")
bm_head.to_mesh(mesh_head)
bm_head.free()

obj_head = bpy.data.objects.new("Bird_Head", mesh_head)
obj_head.location = (0.0, 0.52, 0.04)
obj_head.data.materials.append(head_mat)
bpy.context.collection.objects.link(obj_head)

# --- C. BEAK ---
bm_beak = bmesh.new()
bmesh.ops.create_cone(bm_beak, cap_ends=True, radius1=0.045, radius2=0.002, depth=0.14, segments=12)

# Bend tip downward for raptor hook
for v in bm_beak.verts:
    # Re-orient cone along +Y
    orig_y = v.co.z
    orig_z = -v.co.y
    
    t = (orig_y + 0.07) / 0.14  # 0 at base, 1 at tip
    z_hook = -0.06 * (t ** 2.5)
    
    v.co.x *= (1.0 - t * 0.3) # Lateral taper
    v.co.y = orig_y
    v.co.z = orig_z + z_hook

mesh_beak = bpy.data.meshes.new("Beak_Mesh")
bm_beak.to_mesh(mesh_beak)
bm_beak.free()

obj_beak = bpy.data.objects.new("Bird_Beak", mesh_beak)
obj_beak.location = (0.0, 0.67, 0.02)
obj_beak.data.materials.append(beak_mat)
bpy.context.collection.objects.link(obj_beak)

# --- D. EYES ---
for side in [-1, 1]:
    bm_eye = bmesh.new()
    bmesh.ops.create_uvsphere(bm_eye, u_segments=12, v_segments=10, radius=0.022)
    mesh_eye = bpy.data.meshes.new(f"Eye_Mesh_{side}")
    bm_eye.to_mesh(mesh_eye)
    bm_eye.free()
    
    obj_eye = bpy.data.objects.new(f"Bird_Eye_{'R' if side > 0 else 'L'}", mesh_eye)
    obj_eye.location = (side * 0.075, 0.56, 0.055)
    obj_eye.scale = (0.6, 1.0, 1.0)
    obj_eye.data.materials.append(eye_mat)
    bpy.context.collection.objects.link(obj_eye)

# --- E. TAIL FEATHERS (FANNED RECTRICES) ---
tail_container = bpy.data.objects.new("Tail_Assembly", None)
tail_container.location = (0.0, -0.48, -0.02)
bpy.context.collection.objects.link(tail_container)

num_tail_feathers = 12
for i in range(num_tail_feathers):
    t = i / (num_tail_feathers - 1)  # 0 to 1
    fan_angle = (t - 0.5) * 42.0     # 42 degree fan spread
    
    obj_tail = bpy.data.objects.new(f"Tail_Feather_{i+1}", mesh_tail)
    obj_tail.data.materials.append(feather_mat)
    
    # Layer center feathers slightly on top
    z_layer = -abs(t - 0.5) * 0.015
    obj_tail.location = (0.0, 0.0, z_layer)
    obj_tail.rotation_euler = (math.radians(-4), math.radians(0), math.radians(180 + fan_angle))
    obj_tail.scale = (1.0, 1.1, 1.0)
    obj_tail.parent = tail_container
    bpy.context.collection.objects.link(obj_tail)

# ==========================================
# 6. FINAL ASSEMBLY & SUBDIVISION MODIFIERS
# ==========================================

# Add Subdivision Surface Modifiers to body and head for smooth organic look
for obj in [obj_body, obj_head, obj_beak]:
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    
    # Shade smooth
    for polygon in obj.data.polygons:
        polygon.use_smooth = True

# Parent main assemblies to a single root bird object for clean structure
root_bird = bpy.data.objects.new("Soaring_Raptor", None)
bpy.context.collection.objects.link(root_bird)

for child in [right_wing, left_wing, obj_body, obj_head, obj_beak, tail_container]:
    child.parent = root_bird

# Deselect all, select root object
bpy.ops.object.select_all(action='DESELECT')
root_bird.select_set(True)
bpy.context.view_layer.objects.active = root_bird
