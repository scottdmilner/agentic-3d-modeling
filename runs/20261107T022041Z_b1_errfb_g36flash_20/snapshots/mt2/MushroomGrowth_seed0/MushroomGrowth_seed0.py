import bpy
import math
import random
from mathutils import Vector, Matrix, noise

# ---------------------------------------------------------
# Clear default scene
# ---------------------------------------------------------
if bpy.context.object:
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# ---------------------------------------------------------
# Material creation
# ---------------------------------------------------------
def create_material(name, color, roughness=0.5):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
    return mat

mat_cap = create_material("MushroomCap", (0.55, 0.36, 0.22, 1.0), roughness=0.42)
mat_stem = create_material("MushroomStem", (0.88, 0.84, 0.75, 1.0), roughness=0.75)
mat_gills = create_material("MushroomGills", (0.75, 0.65, 0.54, 1.0), roughness=0.55)
mat_annulus = create_material("MushroomAnnulus", (0.85, 0.82, 0.75, 1.0), roughness=0.65)

# ---------------------------------------------------------
# Stem Trajectory & Frame
# ---------------------------------------------------------
# Curved stem: starts tilted at base, curves gracefully upward
p0 = Vector((0.40, -0.25, 0.0))
p1 = Vector((0.70, -0.35, 0.95))
p2 = Vector((0.30, -0.10, 1.95))
p3 = Vector((0.0, 0.0, 2.70))

def get_curve_frame(t):
    mt = 1.0 - t
    pt = mt**3 * p0 + 3 * mt**2 * t * p1 + 3 * mt * t**2 * p2 + t**3 * p3
    tangent = -3 * mt**2 * p0 + 3 * (mt**2 - 2*t*mt) * p1 + 3 * (2*t*mt - t**2) * p2 + 3 * t**2 * p3
    if tangent.length > 0:
        tangent.normalize()
    else:
        tangent = Vector((0.0, 0.0, 1.0))
    
    up = Vector((0.0, 0.0, 1.0))
    if abs(tangent.dot(up)) > 0.95:
        up = Vector((1.0, 0.0, 0.0))
        
    normal = tangent.cross(up).normalized()
    binormal = tangent.cross(normal).normalized()
    return pt, tangent, normal, binormal

def stem_radius(t):
    bulb = 0.26 * math.exp(-t * 8.5)
    body = 0.22 + 0.07 * (t ** 2)
    return bulb + body

def stem_bump(pos, angle, t):
    n1 = noise.noise(pos * 4.5) * 0.038
    n2 = noise.noise(pos * 11.0) * 0.022
    n3 = math.sin(angle * 7.0 + t * 18.0) * 0.015
    n4 = math.cos(angle * 13.0 - t * 10.0) * 0.01
    return n1 + n2 + n3 + n4

# ---------------------------------------------------------
# Build Stem Mesh
# ---------------------------------------------------------
stem_verts = []
stem_faces = []
n_rings = 55
n_radial = 36

for i in range(n_rings + 1):
    t = i / n_rings
    pt, tangent, normal, binormal = get_curve_frame(t)
    r_base = stem_radius(t)
    
    for j in range(n_radial):
        angle = j * (2 * math.pi / n_radial)
        dir_vec = math.cos(angle) * normal + math.sin(angle) * binormal
        pos_raw = pt + dir_vec * r_base
        
        # Tilted root flare at bottom
        if t < 0.1:
            flare = (0.1 - t) / 0.1
            pos_raw += dir_vec * (flare * 0.14)
            pos_raw.z = max(0.0, pos_raw.z - flare * 0.04)

        bump = stem_bump(pos_raw, angle, t)
        pos_final = pt + dir_vec * (r_base + bump)
        if t < 0.1:
            pos_final += dir_vec * ((0.1 - t)/0.1 * 0.14)
            
        stem_verts.append(pos_final)

for i in range(n_rings):
    for j in range(n_radial):
        next_j = (j + 1) % n_radial
        v1 = i * n_radial + j
        v2 = i * n_radial + next_j
        v3 = (i + 1) * n_radial + next_j
        v4 = (i + 1) * n_radial + j
        stem_faces.append([v1, v2, v3, v4])

# Close bottom root face
bot_center = p0 - Vector((0.0, 0.0, 0.02))
bot_center_idx = len(stem_verts)
stem_verts.append(bot_center)
for j in range(n_radial):
    next_j = (j + 1) % n_radial
    stem_faces.append([bot_center_idx, next_j, j])

