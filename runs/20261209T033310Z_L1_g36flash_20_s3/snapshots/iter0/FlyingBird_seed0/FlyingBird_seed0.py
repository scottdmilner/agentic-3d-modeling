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
# 2. SHADER NODES & PROCEDURAL MATERIALS
# ==========================================

def create_feather_material():
    mat = bpy.data.materials.new(name="Feather_Material")
    mat.use_nodes = True
    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_out.location = (800, 0)

    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (500, 0)
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.65

    # Object-space X position for wing gradient (white near body -> dark brown at tips)
    tex_coord = nodes.new(type='ShaderNodeTexCoord')
    tex_coord.location = (-600, 0)

    sep_xyz = nodes.new(type='ShaderNodeSeparateXYZ')
    sep_xyz.location = (-400, 0)
    links.new(tex_coord.outputs[3], sep_xyz.inputs[0]) # Object -> Vector

    abs_math = nodes.new(type='ShaderNodeMath')
    abs_math.operation = 'ABSOLUTE'
    abs_math.location = (-220, 0)
    links.new(sep_xyz.outputs[0], abs_math.inputs[0]) # X -> Math

    map_range = nodes.new(type='ShaderNodeMapRange')
    map_range.location = (-40, 0)
    map_range.inputs[1].default_value = 0.25  # From Min
    map_range.inputs[2].default_value = 1.65  # From Max
    links.new(abs_math.outputs[0], map_range.inputs[0])

    ramp = nodes.new(type='ShaderNodeValToRGB')
    ramp.location = (180, 0)
    
    # White near body -> Reddish brown -> Dark brown -> Black wingtips
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.88, 0.85, 0.80, 1.0)
    
    e1 = ramp.color_ramp.elements.new(0.40)
    e1.color = (0.34, 0.13, 0.05, 1.0)  # Reddish brown
    
    e2 = ramp.color_ramp.elements.new(0.78)
    e2.color = (0.12, 0.06, 0.03, 1.0)  # Dark brown
    
    ramp.color_ramp.elements[-1].position = 1.0
    ramp.color_ramp.elements[-1].color = (0.03, 0.02, 0.02, 1.0)  # Black tip

    links.new(map_range.outputs[0], ramp.inputs[0])
    links.new(ramp.outputs[0], node_bsdf.inputs[0]) # Color -> Base Color
    links.new(node_bsdf.outputs[0], node_out.inputs[0]) # BSDF -> Surface

    return mat

def create_head_material():
    mat = bpy.data.materials.new(name="Head_Material")
    mat.use_nodes = True
    tree = mat.node_tree
    nodes = tree.nodes
    nodes.clear()

    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    if 'Base Color' in node_bsdf.inputs:
        node_bsdf.inputs['Base Color'].default_value = (0.94, 0.94, 0.96, 1.0) # Crisp Eagle White
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.75
    
    tree.links.new(node_bsdf.outputs[0], node_out.inputs[0])
    return mat

