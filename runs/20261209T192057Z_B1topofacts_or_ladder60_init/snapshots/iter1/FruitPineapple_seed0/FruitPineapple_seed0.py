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
# 1. PINEAPPLE BODY (CLEAN QUAD TOPOLOGY DIAMOND GRID)
# ---------------------------------------------------------
U_COUNT = 16   # Circumference count (must be even for clean grid caps)
V_COUNT = 18   # Vertical rows count
HEIGHT = 2.2
R_MAX = 0.85

def barrel_radius(t):
    # t in [0, 1] -> returns radius for plump pineapple barrel shape
    y = (t - 0.48) * 2.05
    y = max(-0.99, min(0.99, y))
    return R_MAX * (1.0 - y**2)**0.42 + 0.08

bm_body = bmesh.new()

# Generate staggered vertex grid for spiral diamond pattern
vert_grid = []
for j in range(V_COUNT + 1):
    t = j / float(V_COUNT)
    z = -HEIGHT / 2.0 + HEIGHT * t
    r = barrel_radius(t)
    shift = 0.5 * (j % 2)
    row = []
    for i in range(U_COUNT):
        angle = (2.0 * math.pi / U_COUNT) * (i + shift)
        x = r * math.cos(angle)
        y = r * math.sin(angle)
        v = bm_body.verts.new((x, y, z))
        row.append(v)
    vert_grid.append(row)

bm_body.verts.ensure_lookup_table()

# Construct raised, quad-based fruitlet scale segments (100% quad topology)
for j in range(V_COUNT):
    for i in range(U_COUNT):
        if j % 2 == 0:
            v0 = vert_grid[j][i]
            v1 = vert_grid[j+1][i]
            v2 = vert_grid[j+1][(i+1) % U_COUNT]
            v3 = vert_grid[j][(i+1) % U_COUNT]
        else:
            v0 = vert_grid[j][i]
            v1 = vert_grid[j+1][(i-1) % U_COUNT]
            v2 = vert_grid[j+1][i]
            v3 = vert_grid[j][(i+1) % U_COUNT]

        C = (v0.co + v1.co + v2.co + v3.co) * 0.25
        
        # Outward radial normal at cell center
        norm_xy = Vector((C.x, C.y, 0.0))
        if norm_xy.length > 1e-4:
            normal = norm_xy.normalized()
        else:
            normal = Vector((0.0, 0.0, 1.0))

        # Downward spine direction for lower/middle scales
        spine_offset = Vector((0.0, 0.0, -0.025)) if C.z < 0.1 else Vector((0.0, 0.0, 0.0))

        # 1. Inset boundary shoulder vertices (quad ring)
        I_verts = []
        for v_c in [v0, v1, v2, v3]:
            inset_co = v_c.co + (C - v_c.co) * 0.45 + normal * 0.032
            I_verts.append(bm_body.verts.new(inset_co))

        # 2. Central raised peak quad vertices
        P_verts = []
        for idx, ik in enumerate(I_verts):
            peak_co = C + (ik.co - C) * 0.32 + normal * 0.058 + spine_offset
            P_verts.append(bm_body.verts.new(peak_co))

        # 3. Connect outer boundary quads (groove to shoulder)
        C_verts = [v0, v1, v2, v3]
        for idx in range(4):
            v_c1 = C_verts[idx]
            v_c2 = C_verts[(idx + 1) % 4]
            v_i2 = I_verts[(idx + 1) % 4]
            v_i1 = I_verts[idx]
            bm_body.faces.new([v_c1, v_c2, v_i2, v_i1])

        # 4. Connect inner slope quads (shoulder to peak)
        for idx in range(4):
            v_i1 = I_verts[idx]
            v_i2 = I_verts[(idx + 1) % 4]
            v_p2 = P_verts[(idx + 1) % 4]
            v_p1 = P_verts[idx]
            bm_body.faces.new([v_i1, v_i2, v_p2, v_p1])

        # 5. Connect central peak quad
        bm_body.faces.new([P_verts[0], P_verts[1], P_verts[2], P_verts[3]])


def build_quad_cap(bm, ring_verts, z_center, sign, r_max):
    # Builds a 100% quad grid cap for a 16-vert circular boundary
    # 5x5 grid of vertices creating 16 inner quads + 16 boundary bridge quads
    grid = []
    for r in range(5):
        row = []
        tr = (r / 4.0 - 0.5) * 2.0
        for c in range(5):
            tc = (c / 4.0 - 0.5) * 2.0
            rad = max(abs(tr), abs(tc))
            dist = math.sqrt(tr * tr + tc * tc) + 1e-6
            x = tr * (rad / dist) * r_max * 0.55
            y = tc * (rad / dist) * r_max * 0.55
            z = z_center + sign * (0.04 * (1.0 - (tr * tr + tc * tc) * 0.4))
            v = bm.verts.new((x, y, z))
            row.append(v)
        grid.append(row)

    # Inner 16 quads
    for r in range(4):
        for c in range(4):
            bm.faces.new([grid[r][c], grid[r+1][c], grid[r+1][c+1], grid[r][c+1]])

    # Order boundary vertices of 5x5 grid counter-clockwise
    b_verts = []
    for c in range(4): b_verts.append(grid[0][c])
    for r in range(4): b_verts.append(grid[r][4])
    for c in range(4, 0, -1): b_verts.append(grid[4][c])
    for r in range(4, 0, -1): b_verts.append(grid[r][0])

    # Connect outer ring to inner grid boundary with 16 quads
    for k in range(16):
        v1 = ring_verts[k]
        v2 = ring_verts[(k + 1) % 16]
        b2 = b_verts[(k + 1) % 16]
        b1 = b_verts[k]
        if sign > 0:
            bm.faces.new([v1, v2, b2, b1])
        else:
            bm.faces.new([v1, b1, b2, v2])

