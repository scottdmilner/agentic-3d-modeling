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
# 1. PINEAPPLE BODY (DIAMOND GRID WITH RAISED FRUITLET SCALES)
# ---------------------------------------------------------
U_COUNT = 16   # Circumferential division count
V_COUNT = 16   # Vertical division count
HEIGHT = 2.30
R_MAX = 0.88

def barrel_radius(t):
    """Smooth barrel shape radius function from bottom (t=0) to top (t=1)."""
    s = (t - 0.48) * 2.0
    s = max(-1.0, min(1.0, s))
    return R_MAX * math.cos(s * math.pi * 0.45) ** 0.55 + 0.05

bm_body = bmesh.new()

# Generate staggered vertex grid for continuous diamond pattern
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

# Create raised 3D pyramidal fruitlet scales over the surface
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

        center_co = (v_bot.co + v_right.co + v_top.co + v_left.co) * 0.25
        radial = Vector((center_co.x, center_co.y, 0.0))
        r_len = radial.length
        radial_norm = radial / r_len if r_len > 1e-4 else Vector((1.0, 0.0, 0.0))

        # Peak of the fruitlet scale, pushed outwards with downward tilt
        peak_co = center_co + radial_norm * 0.08 + Vector((0.0, 0.0, -0.015))
        
        # Add spine protrusion for lower scales
        if center_co.z < -0.2:
            peak_co += Vector((0.0, 0.0, -0.018)) + radial_norm * 0.01

        v_peak = bm_body.verts.new(peak_co)

        # 4 triangular faces forming each raised 3D scale pyramid
        bm_body.faces.new([v_bot, v_right, v_peak])
        bm_body.faces.new([v_right, v_top, v_peak])
        bm_body.faces.new([v_top, v_left, v_peak])
        bm_body.faces.new([v_left, v_bot, v_peak])

# Bottom cap (closing base)
v_bottom_center = bm_body.verts.new((0.0, 0.0, -HEIGHT / 2.0 - 0.06))
for i in range(U_COUNT):
    v1 = vert_grid[0][i]
    v2 = vert_grid[0][(i + 1) % U_COUNT]
    bm_body.faces.new([v2, v1, v_bottom_center])

# Top cap (closing apex under crown)
v_top_center = bm_body.verts.new((0.0, 0.0, HEIGHT / 2.0 + 0.02))
for i in range(U_COUNT):
    v1 = vert_grid[-1][i]
    v2 = vert_grid[-1][(i + 1) % U_COUNT]
    bm_body.faces.new([v1, v2, v_top_center])

bm_body.verts.ensure_lookup_table()
bm_body.faces.ensure_lookup_table()
bm_body.normal_update()

mesh_body = bpy.data.meshes.new("PineappleBodyMesh")
bm_body.to_mesh(mesh_body)
bm_body.free()

obj_body = bpy.data.objects.new("PineappleBody", mesh_body)
bpy.context.collection.objects.link(obj_body)

# ---------------------------------------------------------
# 2. CROWN (LAYERED SWORD-SHAPED LEAVES IN ROSETTE)
# ---------------------------------------------------------
bm_crown = bmesh.new()

NUM_LEAVES = 80
CROWN_TOP_Z = HEIGHT / 2.0

