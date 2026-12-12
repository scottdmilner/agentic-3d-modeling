import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

def create_elytra_material():
    mat = bpy.data.materials.new(name="Elytra_Mat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_out.location = (800, 0)

    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.location = (500, 0)

    tex_coord = nodes.new(type='ShaderNodeTexCoord')
    tex_coord.location = (-800, 0)

    mapping = nodes.new(type='ShaderNodeMapping')
    mapping.location = (-600, 0)
    mapping.inputs['Scale'].default_value = (1.8, 1.8, 1.8)

    noise_dist = nodes.new(type='ShaderNodeTexNoise')
    noise_dist.location = (-400, 200)
    noise_dist.inputs['Scale'].default_value = 2.5
    noise_dist.inputs['Detail'].default_value = 4.0
    noise_dist.inputs['Distortion'].default_value = 6.0

    noise_main = nodes.new(type='ShaderNodeTexNoise')
    noise_main.location = (-200, 0)
    noise_main.inputs['Scale'].default_value = 3.2
    noise_main.inputs['Detail'].default_value = 5.0
    noise_main.inputs['Roughness'].default_value = 0.45
    noise_main.inputs['Distortion'].default_value = 5.0

    ramp = nodes.new(type='ShaderNodeValToRGB')
    ramp.location = (100, 100)
    ramp.color_ramp.interpolation = 'B_SPLINE'
    
    ramp.color_ramp.elements[0].position = 0.12
    ramp.color_ramp.elements[0].color = (0.08, 0.01, 0.02, 1.0) # Deep Burgundy
    
    ramp.color_ramp.elements[1].position = 0.42
    ramp.color_ramp.elements[1].color = (0.35, 0.02, 0.06, 1.0) # Dark Crimson
    
    elem3 = ramp.color_ramp.elements.new(0.68)
    elem3.color = (0.85, 0.05, 0.42, 1.0) # Vivid Magenta-Pink
    
    elem4 = ramp.color_ramp.elements.new(0.88)
    elem4.color = (1.0, 0.15, 0.65, 1.0) # Bright Swirl Highlight

    links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])
    links.new(mapping.outputs['Vector'], noise_dist.inputs['Vector'])
    links.new(noise_dist.outputs['Fac'], noise_main.inputs['Vector'])
    links.new(noise_main.outputs['Fac'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.20
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 0.8
    elif 'Clearcoat' in bsdf.inputs:
        bsdf.inputs['Clearcoat'].default_value = 0.8

    if 'Coat Roughness' in bsdf.inputs:
        bsdf.inputs['Coat Roughness'].default_value = 0.1
    if 'Coat Tint' in bsdf.inputs:
        bsdf.inputs['Coat Tint'].default_value = (0.9, 0.2, 0.6, 1.0)

    links.new(bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    return mat

def create_exoskeleton_material():
    mat = bpy.data.materials.new(name="Exoskeleton_Mat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_out.location = (400, 0)

    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.location = (100, 0)

    # Dark reddish-brown base color
    bsdf.inputs['Base Color'].default_value = (0.10, 0.025, 0.015, 1.0)
    
    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.25
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 0.5
    elif 'Clearcoat' in bsdf.inputs:
        bsdf.inputs['Clearcoat'].default_value = 0.5

    tex_coord = nodes.new(type='ShaderNodeTexCoord')
    noise = nodes.new(type='ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 45.0
    noise.inputs['Detail'].default_value = 3.0
    
    bump = nodes.new(type='ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.02
    
    links.new(tex_coord.outputs['Object'], noise.inputs['Vector'])
    links.new(noise.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    links.new(bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    return mat

def build_tube_mesh(name, points_radii, material, sides=12):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    N = len(points_radii)
    pts = [p[0] for p in points_radii]
    radii = [p[1] for p in points_radii]

    tangents = []
    for i in range(N):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == N - 1:
            t = (pts[N-1] - pts[N-2]).normalized()
        else:
            t = (pts[i+1] - pts[i-1]).normalized()
        tangents.append(t)

    t0 = tangents[0]
    up = Vector((0, 0, 1))
    if abs(t0.dot(up)) > 0.9:
        up = Vector((0, 1, 0))
    n0 = t0.cross(up).normalized()
    b0 = t0.cross(n0).normalized()

    normals = [n0]
    binormals = [b0]

    for i in range(1, N):
        t_prev = tangents[i-1]
        t_curr = tangents[i]
        axis = t_prev.cross(t_curr)
        n_prev = normals[-1]

        if axis.length > 1e-5:
            axis.normalize()
            angle = t_prev.angle(t_curr)
            rot = Matrix.Rotation(angle, 3, axis)
            n_curr = rot @ n_prev
        else:
            n_curr = n_prev

        n_curr = (n_curr - n_curr.dot(t_curr) * t_curr).normalized()
        b_curr = t_curr.cross(n_curr).normalized()
        normals.append(n_curr)
        binormals.append(b_curr)

    rings = []
    for i in range(N):
        center = pts[i]
        r = radii[i]
        norm = normals[i]
        binorm = binormals[i]
        ring_verts = []
        for s in range(sides):
            angle = 2.0 * math.pi * s / sides
            offset = (math.cos(angle) * norm + math.sin(angle) * binorm) * r
            v = bm.verts.new(center + offset)
            ring_verts.append(v)
        rings.append(ring_verts)

    bm.verts.ensure_lookup_table()

    for i in range(N - 1):
        for s in range(sides):
            s_next = (s + 1) % sides
            v0 = rings[i][s]
            v1 = rings[i][s_next]
            v2 = rings[i+1][s_next]
            v3 = rings[i+1][s]
            bm.faces.new((v0, v1, v2, v3))

    bmesh.ops.edgeloop_fill(bm, edges=[e for e in bm.edges if sum(1 for f in e.link_faces) == 1])

    bm.to_mesh(mesh)
    bm.free()

    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 1

    obj.data.materials.append(material)

    for poly in obj.data.polygons:
        poly.use_smooth = True

    return obj

def build_elytra(elytra_mat):
    mesh = bpy.data.meshes.new("Elytra_Mesh")
    obj = bpy.data.objects.new("Elytra", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    nu = 16
    nv = 32
    grid_verts = []

    for iv in range(nv):
        v = iv / (nv - 1)
        y = -2.5 + v * 2.8
        w_factor = math.sin(v * math.pi)**0.5 if v > 0 else 0
        w = 0.05 + 1.48 * w_factor
        h_factor = math.sin(v * math.pi * 0.85 + 0.15)
        h = 0.1 + 0.6 * max(0.0, h_factor)
        
        row = []
        for iu in range(nu):
            u = iu / (nu - 1)
            x = 0.012 + u * (w - 0.012)
            z_arch = max(0.0, 1.0 - u**2.2)
            z = (h * z_arch) - 0.1 * (u**4)
            groove = 0.012 * math.sin(u * math.pi * 10)**2 * (1.0 - 0.5 * u)
            z -= groove

            if v < 0.15:
                z -= (0.15 - v) * 0.8

            p = Vector((x, y, z))
            v_mesh = bm.verts.new(p)
            row.append(v_mesh)
        grid_verts.append(row)

    bm.verts.ensure_lookup_table()

    for iv in range(nv - 1):
        for iu in range(nu - 1):
            v0 = grid_verts[iv][iu]
            v1 = grid_verts[iv][iu+1]
            v2 = grid_verts[iv+1][iu+1]
            v3 = grid_verts[iv+1][iu]
            bm.faces.new((v0, v1, v2, v3))

    bm.to_mesh(mesh)
    bm.free()

    mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.035
    mod_solid.offset = -1.0

    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2

    mod_mirror = obj.modifiers.new(name="Mirror", type='MIRROR')
    mod_mirror.use_axis[0] = True

    obj.data.materials.append(elytra_mat)

    for poly in obj.data.polygons:
        poly.use_smooth = True

    return obj

def build_pronotum(exoskeleton_mat):
    mesh = bpy.data.meshes.new("Pronotum_Mesh")
    obj = bpy.data.objects.new("Pronotum", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    nu = 12
    nv = 16
    grid_verts = []

    for iv in range(nv):
        v = iv / (nv - 1)
        y = 0.28 + v * 0.95
        w = 1.45 - 0.35 * (v**1.5)
        h = 0.62 - 0.15 * v
        
        row = []
        for iu in range(nu):
            u = iu / (nu - 1)
            x = 0.008 + u * (w - 0.008)
            arch = math.cos(u * math.pi * 0.5)**1.3
            z = h * arch - 0.05
            
            if v < 0.15:
                z -= (0.15 - v) * 0.3
            if v > 0.85 and u < 0.4:
                z -= (v - 0.85) * 0.4

            p = Vector((x, y, z))
            v_mesh = bm.verts.new(p)
            row.append(v_mesh)
        grid_verts.append(row)

    bm.verts.ensure_lookup_table()

    for iv in range(nv - 1):
        for iu in range(nu - 1):
            v0 = grid_verts[iv][iu]
            v1 = grid_verts[iv][iu+1]
            v2 = grid_verts[iv+1][iu+1]
            v3 = grid_verts[iv+1][iu]
            bm.faces.new((v0, v1, v2, v3))

    bm.to_mesh(mesh)
    bm.free()

    mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.04
    mod_solid.offset = -1.0

    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2

    mod_mirror = obj.modifiers.new(name="Mirror", type='MIRROR')
    mod_mirror.use_axis[0] = True

    obj.data.materials.append(exoskeleton_mat)

    for poly in obj.data.polygons:
        poly.use_smooth = True

    return obj

def build_head(exoskeleton_mat):
    mesh = bpy.data.meshes.new("Head_Mesh")
    obj = bpy.data.objects.new("Head", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    nu = 10
    nv = 12
    grid_verts = []

    for iv in range(nv):
        v = iv / (nv - 1)
        y = 1.18 + v * 0.65
        w = 0.75 * math.sin((1.0 - v * 0.5) * math.pi * 0.5)
        h = 0.42 * math.sin((1.0 - v * 0.4) * math.pi * 0.5)
        
        row = []
        for iu in range(nu):
            u = iu / (nu - 1)
            x = 0.005 + u * (w - 0.005)
            z = h * math.cos(u * math.pi * 0.5) - 0.08
            p = Vector((x, y, z))
            v_mesh = bm.verts.new(p)
            row.append(v_mesh)
        grid_verts.append(row)

    bm.verts.ensure_lookup_table()

    for iv in range(nv - 1):
        for iu in range(nu - 1):
            v0 = grid_verts[iv][iu]
            v1 = grid_verts[iv][iu+1]
            v2 = grid_verts[iv+1][iu+1]
            v3 = grid_verts[iv+1][iu]
            bm.faces.new((v0, v1, v2, v3))

    bm.to_mesh(mesh)
    bm.free()

    mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.04
    mod_solid.offset = -1.0

    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2

    mod_mirror = obj.modifiers.new(name="Mirror", type='MIRROR')
    mod_mirror.use_axis[0] = True

    obj.data.materials.append(exoskeleton_mat)

    for poly in obj.data.polygons:
        poly.use_smooth = True

    for side in [1, -1]:
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=16, ring_count=12, radius=0.11,
            location=(side * 0.52, 1.48, 0.05)
        )
        eye = bpy.context.active_object
        eye.name = f"Eye_{'R' if side > 0 else 'L'}"
        eye.scale = (0.7, 1.2, 0.8)
        eye.rotation_euler = (0, 0, side * 0.2)
        eye.data.materials.append(exoskeleton_mat)
        for poly in eye.data.polygons:
            poly.use_smooth = True
        eye.parent = obj

    return obj

def build_mandibles(exoskeleton_mat):
    pts_r = [
        (Vector((0.22, 1.70, -0.05)), 0.16),
        (Vector((0.45, 2.10, 0.02)), 0.14),
        (Vector((0.65, 2.60, 0.12)), 0.12),
        (Vector((0.68, 3.10, 0.22)), 0.09),
        (Vector((0.48, 3.60, 0.30)), 0.06),
        (Vector((0.18, 3.95, 0.35)), 0.03),
        (Vector((0.05, 4.05, 0.36)), 0.008),
    ]

    mandible_r = build_tube_mesh("Mandible_R", pts_r, exoskeleton_mat, sides=12)

    teeth_data = [
        (Vector((0.60, 2.70, 0.14)), Vector((0.35, 2.85, 0.16)), 0.06, 0.008),
        (Vector((0.42, 3.70, 0.31)), Vector((0.25, 3.80, 0.33)), 0.04, 0.005),
    ]

    for idx, (t_base, t_tip, r_base, r_tip) in enumerate(teeth_data):
        tooth_pts = [(t_base, r_base), (t_tip, r_tip)]
        tooth_obj = build_tube_mesh(f"Mandible_Tooth_R_{idx}", tooth_pts, exoskeleton_mat, sides=8)
        tooth_obj.parent = mandible_r

    mod_mirror = mandible_r.modifiers.new(name="Mirror", type='MIRROR')
    mod_mirror.use_axis[0] = True

    return mandible_r

def build_antennae(exoskeleton_mat):
    pts = [
        (Vector((0.38, 1.62, 0.00)), 0.035),
        (Vector((0.55, 1.75, 0.05)), 0.030),
        (Vector((0.75, 1.70, 0.02)), 0.025),
        (Vector((0.90, 1.55, -0.05)), 0.022),
        (Vector((1.02, 1.35, -0.15)), 0.020),
        (Vector((1.10, 1.15, -0.25)), 0.035),
        (Vector((1.15, 0.95, -0.32)), 0.045),
        (Vector((1.18, 0.80, -0.38)), 0.015),
    ]
    antenna = build_tube_mesh("Antenna_R", pts, exoskeleton_mat, sides=8)
    mod_m = antenna.modifiers.new(name="Mirror", type='MIRROR')
    mod_m.use_axis[0] = True
    return antenna

def build_leg(name, keypoints, radii, spines, exoskeleton_mat):
    pts_radii = list(zip(keypoints, radii))
    leg_obj = build_tube_mesh(name, pts_radii, exoskeleton_mat, sides=10)

    for idx, (s_base, s_tip, r_base, r_tip) in enumerate(spines):
        s_pts = [(s_base, r_base), (s_tip, r_tip)]
        spine_obj = build_tube_mesh(f"{name}_Spine_{idx}", s_pts, exoskeleton_mat, sides=6)
        spine_obj.parent = leg_obj

    tip_pt = keypoints[-1]
    dir_vec = (keypoints[-1] - keypoints[-2]).normalized()
    claw_pts1 = [(tip_pt, 0.015), (tip_pt + dir_vec * 0.12 + Vector((0.03, 0.04, -0.05)), 0.003)]
    claw_pts2 = [(tip_pt, 0.015), (tip_pt + dir_vec * 0.12 + Vector((-0.03, 0.04, -0.05)), 0.003)]
    c1 = build_tube_mesh(f"{name}_Claw1", claw_pts1, exoskeleton_mat, sides=6)
    c2 = build_tube_mesh(f"{name}_Claw2", claw_pts2, exoskeleton_mat, sides=6)
    c1.parent = leg_obj
    c2.parent = leg_obj

    mod_mirror = leg_obj.modifiers.new(name="Mirror", type='MIRROR')
    mod_mirror.use_axis[0] = True

    return leg_obj

def build_underbelly(exoskeleton_mat):
    mesh = bpy.data.meshes.new("Underbelly_Mesh")
    obj = bpy.data.objects.new("Underbelly", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    nu = 10
    nv = 20
    grid_verts = []

    for iv in range(nv):
        v = iv / (nv - 1)
        y = -2.4 + v * 3.4
        
        if y < 0.2:
            v_ab = (y - (-2.4)) / 2.6
            w = 1.35 * math.sin(v_ab * math.pi)**0.5 if v_ab > 0 else 0.05
        else:
            w = 1.2 - 0.4 * (y - 0.2)
            
        row = []
        for iu in range(nu):
            u = iu / (nu - 1)
            x = 0.005 + u * (w - 0.005)
            z = -0.15 - 0.35 * math.cos(u * math.pi * 0.5)
            
            if y < 0.2:
                segment_ridge = 0.02 * math.cos(y * math.pi * 5.0)
                z += segment_ridge

            p = Vector((x, y, z))
            v_mesh = bm.verts.new(p)
            row.append(v_mesh)
        grid_verts.append(row)

    bm.verts.ensure_lookup_table()

    for iv in range(nv - 1):
        for iu in range(nu - 1):
            v0 = grid_verts[iv][iu]
            v1 = grid_verts[iv][iu+1]
            v2 = grid_verts[iv+1][iu+1]
            v3 = grid_verts[iv+1][iu]
            bm.faces.new((v0, v1, v2, v3))

    bm.to_mesh(mesh)
    bm.free()

    mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.03
    mod_solid.offset = 1.0

    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2

    mod_mirror = obj.modifiers.new(name="Mirror", type='MIRROR')
    mod_mirror.use_axis[0] = True

    obj.data.materials.append(exoskeleton_mat)

    for poly in obj.data.polygons:
        poly.use_smooth = True

    return obj

def generate_beetle():
    clear_scene()

    elytra_mat = create_elytra_material()
    exoskeleton_mat = create_exoskeleton_material()

    root = bpy.data.objects.new("Beetle_Root", None)
    bpy.context.collection.objects.link(root)

    elytra = build_elytra(elytra_mat)
    pronotum = build_pronotum(exoskeleton_mat)
    head = build_head(exoskeleton_mat)
    mandibles = build_mandibles(exoskeleton_mat)
    antennae = build_antennae(exoskeleton_mat)
    underbelly = build_underbelly(exoskeleton_mat)

    elytra.parent = root
    pronotum.parent = root
    underbelly.parent = root
    head.parent = root
    mandibles.parent = head
    antennae.parent = head

    # Leg 1: Front
    pts_leg_f = [
        Vector((0.40, 1.05, -0.22)),
        Vector((0.65, 1.15, -0.15)),
        Vector((1.45, 1.30, 0.10)),
        Vector((2.05, 1.60, -0.50)),
        Vector((2.18, 1.68, -0.65)),
        Vector((2.32, 1.78, -0.80)),
    ]
    radii_leg_f = [0.09, 0.11, 0.08, 0.05, 0.035, 0.015]
    spines_leg_f = [
        (Vector((1.65, 1.40, -0.10)), Vector((1.82, 1.48, -0.05)), 0.03, 0.005),
        (Vector((1.85, 1.50, -0.30)), Vector((2.02, 1.58, -0.25)), 0.025, 0.005),
    ]
    leg_f = build_leg("Leg_Front", pts_leg_f, radii_leg_f, spines_leg_f, exoskeleton_mat)
    leg_f.parent = root

    # Leg 2: Middle
    pts_leg_m = [
        Vector((0.48, 0.15, -0.25)),
        Vector((0.75, 0.12, -0.20)),
        Vector((1.65, 0.00, 0.05)),
        Vector((2.25, -0.30, -0.55)),
        Vector((2.40, -0.42, -0.70)),
        Vector((2.55, -0.55, -0.85)),
    ]
    radii_leg_m = [0.09, 0.115, 0.08, 0.05, 0.035, 0.015]
    spines_leg_m = [
        (Vector((1.85, -0.10, -0.15)), Vector((2.02, -0.18, -0.10)), 0.03, 0.005),
        (Vector((2.05, -0.20, -0.35)), Vector((2.22, -0.28, -0.30)), 0.025, 0.005),
    ]
    leg_m = build_leg("Leg_Mid", pts_leg_m, radii_leg_m, spines_leg_m, exoskeleton_mat)
    leg_m.parent = root

    # Leg 3: Hind
    pts_leg_h = [
        Vector((0.45, -0.75, -0.25)),
        Vector((0.72, -0.85, -0.20)),
        Vector((1.55, -1.35, -0.05)),
        Vector((2.15, -2.00, -0.60)),
        Vector((2.30, -2.20, -0.75)),
        Vector((2.45, -2.40, -0.90)),
    ]
    radii_leg_h = [0.09, 0.12, 0.08, 0.05, 0.035, 0.015]
    spines_leg_h = [
        (Vector((1.75, -1.55, -0.22)), Vector((1.92, -1.70, -0.18)), 0.03, 0.005),
        (Vector((1.95, -1.78, -0.42)), Vector((2.12, -1.93, -0.38)), 0.025, 0.005),
    ]
    leg_h = build_leg("Leg_Hind", pts_leg_h, radii_leg_h, spines_leg_h, exoskeleton_mat)
    leg_h.parent = root

generate_beetle()