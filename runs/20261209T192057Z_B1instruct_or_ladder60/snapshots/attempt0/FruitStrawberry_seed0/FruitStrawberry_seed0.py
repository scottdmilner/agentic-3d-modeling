import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Quaternion, kdtree

# ==========================================================
# 1. CLEAR SCENE
# ==========================================================
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for block in bpy.data.meshes:
    bpy.data.meshes.remove(block)
for block in bpy.data.materials:
    bpy.data.materials.remove(block)

# Set random seed for organic consistency
random.seed(101)

# ==========================================================
# 2. SHAPE FUNCTION FOR STRAWBERRY BODY
# ==========================================================
def get_strawberry_shape(x, y, z):
    """
    Transforms unit sphere coordinates (x, y, z) where z in [-1, 1]
    into a classic conical-rounded strawberry profile.
    """
    h = (z + 1.0) / 2.0  # 0.0 at bottom tip, 1.0 at top stem socket
    
    # Radius profile: max width around h = 0.72 (shoulder)
    if h <= 0.72:
        t = h / 0.72
        r_factor = math.sin(0.5 * math.pi * (t ** 0.75))
    else:
        t = (h - 0.72) / 0.28
        r_factor = 1.0 - 0.65 * (t ** 1.8)
        
    R_max = 0.92
    r = max(0.02, r_factor * R_max)
    
    # Height mapping
    z_out = (h - 0.45) * 2.2
    
    # Top socket indentation (where calyx connects)
    if h > 0.85:
        t_top = (h - 0.85) / 0.15
        z_out -= 0.18 * (t_top ** 2)
        
    # Organic asymmetry
    angle = math.atan2(y, x)
    asym = 1.0 + 0.022 * math.sin(3 * angle + z * 2) + 0.012 * math.cos(5 * angle)
    r *= asym
    
    xy_len = math.hypot(x, y)
    if xy_len > 1e-6:
        nx = (x / xy_len) * r
        ny = (y / xy_len) * r
    else:
        nx, ny = 0.0, 0.0
        
    return nx, ny, z_out

# ==========================================================
# 3. CONSTRUCT STRAWBERRY BODY MESH
# ==========================================================
bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, 0, 0))
fruit_obj = bpy.context.active_object
fruit_obj.name = "Strawberry_Body"

# Subdivide cube to create uniform quad sphere cage
mod_subsurf_init = fruit_obj.modifiers.new(name="Subsurf_Init", type='SUBSURF')
mod_subsurf_init.levels = 4
mod_subsurf_init.render_levels = 4
bpy.ops.object.modifier_apply(modifier="Subsurf_Init")

mesh = fruit_obj.data
bm = bmesh.new()
bm.from_mesh(mesh)

# Map vertices to strawberry silhouette
for v in bm.verts:
    co_norm = v.co.normalized()
    nx, ny, nz = get_strawberry_shape(co_norm.x, co_norm.y, co_norm.z)
    v.co = Vector((nx, ny, nz))

bm.to_mesh(mesh)
bm.free()

# ==========================================================
# 4. SEED DISTRIBUTION & SURFACE DIMPLES
# ==========================================================
N_seeds = 320
seed_data = []  # Stores (position, normal)

for i in range(N_seeds):
    t_val = i / float(N_seeds - 1)
    h = 0.06 + 0.82 * t_val  # Distribute along body height
    
    # Golden angle spiral
    phi = i * 2.39996323
    
    z_unit = h * 2.0 - 1.0
    x_unit = math.cos(phi)
    y_unit = math.sin(phi)
    
    sx, sy, sz = get_strawberry_shape(x_unit, y_unit, z_unit)
    pos = Vector((sx, sy, sz))
    
    # Compute local surface normal
    eps = 0.008
    sx_dx, sy_dx, sz_dx = get_strawberry_shape(x_unit + eps, y_unit, z_unit)
    sx_dz, sy_dz, sz_dz = get_strawberry_shape(x_unit, y_unit + eps, z_unit)
    
    tang_x = Vector((sx_dx - sx, sy_dx - sy, sz_dx - sz))
    tang_z = Vector((sx_dz - sx, sy_dz - sy, sz_dz - sz))
    norm = tang_x.cross(tang_z)
    if norm.length > 1e-6:
        norm.normalize()
    else:
        norm = Vector((sx, sy, 0)).normalized()
        
    seed_data.append((pos, norm))

# Build KDTree for dimple deformation
kd = kdtree.KDTree(len(seed_data))
for i, (spos, snorm) in enumerate(seed_data):
    kd.insert(spos, i)
kd.balance()

bm = bmesh.new()
bm.from_mesh(mesh)
bm.normal_update()

