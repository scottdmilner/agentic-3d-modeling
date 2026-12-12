import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear existing mesh objects from scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)

# ---------------------------------------------------------
# 1. PINEAPPLE BODY (DIAMOND GRID & SCALES)
# ---------------------------------------------------------
U_COUNT = 14   # Circumference diamond count
V_COUNT = 18   # Vertical rows (must be even)
HEIGHT = 2.2
R_MAX = 0.85

def barrel_radius(t):
    # t in [0, 1] -> returns radius for plump pineapple barrel shape
    y = (t - 0.48) * 2.05
    y = max(-0.99, min(0.99, y))
    return R_MAX * (1.0 - y**2)**0.42 + 0.06

bm = bmesh.new()

# Generate staggered vertex grid
vert_grid = []
for j in range(V_COUNT + 1):
    t = j / V_COUNT
    z = -HEIGHT / 2.0 + HEIGHT * t
    r = barrel_radius(t)
    shift = 0.5 * (j % 2)
    row = []
    for i in range(U_COUNT):
        angle = (2.0 * math.pi / U_COUNT) * (i + shift)
        x = r * math.cos(angle)
        y = r * math.sin(angle)
        v = bm.verts.new((x, y, z))
        row.append(v)
    vert_grid.append(row)

bm.verts.ensure_lookup_table()

# Generate interlocking diamond quad faces
body_faces = []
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

        try:
            f = bm.faces.new([v_bot, v_right, v_top, v_left])
            body_faces.append(f)
        except ValueError:
            pass

bm.faces.ensure_lookup_table()
bm.normal_update()

# Detail each scale segment (inset, extrude, peak, and spine tips)
initial_faces = list(body_faces)

for face in initial_faces:
    center = face.calc_center()
    normal = face.normal.copy()
    z_pos = center.z
    
    # Inset face to create groove border
    inset_res = bmesh.ops.inset_individual(bm, faces=[face], thickness=0.025, use_even_offset=True)
    inner_faces = inset_res['faces']
    if not inner_faces:
        continue
        
    inner_face = inner_faces[0]
    
    # Extrude inner face outward
    ext_res = bmesh.ops.extrude_discrete_faces(bm, faces=[inner_face])
    ext_face = ext_res['faces'][0]
    
    # Translate extruded face along normal
    bmesh.ops.translate(bm, vec=normal * 0.038, verts=ext_face.verts)
    
    # Poke face to create central pyramidal peak
    poke_res = bmesh.ops.poke(bm, faces=[ext_face])
    poke_vert = poke_res['v_center']
    poke_vert.co += normal * 0.048
    
    # Extrude spine tip from scale center (pointing slightly downward and outward)
    spine_dir = (normal * 0.65 + Vector((0, 0, -0.45))).normalized()
    spine_length = 0.065 if z_pos < -0.35 else 0.042
    
    spine_ext = bmesh.ops.extrude_vert_indiv(bm, verts=[poke_vert])
    spine_vert = spine_ext['verts'][0]
    spine_vert.co = poke_vert.co + spine_dir * spine_length

# Cap bottom of body
bot_v = bm.verts.new((0, 0, -HEIGHT/2.0 - 0.05))
for i in range(U_COUNT):
    v1 = vert_grid[0][i]
    v2 = vert_grid[0][(i+1) % U_COUNT]
    try:
        bm.faces.new([v1, v2, bot_v])
    except ValueError:
        pass

# Cap top of body
top_v = bm.verts.new((0, 0, HEIGHT/2.0 + 0.02))
top_row = vert_grid[-1]
for i in range(U_COUNT):
    v1 = top_row[i]
    v2 = top_row[(i+1) % U_COUNT]
    try:
        bm.faces.new([v1, top_v, v2])
    except ValueError:
        pass

mesh_body = bpy.data.meshes.new("PineappleBodyMesh")
bm.to_mesh(mesh_body)
bm.free()

obj_body = bpy.data.objects.new("PineappleBody", mesh_body)
bpy.context.collection.objects.link(obj_body)

