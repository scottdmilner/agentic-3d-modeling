import bpy
import bmesh
from mathutils import Vector
import math
import random

# Clear default scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

for block in (bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.images):
    for item in list(block):
        block.remove(item)


def generate_dual_mesh(bm_orig):
    """
    Converts a triangular mesh into its topological dual mesh (honeycomb grid).
    Each vertex in the original mesh becomes a polygonal face in the dual mesh.
    """
    bm_orig.faces.ensure_lookup_table()
    bm_orig.verts.ensure_lookup_table()
    
    face_centers = [f.calc_center_median() for f in bm_orig.faces]
    
    bm_dual = bmesh.new()
    dual_verts = [bm_dual.verts.new(co) for co in face_centers]
    face_to_dual_vert = {f.index: dual_verts[f.index] for f in bm_orig.faces}
    
    for v in bm_orig.verts:
        linked_faces = list(v.link_faces)
        if len(linked_faces) < 3:
            continue
            
        n = v.normal.normalized()
        ref = Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))
        u = n.cross(ref).normalized()
        v_dir = n.cross(u).normalized()
        
        def get_angle(f):
            diff = face_centers[f.index] - v.co
            x = diff.dot(u)
            y = diff.dot(v_dir)
            return math.atan2(y, x)
            
        linked_faces.sort(key=get_angle)
        cell_verts = [face_to_dual_vert[f.index] for f in linked_faces]
        
        try:
            bm_dual.faces.new(cell_verts)
        except ValueError:
            pass
            
    bm_dual.faces.ensure_lookup_table()
    bm_dual.verts.ensure_lookup_table()
    return bm_dual


# Step 1: Generate Base Icosphere Mesh
bm_tri = bmesh.new()
bmesh.ops.create_icosphere(bm_tri, subdivisions=3, radius=1.5)

# Step 2: Convert to Dual Mesh (Honeycomb Cells)
bm = generate_dual_mesh(bm_tri)
bm_tri.free()

# Step 3: Shape into Organic Dome
for v in bm.verts:
    # Scale non-uniformly to form a rounded dome
    v.co.x *= 1.15
    v.co.y *= 1.05
    v.co.z *= 0.68
    
    # Low-frequency noise for natural irregularity
    x, y, z = v.co
    disp = 0.07 * math.sin(2.5 * y) * math.cos(2.0 * z) + 0.05 * math.cos(3.0 * x)
    v.co += v.normal * disp

# Store initial cell centers and normals for cell-relative computations
bm.faces.ensure_lookup_table()
cell_centers = [f.calc_center_median() for f in bm.faces]
cell_normals = [f.normal.copy() for f in bm.faces]

# Step 4: Multi-stage Insets to Create Corallite Pits & Walls
# Inset 1: Create cell wall boundary
res1 = bmesh.ops.inset_individual(bm, faces=bm.faces[:], thickness=0.038, depth=0.0, use_even_offset=True)
inner_faces = res1['faces']

# Inset 2: Drop steep pit walls downward
res2 = bmesh.ops.inset_individual(bm, faces=inner_faces, thickness=0.035, depth=-0.07, use_even_offset=True)
pit_faces = res2['faces']

# Inset 3: Deep pit floor
res3 = bmesh.ops.inset_individual(bm, faces=pit_faces, thickness=0.040, depth=-0.05, use_even_offset=True)
floor_faces = res3['faces']

# Inset 4: Raise central polyp mound (columella) in center of each pit
res4 = bmesh.ops.inset_individual(bm, faces=floor_faces, thickness=0.025, depth=0.03, use_even_offset=True)

# Step 5: Add Radial Septa (Spokes/Ridges) & Rough Porous Noise
bm.verts.ensure_lookup_table()
for v in bm.verts:
    # Find nearest cell center
    min_d_sq = 1e9
    nearest_idx = 0
    for i, c in enumerate(cell_centers):
        d_sq = (v.co - c).length_squared
        if d_sq < min_d_sq:
            min_d_sq = d_sq
            nearest_idx = i
            
    c = cell_centers[nearest_idx]
    n = cell_normals[nearest_idx]
    diff = v.co - c
    
    # Project onto local cell plane
    h = diff.dot(n)
    d_proj = diff - h * n
    r = d_proj.length
    
    if r > 0.005:
        ref = Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))
        u = n.cross(ref).normalized()
        v_tan = n.cross(u).normalized()
        
        angle = math.atan2(d_proj.dot(v_tan), d_proj.dot(u))
        
        # Radial septa modulation (12 rays per cell)
        septa_factor = 1.0 + 0.16 * math.sin(12.0 * angle + (nearest_idx % 5))
        d_proj_new = d_proj * septa_factor
        v.co = c + h * n + d_proj_new

    # Porous micro-roughness noise
    rough_noise = 0.006 * math.sin(40.0 * v.co.x) * math.sin(40.0 * v.co.y) * math.cos(40.0 * v.co.z)
    v.co += n * rough_noise

