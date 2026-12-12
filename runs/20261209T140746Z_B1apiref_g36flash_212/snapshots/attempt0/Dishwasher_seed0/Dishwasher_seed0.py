import bpy
import bmesh
import math
import mathutils

# -------------------------------------------------------------------------
# 1. SCENE CLEANUP & SETUP
# -------------------------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

bpy.context.scene.cursor.location = (0, 0, 0)

# -------------------------------------------------------------------------
# 2. MATERIALS SETUP
# -------------------------------------------------------------------------
def create_material(name, base_color, metallic=0.0, roughness=0.5):
    mat = bpy.data.materials.new(name=name)
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = base_color
        bsdf.inputs['Metallic'].default_value = metallic
        bsdf.inputs['Roughness'].default_value = roughness
    return mat

mat_black_gloss = create_material("DarkGlossyBlack", (0.015, 0.015, 0.015, 1.0), metallic=0.1, roughness=0.1)
mat_purple_counter = create_material("MattePurpleCounter", (0.22, 0.06, 0.32, 1.0), metallic=0.0, roughness=0.65)
mat_tub_metal = create_material("DarkMetallicTub", (0.12, 0.13, 0.15, 1.0), metallic=0.85, roughness=0.25)
mat_wire_rack = create_material("BlackWireRack", (0.03, 0.03, 0.03, 1.0), metallic=0.2, roughness=0.35)
mat_chrome_trim = create_material("ChromeTrim", (0.75, 0.75, 0.78, 1.0), metallic=0.95, roughness=0.15)
mat_dark_plastic = create_material("DarkPlastic", (0.05, 0.05, 0.05, 1.0), metallic=0.0, roughness=0.4)

# -------------------------------------------------------------------------
# 3. HELPER FUNCTIONS FOR BMESH GEOMETRY
# -------------------------------------------------------------------------
def add_wire_cylinder(bm, p1, p2, radius=0.003, segments=6):
    """Creates a smooth tube/cylinder between two points in a BMesh."""
    p1 = mathutils.Vector(p1)
    p2 = mathutils.Vector(p2)
    vec = p2 - p1
    length = vec.length
    if length < 1e-6:
        return
    axis = vec.normalized()
    up = mathutils.Vector((0, 0, 1))
    if abs(axis.dot(up)) > 0.99:
        up = mathutils.Vector((1, 0, 0))
    rot_axis = up.cross(axis).normalized()
    angle = math.acos(max(-1.0, min(1.0, up.dot(axis))))
    rot_mat = mathutils.Matrix.Rotation(angle, 4, rot_axis)
    trans_mat = mathutils.Matrix.Translation(p1 + vec * 0.5)
    transform = trans_mat @ rot_mat

    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=length,
        matrix=transform
    )

def create_wire_rack_mesh(width, depth, height, x_count=10, y_count=12, tine_rows=4):
    """Generates a detailed dish wire rack BMesh structure."""
    bm = bmesh.new()
    hw, hd = width / 2.0, depth / 2.0
    r_frame = 0.004
    r_grid = 0.0025
    r_tine = 0.002

    # Bottom perimeter frame
    p1 = (-hw, -hd, 0)
    p2 = (hw, -hd, 0)
    p3 = (hw, hd, 0)
    p4 = (-hw, hd, 0)
    add_wire_cylinder(bm, p1, p2, r_frame)
    add_wire_cylinder(bm, p2, p3, r_frame)
    add_wire_cylinder(bm, p3, p4, r_frame)
    add_wire_cylinder(bm, p4, p1, r_frame)

    # Top perimeter frame
    p1_u = (-hw, -hd, height)
    p2_u = (hw, -hd, height)
    p3_u = (hw, hd, height)
    p4_u = (-hw, hd, height)
    add_wire_cylinder(bm, p1_u, p2_u, r_frame)
    add_wire_cylinder(bm, p2_u, p3_u, r_frame)
    add_wire_cylinder(bm, p3_u, p4_u, r_frame)
    add_wire_cylinder(bm, p4_u, p1_u, r_frame)

    # Vertical corner posts
    add_wire_cylinder(bm, p1, p1_u, r_frame)
    add_wire_cylinder(bm, p2, p2_u, r_frame)
    add_wire_cylinder(bm, p3, p3_u, r_frame)
    add_wire_cylinder(bm, p4, p4_u, r_frame)

    # Bottom X grid wires
    for i in range(x_count + 1):
        fac = i / float(x_count)
        x = -hw + fac * width
        add_wire_cylinder(bm, (x, -hd, 0.002), (x, hd, 0.002), r_grid)

    # Bottom Y grid wires
    for j in range(y_count + 1):
        fac = j / float(y_count)
        y = -hd + fac * depth
        add_wire_cylinder(bm, (-hw, y, 0), (hw, y, 0), r_grid)

    # Vertical tines for plates/dishes
    tine_h = height * 1.4
    for r in range(tine_rows):
        y_pos = -hd + 0.15 + r * (depth * 0.7 / max(1, tine_rows))
        for i in range(1, x_count):
            x_pos = -hw + (i / float(x_count)) * width
            # Alternate straight and slightly tilted tines
            tilt = 0.015 if (i % 2 == 0) else -0.015
            add_wire_cylinder(bm, (x_pos, y_pos, 0), (x_pos, y_pos + tilt, tine_h), r_tine)

    return bm