mesh_stem = bpy.data.meshes.new("StemMesh")
mesh_stem.from_pydata(stem_verts, [], stem_faces)
mesh_stem.update()
obj_stem = bpy.data.objects.new("Stem", mesh_stem)
obj_stem.data.materials.append(mat_stem)
bpy.context.collection.objects.link(obj_stem)

# ---------------------------------------------------------
# Build Cap Mesh
# ---------------------------------------------------------
cap_verts = []
cap_faces = []

R_CAP = 1.65
n_cap_rings = 22
n_cap_sectors = 64
cap_center_pos = p3

def cap_surface(u, theta):
    r = u * R_CAP
    z_dome = 0.58 * (1.0 - (u ** 2.2))
    z_droop = 0.14 * (u ** 4.5)
    wave = (0.03 * math.sin(6 * theta) + 0.015 * math.sin(14 * theta + 1.2)) * (u ** 1.5)
    bump_pos = Vector((r * math.cos(theta) * 3.5, r * math.sin(theta) * 3.5, z_dome * 2.0))
    bump = noise.noise(bump_pos) * 0.035 * u
    
    z_top = cap_center_pos.z + z_dome - z_droop + wave + bump
    thickness = 0.24 * (1.0 - 0.72 * u)
    z_bot = z_top - thickness
    
    x = cap_center_pos.x + r * math.cos(theta)
    y = cap_center_pos.y + r * math.sin(theta)
    
    return Vector((x, y, z_top)), Vector((x, y, z_bot))

top_offset = 0
bot_offset = (n_cap_rings + 1) * n_cap_sectors

for ring in range(n_cap_rings + 1):
    u = ring / n_cap_rings
    for sec in range(n_cap_sectors):
        theta = sec * (2 * math.pi / n_cap_sectors)
        v_top, _ = cap_surface(u, theta)
        cap_verts.append(v_top)

for ring in range(n_cap_rings + 1):
    u = ring / n_cap_rings
    for sec in range(n_cap_sectors):
        theta = sec * (2 * math.pi / n_cap_sectors)
        _, v_bot = cap_surface(u, theta)
        cap_verts.append(v_bot)

# Top shell faces
for ring in range(n_cap_rings):
    for sec in range(n_cap_sectors):
        next_sec = (sec + 1) % n_cap_sectors
        v1 = top_offset + ring * n_cap_sectors + sec
        v2 = top_offset + ring * n_cap_sectors + next_sec
        v3 = top_offset + (ring + 1) * n_cap_sectors + next_sec
        v4 = top_offset + (ring + 1) * n_cap_sectors + sec
        cap_faces.append([v1, v4, v3, v2])

# Bottom shell faces
for ring in range(n_cap_rings):
    for sec in range(n_cap_sectors):
        next_sec = (sec + 1) % n_cap_sectors
        v1 = bot_offset + ring * n_cap_sectors + sec
        v2 = bot_offset + ring * n_cap_sectors + next_sec
        v3 = bot_offset + (ring + 1) * n_cap_sectors + next_sec
        v4 = bot_offset + (ring + 1) * n_cap_sectors + sec
        cap_faces.append([v1, v2, v3, v4])

# Cap outer rim closure
rim_ring = n_cap_rings
for sec in range(n_cap_sectors):
    next_sec = (sec + 1) % n_cap_sectors
    v_top1 = top_offset + rim_ring * n_cap_sectors + sec
    v_top2 = top_offset + rim_ring * n_cap_sectors + next_sec
    v_bot1 = bot_offset + rim_ring * n_cap_sectors + sec
    v_bot2 = bot_offset + rim_ring * n_cap_sectors + next_sec
    cap_faces.append([v_top1, v_top2, v_bot2, v_bot1])

mesh_cap = bpy.data.meshes.new("CapMesh")
mesh_cap.from_pydata(cap_verts, [], cap_faces)
mesh_cap.update()
obj_cap = bpy.data.objects.new("Cap", mesh_cap)
obj_cap.data.materials.append(mat_cap)
bpy.context.collection.objects.link(obj_cap)

# ---------------------------------------------------------
# Build Radial Gills Mesh
# ---------------------------------------------------------
gill_verts = []
gill_faces = []
n_gills = 112

