import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing objects in scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Clear existing materials
for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

# Materials
mat_dark = bpy.data.materials.new(name="Dark_Stalk")
mat_dark.use_nodes = True
bsdf_dark = mat_dark.node_tree.nodes.get("Principled BSDF")
if bsdf_dark:
    bsdf_dark.inputs["Base Color"].default_value = (0.08, 0.06, 0.03, 1.0)
    bsdf_dark.inputs["Roughness"].default_value = 0.65

mat_leaf = bpy.data.materials.new(name="Palm_Leaf")
mat_leaf.use_nodes = True
bsdf_leaf = mat_leaf.node_tree.nodes.get("Principled BSDF")
if bsdf_leaf:
    bsdf_leaf.inputs["Base Color"].default_value = (0.08, 0.32, 0.05, 1.0)
    bsdf_leaf.inputs["Roughness"].default_value = 0.35

# Create mesh and object
mesh = bpy.data.meshes.new("PalmFrondMesh")
obj = bpy.data.objects.new("PalmFrond", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.data.materials.append(mat_dark)  # 0
obj.data.materials.append(mat_leaf)  # 1

bm = bmesh.new()

def get_rachis_point_and_tangent(t):
    """Smooth arching curve in Y-Z plane with slight lateral S-curve."""
    length = 4.2
    y = (t - 0.25) * length
    # Arch up then droop gracefully
    z = 1.15 * math.sin(math.pi * (t ** 0.85)) - 0.75 * (t ** 1.8)
    x = 0.08 * math.sin(math.pi * t)
    
    dt = 0.001
    t1 = max(0.0, t - dt)
    t2 = min(1.0, t + dt)
    
    y1 = (t1 - 0.25) * length
    z1 = 1.15 * math.sin(math.pi * (t1 ** 0.85)) - 0.75 * (t1 ** 1.8)
    x1 = 0.08 * math.sin(math.pi * t1)
    
    y2 = (t2 - 0.25) * length
    z2 = 1.15 * math.sin(math.pi * (t2 ** 0.85)) - 0.75 * (t2 ** 1.8)
    x2 = 0.08 * math.sin(math.pi * t2)
    
    p = Vector((x, y, z))
    tangent = Vector((x2 - x1, y2 - y1, z2 - z1)).normalized()
    return p, tangent

def get_rachis_frame(t):
    """Stable frame using X-axis reference to prevent twisting flips."""
    p, T = get_rachis_point_and_tangent(t)
    # Ref X direction for left/right symmetry across arch
    ref_x = Vector((1.0, 0.0, 0.0))
    
    # Project ref_x orthogonal to T
    R = (ref_x - ref_x.dot(T) * T).normalized()
    U = T.cross(R).normalized()
    
    return p, T, R, U

# --- 1. BUILD RACHIS ---
num_rings = 100
num_segments = 10
rachis_rings = []

for i in range(num_rings):
    t = i / (num_rings - 1)
    p, T, R, U = get_rachis_frame(t)
    
    # Smooth stem tapering
    radius = 0.038 * ((1.0 - 0.88 * t) ** 0.8) + 0.004
    
    ring_verts = []
    for j in range(num_segments):
        phi = 2.0 * math.pi * j / num_segments
        xc = math.cos(phi)
        zc = math.sin(phi)
        
        vpos = p + radius * (xc * R + zc * U)
        v = bm.verts.new(vpos)
        ring_verts.append(v)
        
    rachis_rings.append((t, ring_verts))

# Faces for Rachis
for i in range(num_rings - 1):
    t0, ring0 = rachis_rings[i]
    _, ring1 = rachis_rings[i + 1]
    mat_idx = 0 if t0 < 0.15 else 1  # Dark base transition
    
    for j in range(num_segments):
        j_next = (j + 1) % num_segments
        v0, v1 = ring0[j], ring0[j_next]
        v2, v3 = ring1[j_next], ring1[j]
        f = bm.faces.new((v0, v1, v2, v3))
        f.material_index = mat_idx

# Caps
base_p, _, _, _ = get_rachis_frame(0.0)
v_base_c = bm.verts.new(base_p)
for j in range(num_segments):
    j_next = (j + 1) % num_segments
    f = bm.faces.new((rachis_rings[0][1][j_next], rachis_rings[0][1][j], v_base_c))
    f.material_index = 0

tip_p, _, _, _ = get_rachis_frame(1.0)
v_tip_c = bm.verts.new(tip_p)
for j in range(num_segments):
    j_next = (j + 1) % num_segments
    f = bm.faces.new((rachis_rings[-1][1][j], rachis_rings[-1][1][j_next], v_tip_c))
    f.material_index = 1


# --- 2. BUILD PINNATE LEAFLETS ---
num_pairs = 75

for i in range(num_pairs):
    frac = i / (num_pairs - 1)
    t = 0.14 + frac * 0.84
    
    p, T, R, U = get_rachis_frame(t)
    radius = 0.038 * ((1.0 - 0.88 * t) ** 0.8) + 0.004
    
    # Smooth envelope for frond width (widest at 35% length, tapering to tip)
    rel_t = (t - 0.14) / 0.84
    env = math.sin(math.pi * (rel_t ** 0.65))
    leaf_length = 0.85 * env + 0.05
    
    # Dihedral (V-shape upward tilt) and forward angle along frond
    fwd_angle = math.radians(50.0 - 25.0 * rel_t)
    v_angle = math.radians(18.0 - 8.0 * rel_t)
    
    for side in (-1, 1):
        # Outward direction vector
        D = (side * math.cos(fwd_angle) * math.cos(v_angle) * R +
             math.sin(fwd_angle) * math.cos(v_angle) * T +
             math.sin(v_angle) * U).normalized()
        
        # Leaflet normal and width direction
        N_leaf = T.cross(D).normalized()
        W_dir = D.cross(N_leaf).normalized()
        
        p_attach = p + side * radius * R
        
        segments = 6
        strip_rings = []
        v_tip = None
        
        for k in range(segments + 1):
            s = k / segments
            
            # Natural gravity droop at tips
            droop_z = -0.18 * (s ** 2.0) * leaf_length
            p_curr = p_attach + s * leaf_length * D + Vector((0.0, 0.0, droop_z))
            
            if k == segments:
                v_tip = bm.verts.new(p_curr)
            else:
                w_max = 0.028 * math.sqrt(env + 0.1)
                w = w_max * math.sin(math.pi * (s ** 0.5)) * (1.0 - 0.75 * s)
                if k == 0:
                    w = 0.35 * w_max
                    
                h = 0.25 * w  # V-crease depth
                
                vl = bm.verts.new(p_curr + w * W_dir)
                vm = bm.verts.new(p_curr - h * N_leaf)
                vr = bm.verts.new(p_curr - w * W_dir)
                strip_rings.append((vl, vm, vr))
                
        # Build leaflet mesh faces
        for k in range(segments):
            if k == segments - 1:
                vl, vm, vr = strip_rings[k]
                f1 = bm.faces.new((vl, vm, v_tip))
                f2 = bm.faces.new((vm, vr, v_tip))
                f1.material_index = 1
                f2.material_index = 1
            else:
                vl0, vm0, vr0 = strip_rings[k]
                vl1, vm1, vr1 = strip_rings[k + 1]
                f1 = bm.faces.new((vl0, vm0, vm1, vl1))
                f2 = bm.faces.new((vm0, vr0, vr1, vm1))
                f1.material_index = 1
                f2.material_index = 1

# Normals update & smooth shading
bm.normal_update()
for f in bm.faces:
    f.smooth = True

bm.to_mesh(mesh)
bm.free()

obj.select_set(True)
bpy.context.view_layer.objects.active = obj