# -------------------------------------------------------------------------
# 4. OBJECT GENERATION
# -------------------------------------------------------------------------
all_objects = []

# --- A. Toe Kick (Base Recess) ---
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.02, 0.05))
toe_kick = bpy.context.active_object
toe_kick.scale = (0.58, 0.52, 0.10)
bpy.ops.object.transform_apply(scale=True)
toe_kick.data.materials.append(mat_black_gloss)
all_objects.append(toe_kick)

# --- B. Outer Body Shell & Interior Tub ---
# Main body cabinet
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.46))
body = bpy.context.active_object
body.name = "Dishwasher_Body"
body.scale = (0.60, 0.60, 0.72)
bpy.ops.object.transform_apply(scale=True)

# Create inner hollow tub using BMesh operations
bm_body = bmesh.new()
bm_body.from_mesh(body.data)

# Find front face (Y minimum in local coords) and delete/inset to form tub
front_faces = [f for f in bm_body.faces if f.normal.y < -0.9]
if front_faces:
    res = bmesh.ops.inset_individual(bm_body, faces=front_faces, thickness=0.035)
    inner_faces = res['faces']
    # Extrude inner face back to create cavity
    extruded = bmesh.ops.extrude_face_region(bm_body, faces=inner_faces)
    verts = [v for g in extruded['geom'] if isinstance(v, bmesh.types.BMVert) for v in [g]]
    if verts:
        bmesh.ops.translate(bm_body, vec=(0, 0.52, 0), verts=verts)

bm_body.to_mesh(body.data)
bm_body.free()

# Material slotting for body (Outer Gloss Black, Inner Tub Metallic)
body.data.materials.append(mat_black_gloss)
body.data.materials.append(mat_tub_metal)

for poly in body.data.polygons:
    # Tub cavity faces get tub material
    if poly.center.y > -0.2 and abs(poly.center.x) < 0.27 and poly.center.z > 0.12 and poly.center.z < 0.80:
        poly.material_index = 1
    else:
        poly.material_index = 0

all_objects.append(body)

# --- C. Interior Ribs & Spray Arms ---
# Lower Spray Arm
bm_spray = bmesh.new()
bmesh.ops.create_cone(bm_spray, cap_ends=True, segments=12, radius1=0.03, radius2=0.03, depth=0.02, 
                      matrix=mathutils.Matrix.Translation((0, 0, 0.13)))
add_wire_cylinder(bm_spray, (-0.22, -0.02, 0.13), (0.22, 0.02, 0.13), radius=0.012, segments=8)
add_wire_cylinder(bm_spray, (-0.02, -0.22, 0.13), (0.02, 0.22, 0.13), radius=0.012, segments=8)
mesh_spray = bpy.data.meshes.new("SprayArm")
bm_spray.to_mesh(mesh_spray)
bm_spray.free()
obj_spray = bpy.data.objects.new("SprayArm", mesh_spray)
obj_spray.data.materials.append(mat_chrome_trim)
bpy.context.collection.objects.link(obj_spray)
all_objects.append(obj_spray)

