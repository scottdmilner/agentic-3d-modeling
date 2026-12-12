import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing objects in the scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

# Reset 3D cursor
bpy.context.scene.cursor.location = (0, 0, 0)

def make_ring_verts(r, z, blend, chamfer_w):
    """
    Generates 24 3D coordinates for a ring at height z with base radius r.
    blend: 0.0 = chamfered hexagon, 1.0 = smooth circle.
    chamfer_w: corner chamfer width for hexagonal shape.
    """
    verts = []
    hex_corners = []
    for k in range(6):
        angle = k * (2.0 * math.pi / 6.0)
        hex_corners.append(Vector((r * math.cos(angle), r * math.sin(angle))))
    
    hex_pts = []
    for k in range(6):
        v_prev = hex_corners[(k - 1) % 6]
        v_curr = hex_corners[k]
        v_next = hex_corners[(k + 1) % 6]
        
        d_in = (v_prev - v_curr).normalized()
        d_out = (v_next - v_curr).normalized()
        cw = min(chamfer_w, r * 0.3)
        
        pt_a = v_curr + d_in * cw
        pt_b = v_curr + d_out * cw
        
        next_k = (k + 1) % 6
        next_v_curr = hex_corners[next_k]
        next_v_prev = hex_corners[k]
        next_d_in = (next_v_prev - next_v_curr).normalized()
        next_pt_a = next_v_curr + next_d_in * cw
        
        hex_pts.append(pt_a)
        hex_pts.append(pt_b)
        f_vec = next_pt_a - pt_b
        hex_pts.append(pt_b + f_vec * (1.0 / 3.0))
        hex_pts.append(pt_b + f_vec * (2.0 / 3.0))
        
    for i in range(24):
        h_pt = hex_pts[i]
        angle_c = i * (2.0 * math.pi / 24.0)
        c_pt = Vector((r * math.cos(angle_c), r * math.sin(angle_c)))
        final_2d = h_pt.lerp(c_pt, blend)
        verts.append(Vector((final_2d.x, final_2d.y, z)))
        
    return verts

bm = bmesh.new()

# Outer profile of the tall hexagonal jar body (z, radius, blend_to_circle, chamfer_w)
outer_profile = [
    (0.00, 0.54, 0.0, 0.04),   # Inset base bottom
    (0.04, 0.60, 0.0, 0.06),   # Base bevel edge
    (0.20, 0.60, 0.0, 0.06),   # Lower body facet
    (1.00, 0.60, 0.0, 0.06),   # Mid body facet
    (1.70, 0.60, 0.0, 0.06),   # Upper body facet
    (1.85, 0.58, 0.2, 0.05),   # Shoulder transition start
    (1.96, 0.50, 0.7, 0.03),   # Shoulder mid
    (2.05, 0.44, 1.0, 0.00),   # Circular neck base
    (2.12, 0.44, 1.0, 0.00),   # Lower neck
    (2.15, 0.465, 1.0, 0.00),  # Sealing ridge lower
    (2.18, 0.470, 1.0, 0.00),  # Sealing ridge peak
    (2.21, 0.465, 1.0, 0.00),  # Sealing ridge upper
    (2.25, 0.44, 1.0, 0.00),   # Neck upper
    (2.31, 0.44, 1.0, 0.00),   # Rim outer lip
    (2.32, 0.415, 1.0, 0.00),  # Rim top peak
    (2.31, 0.39, 1.0, 0.00),   # Rim inner lip
]

# Inner cavity profile (hollow interior)
inner_profile = [
    (2.25, 0.39, 1.0, 0.00),   # Inner neck upper
    (2.05, 0.39, 1.0, 0.00),   # Inner neck base
    (1.96, 0.44, 0.7, 0.02),   # Inner shoulder mid
    (1.85, 0.51, 0.2, 0.04),   # Inner shoulder start
    (1.70, 0.53, 0.0, 0.05),   # Inner body upper
    (1.00, 0.53, 0.0, 0.05),   # Inner body mid
    (0.18, 0.53, 0.0, 0.05),   # Inner body lower
    (0.10, 0.47, 0.0, 0.04),   # Inner floor corner
]

# Create BMVerts for Jar profile
jar_full_profile = outer_profile + inner_profile
jar_rings_bmverts = []

for z, r, blend, cw in jar_full_profile:
    coords = make_ring_verts(r, z, blend, cw)
    bm_ring = [bm.verts.new(co) for co in coords]
    jar_rings_bmverts.append(bm_ring)

