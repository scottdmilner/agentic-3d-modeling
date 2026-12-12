import bpy
import bmesh
import math
import random
from mathutils import Vector

# Clear default scene objects
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# Create main mesh and object
mesh = bpy.data.meshes.new("ReedEarMesh")
obj = bpy.data.objects.new("ReedEar", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

def get_stem_point_and_frame(z, H=0.45):
    """Calculates position and orthonormal orientation frame along the curved central stem axis."""
    norm_z = z / H
    x = 0.05 * (norm_z ** 1.8)
    y = 0.02 * math.sin(math.pi * norm_z)
    pos = Vector((x, y, z))
    
    dx_dz = 0.05 * 1.8 * (norm_z ** 0.8) / H
    dy_dz = 0.02 * (math.pi / H) * math.cos(math.pi * norm_z)
    tangent = Vector((dx_dz, dy_dz, 1.0)).normalized()
    
    ref = Vector((1, 0, 0))
    if abs(tangent.dot(ref)) > 0.9:
        ref = Vector((0, 1, 0))
    
    binormal = tangent.cross(ref).normalized()
    normal = binormal.cross(tangent).normalized()
    
    return pos, tangent, normal, binormal

def get_stem_radius(z, H=0.45):
    """Calculates stem radius, tapering towards top."""
    norm_z = z / H
    if norm_z < 0.25:
        return 0.0035 * (1.0 - 0.25 * norm_z)
    else:
        return 0.0026 * (1.0 - 0.65 * ((norm_z - 0.25) / 0.75))

# --- Build Central Axis Stem ---
n_stem_rings = 90
ring_verts_count = 12
stem_rings = []

for i in range(n_stem_rings):
    z = (i / (n_stem_rings - 1)) * 0.45
    pos, tangent, normal, binormal = get_stem_point_and_frame(z)
    r = get_stem_radius(z)
    
    ring_v = []
    for j in range(ring_verts_count):
        angle = (2 * math.pi * j) / ring_verts_count
        offset = (math.cos(angle) * normal + math.sin(angle) * binormal) * r
        v = bm.verts.new(pos + offset)
        ring_v.append(v)
    stem_rings.append(ring_v)

for i in range(n_stem_rings - 1):
    r1 = stem_rings[i]
    r2 = stem_rings[i + 1]
    for j in range(ring_verts_count):
        j_next = (j + 1) % ring_verts_count
        bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

bm.faces.new(stem_rings[0])
bm.faces.new(list(reversed(stem_rings[-1])))

# --- Build Basal Leaf Bracts ---
for b_idx, z_bract in enumerate([0.075, 0.105]):
    pos, tangent, normal, binormal = get_stem_point_and_frame(z_bract)
    r_stem = get_stem_radius(z_bract)
    
    bract_phi = b_idx * math.pi + 0.5
    bract_len = 0.045
    bract_width = 0.007
    bract_thick = 0.0005
    
    bract_rings = []
    n_bract_steps = 6
    for step in range(n_bract_steps):
        s = step / (n_bract_steps - 1)
        z_loc = s * bract_len
        w_curr = bract_width * math.sin(math.pi * (0.1 + 0.9 * (1.0 - s)))
        th_curr = bract_thick * (1.0 - 0.7 * s)
        
        wrap_angle = (w_curr / r_stem)
        ring_v = []
        n_wrap = 5
        
        for w_i in range(n_wrap):
            u = -1.0 + 2.0 * (w_i / (n_wrap - 1))
            ang = u * wrap_angle * 0.5
            radial = (math.cos(bract_phi + ang) * normal + math.sin(bract_phi + ang) * binormal).normalized()
            pt = pos + (r_stem + th_curr) * radial + z_loc * tangent
            ring_v.append(bm.verts.new(pt))
            
        for w_i in reversed(range(n_wrap)):
            u = -1.0 + 2.0 * (w_i / (n_wrap - 1))
            ang = u * wrap_angle * 0.5
            radial = (math.cos(bract_phi + ang) * normal + math.sin(bract_phi + ang) * binormal).normalized()
            pt = pos + r_stem * radial + z_loc * tangent
            ring_v.append(bm.verts.new(pt))
            
        bract_rings.append(ring_v)
        
    n_pts_ring = len(bract_rings[0])
    for r_idx in range(len(bract_rings) - 1):
        r1 = bract_rings[r_idx]
        r2 = bract_rings[r_idx + 1]
        for p_idx in range(n_pts_ring):
            p_next = (p_idx + 1) % n_pts_ring
            bm.faces.new([r1[p_idx], r1[p_next], r2[p_next], r2[p_idx]])
            
    bm.faces.new(bract_rings[0])
    bm.faces.new(list(reversed(bract_rings[-1])))

# --- Build Seed Head Spike (Dense Overlapping Scale-like Florets) ---
random.seed(101)

n_florets = 380
z_start = 0.10
z_end = 0.44

# Relative cross-section profile of an individual scale floret: (s, width_factor, curvature_factor, thickness_factor)
sections_def = [
    (0.00, 0.20, 0.00, 0.50),  # Attachment base
    (0.18, 0.75, 0.50, 0.90),  # Lower flare
    (0.45, 1.00, 1.00, 1.00),  # Maximum width/concavity
    (0.75, 0.75, 0.80, 0.75),  # Tapering body
    (1.00, 0.25, 0.30, 0.40),  # Scale apex
    (1.45, 0.04, 0.00, 0.15)   # Fine awn tip extension
]

span_u = [-1.0, -0.5, 0.0, 0.5, 1.0]

for idx in range(n_florets):
    t = idx / (n_florets - 1)
    z = z_start + t * (z_end - z_start)
    
    pos, tangent, normal, binormal = get_stem_point_and_frame(z)
    r_stem = get_stem_radius(z)
    
    # Golden angle spiral arrangement with organic micro-jitter
    phi = idx * 2.39996323 + random.uniform(-0.04, 0.04)
    r_dir = (math.cos(phi) * normal + math.sin(phi) * binormal).normalized()
    c_dir = (-math.sin(phi) * normal + math.cos(phi) * binormal).normalized()
    
    # Upward tilt angle along spike envelope
    tilt_angle = math.radians(52.0 - 20.0 * t + random.uniform(-3.0, 3.0))
    
    z_floret = (math.sin(tilt_angle) * tangent + math.cos(tilt_angle) * r_dir).normalized()
    y_floret = (math.cos(tilt_angle) * tangent - math.sin(tilt_angle) * r_dir).normalized()
    x_floret = c_dir
    
    attach_pt = pos + r_stem * r_dir
    
    # Profile envelope for scale sizes along the spike length
    envelope = math.sin(math.pi * (0.05 + 0.90 * t)) ** 0.55
    scale_len = (0.013 + random.uniform(-0.001, 0.001)) * (0.6 + 0.4 * envelope)
    scale_width = (0.0038 + random.uniform(-0.0003, 0.0003)) * (0.4 + 0.6 * envelope)
    scale_thick = 0.0006 * (0.5 + 0.5 * envelope)
    scale_curve = 0.0011 * (0.4 + 0.6 * envelope)
    
    floret_rings = []
    for s, w_fac, c_fac, th_fac in sections_def:
        z_loc = s * scale_len
        w_curr = scale_width * w_fac
        c_curr = scale_curve * c_fac
        th_curr = scale_thick * th_fac
        
        ring_v = []
        # Outer convex scale face
        for u in span_u:
            x_loc = u * (w_curr / 2.0)
            y_loc = (1.0 - u * u) * c_curr + (th_curr / 2.0)
            pt = attach_pt + x_loc * x_floret + y_loc * y_floret + z_loc * z_floret
            ring_v.append(bm.verts.new(pt))
            
        # Inner concave scale face
        for u in reversed(span_u):
            x_loc = u * (w_curr / 2.0)
            y_loc = (1.0 - u * u) * c_curr - (th_curr / 2.0)
            pt = attach_pt + x_loc * x_floret + y_loc * y_floret + z_loc * z_floret
            ring_v.append(bm.verts.new(pt))
            
        floret_rings.append(ring_v)
        
    n_pts_ring = len(floret_rings[0])
    for r_idx in range(len(floret_rings) - 1):
        r1 = floret_rings[r_idx]
        r2 = floret_rings[r_idx + 1]
        for p_idx in range(n_pts_ring):
            p_next = (p_idx + 1) % n_pts_ring
            bm.faces.new([r1[p_idx], r1[p_next], r2[p_next], r2[p_idx]])
            
    bm.faces.new(floret_rings[0])
    bm.faces.new(list(reversed(floret_rings[-1])))

# Finalize mesh geometry and smooth normals
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(mesh)
bm.free()

for p in mesh.polygons:
    p.use_smooth = True

# --- Pale Green Material Assignment ---
mat = bpy.data.materials.new(name="PaleGreenReed")
mat.use_nodes = True
nodes = mat.node_tree.nodes
bsdf = nodes.get("Principled BSDF")

if bsdf:
    bsdf.inputs["Base Color"].default_value = (0.62, 0.76, 0.48, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.42
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.2
    elif "Subsurface" in bsdf.inputs:
        bsdf.inputs["Subsurface"].default_value = 0.2
    if "Subsurface Color" in bsdf.inputs:
        bsdf.inputs["Subsurface Color"].default_value = (0.68, 0.82, 0.45, 1.0)

obj.data.materials.append(mat)
