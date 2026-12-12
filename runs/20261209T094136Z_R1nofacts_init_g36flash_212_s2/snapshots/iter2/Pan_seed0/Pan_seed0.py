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


# Track all handle components to ensure complete parenting
handle_objects = []

# ==========================================
# 1. PAN BODY GEOMETRY (Lathe / Spin)
# ==========================================

# 2D cross-section profile of the pan (Radius X, Height Z)
profile_points = [
    (0.0000, 0.0035),   # Interior center
    (0.0900, 0.0035),   # Interior flat floor
    (0.1050, 0.0060),   # Interior floor-to-wall curve start
    (0.1300, 0.0420),   # Interior flared wall top
    (0.1340, 0.0450),   # Rim inner top curve
    (0.1355, 0.0445),   # Rim crest
    (0.1350, 0.0430),   # Rim outer edge
    (0.1310, 0.0400),   # Outer wall top
    (0.1100, 0.0020),   # Outer wall bottom curve
    (0.1060, 0.0000),   # Outer bottom plate rim
    (0.0000, 0.0000),   # Exterior center base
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
    elif normal.z > 0.05 and center.z >= 0.002 and math.hypot(center.x, center.y) < 0.132:
        poly.material_index = 0
    # Outer side walls & rim
    else:
        poly.material_index = 1

# Smooth shading for body
for poly in obj_body.data.polygons:
    poly.use_smooth = True

# Add subdivision surface modifier
mod_sub = obj_body.modifiers.new("Subsurf", 'SUBSURF')
mod_sub.levels = 1
mod_sub.render_levels = 2


# ==========================================
# 2. HANDLE ATTACHMENT BRACKET & RIVETS
# ==========================================

# Bracket positioned cleanly on the exterior wall without penetrating the interior
bracket_y = -0.131
bracket_z = 0.030
angle_tilt = math.radians(7) # Upward tilt angle of handle

bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, bracket_y, bracket_z))
obj_bracket = bpy.context.active_object
obj_bracket.name = "Handle_Bracket"
obj_bracket.scale = (0.032, 0.008, 0.018)

bpy.context.view_layer.objects.active = obj_bracket
bpy.ops.object.transform_apply(scale=True)

# Reshape bracket to conform to pan exterior curvature
bm_br = bmesh.new()
bm_br.from_mesh(obj_bracket.data)
for v in bm_br.verts:
    # Ensure inner face stays strictly on/outside exterior wall
    if v.co.y > 0:
        v.co.y *= 0.5
    # Taper top and bottom wings
    if v.co.z < 0:
        v.co.x *= 0.85
    else:
        v.co.x *= 0.95

bm_br.to_mesh(obj_bracket.data)
bm_br.free()

mod_bev = obj_bracket.modifiers.new("Bevel", 'BEVEL')
mod_bev.width = 0.0015
mod_bev.segments = 3
obj_bracket.data.materials.append(mat_metal)
for p in obj_bracket.data.polygons:
    p.use_smooth = True

handle_objects.append(obj_bracket)

# Rivets (2 rivets securing bracket to exterior body)
for side in [-1, 1]:
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.003, 
        depth=0.008, 
        vertices=16, 
        location=(side * 0.010, bracket_y + 0.002, bracket_z)
    )
    obj_rivet = bpy.context.active_object
    obj_rivet.name = f"Rivet_{'L' if side < 0 else 'R'}"
    obj_rivet.rotation_euler = (math.radians(90), 0, 0)
    obj_rivet.data.materials.append(mat_metal)
    
    mod_r_bev = obj_rivet.modifiers.new("Bevel", 'BEVEL')
    mod_r_bev.width = 0.0006
    mod_r_bev.segments = 2
    for p in obj_rivet.data.polygons:
        p.use_smooth = True
        
    handle_objects.append(obj_rivet)


# ==========================================
# 3. METAL HANDLE EXTENSION / NECK
# ==========================================

handle_start_y = bracket_y - 0.004
neck_len = 0.040

bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_neck = bpy.context.active_object
obj_neck.name = "Handle_Neck"
obj_neck.scale = (0.015, neck_len, 0.006)

bpy.context.view_layer.objects.active = obj_neck
bpy.ops.object.transform_apply(scale=True)

obj_neck.location = (0, handle_start_y - neck_len/2, bracket_z + 0.001)
obj_neck.rotation_euler = (-angle_tilt, 0, 0)
obj_neck.data.materials.append(mat_metal)

mod_n_bev = obj_neck.modifiers.new("Bevel", 'BEVEL')
mod_n_bev.width = 0.0015
mod_n_bev.segments = 3
for p in obj_neck.data.polygons:
    p.use_smooth = True

handle_objects.append(obj_neck)


# ==========================================
# 4. WOODEN GRIP WITH HANGING HOLE
# ==========================================

grip_len = 0.150
grip_center_y = handle_start_y - neck_len - grip_len/2 + 0.008
grip_center_z = bracket_z + 0.001 + math.sin(angle_tilt) * (neck_len + grip_len/2)

bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_grip = bpy.context.active_object
obj_grip.name = "Wooden_Grip"
obj_grip.scale = (0.024, grip_len, 0.017)

bpy.context.view_layer.objects.active = obj_grip
bpy.ops.object.transform_apply(scale=True)

obj_grip.location = (0, grip_center_y, grip_center_z)
obj_grip.rotation_euler = (-angle_tilt, 0, 0)