for k in range(n_gills):
    theta = k * (2 * math.pi / n_gills)
    
    if k % 4 == 0:
        u_start, u_end = 0.18, 0.96
    elif k % 2 == 0:
        u_start, u_end = 0.40, 0.96
    else:
        u_start, u_end = 0.65, 0.96

    n_pts = 7
    curr_gill_start_idx = len(gill_verts)
    
    for m in range(n_pts):
        frac = m / (n_pts - 1)
        u = u_start + (u_end - u_start) * frac
        
        _, v_bot = cap_surface(u, theta)
        depth = 0.20 * math.sin(math.pi * frac) * (1.0 - 0.3 * u)
        
        wiggle = 0.012 * math.sin(frac * 15.0 + k)
        normal_rad = Vector((-math.sin(theta), math.cos(theta), 0.0))
        
        v_top_g = v_bot
        v_bot_g = v_bot - Vector((0, 0, depth)) + normal_rad * wiggle
        
        gill_verts.append(v_top_g)
        gill_verts.append(v_bot_g)

    for m in range(n_pts - 1):
        i0 = curr_gill_start_idx + m * 2
        i1 = i0 + 1
        i2 = curr_gill_start_idx + (m + 1) * 2 + 1
        i3 = curr_gill_start_idx + (m + 1) * 2
        gill_faces.append([i0, i1, i2, i3])

mesh_gills = bpy.data.meshes.new("GillsMesh")
mesh_gills.from_pydata(gill_verts, [], gill_faces)
mesh_gills.update()
obj_gills = bpy.data.objects.new("Gills", mesh_gills)
obj_gills.data.materials.append(mat_gills)
bpy.context.collection.objects.link(obj_gills)

# ---------------------------------------------------------
# Build Annulus (Skirt) Mesh
# ---------------------------------------------------------
ann_verts = []
ann_faces = []
t_ann = 0.82
pt_ann, tangent_ann, normal_ann, binormal_ann = get_curve_frame(t_ann)
r_ann_stem = stem_radius(t_ann)
n_ann_sec = 36

for j in range(n_ann_sec):
    angle = j * (2 * math.pi / n_ann_sec)
    dir_vec = math.cos(angle) * normal_ann + math.sin(angle) * binormal_ann
    
    v_in = pt_ann + dir_vec * r_ann_stem
    r_out = r_ann_stem + 0.28 + 0.04 * math.sin(angle * 5.0)
    v_out = pt_ann + dir_vec * r_out - Vector((0.0, 0.0, 0.18)) + 0.02 * Vector((math.cos(angle*3), math.sin(angle*3), 0))
    
    ann_verts.append(v_in)
    ann_verts.append(v_out)

for j in range(n_ann_sec):
    next_j = (j + 1) % n_ann_sec
    v1 = j * 2
    v2 = j * 2 + 1
    v3 = next_j * 2 + 1
    v4 = next_j * 2
    ann_faces.append([v1, v2, v3, v4])

mesh_annulus = bpy.data.meshes.new("AnnulusMesh")
mesh_annulus.from_pydata(ann_verts, [], ann_faces)
mesh_annulus.update()
obj_annulus = bpy.data.objects.new("Annulus", mesh_annulus)
obj_annulus.data.materials.append(mat_annulus)
bpy.context.collection.objects.link(obj_annulus)

# ---------------------------------------------------------
# Processing & Hierarchy Setup
# ---------------------------------------------------------
for mesh in [mesh_stem, mesh_cap, mesh_gills, mesh_annulus]:
    for poly in mesh.polygons:
        poly.use_smooth = True

parts = [obj_cap, obj_stem, obj_gills, obj_annulus]

# Apply subdivision surfaces to main structural parts
mod_sub_cap = obj_cap.modifiers.new(name="Subsurf", type='SUBSURF')
mod_sub_cap.levels = 1
mod_sub_cap.render_levels = 2

mod_sub_stem = obj_stem.modifiers.new(name="Subsurf", type='SUBSURF')
mod_sub_stem.levels = 1
mod_sub_stem.render_levels = 2

# Join all elements into single final object
bpy.ops.object.select_all(action='DESELECT')
for part in parts:
    part.select_set(True)
bpy.context.view_layer.objects.active = obj_cap
bpy.ops.object.join()

final_obj = bpy.context.view_layer.objects.active
final_obj.name = "Mushroom"
final_obj.location = (0, 0, 0)
