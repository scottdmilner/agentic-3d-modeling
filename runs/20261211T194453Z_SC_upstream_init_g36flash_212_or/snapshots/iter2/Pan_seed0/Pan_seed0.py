import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing mesh objects and materials from the scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

# ==========================================
# MATERIALS SETUP
# ==========================================

def create_material(name, color, roughness=0.4, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
        bsdf.inputs['Metallic'].default_value = metallic
    return mat

# Dark blue-gray non-stick interior
mat_interior = create_material("Mat_Interior_BlueGray", (0.04, 0.06, 0.09, 1.0), roughness=0.35, metallic=0.05)
# Dark charcoal exterior body
mat_exterior = create_material("Mat_Exterior_Dark", (0.015, 0.015, 0.02, 1.0), roughness=0.5, metallic=0.0)
# Brushed steel bottom plate
mat_bottom = create_material("Mat_Steel_Bottom", (0.35, 0.35, 0.38, 1.0), roughness=0.3, metallic=0.85)
# Light wooden grip
mat_wood = create_material("Mat_Light_Wood", (0.62, 0.40, 0.20, 1.0), roughness=0.4, metallic=0.0)
# Satin metal hardware (bracket/rivets/neck/liner)
mat_metal = create_material("Mat_Metal_Hardware", (0.3, 0.3, 0.33, 1.0), roughness=0.25, metallic=0.9)


# ==========================================
# 1. PAN BODY GEOMETRY (Lathe / Spin)
# ==========================================

# 2D cross-section profile of frying pan (Radius X, Height Z)
profile_points = [
    (0.000, 0.0040),   # Interior center
    (0.090, 0.0040),   # Inner flat floor
    (0.110, 0.0070),   # Inner curve to wall
    (0.138, 0.0450),   # Flared wall top inner
    (0.141, 0.0480),   # Rim crest inner
    (0.142, 0.0470),   # Rim crest outer
    (0.138, 0.0420),   # Outer wall top
    (0.112, 0.0020),   # Outer bottom curve
    (0.095, 0.0000),   # Outer base plate edge
    (0.000, 0.0000),   # Base center
]

bm_body = bmesh.new()

prof_verts = [bm_body.verts.new((pt[0], 0, pt[1])) for pt in profile_points]
for i in range(len(prof_verts) - 1):
    bm_body.edges.new((prof_verts[i], prof_verts[i+1]))

# Spin profile 360 degrees around Z axis
spin_res = 64
bmesh.ops.spin(
    bm_body,
    geom=bm_body.edges[:] + bm_body.verts[:],
    angle=math.radians(360),
    steps=spin_res,
    axis=(0, 0, 1),
    cent=(0, 0, 0)
)

# Merge central axis vertices
bmesh.ops.remove_doubles(bm_body, verts=bm_body.verts, dist=0.0005)

# Assign face materials directly in BMesh
bm_body.faces.ensure_lookup_table()
for f in bm_body.faces:
    center = f.calc_center_median()
    norm = f.normal
    r = math.hypot(center.x, center.y)
    
    if center.z <= 0.001 and norm.z < -0.5:
        f.material_index = 2  # Steel bottom disk
    elif norm.z > -0.1 and center.z >= 0.003 and r < 0.140:
        f.material_index = 0  # Interior non-stick blue-gray
    else:
        f.material_index = 1  # Outer dark body

mesh_body = bpy.data.meshes.new("PanBodyMesh")
bm_body.to_mesh(mesh_body)
bm_body.free()

obj_body = bpy.data.objects.new("Pan_Body", mesh_body)
bpy.context.collection.objects.link(obj_body)

obj_body.data.materials.append(mat_interior)  # Index 0
obj_body.data.materials.append(mat_exterior)  # Index 1
obj_body.data.materials.append(mat_bottom)    # Index 2

for poly in obj_body.data.polygons:
    poly.use_smooth = True

mod_sub = obj_body.modifiers.new("Subsurf", 'SUBSURF')
mod_sub.levels = 1
mod_sub.render_levels = 2


# ==========================================
# 2. BRACKET & RIVETS
# ==========================================

bracket_y = -0.136
bracket_z = 0.034

# Curved mounting bracket on outer wall
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, bracket_y - 0.004, bracket_z))
obj_bracket = bpy.context.active_object
obj_bracket.name = "Handle_Bracket"
obj_bracket.scale = (0.034, 0.010, 0.020)
bpy.ops.object.transform_apply(scale=True)

bm_br = bmesh.new()
bm_br.from_mesh(obj_bracket.data)
for v in bm_br.verts:
    if v.co.z < 0:
        v.co.x *= 0.82
bm_br.to_mesh(obj_bracket.data)
bm_br.free()

mod_bev = obj_bracket.modifiers.new("Bevel", 'BEVEL')
mod_bev.width = 0.002
mod_bev.segments = 3
obj_bracket.data.materials.append(mat_metal)

# Rivets (2 rivets attaching bracket to pan body)
rivets = []
for side in [-1, 1]:
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.003, 
        depth=0.012, 
        vertices=16, 
        location=(side * 0.011, bracket_y + 0.002, bracket_z)
    )
    obj_r = bpy.context.active_object
    obj_r.name = f"Rivet_{side}"
    obj_r.rotation_euler = (math.radians(90), 0, 0)
    obj_r.data.materials.append(mat_metal)
    for p in obj_r.data.polygons:
        p.use_smooth = True
    rivets.append(obj_r)


