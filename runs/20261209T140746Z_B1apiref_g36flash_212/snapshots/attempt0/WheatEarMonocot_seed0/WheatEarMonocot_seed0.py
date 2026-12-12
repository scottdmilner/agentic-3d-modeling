import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Reset random seed for reproducible organic variation
random.seed(42)

# 1. Clear existing scene completely
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.cursor.location = (0, 0, 0)

# 2. Create target mesh object
mesh = bpy.data.meshes.new("Wheat_Ear_Mesh")
obj = bpy.data.objects.new("Wheat_Ear", mesh)
bpy.context.collection.objects.link(obj)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)

bm = bmesh.new()

# --- Helper Math & Transformation Functions ---

def get_spine_point(t):
    """Calculates position along the curved stem/rachis spine (t from 0.0 to 1.0)."""
    z = t * 0.28  # Total height ~ 28 cm
    # Graceful arc curvature
    x = 0.022 * (t ** 1.7)
    y = 0.007 * math.sin(t * math.pi * 1.1)
    return Vector((x, y, z))

def get_spine_tangent(t):
    """Calculates normalized tangent vector along spine curve."""
    dt = 0.001
    t0 = max(0.0, t - dt)
    t1 = min(1.0, t + dt)
    p0 = get_spine_point(t0)
    p1 = get_spine_point(t1)
    return (p1 - p0).normalized()

def make_transform_matrix(position, direction_z, direction_y):
    """Creates a 4x4 transformation matrix from origin position and orientation axes."""
    z_axis = direction_z.normalized()
    y_axis = (direction_y - direction_y.dot(z_axis) * z_axis).normalized()
    x_axis = y_axis.cross(z_axis).normalized()
    
    return Matrix((
        (x_axis.x, y_axis.x, z_axis.x, position.x),
        (x_axis.y, y_axis.y, z_axis.y, position.y),
        (x_axis.z, y_axis.z, z_axis.z, position.z),
        (0.0,       0.0,       0.0,       1.0)
    ))

# --- Procedural Geometry Generators ---

def build_stem_and_rachis(bm, num_steps=80):
    """Builds the main stem and textured rachis spine."""
    prev_ring = []
    sides = 8
    
    for i in range(num_steps + 1):
        t = i / num_steps
        pos = get_spine_point(t)
        tangent = get_spine_tangent(t)
        
        ref = Vector((0, 1, 0)) if abs(tangent.y) < 0.85 else Vector((1, 0, 0))
        normal = tangent.cross(ref).normalized()
        binormal = tangent.cross(normal).normalized()
        
        z_pos = pos.z
        if z_pos < 0.09:
            # Stem base region
            r = 0.0017 * (1.0 - 0.08 * t)
        else:
            # Rachis region (tapering upwards)
            r_t = (z_pos - 0.09) / (0.28 - 0.09)
            r = 0.0015 * (1.0 - 0.55 * r_t)
            
            # Subtle zig-zag displacement matching spikelet attachment nodes
            pulse = math.sin(r_t * 22 * math.pi)
            angle_side = int(r_t * 22) * math.pi
            pos += normal * (0.00035 * pulse * math.cos(angle_side))
            
        ring = []
        for s in range(sides):
            ang = s / sides * math.pi * 2
            v_off = (normal * math.cos(ang) + binormal * math.sin(ang)) * r
            v = bm.verts.new(pos + v_off)
            ring.append(v)
            
        if prev_ring:
            for s in range(sides):
                s_next = (s + 1) % sides
                bm.faces.new([prev_ring[s], ring[s], ring[s_next], prev_ring[s_next]])
        prev_ring = ring
        
    bm.faces.new(prev_ring)  # Cap stem tip

