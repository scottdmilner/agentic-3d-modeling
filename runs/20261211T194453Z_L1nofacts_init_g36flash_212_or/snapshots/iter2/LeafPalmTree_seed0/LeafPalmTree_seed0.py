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
    bsdf_dark.inputs["Base Color"].default_value = (0.04, 0.035, 0.02, 1.0)
    bsdf_dark.inputs["Roughness"].default_value = 0.65

mat_leaf = bpy.data.materials.new(name="Palm_Leaf")
mat_leaf.use_nodes = True
bsdf_leaf = mat_leaf.node_tree.nodes.get("Principled BSDF")
if bsdf_leaf:
    bsdf_leaf.inputs["Base Color"].default_value = (0.11, 0.36, 0.07, 1.0)
    bsdf_leaf.inputs["Roughness"].default_value = 0.35

# Create object and mesh
mesh = bpy.data.meshes.new("PalmFrondMesh")
obj = bpy.data.objects.new("PalmFrond", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.data.materials.append(mat_dark)  # Index 0
obj.data.materials.append(mat_leaf)  # Index 1

bm = bmesh.new()

def get_rachis_frame(t):
    """Computes position and local coordinate frame (T, B, N) along the arching rachis curve."""
    length = 3.6
    y = t * length
    # Arch curve: rises up gently, then gracefully swoops down
    z = 0.70 * math.sin(math.pi * (t ** 0.82)) - 0.28 * (t ** 2)
    # Subtle organic horizontal wobble
    x = 0.025 * math.sin(math.pi * t)
    
    p = Vector((x, y, z))
    
    # Numerical derivative for tangent vector
    dt = 0.001
    t1 = max(0.0, t - dt)
    t2 = min(1.0, t + dt)
    
    y1, z1, x1 = t1 * length, 0.70 * math.sin(math.pi * (t1 ** 0.82)) - 0.28 * (t1 ** 2), 0.025 * math.sin(math.pi * t1)
    y2, z2, x2 = t2 * length, 0.70 * math.sin(math.pi * (t2 ** 0.82)) - 0.28 * (t2 ** 2), 0.025 * math.sin(math.pi * t2)
    
    tangent = Vector((x2 - x1, y2 - y1, z2 - z1)).normalized()
    up_ref = Vector((0.0, 0.0, 1.0))
    binormal = tangent.cross(up_ref).normalized()
    normal = binormal.cross(tangent).normalized()
    
    return p, tangent, binormal, normal

# --- 1. BUILD RACHIS (CENTRAL STEM) ---
num_rings = 90
num_segments = 14
rachis_rings = []

for i in range(num_rings):
    t = i / (num_rings - 1)
    p, T, B, N = get_rachis_frame(t)
    
    # Rachis taper from thick stalk base to fine tip
    radius = 0.038 * ((1.0 - t) ** 0.7) + 0.0025
    
    # Top-side channeling/groove near petiole base
    channel_factor = max(0.0, 1.0 - t / 0.16)
    
    ring_verts = []
    for j in range(num_segments):
        phi = 2.0 * math.pi * j / num_segments
        xc = math.cos(phi)
        zc = math.sin(phi)
        
        # Flatten and channel the top of the stalk base
        if zc > 0:
            zc *= (1.0 - 0.55 * channel_factor * math.cos(xc * math.pi / 2.0))
            
        vpos = p + radius * (xc * B + zc * N)
        v = bm.verts.new(vpos)
        ring_verts.append(v)
        
    rachis_rings.append((t, ring_verts))

# Create rachis faces
for i in range(num_rings - 1):
    t0, ring0 = rachis_rings[i]
    _, ring1 = rachis_rings[i + 1]
    mat_idx = 0 if t0 < 0.15 else 1  # Dark stalk base transition to green stem
    
    for j in range(num_segments):
        j_next = (j + 1) % num_segments
        v0, v1 = ring0[j], ring0[j_next]
        v2, v3 = ring1[j_next], ring1[j]
        f = bm.faces.new((v0, v1, v2, v3))
        f.material_index = mat_idx

# Cap base of rachis stalk
base_p, _, _, _ = get_rachis_frame(0.0)
v_base_center = bm.verts.new(base_p)
for j in range(num_segments):
    j_next = (j + 1) % num_segments
    f = bm.faces.new((rachis_rings[0][1][j_next], rachis_rings[0][1][j], v_base_center))
    f.material_index = 0

# Cap tip of rachis stalk
tip_p, _, _, _ = get_rachis_frame(1.0)
v_tip_center = bm.verts.new(tip_p)
for j in range(num_segments):
    j_next = (j + 1) % num_segments
    f = bm.faces.new((rachis_rings[-1][1][j], rachis_rings[-1][1][j_next], v_tip_center))
    f.material_index = 1


# --- 2. BUILD PINNATE LEAFLETS ---
num_pairs = 56

for i in range(num_pairs):
    for side in (-1, 1):  # -1 = Left side (-X), +1 = Right side (+X)
        # Slight natural alternation between left and right side leaflets
        t_offset = 0.0035 if side == 1 else 0.0
        t = 0.125 + (i / (num_pairs - 1)) * 0.84 + t_offset
        if t > 0.985:
            continue
            
        p, T, B, N = get_rachis_frame(t)
        radius = 0.038 * ((1.0 - t) ** 0.7) + 0.0025
        
        # Leaflet length profile along the frond length
        if t < 0.24:
            env = math.sin(((t - 0.125) / 0.115) * (math.pi / 2.0))
        elif t < 0.68:
            env = 1.0 - 0.18 * (t - 0.24)
        else:
            env = 0.92 * (((0.985 - t) / 0.305) ** 1.15)
            
        env = max(0.03, env)
        leaf_length = 0.76 * env
        
        # Angles: forward angle (pointing toward tip) and upward canopy V-angle
        fwd_angle = math.radians(52.0 - 32.0 * t)
        up_angle = math.radians(28.0 - 18.0 * t + 3.5 * math.sin(i * 0.75))
        
        # Unit direction of leaflet growth
        D = (side * math.cos(fwd_angle) * math.cos(up_angle) * B +
             math.sin(fwd_angle) * math.cos(up_angle) * T +
             math.sin(up_angle) * N).normalized()
             
        N_leaf = T.cross(D).normalized()
        W_dir = D.cross(N_leaf).normalized()
        
        # Leaflet attachment point on rachis surface
        p_attach = p + side * radius * B
        
        # Generate geometry along the length of individual leaflet
        S = 10  # Longitudinal segments per leaflet
        ring_verts = []
        v_tip = None
        
        for k in range(S + 1):
            s = k / S  # 0.0 to 1.0
            
            # Droop curve along leaflet length
            droop = -0.34 * (s ** 2.1) * (leaf_length / 0.75)
            p_fold = p_attach + s * leaf_length * D + droop * N
            
            if k == S:
                # Pointed leaflet apex
                v_tip = bm.verts.new(p_fold)
            else:
                # Leaflet width profile (widest at 25% length, tapering to tip)
                w_max = 0.032 * math.sqrt(env)
                w = w_max * math.sin(math.pi * (s ** 0.55)) * (1.0 - 0.86 * s)
                if k == 0:
                    w = 0.32 * w_max
                    
                # V-shape crease depth along midrib
                h = 0.36 * w
                
                p_left = p_fold + w * W_dir
                p_right = p_fold - w * W_dir
                p_mid = p_fold - h * N_leaf
                
                vl = bm.verts.new(p_left)
                vm = bm.verts.new(p_mid)
                vr = bm.verts.new(p_right)
                ring_verts.append((vl, vm, vr))
                
        # Connect leaflet faces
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

# Ensure object is selected and active at origin
obj.select_set(True)
bpy.context.view_layer.objects.active = obj