# Shape grip contour (ergonomic tapering)
bm_g = bmesh.new()
bm_g.from_mesh(obj_grip.data)

for v in bm_g.verts:
    # Front taper near neck
    if v.co.y > 0.04:
        v.co.x *= 0.82
        v.co.z *= 0.85
    # Middle comfortable bulge
    elif -0.04 < v.co.y <= 0.04:
        v.co.x *= 1.06
        v.co.z *= 0.95
    # Rear end slight taper
    elif v.co.y <= -0.04:
        v.co.x *= 0.88
        v.co.z *= 0.88

bm_g.to_mesh(obj_grip.data)
bm_g.free()

# ------------------------------------------
# Rectangular Hole Cutout (Complete Pass-Through)
# ------------------------------------------
hole_dist_from_end = 0.022
hole_y = grip_center_y - (grip_len/2 - hole_dist_from_end) * math.cos(angle_tilt)
hole_z = grip_center_z + (grip_len/2 - hole_dist_from_end) * math.sin(angle_tilt)

# Cutter tall enough to reliably cut through top and bottom faces
bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_cutter = bpy.context.active_object
obj_cutter.name = "Hole_Cutter"
obj_cutter.scale = (0.008, 0.016, 0.080)
obj_cutter.location = (0, hole_y, hole_z)
obj_cutter.rotation_euler = (-angle_tilt, 0, 0)

bpy.context.view_layer.objects.active = obj_cutter
bpy.ops.object.transform_apply(scale=True)

# Rounded corners on the rectangular slot cutter
mod_c_bev = obj_cutter.modifiers.new("Bevel", 'BEVEL')
mod_c_bev.width = 0.003
mod_c_bev.segments = 4
bpy.ops.object.modifier_apply(modifier="Bevel")

# Perform boolean cut on wooden grip
bpy.context.view_layer.objects.active = obj_grip
mod_bool = obj_grip.modifiers.new("Hole_Cut", 'BOOLEAN')
mod_bool.object = obj_cutter
mod_bool.operation = 'DIFFERENCE'
bpy.ops.object.modifier_apply(modifier="Hole_Cut")

# Remove temporary cutter object
bpy.data.objects.remove(obj_cutter, do_unlink=True)

# Apply smooth bevel and subdivision to wooden grip
mod_g_bev = obj_grip.modifiers.new("Bevel", 'BEVEL')
mod_g_bev.width = 0.0025
mod_g_bev.segments = 3

mod_g_sub = obj_grip.modifiers.new("Subsurf", 'SUBSURF')
mod_g_sub.levels = 1
mod_g_sub.render_levels = 2

for p in obj_grip.data.polygons:
    p.use_smooth = True

obj_grip.data.materials.append(mat_wood)
handle_objects.append(obj_grip)


# ==========================================
# 5. OPEN METAL LINER RING FOR HANGING HOLE
# ==========================================

# Hollow metal sleeve inside the hanging hole
bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_liner_outer = bpy.context.active_object
obj_liner_outer.name = "Hole_Liner"
obj_liner_outer.scale = (0.009, 0.017, 0.022)
obj_liner_outer.location = (0, hole_y, hole_z)
obj_liner_outer.rotation_euler = (-angle_tilt, 0, 0)

bpy.context.view_layer.objects.active = obj_liner_outer
bpy.ops.object.transform_apply(scale=True)

# Inner cutter to form hollow sleeve
bpy.ops.mesh.primitive_cube_add(size=1.0)
obj_liner_inner = bpy.context.active_object
obj_liner_inner.scale = (0.0065, 0.0145, 0.080)
obj_liner_inner.location = (0, hole_y, hole_z)
obj_liner_inner.rotation_euler = (-angle_tilt, 0, 0)

bpy.context.view_layer.objects.active = obj_liner_inner
bpy.ops.object.transform_apply(scale=True)

mod_l_c_bev = obj_liner_inner.modifiers.new("Bevel", 'BEVEL')
mod_l_c_bev.width = 0.002
mod_l_c_bev.segments = 4
bpy.ops.object.modifier_apply(modifier="Bevel")

# Difference inner from outer to create hollow ring
bpy.context.view_layer.objects.active = obj_liner_outer
mod_l_bool = obj_liner_outer.modifiers.new("LinerCut", 'BOOLEAN')
mod_l_bool.object = obj_liner_inner
mod_l_bool.operation = 'DIFFERENCE'
bpy.ops.object.modifier_apply(modifier="LinerCut")

bpy.data.objects.remove(obj_liner_inner, do_unlink=True)

# Outer bevel on metal liner
mod_l_bev = obj_liner_outer.modifiers.new("Bevel", 'BEVEL')
mod_l_bev.width = 0.0006
mod_l_bev.segments = 3
for p in obj_liner_outer.data.polygons:
    p.use_smooth = True

obj_liner_outer.data.materials.append(mat_metal)
handle_objects.append(obj_liner_outer)


# ==========================================
# 6. COMPLETE ASSEMBLY & PERSPECTIVE SET UP
# ==========================================

# Parent ALL handle parts to main Pan Body
for child in handle_objects:
    child.parent = obj_body

# Position and tilt pan for clear three-quarter perspective display
obj_body.rotation_euler = (math.radians(22), math.radians(-12), math.radians(135))
obj_body.location = (0.02, 0.04, 0.01)

# Ensure clean selection of final object
bpy.ops.object.select_all(action='DESELECT')
obj_body.select_set(True)
bpy.context.view_layer.objects.active = obj_body
