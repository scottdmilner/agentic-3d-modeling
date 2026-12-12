import math
import bmesh
import bpy
from mathutils import Vector, Matrix

# ==========================================
# 0. CLEANUP SCENE
# ==========================================
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

# ==========================================
# 1. MATERIALS DEFINITION
# ==========================================
def create_material(name, color, roughness=0.4, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
        bsdf.inputs['Metallic'].default_value = metallic
    return mat

mat_interior = create_material("Mat_Interior_BlueGray", (0.05, 0.09, 0.14, 1.0), roughness=0.35, metallic=0.1)
mat_exterior = create_material("Mat_Exterior_Dark", (0.02, 0.02, 0.025, 1.0), roughness=0.45, metallic=0.05)
mat_bottom   = create_material("Mat_Steel_Bottom", (0.60, 0.60, 0.62, 1.0), roughness=0.25, metallic=0.85)
mat_wood     = create_material("Mat_Light_Wood", (0.72, 0.52, 0.30, 1.0), roughness=0.38, metallic=0.0)
mat_metal    = create_material("Mat_Metal_Hardware", (0.70, 0.70, 0.72, 1.0), roughness=0.25, metallic=0.9)

# ==========================================
# 2. PAN BODY GEOMETRY
# ==========================================
profile_points = [
    (0.000, 0.0040),   # Interior floor center
    (0.100, 0.0040),   # Interior floor edge
    (0.120, 0.0085),   # Curved wall transition
    (0.140, 0.0460),   # Interior rim top
    (0.143, 0.0485),   # Crest of rounded rim
    (0.142, 0.0460),   # Rim outer top
    (0.138, 0.0430),   # Outer exterior wall
    (0.118, 0.0065),   # Bottom exterior curve
    (0.112, 0.0030),   # Steel base outer edge
    (0.110, 0.0000),   # Base steel bottom corner
    (0.000, 0.0000),   # Base center bottom
]

bm_body = bmesh.new()

# Build profile vertices and edges
prof_verts = [bm_body.verts.new((pt[0], 0, pt[1])) for pt in profile_points]
for i in range(len(prof_verts) - 1):
    bm_body.edges.new((prof_verts[i], prof_verts[i+1]))

# Spin profile around Z-axis
bmesh.ops.spin(
    bm_body,
    geom=bm_body.edges[:] + bm_body.verts[:],
    angle=math.radians(360),
    steps=64,
    axis=(0, 0, 1),
    cent=(0, 0, 0)
)

# Merge central vertices on Z axis and recalculate face normals correctly
bmesh.ops.remove_doubles(bm_body, verts=bm_body.verts, dist=0.0005)
bmesh.ops.recalc_face_normals(bm_body, faces=list(bm_body.faces))

mesh_body = bpy.data.meshes.new("PanBodyMesh")
bm_body.to_mesh(mesh_body)
bm_body.free()

obj_body = bpy.data.objects.new("Pan_Body", mesh_body)
bpy.context.collection.objects.link(obj_body)

# Material assignments per polygon region
obj_body.data.materials.append(mat_interior)  # Slot 0
obj_body.data.materials.append(mat_exterior)  # Slot 1
obj_body.data.materials.append(mat_bottom)    # Slot 2

for poly in obj_body.data.polygons:
    poly.use_smooth = True
    normal = poly.normal
    center = poly.center
    
    # Bottom induction plate
    if center.z <= 0.0015 and math.hypot(center.x, center.y) <= 0.111 and normal.z < -0.5:
        poly.material_index = 2
    # Dark blue-gray interior cooking surface
    elif normal.z > -0.05 and center.z >= 0.0035 and math.hypot(center.x, center.y) < 0.141:
        poly.material_index = 0
    # Dark outer body
    else:
        poly.material_index = 1

# Smooth curve modifier
mod_sub = obj_body.modifiers.new("Subsurf", 'SUBSURF')
mod_sub.levels = 1
mod_sub.render_levels = 2

# ==========================================
# 3. HANDLE MOUNTING BRACKET & RIVETS
# ==========================================
bracket_y = 0.138
bracket_z = 0.035
angle_tilt = math.radians(6.0)

# Metal mounting bracket
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, bracket_y - 0.003, bracket_z))
obj_bracket = bpy.context.active_object
obj_bracket.name = "Handle_Bracket"
obj_bracket.scale = (0.034, 0.012, 0.022)

# Reshape bracket to curve against outer wall
bm_br = bmesh.new()
bm_br.from_mesh(obj_bracket.data)
for v in bm_br.verts:
    if abs(v.co.x) > 0.3:
        v.co.y -= 0.25
    if v.co.z < 0:
        v.co.x *= 0.85
bm_br.to_mesh(obj_bracket.data)
bm_br.free()

mod_bev = obj_bracket.modifiers.new("Bevel", 'BEVEL')
mod_bev.width = 0.002
mod_bev.segments = 3
obj_bracket.data.materials.append(mat_metal)
for p in obj_bracket.data.polygons:
    p.use_smooth = True

# Rivets fastening bracket to pan body
rivet_objs = []
for side in [-1, 1]:
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.0032, 
        depth=0.012, 
        vertices=16, 
        location=(side * 0.011, bracket_y - 0.003, bracket_z + 0.001)
    )
    obj_rivet = bpy.context.active_object
    obj_rivet.name = f"Rivet_{side}"
    obj_rivet.rotation_euler = (math.radians(90), 0, 0)
    obj_rivet.data.materials.append(mat_metal)
    
    mod_r_bev = obj_rivet.modifiers.new("Bevel", 'BEVEL')
    mod_r_bev.width = 0.0006
    mod_r_bev.segments = 2
    for p in obj_rivet.data.polygons:
        p.use_smooth = True
    rivet_objs.append(obj_rivet)