# Tub Side Rails for racks
for z_rail in [0.22, 0.52]:
    for side in [-0.26, 0.26]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.006, depth=0.48, location=(side, 0.02, z_rail), rotation=(math.radians(90), 0, 0))
        rail = bpy.context.active_object
        rail.data.materials.append(mat_chrome_trim)
        all_objects.append(rail)

# --- D. Top Counter Panel (Matte Violet-Purple) ---
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.005, 0.84))
counter = bpy.context.active_object
counter.name = "Top_Counter_Panel"
counter.scale = (0.62, 0.63, 0.04)
bpy.ops.object.transform_apply(scale=True)
counter.data.materials.append(mat_purple_counter)

# Add bevel modifier for sleek matte counter edges
mod_bevel = counter.modifiers.new(name="Bevel", type='BEVEL')
mod_bevel.width = 0.006
mod_bevel.segments = 3
all_objects.append(counter)

# --- E. Open Dishwasher Door Assembly ---
# Hinge axis location at bottom front of cabinet cavity
hinge_y = -0.27
hinge_z = 0.12
door_angle = math.radians(72)  # Open angle down around X axis

door_parent = bpy.data.objects.new("Door_Hinge_Pivot", None)
door_parent.location = (0, hinge_y, hinge_z)
door_parent.rotation_euler = (door_angle, 0, 0)
bpy.context.collection.objects.link(door_parent)

# Main Door Panel (Local coords relative to pivot)
# In local space: +Z extends along door height, +Y is outer thickness direction
door_h = 0.69
door_w = 0.596
door_t = 0.045

bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -door_t / 2.0, door_h / 2.0))
door_panel = bpy.context.active_object
door_panel.name = "Door_Panel"
door_panel.scale = (door_w, door_t, door_h)
bpy.ops.object.transform_apply(scale=True)
door_panel.parent = door_parent
door_panel.data.materials.append(mat_black_gloss)

# Door Top Control Edge (Inset control panel)
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -door_t / 2.0, door_h - 0.015))
ctrl_strip = bpy.context.active_object
ctrl_strip.scale = (door_w - 0.02, door_t + 0.002, 0.03)
bpy.ops.object.transform_apply(scale=True)
ctrl_strip.parent = door_parent
ctrl_strip.data.materials.append(mat_dark_plastic)

# Control Buttons
for i in range(5):
    bx = -0.18 + i * 0.09
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx, -door_t - 0.001, door_h - 0.015))
    btn = bpy.context.active_object
    btn.scale = (0.04, 0.005, 0.012)
    bpy.ops.object.transform_apply(scale=True)
    btn.parent = door_parent
    btn.data.materials.append(mat_chrome_trim)
    all_objects.append(btn)

# Sleek Front Tubular Handle
bpy.ops.mesh.primitive_cylinder_add(radius=0.009, depth=0.44, location=(0, -door_t - 0.03, door_h - 0.08), rotation=(0, math.radians(90), 0))
handle_bar = bpy.context.active_object
handle_bar.parent = door_parent
handle_bar.data.materials.append(mat_chrome_trim)
all_objects.append(handle_bar)

# Handle Standoff Mounts
for hx in [-0.18, 0.18]:
    bpy.ops.mesh.primitive_cylinder_add(radius=0.007, depth=0.03, location=(hx, -door_t - 0.015, door_h - 0.08), rotation=(math.radians(90), 0, 0))
    mount = bpy.context.active_object
    mount.parent = door_parent
    mount.data.materials.append(mat_chrome_trim)
    all_objects.append(mount)

# Inner Door Molded Liner & Detergent Dispenser
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.005, door_h * 0.45))
dispenser = bpy.context.active_object
dispenser.scale = (0.16, 0.015, 0.12)
bpy.ops.object.transform_apply(scale=True)
dispenser.parent = door_parent
dispenser.data.materials.append(mat_dark_plastic)
all_objects.append(dispenser)

