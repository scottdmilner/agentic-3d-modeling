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
        if t.length < 1e-5:
            t = Vector((0, 0, 1))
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

def create_sphere_joint(name, location, radius, mat, scale=(1.0, 1.0, 1.0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=radius, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(mat)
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
        w = 0.05 + 1.55 * w_factor
        
        # Flatter height profile (~35-40% lower than spherical original)
        h_factor = math.sin(v * math.pi * 0.85 + 0.15)
        h = 0.06 + 0.36 * max(0.0, h_factor)
        
        row = []
        for iu in range(nu):
            u = iu / (nu - 1)
            x = 0.012 + u * (w - 0.012)
            z_arch = max(0.0, 1.0 - u**2.4)
            z = (h * z_arch) - 0.06 * (u**4)
            groove = 0.008 * math.sin(u * math.pi * 10)**2 * (1.0 - 0.5 * u)
            z -= groove

            if v < 0.15:
                z -= (0.15 - v) * 0.5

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
        w = 1.48 - 0.35 * (v**1.5)
        h = 0.42 - 0.10 * v
        
        row = []
        for iu in range(nu):
            u = iu / (nu - 1)
            x = 0.008 + u * (w - 0.008)
            arch = math.cos(u * math.pi * 0.5)**1.3
            z = h * arch - 0.03
            
            if v < 0.15:
                z -= (0.15 - v) * 0.2
            if v > 0.85 and u < 0.4:
                z -= (v - 0.85) * 0.3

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
        h = 0.35 * math.sin((1.0 - v * 0.4) * math.pi * 0.5)
        
        row = []
        for iu in range(nu):
            u = iu / (nu - 1)
            x = 0.005 + u * (w - 0.005)
            z = h * math.cos(u * math.pi * 0.5) - 0.05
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

def build_articulated_leg(name, hip_pos, knee_pos, ankle_pos, tarsus_pts, spines, exoskeleton_mat):
    """Builds an articulated leg with distinct femur, knee joint, tibia, ankle joint, tarsal segments & claws."""
    leg_container = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(leg_container)

    # 1. Coxa / Trochanter (Hip connection)
    coxa_end = hip_pos + (knee_pos - hip_pos) * 0.15
    coxa_pts = [(hip_pos, 0.11), (coxa_end, 0.12)]
    coxa_obj = build_tube_mesh(f"{name}_Coxa", coxa_pts, exoskeleton_mat, sides=10)
    coxa_obj.parent = leg_container

    # 2. Femur (Upper leg segment)
    femur_start = coxa_end
    femur_mid = hip_pos + (knee_pos - hip_pos) * 0.55 + Vector((0, 0, 0.05))
    femur_end = knee_pos
    femur_pts = [(femur_start, 0.11), (femur_mid, 0.13), (femur_end, 0.09)]
    femur_obj = build_tube_mesh(f"{name}_Femur", femur_pts, exoskeleton_mat, sides=10)
    femur_obj.parent = leg_container

    # Knee Joint Sphere
    knee_joint = create_sphere_joint(f"{name}_KneeJoint", knee_pos, 0.10, exoskeleton_mat)
    knee_joint.parent = leg_container

    # 3. Tibia (Lower leg segment with distinct sharp angle at knee)
    tibia_mid = knee_pos + (ankle_pos - knee_pos) * 0.5
    tibia_pts = [(knee_pos, 0.085), (tibia_mid, 0.075), (ankle_pos, 0.05)]
    tibia_obj = build_tube_mesh(f"{name}_Tibia", tibia_pts, exoskeleton_mat, sides=10)
    tibia_obj.parent = leg_container

    # Spines along Tibia
    for idx, (s_base, s_tip, r_b, r_t) in enumerate(spines):
        spine_pts = [(s_base, r_b), (s_tip, r_t)]
        spine_obj = build_tube_mesh(f"{name}_Spine_{idx}", spine_pts, exoskeleton_mat, sides=6)
        spine_obj.parent = leg_container

    # Ankle Joint Sphere
    ankle_joint = create_sphere_joint(f"{name}_AnkleJoint", ankle_pos, 0.06, exoskeleton_mat)
    ankle_joint.parent = leg_container

    # 4. Tarsus (Articulated sub-segments / tarsomeres)
    all_tars_pts = [ankle_pos] + tarsus_pts
    for i in range(len(all_tars_pts) - 1):
        p0 = all_tars_pts[i]
        p1 = all_tars_pts[i+1]
        r_start = 0.045 - i * 0.007
        r_end = 0.038 - i * 0.007
        # Flared notch segment for distinct articulation visibility
        tars_segment_pts = [(p0, r_start), (p0 + (p1 - p0) * 0.85, r_end * 1.15), (p1, r_end)]
        seg_obj = build_tube_mesh(f"{name}_Tarsomere_{i+1}", tars_segment_pts, exoskeleton_mat, sides=8)
        seg_obj.parent = leg_container

    # 5. Distal Claws
    tip_pt = tarsus_pts[-1]
    prev_pt = tarsus_pts[-2] if len(tarsus_pts) > 1 else ankle_pos
    tars_dir = (tip_pt - prev_pt).normalized()
    
    claw1_pts = [(tip_pt, 0.018), (tip_pt + tars_dir * 0.14 + Vector((0.04, 0.03, -0.06)), 0.003)]
    claw2_pts = [(tip_pt, 0.018), (tip_pt + tars_dir * 0.14 + Vector((-0.04, 0.03, -0.06)), 0.003)]
    c1 = build_tube_mesh(f"{name}_Claw1", claw1_pts, exoskeleton_mat, sides=6)
    c2 = build_tube_mesh(f"{name}_Claw2", claw2_pts, exoskeleton_mat, sides=6)
    c1.parent = leg_container
    c2.parent = leg_container

    # Mirror all leg elements across X axis
    for child in leg_container.children:
        mod_m = child.modifiers.new(name="Mirror", type='MIRROR')
        mod_m.use_axis[0] = True

    return leg_container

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
    hip_f = Vector((0.40, 1.05, -0.22))
    knee_f = Vector((1.45, 1.30, 0.10))
    ankle_f = Vector((2.05, 1.60, -0.45))
    tarsus_f = [
        Vector((2.15, 1.66, -0.55)),
        Vector((2.23, 1.72, -0.65)),
        Vector((2.30, 1.77, -0.74)),
        Vector((2.36, 1.82, -0.82)),
    ]
    spines_f = [
        (Vector((1.65, 1.40, -0.10)), Vector((1.82, 1.48, -0.05)), 0.03, 0.005),
        (Vector((1.85, 1.50, -0.30)), Vector((2.02, 1.58, -0.25)), 0.025, 0.005),
    ]
    leg_f = build_articulated_leg("Leg_Front", hip_f, knee_f, ankle_f, tarsus_f, spines_f, exoskeleton_mat)
    leg_f.parent = root

    # Leg 2: Middle
    hip_m = Vector((0.48, 0.15, -0.25))
    knee_m = Vector((1.65, 0.00, 0.05))
    ankle_m = Vector((2.25, -0.30, -0.50))
    tarsus_m = [
        Vector((2.36, -0.40, -0.60)),
        Vector((2.45, -0.48, -0.70)),
        Vector((2.53, -0.55, -0.79)),
        Vector((2.60, -0.61, -0.87)),
    ]
    spines_m = [
        (Vector((1.85, -0.10, -0.15)), Vector((2.02, -0.18, -0.10)), 0.03, 0.005),
        (Vector((2.05, -0.20, -0.35)), Vector((2.22, -0.28, -0.30)), 0.025, 0.005),
    ]
    leg_m = build_articulated_leg("Leg_Mid", hip_m, knee_m, ankle_m, tarsus_m, spines_m, exoskeleton_mat)
    leg_m.parent = root

    # Leg 3: Hind
    hip_h = Vector((0.45, -0.75, -0.25))
    knee_h = Vector((1.55, -1.35, -0.05))
    ankle_h = Vector((2.15, -2.00, -0.55))
    tarsus_h = [
        Vector((2.26, -2.15, -0.66)),
        Vector((2.35, -2.28, -0.76)),
        Vector((2.43, -2.39, -0.85)),
        Vector((2.50, -2.48, -0.93)),
    ]
    spines_h = [
        (Vector((1.75, -1.55, -0.22)), Vector((1.92, -1.70, -0.18)), 0.03, 0.005),
        (Vector((1.95, -1.78, -0.42)), Vector((2.12, -1.93, -0.38)), 0.025, 0.005),
    ]
    leg_h = build_articulated_leg("Leg_Hind", hip_h, knee_h, ankle_h, tarsus_h, spines_h, exoskeleton_mat)
    leg_h.parent = root

generate_beetle()