# Connect jar rings into quad loops
for r_idx in range(len(jar_rings_bmverts) - 1):
    ring_a = jar_rings_bmverts[r_idx]
    ring_b = jar_rings_bmverts[r_idx + 1]
    for i in range(24):
        ni = (i + 1) % 24
        f = bm.faces.new([ring_a[i], ring_a[ni], ring_b[ni], ring_b[i]])
        f.material_index = 0
        f.smooth = True

# Bottom outer punt cap
punt_outer_center = bm.verts.new((0, 0, 0.05))
bottom_ring = jar_rings_bmverts[0]
for i in range(24):
    ni = (i + 1) % 24
    f = bm.faces.new([punt_outer_center, bottom_ring[ni], bottom_ring[i]])
    f.material_index = 0
    f.smooth = True

# Inner floor cap
punt_inner_center = bm.verts.new((0, 0, 0.10))
top_inner_ring = jar_rings_bmverts[-1]
for i in range(24):
    ni = (i + 1) % 24
    f = bm.faces.new([punt_inner_center, top_inner_ring[i], top_inner_ring[ni]])
    f.material_index = 0
    f.smooth = True

# Dark Flat Disc Lid profile (z, radius)
lid_profile = [
    (2.23, 0.395),   # Plug bottom
    (2.32, 0.395),   # Plug top / underside inner
    (2.32, 0.470),   # Underside outer
    (2.33, 0.478),   # Lid bottom chamfer
    (2.38, 0.478),   # Lid side lower
    (2.39, 0.471),   # Lid grip groove inset
    (2.40, 0.478),   # Lid side upper
    (2.44, 0.478),   # Lid top edge bevel
    (2.45, 0.465),   # Lid top outer face
    (2.45, 0.360),   # Top inset ring outer
    (2.443, 0.350),  # Top inset ring bottom
    (2.45, 0.340),   # Top inset ring inner
]

lid_rings_bmverts = []

for z, r in lid_profile:
    coords = []
    for i in range(24):
        angle = i * (2.0 * math.pi / 24.0)
        coords.append(Vector((r * math.cos(angle), r * math.sin(angle), z)))
    bm_ring = [bm.verts.new(co) for co in coords]
    lid_rings_bmverts.append(bm_ring)

# Connect lid rings into quad loops
for r_idx in range(len(lid_rings_bmverts) - 1):
    ring_a = lid_rings_bmverts[r_idx]
    ring_b = lid_rings_bmverts[r_idx + 1]
    for i in range(24):
        ni = (i + 1) % 24
        f = bm.faces.new([ring_a[i], ring_a[ni], ring_b[ni], ring_b[i]])
        f.material_index = 1
        f.smooth = True

# Lid plug bottom cap
plug_center = bm.verts.new((0, 0, 2.23))
plug_ring = lid_rings_bmverts[0]
for i in range(24):
    ni = (i + 1) % 24
    f = bm.faces.new([plug_center, plug_ring[ni], plug_ring[i]])
    f.material_index = 1
    f.smooth = True

# Lid top center cap
lid_top_center = bm.verts.new((0, 0, 2.45))
lid_top_ring = lid_rings_bmverts[-1]
for i in range(24):
    ni = (i + 1) % 24
    f = bm.faces.new([lid_top_center, lid_top_ring[i], lid_top_ring[ni]])
    f.material_index = 1
    f.smooth = True

# Recalculate face normals
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

# Convert BMesh to Mesh object
mesh = bpy.data.meshes.new("Hexagonal_Storage_Jar_Mesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("Hexagonal_Storage_Jar", mesh)
bpy.context.collection.objects.link(obj)

# Create materials for visual distinction
mat_jar = bpy.data.materials.new(name="Tinted_Brown_Glass")
nodes_jar = mat_jar.node_tree.nodes
bsdf_jar = nodes_jar.get("Principled BSDF")
if bsdf_jar:
    bsdf_jar.inputs["Base Color"].default_value = (0.42, 0.26, 0.14, 1.0)
    bsdf_jar.inputs["Roughness"].default_value = 0.12
    bsdf_jar.inputs["IOR"].default_value = 1.52
    if "Transmission Weight" in bsdf_jar.inputs:
        bsdf_jar.inputs["Transmission Weight"].default_value = 0.82

mat_lid = bpy.data.materials.new(name="Dark_Disc_Lid")
nodes_lid = mat_lid.node_tree.nodes
bsdf_lid = nodes_lid.get("Principled BSDF")
if bsdf_lid:
    bsdf_lid.inputs["Base Color"].default_value = (0.07, 0.06, 0.05, 1.0)
    bsdf_lid.inputs["Roughness"].default_value = 0.35

obj.data.materials.append(mat_jar)
obj.data.materials.append(mat_lid)

# Set active object
bpy.context.view_layer.objects.active = obj
obj.select_set(True)