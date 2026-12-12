import bpy
import bmesh
import math
from mathutils import Vector

# ==========================================
# 1. SCENE CLEANUP
# ==========================================
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# ==========================================
# 2. MATERIAL CREATION (BLENDER 5.0 SHADERS)
# ==========================================
def create_body_material():
    mat = bpy.data.materials.new(name="Mat_Periwinkle_Body")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out_node = nodes.new(type='ShaderNodeOutputMaterial')
    out_node.location = (400, 0)

    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.location = (100, 0)
    bsdf.inputs['Roughness'].default_value = 0.55
    if 'Metallic' in bsdf.inputs:
        bsdf.inputs['Metallic'].default_value = 0.02
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.06
    elif 'Subsurface' in bsdf.inputs:
        bsdf.inputs['Subsurface'].default_value = 0.06

    tex_coord = nodes.new(type='ShaderNodeTexCoord')
    tex_coord.location = (-600, 0)

    noise = nodes.new(type='ShaderNodeTexNoise')
    noise.location = (-400, 0)
    noise.inputs['Scale'].default_value = 7.0
    noise.inputs['Detail'].default_value = 3.0
    noise.inputs['Roughness'].default_value = 0.5

    ramp = nodes.new(type='ShaderNodeValToRGB')
    ramp.location = (-180, 0)
    # Periwinkle blue-gray cloud variation
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.28, 0.33, 0.48, 1.0)
    
    elem_mid = ramp.color_ramp.elements.new(0.55)
    elem_mid.color = (0.38, 0.45, 0.60, 1.0)
    
    ramp.color_ramp.elements[-1].position = 0.85
    ramp.color_ramp.elements[-1].color = (0.50, 0.56, 0.70, 1.0)

    links.new(tex_coord.outputs['Generated'], noise.inputs['Vector'])
    links.new(noise.outputs['Factor'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    links.new(bsdf.outputs['BSDF'], out_node.inputs['Surface'])
    return mat


def create_fin_ray_material():
    mat = bpy.data.materials.new(name="Mat_Golden_Fin_Ray")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out_node = nodes.new(type='ShaderNodeOutputMaterial')
    out_node.location = (400, 0)

    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.location = (100, 0)
    bsdf.inputs['Roughness'].default_value = 0.38
    if 'Metallic' in bsdf.inputs:
        bsdf.inputs['Metallic'].default_value = 0.1

    tex_coord = nodes.new(type='ShaderNodeTexCoord')
    tex_coord.location = (-600, 0)

    wave = nodes.new(type='ShaderNodeTexWave')
    wave.location = (-400, 0)
    wave.inputs['Scale'].default_value = 16.0
    wave.inputs['Distortion'].default_value = 1.8
    wave.inputs['Detail'].default_value = 2.0

    ramp = nodes.new(type='ShaderNodeValToRGB')
    ramp.location = (-180, 0)
    # Golden-brown striped pattern contrasting against periwinkle
    ramp.color_ramp.elements[0].position = 0.20
    ramp.color_ramp.elements[0].color = (0.65, 0.40, 0.12, 1.0)
    
    elem_mid = ramp.color_ramp.elements.new(0.55)
    elem_mid.color = (0.38, 0.22, 0.06, 1.0)
    
    ramp.color_ramp.elements[-1].position = 0.82
    ramp.color_ramp.elements[-1].color = (0.35, 0.42, 0.55, 1.0)

    links.new(tex_coord.outputs['Generated'], wave.inputs['Vector'])
    links.new(wave.outputs['Color'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    links.new(bsdf.outputs['BSDF'], out_node.inputs['Surface'])
    return mat


def create_fin_membrane_material():
    mat = bpy.data.materials.new(name="Mat_Fin_Membrane")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out_node = nodes.new(type='ShaderNodeOutputMaterial')
    out_node.location = (400, 0)

    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.location = (100, 0)
    bsdf.inputs['Roughness'].default_value = 0.42
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.20
    elif 'Subsurface' in bsdf.inputs:
        bsdf.inputs['Subsurface'].default_value = 0.20

    tex_coord = nodes.new(type='ShaderNodeTexCoord')
    tex_coord.location = (-600, 0)

    wave = nodes.new(type='ShaderNodeTexWave')
    wave.location = (-400, 0)
    wave.inputs['Scale'].default_value = 14.0

    ramp = nodes.new(type='ShaderNodeValToRGB')
    ramp.location = (-180, 0)
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.38, 0.45, 0.58, 1.0)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (0.58, 0.38, 0.15, 1.0)

    links.new(tex_coord.outputs['Generated'], wave.inputs['Vector'])
    links.new(wave.outputs['Color'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    links.new(bsdf.outputs['BSDF'], out_node.inputs['Surface'])
    return mat


def create_eye_materials():
    # Sclera / Gold Iris Rim
    mat_iris = bpy.data.materials.new(name="Mat_Eye_Iris")
    mat_iris.use_nodes = True
    bsdf_i = mat_iris.node_tree.nodes.get("Principled BSDF")
    bsdf_i.inputs['Base Color'].default_value = (0.75, 0.55, 0.15, 1.0)
    bsdf_i.inputs['Roughness'].default_value = 0.15

    # Black Pupil
    mat_pupil = bpy.data.materials.new(name="Mat_Eye_Pupil")
    mat_pupil.use_nodes = True
    bsdf_p = mat_pupil.node_tree.nodes.get("Principled BSDF")
    bsdf_p.inputs['Base Color'].default_value = (0.01, 0.01, 0.01, 1.0)
    bsdf_p.inputs['Roughness'].default_value = 0.05

    return mat_iris, mat_pupil


mat_body = create_body_material()
mat_ray = create_fin_ray_material()
mat_membrane = create_fin_membrane_material()
mat_iris, mat_pupil = create_eye_materials()

# ==========================================
# 3. GEOMETRY GENERATION
# ==========================================

# A. FISH BODY (Oval, laterally compressed, smooth)
def build_fish_body(mat_body):
    bm = bmesh.new()
    N_rings = 44
    N_verts = 32
    ring_verts = []

    for i in range(N_rings):
        t = i / (N_rings - 1)
        y = 1.05 - t * 2.10

        # Body height (rz), width (rx), and vertical offset (zc) profiles
        if t < 0.04:
            # Snout tip & pointed mouth opening
            u = t / 0.04
            rz = 0.035 + 0.05 * u
            rx = 0.025 + 0.035 * u
            zc = 0.0
        elif t < 0.35:
            # Rounded head to deepest oval body section
            u = (t - 0.04) / 0.31
            su = math.sin(u * math.pi / 2)
            rz = 0.085 + (0.62 - 0.085) * su
            rx = 0.060 + (0.22 - 0.060) * su
            zc = 0.04 * math.sin(u * math.pi)
        elif t < 0.82:
            # Laterally compressed main body tapering to peduncle
            u = (t - 0.35) / 0.47
            su = 0.5 * (1.0 - math.cos(u * math.pi))
            rz = 0.62 - (0.62 - 0.15) * su
            rx = 0.22 - (0.22 - 0.05) * su
            zc = 0.04 * (1.0 - u)
        else:
            # Narrow tail peduncle
            u = (t - 0.82) / 0.18
            rz = 0.15 - (0.15 - 0.11) * u
            rx = 0.05 - (0.05 - 0.03) * u
            zc = 0.0

        row = []
        for j in range(N_verts):
            phi = (j / N_verts) * 2.0 * math.pi
            cos_p = math.cos(phi)
            sin_p = math.sin(phi)

            # Lateral compression with slight hydrodynamic tapering
            x = rx * sin_p * (1.0 - 0.12 * cos_p)
            z = zc + rz * cos_p
            row.append(bm.verts.new((x, y, z)))
        ring_verts.append(row)

    bm.verts.ensure_lookup_table()

    # Create ring quad faces
    for i in range(N_rings - 1):
        for j in range(N_verts):
            j_next = (j + 1) % N_verts
            bm.faces.new((ring_verts[i][j], ring_verts[i][j_next],
                          ring_verts[i+1][j_next], ring_verts[i+1][j]))

    # Small pointed mouth opening cavity at snout tip
    mouth_center = bm.verts.new((0, 1.02, 0))
    for j in range(N_verts):
        j_next = (j + 1) % N_verts
        bm.faces.new((mouth_center, ring_verts[0][j_next], ring_verts[0][j]))

    # Close tail end
    tail_center = bm.verts.new((0, -1.05, 0))
    for j in range(N_verts):
        j_next = (j + 1) % N_verts
        bm.faces.new((tail_center, ring_verts[-1][j], ring_verts[-1][j_next]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Fish_Body")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Fish_Body", mesh)
    bpy.context.collection.objects.link(obj)

    for p in mesh.polygons:
        p.use_smooth = True

    sub_mod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub_mod.levels = 2
    sub_mod.render_levels = 2

    obj.data.materials.append(mat_body)
    return obj


# B. EYES
def build_eyes(parent_obj, mat_iris, mat_pupil):
    positions = [(0.135, 0.68, 0.12), (-0.135, 0.68, 0.12)]
    
    for idx, pos in enumerate(positions):
        side_sign = 1 if idx == 0 else -1
        
        # Golden Iris Rim
        bpy.ops.mesh.primitive_uv_sphere_add(
            radius=0.062, segments=24, ring_count=16, location=pos
        )
        iris_obj = bpy.context.active_object
        iris_obj.name = f"Eye_Iris_{'R' if idx==0 else 'L'}"
        iris_obj.scale = (0.5, 0.95, 0.95)
        iris_obj.rotation_euler = (0, 0.18 * side_sign, 0.22 * side_sign)
        for p in iris_obj.data.polygons:
            p.use_smooth = True
        iris_obj.data.materials.append(mat_iris)
        iris_obj.parent = parent_obj

        # Black Pupil Center
        pupil_pos = (pos[0] + 0.022 * side_sign, pos[1] + 0.028, pos[2])
        bpy.ops.mesh.primitive_uv_sphere_add(
            radius=0.036, segments=16, ring_count=12, location=pupil_pos
        )
        pupil_obj = bpy.context.active_object
        pupil_obj.name = f"Eye_Pupil_{'R' if idx==0 else 'L'}"
        pupil_obj.scale = (0.5, 0.85, 0.85)
        for p in pupil_obj.data.polygons:
            p.use_smooth = True
        pupil_obj.data.materials.append(mat_pupil)
        pupil_obj.parent = parent_obj


# C. FIN BUILDER (Membrane + Ribbed Golden-Brown 3D Rays)
def build_fin_structure(name, ray_paths, mat_ray, mat_membrane, parent_obj, ray_radius=0.0075):
    mem_mesh = bpy.data.meshes.new(f"{name}_membrane_mesh")
    mem_obj = bpy.data.objects.new(f"{name}_membrane", mem_mesh)
    bpy.context.collection.objects.link(mem_obj)

    bm = bmesh.new()
    num_rays = len(ray_paths)
    pts_per_ray = len(ray_paths[0])

    grid = []
    for r in range(num_rays):
        col = []
        for p in range(pts_per_ray):
            col.append(bm.verts.new(ray_paths[r][p]))
        grid.append(col)

    bm.verts.ensure_lookup_table()

    for r in range(num_rays - 1):
        for p in range(pts_per_ray - 1):
            bm.faces.new((grid[r][p], grid[r+1][p], grid[r+1][p+1], grid[r][p+1]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mem_mesh)
    bm.free()

    for p in mem_mesh.polygons:
        p.use_smooth = True

    sol = mem_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    sol.thickness = 0.002
    mem_obj.data.materials.append(mat_membrane)
    mem_obj.parent = parent_obj

    # Construct explicit 3D ribbed ray geometry
    for r_idx, path in enumerate(ray_paths):
        curve_data = bpy.data.curves.new(f"{name}_ray_curve_{r_idx}", type='CURVE')
        curve_data.dimensions = '3D'
        curve_data.bevel_depth = ray_radius
        curve_data.bevel_resolution = 3

        spline = curve_data.splines.new('BEZIER')
        spline.bezier_points.add(len(path) - 1)

        for p_idx, pt in enumerate(path):
            bp = spline.bezier_points[p_idx]
            bp.co = pt
            bp.handle_left_type = 'AUTO'
            bp.handle_right_type = 'AUTO'
            t = p_idx / (len(path) - 1)
            bp.radius = 1.0 - 0.55 * t  # Smooth tapering towards tip

        ray_obj = bpy.data.objects.new(f"{name}_ray_{r_idx}", curve_data)
        bpy.context.collection.objects.link(ray_obj)
        ray_obj.data.materials.append(mat_ray)
        ray_obj.parent = parent_obj


# D. SPECIFIC FINS GENERATION
def generate_dorsal_fin(parent_obj, mat_ray, mat_membrane):
    num_rays = 13
    pts_per_ray = 6
    ray_paths = []

    for r in range(num_rays):
        t_base = r / (num_rays - 1)
        y_base = 0.35 - t_base * 0.82
        z_base = 0.30 + 0.32 * math.cos(y_base * 1.1)

        if r == 0:
            h = 0.16
            sweep_y = -0.04
        elif r < 5:
            u = r / 4.0
            h = 0.22 + 0.52 * math.sin(u * math.pi / 2)
            sweep_y = -0.06 - 0.18 * u
        else:
            u = (r - 5) / (num_rays - 6)
            h = 0.74 - 0.52 * (u ** 0.85)
            sweep_y = -0.24 - 0.14 * u

        path = []
        for p in range(pts_per_ray):
            tp = p / (pts_per_ray - 1)
            curv = math.sin(tp * math.pi / 2)
            y = y_base + sweep_y * curv
            z = z_base + h * tp
            path.append(Vector((0.0, y, z)))
        ray_paths.append(path)

    build_fin_structure("Dorsal_Fin", ray_paths, mat_ray, mat_membrane, parent_obj, ray_radius=0.008)


def generate_caudal_fin(parent_obj, mat_ray, mat_membrane):
    num_rays = 17
    pts_per_ray = 7
    ray_paths = []

    for r in range(num_rays):
        t_r = r / (num_rays - 1)
        angle = (0.5 - t_r) * math.radians(120)
        dist = 0.62 + 0.20 * (abs(angle) / math.radians(60))**1.2

        y_base = -1.02
        z_base = (0.5 - t_r) * 0.14

        path = []
        for p in range(pts_per_ray):
            tp = p / (pts_per_ray - 1)
            ext = dist * tp
            y = y_base - ext * math.cos(angle * 0.35)
            z = z_base + ext * math.sin(angle)
            path.append(Vector((0.0, y, z)))
        ray_paths.append(path)

    build_fin_structure("Caudal_Fin", ray_paths, mat_ray, mat_membrane, parent_obj, ray_radius=0.0075)


def generate_anal_fin(parent_obj, mat_ray, mat_membrane):
    num_rays = 8
    pts_per_ray = 5
    ray_paths = []

    for r in range(num_rays):
        t_base = r / (num_rays - 1)
        y_base = -0.12 - t_base * 0.48
        z_base = -0.32 + 0.12 * t_base
        h = 0.28 * (1.0 - 0.58 * (t_base ** 0.8))
        sweep_y = -0.12 - 0.08 * t_base

        path = []
        for p in range(pts_per_ray):
            tp = p / (pts_per_ray - 1)
            curv = math.sin(tp * math.pi / 2)
            y = y_base + sweep_y * curv
            z = z_base - h * tp
            path.append(Vector((0.0, y, z)))
        ray_paths.append(path)

    build_fin_structure("Anal_Fin", ray_paths, mat_ray, mat_membrane, parent_obj, ray_radius=0.0065)


def generate_pectoral_fins(parent_obj, mat_ray, mat_membrane):
    num_rays = 9
    pts_per_ray = 5

    for side in [1, -1]:
        ray_paths = []
        base_origin = Vector((side * 0.18, 0.35, -0.08))

        for r in range(num_rays):
            t_r = r / (num_rays - 1)
            spread_angle = math.radians(-12 + t_r * 42)
            out_angle = math.radians(26 + (1.0 - t_r) * 16)
            ray_len = 0.33 - 0.10 * t_r

            path = []
            for p in range(pts_per_ray):
                tp = p / (pts_per_ray - 1)
                dx = side * math.sin(out_angle)
                dy = -math.cos(out_angle) * 0.72
                dz = math.sin(spread_angle)
                dir_vec = Vector((dx, dy, dz)).normalized()
                path.append(base_origin + dir_vec * (ray_len * tp))
            ray_paths.append(path)

        side_name = "R" if side == 1 else "L"
        build_fin_structure(f"Pectoral_Fin_{side_name}", ray_paths, mat_ray, mat_membrane, parent_obj, ray_radius=0.0055)


def generate_pelvic_fins(parent_obj, mat_ray, mat_membrane):
    num_rays = 6
    pts_per_ray = 5

    for side in [1, -1]:
        ray_paths = []
        base_origin = Vector((side * 0.055, 0.15, -0.36))

        for r in range(num_rays):
            t_r = r / (num_rays - 1)
            ray_len = 0.27 - 0.08 * t_r

            path = []
            for p in range(pts_per_ray):
                tp = p / (pts_per_ray - 1)
                dx = side * (0.10 + 0.14 * t_r)
                dy = -0.38 - 0.2 * t_r
                dz = -0.80
                dir_vec = Vector((dx, dy, dz)).normalized()
                path.append(base_origin + dir_vec * (ray_len * tp))
            ray_paths.append(path)

        side_name = "R" if side == 1 else "L"
        build_fin_structure(f"Pelvic_Fin_{side_name}", ray_paths, mat_ray, mat_membrane, parent_obj, ray_radius=0.0055)


# ==========================================
# 4. EXECUTION ASSEMBLY
# ==========================================
body_obj = build_fish_body(mat_body)
build_eyes(body_obj, mat_iris, mat_pupil)

generate_dorsal_fin(body_obj, mat_ray, mat_membrane)
generate_caudal_fin(body_obj, mat_ray, mat_membrane)
generate_anal_fin(body_obj, mat_ray, mat_membrane)
generate_pectoral_fins(body_obj, mat_ray, mat_membrane)
generate_pelvic_fins(body_obj, mat_ray, mat_membrane)

# Select body as main active object
bpy.ops.object.select_all(action='DESELECT')
body_obj.select_set(True)
bpy.context.view_layer.objects.active = body_obj