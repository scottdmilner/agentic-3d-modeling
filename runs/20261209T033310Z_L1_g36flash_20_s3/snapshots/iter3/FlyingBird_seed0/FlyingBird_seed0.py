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

    tex_coord = nodes.new(type='ShaderNodeTexCoord')
    tex_coord.location = (-600, 0)

    sep_xyz = nodes.new(type='ShaderNodeSeparateXYZ')
    sep_xyz.location = (-400, 0)
    links.new(tex_coord.outputs[3], sep_xyz.inputs[0])

    abs_math = nodes.new(type='ShaderNodeMath')
    abs_math.operation = 'ABSOLUTE'
    abs_math.location = (-220, 0)
    links.new(sep_xyz.outputs[0], abs_math.inputs[0])

    map_range = nodes.new(type='ShaderNodeMapRange')
    map_range.location = (-40, 0)
    map_range.inputs[1].default_value = 0.25
    map_range.inputs[2].default_value = 1.75
    links.new(abs_math.outputs[0], map_range.inputs[0])

    ramp = nodes.new(type='ShaderNodeValToRGB')
    ramp.location = (180, 0)
    
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.88, 0.85, 0.80, 1.0)
    
    e1 = ramp.color_ramp.elements.new(0.38)
    e1.color = (0.34, 0.13, 0.05, 1.0)
    
    e2 = ramp.color_ramp.elements.new(0.75)
    e2.color = (0.12, 0.06, 0.03, 1.0)
    
    ramp.color_ramp.elements[-1].position = 1.0
    ramp.color_ramp.elements[-1].color = (0.03, 0.02, 0.02, 1.0)

    links.new(map_range.outputs[0], ramp.inputs[0])
    links.new(ramp.outputs[0], node_bsdf.inputs[0])
    links.new(node_bsdf.outputs[0], node_out.inputs[0])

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
        node_bsdf.inputs['Base Color'].default_value = (0.94, 0.94, 0.96, 1.0)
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
    ramp.color_ramp.elements[0].color = (0.80, 0.80, 0.83, 1.0)
    ramp.color_ramp.elements[1].position = 0.65
    ramp.color_ramp.elements[1].color = (0.18, 0.09, 0.04, 1.0)

    map_range = nodes.new(type='ShaderNodeMapRange')
    map_range.inputs[1].default_value = -0.15
    map_range.inputs[2].default_value = 0.15
    links.new(sep_xyz.outputs[2], map_range.inputs[0])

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
        node_bsdf.inputs['Base Color'].default_value = (0.95, 0.65, 0.05, 1.0)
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
        node_bsdf.inputs['Base Color'].default_value = (0.04, 0.03, 0.02, 1.0)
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
    
    segments_y = 14
    verts_grid = []
    
    uv_layer = bm.loops.layers.uv.new("UVMap")

    for i in range(segments_y + 1):
        v_row = []
        t_y = i / segments_y
        
        if notch and t_y > 0.5:
            w_factor = math.sin(t_y * math.pi) * (1.0 - 0.48 * ((t_y - 0.5) / 0.5))
        else:
            w_factor = math.sin(math.pow(max(0.0, t_y), 0.6) * math.pi)
        
        z_offset = -curve_z * (t_y ** 1.5)
        current_width = width * max(0.0, w_factor)
        
        for j in range(-3, 4):
            t_x = j / 3.0
            if t_x < 0:
                x_pos = t_x * current_width * (1.0 - asymmetry * 0.4)
            else:
                x_pos = t_x * current_width * (1.0 + asymmetry * 0.4)
            
            z_arch = z_offset - 0.15 * current_width * (1.0 - abs(t_x)**1.8)
            
            v = bm.verts.new((x_pos, t_y * length, z_arch))
            v_row.append((v, (t_x * 0.5 + 0.5, t_y)))
        verts_grid.append(v_row)
    
    bm.verts.ensure_lookup_table()
    
    for i in range(segments_y):
        for j in range(6):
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
mesh_primary_notch = build_feather_mesh("Feather_Primary_Notch", length=0.58, width=0.09, curve_z=0.025, notch=True, asymmetry=0.3)
mesh_primary_std   = build_feather_mesh("Feather_Primary_Std", length=0.50, width=0.085, curve_z=0.02, notch=False, asymmetry=0.2)
mesh_secondary     = build_feather_mesh("Feather_Secondary", length=0.38, width=0.092, curve_z=0.015, notch=False, asymmetry=0.05)
mesh_covert        = build_feather_mesh("Feather_Covert", length=0.20, width=0.068, curve_z=0.01, notch=False, asymmetry=0.0)
mesh_tail          = build_feather_mesh("Feather_Tail", length=0.48, width=0.10, curve_z=0.015, notch=False, asymmetry=0.0)

# ==========================================
# 4. WING STRUCTURE GENERATION (ARCHED & LAYERED)
# ==========================================

