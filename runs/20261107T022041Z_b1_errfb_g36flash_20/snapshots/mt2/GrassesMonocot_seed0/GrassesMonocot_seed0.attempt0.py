import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Quaternion

# Clear existing objects and meshes
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)

random.seed(101)

# Main container for created mesh parts
created_objects = []

# --- 1. Stem Curve Function ---
TOTAL_HEIGHT = 1.15

def get_stem_point(t):
    """
    Returns position, tangent, normal, and binormal at normalized height t in [0, 1].
    Includes a natural, gentle wild grass curve.
    """
    z = t * TOTAL_HEIGHT
    # Natural S-curve bend with gravity leaning
    x = 0.09 * (t ** 1.8) + 0.02 * math.sin(t * math.pi * 2.5)
    y = 0.04 * (t ** 2.0) + 0.015 * math.cos(t * math.pi * 1.8)
    
    pos = Vector((x, y, z))
    
    # Finite difference for tangent
    dt = 0.001
    t2 = min(1.0, t + dt)
    z2 = t2 * TOTAL_HEIGHT
    x2 = 0.09 * (t2 ** 1.8) + 0.02 * math.sin(t2 * math.pi * 2.5)
    y2 = 0.04 * (t2 ** 2.0) + 0.015 * math.cos(t2 * math.pi * 1.8)
    pos2 = Vector((x2, y2, z2))
    
    tangent = (pos2 - pos).normalized()
    if tangent.length == 0:
        tangent = Vector((0, 0, 1))
        
    # Standard frame orientation
    up = Vector((0, 0, 1))
    normal = tangent.cross(up)
    if normal.length < 1e-4:
        normal = Vector((1, 0, 0))
    else:
        normal.normalize()
    binormal = tangent.cross(normal).normalized()
    
    return pos, tangent, normal, binormal

def get_stem_radius(t):
    """Base radius tapering towards top with swollen node joints."""
    r_base = 0.011
    r_top = 0.0022
    r = r_base * (1.0 - t * 0.8) + r_top * (t * 0.8)
    
    # Stem nodes (swollen joints)
    node_positions = [0.15, 0.32, 0.50, 0.68]
    for n_t in node_positions:
        dist = abs(t - n_t)
        if dist < 0.018:
            factor = 1.0 + 0.35 * math.cos((dist / 0.018) * (math.pi / 2))
            r *= factor
            break
    return r

# --- 2. Build Stem Geometry ---
def build_stem():
    bm = bmesh.new()
    steps = 70
    sides = 10
    
    ring_verts_history = []
    
    for i in range(steps + 1):
        t = i / steps
        pos, tangent, normal, binormal = get_stem_point(t)
        radius = get_stem_radius(t)
        
        ring_verts = []
        for j in range(sides):
            angle = (2.0 * math.pi * j) / sides
            offset = (math.cos(angle) * normal + math.sin(angle) * binormal) * radius
            v = bm.verts.new(pos + offset)
            ring_verts.append(v)
            
        ring_verts_history.append(ring_verts)
        
    # Connect rings with quads
    for i in range(steps):
        r1 = ring_verts_history[i]
        r2 = ring_verts_history[i + 1]
        for j in range(sides):
            j_next = (j + 1) % sides
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
            
    # Cap base
    bm.faces.new(ring_verts_history[0][::-1])
    # Cap tip
    bm.faces.new(ring_verts_history[-1])
    
    mesh = bpy.data.meshes.new("StemMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Stem", mesh)
    bpy.context.collection.objects.link(obj)
    created_objects.append(obj)
    return obj

