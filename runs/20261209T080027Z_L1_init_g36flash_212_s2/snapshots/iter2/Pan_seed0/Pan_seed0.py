import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear existing mesh objects and materials from the scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def apply_modifier(obj, modifier_name):
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=modifier_name)

def do_boolean_difference(target, cutter):
    bpy.context.view_layer.objects.active = target
    mod = target.modifiers.new(name="Bool", type='BOOLEAN')
    mod.object = cutter
    mod.operation = 'DIFFERENCE'
    mod.solver = 'EXACT'
    apply_modifier(target, mod.name)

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


# ==========================================
# MATERIALS SETUP
# ==========================================

# Dark blue-gray non-stick interior
mat_interior = create_material("Mat_Interior_BlueGray", (0.08, 0.11, 0.15, 1.0), roughness=0.35, metallic=0.15)
# Dark exterior body
mat_exterior = create_material("Mat_Exterior_Dark", (0.04, 0.04, 0.05, 1.0), roughness=0.45, metallic=0.1)
# Steel bottom plate
mat_bottom = create_material("Mat_Steel_Bottom", (0.55, 0.55, 0.58, 1.0), roughness=0.3, metallic=0.85)
# Light wood grip
mat_wood = create_material("Mat_Light_Wood", (0.68, 0.48, 0.26, 1.0), roughness=0.35, metallic=0.0)
# Satin metal hardware (bracket/rivets/neck)
mat_metal = create_material("Mat_Metal_Hardware", (0.6, 0.6, 0.63, 1.0), roughness=0.25, metallic=0.9)


# ==========================================
# 1. PAN BODY GEOMETRY (Lathe / Spin)
# ==========================================

# 2D cross-section profile of the pan (Radius X, Height Z)
profile_points = [
    (0.000, 0.0035),   # Interior center
    (0.090, 0.0035),   # Interior flat floor
    (0.105, 0.0060),   # Interior floor-to-wall curve start
    (0.134, 0.0450),   # Interior flared wall top
    (0.138, 0.0485),   # Rim inner top curve
    (0.1395, 0.0480),  # Rim crest
    (0.1390, 0.0465),  # Rim outer edge
    (0.1350, 0.0430),  # Outer wall top
    (0.1100, 0.0020),  # Outer wall bottom curve
    (0.1060, 0.0000),  # Outer bottom plate rim
    (0.0000, 0.0000),  # Exterior center base
]

bm_body = bmesh.new()

# Create profile vertices and edges
prof_verts = [bm_body.verts.new((pt[0], 0, pt[1])) for pt in profile_points]
for i in range(len(prof_verts) - 1):
    bm_body.edges.new((prof_verts[i], prof_verts[i+1]))

# Spin profile around Z-axis
spin_res = 64
spin_result = bmesh.ops.spin(
    bm_body,
    geom=bm_body.edges[:] + bm_body.verts[:],
    angle=math.radians(360),
    steps=spin_res,
    axis=(0, 0, 1),
    cent=(0, 0, 0)
)

# Clean up center vertices merge
bmesh.ops.remove_doubles(bm_body, verts=bm_body.verts, dist=0.0001)

# Create mesh object for Pan Body
mesh_body = bpy.data.meshes.new("PanBodyMesh")
bm_body.to_mesh(mesh_body)
bm_body.free()

obj_body = bpy.data.objects.new("Pan_Body", mesh_body)
bpy.context.collection.objects.link(obj_body)

# Assign materials to pan body faces based on geometry position
obj_body.data.materials.append(mat_interior)  # Slot 0
obj_body.data.materials.append(mat_exterior)  # Slot 1
obj_body.data.materials.append(mat_bottom)    # Slot 2

for poly in obj_body.data.polygons:
    normal = poly.normal
    center = poly.center
    
    # Bottom exterior base
    if center.z < 0.001 and center.length < 0.105 and normal.z < -0.5:
        poly.material_index = 2
    # Interior cooking surface
    elif normal.z > 0.05 and center.z >= 0.002 and math.hypot(center.x, center.y) < 0.136:
        poly.material_index = 0
    # Outer side walls & rim
    else:
        poly.material_index = 1

# Smooth shading for body
for poly in obj_body.data.polygons:
    poly.use_smooth = True

# Add subtle subdivision for smoothness
mod_sub = obj_body.modifiers.new("Subsurf", 'SUBSURF')
mod_sub.levels = 1
mod_sub.render_levels = 2


