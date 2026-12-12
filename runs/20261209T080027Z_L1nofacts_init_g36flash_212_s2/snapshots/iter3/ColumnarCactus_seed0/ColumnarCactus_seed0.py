import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear all existing scene objects and data
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

for collection in (bpy.data.meshes, bpy.data.materials, bpy.data.curves):
    for item in collection:
        collection.remove(item)

# Seed random number generator for reproducible procedural placement
rng = random.Random(42)

# Helper function to create Principled BSDF materials
def create_material(name, base_color, roughness=0.5, subsurface=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = base_color
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = roughness
        if "Subsurface Weight" in bsdf.inputs and subsurface > 0:
            bsdf.inputs["Subsurface Weight"].default_value = subsurface
        elif "Subsurface" in bsdf.inputs and subsurface > 0:
            bsdf.inputs["Subsurface"].default_value = subsurface
    return mat

# Create materials
mat_green = create_material("Cactus_Green", (0.09, 0.30, 0.11, 1.0), roughness=0.55, subsurface=0.12)
mat_white = create_material("Spine_White", (0.94, 0.92, 0.85, 1.0), roughness=0.35)
mat_brown = create_material("Areole_Brown", (0.20, 0.15, 0.10, 1.0), roughness=0.90)

# Create object and mesh
mesh = bpy.data.meshes.new("Saguaro_Mesh")
obj = bpy.data.objects.new("Saguaro_Cactus", mesh)
bpy.context.scene.collection.objects.link(obj)

# Assign material slots
obj.data.materials.append(mat_green) # Slot 0: Cactus Body
obj.data.materials.append(mat_white) # Slot 1: Spines
obj.data.materials.append(mat_brown) # Slot 2: Areole Cushions

bm = bmesh.new()

# Data structures to store spine cluster mounting points (position, normal)
areole_targets = []

# --- 1. BUILD MAIN STEM ---
num_ribs_trunk = 14
pts_per_rib = 4
num_radial_trunk = num_ribs_trunk * pts_per_rib # 56 vertices per ring
height_trunk = 3.4
n_rings_trunk = 75
r_in_trunk = 0.24
r_out_trunk = 0.32

trunk_ring_verts = []

for i in range(n_rings_trunk + 1):
    t = i / n_rings_trunk
    z = height_trunk * t
    
    # Slight organic lean/curve along stem
    center_x = 0.03 * math.sin(t * math.pi * 1.5)
    center_y = 0.02 * math.cos(t * math.pi * 1.2)
    
    # Radius scaling (bottom taper & top dome cap)
    scale = 1.0
    if z < 0.4:
        u = z / 0.4
        scale = 0.45 + 0.55 * math.sin(u * math.pi / 2.0)
    elif z > 2.8:
        u = (z - 2.8) / (height_trunk - 2.8)
        scale = math.sqrt(max(0.001, 1.0 - u * u))
        
    ring = []
    for j in range(num_radial_trunk):
        angle = 2.0 * math.pi * j / num_radial_trunk
        phi = num_ribs_trunk * angle
        
        # Rib profile modulation (sharper crests, rounded valleys)
        w = math.cos(phi)
        r_factor = math.pow((w + 1.0) / 2.0, 0.75)
        r = (r_in_trunk + (r_out_trunk - r_in_trunk) * r_factor) * scale
        
        vx = center_x + r * math.cos(angle)
        vy = center_y + r * math.sin(angle)
        vz = z
        
        v = bm.verts.new((vx, vy, vz))
        ring.append(v)
        
    trunk_ring_verts.append(ring)
    
    # Create quad faces between adjacent rings
    if i > 0:
        prev_ring = trunk_ring_verts[i - 1]
        curr_ring = trunk_ring_verts[i]
        for j in range(num_radial_trunk):
            jn = (j + 1) % num_radial_trunk
            f = bm.faces.new([prev_ring[j], prev_ring[jn], curr_ring[jn], curr_ring[j]])
            f.material_index = 0

    # Collect areole targets along rib crests (j = 0, 4, 8, ...)
    if 0.25 <= z <= 3.25 and (i % 2 == 0):
        for k in range(num_ribs_trunk):
            j_crest = k * pts_per_rib
            v_crest = ring[j_crest]
            
            # Compute outward normal for crest
            angle_crest = 2.0 * math.pi * j_crest / num_radial_trunk
            nx = math.cos(angle_crest)
            ny = math.sin(angle_crest)
            nz = 0.0
            if z > 2.8:
                nz = (z - 2.8) / (height_trunk - 2.8) * 0.8
            normal = Vector((nx, ny, nz)).normalized()
            
            areole_targets.append((v_crest.co.copy(), normal))

# Cap top dome of main stem
top_ring = trunk_ring_verts[-1]
top_center = bm.verts.new((0.03 * math.sin(1.5 * math.pi), 0.02 * math.cos(1.2 * math.pi), height_trunk))
for j in range(num_radial_trunk):
    jn = (j + 1) % num_radial_trunk
    f = bm.faces.new([top_ring[j], top_ring[jn], top_center])
    f.material_index = 0

# Cap bottom base of main stem
bottom_ring = trunk_ring_verts[0]
bottom_center = bm.verts.new((0.0, 0.0, 0.0))
for j in range(num_radial_trunk):
    jn = (j + 1) % num_radial_trunk
    f = bm.faces.new([bottom_ring[jn], bottom_ring[j], bottom_center])
    f.material_index = 0

# --- 2. BUILD CURVED BRANCH ARM (LOWER-LEFT) ---
# Cubic Bezier centerline control points
P0 = Vector((-0.12, 0.02, 1.10))
P1 = Vector((-0.60, 0.05, 1.05))
P2 = Vector((-0.88, 0.03, 1.60))
P3 = Vector((-0.85, 0.00, 2.35))

def bezier_pt(t):
    u = 1.0 - t
    return u*u*u*P0 + 3*u*u*t*P1 + 3*u*t*t*P2 + t*t*t*P3

def bezier_tangent(t):
    u = 1.0 - t
    d = 3*u*u*(P1 - P0) + 6*u*t*(P2 - P1) + 3*t*t*(P3 - P2)
    return d.normalized()

n_rings_arm = 50
num_ribs_arm = 12
num_radial_arm = num_ribs_arm * pts_per_rib # 48 vertices per ring
r_in_arm = 0.18
r_out_arm = 0.24

# Setup parallel transport frame for curve sweep
curr_tangent = bezier_tangent(0.0)
curr_normal = Vector((0.0, 1.0, 0.0))
curr_binormal = curr_tangent.cross(curr_normal).normalized()
curr_normal = curr_binormal.cross(curr_tangent).normalized()

arm_ring_verts = []

for i in range(n_rings_arm + 1):
    t = i / n_rings_arm
    pos = bezier_pt(t)
    tangent = bezier_tangent(t)
    
    # Transport normal and binormal smoothly along curve
    if i > 0:
        dot = max(-1.0, min(1.0, curr_tangent.dot(tangent)))
        if dot < 0.9999:
            rot_axis = curr_tangent.cross(tangent).normalized()
            rot_angle = math.acos(dot)
            rot_mat = Matrix.Rotation(rot_angle, 3, rot_axis)
            curr_normal = (rot_mat @ curr_normal).normalized()
            curr_binormal = (rot_mat @ curr_binormal).normalized()
        curr_tangent = tangent
        
    # Radius scaling (flare merge at trunk base, dome cap at tip)
    scale = 1.0
    if t < 0.15:
        u = t / 0.15
        scale = 1.35 - 0.35 * math.sin(u * math.pi / 2.0)
    elif t > 0.82:
        u = (t - 0.82) / 0.18
        scale = math.sqrt(max(0.001, 1.0 - u * u))
        
    ring = []
    for j in range(num_radial_arm):
        angle = 2.0 * math.pi * j / num_radial_arm
        phi = num_ribs_arm * angle
        
        w = math.cos(phi)
        r_factor = math.pow((w + 1.0) / 2.0, 0.75)
        r = (r_in_arm + (r_out_arm - r_in_arm) * r_factor) * scale
        
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        offset = (curr_normal * cos_a + curr_binormal * sin_a) * r
        v = bm.verts.new(pos + offset)
        ring.append(v)
        
    arm_ring_verts.append(ring)
    
    if i > 0:
        prev_ring = arm_ring_verts[i - 1]
        curr_ring = arm_ring_verts[i]
        for j in range(num_radial_arm):
            jn = (j + 1) % num_radial_arm
            f = bm.faces.new([prev_ring[j], prev_ring[jn], curr_ring[jn], curr_ring[j]])
            f.material_index = 0

    # Collect areole targets along branch rib crests
    if 0.08 <= t <= 0.95 and (i % 2 == 0):
        for k in range(num_ribs_arm):
            j_crest = k * pts_per_rib
            v_crest = ring[j_crest]
            angle_crest = 2.0 * math.pi * j_crest / num_radial_arm
            
            norm_dir = (curr_normal * math.cos(angle_crest) + curr_binormal * math.sin(angle_crest)).normalized()
            if t > 0.82:
                norm_dir = (norm_dir + tangent * 0.5).normalized()
                
            areole_targets.append((v_crest.co.copy(), norm_dir))

# Cap top tip of branch arm
top_arm_ring = arm_ring_verts[-1]
top_arm_center = bm.verts.new(bezier_pt(1.0) + curr_tangent * 0.02)
for j in range(num_radial_arm):
    jn = (j + 1) % num_radial_arm
    f = bm.faces.new([top_arm_ring[j], top_arm_ring[jn], top_arm_center])
    f.material_index = 0

# --- 3. GENERATE AREOLES AND BRISTLE SPINE CLUSTERS ---
def add_spine_cone(bm_target, origin, direction, length, r_base, r_tip, mat_idx):
    d_norm = direction.normalized()
    if abs(d_norm.z) < 0.85:
        u_vec = d_norm.cross(Vector((0, 0, 1))).normalized()
    else:
        u_vec = d_norm.cross(Vector((1, 0, 0))).normalized()
    v_vec = d_norm.cross(u_vec).normalized()
    
    end_pt = origin + d_norm * length
    b_verts = []
    t_verts = []
    
    for k in range(4):
        ang = k * math.pi / 2.0
        c_a, s_a = math.cos(ang), math.sin(ang)
        off_b = (u_vec * c_a + v_vec * s_a) * r_base
        off_t = (u_vec * c_a + v_vec * s_a) * r_tip
        
        b_verts.append(bm_target.verts.new(origin + off_b))
        t_verts.append(bm_target.verts.new(end_pt + off_t))
        
    for k in range(4):
        kn = (k + 1) % 4
        f = bm_target.faces.new([b_verts[k], b_verts[kn], t_verts[kn], t_verts[k]])
        f.material_index = mat_idx
        
    f_cap = bm_target.faces.new(list(reversed(t_verts)))
    f_cap.material_index = mat_idx

def add_areole_cushion(bm_target, origin, normal, radius, height, mat_idx):
    n = normal.normalized()
    if abs(n.z) < 0.85:
        u_vec = n.cross(Vector((0, 0, 1))).normalized()
    else:
        u_vec = n.cross(Vector((1, 0, 0))).normalized()
    v_vec = n.cross(u_vec).normalized()
    
    b_verts = []
    t_verts = []
    top_origin = origin + n * height
    
    for k in range(6):
        ang = k * math.pi / 3.0
        c_a, s_a = math.cos(ang), math.sin(ang)
        off = (u_vec * c_a + v_vec * s_a) * radius
        b_verts.append(bm_target.verts.new(origin + off))
        t_verts.append(bm_target.verts.new(top_origin + off))
        
    for k in range(6):
        kn = (k + 1) % 6
        f = bm_target.faces.new([b_verts[k], b_verts[kn], t_verts[kn], t_verts[k]])
        f.material_index = mat_idx
        
    f_top = bm_target.faces.new(t_verts)
    f_top.material_index = mat_idx

for pos, normal in areole_targets:
    n = normal.normalized()
    if abs(n.z) < 0.85:
        u_vec = n.cross(Vector((0, 0, 1))).normalized()
    else:
        u_vec = n.cross(Vector((1, 0, 0))).normalized()
    v_vec = n.cross(u_vec).normalized()
    
    # 1. Areole cushion base
    add_areole_cushion(bm, pos, n, radius=0.012, height=0.004, mat_idx=2)
    
    cluster_rot = rng.uniform(0, 2.0 * math.pi)
    
    # 2. Central spines (1-2 longer spines)
    n_central = rng.randint(1, 2)
    for _ in range(n_central):
        tu = rng.uniform(-0.15, 0.15)
        tv = rng.uniform(-0.15, 0.15)
        d_spine = (n + u_vec * tu + v_vec * tv).normalized()
        l_spine = rng.uniform(0.065, 0.095)
        add_spine_cone(bm, pos + n * 0.003, d_spine, l_spine, r_base=0.002, r_tip=0.0003, mat_idx=1)
        
    # 3. Radial spines (10-14 white bristle spines spreading outwards)
    n_radial = rng.randint(10, 14)
    for r_idx in range(n_radial):
        ang = cluster_rot + (2.0 * math.pi * r_idx / n_radial) + rng.uniform(-0.12, 0.12)
        rad_dir = u_vec * math.cos(ang) + v_vec * math.sin(ang)
        
        spread = rng.uniform(0.65, 0.82)
        d_spine = (n * (1.0 - spread) + rad_dir * spread).normalized()
        l_spine = rng.uniform(0.035, 0.055)
        add_spine_cone(bm, pos + n * 0.002, d_spine, l_spine, r_base=0.0015, r_tip=0.0002, mat_idx=1)

# --- 4. FINALIZE MESH & SHADING ---
bm.to_mesh(mesh)
bm.free()

# Set smooth shading across all polygons
for poly in mesh.polygons:
    poly.use_smooth = True

mesh.update()