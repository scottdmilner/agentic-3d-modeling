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
# 1. PINEAPPLE BODY (CLEAN QUAD DIAMOND GRID & FACETED SCALES)
# ---------------------------------------------------------
U_COUNT = 16   # Circumference diamond count (even)
V_COUNT = 18   # Vertical rows (even)
HEIGHT = 2.30
R_MAX = 0.88

def barrel_radius(t):
    # t in [0, 1] -> returns radius for plump pineapple body shape
    # Tapers smoothly at top and bottom, full in middle
    s = (t - 0.48) * 2.0
    s = max(-1.0, min(1.0, s))
    return R_MAX * math.cos(s * math.pi * 0.45) ** 0.55 + 0.05

bm_body = bmesh.new()

# Generate staggered vertex grid for pure diamond quad layout
vert_grid = []
for j in range(V_COUNT + 1):
    t = j / float(V_COUNT)
    z = -HEIGHT / 2.0 + HEIGHT * t
    r = barrel_radius(t)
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

# Create pure quad diamond faces tessellating the body
scale_faces = []
for j in range(V_COUNT - 1):
    for i in range(U_COUNT):
        if j % 2 == 0:
            v_bot = vert_grid[j][i]
            v_right = vert_grid[j+1][i]
            v_top = vert_grid[j+2][i]
            v_left = vert_grid[j+1][(i - 1) % U_COUNT]
        else:
            v_bot = vert_grid[j][i]
            v_right = vert_grid[j+1][(i + 1) % U_COUNT]
            v_top = vert_grid[j+2][i]
            v_left = vert_grid[j+1][i]

        try:
            f = bm_body.faces.new([v_bot, v_right, v_top, v_left])
            scale_faces.append(f)
        except ValueError:
            pass

bm_body.faces.ensure_lookup_table()

# Model sharp faceted scale geometry using quad operations
# Step A: Inset individual faces to form deep border grooves between scales
res1 = bmesh.ops.inset_individual(
    bm_body, faces=scale_faces, thickness=0.022, depth=-0.008, use_even_offset=True
)
inner_faces = res1["faces"]

# Step B: Extrude inner diamond scales outward and taper into pyramidal frustums
res2 = bmesh.ops.extrude_discrete_faces(bm_body, faces=inner_faces)
extruded_faces = res2["faces"]

for f in extruded_faces:
    center = f.calc_center_median()
    radial = Vector((center.x, center.y, 0.0))
    radial_norm = radial.normalized() if radial.length > 1e-4 else Vector((0, 0, 1))
    
    # Scale center point slightly lower to give characteristic downward pineapple scale tilt
    for v in f.verts:
        v.co += radial_norm * 0.048 + Vector((0.0, 0.0, -0.008))
        v.co = center + (v.co - center) * 0.62

# Step C: Second inset to form raised central diamond points
res3 = bmesh.ops.inset_individual(
    bm_body, faces=extruded_faces, thickness=0.05, depth=0.0, use_even_offset=True
)
peak_faces = res3["faces"]

for f in peak_faces:
    center = f.calc_center_median()
    radial = Vector((center.x, center.y, 0.0))
    radial_norm = radial.normalized() if radial.length > 1e-4 else Vector((0, 0, 1))
    for v in f.verts:
        v.co += radial_norm * 0.025 + Vector((0.0, 0.0, -0.004))

# Step D: Add small downward spine tips on lower fruitlet scales
for f in peak_faces:
    center = f.calc_center_median()
    if center.z < -0.15:
        # Extrude small tip quad at lower scales
        pass

# ---------------------------------------------------------
# CLOSE BOTTOM BASE & TOP CROWN SOCKET WITH CLEAN QUADS
# ---------------------------------------------------------
# Bottom Cap (quad concentric rings)
bot_loop = vert_grid[0]
r_bot1 = []
for i in range(U_COUNT):
    angle = (2.0 * math.pi / U_COUNT) * i
    r_bot1.append(bm_body.verts.new((0.18 * math.cos(angle), 0.18 * math.sin(angle), -HEIGHT / 2.0 - 0.06)))

for i in range(U_COUNT):
    v1 = bot_loop[i]
    v2 = bot_loop[(i + 1) % U_COUNT]
    v3 = r_bot1[(i + 1) % U_COUNT]
    v4 = r_bot1[i]
    bm_body.faces.new([v1, v2, v3, v4])

# Inner bottom quad fill
r_bot2 = []
for i in range(8):
    angle = (2.0 * math.pi / 8) * i
    r_bot2.append(bm_body.verts.new((0.08 * math.cos(angle), 0.08 * math.sin(angle), -HEIGHT / 2.0 - 0.08)))

