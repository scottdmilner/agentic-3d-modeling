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

H = 1.2

def get_stem_frame(z):
    """Calculates position and orthonormal orientation frame along the curved central stem axis."""
    norm = max(0.0, min(1.0, z / H))
    x = 0.14 * (norm ** 1.7)
    y = 0.03 * math.sin(math.pi * norm)
    pos = Vector((x, y, z - H * 0.45))
    
    dx_dz = 0.14 * 1.7 * (norm ** 0.7) / H
    dy_dz = 0.03 * (math.pi / H) * math.cos(math.pi * norm)
    tangent = Vector((dx_dz, dy_dz, 1.0)).normalized()
    
    ref = Vector((1, 0, 0))
    if abs(tangent.dot(ref)) > 0.85:
        ref = Vector((0, 1, 0))
    
    binormal = tangent.cross(ref).normalized()
    normal = binormal.cross(tangent).normalized()
    
    return pos, tangent, normal, binormal

def get_stem_radius(z):
    """Calculates stem radius tapering towards top."""
    norm = max(0.0, min(1.0, z / H))
    if norm < 0.2:
        return 0.011 * (1.0 - 0.2 * norm)
    else:
        return 0.0088 * (1.0 - 0.65 * ((norm - 0.2) / 0.8))

# --- Build Central Axis Stem ---
n_stem = 80
n_segments = 12
stem_rings = []

for i in range(n_stem):
    z = (i / (n_stem - 1)) * H
    pos, tangent, normal, binormal = get_stem_frame(z)
    r = get_stem_radius(z)
    
    ring = []
    for j in range(n_segments):
        ang = 2 * math.pi * j / n_segments
        off = (math.cos(ang) * normal + math.sin(ang) * binormal) * r
        ring.append(bm.verts.new(pos + off))
    stem_rings.append(ring)

for i in range(n_stem - 1):
    r1, r2 = stem_rings[i], stem_rings[i + 1]
    for j in range(n_segments):
        jn = (j + 1) % n_segments
        bm.faces.new([r1[j], r1[jn], r2[jn], r2[j]])

bm.faces.new(stem_rings[0])
bm.faces.new(list(reversed(stem_rings[-1])))

# --- Build Basal Leaf Bracts ---
for b_i, z_base in enumerate([0.15, 0.24]):
    pos, tangent, normal, binormal = get_stem_frame(z_base)
    r_stem = get_stem_radius(z_base)
    
    b_len = 0.12
    b_angle = b_i * math.pi + 0.4
    n_steps = 8
    bract_rings = []
    
    for s_i in range(n_steps):
        s = s_i / (n_steps - 1)
        z_curr = z_base + s * b_len
        p_c, t_c, n_c, b_c = get_stem_frame(z_curr)
        r_c = get_stem_radius(z_curr)
        
        w_fac = math.sin(math.pi * (0.05 + 0.95 * (1.0 - s)))
        arc_span = math.radians(160) * w_fac
        th = 0.0012 * (1.0 - 0.5 * s)
        
        n_arc = 6
        ring = []
        for a_i in range(n_arc):
            u = -0.5 + a_i / (n_arc - 1)
            ang = b_angle + u * arc_span
            rad = (math.cos(ang) * n_c + math.sin(ang) * b_c).normalized()
            ring.append(bm.verts.new(p_c + (r_c + th) * rad))
        for a_i in reversed(range(n_arc)):
            u = -0.5 + a_i / (n_arc - 1)
            ang = b_angle + u * arc_span
            rad = (math.cos(ang) * n_c + math.sin(ang) * b_c).normalized()
            ring.append(bm.verts.new(p_c + r_c * rad))
            
        bract_rings.append(ring)
        
    n_p = len(bract_rings[0])
    for r_i in range(len(bract_rings) - 1):
        r1, r2 = bract_rings[r_i], bract_rings[r_i + 1]
        for p_i in range(n_p):
            pn = (p_i + 1) % n_p
            bm.faces.new([r1[p_i], r1[pn], r2[pn], r2[p_i]])
    bm.faces.new(bract_rings[0])
    bm.faces.new(list(reversed(bract_rings[-1])))

