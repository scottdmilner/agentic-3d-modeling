import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear existing objects and materials
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

# ==========================================
# MATERIAL HELPER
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

mat_interior = create_material("Mat_Interior_BlueGray", (0.07, 0.10, 0.14, 1.0), roughness=0.35, metallic=0.1)
mat_exterior = create_material("Mat_Exterior_Dark", (0.03, 0.03, 0.04, 1.0), roughness=0.45, metallic=0.05)
mat_bottom = create_material("Mat_Steel_Bottom", (0.50, 0.50, 0.53, 1.0), roughness=0.30, metallic=0.85)
mat_wood = create_material("Mat_Light_Wood", (0.65, 0.44, 0.23, 1.0), roughness=0.38, metallic=0.0)
mat_metal = create_material("Mat_Metal_Hardware", (0.58, 0.58, 0.60, 1.0), roughness=0.25, metallic=0.9)


def apply_boolean_difference(target_obj, cutter_obj):
    """Cuts target_obj with cutter_obj and removes cutter_obj."""
    bpy.ops.object.select_all(action='DESELECT')
    target_obj.select_set(True)
    bpy.context.view_layer.objects.active = target_obj
    
    mod = target_obj.modifiers.new(name="BoolDiff", type='BOOLEAN')
    mod.object = cutter_obj
    mod.operation = 'DIFFERENCE'
    mod.solver = 'EXACT'
    
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter_obj, do_unlink=True)


# ==========================================
# 1. PAN BODY GEOMETRY (Lathe Spin)
# ==========================================

profile_points = [
    (0.000, 0.0040),   # Interior center
    (0.095, 0.0040),   # Interior floor edge
    (0.115, 0.0080),   # Interior wall curve start
    (0.140, 0.0450),   # Interior rim top flare
    (0.143, 0.0480),   # Rim inner top lip
    (0.145, 0.0465),   # Rim crest
    (0.144, 0.0440),   # Rim outer lip curve
    (0.138, 0.0400),   # Outer wall upper
    (0.118, 0.0040),   # Outer wall lower curve
    (0.108, 0.0000),   # Base outer edge
    (0.000, 0.0000),   # Exterior center base
]

bm_body = bmesh.new()

prof_verts = [bm_body.verts.new((pt[0], 0, pt[1])) for pt in profile_points]
for i in range(len(prof_verts) - 1):
    bm_body.edges.new((prof_verts[i], prof_verts[i+1]))

bmesh.ops.spin(
    bm_body,
    geom=bm_body.edges[:] + bm_body.verts[:],
    angle=math.radians(360),
    steps=64,
    axis=(0, 0, 1),
    cent=(0, 0, 0)
)

bmesh.ops.remove_doubles(bm_body, verts=bm_body.verts, dist=0.0002)
bm_body.normal_update()

mesh_body = bpy.data.meshes.new("PanBodyMesh")
bm_body.to_mesh(mesh_body)
bm_body.free()

obj_body = bpy.data.objects.new("Pan_Body", mesh_body)
bpy.context.collection.objects.link(obj_body)

# Materials setup on pan body
obj_body.data.materials.append(mat_interior)  # Slot 0
obj_body.data.materials.append(mat_exterior)  # Slot 1
obj_body.data.materials.append(mat_bottom)    # Slot 2

for poly in obj_body.data.polygons:
    normal = poly.normal
    center = poly.center
    
    if center.z < 0.001 and normal.z < -0.5:
        poly.material_index = 2
    elif normal.z > -0.2 and center.z >= 0.003 and math.hypot(center.x, center.y) < 0.142:
        poly.material_index = 0
    else:
        poly.material_index = 1

for poly in obj_body.data.polygons:
    poly.use_smooth = True

mod_sub = obj_body.modifiers.new("Subsurf", 'SUBSURF')
mod_sub.levels = 1
mod_sub.render_levels = 2


# ==========================================
# 2. HANDLE ATTACHMENT BRACKET & RIVETS
# ==========================================

pan_rim_y = -0.138
bracket_y = pan_rim_y - 0.004
bracket_z = 0.036
angle_tilt = math.radians(6)

bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, bracket_y, bracket_z))
obj_bracket = bpy.context.active_object
obj_bracket.name = "Handle_Bracket"
obj_bracket.scale = (0.038, 0.012, 0.022)

bpy.ops.object.select_all(action='DESELECT')
obj_bracket.select_set(True)
bpy.context.view_layer.objects.active = obj_bracket
bpy.ops.object.transform_apply(scale=True)

bm_br = bmesh.new()
bm_br.from_mesh(obj_bracket.data)

for v in bm_br.verts:
    if abs(v.co.x) > 0.01:
        v.co.y += 0.003
    if v.co.z < 0:
        v.co.x *= 0.85

bm_br.to_mesh(obj_bracket.data)
bm_br.free()

mod_bev = obj_bracket.modifiers.new("Bevel", 'BEVEL')
mod_bev.width = 0.002
mod_bev.segments = 3
obj_bracket.data.materials.append(mat_metal)

# Rivets securing bracket to pan body
rivet_objs = []
for side in [-1, 1]:
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.0035, 
        depth=0.012, 
        vertices=16, 
        location=(side * 0.012, bracket_y + 0.005, bracket_z + 0.001)
    )
    obj_rivet = bpy.context.active_object
    obj_rivet.name = f"Rivet_{side}"
    obj_rivet.rotation_euler = (math.radians(90), 0, 0)
    obj_rivet.data.materials.append(mat_metal)
    
    mod_r_bev = obj_rivet.modifiers.new("Bevel", 'BEVEL')
    mod_r_bev.width = 0.0008
    mod_r_bev.segments = 2
    for p in obj_rivet.data.polygons:
        p.use_smooth = True
    rivet_objs.append(obj_rivet)