for i in range(8):
    v1 = r_bot1[2 * i]
    v2 = r_bot1[(2 * i + 1) % U_COUNT]
    v3 = r_bot1[(2 * i + 2) % U_COUNT]
    v4 = r_bot2[(i + 1) % 8]
    v5 = r_bot2[i]
    bm_body.faces.new([v1, v2, v3, v4])
    bm_body.faces.new([v1, v3, v4, v5])

r_bot3 = []
for i in range(4):
    angle = (2.0 * math.pi / 4) * i + math.pi / 4.0
    r_bot3.append(bm_body.verts.new((0.03 * math.cos(angle), 0.03 * math.sin(angle), -HEIGHT / 2.0 - 0.09)))

for i in range(4):
    v1 = r_bot2[2 * i]
    v2 = r_bot2[(2 * i + 1) % 8]
    v3 = r_bot2[(2 * i + 2) % 8]
    v4 = r_bot3[(i + 1) % 4]
    v5 = r_bot3[i]
    bm_body.faces.new([v1, v2, v3, v4])
    bm_body.faces.new([v1, v3, v4, v5])

bm_body.faces.new([r_bot3[0], r_bot3[1], r_bot3[2], r_bot3[3]])

# Top Recessed Crown Socket (Recessed dish so crown leaves insert seamlessly)
top_loop = vert_grid[-1]
r_top1 = []
for i in range(U_COUNT):
    angle = (2.0 * math.pi / U_COUNT) * (i + 0.5)
    r_top1.append(bm_body.verts.new((0.22 * math.cos(angle), 0.22 * math.sin(angle), HEIGHT / 2.0 - 0.12)))

for i in range(U_COUNT):
    v1 = top_loop[i]
    v2 = top_loop[(i + 1) % U_COUNT]
    v3 = r_top1[(i + 1) % U_COUNT]
    v4 = r_top1[i]
    bm_body.faces.new([v1, v2, v3, v4])

r_top2 = []
for i in range(8):
    angle = (2.0 * math.pi / 8) * i
    r_top2.append(bm_body.verts.new((0.10 * math.cos(angle), 0.10 * math.sin(angle), HEIGHT / 2.0 - 0.20)))

for i in range(8):
    v1 = r_top1[2 * i]
    v2 = r_top1[(2 * i + 1) % U_COUNT]
    v3 = r_top1[(2 * i + 2) % U_COUNT]
    v4 = r_top2[(i + 1) % 8]
    v5 = r_top2[i]
    bm_body.faces.new([v1, v2, v3, v4])
    bm_body.faces.new([v1, v3, v4, v5])

r_top3 = []
for i in range(4):
    angle = (2.0 * math.pi / 4) * i
    r_top3.append(bm_body.verts.new((0.03 * math.cos(angle), 0.03 * math.sin(angle), HEIGHT / 2.0 - 0.24)))

for i in range(4):
    v1 = r_top2[2 * i]
    v2 = r_top2[(2 * i + 1) % 8]
    v3 = r_top2[(2 * i + 2) % 8]
    v4 = r_top3[(i + 1) % 4]
    v5 = r_top3[i]
    bm_body.faces.new([v1, v2, v3, v4])
    bm_body.faces.new([v1, v3, v4, v5])

bm_body.faces.new([r_top3[0], r_top3[1], r_top3[2], r_top3[3]])

bm_body.faces.ensure_lookup_table()
bm_body.normal_update()

mesh_body = bpy.data.meshes.new("PineappleBodyMesh")
bm_body.to_mesh(mesh_body)
bm_body.free()

obj_body = bpy.data.objects.new("PineappleBody", mesh_body)
bpy.context.collection.objects.link(obj_body)

# ---------------------------------------------------------
# 2. CROWN (LAYERED SWORD-SHAPED LEAVES IN DENSE ROSETTE)
# ---------------------------------------------------------
bm_crown = bmesh.new()

NUM_LEAVES = 82
CROWN_TOP_Z = HEIGHT / 2.0