def build_wing_assembly(side_sign=1.0):
    wing_name = "Right" if side_sign > 0 else "Left"
    wing_container = bpy.data.objects.new(f"Wing_Assembly_{wing_name}", None)
    bpy.context.collection.objects.link(wing_container)

    # 1. Primary Feathers (P10 outermost wingtip to P1 inner wrist)
    primaries_data = [
        # (mesh, x, y, z, rz, rx, ry, s)
        (mesh_primary_notch, 1.82, -0.28, 0.05, -82, 5, -6, 1.10), # P10
        (mesh_primary_notch, 1.68, -0.26, 0.06, -76, 5, -5, 1.12), # P9
        (mesh_primary_notch, 1.54, -0.24, 0.07, -70, 4, -4, 1.10), # P8
        (mesh_primary_notch, 1.40, -0.21, 0.07, -63, 4, -3, 1.06), # P7
        (mesh_primary_notch, 1.26, -0.18, 0.07, -55, 3, -2, 1.02), # P6
        (mesh_primary_std,   1.13, -0.15, 0.06, -47, 3, -1, 0.96), # P5
        (mesh_primary_std,   1.01, -0.13, 0.05, -40, 2,  0, 0.92), # P4
        (mesh_primary_std,   0.90, -0.11, 0.04, -34, 2,  0, 0.88), # P3
        (mesh_primary_std,   0.80, -0.09, 0.03, -28, 2,  1, 0.84), # P2
        (mesh_primary_std,   0.71, -0.07, 0.02, -22, 1,  1, 0.80), # P1
    ]

    for idx, (m, x, y, z, rz, rx, ry, s) in enumerate(primaries_data):
        obj = bpy.data.objects.new(f"Primary_{10-idx}_{wing_name}", m)
        obj.data.materials.append(feather_mat)
        obj.location = (x * side_sign, y, z)
        obj.rotation_euler = (math.radians(rx), math.radians(ry * side_sign), math.radians((rz - 90) * side_sign))
        obj.scale = (s, s, s)
        obj.parent = wing_container
        bpy.context.collection.objects.link(obj)

    # 2. Secondary Feathers (S1 to S15 - Smooth arched trailing edge)
    num_secondaries = 15
    for i in range(num_secondaries):
        t = i / (num_secondaries - 1)
        x = 0.68 * (1.0 - t) + 0.16 * t
        y = -0.06 * (1.0 - t) + 0.01 * t
        z = 0.02 + 0.045 * math.sin(t * math.pi)
        
        rz = -18.0 + t * 6.0
        rx = 2.0 + math.sin(t * math.pi) * 2.0
        ry = 1.0 - t * 2.0
        s = 0.90 - t * 0.08

        obj = bpy.data.objects.new(f"Secondary_{i+1}_{wing_name}", mesh_secondary)
        obj.data.materials.append(feather_mat)
        obj.location = (x * side_sign, y, z)
        obj.rotation_euler = (math.radians(rx), math.radians(ry * side_sign), math.radians((rz - 90) * side_sign))
        obj.scale = (s, s, s)
        obj.parent = wing_container
        bpy.context.collection.objects.link(obj)

    # 3. Upper Wing Coverts (3 Layered Rows: Greater, Median, Lesser)
    num_coverts_g = 24
    for i in range(num_coverts_g):
        t = i / (num_coverts_g - 1)
        x = 1.65 * (1.0 - t) + 0.15 * t
        y = -0.14 * (1.0 - t) + 0.04 * t
        z = 0.05 + 0.035 * math.sin(t * math.pi)
        
        rz = -72.0 * (1.0 - t) + -12.0 * t
        s = 0.92 - abs(t - 0.5) * 0.15

        obj = bpy.data.objects.new(f"Greater_Covert_{i+1}_{wing_name}", mesh_covert)
        obj.data.materials.append(feather_mat)
        obj.location = (x * side_sign, y, z)
        obj.rotation_euler = (math.radians(3), math.radians(1 * side_sign), math.radians((rz - 90) * side_sign))
        obj.scale = (s, s * 1.2, s)
        obj.parent = wing_container
        bpy.context.collection.objects.link(obj)

    num_coverts_m = 20
    for i in range(num_coverts_m):
        t = i / (num_coverts_m - 1)
        x = 1.50 * (1.0 - t) + 0.14 * t
        y = -0.06 * (1.0 - t) + 0.07 * t
        z = 0.055 + 0.03 * math.sin(t * math.pi)
        
        rz = -66.0 * (1.0 - t) + -8.0 * t
        s = 0.78 - abs(t - 0.5) * 0.12

        obj = bpy.data.objects.new(f"Median_Covert_{i+1}_{wing_name}", mesh_covert)
        obj.data.materials.append(feather_mat)
        obj.location = (x * side_sign, y, z)
        obj.rotation_euler = (math.radians(5), math.radians(2 * side_sign), math.radians((rz - 90) * side_sign))
        obj.scale = (s, s * 1.1, s)
        obj.parent = wing_container
        bpy.context.collection.objects.link(obj)

    num_coverts_l = 16
    for i in range(num_coverts_l):
        t = i / (num_coverts_l - 1)
        x = 1.30 * (1.0 - t) + 0.14 * t
        y = 0.02 * (1.0 - t) + 0.09 * t
        z = 0.06 + 0.025 * math.sin(t * math.pi)
        
        rz = -55.0 * (1.0 - t) + -4.0 * t
        s = 0.60 - abs(t - 0.5) * 0.10

        obj = bpy.data.objects.new(f"Lesser_Covert_{i+1}_{wing_name}", mesh_covert)
        obj.data.materials.append(feather_mat)
        obj.location = (x * side_sign, y, z)
        obj.rotation_euler = (math.radians(7), math.radians(2 * side_sign), math.radians((rz - 90) * side_sign))
        obj.scale = (s, s * 1.0, s)
        obj.parent = wing_container
        bpy.context.collection.objects.link(obj)

    # 4. Arched Leading Edge Wing Core (Smooth wing arm structure)
    bm_core = bmesh.new()
    spline_pts = [
        Vector((0.15 * side_sign, 0.08, 0.02)),
        Vector((0.65 * side_sign, 0.04, 0.06)),
        Vector((1.20 * side_sign, -0.06, 0.07)),
        Vector((1.75 * side_sign, -0.22, 0.04))
    ]
    
    prev_verts = None
    sections = 16
    for s_idx in range(sections + 1):
        t = s_idx / sections
        p = (1-t)**3 * spline_pts[0] + 3*(1-t)**2*t * spline_pts[1] + 3*(1-t)*t**2 * spline_pts[2] + t**3 * spline_pts[3]
        
        rx = 0.075 * (1.0 - t * 0.45)
        ry = 0.035 * (1.0 - t * 0.55)
        
        curr_verts = []
        for a_idx in range(10):
            ang = a_idx / 10.0 * math.pi * 2.0
            vx = p.x + math.sin(ang) * rx * 0.4 * side_sign
            vy = p.y + math.cos(ang) * rx
            vz = p.z + math.sin(ang) * ry
            curr_verts.append(bm_core.verts.new((vx, vy, vz)))
            
        if prev_verts:
            for a_idx in range(10):
                v1 = prev_verts[a_idx]
                v2 = prev_verts[(a_idx+1)%10]
                v3 = curr_verts[(a_idx+1)%10]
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
# 5. STREAMLINED TORSO, HEAD, BEAK & TAIL
# ==========================================

