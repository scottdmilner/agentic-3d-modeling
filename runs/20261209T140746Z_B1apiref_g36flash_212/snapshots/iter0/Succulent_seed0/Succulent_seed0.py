import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# 1. Clear scene safely
if bpy.context.object:
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for item in [bpy.data.objects, bpy.data.meshes, bpy.data.materials]:
    for obj in list(item):
        item.remove(obj)

bpy.context.scene.cursor.location = (0, 0, 0)

# 2. Create BMesh container for the succulent
bm = bmesh.new()

def add_succulent_leaf(bm, matrix, length, width, thickness, curve, tip_curl, seed_val):
    nu = 18  # Resolution along length
    nv = 14  # Resolution around cross section
    
    verts_grid = []
    
    for i in range(nu):
        u = i / (nu - 1)
        
        # Width & thickness profile along leaf length
        if u < 0.55:
            w_factor = 0.22 + 0.78 * (math.sin((u / 0.55) * (math.pi / 2.0)) ** 0.85)
            t_factor = 0.35 + 0.65 * (math.sin((u / 0.55) * (math.pi / 2.0)) ** 0.75)
        else:
            rel = (u - 0.55) / 0.45
            w_factor = 1.0 * (math.cos(rel * (math.pi / 2.0)) ** 0.95)
            t_factor = 1.0 * (math.cos(rel * (math.pi / 2.0)) ** 0.85)
            
        cur_w = width * max(0.015, w_factor)
        cur_t_top = thickness * max(0.015, t_factor) * 0.72
        cur_t_bot = thickness * max(0.015, t_factor) * 1.15
        
        # Curve along local leaf Z axis
        z = u * length
        y_bend = - curve * (u ** 1.6) * length + tip_curl * (max(0.0, u - 0.5) ** 2.2) * length
        
        ring_verts = []
        for j in range(nv):
            angle = j * (2.0 * math.pi / nv)
            sin_a = math.sin(angle)
            cos_a = math.cos(angle)
            
            x = sin_a * (cur_w * 0.5)
            
            if cos_a >= 0:
                # Upper surface: subtle central longitudinal depression
                channel = 1.0 - 0.14 * (cos_a ** 2) * (1.0 - sin_a ** 2)
                y = cos_a * cur_t_top * channel
            else:
                # Lower surface: rounded fleshy keel
                keel = 1.0 + 0.12 * (cos_a ** 2)
                y = cos_a * cur_t_bot * keel
                
            # Organic micro surface noise
            noise = 0.0025 * length * math.sin(u * 28.0 + angle * 4.0 + seed_val)
            x += noise * sin_a
            y += noise * cos_a
            
            pt_local = Vector((x, y + y_bend, z))
            pt_world = matrix @ pt_local
            bv = bm.verts.new(pt_world)
            ring_verts.append(bv)
            
        verts_grid.append(ring_verts)
        
    # Apex tip vertex (mucro point)
    tip_z = length * 1.025
    tip_y = - curve * length + tip_curl * (0.5 ** 2.2) * length + 0.012 * length
    tip_pt_world = matrix @ Vector((0.0, tip_y, tip_z))
    tip_vert = bm.verts.new(tip_pt_world)
    
    # Base center vertex for clean cap
    base_pt_world = matrix @ Vector((0.0, 0.0, 0.0))
    base_vert = bm.verts.new(base_pt_world)
    
    # Quad faces connecting rings
    for i in range(nu - 2):
        r1 = verts_grid[i]
        r2 = verts_grid[i + 1]
        for j in range(nv):
            jn = (j + 1) % nv
            bm.faces.new([r1[j], r2[j], r2[jn], r1[jn]])
            
    # Triangle fan connecting last ring to sharp tip point
    r_last = verts_grid[nu - 2]
    for j in range(nv):
        jn = (j + 1) % nv
        bm.faces.new([r_last[j], tip_vert, r_last[jn]])
        
    # Cap base ring
    r_base = verts_grid[0]
    for j in range(nv):
        jn = (j + 1) % nv
        bm.faces.new([base_vert, r_base[jn], r_base[j]])

# 3. Generate Rosette Leaves via Golden Angle Spiral Phyllotaxis
random.seed(42)

total_leaves = 58
golden_angle = 2.39996323  # ~137.50776 degrees in radians

max_radius = 1.15
min_radius = 0.04