# ==========================================
# 2. HANDLE ATTACHMENT BRACKET & RIVETS
# ==========================================

pan_radius_at_bracket = 0.130
bracket_y = -pan_radius_at_bracket
bracket_z = 0.036
angle_tilt = math.radians(7) # Upward tilt angle of handle

# Bracket mounting plate
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, bracket_y + 0.006, bracket_z))
obj_bracket = bpy.context.active_object
obj_bracket.name = "Handle_Bracket"
obj_bracket.scale = (0.036, 0.012, 0.022)

bpy.context.view_layer.objects.active = obj_bracket
bpy.ops.object.transform_apply(scale=True)

bm_br = bmesh.new()
bm_br.from_mesh(obj_bracket.data)

# Taper top/bottom of bracket
for v in bm_br.verts:
    if abs(v.co.x) > 0.01:
        v.co.y += 0.003
    if v.co.z < 0:
        v.co.x *= 0.85

bm_br.to_mesh(obj_bracket.data)
bm_br.free()

# Bevel bracket edges
mod_bev = obj_bracket.modifiers.new("Bevel", 'BEVEL')
mod_bev.width = 0.0025
mod_bev.segments = 3
apply_modifier(obj_bracket, "Bevel")
obj_bracket.data.materials.append(mat_metal)

for p in obj_bracket.data.polygons:
    p.use_smooth = True

# Rivets securing bracket deep into pan wall
obj_rivets = []
for side in [-1, 1]:
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.0035, 
        depth=0.018, 
        vertices=16, 
        location=(side * 0.011, bracket_y - 0.001, bracket_z + 0.001)
    )
    obj_rivet = bpy.context.active_object
    obj_rivet.name = f"Rivet_{side}"
    obj_rivet.rotation_euler = (math.radians(90), 0, 0)
    
    bpy.context.view_layer.objects.active = obj_rivet
    bpy.ops.object.transform_apply(rotation=True, scale=True)
    
    mod_r_bev = obj_rivet.modifiers.new("Bevel", 'BEVEL')
    mod_r_bev.width = 0.0008
    mod_r_bev.segments = 2
    apply_modifier(obj_rivet, "Bevel")
    
    for p in obj_rivet.data.polygons:
        p.use_smooth = True
    obj_rivet.data.materials.append(mat_metal)
    obj_rivets.append(obj_rivet)


# ==========================================
# 3. METAL HANDLE EXTENSION / NECK
# ==========================================

handle_start_y = bracket_y - 0.005
neck_len = 0.045

bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_neck = bpy.context.active_object
obj_neck.name = "Handle_Neck"
obj_neck.scale = (0.016, neck_len, 0.007)

bpy.context.view_layer.objects.active = obj_neck
bpy.ops.object.transform_apply(scale=True)

# Place neck extending outward and tilted upward
obj_neck.location = (0, handle_start_y - neck_len/2, bracket_z + 0.002)
obj_neck.rotation_euler = (-angle_tilt, 0, 0)
obj_neck.data.materials.append(mat_metal)

mod_n_bev = obj_neck.modifiers.new("Bevel", 'BEVEL')
mod_n_bev.width = 0.002
mod_n_bev.segments = 3
apply_modifier(obj_neck, "Bevel")

for p in obj_neck.data.polygons:
    p.use_smooth = True


# ==========================================
# 4. WOODEN GRIP WITH RECTANGULAR HANGING HOLE
# ==========================================

grip_len = 0.155
grip_center_y = handle_start_y - neck_len - grip_len/2 + 0.008
grip_center_z = bracket_z + 0.002 + math.sin(angle_tilt) * (neck_len + grip_len/2)

# Base mesh for wooden grip
bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_grip = bpy.context.active_object
obj_grip.name = "Wooden_Grip"
obj_grip.scale = (0.026, grip_len, 0.018)

bpy.context.view_layer.objects.active = obj_grip
bpy.ops.object.transform_apply(scale=True)

# Position & tilt wooden grip
obj_grip.location = (0, grip_center_y, grip_center_z)
obj_grip.rotation_euler = (-angle_tilt, 0, 0)

# Sculpt ergonomic shape on grip using BMesh
bm_g = bmesh.new()
bm_g.from_mesh(obj_grip.data)