# Quad grid cap bottom and top openings
bot_ring = [vert_grid[0][i] for i in range(U_COUNT)]
top_ring = [vert_grid[-1][i] for i in range(U_COUNT)]

build_quad_cap(bm_body, bot_ring, -HEIGHT / 2.0, -1.0, barrel_radius(0.0))
build_quad_cap(bm_body, top_ring, HEIGHT / 2.0, 1.0, barrel_radius(1.0))

bm_body.faces.ensure_lookup_table()
bm_body.normal_update()

mesh_body = bpy.data.meshes.new("PineappleBodyMesh")
bm_body.to_mesh(mesh_body)
bm_body.free()

obj_body = bpy.data.objects.new("PineappleBody", mesh_body)
bpy.context.collection.objects.link(obj_body)

# ---------------------------------------------------------
# 2. CROWN (SWORD-SHAPED LEAVES ROSETTE - CLEAN QUADS)
# ---------------------------------------------------------
bm_crown = bmesh.new()

NUM_LEAVES = 76
CROWN_BASE_Z = HEIGHT / 2.0 - 0.05

for k in range(NUM_LEAVES):
    t_layer = k / float(NUM_LEAVES)  # 0: outer/bottom, 1: inner/top
    
    # Golden angle phyllotaxis spiral
    angle = k * 2.3999632297286533
    r_base = 0.22 * (1.0 - 0.85 * t_layer)
    z_base = CROWN_BASE_Z + 0.38 * (t_layer ** 0.75)
    
    # Outer leaves spread wide (~64 deg), inner leaves stand tall (~6 deg)
    tilt_rad = math.radians(64.0 * ((1.0 - t_layer) ** 0.8) + 6.0)
    
    leaf_len = 0.58 + 0.65 * math.sin(math.pi * (t_layer ** 0.6))
    leaf_width = 0.085 * (1.0 - 0.52 * t_layer)
    
    SEGMENTS = 9
    leaf_verts = []
    
    # Generate V-channel cross-section profile along leaf curve (quad strips)
    for s in range(SEGMENTS + 1):
        st = s / float(SEGMENTS)
        
        w = leaf_width * (math.sin(math.pi * st) ** 0.5) * (1.0 - 0.85 * st) + 0.0018
        y_loc = st * leaf_len
        z_loc = -0.20 * (st ** 1.8) * leaf_len
        v_depth = w * 0.58
        
        vl = bm_crown.verts.new((-w, y_loc, z_loc))
        vm = bm_crown.verts.new((0.0, y_loc, z_loc - v_depth))
        vr = bm_crown.verts.new((w, y_loc, z_loc))
        leaf_verts.append([vl, vm, vr])

    # Connect leaf segments into 2 continuous quad strips
    for s in range(SEGMENTS):
        v_curr = leaf_verts[s]
        v_next = leaf_verts[s+1]
        
        # Left quad strip
        bm_crown.faces.new([v_curr[0], v_curr[1], v_next[1], v_next[0]])
        # Right quad strip
        bm_crown.faces.new([v_curr[1], v_curr[2], v_next[2], v_next[1]])

    # Orient leaf in spiral rosette arrangement
    rot_tilt = Matrix.Rotation(tilt_rad, 4, 'X')
    rot_z = Matrix.Rotation(angle, 4, 'Z')
    trans = Matrix.Translation(Vector((r_base * math.cos(angle), r_base * math.sin(angle), z_base)))
    
    mat_transform = trans @ rot_z @ rot_tilt
    
    created_verts = set()
    for v_group in leaf_verts:
        for v in v_group:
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
# 3. ASSEMBLY & SMOOTH SHADING
# ---------------------------------------------------------
# Enable smooth shading on all faces
for poly in obj_body.data.polygons:
    poly.use_smooth = True
for poly in obj_crown.data.polygons:
    poly.use_smooth = True

# Join Body and Crown into a single clean quad object
bpy.ops.object.select_all(action='DESELECT')
obj_body.select_set(True)
obj_crown.select_set(True)
bpy.context.view_layer.objects.active = obj_body
bpy.ops.object.join()

pineapple = bpy.context.active_object
pineapple.name = "Pineapple"
pineapple.location = (0, 0, 0)

# Subdivision surface modifier on pure quad topology
subsurf = pineapple.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 1
