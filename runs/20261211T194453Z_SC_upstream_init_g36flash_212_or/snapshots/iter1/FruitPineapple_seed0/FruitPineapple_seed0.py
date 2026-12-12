import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear existing objects and materials from scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ---------------------------------------------------------
# 1. PINEAPPLE BODY (PARAMETRIC DIAMOND GRID & RAISED SCALES)
# ---------------------------------------------------------
U_COUNT = 16   # Circumference diamond count
V_COUNT = 20   # Vertical rows
HEIGHT = 2.3
R_MAX = 0.82
R_TOP = 0.32
R_BOT = 0.20

def get_profile(t):
    # t in [0, 1] from bottom to top
    z = -HEIGHT / 2.0 + HEIGHT * t
    # Barrel shape curve
    shape = math.sin(t * math.pi) ** 0.62
    r = R_BOT + (R_MAX - R_BOT) * shape
    if t > 0.5:
        top_factor = (t - 0.5) * 2.0
        r = r * (1.0 - top_factor) + R_TOP * top_factor
    return r, z

bm_body = bmesh.new()

# Generate staggered vertex grid
vert_grid = []
for j in range(V_COUNT + 1):
    t = j / float(V_COUNT)
    r, z = get_profile(t)
    shift = 0.5 if (j % 2 == 1) else 0.0
    row = []
    for i in range(U_COUNT):
        angle = (2.0 * math.pi / U_COUNT) * (i + shift)
        x = r * math.cos(angle)
        y = r * math.sin(angle)
        v = bm_body.verts.new((x, y, z))
        row.append(v)
    vert_grid.append(row)

bm_body.verts.ensure_lookup_table()

# Construct detailed diamond scales
for j in range(V_COUNT - 1):
    j_even = (j % 2 == 0)
    for i in range(U_COUNT):
        if j_even:
            v_bot = vert_grid[j][i]
            v_right = vert_grid[j+1][(i + 1) % U_COUNT]
            v_top = vert_grid[j+2][i]
            v_left = vert_grid[j+1][i]
        else:
            v_bot = vert_grid[j][i]
            v_right = vert_grid[j+1][i]
            v_top = vert_grid[j+2][i]
            v_left = vert_grid[j+1][(i - 1) % U_COUNT]

        C_verts = [v_bot, v_right, v_top, v_left]
        center_co = sum((v.co for v in C_verts), Vector()) / 4.0

        # Normal directions
        radial_norm = Vector((center_co.x, center_co.y, 0.0))
        if radial_norm.length > 1e-4:
            radial_norm.normalize()
        else:
            radial_norm = Vector((0.0, 0.0, 1.0))

        v1 = v_right.co - v_left.co
        v2 = v_top.co - v_bot.co
        surf_norm = v1.cross(v2)
        if surf_norm.length > 1e-4:
            surf_norm.normalize()
        else:
            surf_norm = radial_norm

        # Tier 1: Outer groove inset
        I_verts = []
        for v_c in C_verts:
            to_c = center_co - v_c.co
            co = v_c.co + to_c * 0.22 + surf_norm * 0.012
            I_verts.append(bm_body.verts.new(co))

        # Tier 2: Raised scale plate
        B_verts = []
        for v_c in C_verts:
            to_c = center_co - v_c.co
            co = v_c.co + to_c * 0.62 + surf_norm * 0.048
            B_verts.append(bm_body.verts.new(co))

        # Tier 3: Central sharp pyramidal peak
        peak_co = center_co + surf_norm * 0.082
        v_peak = bm_body.verts.new(peak_co)

        # Connect outer border frame
        for idx in range(4):
            v_c1, v_c2 = C_verts[idx], C_verts[(idx + 1) % 4]
            v_i2, v_i1 = I_verts[(idx + 1) % 4], I_verts[idx]
            try:
                bm_body.faces.new([v_c1, v_c2, v_i2, v_i1])
            except ValueError:
                pass

        # Connect scale slope ring
        for idx in range(4):
            v_i1, v_i2 = I_verts[idx], I_verts[(idx + 1) % 4]
            v_b2, v_b1 = B_verts[(idx + 1) % 4], B_verts[idx]
            try:
                bm_body.faces.new([v_i1, v_i2, v_b2, v_b1])
            except ValueError:
                pass

        # Connect central peak pyramid
        for idx in range(4):
            v_b1, v_b2 = B_verts[idx], B_verts[(idx + 1) % 4]
            try:
                bm_body.faces.new([v_b1, v_b2, v_peak])
            except ValueError:
                pass

        # Bottom scale spine tips
        if center_co.z < -0.2:
            spine_dir = (surf_norm * 0.5 + Vector((0.0, 0.0, -0.6))).normalized()
            spine_co = peak_co + spine_dir * 0.035
            v_spine = bm_body.verts.new(spine_co)
            for idx in range(4):
                v_b1, v_b2 = B_verts[idx], B_verts[(idx + 1) % 4]
                try:
                    bm_body.faces.new([v_b1, v_b2, v_spine])
                except ValueError:
                    pass