def create_body_material():
    mat = bpy.data.materials.new(name="Body_Material")
    mat.use_nodes = True
    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.70

    tex_coord = nodes.new(type='ShaderNodeTexCoord')
    sep_xyz = nodes.new(type='ShaderNodeSeparateXYZ')
    links.new(tex_coord.outputs[3], sep_xyz.inputs[0])

    ramp = nodes.new(type='ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = (0.80, 0.80, 0.83, 1.0) # Fluffy gray-white chest (-Z)
    ramp.color_ramp.elements[1].position = 0.65
    ramp.color_ramp.elements[1].color = (0.18, 0.09, 0.04, 1.0) # Dark brown back (+Z)

    map_range = nodes.new(type='ShaderNodeMapRange')
    map_range.inputs[1].default_value = -0.15
    map_range.inputs[2].default_value = 0.15
    links.new(sep_xyz.outputs[2], map_range.inputs[0]) # Z -> Map Range

    links.new(map_range.outputs[0], ramp.inputs[0])
    links.new(ramp.outputs[0], node_bsdf.inputs[0])
    links.new(node_bsdf.outputs[0], node_out.inputs[0])

    return mat

def create_beak_material():
    mat = bpy.data.materials.new(name="Beak_Material")
    mat.use_nodes = True
    tree = mat.node_tree
    nodes = tree.nodes
    nodes.clear()

    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    if 'Base Color' in node_bsdf.inputs:
        node_bsdf.inputs['Base Color'].default_value = (0.95, 0.65, 0.05, 1.0) # Bright raptor yellow
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.25
    
    tree.links.new(node_bsdf.outputs[0], node_out.inputs[0])
    return mat

def create_eye_material():
    mat = bpy.data.materials.new(name="Eye_Material")
    mat.use_nodes = True
    tree = mat.node_tree
    nodes = tree.nodes
    nodes.clear()

    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    if 'Base Color' in node_bsdf.inputs:
        node_bsdf.inputs['Base Color'].default_value = (0.04, 0.03, 0.02, 1.0) # Dark glossy eye
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.05
    
    tree.links.new(node_bsdf.outputs[0], node_out.inputs[0])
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
    verts_grid = []
    
    uv_layer = bm.loops.layers.uv.new("UVMap")

    for i in range(segments_y + 1):
        v_row = []
        t_y = i / segments_y  # 0 to 1 along length
        
        if notch and t_y > 0.55:
            w_factor = math.sin(t_y * math.pi) * (1.0 - 0.45 * ((t_y - 0.55) / 0.45))
        else:
            w_factor = math.sin(math.pow(max(0.0, t_y), 0.65) * math.pi)
        
        z_offset = -curve_z * math.sin(t_y * math.pi)
        current_width = width * max(0.0, w_factor)
        
        for j in range(-2, 3):
            t_x = j / 2.0  # -1 to +1 across width
            if t_x < 0:
                x_pos = t_x * current_width * (1.0 - asymmetry * 0.35)
            else:
                x_pos = t_x * current_width * (1.0 + asymmetry * 0.35)
            
            z_arch = z_offset - 0.12 * current_width * (1.0 - abs(t_x)**2)
            
            v = bm.verts.new((x_pos, t_y * length, z_arch))
            v_row.append((v, (t_x * 0.5 + 0.5, t_y)))
        verts_grid.append(v_row)
    
    bm.verts.ensure_lookup_table()
    
    for i in range(segments_y):
        for j in range(4):
            v1, uv1 = verts_grid[i][j]
            v2, uv2 = verts_grid[i][j+1]
            v3, uv3 = verts_grid[i+1][j+1]
            v4, uv4 = verts_grid[i+1][j]
            
            face = bm.faces.new((v1, v4, v3, v2))
            face.smooth = True
            for loop in face.loops:
                if loop.vert == v1: loop[uv_layer].uv = uv1
                elif loop.vert == v2: loop[uv_layer].uv = uv2
                elif loop.vert == v3: loop[uv_layer].uv = uv3
                elif loop.vert == v4: loop[uv_layer].uv = uv4

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return mesh

# Generate feather presets
mesh_primary_notch = build_feather_mesh("Feather_Primary_Notch", length=0.55, width=0.09, curve_z=0.025, notch=True, asymmetry=0.3)
mesh_primary_std   = build_feather_mesh("Feather_Primary_Std", length=0.48, width=0.085, curve_z=0.02, notch=False, asymmetry=0.2)
mesh_secondary     = build_feather_mesh("Feather_Secondary", length=0.36, width=0.09, curve_z=0.015, notch=False, asymmetry=0.05)
mesh_covert        = build_feather_mesh("Feather_Covert", length=0.18, width=0.065, curve_z=0.01, notch=False, asymmetry=0.0)
mesh_tail          = build_feather_mesh("Feather_Tail", length=0.45, width=0.10, curve_z=0.015, notch=False, asymmetry=0.0)

# ==========================================
# 4. WING STRUCTURE GENERATION
# ==========================================

def build_wing_assembly(side_sign=1.0):
    wing_name = "Right" if side_sign > 0 else "Left"
    wing_container = bpy.data.objects.new(f"Wing_Assembly_{wing_name}", None)
    bpy.context.collection.objects.link(wing_container)

    # 1. Primary Feathers (P10 to P1 - Outer wingtip to carpus)
    primaries_data = [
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
        obj = bpy.data.objects.new(f"Primary_{10-idx}_{wing_name}", m)
        obj.data.materials.append(feather_mat)
        obj.location = (x * side_sign, y, z)
        obj.rotation_euler = (math.radians(rx), math.radians(2 * side_sign), math.radians((rz - 90) * side_sign))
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

        obj = bpy.data.objects.new(f"Secondary_{i+1}_{wing_name}", mesh_secondary)
        obj.data.materials.append(feather_mat)
        obj.location = (x * side_sign, y, z)
        obj.rotation_euler = (math.radians(rx), math.radians(1 * side_sign), math.radians((rz - 90) * side_sign))
        obj.scale = (s, s, s)
        obj.parent = wing_container
        bpy.context.collection.objects.link(obj)

    # 3. Upper Coverts (Greater & Median rows)
    num_coverts_g = 22
    for i in range(num_coverts_g):
        t = i / (num_coverts_g - 1)
        x = 1.60 * (1.0 - t) + 0.15 * t
        y = -0.18 * (1.0 - t) + 0.01 * t
        z = 0.045 * (1.0 - t) + 0.015 * t
        
        rz = -70.0 * (1.0 - t) + -10.0 * t
        s = 0.95 - abs(t - 0.5) * 0.2

        obj = bpy.data.objects.new(f"Greater_Covert_{i+1}_{wing_name}", mesh_covert)
        obj.data.materials.append(feather_mat)
        obj.location = (x * side_sign, y, z)
        obj.rotation_euler = (math.radians(3), math.radians(0), math.radians((rz - 90) * side_sign))
        obj.scale = (s, s * 1.2, s)
        obj.parent = wing_container
        bpy.context.collection.objects.link(obj)

    num_coverts_m = 18
    for i in range(num_coverts_m):
        t = i / (num_coverts_m - 1)
        x = 1.45 * (1.0 - t) + 0.14 * t
        y = -0.08 * (1.0 - t) + 0.05 * t
        z = 0.055 * (1.0 - t) + 0.025 * t
        
        rz = -65.0 * (1.0 - t) + -5.0 * t
        s = 0.75 - abs(t - 0.5) * 0.15

        obj = bpy.data.objects.new(f"Median_Covert_{i+1}_{wing_name}", mesh_covert)
        obj.data.materials.append(feather_mat)
        obj.location = (x * side_sign, y, z)
        obj.rotation_euler = (math.radians(5), math.radians(0), math.radians((rz - 90) * side_sign))
        obj.scale = (s, s * 1.1, s)
        obj.parent = wing_container
        bpy.context.collection.objects.link(obj)

    # 4. Leading Edge Wing Core (Lofted mesh along arm)
    bm_core = bmesh.new()
    spline_pts = [
        Vector((0.15 * side_sign, 0.06, 0.01)),
        Vector((0.65 * side_sign, -0.02, 0.02)),
        Vector((1.15 * side_sign, -0.12, 0.03)),
        Vector((1.70 * side_sign, -0.28, 0.04))
    ]
    
    prev_verts = None
    sections = 12
    for s_idx in range(sections + 1):
        t = s_idx / sections
        p = (1-t)**3 * spline_pts[0] + 3*(1-t)**2*t * spline_pts[1] + 3*(1-t)*t**2 * spline_pts[2] + t**3 * spline_pts[3]
        
        rx = 0.08 * (1.0 - t * 0.5)
        ry = 0.04 * (1.0 - t * 0.6)
        
        curr_verts = []
        for a_idx in range(8):
            ang = a_idx / 8.0 * math.pi * 2.0
            vx = p.x + math.sin(ang) * rx * 0.4 * side_sign
            vy = p.y + math.cos(ang) * rx
            vz = p.z + math.sin(ang) * ry
            curr_verts.append(bm_core.verts.new((vx, vy, vz)))
            
        if prev_verts:
            for a_idx in range(8):
                v1 = prev_verts[a_idx]
                v2 = prev_verts[(a_idx+1)%8]
                v3 = curr_verts[(a_idx+1)%8]
                v4 = curr_verts[a_idx]
                f = bm_core.faces.new((v1, v2, v3, v4))
                f.smooth = True
        prev_verts = curr_verts

    mesh_core = bpy.data.meshes.new(f"Wing_Core_{wing_name}")
    bm_core.to_mesh(mesh_core)
    bm_core.free()
    mesh_core.update()

    obj_core = bpy.data.objects.new(f"Wing_Core_{wing_name}", mesh_core)
    obj_core.data.materials.append(feather_mat)
    obj_core.parent = wing_container
    bpy.context.collection.objects.link(obj_core)

    return wing_container

# Create Right and Left Wings
right_wing = build_wing_assembly(side_sign=1.0)
left_wing  = build_wing_assembly(side_sign=-1.0)

# ==========================================
# 5. BODY, HEAD, BEAK & TAIL MODELING
# ==========================================

# --- A. BODY (TORSO) ---
bm_body = bmesh.new()
bmesh.ops.create_uvsphere(bm_body, u_segments=24, v_segments=16, radius=0.25)

for v in bm_body.verts:
    v.co.y *= 2.2
    if v.co.y < 0:
        t = min(1.0, abs(v.co.y) / 0.55)
        v.co.x *= max(0.2, 1.0 - t * 0.6)
        v.co.z *= max(0.2, 1.0 - t * 0.6)
    else:
        v.co.z *= 0.95
        v.co.x *= 1.05

for f in bm_body.faces:
    f.smooth = True

mesh_body = bpy.data.meshes.new("Body_Mesh")
bm_body.to_mesh(mesh_body)
bm_body.free()
mesh_body.update()

obj_body = bpy.data.objects.new("Bird_Body", mesh_body)
obj_body.data.materials.append(body_mat)
bpy.context.collection.objects.link(obj_body)

# --- B. HEAD & NECK ---
bm_head = bmesh.new()
bmesh.ops.create_uvsphere(bm_head, u_segments=20, v_segments=14, radius=0.11)

for v in bm_head.verts:
    if v.co.y > 0:
        v.co.y *= 1.35
        v.co.z *= 0.88
    if v.co.z > 0.04:
        v.co.z *= 0.90

for f in bm_head.faces:
    f.smooth = True

mesh_head = bpy.data.meshes.new("Head_Mesh")
bm_head.to_mesh(mesh_head)
bm_head.free()
mesh_head.update()

obj_head = bpy.data.objects.new("Bird_Head", mesh_head)
obj_head.location = (0.0, 0.52, 0.04)
obj_head.data.materials.append(head_mat)
bpy.context.collection.objects.link(obj_head)

# --- C. BEAK ---
bm_beak = bmesh.new()
bmesh.ops.create_cone(bm_beak, cap_ends=True, radius1=0.045, radius2=0.002, depth=0.14, segments=12)

for v in bm_beak.verts:
    orig_y = v.co.z
    orig_z = -v.co.y
    t = max(0.0, min(1.0, (orig_y + 0.07) / 0.14))
    z_hook = -0.06 * (t ** 2.5)
    
    v.co.x *= (1.0 - t * 0.3)
    v.co.y = orig_y
    v.co.z = orig_z + z_hook

for f in bm_beak.faces:
    f.smooth = True

mesh_beak = bpy.data.meshes.new("Beak_Mesh")
bm_beak.to_mesh(mesh_beak)
bm_beak.free()
mesh_beak.update()

obj_beak = bpy.data.objects.new("Bird_Beak", mesh_beak)
obj_beak.location = (0.0, 0.67, 0.02)
obj_beak.data.materials.append(beak_mat)
bpy.context.collection.objects.link(obj_beak)

# --- D. EYES ---
for side in [-1, 1]:
    bm_eye = bmesh.new()
    bmesh.ops.create_uvsphere(bm_eye, u_segments=12, v_segments=10, radius=0.022)
    for f in bm_eye.faces:
        f.smooth = True
    
    mesh_eye = bpy.data.meshes.new(f"Eye_Mesh_{side}")
    bm_eye.to_mesh(mesh_eye)
    bm_eye.free()
    mesh_eye.update()
    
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
    t = i / (num_tail_feathers - 1)
    fan_angle = (t - 0.5) * 42.0
    
    obj_tail = bpy.data.objects.new(f"Tail_Feather_{i+1}", mesh_tail)
    obj_tail.data.materials.append(feather_mat)
    
    z_layer = -abs(t - 0.5) * 0.015
    obj_tail.location = (0.0, 0.0, z_layer)
    obj_tail.rotation_euler = (math.radians(-4), math.radians(0), math.radians(180 + fan_angle))
    obj_tail.scale = (1.0, 1.1, 1.0)
    obj_tail.parent = tail_container
    bpy.context.collection.objects.link(obj_tail)

# ==========================================
# 6. FINAL ASSEMBLY & MODIFIERS
# ==========================================

for obj in [obj_body, obj_head, obj_beak]:
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

root_bird = bpy.data.objects.new("Soaring_Raptor", None)
bpy.context.collection.objects.link(root_bird)

for child in [right_wing, left_wing, obj_body, obj_head, obj_beak, tail_container]:
    child.parent = root_bird

bpy.ops.object.select_all(action='DESELECT')
root_bird.select_set(True)
bpy.context.view_layer.objects.active = root_bird