R_dimple = 0.058
dimple_depth = 0.022

for v in bm.verts:
    spos, index, dist = kd.find(v.co)
    if dist < R_dimple:
        w = math.cos((math.pi * dist) / (2.0 * R_dimple)) ** 2
        v.co -= v.normal * (w * dimple_depth)

bm.to_mesh(mesh)
bm.free()

# Final smooth subdivision for the fruit body
mod_subsurf_final = fruit_obj.modifiers.new(name="Subsurf_Smooth", type='SUBSURF')
mod_subsurf_final.levels = 2
mod_subsurf_final.render_levels = 2

for poly in fruit_obj.data.polygons:
    poly.use_smooth = True

# ==========================================================
# 5. GENERATE SEED ACHENES
# ==========================================================
# Build base quad seed geometry
bm_seed = bmesh.new()
bmesh.ops.create_cube(bm_seed, size=1.0)
bmesh.ops.subdivide(bm_seed, verts=bm_seed.verts, edges=bm_seed.edges, faces=bm_seed.faces, cuts=1)

seed_base_verts = []
for v in bm_seed.verts:
    x, y, z = v.co.x, v.co.y, v.co.z
    # Shape into teardrop seed
    taper = 1.0 - 0.55 * (z + 0.5)
    x *= taper * 0.022
    y *= 0.016
    z = z * 0.038
    y += 0.003 * math.sin((z / 0.038 + 0.5) * math.pi)
    v.co = Vector((x, y, z))
    seed_base_verts.append(v.co.copy())

seed_base_faces = [[v.id for v in f.verts] for f in bm_seed.faces]
bm_seed.free()

# Combine all seeds into one mesh
seeds_mesh_data = bpy.data.meshes.new("Strawberry_Seeds_Data")
seeds_obj = bpy.data.objects.new("Strawberry_Seeds", seeds_mesh_data)
bpy.context.collection.objects.link(seeds_obj)

combined_seeds_bm = bmesh.new()

for spos, snorm in seed_data:
    up_target = Vector((0, 0, 1))
    tangent = (up_target - snorm * up_target.dot(snorm))
    if tangent.length > 1e-5:
        tangent.normalize()
    else:
        tangent = Vector((0, 1, 0))
    binormal = snorm.cross(tangent).normalized()
    
    # Rotation alignment
    rot_mat = Matrix((
        (binormal.x, snorm.x, tangent.x),
        (binormal.y, snorm.y, tangent.y),
        (binormal.z, snorm.z, tangent.z)
    )).to_4x4()
    
    # Place inside dimple protruding outward
    seed_origin = spos - snorm * 0.004
    trans_mat = Matrix.Translation(seed_origin) @ rot_mat
    
    new_verts = [combined_seeds_bm.verts.new(trans_mat @ v) for v in seed_base_verts]
    for f_indices in seed_base_faces:
        try:
            combined_seeds_bm.faces.new([new_verts[idx] for idx in f_indices])
        except ValueError:
            pass

combined_seeds_bm.to_mesh(seeds_mesh_data)
combined_seeds_bm.free()

for poly in seeds_obj.data.polygons:
    poly.use_smooth = True

# ==========================================================
# 6. CALYX (SEPALS / LEAVES)
# ==========================================================
calyx_mesh_data = bpy.data.meshes.new("Strawberry_Calyx_Data")
calyx_obj = bpy.data.objects.new("Strawberry_Calyx", calyx_mesh_data)
bpy.context.collection.objects.link(calyx_obj)

calyx_bm = bmesh.new()
N_sepals = 10

for i in range(N_sepals):
    is_primary = (i % 2 == 0)
    base_angle = (i / float(N_sepals)) * 2.0 * math.pi + random.uniform(-0.04, 0.04)
    
    sepal_len = 0.52 if is_primary else 0.38
    sepal_len *= random.uniform(0.92, 1.08)
    
    max_w = 0.18 if is_primary else 0.13
    max_w *= random.uniform(0.9, 1.1)
    
    r_dir = Vector((math.cos(base_angle), math.sin(base_angle), 0.0))
    w_dir = Vector((-math.sin(base_angle), math.cos(base_angle), 0.0))
    
    N_u, N_v = 8, 4
    grid_verts = []
    
    for ju in range(N_u + 1):
        u = ju / float(N_u)
        
        if u < 0.35:
            w_factor = 0.3 + 0.7 * (u / 0.35)
        else:
            w_factor = (1.0 - (u - 0.35) / 0.65) ** 1.2
            
        w_curr = max_w * max(0.02, w_factor)
        r_dist = 0.05 + u * sepal_len
        
        # Arching leaf curve
        z_curr = 1.01 + 0.04 * math.sin(u * math.pi * 0.8) - 0.26 * (u ** 1.8)
        
        row_verts = []
        for iv in range(N_v + 1):
            v_stat = (iv / float(N_v)) - 0.5
            
            pos = r_dir * r_dist + w_dir * (v_stat * w_curr)
            pos.z = z_curr
            
            # Subtle edge crinkling and curling
            crinkle = 0.014 * math.sin(u * math.pi * 4.0) * (abs(v_stat) * 2.0)
            pos.z += crinkle - 0.02 * ((v_stat * 2.0) ** 2) * u
            
            v_bm = calyx_bm.verts.new(pos)
            row_verts.append(v_bm)
            
        grid_verts.append(row_verts)
        
    for ju in range(N_u):
        for iv in range(N_v):
            v1 = grid_verts[ju][iv]
            v2 = grid_verts[ju][iv+1]
            v3 = grid_verts[ju+1][iv+1]
            v4 = grid_verts[ju+1][iv]
            calyx_bm.faces.new([v1, v2, v3, v4])

