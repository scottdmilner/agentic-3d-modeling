import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear existing mesh objects and materials from the scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

def set_active(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

# ==========================================
# MATERIALS SETUP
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

# Dark blue-gray non-stick interior
mat_interior = create_material("Mat_Interior_BlueGray", (0.08, 0.11, 0.15, 1.0), roughness=0.35, metallic=0.15)
# Dark exterior body
mat_exterior = create_material("Mat_Exterior_Dark", (0.04, 0.04, 0.05, 1.0), roughness=0.45, metallic=0.1)
# Steel bottom plate
mat_bottom = create_material("Mat_Steel_Bottom", (0.55, 0.55, 0.58, 1.0), roughness=0.3, metallic=0.85)
# Light wood grip
mat_wood = create_material("Mat_Light_Wood", (0.68, 0.48, 0.26, 1.0), roughness=0.35, metallic=0.0)
# Satin metal hardware (bracket/rivets/neck/liner)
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

# Pan outer wall radius near bracket height (Z = 0.035) is ~0.130m in -Y direction
bracket_z = 0.035
bracket_base_y = -0.130
angle_tilt = math.radians(6) # Upward tilt angle of handle

# Bracket mounting plate
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, bracket_base_y - 0.006, bracket_z))
obj_bracket = bpy.context.active_object
obj_bracket.name = "Handle_Bracket"
obj_bracket.scale = (0.036, 0.014, 0.022)

set_active(obj_bracket)
bpy.ops.object.transform_apply(scale=True)

bm_br = bmesh.new()
bm_br.from_mesh(obj_bracket.data)

# Sculpt/contour bracket geometry
for v in bm_br.verts:
    # Taper top section
    if v.co.z > bracket_z:
        v.co.x *= 0.88
    # Match inner face flush against curved pan wall
    if v.co.y > bracket_base_y - 0.004:
        v.co.y += 0.002

bm_br.to_mesh(obj_bracket.data)
bm_br.free()

mod_bev = obj_bracket.modifiers.new("Bevel", 'BEVEL')
mod_bev.width = 0.002
mod_bev.segments = 3
obj_bracket.data.materials.append(mat_metal)

# Rivets (2 rivets embedding through bracket into pan wall)
rivets = []
for side in [-1, 1]:
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.0035, 
        depth=0.010, 
        vertices=16, 
        location=(side * 0.011, -0.132, bracket_z + 0.001)
    )
    obj_rivet = bpy.context.active_object
    obj_rivet.name = f"Rivet_{side}"
    obj_rivet.rotation_euler = (math.radians(90), 0, 0)
    obj_rivet.data.materials.append(mat_metal)
    
    set_active(obj_rivet)
    mod_r_bev = obj_rivet.modifiers.new("Bevel", 'BEVEL')
    mod_r_bev.width = 0.0008
    mod_r_bev.segments = 2
    for p in obj_rivet.data.polygons:
        p.use_smooth = True
    rivets.append(obj_rivet)


# ==========================================
# 3. METAL HANDLE NECK / CONNECTING CORE
# ==========================================

neck_start_y = -0.140
neck_len = 0.045

bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_neck = bpy.context.active_object
obj_neck.name = "Handle_Neck"
obj_neck.scale = (0.018, neck_len, 0.008)

set_active(obj_neck)
bpy.ops.object.transform_apply(scale=True)

# Place neck extending outward (-Y) and tilted upward
obj_neck.location = (0, neck_start_y - neck_len / 2, bracket_z + 0.002)
obj_neck.rotation_euler = (-angle_tilt, 0, 0)
obj_neck.data.materials.append(mat_metal)

mod_n_bev = obj_neck.modifiers.new("Bevel", 'BEVEL')
mod_n_bev.width = 0.002
mod_n_bev.segments = 3
for p in obj_neck.data.polygons:
    p.use_smooth = True


# ==========================================
# 4. WOODEN GRIP WITH RECTANGULAR HOLE
# ==========================================

grip_len = 0.155
grip_start_y = neck_start_y - neck_len + 0.005 # Slight overlap with neck
grip_center_y = grip_start_y - grip_len / 2
grip_center_z = bracket_z + 0.002 + math.sin(angle_tilt) * (neck_len + grip_len / 2 - 0.005)

# Base mesh for wooden grip
bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_grip = bpy.context.active_object
obj_grip.name = "Wooden_Grip"
obj_grip.scale = (0.026, grip_len, 0.016)

set_active(obj_grip)
bpy.ops.object.transform_apply(scale=True)