# --- Build Seed Head Spike (Overlapping Scale-like Florets) ---
random.seed(42)
n_florets = 320
z_start = 0.28
z_end = 1.15

scale_profile = [
    (0.00, 0.25, 0.00, 0.6),
    (0.20, 0.85, 0.45, 1.0),
    (0.50, 1.00, 0.85, 0.9),
    (0.80, 0.70, 0.60, 0.6),
    (1.00, 0.15, 0.20, 0.3),
]
u_samples = [-1.0, -0.33, 0.33, 1.0]

for idx in range(n_florets):
    t = idx / (n_florets - 1)
    z = z_start + t * (z_end - z_start) + random.uniform(-0.002, 0.002)
    z = max(z_start, min(z_end, z))
    
    pos, tangent, normal, binormal = get_stem_frame(z)
    r_stem = get_stem_radius(z)
    
    phi = idx * 2.39996323 + random.uniform(-0.05, 0.05)
    r_dir = (math.cos(phi) * normal + math.sin(phi) * binormal).normalized()
    c_dir = (-math.sin(phi) * normal + math.cos(phi) * binormal).normalized()
    
    # Low tilt angle ensures scale-like florets overlap vertically along axis
    tilt = math.radians(16.0 + 8.0 * (1.0 - t) + random.uniform(-2.0, 2.0))
    
    dir_up = (tangent * math.cos(tilt) + r_dir * math.sin(tilt)).normalized()
    dir_norm = (r_dir * math.cos(tilt) - tangent * math.sin(tilt)).normalized()
    dir_side = c_dir
    
    attach_pt = pos + r_stem * r_dir
    
    env = math.sin(math.pi * t) ** 0.5
    scale_len = (0.044 + random.uniform(-0.003, 0.003)) * (0.45 + 0.55 * env)
    scale_width = (0.024 + random.uniform(-0.002, 0.002)) * (0.35 + 0.65 * env)
    scale_thick = 0.0016 * (0.5 + 0.5 * env)
    scale_curve = 0.004 * (0.5 + 0.5 * env)
    
    floret_rings = []
    for v_loc, w_fac, c_fac, th_fac in scale_profile:
        z_l = v_loc * scale_len
        w_l = scale_width * w_fac
        c_l = scale_curve * c_fac
        th_l = scale_thick * th_fac
        
        ring = []
        for u in u_samples:
            x_l = u * (w_l / 2.0)
            y_l = (1.0 - u * u) * c_l + th_l / 2.0
            pt = attach_pt + x_l * dir_side + y_l * dir_norm + z_l * dir_up
            ring.append(bm.verts.new(pt))
            
        for u in reversed(u_samples):
            x_l = u * (w_l / 2.0)
            y_l = (1.0 - u * u) * c_l - th_l / 2.0
            pt = attach_pt + x_l * dir_side + y_l * dir_norm + z_l * dir_up
            ring.append(bm.verts.new(pt))
            
        floret_rings.append(ring)
        
    n_p = len(floret_rings[0])
    for r_i in range(len(floret_rings) - 1):
        r1, r2 = floret_rings[r_i], floret_rings[r_i + 1]
        for p_i in range(n_p):
            pn = (p_i + 1) % n_p
            bm.faces.new([r1[p_i], r1[pn], r2[pn], r2[p_i]])
            
    bm.faces.new(floret_rings[0])
    bm.faces.new(list(reversed(floret_rings[-1])))

# Finalize mesh geometry
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(mesh)
bm.free()

for p in mesh.polygons:
    p.use_smooth = True

bpy.ops.object.select_all(action='DESELECT')
obj.select_set(True)
bpy.context.view_layer.objects.active = obj

# --- Pale Green Material Assignment ---
mat = bpy.data.materials.new(name="ReedPaleGreen")
mat.use_nodes = True
nodes = mat.node_tree.nodes
bsdf = nodes.get("Principled BSDF")

if bsdf:
    bsdf.inputs["Base Color"].default_value = (0.36, 0.52, 0.26, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.45
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.15
    elif "Subsurface" in bsdf.inputs:
        bsdf.inputs["Subsurface"].default_value = 0.15

obj.data.materials.append(mat)