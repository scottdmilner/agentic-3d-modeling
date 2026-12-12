import math
import bmesh
import bpy
from mathutils import Vector

# Clear existing scene objects
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# Remove old data blocks
for mesh in bpy.data.meshes:
    bpy.data.meshes.remove(mesh)
for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

# Create Muted Green Material
reed_mat = bpy.data.materials.new(name="MutedGreenReed")
reed_mat.use_nodes = True
nodes = reed_mat.node_tree.nodes
bsdf = nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs["Base Color"].default_value = (0.28, 0.36, 0.22, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.40

# Create Mesh and Object
mesh = bpy.data.meshes.new("ReedStemMesh")
obj = bpy.data.objects.new("ReedStem", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

# Stem Parameters
stem_height = 1.35
stem_subdivs = 90
num_rings = stem_subdivs + 1
ring_verts_count = 8

# Node heights along the stem where leaf pairs attach
node_fractions = [0.12, 0.26, 0.42, 0.58, 0.72, 0.86]
node_heights = [f * stem_height for f in node_fractions]

def get_stem_center(z_frac):
    """Calculates a smooth organic S-curve for the central stalk."""
    x = 0.030 * math.sin(math.pi * z_frac) + 0.012 * math.sin(2.0 * math.pi * z_frac)
    y = 0.020 * (1.0 - math.cos(math.pi * z_frac))
    z = z_frac * stem_height
    return Vector((x, y, z))

def get_stem_radius(z_frac, z_abs):
    """Calculates stem radius with slight swelling at nodes."""
    r_base = 0.007 * (1.0 - 0.65 * z_frac)
    node_swell = 1.0
    for nh in node_heights:
        dist = abs(z_abs - nh)
        if dist < 0.025:
            node_swell += 0.35 * math.exp(-((dist / 0.010) ** 2))
    return r_base * node_swell

# Build Stem Rings
stem_rings = []
for i in range(num_rings):
    z_frac = i / stem_subdivs
    p_center = get_stem_center(z_frac)
    r = get_stem_radius(z_frac, p_center.z)

    if i < stem_subdivs:
        p_next = get_stem_center((i + 1) / stem_subdivs)
        tangent = (p_next - p_center).normalized()
    else:
        p_prev = get_stem_center((i - 1) / stem_subdivs)
        tangent = (p_center - p_prev).normalized()

    up = Vector((0, 0, 1))
    if abs(tangent.dot(up)) > 0.98:
        up = Vector((1, 0, 0))
    normal = tangent.cross(up).normalized()
    binormal = tangent.cross(normal).normalized()

    ring_verts = []
    for j in range(ring_verts_count):
        angle = 2.0 * math.pi * j / ring_verts_count
        offset = r * (math.cos(angle) * normal + math.sin(angle) * binormal)
        v = bm.verts.new(p_center + offset)
        ring_verts.append(v)
    stem_rings.append(ring_verts)

# Stem Quads
for i in range(stem_subdivs):
    r1 = stem_rings[i]
    r2 = stem_rings[i + 1]
    for j in range(ring_verts_count):
        j_next = (j + 1) % ring_verts_count
        bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

def cap_ring(ring, reverse=False):
    """Caps an 8-vertex ring with 100% clean quads."""
    p_center = sum((v.co for v in ring), Vector((0, 0, 0))) / 8.0
    v0, v2, v4, v6 = ring[0], ring[2], ring[4], ring[6]
    i1 = bm.verts.new(p_center + (v0.co - p_center) * 0.35)
    i2 = bm.verts.new(p_center + (v4.co - p_center) * 0.35)
    quads = [
        [ring[0], ring[1], ring[2], i1],
        [ring[2], ring[3], ring[4], i2],
        [ring[4], ring[5], ring[6], i2],
        [ring[6], ring[7], ring[0], i1],
        [i1, ring[2], i2, ring[6]]
    ]
    for q in quads:
        if reverse:
            q = list(reversed(q))
        bm.faces.new(q)

cap_ring(stem_rings[0], reverse=True)
cap_ring(stem_rings[-1], reverse=False)

# Leaf Creation Function
def add_leaf(origin, base_angle, length, max_width):
    u_segs = 16
    v_segs = 4

    cos_a = math.cos(base_angle)
    sin_a = math.sin(base_angle)
    radial_dir = Vector((cos_a, sin_a, 0.0)).normalized()
    side_dir = Vector((-sin_a, cos_a, 0.0)).normalized()
    up_dir = Vector((0.0, 0.0, 1.0))

    grid = []
    for u in range(u_segs + 1):
        t = u / u_segs
        
        # Radial outward reach & graceful downward arch
        r_dist = length * (0.85 * t + 0.15 * t * t)
        z_dist = length * (0.28 * t - 0.70 * (t ** 1.75))

        center_p = origin + radial_dir * r_dist + up_dir * z_dist

        # Width taper: expands quickly near base, tapers smoothly to a sharp point
        if t < 0.12:
            w = max_width * (0.35 + 0.65 * (t / 0.12))
        else:
            w = max_width * math.pow(1.0 - (t - 0.12) / 0.88, 1.25)

        w = max(w, 0.0003)

        dt = 0.001
        r_next = length * (0.85 * (t + dt) + 0.15 * (t + dt) ** 2)
        z_next = length * (0.28 * (t + dt) - 0.70 * ((t + dt) ** 1.75))
        center_next = origin + radial_dir * r_next + up_dir * z_next
        tangent = (center_next - center_p).normalized()

        leaf_binormal = tangent.cross(up_dir).normalized()
        if leaf_binormal.length < 0.1:
            leaf_binormal = side_dir
        leaf_normal = leaf_binormal.cross(tangent).normalized()

        row = []
        for v in range(v_segs + 1):
            v_frac = (v / v_segs) - 0.5
            
            # Structural V-shaped crease along midrib
            crease = -0.30 * w * (1.0 - 2.0 * abs(v_frac))
            
            pos = center_p + leaf_binormal * (v_frac * w) + leaf_normal * crease
            row.append(bm.verts.new(pos))
        grid.append(row)

    # Build quad grid for leaf blade
    for u in range(u_segs):
        for v in range(v_segs):
            v00 = grid[u][v]
            v10 = grid[u + 1][v]
            v11 = grid[u + 1][v + 1]
            v01 = grid[u][v + 1]
            bm.faces.new([v00, v10, v11, v01])

# Generate Pairs of Leaves at Regular Intervals
base_rotation = 0.2
for idx, z_frac in enumerate(node_fractions):
    p_node = get_stem_center(z_frac)
    
    # Leaves taper in size towards the top
    leaf_len = 0.42 * (1.0 - 0.45 * z_frac)
    leaf_w = 0.013 * (1.0 - 0.40 * z_frac)

    # Base angle spirals naturally up the stalk
    angle_1 = base_rotation + idx * 0.72
    angle_2 = angle_1 + math.pi + 0.15  # Opposite side pair

    add_leaf(p_node, angle_1, leaf_len, leaf_w)
    add_leaf(p_node, angle_2, leaf_len, leaf_w)

# Recalculate Normals & Set Smooth Shading
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
for f in bm.faces:
    f.smooth = True

bm.to_mesh(mesh)
bm.free()

# Assign Material
obj.data.materials.append(reed_mat)

# Add Subdivision Surface Modifier for Smooth Quad Finish
subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Orientation & Position
obj.location = (0, 0, 0)
obj.rotation_euler = (0, 0, 0)
bpy.ops.object.select_all(action='DESELECT')
obj.select_set(True)
bpy.context.view_layer.objects.active = obj
bpy.ops.object.shade_smooth()
