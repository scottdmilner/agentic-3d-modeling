import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear existing objects, meshes, and materials from scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ---------------------------------------------------------
# 1. PINEAPPLE BODY (PARAMETRIC DIAMOND GRID & HIGH-RELIEF SCALES)
# ---------------------------------------------------------
U_COUNT = 16   # Circumference diamond count
V_COUNT = 20   # Vertical rows
HEIGHT = 2.4
R_MAX = 0.92

def barrel_radius(t):
    # t in [0, 1] -> returns radius for plump pineapple barrel shape
    y = (t - 0.48) * 2.05
    y = max(-0.99, min(0.99, y))
    return R_MAX * (1.0 - y**2)**0.40 + 0.08

bm_body = bmesh.new()

# Generate staggered vertex grid for diamond pattern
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

# Store border edges to sharpen diamond grid facets
diamond_border_edges = set()

# Construct raised, sharply faceted fruitlet scale segments
for j in range(V_COUNT - 1):
    for i in range(U_COUNT):
        if j % 2 == 0:
            v_bot = vert_grid[j][i]
            v_right = vert_grid[j+1][i]
            v_top = vert_grid[j+2][i]
            v_left = vert_grid[j+1][(i-1) % U_COUNT]
        else:
            v_bot = vert_grid[j][i]
            v_right = vert_grid[j+1][(i+1) % U_COUNT]
            v_top = vert_grid[j+2][i]
            v_left = vert_grid[j+1][i]

        C = [v_bot, v_right, v_top, v_left]
        center_co = sum((v.co for v in C), Vector()) / 4.0
        
        # Outward radial normal at cell center
        norm_xy = Vector((center_co.x, center_co.y, 0.0))
        if norm_xy.length > 1e-4:
            normal = norm_xy.normalized()
        else:
            normal = Vector((0.0, 0.0, 1.0))
            
        # Recessed inset ring vertices (deep border groove of scale)
        I_verts = []
        for v_c in C:
            to_center = center_co - v_c.co
            inset_co = v_c.co + to_center * 0.30 - normal * 0.035
            I_verts.append(bm_body.verts.new(inset_co))

        # Prominent central apex / peak for sharp fruitlet structure
        peak_co = center_co + normal * 0.14 - Vector((0.0, 0.0, 0.015))
        v_peak = bm_body.verts.new(peak_co)

        # Outer groove quads
        for idx in range(4):
            v_c1 = C[idx]
            v_c2 = C[(idx + 1) % 4]
            v_i2 = I_verts[(idx + 1) % 4]
            v_i1 = I_verts[idx]
            try:
                f = bm_body.faces.new([v_c1, v_c2, v_i2, v_i1])
                for e in f.edges:
                    diamond_border_edges.add(e)
            except ValueError:
                pass

        # Pyramidal peak triangles forming raised diamond facet faces
        for idx in range(4):
            v_i1 = I_verts[idx]
            v_i2 = I_verts[(idx + 1) % 4]
            try:
                f = bm_body.faces.new([v_i1, v_i2, v_peak])
            except ValueError:
                pass

        # Small dark spine tips protruding downward at bottom/middle scales
        if center_co.z < 0.2:
            spine_dir = (normal * 0.5 + Vector((0.0, 0.0, -0.6))).normalized()
            spine_len = 0.048 if center_co.z < -0.35 else 0.030
            spine_co = peak_co + spine_dir * spine_len
            v_spine = bm_body.verts.new(spine_co)
            
            try:
                bm_body.faces.new([I_verts[0], I_verts[1], v_spine])
                bm_body.faces.new([I_verts[1], I_verts[2], v_spine])
                bm_body.faces.new([I_verts[2], I_verts[3], v_spine])
                bm_body.faces.new([I_verts[3], I_verts[0], v_spine])
            except ValueError:
                pass

# Cap bottom of body
bot_v = bm_body.verts.new((0.0, 0.0, -HEIGHT / 2.0 - 0.08))
for i in range(U_COUNT):
    v1 = vert_grid[0][i]
    v2 = vert_grid[0][(i+1) % U_COUNT]
    try:
        bm_body.faces.new([v1, v2, bot_v])
    except ValueError:
        pass

# Cap top of body lower down so leaves embed cleanly without a visible gap
top_v = bm_body.verts.new((0.0, 0.0, HEIGHT / 2.0 - 0.12))
top_row = vert_grid[-1]
for i in range(U_COUNT):
    v1 = top_row[i]
    v2 = top_row[(i+1) % U_COUNT]
    try:
        bm_body.faces.new([v1, top_v, v2])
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
# 2. CROWN (LAYERED ARCHING SWORD-SHAPED LEAVES ROSETTE)
# ---------------------------------------------------------
bm_crown = bmesh.new()