# Step 6: Flatten Bottom Base
for v in bm.verts:
    if v.co.z < -0.12:
        blend = min(1.0, (-0.12 - v.co.z) / 0.25)
        v.co.z = v.co.z * (1.0 - blend) + (-0.32) * blend
        # Flare base slightly outward where attached to substrate
        v.co.x *= (1.0 + 0.10 * blend)
        v.co.y *= (1.0 + 0.10 * blend)

# Convert BMesh to Object Mesh
mesh = bpy.data.meshes.new("HoneycombCoralMesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("HoneycombCoral", mesh)
bpy.context.collection.objects.link(obj)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# Enable Smooth Shading
for poly in mesh.polygons:
    poly.use_smooth = True

# Step 7: Create Vertex Color Attribute (Sandy Beige + Muted Green Pits)
color_attr = mesh.color_attributes.new(name="Color", type='FLOAT_COLOR', domain='POINT')

c_crest = Vector((0.86, 0.77, 0.63))   # Warm sandy beige
c_mid   = Vector((0.64, 0.62, 0.47))   # Muted sandy ochre
c_pit   = Vector((0.27, 0.35, 0.23))   # Muted greenish olive in pits
c_polyp = Vector((0.42, 0.44, 0.30))   # Weathered polyp center
c_base  = Vector((0.58, 0.53, 0.44))   # Weathered base

for i, v in enumerate(mesh.vertices):
    co = v.co
    min_dist_sq = 1e9
    nearest_idx = 0
    for idx, c in enumerate(cell_centers):
        d_sq = (co - c).length_squared
        if d_sq < min_dist_sq:
            min_dist_sq = d_sq
            nearest_idx = idx
            
    c = cell_centers[nearest_idx]
    n = cell_normals[nearest_idx]
    diff = co - c
    h = diff.dot(n)
    r = (diff - h * n).length
    
    if h > 0.01:
        t = min(1.0, (h - 0.01) / 0.04)
        col = c_mid.lerp(c_crest, t)
    elif h > -0.05:
        t = (-h) / 0.05
        col = c_crest.lerp(c_pit, t)
    else:
        if r < 0.035:
            col = c_polyp
        else:
            col = c_pit
            
    if co.z < -0.12:
        blend_base = min(1.0, (-0.12 - co.z) / 0.2)
        col = col.lerp(c_base, blend_base)
        
    # Natural organic noise variation
    noise_val = 0.03 * (math.sin(65.0 * co.x) + math.cos(65.0 * co.y))
    final_rgb = (
        max(0.0, min(1.0, col.x + noise_val)),
        max(0.0, min(1.0, col.y + noise_val * 0.9)),
        max(0.0, min(1.0, col.z + noise_val * 0.8)),
        1.0
    )
    color_attr.data[i].color = final_rgb

# Step 8: Procedural Material Setup
mat = bpy.data.materials.new(name="CoralMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

node_out = nodes.new(type='ShaderNodeOutputMaterial')
node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
node_bsdf.inputs['Roughness'].default_value = 0.85

node_attr = nodes.new(type='ShaderNodeAttribute')
node_attr.attribute_name = "Color"

links.new(node_attr.outputs['Color'], node_bsdf.inputs['Base Color'])
links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

obj.data.materials.append(mat)

# Step 9: Modifiers (Subdivision Surface for organic cell curvature)
subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 1

# Step 10: Position Object sitting flush on Ground Plane (Z = 0)
bpy.context.view_layer.update()
min_z = min((obj.matrix_world @ v.co).z for v in mesh.vertices)
obj.location.z -= min_z
obj.location.x = 0.0
obj.location.y = 0.0