calyx_bm.to_mesh(calyx_mesh_data)
calyx_bm.free()

mod_sol = calyx_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_sol.thickness = 0.012
mod_sol.offset = 0.0

mod_sub_calyx = calyx_obj.modifiers.new(name="Subsurf", type='SUBSURF')
mod_sub_calyx.levels = 2
mod_sub_calyx.render_levels = 2

for poly in calyx_obj.data.polygons:
    poly.use_smooth = True

# ==========================================================
# 7. CENTRAL STEM
# ==========================================================
stem_mesh_data = bpy.data.meshes.new("Strawberry_Stem_Data")
stem_obj = bpy.data.objects.new("Strawberry_Stem", stem_mesh_data)
bpy.context.collection.objects.link(stem_obj)

stem_bm = bmesh.new()

N_rings = 12
N_sides = 12

stem_height = 0.48
r_base = 0.062
r_mid = 0.040
r_top = 0.046

ring_verts = []

for i in range(N_rings + 1):
    t = i / float(N_rings)
    z = 1.00 + t * stem_height
    
    # Natural curvature
    x = 0.05 * (t ** 1.5)
    y = 0.02 * math.sin(t * math.pi)
    
    r = r_base - (r_base - r_mid) * (t / 0.2) if t < 0.2 else r_mid + (r_top - r_mid) * ((t - 0.2) / 0.8)
    center = Vector((x, y, z))
    
    row = []
    for j in range(N_sides):
        angle = (j / float(N_sides)) * 2.0 * math.pi
        px = center.x + r * math.cos(angle)
        py = center.y + r * math.sin(angle)
        pz = center.z
        v = stem_bm.verts.new(Vector((px, py, pz)))
        row.append(v)
    ring_verts.append(row)

for i in range(N_rings):
    for j in range(N_sides):
        j_next = (j + 1) % N_sides
        v1 = ring_verts[i][j]
        v2 = ring_verts[i][j_next]
        v3 = ring_verts[i+1][j_next]
        v4 = ring_verts[i+1][j]
        stem_bm.faces.new([v1, v2, v3, v4])

# Cap stem top with clean inset
top_ring = ring_verts[-1]
center_top = Vector((0.05, 0.02 * math.sin(math.pi), 1.00 + stem_height - 0.015))
inner_ring = []

for j in range(N_sides):
    angle = (j / float(N_sides)) * 2.0 * math.pi
    px = center_top.x + (r_top * 0.45) * math.cos(angle)
    py = center_top.y + (r_top * 0.45) * math.sin(angle)
    pz = center_top.z
    v = stem_bm.verts.new(Vector((px, py, pz)))
    inner_ring.append(v)

for j in range(N_sides):
    j_next = (j + 1) % N_sides
    v1 = top_ring[j]
    v2 = top_ring[j_next]
    v3 = inner_ring[j_next]
    v4 = inner_ring[j]
    stem_bm.faces.new([v1, v2, v3, v4])

bmesh.ops.edgeloop_fill(stem_bm, edges=[e for e in stem_bm.edges if all(v in inner_ring for v in e.verts)])

stem_bm.to_mesh(stem_mesh_data)
stem_bm.free()

mod_stem_sub = stem_obj.modifiers.new(name="Subsurf", type='SUBSURF')
mod_stem_sub.levels = 2
mod_stem_sub.render_levels = 2

for poly in stem_obj.data.polygons:
    poly.use_smooth = True