NUM_LEAVES = 92
# Sunk deep into the top of the fruit body to eliminate floating gap
CROWN_BASE_Z = HEIGHT / 2.0 - 0.28

for k in range(NUM_LEAVES):
    t_layer = k / float(NUM_LEAVES)  # 0: outer/bottom, 1: inner/top
    
    # Golden angle phyllotaxis spiral
    angle = k * 2.3999632297286533
    r_base = 0.32 * (1.0 - 0.88 * t_layer)
    z_base = CROWN_BASE_Z + 0.32 * (t_layer ** 0.85)
    
    # Wide arching outer leaves (~75 deg), upright center leaves (~8 deg)
    tilt_rad = math.radians(75.0 * ((1.0 - t_layer) ** 0.75) + 8.0)
    
    leaf_len = 0.75 + 0.75 * math.sin(math.pi * (t_layer ** 0.55))
    # Broad sword shape at base, tapering towards tip
    leaf_width_base = 0.165 * (1.0 - 0.45 * t_layer)
    
    SEGMENTS = 11
    leaf_verts = []
    
    # Curved sword blade cross-sections
    for s in range(SEGMENTS + 1):
        st = s / float(SEGMENTS)
        
        # Taper profile: wide through lower middle, tapering to sharp point
        w = leaf_width_base * math.sin(math.pi * (1.0 - 0.82 * st)) * (1.0 - st**1.1) + 0.002
        if s == SEGMENTS:
            w = 0.0005
            
        y_loc = st * leaf_len
        # Graceful outward arching curvature along leaf length
        arch_factor = 0.38 * (st ** 2.2) * (1.0 - 0.4 * t_layer)
        z_loc = -arch_factor * leaf_len
        
        # V-channeled center keel
        v_depth = w * 0.42
        
        if s == SEGMENTS:
            vt = bm_crown.verts.new((0.0, y_loc, z_loc))
            leaf_verts.append([vt, vt, vt])
        else:
            vl = bm_crown.verts.new((-w, y_loc, z_loc))
            vm = bm_crown.verts.new((0.0, y_loc, z_loc - v_depth))
            vr = bm_crown.verts.new((w, y_loc, z_loc))
            leaf_verts.append([vl, vm, vr])

    # Connect leaf segment quads
    for s in range(SEGMENTS):
        v_curr = leaf_verts[s]
        v_next = leaf_verts[s+1]
        
        if s == SEGMENTS - 1:
            try:
                bm_crown.faces.new([v_curr[0], v_curr[1], v_next[1]])
                bm_crown.faces.new([v_curr[1], v_curr[2], v_next[1]])
            except ValueError:
                pass
        else:
            try:
                bm_crown.faces.new([v_curr[0], v_curr[1], v_next[1], v_next[0]])
                bm_crown.faces.new([v_curr[1], v_curr[2], v_next[2], v_next[1]])
            except ValueError:
                pass

    # Orient leaf into rosette structure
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
# 3. MATERIALS & FINISHING
# ---------------------------------------------------------
mat_body = bpy.data.materials.new(name="Pineapple_Fruit")
mat_body.use_nodes = True
bsdf_body = mat_body.node_tree.nodes.get("Principled BSDF")
if bsdf_body:
    # Warm golden-yellow with subtle green tints
    bsdf_body.inputs['Base Color'].default_value = (0.84, 0.50, 0.08, 1.0)
    bsdf_body.inputs['Roughness'].default_value = 0.35

mat_crown = bpy.data.materials.new(name="Pineapple_Crown")
mat_crown.use_nodes = True
bsdf_crown = mat_crown.node_tree.nodes.get("Principled BSDF")
if bsdf_crown:
    # Blue-gray green
    bsdf_crown.inputs['Base Color'].default_value = (0.15, 0.36, 0.28, 1.0)
    bsdf_crown.inputs['Roughness'].default_value = 0.30

obj_body.data.materials.append(mat_body)
obj_crown.data.materials.append(mat_crown)

# Enable smooth shading on leaves and body faces
for poly in obj_body.data.polygons:
    poly.use_smooth = True
for poly in obj_crown.data.polygons:
    poly.use_smooth = True

# Join Body and Crown into a single assembly object
bpy.ops.object.select_all(action='DESELECT')
obj_body.select_set(True)
obj_crown.select_set(True)
bpy.context.view_layer.objects.active = obj_body
bpy.ops.object.join()

pineapple = bpy.context.active_object
pineapple.name = "Pineapple"
pineapple.location = (0, 0, 0)