# --- A. STREAMLINED RAPTOR TORSO ---
bm_body = bmesh.new()
bmesh.ops.create_uvsphere(bm_body, u_segments=32, v_segments=20, radius=1.0)

for v in bm_body.verts:
    y = v.co.y
    x = v.co.x
    z = v.co.z
    
    # Elongated aerodynamic longitudinal profile
    if y > 0:
        y_scaled = y * 0.55
    else:
        y_scaled = y * 0.85
        
    # Dorsoventrally flattened profile
    z_scaled = z * 0.18
    chest_depth = 1.0 + 0.35 * math.exp(-((y - 0.1)**2) / 0.15) if z < 0 else 1.0
    z_scaled *= chest_depth
    
    # Smooth lateral taper
    width_profile = 0.24 * (1.0 - 0.5 * (y - 0.1)**2)
    width_profile = max(0.05, width_profile)
    x_scaled = x * width_profile
    
    v.co.x = x_scaled
    v.co.y = y_scaled
    v.co.z = z_scaled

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
obj_head.location = (0.0, 0.56, 0.03)
obj_head.data.materials.append(head_mat)
bpy.context.collection.objects.link(obj_head)

# --- C. HOOKED BEAK ---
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
obj_beak.location = (0.0, 0.71, 0.01)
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
    obj_eye.location = (side * 0.072, 0.60, 0.045)
    obj_eye.scale = (0.6, 1.0, 1.0)
    obj_eye.data.materials.append(eye_mat)
    bpy.context.collection.objects.link(obj_eye)

# --- E. TAIL FEATHERS (FANNED RECTRICES) ---
tail_container = bpy.data.objects.new("Tail_Assembly", None)
tail_container.location = (0.0, -0.75, -0.01)
bpy.context.collection.objects.link(tail_container)

num_tail_feathers = 12
for i in range(num_tail_feathers):
    t = i / (num_tail_feathers - 1)
    fan_angle = (t - 0.5) * 44.0
    
    obj_tail = bpy.data.objects.new(f"Tail_Feather_{i+1}", mesh_tail)
    obj_tail.data.materials.append(feather_mat)
    
    z_layer = -abs(t - 0.5) * 0.012
    obj_tail.location = (0.0, 0.0, z_layer)
    obj_tail.rotation_euler = (math.radians(-3), math.radians(0), math.radians(180 + fan_angle))
    obj_tail.scale = (1.0, 1.15, 1.0)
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