for v in bm_g.verts:
    # Taper front near neck
    if v.co.y > 0.04:
        v.co.x *= 0.82
        v.co.z *= 0.85
    # Slightly widen towards middle
    elif -0.04 < v.co.y <= 0.04:
        v.co.x *= 1.08
        v.co.z *= 0.92
    # Taper end near hanging hole
    elif v.co.y <= -0.04:
        v.co.x *= 0.88
        v.co.z *= 0.85

bm_g.to_mesh(obj_grip.data)
bm_g.free()

# Position for hanging hole (near the end of the grip)
hole_dist_from_center = grip_len/2 - 0.022
hole_y = grip_center_y - hole_dist_from_center * math.cos(angle_tilt)
hole_z = grip_center_z + hole_dist_from_center * math.sin(angle_tilt)

# Create rectangular hanging hole cutter
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, hole_y, hole_z))
obj_cutter = bpy.context.active_object
obj_cutter.name = "Hole_Cutter"
obj_cutter.scale = (0.008, 0.018, 0.04) # Slot geometry
obj_cutter.rotation_euler = (-angle_tilt, 0, 0)

bpy.context.view_layer.objects.active = obj_cutter
bpy.ops.object.transform_apply(scale=True)

# Bevel cutter edges to round the rectangular slot inner corners
mod_c_bev = obj_cutter.modifiers.new("Bevel", 'BEVEL')
mod_c_bev.width = 0.003
mod_c_bev.segments = 4
apply_modifier(obj_cutter, "Bevel")

# Perform Boolean Difference to create rectangular hole in grip
do_boolean_difference(obj_grip, obj_cutter)

# Delete cutter object
bpy.data.objects.remove(obj_cutter, do_unlink=True)

# Add smooth finishing bevel & subsurf to grip
bpy.context.view_layer.objects.active = obj_grip
mod_g_bev = obj_grip.modifiers.new("Bevel", 'BEVEL')
mod_g_bev.width = 0.002
mod_g_bev.segments = 3

mod_g_sub = obj_grip.modifiers.new("Subsurf", 'SUBSURF')
mod_g_sub.levels = 1
mod_g_sub.render_levels = 2

for p in obj_grip.data.polygons:
    p.use_smooth = True

obj_grip.data.materials.append(mat_wood)


# ==========================================
# 5. METAL HANGING RING LINER
# ==========================================

# Metallic lining collar inside the rectangular hanging hole
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, hole_y, hole_z))
obj_liner = bpy.context.active_object
obj_liner.name = "Hole_Liner"
obj_liner.scale = (0.0088, 0.0188, 0.018)
obj_liner.rotation_euler = (-angle_tilt, 0, 0)

bpy.context.view_layer.objects.active = obj_liner
bpy.ops.object.transform_apply(scale=True)

# Inner core cut for liner
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, hole_y, hole_z))
obj_liner_cut = bpy.context.active_object
obj_liner_cut.scale = (0.0072, 0.0152, 0.05)
obj_liner_cut.rotation_euler = (-angle_tilt, 0, 0)

bpy.context.view_layer.objects.active = obj_liner_cut
bpy.ops.object.transform_apply(scale=True)

do_boolean_difference(obj_liner, obj_liner_cut)
bpy.data.objects.remove(obj_liner_cut, do_unlink=True)

bpy.context.view_layer.objects.active = obj_liner
mod_l_bev = obj_liner.modifiers.new("Bevel", 'BEVEL')
mod_l_bev.width = 0.0006
mod_l_bev.segments = 2
apply_modifier(obj_liner, "Bevel")

for p in obj_liner.data.polygons:
    p.use_smooth = True

obj_liner.data.materials.append(mat_metal)


# ==========================================
# 6. PARENTING & FINAL ASSEMBLY VIEW
# ==========================================

# Parent all handle parts to main Pan Body
handle_components = [obj_bracket, obj_neck, obj_grip, obj_liner] + obj_rivets
for child in handle_components:
    child.parent = obj_body

# Rotate entire pan object to present a clear three-quarter perspective view
obj_body.rotation_euler = (math.radians(22), math.radians(-12), math.radians(135))
obj_body.location = (0.02, 0.04, 0.01)

# Clean selection state
bpy.ops.object.select_all(action='DESELECT')
obj_body.select_set(True)
bpy.context.view_layer.objects.active = obj_body
