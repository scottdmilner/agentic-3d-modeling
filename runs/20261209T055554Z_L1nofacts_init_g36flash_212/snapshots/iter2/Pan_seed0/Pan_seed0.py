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
mat_wood     = create_material("Mat_Light_Wood", (0.75, 0.54, 0.32, 1.0), roughness=0.38, metallic=0.0)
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

# Merge central vertices on Z axis and recalculate face normals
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

# Subdivision surface modifier for smooth rim and curvature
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
# 5. ERGONOMIC WOODEN GRIP WITH HANGING HOLE
# ==========================================
grip_len = 0.165
grip_start_y = neck_start_y + neck_len - 0.004

def create_rounded_rect_profile(w, h, corner_r):
    """Generates 12 2D profile points for a smooth rounded rectangle centered at (0,0)."""
    half_w = w / 2.0
    half_h = h / 2.0
    r = min(corner_r, half_w * 0.7, half_h * 0.7)
    ix = half_w - r
    iz = half_h - r
    
    pts = [
        # Top-Right corner
        (ix + r, iz),
        (ix + r * 0.7071, iz + r * 0.7071),
        (ix, iz + r),
        # Top-Left corner
        (-ix, iz + r),
        (-ix - r * 0.7071, iz + r * 0.7071),
        (-ix - r, iz),
        # Bottom-Left corner
        (-ix - r, -iz),
        (-ix - r * 0.7071, -iz - r * 0.7071),
        (-ix, -iz - r),
        # Bottom-Right corner
        (ix, -iz - r),
        (ix + r * 0.7071, -iz - r * 0.7071),
        (ix + r, -iz)
    ]
    return pts

# Parametric ergonomic stations along the wooden grip (rel_y, width, height, corner_radius)
stations = [
    (0.000, 0.019, 0.013, 0.004), # Front taper near neck
    (0.015, 0.022, 0.015, 0.005),
    (0.040, 0.025, 0.017, 0.005),
    (0.085, 0.027, 0.018, 0.006), # Mid-grip ergonomic palm swell
    (0.125, 0.025, 0.016, 0.005),
    (0.150, 0.023, 0.015, 0.005), # Near end tip
    (0.165, 0.020, 0.013, 0.004)  # Tip end
]

bm_grip = bmesh.new()
ring_verts_list = []

for y_rel, w, h, r_c in stations:
    profile_2d = create_rounded_rect_profile(w, h, r_c)
    ring = [bm_grip.verts.new((pt[0], y_rel, pt[1])) for pt in profile_2d]
    ring_verts_list.append(ring)

# Bridge adjacent profile rings along the length of the handle
for i in range(len(ring_verts_list) - 1):
    r1 = ring_verts_list[i]
    r2 = ring_verts_list[i + 1]
    n_pts = len(r1)
    for j in range(n_pts):
        j_next = (j + 1) % n_pts
        bm_grip.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

# Cap front and back end faces of the grip mesh
bm_grip.faces.new(ring_verts_list[0][::-1])
bm_grip.faces.new(ring_verts_list[-1])

bmesh.ops.recalc_face_normals(bm_grip, faces=list(bm_grip.faces))

mesh_grip = bpy.data.meshes.new("WoodenGripMesh")
bm_grip.to_mesh(mesh_grip)
bm_grip.free()

obj_grip = bpy.data.objects.new("Wooden_Grip", mesh_grip)
bpy.context.collection.objects.link(obj_grip)

# Set position and upward tilt for the handle grip
obj_grip.location = (0, grip_start_y, bracket_z + 0.001 + math.sin(angle_tilt) * neck_len)
obj_grip.rotation_euler = (angle_tilt, 0, 0)
obj_grip.data.materials.append(mat_wood)

for p in obj_grip.data.polygons:
    p.use_smooth = True

# --- Cut Small Rectangular Hanging Hole near Handle Tip ---
hole_rel_y = grip_len - 0.024  # 2.4 cm from the handle tip
hole_w = 0.0075                # 7.5 mm width
hole_l = 0.0160                # 16 mm length

# Cutter primitive box
bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_cutter = bpy.context.active_object
obj_cutter.name = "Hole_Cutter"
obj_cutter.scale = (hole_w, hole_l, 0.060)

world_rot = Matrix.Rotation(angle_tilt, 4, 'X')
local_loc = Vector((0, hole_rel_y, 0))
world_loc = obj_grip.location + world_rot @ local_loc

obj_cutter.location = world_loc
obj_cutter.rotation_euler = (angle_tilt, 0, 0)

# Apply boolean difference operation permanently to mesh geometry
bpy.ops.object.select_all(action='DESELECT')
obj_grip.select_set(True)
bpy.context.view_layer.objects.active = obj_grip

mod_bool = obj_grip.modifiers.new("BoolHole", 'BOOLEAN')
mod_bool.object = obj_cutter
mod_bool.operation = 'DIFFERENCE'
mod_bool.solver = 'EXACT'

bpy.ops.object.modifier_apply(modifier=mod_bool.name)
bpy.data.objects.remove(obj_cutter, do_unlink=True)

# Add metallic sleeve/eyelet inside the hanging hole
liner_wall = 0.0012
bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_liner_outer = bpy.context.active_object
obj_liner_outer.scale = (hole_w, hole_l, 0.0145)
obj_liner_outer.location = world_loc
obj_liner_outer.rotation_euler = (angle_tilt, 0, 0)

bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_liner_inner = bpy.context.active_object
obj_liner_inner.scale = (hole_w - 2 * liner_wall, hole_l - 2 * liner_wall, 0.070)
obj_liner_inner.location = world_loc
obj_liner_inner.rotation_euler = (angle_tilt, 0, 0)

bpy.ops.object.select_all(action='DESELECT')
obj_liner_outer.select_set(True)
bpy.context.view_layer.objects.active = obj_liner_outer

mod_l_bool = obj_liner_outer.modifiers.new("BoolLiner", 'BOOLEAN')
mod_l_bool.object = obj_liner_inner
mod_l_bool.operation = 'DIFFERENCE'
mod_l_bool.solver = 'EXACT'

bpy.ops.object.modifier_apply(modifier=mod_l_bool.name)
bpy.data.objects.remove(obj_liner_inner, do_unlink=True)

obj_liner = obj_liner_outer
obj_liner.name = "Hole_Liner"
obj_liner.data.materials.append(mat_metal)
for p in obj_liner.data.polygons:
    p.use_smooth = True

# ==========================================
# 6. SCENE ASSEMBLY & HIERARCHY
# ==========================================
all_children = [obj_bracket, obj_neck, obj_grip, obj_liner] + rivet_objs
for child in all_children:
    child.parent = obj_body
    child.matrix_parent_inverse = obj_body.matrix_world.inverted()

# Active selection set to main pan body at origin
bpy.ops.object.select_all(action='DESELECT')
obj_body.select_set(True)
bpy.context.view_layer.objects.active = obj_body