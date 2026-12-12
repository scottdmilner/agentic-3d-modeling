import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear default scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

def build_stem(bm, pts, base_radius=0.0065, top_radius=0.002, segments=8):
    """Creates a smooth continuous round stem tapering towards the tip."""
    num_pts = len(pts)
    prev_ring = None
    
    for i, pt in enumerate(pts):
        t = i / (num_pts - 1)
        r = base_radius * (1.0 - t * 0.7)
        
        if i < num_pts - 1:
            tangent = (pts[i+1] - pt).normalized()
        else:
            tangent = (pt - pts[i-1]).normalized()
            
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.9:
            up = Vector((1, 0, 0))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()
        
        ring = []
        for s in range(segments):
            angle = 2.0 * math.pi * s / segments
            off = (normal * math.cos(angle) + binormal * math.sin(angle)) * r
            ring.append(bm.verts.new(pt + off))
            
        if prev_ring:
            for s in range(segments):
                s_next = (s + 1) % segments
                bm.faces.new([prev_ring[s], prev_ring[s_next], ring[s_next], ring[s]])
        prev_ring = ring

def build_leaf(bm, start_pos, direction, length=0.32, max_width=0.022, thickness=0.0012, segments=14):
    """Creates an arching, ribbon leaf blade with thickness and crease."""
    dir_norm = Vector((direction.x, direction.y, 0.25)).normalized()
    side = dir_norm.cross(Vector((0, 0, 1))).normalized()
    
    pos = start_pos.copy()
    prev_top, prev_bot = [], []

    for i in range(segments + 1):
        t = i / segments
        
        if t < 0.12:
            w = max_width * (0.3 + 0.7 * (t / 0.12))
        else:
            w = max_width * ((1.0 - t) ** 1.3)
        w = max(w, 0.0008)
        
        bend = Vector((0, 0, -0.22 * (t ** 1.7)))
        dir_norm = (dir_norm + bend).normalized()
        side = dir_norm.cross(Vector((0, 0, 1))).normalized()
        if side.length < 0.01:
            side = Vector((1, 0, 0))
            
        normal = dir_norm.cross(side).normalized()
        
        p_mid = pos - normal * (w * 0.18)
        p_left = pos - side * (w * 0.5)
        p_right = pos + side * (w * 0.5)
        
        off_z = normal * thickness
        v_left = bm.verts.new(p_left)
        v_mid = bm.verts.new(p_mid)
        v_right = bm.verts.new(p_right)
        
        v_left_b = bm.verts.new(p_left + off_z)
        v_mid_b = bm.verts.new(p_mid + off_z)
        v_right_b = bm.verts.new(p_right + off_z)
        
        curr_top = [v_left, v_mid, v_right]
        curr_bot = [v_left_b, v_mid_b, v_right_b]
        
        if prev_top:
            bm.faces.new([prev_top[0], curr_top[0], curr_top[1], prev_top[1]])
            bm.faces.new([prev_top[1], curr_top[1], curr_top[2], prev_top[2]])
            bm.faces.new([prev_bot[1], curr_bot[1], curr_bot[0], prev_bot[0]])
            bm.faces.new([prev_bot[2], curr_bot[2], curr_bot[1], prev_bot[1]])
            
        prev_top = curr_top
        prev_bot = curr_bot
        pos += dir_norm * (length / segments)

def build_grain_kernel(bm, pos, rot_mat, size=Vector((0.0045, 0.0065, 0.013))):
    """Generates a plump mature wheat grain kernel."""
    steps_u, steps_v = 6, 6
    grid = []
    
    for iv in range(steps_v + 1):
        v_frac = iv / steps_v
        z = (v_frac - 0.5) * size.z
        rad = math.sin(v_frac * math.pi) ** 0.65
        
        row = []
        for iu in range(steps_u):
            u_angle = iu * 2.0 * math.pi / steps_u
            x = math.cos(u_angle) * size.x * rad
            y = math.sin(u_angle) * size.y * rad
            if y > 0 and abs(x) < size.x * rad * 0.5:
                y *= 0.45
            local_p = Vector((x, y, z))
            row.append(bm.verts.new(pos + rot_mat @ local_p))
        grid.append(row)
        
    for iv in range(steps_v):
        for iu in range(steps_u):
            iu_next = (iu + 1) % steps_u
            bm.faces.new([grid[iv][iu], grid[iv][iu_next], grid[iv+1][iu_next], grid[iv+1][iu]])

def build_awn(bm, start_pos, direction, length=0.08, radius=0.0006, segments=5):
    """Generates a long bristle extending from floret tip."""
    dir_norm = direction.normalized()
    side = dir_norm.cross(Vector((0, 0, 1))).normalized()
    if side.length < 0.01:
        side = Vector((1, 0, 0))
    up = dir_norm.cross(side).normalized()
    
    pos = start_pos.copy()
    prev_ring = None
    curve_dir = (side * (random.random() - 0.5) + Vector((0, 0, 0.35))).normalized()
    
    for i in range(segments + 1):
        t = i / segments
        r = max(radius * ((1.0 - t) ** 0.8), 0.0001)
        p = pos + curve_dir * (0.006 * (t**1.5))
        
        ring = []
        for k in range(3):
            ang = k * 2.0 * math.pi / 3.0
            v_pos = p + (side * math.cos(ang) + up * math.sin(ang)) * r
            ring.append(bm.verts.new(v_pos))
            
        if prev_ring:
            for k in range(3):
                k_next = (k + 1) % 3
                bm.faces.new([prev_ring[k], prev_ring[k_next], ring[k_next], ring[k]])
        prev_ring = ring
        pos += dir_norm * (length / segments)