# Close bottom base smoothly
bot_center = bm_body.verts.new((0.0, 0.0, -HEIGHT / 2.0 - 0.08))
for i in range(U_COUNT):
    v1 = vert_grid[0][i]
    v2 = vert_grid[0][(i + 1) % U_COUNT]
    try:
        bm_body.faces.new([v1, v2, bot_center])
    except ValueError:
        pass

# Smooth neck taper at top to seamlessly connect with crown
top_z = HEIGHT / 2.0
neck_ring = []
for i in range(U_COUNT):
    angle = (2.0 * math.pi / U_COUNT) * i
    v = bm_body.verts.new((R_TOP * 0.75 * math.cos(angle), R_TOP * 0.75 * math.sin(angle), top_z + 0.06))
    neck_ring.append(v)

top_row = vert_grid[-1]
for i in range(U_COUNT):
    v1 = top_row[i]
    v2 = top_row[(i + 1) % U_COUNT]
    n2 = neck_ring[(i + 1) % U_COUNT]
    n1 = neck_ring[i]
    try:
        bm_body.faces.new([v1, v2, n2, n1])
    except ValueError:
        pass

top_center = bm_body.verts.new((0.0, 0.0, top_z + 0.08))
for i in range(U_COUNT):
    n1 = neck_ring[i]
    n2 = neck_ring[(i + 1) % U_COUNT]
    try:
        bm_body.faces.new([n1, n2, top_center])
    except ValueError:
        pass

bm_body.faces.ensure_lookup_table()
bm_body.normal_update()

mesh_body = bpy.data.meshes.new("PineappleBodyMesh")
bm_body.to_mesh(mesh_body)
bm_body.free()

obj_body = bpy.data.objects.new("PineappleBody", mesh_body)
bpy.context.collection.objects.link(obj_body)

# ---------------------------------------------------------
# 2. CROWN (SWORD-SHAPED LEAVES ROSETTE)
# ---------------------------------------------------------
bm_crown = bmesh.new()

NUM_LEAVES = 68
CROWN_BASE_Z = HEIGHT / 2.0 - 0.02