all_objects.extend([door_panel, ctrl_strip])

# --- F. Black Wire Dish Racks ---

# 1. LOWER DISH RACK (Partially pulled out onto open door tracks)
bm_lower_rack = create_wire_rack_mesh(width=0.48, depth=0.46, height=0.12, x_count=10, y_count=10, tine_rows=4)

# Cutlery Basket inside Lower Rack (Front Corner)
bm_basket = bmesh.new()
bmesh.ops.create_cube(bm_basket, size=1.0, matrix=mathutils.Matrix.Translation((0.14, -0.14, 0.05)))
mesh_basket = bpy.data.meshes.new("Basket")
bm_basket.to_mesh(mesh_basket)
bm_basket.free()
obj_basket = bpy.data.objects.new("CutleryBasket", mesh_basket)
obj_basket.scale = (0.12, 0.14, 0.09)

# Convert BMesh rack to Object
mesh_lower = bpy.data.meshes.new("LowerRackMesh")
bm_lower_rack.to_mesh(mesh_lower)
bm_lower_rack.free()

obj_lower_rack = bpy.data.objects.new("Lower_Dish_Rack", mesh_lower)
obj_lower_rack.data.materials.append(mat_wire_rack)
bpy.context.collection.objects.link(obj_lower_rack)

# Attach lower rack to door coordinate space (rolled forward onto door tracks)
obj_lower_rack.parent = door_parent
# Position along open door inner surface
obj_lower_rack.location = (0, 0.07, 0.28)

# Lower rack side wheels (4 wheels)
for wx in [-0.25, 0.25]:
    for wz in [0.12, 0.38]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.014, depth=0.01, location=(wx, 0.02, wz), rotation=(0, math.radians(90), 0))
        wheel = bpy.context.active_object
        wheel.parent = door_parent
        wheel.data.materials.append(mat_dark_plastic)
        all_objects.append(wheel)

all_objects.append(obj_lower_rack)

# 2. UPPER DISH RACK (Inside Cabinet Cavity)
bm_upper_rack = create_wire_rack_mesh(width=0.48, depth=0.44, height=0.09, x_count=10, y_count=9, tine_rows=3)

mesh_upper = bpy.data.meshes.new("UpperRackMesh")
bm_upper_rack.to_mesh(mesh_upper)
bm_upper_rack.free()

obj_upper_rack = bpy.data.objects.new("Upper_Dish_Rack", mesh_upper)
obj_upper_rack.data.materials.append(mat_wire_rack)
obj_upper_rack.location = (0, -0.02, 0.52)
bpy.context.collection.objects.link(obj_upper_rack)
all_objects.append(obj_upper_rack)

# --- G. Simplified Dish Plates in Lower Rack for Rich Detail ---
for p in range(5):
    bpy.ops.mesh.primitive_cylinder_add(radius=0.10, depth=0.008, location=(0, -0.12 + p * 0.045, 0.12), rotation=(math.radians(15), 0, 0))
    plate = bpy.context.active_object
    plate.scale = (1.0, 1.0, 0.6)
    plate.parent = door_parent
    plate.location = (-0.08, 0.07, 0.20 + p * 0.04)
    plate.rotation_euler = (math.radians(10), math.radians(90), 0)
    plate_mat = create_material(f"PlateMat_{p}", (0.85 + p*0.02, 0.85 + p*0.02, 0.85 + p*0.02, 1.0), roughness=0.2)
    plate.data.materials.append(plate_mat)
    all_objects.append(plate)

# -------------------------------------------------------------------------
# 5. SMOOTH SHADING & FINAL ASSEMBLY
# -------------------------------------------------------------------------
# Set smooth shading for curved elements
for obj in bpy.data.objects:
    if obj.type == 'MESH':
        for poly in obj.data.polygons:
            poly.use_smooth = True

# Select all generated objects to make a single clean selection at origin
bpy.ops.object.select_all(action='DESELECT')
for obj in all_objects:
    if obj.name in bpy.context.scene.objects:
        obj.select_set(True)

# Set active object to body
bpy.context.view_layer.objects.active = body