def build_spikelet(bm, pos, facing_dir, up_dir, scale=1.0):
    """Builds a spikelet containing florets with sweeping awns."""
    side_dir = facing_dir.cross(up_dir).normalized()
    rot_mat = Matrix([
        [side_dir.x, facing_dir.x, up_dir.x],
        [side_dir.y, facing_dir.y, up_dir.y],
        [side_dir.z, facing_dir.z, up_dir.z]
    ])
    
    floret_offsets = [
        Vector((-0.0028, 0.002, 0.001)) * scale,
        Vector((0.0028, 0.002, 0.001)) * scale,
        Vector((-0.0018, 0.0035, 0.008)) * scale,
        Vector((0.0018, 0.0035, 0.008)) * scale,
    ]
    
    for idx, f_off in enumerate(floret_offsets):
        f_pos = pos + rot_mat @ f_off
        tilt = 0.22 * (-1.0 if idx % 2 == 0 else 1.0)
        grain_rot = rot_mat @ Matrix.Rotation(tilt, 3, 'Y')
        
        build_grain_kernel(bm, f_pos, grain_rot, size=Vector((0.0042, 0.006, 0.012)) * scale)
        awn_base = f_pos + grain_rot @ Vector((0, 0, 0.006 * scale))
        awn_dir = (up_dir * 0.85 + facing_dir * 0.2 + side_dir * (0.12 if idx % 2 == 0 else -0.12)).normalized()
        build_awn(bm, awn_base, awn_dir, length=(0.07 + random.uniform(-0.008, 0.008)) * scale)

def build_wheat_ear(bm, ear_pts):
    """Constructs the full grain-bearing ear tightly around the stem rachis."""
    num_rows = 18
    n_pts = len(ear_pts)
    
    for row in range(num_rows):
        t = row / (num_rows - 1)
        idx = int(t * (n_pts - 1))
        p = ear_pts[idx]
        
        if idx < n_pts - 1:
            up_dir = (ear_pts[idx+1] - ear_pts[idx]).normalized()
        else:
            up_dir = (ear_pts[idx] - ear_pts[idx-1]).normalized()
            
        envelope = math.sin(t * math.pi)**0.45
        envelope = max(envelope, 0.45)
        
        angle = row * math.pi + (row * 0.15)
        ref = Vector((1, 0, 0)) if abs(up_dir.z) < 0.9 else Vector((0, 1, 0))
        ortho1 = up_dir.cross(ref).normalized()
        ortho2 = up_dir.cross(ortho1).normalized()
        facing_dir = (ortho1 * math.cos(angle) + ortho2 * math.sin(angle)).normalized()
        
        sp_pos = p + facing_dir * (0.002 * envelope)
        build_spikelet(bm, sp_pos, facing_dir, up_dir, scale=envelope)

def create_tiller(bm, base_pos, height=0.85, tilt_angle=0.1, tilt_dir_angle=0.0, seed=1):
    """Creates a complete tiller with uninterrupted stem from ground to tip."""
    random.seed(seed)
    num_pts = 40
    ctrl_pts = []
    
    dir_vec = Vector((math.cos(tilt_dir_angle), math.sin(tilt_dir_angle), 0.0))
    
    for i in range(num_pts):
        t = i / (num_pts - 1)
        z = t * height
        lean = (t ** 1.8) * math.sin(tilt_angle) * height
        ctrl_pts.append(base_pos + Vector((dir_vec.x * lean, dir_vec.y * lean, z)))
        
    ear_split = int(num_pts * 0.70)
    
    # Stem runs continuously through full length to eliminate floating ears
    build_stem(bm, ctrl_pts, base_radius=0.0065, top_radius=0.002, segments=8)
    
    # Arching leaves along lower stem
    leaf_nodes = [int(ear_split * 0.25), int(ear_split * 0.52), int(ear_split * 0.78)]
    for idx_n, l_idx in enumerate(leaf_nodes):
        node_p = ctrl_pts[l_idx]
        l_ang = tilt_dir_angle + (idx_n * 2.2) + random.uniform(-0.2, 0.2)
        l_dir = Vector((math.cos(l_ang), math.sin(l_ang), 0.0))
        build_leaf(bm, node_p, l_dir, length=0.28 + idx_n*0.04, max_width=0.022)
        
    # Grain ear surrounding the upper rachis portion
    build_wheat_ear(bm, ctrl_pts[ear_split:])

def create_wheat_material():
    """Warm amber golden-brown material for mature wheat plant."""
    mat = bpy.data.materials.new(name="WarmAmberWheat")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        if 'Base Color' in bsdf.inputs:
            bsdf.inputs['Base Color'].default_value = (0.50, 0.22, 0.03, 1.0)
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.55
        if 'Subsurface Weight' in bsdf.inputs:
            bsdf.inputs['Subsurface Weight'].default_value = 0.0
    return mat

mesh = bpy.data.meshes.new("WheatPlantMesh")
bm = bmesh.new()

# Create main tiller and 2 secondary tillers
create_tiller(bm, base_pos=Vector((0, 0, 0)), height=0.88, tilt_angle=0.08, tilt_dir_angle=0.4, seed=42)
create_tiller(bm, base_pos=Vector((-0.015, 0.01, 0)), height=0.80, tilt_angle=0.20, tilt_dir_angle=2.8, seed=123)
create_tiller(bm, base_pos=Vector((0.016, -0.012, 0)), height=0.76, tilt_angle=0.22, tilt_dir_angle=-1.1, seed=999)

for face in bm.faces:
    face.smooth = True

bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("WheatPlant", mesh)
bpy.context.collection.objects.link(obj)

mat = create_wheat_material()
obj.data.materials.append(mat)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)