# ==========================================================
# 8. PROCEDURAL MATERIALS & SHADERS
# ==========================================================
def create_fruit_shader():
    mat = bpy.data.materials.new(name="Mat_Strawberry_Fruit")
    mat.use_nodes = True
    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()
    
    output = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    
    geom = nodes.new('ShaderNodeNewGeometry')
    sep = nodes.new('ShaderNodeSeparateXYZ')
    links.new(geom.outputs['Position'], sep.inputs['Vector'])
    
    # Vertical gradient (Salmon red to deep strawberry red)
    ramp_base = nodes.new('ShaderNodeValToRGB')
    ramp_base.color_ramp.elements[0].position = 0.05
    ramp_base.color_ramp.elements[0].color = (0.95, 0.20, 0.16, 1.0)
    ramp_base.color_ramp.elements[1].position = 0.85
    ramp_base.color_ramp.elements[1].color = (0.78, 0.06, 0.09, 1.0)
    links.new(sep.outputs['Z'], ramp_base.inputs['Fac'])
    
    # Mottled brown-orange noise patches near stem
    noise = nodes.new('ShaderNodeNoiseTexture')
    noise.inputs['Scale'].default_value = 16.0
    noise.inputs['Detail'].default_value = 3.0
    
    ramp_mottle = nodes.new('ShaderNodeValToRGB')
    ramp_mottle.color_ramp.elements[0].position = 0.35
    ramp_mottle.color_ramp.elements[0].color = (0.78, 0.08, 0.10, 1.0)
    ramp_mottle.color_ramp.elements[1].position = 0.70
    ramp_mottle.color_ramp.elements[1].color = (0.72, 0.38, 0.14, 1.0)
    links.new(noise.outputs['Factor'], ramp_mottle.inputs['Fac'])
    
    # Height mask for stem mottling
    map_range = nodes.new('ShaderNodeMapRange')
    map_range.inputs['From Min'].default_value = 0.3
    map_range.inputs['From Max'].default_value = 0.95
    map_range.inputs['To Min'].default_value = 0.0
    map_range.inputs['To Max'].default_value = 0.60
    links.new(sep.outputs['Z'], map_range.inputs['Value'])
    
    mix = nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    links.new(map_range.outputs['Result'], mix.inputs['Factor'])
    links.new(ramp_base.outputs['Color'], mix.inputs['A'])
    links.new(ramp_mottle.outputs['Color'], mix.inputs['B'])
    
    links.new(mix.outputs['Result'], bsdf.inputs['Base Color'])
    
    # Principled BSDF surface properties
    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.16
    if 'Specular IOR Level' in bsdf.inputs:
        bsdf.inputs['Specular IOR Level'].default_value = 0.65
    elif 'Specular' in bsdf.inputs:
        bsdf.inputs['Specular'].default_value = 0.65
        
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.25
    elif 'Subsurface' in bsdf.inputs:
        bsdf.inputs['Subsurface'].default_value = 0.25
        
    if 'Subsurface Color' in bsdf.inputs:
        bsdf.inputs['Subsurface Color'].default_value = (0.95, 0.18, 0.12, 1.0)
        
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat

def create_basic_shader(name, color, roughness=0.4, specular=0.5, sss=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    output = nodes.new('ShaderNodeOutputMaterial')
    mat.node_tree.links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    
    bsdf.inputs['Base Color'].default_value = color
    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = roughness
    if 'Specular IOR Level' in bsdf.inputs:
        bsdf.inputs['Specular IOR Level'].default_value = specular
    elif 'Specular' in bsdf.inputs:
        bsdf.inputs['Specular'].default_value = specular
        
    if sss > 0.0:
        if 'Subsurface Weight' in bsdf.inputs:
            bsdf.inputs['Subsurface Weight'].default_value = sss
        elif 'Subsurface' in bsdf.inputs:
            bsdf.inputs['Subsurface'].default_value = sss
            
    return mat

mat_fruit = create_fruit_shader()
mat_seed = create_basic_shader("Mat_Strawberry_Seed", (0.96, 0.90, 0.68, 1.0), roughness=0.35, specular=0.4)
mat_calyx = create_basic_shader("Mat_Strawberry_Calyx", (0.22, 0.58, 0.12, 1.0), roughness=0.45, specular=0.3, sss=0.15)

fruit_obj.data.materials.append(mat_fruit)
seeds_obj.data.materials.append(mat_seed)
calyx_obj.data.materials.append(mat_calyx)
stem_obj.data.materials.append(mat_calyx)

# ==========================================================
# 9. SCENE ORGANIZATION & PARENTING
# ==========================================================
seeds_obj.parent = fruit_obj
calyx_obj.parent = fruit_obj
stem_obj.parent = fruit_obj

bpy.ops.object.select_all(action='DESELECT')
fruit_obj.select_set(True)
bpy.context.view_layer.objects.active = fruit_obj