# ==========================================
# 4. METAL HANDLE NECK TRANSITION
# ==========================================
neck_len = 0.045
neck_start_y = bracket_y + 0.004

bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_neck = bpy.context.active_object
obj_neck.name = "Handle_Neck"
obj_neck.scale = (0.016, neck_len, 0.008)
obj_neck.location = (0, neck_start_y + neck_len / 2, bracket_z + 0.001)
obj_neck.rotation_euler = (angle_tilt, 0, 0)

mod_n_bev = obj_neck.modifiers.new("Bevel", 'BEVEL')
mod_n_bev.width = 0.0015
mod_n_bev.segments = 3
obj_neck.data.materials.append(mat_metal)
for p in obj_neck.data.polygons:
    p.use_smooth = True

# ==========================================
# 5. LIGHT-COLORED WOODEN GRIP
# ==========================================
grip_len = 0.165
grip_start_y = neck_start_y + neck_len - 0.005
grip_center_y = grip_start_y + grip_len / 2
grip_center_z = bracket_z + 0.001 + math.sin(angle_tilt) * (neck_len + grip_len / 2)

bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_grip = bpy.context.active_object
obj_grip.name = "Wooden_Grip"
obj_grip.scale = (0.026, grip_len, 0.018)
obj_grip.location = (0, grip_center_y, grip_center_z)
obj_grip.rotation_euler = (angle_tilt, 0, 0)

# Ergonomic shaping of wooden grip profile
bm_g = bmesh.new()
bm_g.from_mesh(obj_grip.data)
for v in bm_g.verts:
    # Front taper towards metal neck
    if v.co.y < -0.35:
        v.co.x *= 0.78
        v.co.z *= 0.82
    # Comfortable mid-grip swell
    elif -0.35 <= v.co.y < 0.25:
        v.co.x *= 1.05
        v.co.z *= 0.92
    # Rear end taper
    elif v.co.y >= 0.25:
        v.co.x *= 0.88
        v.co.z *= 0.86
bm_g.to_mesh(obj_grip.data)
bm_g.free()

# Rectangular cutter for hanging hole near tip of handle
hole_offset_from_end = 0.022
hole_y = grip_start_y + (grip_len - hole_offset_from_end) * math.cos(angle_tilt)
hole_z = bracket_z + 0.001 + (neck_len + grip_len - hole_offset_from_end) * math.sin(angle_tilt)

bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_cutter = bpy.context.active_object
obj_cutter.name = "Hole_Cutter"
obj_cutter.scale = (0.008, 0.018, 0.035)
obj_cutter.location = (0, hole_y, hole_z)
obj_cutter.rotation_euler = (angle_tilt, 0, 0)

mod_c_bev = obj_cutter.modifiers.new("Bevel", 'BEVEL')
mod_c_bev.width = 0.002
mod_c_bev.segments = 3

# Apply boolean cutout to wooden grip
mod_bool = obj_grip.modifiers.new("BoolHole", 'BOOLEAN')
mod_bool.object = obj_cutter
mod_bool.operation = 'DIFFERENCE'

obj_cutter.hide_viewport = True
obj_cutter.hide_render = True

mod_g_bev = obj_grip.modifiers.new("Bevel", 'BEVEL')
mod_g_bev.width = 0.0025
mod_g_bev.segments = 3

mod_g_sub = obj_grip.modifiers.new("Subsurf", 'SUBSURF')
mod_g_sub.levels = 1
mod_g_sub.render_levels = 2

for p in obj_grip.data.polygons:
    p.use_smooth = True

obj_grip.data.materials.append(mat_wood)

# ==========================================
# 6. METALLIC EYELET LINER FOR HOLE
# ==========================================
bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_liner = bpy.context.active_object
obj_liner.name = "Hole_Liner"
obj_liner.scale = (0.0085, 0.0185, 0.0165)
obj_liner.location = (0, hole_y, hole_z)
obj_liner.rotation_euler = (angle_tilt, 0, 0)

bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_liner_cutter = bpy.context.active_object
obj_liner_cutter.scale = (0.0068, 0.0168, 0.040)
obj_liner_cutter.location = (0, hole_y, hole_z)
obj_liner_cutter.rotation_euler = (angle_tilt, 0, 0)

mod_l_bool = obj_liner.modifiers.new("BoolLiner", 'BOOLEAN')
mod_l_bool.object = obj_liner_cutter
mod_l_bool.operation = 'DIFFERENCE'

obj_liner_cutter.hide_viewport = True
obj_liner_cutter.hide_render = True

mod_l_bev = obj_liner.modifiers.new("Bevel", 'BEVEL')
mod_l_bev.width = 0.0006
mod_l_bev.segments = 2
for p in obj_liner.data.polygons:
    p.use_smooth = True

obj_liner.data.materials.append(mat_metal)

# ==========================================
# 7. SCENE ASSEMBLY & HIERARCHY
# ==========================================
all_children = [obj_bracket, obj_neck, obj_grip, obj_liner, obj_cutter, obj_liner_cutter] + rivet_objs
for child in all_children:
    child.parent = obj_body
    child.matrix_parent_inverse = obj_body.matrix_world.inverted()

# Set active selection on main body
bpy.ops.object.select_all(action='DESELECT')
obj_body.select_set(True)
bpy.context.view_layer.objects.active = obj_body