for k in range(total_leaves):
    t = k / (total_leaves - 1.0)  # 0.0 (outermost) to 1.0 (innermost)
    
    heading = k * golden_angle + random.uniform(-0.035, 0.035)
    
    # Distance from core
    r = max_radius * ((1.0 - t) ** 0.72) + min_radius + random.uniform(-0.012, 0.012)
    r = max(0.02, r)
    
    # Base height offset
    z_attach = 0.26 * (1.0 - ((1.0 - t) ** 1.8)) + random.uniform(-0.006, 0.006)
    
    # Petal dimensions
    l_max, w_max, th_max = 1.05, 0.48, 0.21
    
    leaf_len = l_max * (0.15 + 0.85 * ((1.0 - t) ** 0.85)) * random.uniform(0.96, 1.04)
    leaf_wid = w_max * (0.16 + 0.84 * ((1.0 - t) ** 0.75)) * random.uniform(0.96, 1.04)
    leaf_th  = th_max * (0.20 + 0.80 * ((1.0 - t) ** 0.60)) * random.uniform(0.96, 1.04)
    
    # Elevation tilt angle: outer leaves point nearly horizontal (~76 deg), inner leaves vertical (~8 deg)
    tilt_deg = 76.0 - 68.0 * (t ** 1.25) + random.uniform(-2.0, 2.0)
    tilt_rad = math.radians(max(4.0, tilt_deg))
    
    # Curvature parameters
    curve = 0.18 * (1.0 - 0.5 * t)
    tip_curl = 0.12 * (1.0 - 0.4 * t)
    
    # Transformation matrix for leaf placement
    pos_x = r * math.cos(heading)
    pos_y = r * math.sin(heading)
    pos_z = z_attach
    
    loc = Vector((pos_x, pos_y, pos_z))
    rot_z = Matrix.Rotation(heading, 4, 'Z')
    rot_x = Matrix.Rotation(tilt_rad, 4, 'X')
    
    matrix = Matrix.Translation(loc) @ rot_z @ rot_x
    
    add_succulent_leaf(bm, matrix, leaf_len, leaf_wid, leaf_th, curve, tip_curl, seed_val=k * 1.7)

# 4. Central Filaments / Emerging Core Buds
num_filaments = 16
for i in range(num_filaments):
    t_fil = i / num_filaments
    heading = i * golden_angle + random.uniform(-0.04, 0.04)
    r = 0.01 + 0.035 * (1.0 - t_fil)
    z_attach = 0.25 + 0.03 * t_fil
    
    fil_len = 0.14 + 0.10 * (1.0 - t_fil)
    fil_wid = 0.05 + 0.04 * (1.0 - t_fil)
    fil_th  = 0.035 + 0.03 * (1.0 - t_fil)
    
    tilt_rad = math.radians(4.0 + 8.0 * t_fil + random.uniform(-1.5, 1.5))
    
    pos_x = r * math.cos(heading)
    pos_y = r * math.sin(heading)
    pos_z = z_attach
    
    loc = Vector((pos_x, pos_y, pos_z))
    rot_z = Matrix.Rotation(heading, 4, 'Z')
    rot_x = Matrix.Rotation(tilt_rad, 4, 'X')
    
    matrix = Matrix.Translation(loc) @ rot_z @ rot_x
    
    add_succulent_leaf(bm, matrix, fil_len, fil_wid, fil_th, curve=0.04, tip_curl=0.02, seed_val=100.0 + i)

# 5. Core Stem Base
stem_segments = 16
stem_rings = 6
stem_r_top = 0.18
stem_r_bot = 0.08
z_bot = -0.12
z_top = 0.22

stem_ring_verts = []
for i in range(stem_rings):
    u = i / (stem_rings - 1)
    z = z_bot + u * (z_top - z_bot)
    r = stem_r_bot + (stem_r_top - stem_r_bot) * math.sqrt(u)
    
    ring = []
    for j in range(stem_segments):
        a = j * (2.0 * math.pi / stem_segments)
        x = r * math.cos(a)
        y = r * math.sin(a)
        v = bm.verts.new(Vector((x, y, z)))
        ring.append(v)
    stem_ring_verts.append(ring)

for i in range(stem_rings - 1):
    r1 = stem_ring_verts[i]
    r2 = stem_ring_verts[i + 1]
    for j in range(stem_segments):
        jn = (j + 1) % stem_segments
        bm.faces.new([r1[j], r2[j], r2[jn], r1[jn]])

bot_center = bm.verts.new(Vector((0.0, 0.0, z_bot - 0.02)))
r_bot = stem_ring_verts[0]
for j in range(stem_segments):
    jn = (j + 1) % stem_segments
    bm.faces.new([bot_center, r_bot[jn], r_bot[j]])

# 6. Finalize Mesh & Object
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

mesh = bpy.data.meshes.new("SucculentMesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("SucculentPlant", mesh)
bpy.context.collection.objects.link(obj)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# Set smooth shading
for f in mesh.polygons:
    f.use_smooth = True

# Add Subdivision Surface Modifier
subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 2

# 7. Material Setup (Soft Pale Pink with Fleshy Subsurface Detail)
mat = bpy.data.materials.new(name="Succulent_PalePink")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

output = nodes.new('ShaderNodeOutputMaterial')
principled = nodes.new('ShaderNodeBsdfPrincipled')
principled.location = (200, 0)
links.new(principled.outputs['BSDF'], output.inputs['Surface'])

# Soft pale pink palette settings
principled.inputs['Base Color'].default_value = (0.92, 0.73, 0.77, 1.0)
principled.inputs['Roughness'].default_value = 0.32

if 'Subsurface Weight' in principled.inputs:
    principled.inputs['Subsurface Weight'].default_value = 0.22
elif 'Subsurface' in principled.inputs:
    principled.inputs['Subsurface'].default_value = 0.22

obj.data.materials.append(mat)