for k in range(NUM_LEAVES):
    t_layer = k / float(NUM_LEAVES)  # 0: outer, 1: inner
    
    angle = k * 2.39996323  # Golden angle
    r_base = (R_TOP * 0.72) * (1.0 - 0.82 * t_layer)
    z_base = CROWN_BASE_Z + 0.38 * (t_layer ** 0.7)
    
    # Outer leaves tilt wide outward (~58 deg), inner leaves stand erect (~6 deg)
    tilt_deg = 58.0 * ((1.0 - t_layer) ** 0.75) + 6.0
    bend_deg = 28.0 * (1.0 - t_layer) + 4.0
    
    leaf_len = 0.52 + 0.55 * math.sin(math.pi * (t_layer ** 0.55))
    leaf_w_max = 0.095 * (1.0 - 0.45 * t_layer)
    
    SEGMENTS = 10
    
    # Generate curved 3D leaf blade with V-trough section
    curr_y = 0.0
    curr_z = 0.0
    
    leaf_rings = []
    
    for s in range(SEGMENTS + 1):
        u = s / float(SEGMENTS)
        
        # Width taper along leaf length
        w = leaf_w_max * (math.sin(math.pi * u) ** 0.35) * (1.0 - 0.92 * u) + 0.0015
        if s == SEGMENTS:
            w = 0.0008
            
        step_len = leaf_len / SEGMENTS
        curr_angle = math.radians(tilt_deg + bend_deg * (u ** 1.3))
        
        if s > 0:
            curr_y += step_len * math.cos(curr_angle)
            curr_z += step_len * math.sin(curr_angle)
            
        v_depth = w * 0.45
        thick = 0.008 * (1.0 - 0.7 * u)
        
        # 4 vertices for V-channel cross-section (Left, Center-Top, Right, Center-Bottom)
        v_l = bm_crown.verts.new((-w, curr_y, curr_z + v_depth))
        v_m = bm_crown.verts.new((0.0, curr_y, curr_z))
        v_r = bm_crown.verts.new((w, curr_y, curr_z + v_depth))
        v_b = bm_crown.verts.new((0.0, curr_y, curr_z - thick))
        
        leaf_rings.append([v_l, v_m, v_r, v_b])

    # Connect leaf segments into 3D volume
    for s in range(SEGMENTS):
        r1 = leaf_rings[s]
        r2 = leaf_rings[s+1]
        
        try:
            # Top V-surface
            bm_crown.faces.new([r1[0], r1[1], r2[1], r2[0]])
            bm_crown.faces.new([r1[1], r1[2], r2[2], r2[1]])
            # Bottom surface
            bm_crown.faces.new([r1[0], r2[0], r2[3], r1[3]])
            bm_crown.faces.new([r1[2], r1[3], r2[3], r2[2]])
        except ValueError:
            pass

    # Orient and position leaf in rosette
    rot_x = Matrix.Rotation(math.radians(90.0), 4, 'X')  # Align leaf pointing UP
    rot_z = Matrix.Rotation(angle, 4, 'Z')
    trans = Matrix.Translation(Vector((r_base * math.cos(angle), r_base * math.sin(angle), z_base)))
    
    mat_transform = trans @ rot_z @ rot_x
    
    created_verts = set()
    for ring in leaf_rings:
        for v in ring:
            if v not in created_verts:
                v.co = mat_transform @ v.co
                created_verts.add(v)

bm_crown.faces.ensure_lookup_table()
bm_crown.normal_update()

mesh_crown = bpy.data.meshes.new("PineappleCrownMesh")
bm_crown.to_mesh(mesh_crown)
bm_crown.free()

obj_crown = bpy.data.objects.new("PineappleCrown", mesh_crown)
bpy.context.collection.objects.link(obj_crown)

# ---------------------------------------------------------
# 3. MATERIALS & FINISHING
# ---------------------------------------------------------
mat_body = bpy.data.materials.new(name="Pineapple_Fruit")
mat_body.use_nodes = True
bsdf_body = mat_body.node_tree.nodes.get("Principled BSDF")
if bsdf_body:
    # Rich warm golden-yellow with subtle organic depth
    bsdf_body.inputs['Base Color'].default_value = (0.92, 0.52, 0.05, 1.0)
    bsdf_body.inputs['Roughness'].default_value = 0.32

mat_crown = bpy.data.materials.new(name="Pineapple_Crown")
mat_crown.use_nodes = True
bsdf_crown = mat_crown.node_tree.nodes.get("Principled BSDF")
if bsdf_crown:
    # Deep blue-gray green
    bsdf_crown.inputs['Base Color'].default_value = (0.10, 0.32, 0.22, 1.0)
    bsdf_crown.inputs['Roughness'].default_value = 0.28

obj_body.data.materials.append(mat_body)
obj_crown.data.materials.append(mat_crown)

# Smooth shading per polygon
for poly in obj_body.data.polygons:
    poly.use_smooth = True
for poly in obj_crown.data.polygons:
    poly.use_smooth = True

# Join into single cohesive pineapple model
bpy.ops.object.select_all(action='DESELECT')
obj_body.select_set(True)
obj_crown.select_set(True)
bpy.context.view_layer.objects.active = obj_body
bpy.ops.object.join()

pineapple = bpy.context.active_object
pineapple.name = "Pineapple"
pineapple.location = (0, 0, 0)