obj_grip.location = (0, grip_center_y, grip_center_z)
obj_grip.rotation_euler = (-angle_tilt, 0, 0)

# Sculpt ergonomic shape on grip using BMesh
bm_g = bmesh.new()
bm_g.from_mesh(obj_grip.data)

for v in bm_g.verts:
    # Front section taper (near metal neck)
    if v.co.y > 0.04:
        v.co.x *= 0.82
        v.co.z *= 0.85
    # Middle hand hold (fuller section)
    elif -0.04 < v.co.y <= 0.04:
        v.co.x *= 1.06
        v.co.z *= 0.95
    # Rear end slight flare & flatten (around hanging hole area)
    elif v.co.y <= -0.04:
        v.co.x *= 0.92
        v.co.z *= 0.85

bm_g.to_mesh(obj_grip.data)
bm_g.free()

# Calculate exact coordinates for the rectangular hanging hole (2 cm from outer tip)
dist_from_center_to_hole = grip_len / 2 - 0.022
hole_y = grip_center_y - dist_from_center_to_hole * math.cos(angle_tilt)
hole_z = grip_center_z + dist_from_center_to_hole * math.sin(angle_tilt)

# Create rectangular hole cutter object
bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_cutter = bpy.context.active_object
obj_cutter.name = "Hole_Cutter"
obj_cutter.scale = (0.010, 0.022, 0.040)
obj_cutter.location = (0, hole_y, hole_z)
obj_cutter.rotation_euler = (-angle_tilt, 0, 0)

set_active(obj_cutter)
mod_c_bev = obj_cutter.modifiers.new("Bevel", 'BEVEL')
mod_c_bev.width = 0.003
mod_c_bev.segments = 4
bpy.ops.object.modifier_apply(modifier="Bevel")

# Perform Boolean subtraction on wooden grip
set_active(obj_grip)
mod_bool = obj_grip.modifiers.new("Hole_Cut", 'BOOLEAN')
mod_bool.object = obj_cutter
mod_bool.operation = 'DIFFERENCE'
mod_bool.solver = 'EXACT'
bpy.ops.object.modifier_apply(modifier="Hole_Cut")

# Remove cutter object
bpy.data.objects.remove(obj_cutter, do_unlink=True)

# Add bevel & smooth shading to wooden grip
set_active(obj_grip)
mod_g_bev = obj_grip.modifiers.new("Bevel", 'BEVEL')
mod_g_bev.width = 0.002
mod_g_bev.segments = 3

for p in obj_grip.data.polygons:
    p.use_smooth = True

obj_grip.data.materials.append(mat_wood)


# ==========================================
# 5. METAL HANGING HOLE LINER
# ==========================================

# Metallic lining sleeve inside the rectangular hanging hole
bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_liner = bpy.context.active_object
obj_liner.name = "Hole_Liner"
obj_liner.scale = (0.012, 0.024, 0.018)
obj_liner.location = (0, hole_y, hole_z)
obj_liner.rotation_euler = (-angle_tilt, 0, 0)

set_active(obj_liner)
bpy.ops.object.transform_apply(scale=True)

# Inner cutter for metal sleeve
bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_liner_cut = bpy.context.active_object
obj_liner_cut.scale = (0.0098, 0.0218, 0.050)
obj_liner_cut.location = (0, hole_y, hole_z)
obj_liner_cut.rotation_euler = (-angle_tilt, 0, 0)

set_active(obj_liner)
mod_l_bool = obj_liner.modifiers.new("LinerCut", 'BOOLEAN')
mod_l_bool.object = obj_liner_cut
mod_l_bool.operation = 'DIFFERENCE'
mod_l_bool.solver = 'EXACT'
bpy.ops.object.modifier_apply(modifier="LinerCut")

bpy.data.objects.remove(obj_liner_cut, do_unlink=True)

set_active(obj_liner)
mod_l_bev = obj_liner.modifiers.new("Bevel", 'BEVEL')
mod_l_bev.width = 0.0008
mod_l_bev.segments = 2
for p in obj_liner.data.polygons:
    p.use_smooth = True

obj_liner.data.materials.append(mat_metal)


# ==========================================
# 6. ASSEMBLY & SCENE ORIENTATION
# ==========================================

# Parent all handle components to main Pan Body
for child in [obj_bracket, obj_neck, obj_grip, obj_liner] + rivets:
    child.parent = obj_body

# Rotate pan object to present a three-quarter perspective view
obj_body.rotation_euler = (math.radians(22), math.radians(-12), math.radians(135))
obj_body.location = (0.02, 0.04, 0.01)

# Set clean final active selection
set_active(obj_body)