# --- 3. Build Leaf Geometry ---
def build_leaf(attach_t, azimuth_angle, leaf_length, max_width):
    bm = bmesh.new()
    
    pos, tangent, normal, binormal = get_stem_point(attach_t)
    stem_r = get_stem_radius(attach_t)
    
    # Direction vectors for leaf base
    rot_az = Quaternion(tangent, azimuth_angle)
    out_dir = (rot_az @ normal).normalized()
    side_dir = tangent.cross(out_dir).normalized()
    
    # 1. Leaf Sheath wrapping around stem base
    sheath_length = 0.075
    sheath_steps = 10
    sheath_sides = 8
    sheath_rings = []
    
    for s in range(sheath_steps + 1):
        st_frac = s / sheath_steps
        curr_t = max(0.001, attach_t - (1.0 - st_frac) * (sheath_length / TOTAL_HEIGHT))
        c_pos, c_tan, c_norm, c_binorm = get_stem_point(curr_t)
        c_rad = get_stem_radius(curr_t) * 1.08
        
        ring = []
        # C-shaped open cylinder wrapping around stem
        for j in range(sheath_sides):
            a_frac = (j / (sheath_sides - 1)) - 0.5
            angle = azimuth_angle + a_frac * (math.pi * 1.4)
            rot_a = Quaternion(c_tan, angle)
            offset = (rot_a @ c_norm) * c_rad
            v = bm.verts.new(c_pos + offset)
            ring.append(v)
        sheath_rings.append(ring)
        
    for s in range(sheath_steps):
        r1 = sheath_rings[s]
        r2 = sheath_rings[s + 1]
        for j in range(sheath_sides - 1):
            bm.faces.new([r1[j], r1[j+1], r2[j+1], r2[j]])
            
    # 2. Leaf Blade
    length_steps = 28
    width_verts_count = 5  # Left edge, left mid, center midrib, right mid, right edge
    
    blade_rings_top = []
    blade_rings_bot = []
    
    curr_pos = pos + out_dir * stem_r
    curr_dir = (out_dir * 0.8 + tangent * 0.6).normalized()
    curr_side = tangent.cross(curr_dir).normalized()
    
    for i in range(length_steps + 1):
        u = i / length_steps
        
        # Leaf width profile (tapering to point)
        width = max_width * math.sin(math.pi * (u ** 0.55)) * ((1.0 - u) ** 0.85)
        if i == length_steps:
            width = 0.0001
            
        thickness = (0.00075 * (1.0 - 0.7 * u)) if i < length_steps else 0.0001
        
        # Calculate leaf spine curve
        step_len = leaf_length / length_steps
        # Gravity droop increases towards tip
        droop_force = Vector((0, 0, -1)) * (0.002 * (u ** 1.8) + 0.0008)
        # Slight natural twist & lateral arch
        curl = curr_side * (0.0004 * math.sin(u * math.pi * 2.0))
        
        curr_dir = (curr_dir + droop_force + curl).normalized()
        curr_side = Vector((0, 0, 1)).cross(curr_dir)
        if curr_side.length < 1e-4:
            curr_side = side_dir
        else:
            curr_side.normalize()
        curr_up = curr_dir.cross(curr_side).normalized()
        
        curr_pos += curr_dir * step_len
        
        # Cross section vertices (V-shape midrib profile)
        top_verts = []
        bot_verts = []
        
        offsets = [-1.0, -0.5, 0.0, 0.5, 1.0]
        for idx, w_factor in enumerate(offsets):
            w_pos = w_factor * (width / 2.0)
            
            # Midrib crease depth (V-channel shape)
            v_depth = -0.22 * width * (1.0 - abs(w_factor))
            
            # Top surface vertex
            p_top = curr_pos + curr_side * w_pos + curr_up * (v_depth + thickness / 2.0)
            # Bottom surface vertex
            p_bot = curr_pos + curr_side * w_pos + curr_up * (v_depth - thickness / 2.0)
            
            top_verts.append(bm.verts.new(p_top))
            bot_verts.append(bm.verts.new(p_bot))
            
        blade_rings_top.append(top_verts)
        blade_rings_bot.append(bot_verts)

    # Build faces for leaf blade (solid volume mesh)
    for i in range(length_steps):
        t1 = blade_rings_top[i]
        t2 = blade_rings_top[i + 1]
        b1 = blade_rings_bot[i]
        b2 = blade_rings_bot[i + 1]
        
        for j in range(width_verts_count - 1):
            # Top faces
            bm.faces.new([t1[j], t2[j], t2[j+1], t1[j+1]])
            # Bottom faces
            bm.faces.new([b1[j], b1[j+1], b2[j+1], b2[j]])
            
        # Side edge closing faces (Left edge & Right edge)
        bm.faces.new([t1[0], b1[0], b2[0], t2[0]])
        bm.faces.new([t1[-1], t2[-1], b2[-1], b1[-1]])

    # Close base connection to sheath
    t_base = blade_rings_top[0]
    b_base = blade_rings_bot[0]
    bm.faces.new([t_base[0], t_base[-1], b_base[-1], b_base[0]])

    mesh = bpy.data.meshes.new(f"LeafMesh_{attach_t:.2f}")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Leaf", mesh)
    bpy.context.collection.objects.link(obj)
    created_objects.append(obj)
    return obj

