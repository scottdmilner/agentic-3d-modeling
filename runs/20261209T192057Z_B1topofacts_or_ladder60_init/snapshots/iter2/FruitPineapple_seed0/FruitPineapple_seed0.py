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
# 1. PINEAPPLE BODY (PURE REGULAR QUAD GRID TOPOLOGY)
# ---------------------------------------------------------
# Grid dimensions (must be even for clean 8x8 quad grid caps)
U_GRID = 32   # Circumferential resolution
V_GRID = 36   # Vertical resolution
HEIGHT = 2.2
R_MAX = 0.85

def barrel_radius(t):
    # t in [0, 1] -> returns radius for plump pineapple barrel shape
    y = (t - 0.48) * 2.05
    y = max(-0.99, min(0.99, y))
    return R_MAX * (1.0 - y**2)**0.42 + 0.08

bm_body = bmesh.new()

# Build continuous regular quad grid for barrel body
vert_grid = []
for j in range(V_GRID + 1):
    t = j / float(V_GRID)
    z_base = -HEIGHT / 2.0 + HEIGHT * t
    r0 = barrel_radius(t)
    
    # Helical twist creates 45-degree diamond spiral alignment
    twist_angle = (2.0 * math.pi / 16.0) * 0.5 * (j / 2.0)
    
    row = []
    for i in range(U_GRID):
        angle = (2.0 * math.pi / U_GRID) * i + twist_angle
        
        # Scale center displacement pattern (pure 2D grid deformation)
        # k=0: raised peak, k=2: depressed groove intersection, k=1,3: slope
        k = (i + j) % 4
        
        envelope = math.sin(math.pi * t)**0.5 if (0.05 < t < 0.95) else 0.2
        if k == 0:
            r = r0 + 0.085 * envelope
            z_offset = -0.022 * envelope if t < 0.85 else 0.0
        elif k == 2:
            r = r0 - 0.038 * envelope
            z_offset = 0.0
        else:
            r = r0 + 0.015 * envelope
            z_offset = -0.005 * envelope
            
        x = r * math.cos(angle)
        y = r * math.sin(angle)
        z = z_base + z_offset
        
        v = bm_body.verts.new((x, y, z))
        row.append(v)
    vert_grid.append(row)

# Construct 100% quad faces for body barrel
for j in range(V_GRID):
    for i in range(U_GRID):
        v0 = vert_grid[j][i]
        v1 = vert_grid[j][(i + 1) % U_GRID]
        v2 = vert_grid[j + 1][(i + 1) % U_GRID]
        v3 = vert_grid[j + 1][i]
        bm_body.faces.new([v0, v1, v2, v3])

def build_32_quad_cap(bm, ring_verts, z_center, sign, r_max):
    """
    Builds a 100% quad grid cap for a 32-vert boundary ring.
    Uses an 8x8 interior grid (64 quads) + 32 perimeter bridge quads.
    Every vertex in the cap has valence 3 or 4 (zero high-valence poles).
    """
    cap_grid = []
    for r in range(9):
        row = []
        tr = (r / 8.0 - 0.5) * 2.0
        for c in range(9):
            tc = (c / 8.0 - 0.5) * 2.0
            rad = max(abs(tr), abs(tc))
            dist = math.sqrt(tr * tr + tc * tc) + 1e-6
            x = tr * (rad / dist) * r_max * 0.65
            y = tc * (rad / dist) * r_max * 0.65
            z = z_center + sign * (0.035 * (1.0 - (tr * tr + tc * tc) * 0.5))
            v = bm.verts.new((x, y, z))
            row.append(v)
        cap_grid.append(row)

    # 64 internal quads
    for r in range(8):
        for c in range(8):
            if sign > 0:
                bm.faces.new([cap_grid[r][c], cap_grid[r + 1][c], cap_grid[r + 1][c + 1], cap_grid[r][c + 1]])
            else:
                bm.faces.new([cap_grid[r][c], cap_grid[r][c + 1], cap_grid[r + 1][c + 1], cap_grid[r + 1][c]])

    # Extract 32 perimeter vertices in counter-clockwise order
    b_verts = []
    for c in range(8): b_verts.append(cap_grid[0][c])
    for r in range(8): b_verts.append(cap_grid[r][8])
    for c in range(8, 0, -1): b_verts.append(cap_grid[8][c])
    for r in range(8, 0, -1): b_verts.append(cap_grid[r][0])

    # 32 bridge quads connecting cap grid to cylinder ring
    for k in range(32):
        v1 = ring_verts[k]
        v2 = ring_verts[(k + 1) % 32]
        b2 = b_verts[(k + 1) % 32]
        b1 = b_verts[k]
        if sign > 0:
            bm.faces.new([v1, v2, b2, b1])
        else:
            bm.faces.new([v1, b1, b2, v2])