# ==========================================
# 3. METAL HANDLE SHANK / NECK
# ==========================================

neck_len = 0.045
neck_y = bracket_y - 0.008 - neck_len / 2

bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_neck = bpy.context.active_object
obj_neck.name = "Handle_Neck"
obj_neck.scale = (0.016, neck_len, 0.006)
obj_neck.location = (0, neck_y, bracket_z + 0.001)
bpy.ops.object.transform_apply(scale=True)

mod_n_bev = obj_neck.modifiers.new("Bevel", 'BEVEL')
mod_n_bev.width = 0.0015
mod_n_bev.segments = 2
obj_neck.data.materials.append(mat_metal)
for p in obj_neck.data.polygons:
    p.use_smooth = True


# ==========================================
# 4. WOODEN GRIP WITH RECTANGULAR HOLE
# ==========================================

grip_len = 0.160
grip_y = neck_y - neck_len / 2 - grip_len / 2 + 0.010

bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_grip = bpy.context.active_object
obj_grip.name = "Wooden_Grip"
obj_grip.scale = (0.026, grip_len, 0.018)
obj_grip.location = (0, grip_y, bracket_z + 0.001)
bpy.ops.object.transform_apply(scale=True)

# Shape wooden grip ergonomically
bm_g = bmesh.new()
bm_g.from_mesh(obj_grip.data)
for v in bm_g.verts:
    # Front taper towards neck
    if v.co.y > 0.04:
        v.co.x *= 0.80
        v.co.z *= 0.85
    # Mid-grip slight swell
    elif -0.03 < v.co.y <= 0.04:
        v.co.x *= 1.05
        v.co.z *= 0.95
    # Rear taper near hanging hole
    elif v.co.y <= -0.03:
        v.co.x *= 0.85
        v.co.z *= 0.85
bm_g.to_mesh(obj_grip.data)
bm_g.free()

# Rectangular hole cutter
hole_y = grip_y - (grip_len / 2 - 0.020)

bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_cutter = bpy.context.active_object
obj_cutter.scale = (0.008, 0.018, 0.040)
obj_cutter.location = (0, hole_y, bracket_z + 0.001)

# Bevel cutter for rounded slot corners
mod_c_bev = obj_cutter.modifiers.new("Bevel", 'BEVEL')
mod_c_bev.width = 0.0025
mod_c_bev.segments = 3
bpy.ops.object.modifier_apply(modifier="Bevel")

# Boolean subtract hole from grip
mod_bool = obj_grip.modifiers.new("Hole_Cut", 'BOOLEAN')
mod_bool.object = obj_cutter
mod_bool.operation = 'DIFFERENCE'
bpy.ops.object.modifier_apply(modifier="Hole_Cut")
bpy.data.objects.remove(obj_cutter, do_unlink=True)

mod_g_bev = obj_grip.modifiers.new("Bevel", 'BEVEL')
mod_g_bev.width = 0.0025
mod_g_bev.segments = 3

mod_g_sub = obj_grip.modifiers.new("Subsurf", 'SUBSURF')
mod_g_sub.levels = 1
mod_g_sub.render_levels = 2

obj_grip.data.materials.append(mat_wood)
for p in obj_grip.data.polygons:
    p.use_smooth = True


# ==========================================
# 5. METAL HANGING HOLE LINER
# ==========================================

bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_liner = bpy.context.active_object
obj_liner.name = "Hole_Liner"
obj_liner.scale = (0.0082, 0.0182, 0.0185)
obj_liner.location = (0, hole_y, bracket_z + 0.001)
bpy.ops.object.transform_apply(scale=True)

bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_liner_cut = bpy.context.active_object
obj_liner_cut.scale = (0.0068, 0.0152, 0.050)
obj_liner_cut.location = (0, hole_y, bracket_z + 0.001)

mod_l_bool = obj_liner.modifiers.new("LinerCut", 'BOOLEAN')
mod_l_bool.object = obj_liner_cut
mod_l_bool.operation = 'DIFFERENCE'
bpy.ops.object.modifier_apply(modifier="LinerCut")
bpy.data.objects.remove(obj_liner_cut, do_unlink=True)

mod_l_bev = obj_liner.modifiers.new("Bevel", 'BEVEL')
mod_l_bev.width = 0.0006
mod_l_bev.segments = 2
obj_liner.data.materials.append(mat_metal)
for p in obj_liner.data.polygons:
    p.use_smooth = True


# ==========================================
# 6. HIERARCHY ASSEMBLY & POSITIONING
# ==========================================

# Parent all subcomponents to the main pan body
handle_parts = [obj_bracket, obj_neck, obj_grip, obj_liner] + rivets
for part in handle_parts:
    part.parent = obj_body

# Ensure assembly is centered cleanly at the origin
obj_body.location = (0, 0, 0)
obj_body.rotation_euler = (0, 0, 0)

bpy.ops.object.select_all(action='DESELECT')
obj_body.select_set(True)
bpy.context.view_layer.objects.active = obj_body