# ---------------------------------------------------------
# 2. CROWN (SWORD-SHAPED LEAVES ROSETTE)
# ---------------------------------------------------------
bm_crown = bmesh.new()

NUM_LEAVES = 72
CROWN_BASE_Z = HEIGHT / 2.0 - 0.08

for k in range(NUM_LEAVES):
    t_layer = k / float(NUM_LEAVES)  # 0: outer/bottom, 1: inner/top
    
    # Golden angle phyllotaxis spiral
    angle = k * math.radians(137.507769)
    r_base = 0.22 * (1.0 - 0.85 * t_layer)
    z_base = CROWN_BASE_Z + 0.38 * (t_layer ** 0.8)
    
    # Spreading tilt: outer leaves bend outwards (~65 deg), inner leaves stand tall (~6 deg)
    tilt_deg = 65.0 * ((1.0 - t_layer) ** 0.75) + 6.0
    tilt_rad = math.radians(tilt_deg)
    
    leaf_len = 0.65 + 0.65 * math.sin(math.pi * (t_layer ** 0.65))
    leaf_width = 0.088 * (1.0 - 0.5 * t_layer)
    
    SEGMENTS = 10
    leaf_verts = []
    
    # Generate channeled V-shaped leaf in local space
    for s in range(SEGMENTS + 1):
        st = s / float(SEGMENTS)
        
        # Leaf width profile (widens then tapers to sharp point)
        w = leaf_width * math.sin(math.pi * st)**0.55 * (1.0 - 0.85 * st) + 0.0015
        if s == SEGMENTS:
            w = 0.0
            
        y_loc = st * leaf_len
        z_loc = -0.22 * (st ** 1.75) * leaf_len
        v_depth = w * 0.55
        
        if s == SEGMENTS:
            vt = bm_crown.verts.new((0, y_loc, z_loc))
            leaf_verts.append([vt, vt, vt])
        else:
            vl = bm_crown.verts.new((-w, y_loc, z_loc))
            vm = bm_crown.verts.new((0, y_loc, z_loc - v_depth))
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

mesh_crown = bpy.data.meshes.new("PineappleCrownMesh")
bm_crown.to_mesh(mesh_crown)
bm_crown.free()

obj_crown = bpy.data.objects.new("PineappleCrown", mesh_crown)
bpy.context.collection.objects.link(obj_crown)

# ---------------------------------------------------------
# 3. ASSEMBLY, MODIFIERS & MATERIALS
# ---------------------------------------------------------
# Join Body and Crown into a single object
bpy.ops.object.select_all(action='DESELECT')
obj_body.select_set(True)
obj_crown.select_set(True)
bpy.context.view_layer.objects.active = obj_body
bpy.ops.object.join()

pineapple = bpy.context.active_object
pineapple.name = "Pineapple"
pineapple.location = (0, 0, 0)

# Apply smooth shading
bpy.ops.object.shade_smooth()

# Add Subdivision Surface Modifier
subsurf = pineapple.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 1

# Materials for body and crown
mat_body = bpy.data.materials.new(name="Pineapple_Fruit")
mat_body.use_nodes = True
bsdf_body = mat_body.node_tree.nodes.get("Principled BSDF")
if bsdf_body:
    # Warm golden-yellow with subtle green tints
    bsdf_body.inputs['Base Color'].default_value = (0.85, 0.52, 0.08, 1.0)
    bsdf_body.inputs['Roughness'].default_value = 0.35

mat_crown = bpy.data.materials.new(name="Pineapple_Crown")
mat_crown.use_nodes = True
bsdf_crown = mat_crown.node_tree.nodes.get("Principled BSDF")
if bsdf_crown:
    # Blue-gray green
    bsdf_crown.inputs['Base Color'].default_value = (0.16, 0.38, 0.30, 1.0)
    bsdf_crown.inputs['Roughness'].default_value = 0.28

pineapple.data.materials.append(mat_body)
pineapple.data.materials.append(mat_crown)

# Assign crown faces to the crown material
for poly in pineapple.data.polygons:
    if poly.center.z > HEIGHT / 2.0 - 0.15 and len(poly.vertices) <= 4:
        poly.material_index = 1
    else:
        poly.material_index = 0