# Cap bottom and top barrel openings cleanly
bot_ring = [vert_grid[0][i] for i in range(U_GRID)]
top_ring = [vert_grid[-1][i] for i in range(U_GRID)]

build_32_quad_cap(bm_body, bot_ring, -HEIGHT / 2.0, -1.0, barrel_radius(0.0))
build_32_quad_cap(bm_body, top_ring, HEIGHT / 2.0, 1.0, barrel_radius(1.0))

bm_body.faces.ensure_lookup_table()
bm_body.normal_update()

mesh_body = bpy.data.meshes.new("PineappleBodyMesh")
bm_body.to_mesh(mesh_body)
bm_body.free()

obj_body = bpy.data.objects.new("PineappleBody", mesh_body)
bpy.context.collection.objects.link(obj_body)

# ---------------------------------------------------------
# 2. CROWN (SOLID QUAD-BLADE SWORD LEAVES ROSETTE)
# ---------------------------------------------------------
bm_crown = bmesh.new()

NUM_LEAVES = 54
CROWN_BASE_Z = HEIGHT / 2.0 - 0.05
SEGMENTS = 7

for k in range(NUM_LEAVES):
    t_layer = k / float(NUM_LEAVES)  # 0: outer/bottom, 1: inner/top
    
    # Golden ratio spiral arrangement
    angle = k * 2.3999632297286533
    r_base = 0.22 * (1.0 - 0.82 * t_layer)
    z_base = CROWN_BASE_Z + 0.36 * (t_layer ** 0.75)
    
    tilt_rad = math.radians(66.0 * ((1.0 - t_layer) ** 0.85) + 5.0)
    
    leaf_len = 0.55 + 0.65 * math.sin(math.pi * (t_layer ** 0.6))
    leaf_width = 0.082 * (1.0 - 0.50 * t_layer)
    
    leaf_rings = []
    
    # Generate 6-vertex closed cross-section along leaf length (solid 3D blade)
    for s in range(SEGMENTS + 1):
        st = s / float(SEGMENTS)
        
        w = leaf_width * (math.sin(math.pi * (st ** 0.7)) ** 0.6) * (1.0 - 0.92 * st) + 0.0015
        y_loc = st * leaf_len
        z_loc = -0.18 * (st ** 1.8) * leaf_len
        
        th = w * 0.35 + 0.001
        v_depth = w * 0.45
        
        # 6 vertices around leaf cross section
        v_tl = bm_crown.verts.new((-w, y_loc, z_loc))
        v_tm = bm_crown.verts.new((0.0, y_loc, z_loc - v_depth))
        v_tr = bm_crown.verts.new((w, y_loc, z_loc))
        v_br = bm_crown.verts.new((w * 0.8, y_loc, z_loc - th))
        v_bm = bm_crown.verts.new((0.0, y_loc, z_loc - th * 1.35))
        v_bl = bm_crown.verts.new((-w * 0.8, y_loc, z_loc - th))
        
        leaf_rings.append([v_tl, v_tm, v_tr, v_br, v_bm, v_bl])

    # Connect segments into 6 continuous quad strips along the blade
    for s in range(SEGMENTS):
        r0 = leaf_rings[s]
        r1 = leaf_rings[s + 1]
        
        bm_crown.faces.new([r0[0], r0[1], r1[1], r1[0]])  # Top-Left quad
        bm_crown.faces.new([r0[1], r0[2], r1[2], r1[1]])  # Top-Right quad
        bm_crown.faces.new([r0[2], r0[3], r1[3], r1[2]])  # Right-Edge quad
        bm_crown.faces.new([r0[3], r0[4], r1[4], r1[3]])  # Bot-Right quad
        bm_crown.faces.new([r0[4], r0[5], r1[5], r1[4]])  # Bot-Left quad
        bm_crown.faces.new([r0[5], r0[0], r1[0], r1[5]])  # Left-Edge quad

    # Quad end cap at leaf base (s=0)
    b0 = leaf_rings[0]
    bm_crown.faces.new([b0[0], b0[5], b0[4], b0[1]])
    bm_crown.faces.new([b0[1], b0[4], b0[3], b0[2]])

    # Quad end cap at leaf tip (s=SEGMENTS)
    bt = leaf_rings[-1]
    bm_crown.faces.new([bt[0], bt[1], bt[4], bt[5]])
    bm_crown.faces.new([bt[1], bt[2], bt[3], bt[4]])

    # Orient leaf in space
    rot_tilt = Matrix.Rotation(tilt_rad, 4, 'X')
    rot_z = Matrix.Rotation(angle, 4, 'Z')
    trans = Matrix.Translation(Vector((r_base * math.cos(angle), r_base * math.sin(angle), z_base)))
    
    mat_transform = trans @ rot_z @ rot_tilt
    
    for r in leaf_rings:
        for v in r:
            v.co = mat_transform @ v.co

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
# Set smooth shading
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

# Apply Subdivision Surface modifier for clean curvature
subsurf = pineapple.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 1
