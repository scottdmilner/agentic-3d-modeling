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

# Create materials
mat_dark = bpy.data.materials.new(name="Dark_Stalk")
mat_dark.use_nodes = True
bsdf_dark = mat_dark.node_tree.nodes.get("Principled BSDF")
if bsdf_dark:
    bsdf_dark.inputs["Base Color"].default_value = (0.05, 0.04, 0.025, 1.0)
    bsdf_dark.inputs["Roughness"].default_value = 0.6

mat_leaf = bpy.data.materials.new(name="Palm_Leaf")
mat_leaf.use_nodes = True
bsdf_leaf = mat_leaf.node_tree.nodes.get("Principled BSDF")
if bsdf_leaf:
    bsdf_leaf.inputs["Base Color"].default_value = (0.1, 0.38, 0.08, 1.0)
    bsdf_leaf.inputs["Roughness"].default_value = 0.35

# Create object and mesh
mesh = bpy.data.meshes.new("PalmFrondMesh")
obj = bpy.data.objects.new("PalmFrond", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.data.materials.append(mat_dark)  # Index 0
obj.data.materials.append(mat_leaf)  # Index 1

bm = bmesh.new()

def get_rachis_frame(t):
    """Computes position and local coordinate frame along the arching rachis curve."""
    length = 3.8
    y = (t - 0.5) * length  # Center along Y
    # Arch curve: graceful rise and droop
    z = 0.85 * math.sin(math.pi * (t ** 0.85)) - 0.45 * (t ** 2) - 0.15
    x = 0.03 * math.sin(math.pi * t)
    
    p = Vector((x, y, z))
    
    dt = 0.001
    t1 = max(0.0, t - dt)
    t2 = min(1.0, t + dt)
    
    y1 = (t1 - 0.5) * length
    z1 = 0.85 * math.sin(math.pi * (t1 ** 0.85)) - 0.45 * (t1 ** 2) - 0.15
    x1 = 0.03 * math.sin(math.pi * t1)
    
    y2 = (t2 - 0.5) * length
    z2 = 0.85 * math.sin(math.pi * (t2 ** 0.85)) - 0.45 * (t2 ** 2) - 0.15
    x2 = 0.03 * math.sin(math.pi * t2)
    
    tangent = Vector((x2 - x1, y2 - y1, z2 - z1)).normalized()
    up_ref = Vector((0.0, 0.0, 1.0))
    binormal = tangent.cross(up_ref).normalized()
    normal = binormal.cross(tangent).normalized()
    
    return p, tangent, binormal, normal

# --- 1. BUILD RACHIS ---
num_rings = 90
num_segments = 12
rachis_rings = []

for i in range(num_rings):
    t = i / (num_rings - 1)
    p, T, B, N = get_rachis_frame(t)
    
    radius = 0.042 * ((1.0 - t) ** 0.75) + 0.003
    
    ring_verts = []
    for j in range(num_segments):
        phi = 2.0 * math.pi * j / num_segments
        xc = math.cos(phi)
        zc = math.sin(phi)
        
        vpos = p + radius * (xc * B + zc * N)
        v = bm.verts.new(vpos)
        ring_verts.append(v)
        
    rachis_rings.append((t, ring_verts))

# Create rachis faces
for i in range(num_rings - 1):
    t0, ring0 = rachis_rings[i]
    _, ring1 = rachis_rings[i + 1]
    mat_idx = 0 if t0 < 0.16 else 1  # Dark stalk transition
    
    for j in range(num_segments):
        j_next = (j + 1) % num_segments
        v0, v1 = ring0[j], ring0[j_next]
        v2, v3 = ring1[j_next], ring1[j]
        f = bm.faces.new((v0, v1, v2, v3))
        f.material_index = mat_idx

# Caps
base_p, _, _, _ = get_rachis_frame(0.0)
v_base_center = bm.verts.new(base_p)
for j in range(num_segments):
    j_next = (j + 1) % num_segments
    f = bm.faces.new((rachis_rings[0][1][j_next], rachis_rings[0][1][j], v_base_center))
    f.material_index = 0

tip_p, _, _, _ = get_rachis_frame(1.0)
v_tip_center = bm.verts.new(tip_p)
for j in range(num_segments):
    j_next = (j + 1) % num_segments
    f = bm.faces.new((rachis_rings[-1][1][j], rachis_rings[-1][1][j_next], v_tip_center))
    f.material_index = 1

# --- 2. BUILD BROAD PINNATE LEAFLETS ---
num_pairs = 64

for i in range(num_pairs):
    for side in (-1, 1):
        t_offset = 0.003 if side == 1 else 0.0
        t = 0.14 + (i / (num_pairs - 1)) * 0.83 + t_offset
        if t > 0.985:
            continue
            
        p, T, B, N = get_rachis_frame(t)
        radius = 0.042 * ((1.0 - t) ** 0.75) + 0.003
        
        # Envelope for realistic wide feather palm profile
        if t < 0.35:
            env = math.sin(((t - 0.14) / 0.21) * (math.pi / 2.0))
        elif t < 0.75:
            env = 1.0 - 0.15 * ((t - 0.35) / 0.40)
        else:
            env = 0.85 * (((0.985 - t) / 0.235) ** 0.9)
            
        env = max(0.02, env)
        leaf_length = 1.15 * env  # Significantly longer leaflets for broad frond
        
        # Flatter outward spread with gentle forward tilt
        fwd_angle = math.radians(65.0 - 45.0 * t)
        up_angle = math.radians(12.0 + 8.0 * math.sin(i * 0.5))  # Much flatter canopy angle
        
        D = (side * math.cos(fwd_angle) * math.cos(up_angle) * B +
             math.sin(fwd_angle) * math.cos(up_angle) * T +
             math.sin(up_angle) * N).normalized()
             
        N_leaf = T.cross(D).normalized()
        W_dir = D.cross(N_leaf).normalized()
        
        p_attach = p + side * radius * B
        
        S = 8
        ring_verts = []
        v_tip = None
        
        for k in range(S + 1):
            s = k / S
            
            # Droop down near leaflet tips
            droop = -0.28 * (s ** 2.2) * (leaf_length / 1.0)
            p_fold = p_attach + s * leaf_length * D + droop * Vector((0, 0, 1))
            
            if k == S:
                v_tip = bm.verts.new(p_fold)
            else:
                w_max = 0.045 * math.sqrt(env)
                w = w_max * math.sin(math.pi * (s ** 0.5)) * (1.0 - 0.85 * s)
                if k == 0:
                    w = 0.3 * w_max
                    
                h = 0.3 * w
                
                p_left = p_fold + w * W_dir
                p_right = p_fold - w * W_dir
                p_mid = p_fold - h * N_leaf
                
                vl = bm.verts.new(p_left)
                vm = bm.verts.new(p_mid)
                vr = bm.verts.new(p_right)
                ring_verts.append((vl, vm, vr))
                
        for k in range(S):
            if k == S - 1:
                vl, vm, vr = ring_verts[k]
                f1 = bm.faces.new((vl, vm, v_tip))
                f2 = bm.faces.new((vm, vr, v_tip))
                f1.material_index = 1
                f2.material_index = 1
            else:
                vl0, vm0, vr0 = ring_verts[k]
                vl1, vm1, vr1 = ring_verts[k + 1]
                f1 = bm.faces.new((vl0, vm0, vm1, vl1))
                f2 = bm.faces.new((vm0, vr0, vr1, vm1))
                f1.material_index = 1
                f2.material_index = 1

# Recalculate mesh geometry and normals
bm.normal_update()
for f in bm.faces:
    f.smooth = True

bm.to_mesh(mesh)
bm.free()

# Ensure object is active and selected
obj.select_set(True)
bpy.context.view_layer.objects.active = obj