def add_chaff_scale(bm, matrix, length=0.010, width=0.0038, depth=0.0022, thickness=0.0003, is_glume=False):
    """Generates a boat-shaped solid scale (glume or lemma chaff)."""
    v_steps = 7
    u_steps = 5
    
    grid_outer = []
    grid_inner = []
    
    for i in range(v_steps + 1):
        v = i / v_steps
        w = width * (math.sin(math.pi * (v ** 0.55)) if v > 0 else 0.15)
        d = depth * math.sin(math.pi * (v ** 0.85))
        z = v * length
        
        y_keel = 0.0005 * math.sin(math.pi * v) if is_glume else 0.0
        
        row_out = []
        row_in = []
        for j in range(u_steps + 1):
            u = (j / u_steps - 0.5) * 2.0
            ang = u * (math.pi * 0.43)
            
            x = w * math.sin(ang)
            y = d * math.cos(ang) - depth * 0.25 + y_keel * (1.0 - abs(u))
            y += 0.0007 * (v ** 2)  # Slight forward cup
            
            p_out = Vector((x, y, z))
            nx = math.sin(ang)
            ny = math.cos(ang)
            p_in = p_out - Vector((nx * thickness, ny * thickness, 0))
            
            row_out.append(bm.verts.new(matrix @ p_out))
            row_in.append(bm.verts.new(matrix @ p_in))
            
        grid_outer.append(row_out)
        grid_inner.append(row_in)
        
    # Generate shell faces
    for i in range(v_steps):
        for j in range(u_steps):
            bm.faces.new([grid_outer[i][j], grid_outer[i+1][j], grid_outer[i+1][j+1], grid_outer[i][j+1]])
            bm.faces.new([grid_inner[i][j], grid_inner[i][j+1], grid_inner[i+1][j+1], grid_inner[i+1][j]])
            
    # Rim borders
    for i in range(v_steps):
        bm.faces.new([grid_outer[i][0], grid_inner[i][0], grid_inner[i+1][0], grid_outer[i+1][0]])
        bm.faces.new([grid_outer[i][-1], grid_outer[i+1][-1], grid_inner[i+1][-1], grid_inner[i][-1]])
        
    for j in range(u_steps):
        bm.faces.new([grid_outer[-1][j], grid_outer[-1][j+1], grid_inner[-1][j+1], grid_inner[-1][j]])
        bm.faces.new([grid_outer[0][j], grid_inner[0][j], grid_inner[0][j+1], grid_outer[0][j+1]])
        
    # Return world tip location and direction for awn attachment
    tip_local = Vector((0, depth * 0.75 + 0.0007, length))
    tip_world = matrix @ tip_local
    dir_local = Vector((0, 0.25, 1.0)).normalized()
    dir_world = (matrix.to_3x3() @ dir_local).normalized()
    
    return tip_world, dir_world

def add_grain(bm, matrix, scale=1.0):
    """Generates a plump grain kernel nested inside the floret."""
    rings = 6
    sectors = 8
    grain_verts = []
    
    length = 0.0058 * scale
    rad_x = 0.0014 * scale
    rad_y = 0.0012 * scale
    
    for i in range(rings + 1):
        v = i / rings
        z = (v - 0.5) * length
        r_fac = math.sin(math.pi * v) ** 0.65
        
        ring = []
        for j in range(sectors):
            u = j / sectors * math.pi * 2
            x = rad_x * r_fac * math.sin(u)
            y = rad_y * r_fac * math.cos(u)
            
            # Ventral groove crease
            if y < 0 and abs(x) < rad_x * r_fac * 0.6:
                y += 0.00035 * scale * (1.0 - (x / (rad_x * r_fac * 0.6 + 1e-6))**2)
                
            co = matrix @ Vector((x, y, z))
            ring.append(bm.verts.new(co))
        grain_verts.append(ring)
        
    for i in range(rings):
        for j in range(sectors):
            j_next = (j + 1) % sectors
            bm.faces.new([grain_verts[i][j], grain_verts[i+1][j], grain_verts[i+1][j_next], grain_verts[i][j_next]])

def add_awn(bm, start_pos, start_dir, length=0.05, flare_vec=Vector((0,0,0)), base_r=0.00032, tip_r=0.00005, steps=10):
    """Generates a long, fine slender awn bristle extending from lemma tip."""
    dir_v = start_dir.normalized()
    ref = Vector((0, 1, 0)) if abs(dir_v.y) < 0.85 else Vector((1, 0, 0))
    side_v = dir_v.cross(ref).normalized()
    up_v = dir_v.cross(side_v).normalized()
    
    sides = 4
    prev_ring = []
    
    for i in range(steps + 1):
        t = i / steps
        r = base_r * (1.0 - t * 0.82) + tip_r * (t * 0.82)
        
        # Upward and outward sweeping curve
        curve_offset = flare_vec * (0.014 * (t ** 1.5)) + Vector((0, 0, 0.008 * (t ** 1.2)))
        pos = start_pos + dir_v * (length * t) + curve_offset
        
        ring = []
        for s in range(sides):
            ang = s / sides * math.pi * 2 + math.pi / 4
            v_off = (side_v * math.cos(ang) + up_v * math.sin(ang)) * r
            v = bm.verts.new(pos + v_off)
            ring.append(v)
            
        if prev_ring:
            for s in range(sides):
                s_next = (s + 1) % sides
                bm.faces.new([prev_ring[s], ring[s], ring[s_next], prev_ring[s_next]])
        prev_ring = ring
        
    bm.faces.new(prev_ring)