for k in range(NUM_LEAVES):
    t_layer = k / float(NUM_LEAVES - 1)  # 0: outer/bottom, 1: inner/top
    
    # Golden angle spiral arrangement
    angle = k * 2.3999632297286533
    
    r_base = 0.22 * (1.0 - 0.85 * t_layer)
    z_base = CROWN_TOP_Z - 0.12 + 0.38 * (t_layer ** 0.70)
    
    leaf_len = 0.50 + 0.70 * math.sin(math.pi * (t_layer ** 0.55))
    leaf_width = 0.11 * (1.0 - 0.50 * t_layer)
    
    tilt_base = math.radians(48.0 * ((1.0 - t_layer) ** 0.7) + 6.0)
    tilt_extra = math.radians(32.0 * ((1.0 - t_layer) ** 0.5))
    
    SEGMENTS = 10
    leaf_verts = []
    
    y_loc = 0.0
    z_loc = 0.0
    ds = leaf_len / float(SEGMENTS)
    
    for s in range(SEGMENTS + 1):
        u = s / float(SEGMENTS)
        
        w = leaf_width * (math.sin(math.pi * (0.05 + 0.95 * u)) ** 0.55) * (1.0 - 0.82 * (u ** 1.5))
        w = max(0.002, w)
        
        curr_tilt = tilt_base + tilt_extra * (u ** 1.4)
        if s > 0:
            y_loc += ds * math.sin(curr_tilt)
            z_loc += ds * math.cos(curr_tilt)
            
        v_depth = w * 0.38
        
        v_left = Vector((-w, y_loc, z_loc))
        v_mid = Vector((0.0, y_loc + 0.003 * u, z_loc - v_depth))
        v_right = Vector((w, y_loc, z_loc))
        
        mat_rot = Matrix.Rotation(angle, 4, 'Z')
        mat_trans = Matrix.Translation(Vector((r_base * math.cos(angle), r_base * math.sin(angle), z_base)))
        mat = mat_trans @ mat_rot
        
        vl = bm_crown.verts.new(mat @ v_left)
        vm = bm_crown.verts.new(mat @ v_mid)
        vr = bm_crown.verts.new(mat @ v_right)
        
        leaf_verts.append([vl, vm, vr])

    # Connect leaf segments with quads along leaf length
    for s in range(SEGMENTS):
        v_curr = leaf_verts[s]
        v_next = leaf_verts[s+1]
        
        bm_crown.faces.new([v_curr[0], v_curr[1], v_next[1], v_next[0]])
        bm_crown.faces.new([v_curr[1], v_curr[2], v_next[2], v_next[1]])

bm_crown.faces.ensure_lookup_table()
bm_crown.normal_update()

mesh_crown = bpy.data.meshes.new("PineappleCrownMesh")
bm_crown.to_mesh(mesh_crown)
bm_crown.free()

obj_crown = bpy.data.objects.new("PineappleCrown", mesh_crown)
bpy.context.collection.objects.link(obj_crown)

# ---------------------------------------------------------
# 3. MATERIALS AND FINAL ASSEMBLY
# ---------------------------------------------------------
mat_body = bpy.data.materials.new(name="Pineapple_Fruit")
mat_body.use_nodes = True
bsdf_body = mat_body.node_tree.nodes.get("Principled BSDF")
if bsdf_body:
    bsdf_body.inputs['Base Color'].default_value = (0.88, 0.52, 0.08, 1.0)
    bsdf_body.inputs['Roughness'].default_value = 0.32

mat_crown = bpy.data.materials.new(name="Pineapple_Crown")
mat_crown.use_nodes = True
bsdf_crown = mat_crown.node_tree.nodes.get("Principled BSDF")
if bsdf_crown:
    bsdf_crown.inputs['Base Color'].default_value = (0.12, 0.32, 0.22, 1.0)
    bsdf_crown.inputs['Roughness'].default_value = 0.28

obj_body.data.materials.append(mat_body)
obj_crown.data.materials.append(mat_crown)

# Set smooth shading
for poly in obj_body.data.polygons:
    poly.use_smooth = True
for poly in obj_crown.data.polygons:
    poly.use_smooth = True

# Join body and crown into single cohesive pineapple object
bpy.ops.object.select_all(action='DESELECT')
obj_body.select_set(True)
obj_crown.select_set(True)
bpy.context.view_layer.objects.active = obj_body
bpy.ops.object.join()

pineapple = bpy.context.active_object
pineapple.name = "Pineapple"
pineapple.location = (0, 0, 0)

# Apply level-1 Subdivision Surface modifier
subsurf = pineapple.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 1