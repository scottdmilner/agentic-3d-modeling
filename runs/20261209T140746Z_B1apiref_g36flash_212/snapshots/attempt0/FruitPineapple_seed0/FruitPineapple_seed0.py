import math
import random
import bmesh
import bpy
import mathutils

# ---------------------------------------------------------
# 1. Clear Scene & Setup Environment
# ---------------------------------------------------------
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
bpy.context.scene.cursor.location = (0, 0, 0)

# Clear existing materials
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

# ---------------------------------------------------------
# 2. Define Procedural Materials (Blender 5.0 Compliant)
# ---------------------------------------------------------
def create_material(name, base_color, roughness=0.4, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = base_color
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat

# Pineapple fruit golden yellow body
mat_body = create_material("Pineapple_Body", (0.88, 0.54, 0.10, 1.0), roughness=0.40)
# Subtle green-yellow tint for scale grooves/borders
mat_groove = create_material("Pineapple_Groove", (0.36, 0.46, 0.14, 1.0), roughness=0.60)
# Blue-gray green for crown leaves
mat_crown = create_material("Pineapple_Crown", (0.15, 0.32, 0.24, 1.0), roughness=0.32)
# Woody brown-green for stem
mat_stem = create_material("Pineapple_Stem", (0.28, 0.24, 0.14, 1.0), roughness=0.75)

# ---------------------------------------------------------
# 3. Create Pineapple Mesh Object
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("PineappleMesh")
obj = bpy.data.objects.new("Pineapple", mesh)
bpy.context.collection.objects.link(obj)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# Append material slots
obj.data.materials.append(mat_body)    # Slot 0
obj.data.materials.append(mat_groove)  # Slot 1
obj.data.materials.append(mat_crown)   # Slot 2
obj.data.materials.append(mat_stem)    # Slot 3

bm = bmesh.new()

# ---------------------------------------------------------
# 4. Pineapple Fruit Body Surface Math
# ---------------------------------------------------------
Z_MIN = -1.15
Z_MAX = 1.05
R_MAX = 0.92

def get_surface_info(z, theta):
    t = (z - Z_MIN) / (Z_MAX - Z_MIN)
    t = max(0.0, min(1.0, t))
    
    # Smooth asymmetrical barrel profile
    sin_val = math.sin(math.pi * (0.04 + 0.92 * t))
    r = R_MAX * (sin_val ** 0.65)
    
    # Compute derivative dr/dz for normal vector
    cos_val = math.cos(math.pi * (0.04 + 0.92 * t))
    dr_dt = R_MAX * 0.65 * (max(0.001, sin_val) ** (-0.35)) * cos_val * 0.92 * math.pi
    dt_dz = 1.0 / (Z_MAX - Z_MIN)
    dr_dz = dr_dt * dt_dz
    
    x = r * math.cos(theta)
    y = r * math.sin(theta)
    pt = mathutils.Vector((x, y, z))
    
    # Normal vector pointing outward
    nx = math.cos(theta)
    ny = math.sin(theta)
    nz = -dr_dz
    norm = mathutils.Vector((nx, ny, nz)).normalized()
    
    return pt, norm, r

# ---------------------------------------------------------
# 5. Generate 3D Scale Fruitlets (Phyllotaxis Grid)
# ---------------------------------------------------------
Nv = 18  # Vertical rows of scales
Nh = 13  # Horizontal scales per ring (Fibonacci number)
d_theta = 2.0 * math.pi / Nh
dz = (Z_MAX - Z_MIN) / Nv

def get_corner_pt(row_idx, col_frac):
    z = Z_MIN + row_idx * dz
    theta = col_frac * d_theta
    pt, norm, r = get_surface_info(z, theta)
    return pt

# Iterate over all diamond cells covering the fruit surface
for i in range(Nv):
    for j in range(Nh):
        if i % 2 == 0:
            # Cell centered at row i+0.5, col j
            v0_pt = get_corner_pt(i, j)              # Bottom corner
            v1_pt = get_corner_pt(i + 1, j + 0.5)    # Right corner
            v2_pt = get_corner_pt(i + 2, j)          # Top corner
            v3_pt = get_corner_pt(i + 1, j - 0.5)    # Left corner
            c_z = Z_MIN + (i + 1.0) * dz
            c_theta = j * d_theta
        else:
            # Cell centered at row i+0.5, col j+0.5
            v0_pt = get_corner_pt(i, j + 0.5)        # Bottom corner
            v1_pt = get_corner_pt(i + 1, j + 1.0)    # Right corner
            v2_pt = get_corner_pt(i + 2, j + 0.5)    # Top corner
            v3_pt = get_corner_pt(i + 1, j)          # Left corner
            c_z = Z_MIN + (i + 1.0) * dz
            c_theta = (j + 0.5) * d_theta
            
        c_pt, c_norm, _ = get_surface_info(c_z, c_theta)
        
        # Scale corners inward slightly to create receded grooves between fruitlets
        inset_factor = 0.92
        g0_pt = c_pt + (v0_pt - c_pt) * inset_factor
        g1_pt = c_pt + (v1_pt - c_pt) * inset_factor
        g2_pt = c_pt + (v2_pt - c_pt) * inset_factor
        g3_pt = c_pt + (v3_pt - c_pt) * inset_factor
        
        # Mid plateau ring of scale pyramid
        m_h = 0.045
        m0_pt = c_pt + (v0_pt - c_pt) * 0.48 + c_norm * m_h
        m1_pt = c_pt + (v1_pt - c_pt) * 0.48 + c_norm * m_h
        m2_pt = c_pt + (v2_pt - c_pt) * 0.48 + c_norm * m_h
        m3_pt = c_pt + (v3_pt - c_pt) * 0.48 + c_norm * m_h
        
        # Raised central peak
        apex_pt = c_pt + c_norm * 0.092
        
        # Pointed downward bract tip
        bract_pt = c_pt + (v0_pt - c_pt) * 0.38 + c_norm * 0.075 - mathutils.Vector((0, 0, 0.025))
        
        # Create bmesh vertices
        vg0 = bm.verts.new(g0_pt)
        vg1 = bm.verts.new(g1_pt)
        vg2 = bm.verts.new(g2_pt)
        vg3 = bm.verts.new(g3_pt)
        
        vm0 = bm.verts.new(m0_pt)
        vm1 = bm.verts.new(m1_pt)
        vm2 = bm.verts.new(m2_pt)
        vm3 = bm.verts.new(m3_pt)
        
        v_apex = bm.verts.new(apex_pt)
        v_bract = bm.verts.new(bract_pt)
        
        # Outer groove faces (Material 1: Groove)
        groove_verts = [v0_pt, v1_pt, v2_pt, v3_pt]
        inner_g_verts = [vg0, vg1, vg2, vg3]
        for k in range(4):
            k_next = (k + 1) % 4
            v_a = bm.verts.new(groove_verts[k])
            v_b = bm.verts.new(groove_verts[k_next])
            f_g = bm.faces.new([v_a, v_b, inner_g_verts[k_next], inner_g_verts[k]])
            f_g.material_index = 1
            f_g.smooth = True
            
        # Outer slope faces (Material 0: Body)
        f_s0 = bm.faces.new([vg0, vg1, vm1, vm0])
        f_s1 = bm.faces.new([vg1, vg2, vm2, vm1])
        f_s2 = bm.faces.new([vg2, vg3, vm3, vm2])
        f_s3 = bm.faces.new([vg3, vg0, vm0, vm3])
        
        # Inner pyramid faces to apex (Material 0: Body)
        f_p0 = bm.faces.new([vm0, vm1, v_apex])
        f_p1 = bm.faces.new([vm1, vm2, v_apex])
        f_p2 = bm.faces.new([vm2, vm3, v_apex])
        f_p3 = bm.faces.new([vm3, vm0, v_apex])
        
        # Small bract scale tip face (Material 0: Body)
        f_br = bm.faces.new([vm0, v_bract, vm1])
        
        for f in (f_s0, f_s1, f_s2, f_s3, f_p0, f_p1, f_p2, f_p3, f_br):
            f.material_index = 0
            f.smooth = True

# ---------------------------------------------------------
# 6. Generate Crown Rosette Leaves
# ---------------------------------------------------------
def build_leaf(bm, theta, r_attach, z_attach, leaf_len, tilt_angle, arch_amount, mat_crown_idx):
    steps = 9
    w_max = 0.12 * (1.0 - 0.22 * (r_attach / 0.35))
    d_max = 0.036
    
    spine_pts = []
    normals = []
    binormals = []
    
    dir_b = mathutils.Vector((-math.sin(theta), math.cos(theta), 0.0))
    cos_tilt = math.cos(tilt_angle)
    sin_tilt = math.sin(tilt_angle)
    
    for s_i in range(steps + 1):
        s = s_i / steps
        r_curr = r_attach + leaf_len * sin_tilt * s + arch_amount * (s ** 2.2)
        z_curr = z_attach + leaf_len * cos_tilt * s - arch_amount * 0.82 * (s ** 2.0)
        
        pos = mathutils.Vector((r_curr * math.cos(theta), r_curr * math.sin(theta), z_curr))
        spine_pts.append(pos)
        
        if s_i == 0:
            dr = leaf_len * sin_tilt
            dz = leaf_len * cos_tilt
        else:
            prev = spine_pts[s_i - 1]
            diff = pos - prev
            dr, dz = diff.xy.length, diff.z
            
        tangent = mathutils.Vector((dr * math.cos(theta), dr * math.sin(theta), dz)).normalized()
        norm = tangent.cross(dir_b).normalized()
        
        normals.append(norm)
        binormals.append(dir_b)
        
    section_verts = []
    for s_i in range(steps):
        s = s_i / steps
        pos = spine_pts[s_i]
        norm = normals[s_i]
        binorm = binormals[s_i]
        
        w = w_max * (1.0 - 0.88 * (s ** 1.3))
        d = d_max * (1.0 - 0.90 * s)
        
        # 5 cross-section points forming V-shaped sword leaf
        p0 = pos - binorm * (w * 0.5) + norm * (d * 0.35)
        p1 = pos - binorm * (w * 0.25)
        p2 = pos - norm * d  # Central spine crease
        p3 = pos + binorm * (w * 0.25)
        p4 = pos + binorm * (w * 0.5) + norm * (d * 0.35)
        
        v0 = bm.verts.new(p0)
        v1 = bm.verts.new(p1)
        v2 = bm.verts.new(p2)
        v3 = bm.verts.new(p3)
        v4 = bm.verts.new(p4)
        
        section_verts.append([v0, v1, v2, v3, v4])
        
    v_tip = bm.verts.new(spine_pts[-1])
    
    # Create quad strips along leaf body
    for s_i in range(steps - 1):
        secA = section_verts[s_i]
        secB = section_verts[s_i + 1]
        
        f1 = bm.faces.new([secA[0], secB[0], secB[1], secA[1]])
        f2 = bm.faces.new([secA[1], secB[1], secB[2], secA[2]])
        f3 = bm.faces.new([secA[2], secB[2], secB[3], secA[3]])
        f4 = bm.faces.new([secA[3], secB[3], secB[4], secA[4]])
        
        for f in (f1, f2, f3, f4):
            f.material_index = mat_crown_idx
            f.smooth = True
            
    # Connect last section to sharp tip vertex
    secL = section_verts[-1]
    f1 = bm.faces.new([secL[0], v_tip, secL[1]])
    f2 = bm.faces.new([secL[1], v_tip, secL[2]])
    f3 = bm.faces.new([secL[2], v_tip, secL[3]])
    f4 = bm.faces.new([secL[3], v_tip, secL[4]])
    
    for f in (f1, f2, f3, f4):
        f.material_index = mat_crown_idx
        f.smooth = True

# Generate multi-layered leaf rosette (Golden Angle arrangement)
N_LEAVES = 46
GOLDEN_ANGLE = 137.5077 * (math.pi / 180.0)

for k in range(N_LEAVES):
    t_k = k / (N_LEAVES - 1)  # 0.0 (outer) to 1.0 (inner)
    theta_k = k * GOLDEN_ANGLE
    
    r_attach = 0.32 * (1.0 - 0.85 * (t_k ** 0.65))
    z_attach = Z_MAX - 0.05 + 0.22 * t_k
    leaf_len = 1.30 - 0.45 * t_k
    
    # Outer leaves spread outward/downward; inner leaves stand upright
    tilt_deg = 82.0 - 70.0 * (t_k ** 0.75)
    tilt_angle = math.radians(tilt_deg)
    
    arch_amount = 0.35 * (1.0 - t_k)
    
    build_leaf(bm, theta_k, r_attach, z_attach, leaf_len, tilt_angle, arch_amount, mat_crown_idx=2)

# ---------------------------------------------------------
# 7. Generate Base Stem
# ---------------------------------------------------------
def build_base_stem(bm, mat_stem_idx):
    z_top = Z_MIN + 0.04
    z_bot = Z_MIN - 0.25
    r_stem = 0.20
    segments = 14
    
    top_ring = []
    bot_ring = []
    
    for k in range(segments):
        angle = 2.0 * math.pi * k / segments
        x = r_stem * math.cos(angle)
        y = r_stem * math.sin(angle)
        
        v_t = bm.verts.new(mathutils.Vector((x, y, z_top)))
        v_b = bm.verts.new(mathutils.Vector((x * 0.88, y * 0.88, z_bot)))
        top_ring.append(v_t)
        bot_ring.append(v_b)
        
    for k in range(segments):
        k_next = (k + 1) % segments
        f = bm.faces.new([top_ring[k], bot_ring[k], bot_ring[k_next], top_ring[k_next]])
        f.material_index = mat_stem_idx
        f.smooth = True
        
    # Flat cut cap at bottom of stem
    f_cap = bm.faces.new(list(reversed(bot_ring)))
    f_cap.material_index = mat_stem_idx
    f_cap.smooth = False

build_base_stem(bm, mat_stem_idx=3)

# ---------------------------------------------------------
# 8. Finalize Geometry & Apply to Mesh
# ---------------------------------------------------------
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
bm.to_mesh(mesh)
bm.free()

mesh.update()

# Set smooth shading
bpy.ops.object.shade_smooth()