def build_all_spikelets(bm):
    """Builds distichously arranged spikelets along the rachis."""
    num_tiers = 22
    z_start = 0.09
    z_end = 0.26
    
    for k in range(num_tiers):
        u = k / (num_tiers - 1)
        t_spine = (z_start + (z_end - z_start) * u) / 0.28
        pos = get_spine_point(t_spine)
        tangent = get_spine_tangent(t_spine)
        
        ref = Vector((0, 1, 0)) if abs(tangent.y) < 0.85 else Vector((1, 0, 0))
        normal = tangent.cross(ref).normalized()
        binormal = tangent.cross(normal).normalized()
        
        # Alternating side alignment (left / right distichous rows)
        side_sign = 1.0 if k % 2 == 0 else -1.0
        side_dir = (normal * side_sign + binormal * (0.12 * random.uniform(-1, 1))).normalized()
        
        # Envelope scale factor (tapering at head top and bottom)
        scale = math.sin(math.pi * (u * 0.82 + 0.12)) ** 0.5
        scale *= random.uniform(0.95, 1.03)
        
        # Spikelet flare angle from rachis
        flare_angle = math.radians(24.0 * scale)
        
        sp_z = (side_dir * math.sin(flare_angle) + tangent * math.cos(flare_angle)).normalized()
        sp_y = tangent
        sp_pos = pos + side_dir * 0.0012
        
        sp_mat = make_transform_matrix(sp_pos, sp_z, sp_y)
        
        # --- 1. Outer Glumes ---
        glume_len = 0.0085 * scale
        glume_w = 0.0034 * scale
        glume_d = 0.0020 * scale
        
        g1_mat = sp_mat @ Matrix.Translation(Vector((-0.0012 * scale, -0.0008, 0.0005))) @ Matrix.Rotation(math.radians(-16), 4, 'Y')
        add_chaff_scale(bm, g1_mat, length=glume_len, width=glume_w, depth=glume_d, is_glume=True)
        
        g2_mat = sp_mat @ Matrix.Translation(Vector((0.0012 * scale, -0.0008, 0.0005))) @ Matrix.Rotation(math.radians(16), 4, 'Y')
        add_chaff_scale(bm, g2_mat, length=glume_len, width=glume_w, depth=glume_d, is_glume=True)
        
        # --- 2. Florets (Kernels + Lemmas + Awns) ---
        floret_configs = [
            (Vector((-0.0015 * scale, 0.0, 0.0018 * scale)), -22, 1.0, 1.0),
            (Vector((0.0015 * scale, 0.0, 0.0028 * scale)), 22, 1.0, 1.0),
            (Vector((-0.0009 * scale, 0.001, 0.0055 * scale)), -12, 0.92, 1.1),
            (Vector((0.0009 * scale, 0.001, 0.0065 * scale)), 12, 0.92, 1.1),
        ]
        
        if 0.15 < u < 0.85:
            floret_configs.append(
                (Vector((0.0, 0.0015, 0.0095 * scale)), 0, 0.80, 0.9)
            )
            
        base_awn_len = (0.038 + 0.035 * (u ** 0.8)) * scale
        
        for fl_off, fl_rot, fl_scale_m, awn_fac in floret_configs:
            f_scale = scale * fl_scale_m
            f_mat = sp_mat @ Matrix.Translation(fl_off) @ Matrix.Rotation(math.radians(fl_rot), 4, 'Y')
            
            # Grain kernel tucked inside
            gr_mat = f_mat @ Matrix.Translation(Vector((0, 0.0005, 0.002 * f_scale)))
            add_grain(bm, gr_mat, scale=f_scale)
            
            # Chaff lemma scale
            lemma_len = 0.0105 * f_scale
            lemma_w = 0.0036 * f_scale
            lemma_d = 0.0022 * f_scale
            tip_pos, tip_dir = add_chaff_scale(bm, f_mat, length=lemma_len, width=lemma_w, depth=lemma_d, is_glume=False)
            
            # Awn bristle
            awn_len = base_awn_len * awn_fac * random.uniform(0.92, 1.08)
            flare_v = (side_dir * side_sign + Vector((0, 0, 0.35))).normalized()
            add_awn(bm, tip_pos, tip_dir, length=awn_len, flare_vec=flare_v)

# --- Execute Procedural Build ---

build_stem_and_rachis(bm)
build_all_spikelets(bm)

# Recalculate mesh normals
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

# Write bmesh into object
bm.to_mesh(mesh)
bm.free()

mesh.update()

# Set smooth shading for all faces
mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
bpy.ops.object.shade_smooth()