# ==========================================
# 3. METAL HANDLE NECK
# ==========================================

neck_len = 0.045
handle_start_y = bracket_y - 0.004

bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_neck = bpy.context.active_object
obj_neck.name = "Handle_Neck"
obj_neck.scale = (0.016, neck_len, 0.007)

bpy.ops.object.select_all(action='DESELECT')
obj_neck.select_set(True)
bpy.context.view_layer.objects.active = obj_neck
bpy.ops.object.transform_apply(scale=True)

obj_neck.location = (0, handle_start_y - neck_len/2, bracket_z + 0.002)
obj_neck.rotation_euler = (-angle_tilt, 0, 0)
obj_neck.data.materials.append(mat_metal)

mod_n_bev = obj_neck.modifiers.new("Bevel", 'BEVEL')
mod_n_bev.width = 0.002
mod_n_bev.segments = 3
for p in obj_neck.data.polygons:
    p.use_smooth = True


# ==========================================
# 4. WOODEN GRIP WITH RECTANGULAR HANGING HOLE
# ==========================================

grip_len = 0.160
grip_center_y = handle_start_y - neck_len - grip_len/2 + 0.006
grip_center_z = bracket_z + 0.002 + math.sin(angle_tilt) * (neck_len + grip_len/2)

bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_grip = bpy.context.active_object
obj_grip.name = "Wooden_Grip"
obj_grip.scale = (0.026, grip_len, 0.018)

bpy.ops.object.select_all(action='DESELECT')
obj_grip.select_set(True)
bpy.context.view_layer.objects.active = obj_grip
bpy.ops.object.transform_apply(scale=True)

obj_grip.location = (0, grip_center_y, grip_center_z)
obj_grip.rotation_euler = (-angle_tilt, 0, 0)

bm_g = bmesh.new()
bm_g.from_mesh(obj_grip.data)

for v in bm_g.verts:
    if v.co.y > 0.04:
        v.co.x *= 0.82
        v.co.z *= 0.85
    elif -0.04 < v.co.y <= 0.04:
        v.co.x *= 1.06
        v.co.z *= 0.92
    elif v.co.y <= -0.04:
        v.co.x *= 0.88
        v.co.z *= 0.85

bm_g.to_mesh(obj_grip.data)
bm_g.free()

# Position for hanging hole near end of wooden grip
hole_offset_along_grip = -grip_len * 0.38
hole_y = grip_center_y + hole_offset_along_grip * math.cos(angle_tilt)
hole_z = grip_center_z - hole_offset_along_grip * math.sin(angle_tilt)

# Create cutter object for rectangular hole
bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_cutter = bpy.context.active_object
obj_cutter.name = "Hole_Cutter"
obj_cutter.scale = (0.009, 0.022, 0.06)
obj_cutter.location = (0, hole_y, hole_z)
obj_cutter.rotation_euler = (-angle_tilt, 0, 0)

bpy.ops.object.select_all(action='DESELECT')
obj_cutter.select_set(True)
bpy.context.view_layer.objects.active = obj_cutter
bpy.ops.object.transform_apply(scale=True)

mod_c_bev = obj_cutter.modifiers.new("Bevel", 'BEVEL')
mod_c_bev.width = 0.003
mod_c_bev.segments = 4
bpy.ops.object.modifier_apply(modifier="Bevel")

# Perform boolean subtraction for hole
apply_boolean_difference(obj_grip, obj_cutter)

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
# 5. METAL LINER FOR RECTANGULAR HANGING HOLE
# ==========================================

bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_liner = bpy.context.active_object
obj_liner.name = "Hole_Liner"
obj_liner.scale = (0.0105, 0.0235, 0.019)
obj_liner.location = (0, hole_y, hole_z)
obj_liner.rotation_euler = (-angle_tilt, 0, 0)

bpy.ops.object.select_all(action='DESELECT')
obj_liner.select_set(True)
bpy.context.view_layer.objects.active = obj_liner
bpy.ops.object.transform_apply(scale=True)

bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_liner_cut = bpy.context.active_object
obj_liner_cut.scale = (0.0085, 0.0215, 0.06)
obj_liner_cut.location = (0, hole_y, hole_z)
obj_liner_cut.rotation_euler = (-angle_tilt, 0, 0)

bpy.ops.object.select_all(action='DESELECT')
obj_liner_cut.select_set(True)
bpy.context.view_layer.objects.active = obj_liner_cut
bpy.ops.object.transform_apply(scale=True)

mod_lc_bev = obj_liner_cut.modifiers.new("Bevel", 'BEVEL')
mod_lc_bev.width = 0.0025
mod_lc_bev.segments = 4
bpy.ops.object.modifier_apply(modifier="Bevel")

apply_boolean_difference(obj_liner, obj_liner_cut)

mod_l_bev = obj_liner.modifiers.new("Bevel", 'BEVEL')
mod_l_bev.width = 0.0008
mod_l_bev.segments = 2

for p in obj_liner.data.polygons:
    p.use_smooth = True

obj_liner.data.materials.append(mat_metal)


# ==========================================
# 6. PARENTING & THREE-QUARTER VIEW ORIENTATION
# ==========================================

handle_children = [obj_bracket, obj_neck, obj_grip, obj_liner] + rivet_objs
for child in handle_children:
    child.parent = obj_body

# Rotate for clear three-quarter perspective display
obj_body.rotation_euler = (math.radians(28), math.radians(-14), math.radians(130))
obj_body.location = (0.0, 0.0, 0.02)

bpy.ops.object.select_all(action='DESELECT')
obj_body.select_set(True)
bpy.context.view_layer.objects.active = obj_body