# --- 4. Build Seed Head / Inflorescence Spikelets ---
def build_spikelet(origin, direction, scale=1.0):
    bm = bmesh.new()
    
    dir_norm = direction.normalized()
    up = Vector((0, 0, 1))
    side = dir_norm.cross(up)
    if side.length < 1e-4:
        side = Vector((1, 0, 0))
    else:
        side.normalize()
    up = side.cross(dir_norm).normalized()
    
    # 1. Pedicel (tiny stem attachment)
    pedicel_len = 0.012 * scale
    pedicel_rad = 0.0006 * scale
    p_steps = 4
    p_rings = []
    
    for i in range(p_steps + 1):
        frac = i / p_steps
        pos = origin + dir_norm * (pedicel_len * frac)
        ring = []
        for j in range(5):
            ang = j * (2 * math.pi / 5)
            off = (side * math.cos(ang) + up * math.sin(ang)) * pedicel_rad
            ring.append(bm.verts.new(pos + off))
        p_rings.append(ring)
        
    for i in range(p_steps):
        for j in range(5):
            j_n = (j + 1) % 5
            bm.faces.new([p_rings[i][j], p_rings[i][j_n], p_rings[i+1][j_n], p_rings[i+1][j]])
            
    # 2. Grain Husk / Lemma (flattened seed pod)
    husk_base = origin + dir_norm * pedicel_len
    husk_len = 0.018 * scale
    husk_steps = 8
    husk_rings = []
    
    for i in range(husk_steps + 1):
        u = i / husk_steps
        pos = husk_base + dir_norm * (husk_len * u)
        # Flattened oval seed shape
        rx = 0.0022 * math.sin(math.pi * u**0.7) * scale
        ry = 0.0011 * math.sin(math.pi * u**0.7) * scale
        
        ring = []
        for j in range(8):
            ang = j * (2 * math.pi / 8)
            off = side * (math.cos(ang) * rx) + up * (math.sin(ang) * ry)
            ring.append(bm.verts.new(pos + off))
        husk_rings.append(ring)
        
    for i in range(husk_steps):
        for j in range(8):
            j_n = (j + 1) % 8
            bm.faces.new([husk_rings[i][j], husk_rings[i][j_n], husk_rings[i+1][j_n], husk_rings[i+1][j]])
            
    # 3. Awn (long thin bristle tip extending from spikelet)
    awn_base = husk_base + dir_norm * husk_len
    awn_dir = (dir_norm * 0.85 + up * 0.15).normalized()
    awn_len = 0.035 * scale
    awn_steps = 6
    awn_verts = []
    
    for i in range(awn_steps + 1):
        u = i / awn_steps
        pos = awn_base + awn_dir * (awn_len * u) + side * (0.001 * math.sin(u * math.pi))
        rad = 0.0005 * (1.0 - u) * scale + 0.0001
        
        # 3-sided thin bristle cross section
        ring = []
        for j in range(3):
            ang = j * (2 * math.pi / 3)
            off = (side * math.cos(ang) + up * math.sin(ang)) * rad
            ring.append(bm.verts.new(pos + off))
        awn_verts.append(ring)
        
    for i in range(awn_steps):
        for j in range(3):
            j_n = (j + 1) % 3
            bm.faces.new([awn_verts[i][j], awn_verts[i][j_n], awn_verts[i+1][j_n], awn_verts[i+1][j]])
            
    # Tip cap
    bm.faces.new(awn_verts[-1])
    
    mesh = bpy.data.meshes.new("SpikeletMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Spikelet", mesh)
    bpy.context.collection.objects.link(obj)
    created_objects.append(obj)
    return obj

def build_inflorescence():
    """Generates a delicate wild grass seed head along the top stem section."""
    start_t = 0.72
    end_t = 0.98
    count = 28
    
    for i in range(count):
        frac = i / (count - 1)
        t = start_t + frac * (end_t - start_t)
        
        pos, tangent, normal, binormal = get_stem_point(t)
        
        # Golden ratio spiral arrangement
        azimuth = i * 2.39996  
        rot_az = Quaternion(tangent, azimuth)
        out_dir = (rot_az @ normal).normalized()
        
        # Angle pointing outwards and upwards
        spike_dir = (out_dir * 0.5 + tangent * 0.85).normalized()
        
        # Scale slightly smaller near top tip
        scale = (1.0 - 0.4 * frac) * random.uniform(0.85, 1.15)
        
        build_spikelet(pos, spike_dir, scale=scale)

# --- 5. Generate All Parts ---
# Stem
build_stem()

# Elongated leaves branching alternately along height
leaf_configs = [
    # (attach_t, azimuth_angle, leaf_length, max_width)
    (0.15, math.radians(10),   0.45, 0.022),
    (0.28, math.radians(160),  0.42, 0.021),
    (0.42, math.radians(330),  0.38, 0.019),
    (0.56, math.radians(140),  0.32, 0.016),
    (0.68, math.radians(300),  0.25, 0.013),
]

for config in leaf_configs:
    build_leaf(*config)

# Seed head top cluster
build_inflorescence()

# --- 6. Combine into Single Object & Apply Smooth Shading ---
bpy.ops.object.select_all(action='DESELECT')
for obj in created_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = created_objects[0]
bpy.ops.object.join()

final_grass_stalk = bpy.context.active_object
final_grass_stalk.name = "GrassStalk"

# Ensure smooth shading on all faces
mesh = final_grass_stalk.data
mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
mesh.update()

# Clear selection and leave only the final object active
bpy.ops.object.select_all(action='DESELECT')
final_grass_stalk.select_set(True)
bpy.context.view_layer.objects.active = final_grass_stalk