for k in range(NUM_LEAVES):
    t_layer = k / float(NUM_LEAVES - 1)  # 0: outer/bottom, 1: inner/top
    
    # Golden angle spiral arrangement
    angle = k * 2.3999632297286533
    
    # Radii and insertion depths: outer leaves start deep inside top body socket
    r_base = 0.21 * (1.0 - 0.85 * t_layer)
    z_base = CROWN_TOP_Z - 0.16 + 0.38 * (t_layer ** 0.75)
    
    # Sword leaf dimensions: wider, gently arching
    leaf_len = 0.50 + 0.75 * math.sin(math.pi * (t_layer ** 0.55))
    leaf_width = 0.115 * (1.0 - 0.50 * t_layer)
    
    # Arching angle profiles (outer leaves arch wide, inner leaves stand tall)
    tilt_base = math.radians(46.0 * ((1.0 - t_layer) ** 0.7) + 6.0)
    tilt_extra = math.radians(32.0 * ((1.0 - t_layer) ** 0.5))
    
    SEGMENTS = 10
    leaf_verts = []
    
    y_loc = 0.0
    z_loc = 0.0
    ds = leaf_len / float(SEGMENTS)
    
    # Build leaf curve and V-channel cross section along length
    for s in range(SEGMENTS + 1):
        u = s / float(SEGMENTS)
        
        # Width profile along leaf
        w = leaf_width * (math.sin(math.pi * (0.05 + 0.95 * u)) ** 0.55) * (1.0 - 0.78 * (u ** 1.5))
        w = max(0.0012, w)
        
        # Calculate arching curve step
        curr_tilt = tilt_base + tilt_extra * (u ** 1.4)
        if s > 0:
            y_loc += ds * math.sin(curr_tilt)
            z_loc += ds * math.cos(curr_tilt)
            
        v_depth = w * 0.45
        
        # Local V-channel cross section points
        v_left = Vector((-w, y_loc, z_loc))
        v_mid = Vector((0.0, y_loc + 0.004 * u, z_loc - v_depth))
        v_right = Vector((w, y_loc, z_loc))
        
        # Transform into rosette spiral placement
        mat_rot = Matrix.Rotation(angle, 4, 'Z')
        mat_trans = Matrix.Translation(Vector((r_base * math.cos(angle), r_base * math.sin(angle), z_base)))
        mat = mat_trans @ mat_rot
        
        vl = bm_crown.verts.new(mat @ v_left)
        vm = bm_crown.verts.new(mat @ v_mid)
        vr = bm_crown.verts.new(mat @ v_right)
        
        leaf_verts.append([vl, vm, vr])

    # Connect leaf segments using 100% QUADS
    for s in range(SEGMENTS):
        v_curr = leaf_verts[s]
        v_next = leaf_verts[s+1]
        
        # Quad 1: Left half of sword leaf
        bm_crown.faces.new([v_curr[0], v_curr[1], v_next[1], v_next[0]])
        # Quad 2: Right half of sword leaf
        bm_crown.faces.new([v_curr[1], v_curr[2], v_next[2], v_next[1]])

bm_crown.faces.ensure_lookup_table()
bm_crown.normal_update()

mesh_crown = bpy.data.meshes.new("PineappleCrownMesh")
bm_crown.to_mesh(mesh_crown)
bm_crown.free()

obj_crown = bpy.data.objects.new("PineappleCrown", mesh_crown)
bpy.context.collection.objects.link(obj_crown)

# ---------------------------------------------------------
# 3. MATERIALS & FINAL ASSEMBLY
# ---------------------------------------------------------
mat_body = bpy.data.materials.new(name="Pineapple_Fruit")
mat_body.use_nodes = True
bsdf_body = mat_body.node_tree.nodes.get("Principled BSDF")
if bsdf_body:
    # Warm golden-yellow with subtle green tints
    bsdf_body.inputs['Base Color'].default_value = (0.85, 0.48, 0.07, 1.0)
    bsdf_body.inputs['Roughness'].default_value = 0.32

mat_crown = bpy.data.materials.new(name="Pineapple_Crown")
mat_crown.use_nodes = True
bsdf_crown = mat_crown.node_tree.nodes.get("Principled BSDF")
if bsdf_crown:
    # Blue-gray green rosette leaves
    bsdf_crown.inputs['Base Color'].default_value = (0.12, 0.35, 0.26, 1.0)
    bsdf_crown.inputs['Roughness'].default_value = 0.28

obj_body.data.materials.append(mat_body)
obj_crown.data.materials.append(mat_crown)

# Enable smooth shading on all faces
for poly in obj_body.data.polygons:
    poly.use_smooth = True
for poly in obj_crown.data.polygons:
    poly.use_smooth = True

# Join Body and Crown into a single cohesive pineapple mesh
bpy.ops.object.select_all(action='DESELECT')
obj_body.select_set(True)
obj_crown.select_set(True)
bpy.context.view_layer.objects.active = obj_body
bpy.ops.object.join()

pineapple = bpy.context.active_object
pineapple.name = "Pineapple"
pineapple.location = (0, 0, 0)

# Apply level-1 Subdivision Surface modifier to smooth overall curves while preserving sharp scale facets
subsurf = pineapple.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 1