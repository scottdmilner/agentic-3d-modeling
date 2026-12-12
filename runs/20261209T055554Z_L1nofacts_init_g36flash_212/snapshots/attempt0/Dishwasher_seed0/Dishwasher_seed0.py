import math
import bmesh
import bpy

# ==============================================================================
# 1. SCENE CLEANUP
# ==============================================================================
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(confirm=False)

# ==============================================================================
# 2. MATERIAL CREATION
# ==============================================================================
def create_material(
    name, color, roughness=0.3, metallic=0.0, transmission=0.0, ior=1.45
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = transmission
        elif "Transmission" in bsdf.inputs:
            bsdf.inputs["Transmission"].default_value = transmission
        if "IOR" in bsdf.inputs:
            bsdf.inputs["IOR"].default_value = ior
    return mat


# Required materials per specification
mat_glossy_black = create_material(
    "Mat_GlossyBlack", (0.015, 0.015, 0.018, 1.0), roughness=0.08, metallic=0.1
)
mat_matte_violet = create_material(
    "Mat_MatteViolet", (0.24, 0.07, 0.35, 1.0), roughness=0.6, metallic=0.0
)
mat_black_wire = create_material(
    "Mat_BlackWire", (0.02, 0.02, 0.02, 1.0), roughness=0.25, metallic=0.2
)
mat_tub_metal = create_material(
    "Mat_TubMetal", (0.22, 0.24, 0.26, 1.0), roughness=0.25, metallic=0.85
)
mat_dark_plastic = create_material(
    "Mat_DarkPlastic", (0.04, 0.04, 0.045, 1.0), roughness=0.4, metallic=0.0
)
mat_chrome = create_material(
    "Mat_Chrome", (0.8, 0.8, 0.82, 1.0), roughness=0.12, metallic=0.95
)
mat_plate_ceramic = create_material(
    "Mat_PlateCeramic", (0.88, 0.87, 0.85, 1.0), roughness=0.15, metallic=0.0
)
mat_glass = create_material(
    "Mat_Glass",
    (0.7, 0.85, 0.9, 0.5),
    roughness=0.05,
    metallic=0.0,
    transmission=0.85,
    ior=1.5,
)
mat_led = create_material(
    "Mat_LED", (0.1, 0.8, 1.0, 1.0), roughness=0.2, metallic=0.0
)

# Root Container Object
root = bpy.data.objects.new("Dishwasher_Root", None)
bpy.context.scene.collection.objects.link(root)

# Overall Appliance Dimensions
WIDTH = 0.60
DEPTH = 0.60
HEIGHT = 0.82
TOE_HEIGHT = 0.085
TOE_DEPTH = 0.06
WALL = 0.035

# ==============================================================================
# 3. OUTER BODY & CAVITY
# ==============================================================================
body_mesh = bpy.data.meshes.new("Body_Mesh")
body_obj = bpy.data.objects.new("Dishwasher_Body", body_mesh)
body_obj.parent = root
bpy.context.scene.collection.objects.link(body_obj)

bm = bmesh.new()

# Create main outer cabinet box
v_outer = bmesh.ops.create_cube(bm, size=1.0)["verts"]
bmesh.ops.scale(
    bm, vec=(WIDTH, DEPTH, HEIGHT - TOE_HEIGHT), verts=v_outer
)
bmesh.ops.translate(
    bm,
    vec=(0, 0, TOE_HEIGHT + (HEIGHT - TOE_HEIGHT) / 2),
    verts=v_outer,
)

# Apply Glossy Black to outer shell faces
for f in bm.faces:
    f.material_index = 0

# Select front face (+Y) to inset and extrude tub cavity
front_face = None
for f in bm.faces:
    if f.normal.y > 0.9:
        front_face = f
        break

if front_face:
    res = bmesh.ops.inset_individual(
        bm, faces=[front_face], thickness=WALL, depth=0.0
    )
    inner_face = res["faces"][0]

    # Extrude inner face back (-Y) to form inner tub
    res_ext = bmesh.ops.extrude_face_region(bm, faces=[inner_face])
    ext_verts = [
        v for elem in res_ext["geom"] if isinstance(elem, bmesh.types.BMVert)
    ]
    ext_faces = [
        elem for elem in res_ext["geom"] if isinstance(elem, bmesh.types.BMFace)
    ]

    bmesh.ops.translate(
        bm, vec=(0, -(DEPTH - WALL * 2.2), 0), verts=ext_verts
    )

    # Delete front opening cap face so tub is hollow
    bmesh.ops.delete(bm, geom=[inner_face], context="FACES")

    # Assign tub faces to Tub Metal material index
    for f in ext_faces:
        if f.is_valid:
            f.material_index = 1

bm.to_mesh(body_mesh)
bm.free()

body_obj.data.materials.append(mat_glossy_black)
body_obj.data.materials.append(mat_tub_metal)

# Toe Kick Recess Box
toe_mesh = bpy.data.meshes.new("ToeKick_Mesh")
toe_obj = bpy.data.objects.new("ToeKick", toe_mesh)
toe_obj.parent = root
bpy.context.scene.collection.objects.link(toe_obj)
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
bmesh.ops.scale(bm, vec=(WIDTH - 0.002, TOE_DEPTH, TOE_HEIGHT), verts=bm.verts)
bmesh.ops.translate(
    bm,
    vec=(0, (DEPTH / 2) - (TOE_DEPTH / 2), TOE_HEIGHT / 2),
    verts=bm.verts,
)
bm.to_mesh(toe_mesh)
bm.free()
toe_obj.data.materials.append(mat_dark_plastic)

# ==============================================================================
# 4. MATTE VIOLET-PURPLE TOP COUNTER PANEL
# ==============================================================================
counter_mesh = bpy.data.meshes.new("Counter_Mesh")
counter_obj = bpy.data.objects.new("Top_Counter_Panel", counter_mesh)
counter_obj.parent = root
bpy.context.scene.collection.objects.link(counter_obj)

COUNTER_W = WIDTH + 0.02
COUNTER_D = DEPTH + 0.02
COUNTER_H = 0.035

bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
bmesh.ops.scale(bm, vec=(COUNTER_W, COUNTER_D, COUNTER_H), verts=bm.verts)
bmesh.ops.translate(
    bm, vec=(0, 0, HEIGHT + COUNTER_H / 2), verts=bm.verts
)
bm.to_mesh(counter_mesh)
bm.free()
counter_obj.data.materials.append(mat_matte_violet)

# Add smooth edge bevel to counter
bev_mod = counter_obj.modifiers.new(name="Bevel", type="BEVEL")
bev_mod.width = 0.004
bev_mod.segments = 3

# ==============================================================================
# 5. OPEN DOOR ASSEMBLY
# ==============================================================================
DOOR_W = WIDTH - 0.004
DOOR_H = HEIGHT - TOE_HEIGHT - 0.005
DOOR_THICK = 0.055

door_pivot = bpy.data.objects.new("Door_Pivot", None)
door_pivot.parent = root
door_pivot.location = (0, (DEPTH / 2) - 0.01, TOE_HEIGHT + 0.01)
# Rotate door open (~72 degrees down)
door_pivot.rotation_euler = (math.radians(72), 0, 0)
bpy.context.scene.collection.objects.link(door_pivot)

# Main Door Slab
door_mesh = bpy.data.meshes.new("Door_Mesh")
door_obj = bpy.data.objects.new("Door_Panel", door_mesh)
door_obj.parent = door_pivot
bpy.context.scene.collection.objects.link(door_obj)

bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
bmesh.ops.scale(bm, vec=(DOOR_W, DOOR_THICK, DOOR_H), verts=bm.verts)
# Offset so pivot is at lower hinge edge
bmesh.ops.translate(bm, vec=(0, -DOOR_THICK / 2, DOOR_H / 2), verts=bm.verts)

# Assign outer face glossy black, inner face dark plastic / tub metal
for f in bm.faces:
    if f.normal.y < -0.9:  # Outer front face when closed
        f.material_index = 0
    else:
        f.material_index = 1

bm.to_mesh(door_mesh)
bm.free()

door_obj.data.materials.append(mat_glossy_black)
door_obj.data.materials.append(mat_tub_metal)

# Door Bevel Modifier
d_bev = door_obj.modifiers.new(name="Bevel", type="BEVEL")
d_bev.width = 0.003
d_bev.segments = 2

# Outer Door Handle (Sleek Chrome/Black Bar)
handle_mesh = bpy.data.meshes.new("Handle_Mesh")
handle_obj = bpy.data.objects.new("Door_Handle", handle_mesh)
handle_obj.parent = door_pivot
bpy.context.scene.collection.objects.link(handle_obj)

bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
bmesh.ops.scale(bm, vec=(0.40, 0.018, 0.025), verts=bm.verts)
bmesh.ops.translate(
    bm, vec=(0, -DOOR_THICK - 0.018, DOOR_H - 0.06), verts=bm.verts
)
bm.to_mesh(handle_mesh)
bm.free()
handle_obj.data.materials.append(mat_chrome)

# Inner Door Detergent Dispenser
disp_mesh = bpy.data.meshes.new("Dispenser_Mesh")
disp_obj = bpy.data.objects.new("Detergent_Dispenser", disp_mesh)
disp_obj.parent = door_pivot
bpy.context.scene.collection.objects.link(disp_obj)

bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
bmesh.ops.scale(bm, vec=(0.14, 0.012, 0.10), verts=bm.verts)
bmesh.ops.translate(bm, vec=(-0.10, 0.006, DOOR_H * 0.55), verts=bm.verts)
bm.to_mesh(disp_mesh)
bm.free()
disp_obj.data.materials.append(mat_dark_plastic)

# Control Panel Buttons / LEDs on Door Top Edge
ctrl_mesh = bpy.data.meshes.new("ControlPanel_Mesh")
ctrl_obj = bpy.data.objects.new("Control_Panel", ctrl_mesh)
ctrl_obj.parent = door_pivot
bpy.context.scene.collection.objects.link(ctrl_obj)

bm = bmesh.new()
# Small status LEDs / Buttons along top edge
for i in range(5):
    bmesh.ops.create_cube(bm, size=1.0)
    # scale last created verts
    vs = bm.verts[-8:]
    bmesh.ops.scale(bm, vec=(0.025, 0.015, 0.003), verts=vs)
    bmesh.ops.translate(
        bm,
        vec=(-0.18 + i * 0.045, -DOOR_THICK / 2, DOOR_H + 0.001),
        verts=vs,
    )

bm.to_mesh(ctrl_mesh)
bm.free()
ctrl_obj.data.materials.append(mat_chrome)

# ==============================================================================
# 6. PROCEDURAL WIRE DISH RACK CREATOR
# ==============================================================================
def create_wire_structure(name, path_list, radius, material, parent):
    curve_data = bpy.data.curves.new(name + "_Curve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = radius
    curve_data.bevel_resolution = 2

    for path in path_list:
        spline = curve_data.splines.new("POLY")
        spline.points.add(len(path) - 1)
        for i, pt in enumerate(path):
            spline.points[i].co = (pt[0], pt[1], pt[2], 1.0)

    obj = bpy.data.objects.new(name, curve_data)
    obj.data.materials.append(material)
    obj.parent = parent
    bpy.context.scene.collection.objects.link(obj)
    return obj


# --- LOWER DISH RACK (Pulled slightly forward onto open door) ---
lower_rack_root = bpy.data.objects.new("Lower_Rack_Root", None)
lower_rack_root.parent = root
# Position pulled outward (+Y) and sitting inside lower cavity/door track
lower_rack_root.location = (0, 0.08, TOE_HEIGHT + 0.045)
bpy.context.scene.collection.objects.link(lower_rack_root)

RW = 0.48  # Rack Width
RD = 0.46  # Rack Depth
RH = 0.11  # Rack Height

rack_paths = []

# Outer Rim Frame (Upper and Lower Rectangles)
rack_paths.append(
    [
        (-RW / 2, -RD / 2, RH),
        (RW / 2, -RD / 2, RH),
        (RW / 2, RD / 2, RH),
        (-RW / 2, RD / 2, RH),
        (-RW / 2, -RD / 2, RH),
    ]
)
rack_paths.append(
    [
        (-RW / 2, -RD / 2, 0.015),
        (RW / 2, -RD / 2, 0.015),
        (RW / 2, RD / 2, 0.015),
        (-RW / 2, RD / 2, 0.015),
        (-RW / 2, -RD / 2, 0.015),
    ]
)

# Corner Posts
for cx in [-RW / 2, RW / 2]:
    for cy in [-RD / 2, RD / 2]:
        rack_paths.append([(cx, cy, 0.015), (cx, cy, RH)])

# Bottom Longitudinal Grid Wires
num_long_wires = 11
for i in range(num_long_wires):
    x = -RW / 2 + (i / (num_long_wires - 1)) * RW
    rack_paths.append([(x, -RD / 2, 0.015), (x, RD / 2, 0.015)])

# Bottom Cross Wires
num_cross_wires = 7
for j in range(num_cross_wires):
    y = -RD / 2 + (j / (num_cross_wires - 1)) * RD
    rack_paths.append([(-RW / 2, y, 0.015), (RW / 2, y, 0.015)])

# Vertical Plate Tines (Rows of vertical wire prongs)
for row_x in [-0.14, 0.02, 0.16]:
    for tine_i in range(8):
        y_pos = -RD / 2 + 0.05 + tine_i * 0.05
        tine_h = 0.085
        rack_paths.append(
            [(row_x, y_pos, 0.015), (row_x, y_pos + 0.005, tine_h)]
        )

create_wire_structure(
    "Lower_Rack_Wire",
    rack_paths,
    radius=0.0028,
    material=mat_black_wire,
    parent=lower_rack_root,
)

# Rack Wheels (Small plastic rollers on sides)
wheel_mesh = bpy.data.meshes.new("Wheel_Mesh")
wheel_obj = bpy.data.objects.new("Rack_Wheels", wheel_mesh)
wheel_obj.parent = lower_rack_root
bpy.context.scene.collection.objects.link(wheel_obj)

bm = bmesh.new()
for wx in [-RW / 2 - 0.006, RW / 2 + 0.006]:
    for wy in [-RD / 3, RD / 3]:
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_triangles=False,
            segments=12,
            radius1=0.016,
            radius2=0.016,
            depth=0.008,
        )
        vs = bm.verts[-24:]
        # Rotate wheel to stand vertically
        bmesh.ops.rotate(
            bm,
            vec=vs,
            cent=(0, 0, 0),
            matrix=mathutils.Matrix.Rotation(math.radians(90), 4, "Y"),
        )
        bmesh.ops.translate(bm, vec=(wx, wy, 0.015), verts=vs)

bm.to_mesh(wheel_mesh)
bm.free()
wheel_obj.data.materials.append(mat_dark_plastic)


# --- UPPER DISH RACK (Inside top compartment) ---
upper_rack_root = bpy.data.objects.new("Upper_Rack_Root", None)
upper_rack_root.parent = root
upper_rack_root.location = (0, -0.02, HEIGHT * 0.56)
bpy.context.scene.collection.objects.link(upper_rack_root)

URW = 0.48
URD = 0.44
URH = 0.09

u_paths = []
# Outer Rim
u_paths.append(
    [
        (-URW / 2, -URD / 2, URH),
        (URW / 2, -URD / 2, URH),
        (URW / 2, URD / 2, URH),
        (-URW / 2, URD / 2, URH),
        (-URW / 2, -URD / 2, URH),
    ]
)
u_paths.append(
    [
        (-URW / 2, -URD / 2, 0.01),
        (URW / 2, -URD / 2, 0.01),
        (URW / 2, URD / 2, 0.01),
        (-URW / 2, URD / 2, 0.01),
        (-URW / 2, -URD / 2, 0.01),
    ]
)

# Corner verticals
for cx in [-URW / 2, URW / 2]:
    for cy in [-URD / 2, URD / 2]:
        u_paths.append([(cx, cy, 0.01), (cx, cy, URH)])

# Grid Wires
for i in range(9):
    x = -URW / 2 + (i / 8) * URW
    u_paths.append([(x, -URD / 2, 0.01), (x, URD / 2, 0.01)])
for j in range(6):
    y = -URD / 2 + (j / 5) * URD
    u_paths.append([(-URW / 2, y, 0.01), (URW / 2, y, 0.01)])

# Cup Shelves / Tines (Wavy side racks)
for side_x in [-URW / 2 + 0.06, URW / 2 - 0.06]:
    for k in range(5):
        y_pos = -URD / 2 + 0.06 + k * 0.07
        u_paths.append(
            [(side_x, y_pos, 0.01), (side_x + 0.02, y_pos, URH * 0.7)]
        )

create_wire_structure(
    "Upper_Rack_Wire",
    u_paths,
    radius=0.0025,
    material=mat_black_wire,
    parent=upper_rack_root,
)


# ==============================================================================
# 7. INTERIOR COMPONENTS (Spray Arms, Cutlery Basket, Dishes)
# ==============================================================================

# Bottom Rotating Spray Arm
spray_mesh = bpy.data.meshes.new("SprayArm_Mesh")
spray_obj = bpy.data.objects.new("Spray_Arm", spray_mesh)
spray_obj.parent = root
spray_obj.location = (0, -0.02, TOE_HEIGHT + 0.025)
bpy.context.scene.collection.objects.link(spray_obj)

bm = bmesh.new()
# Propeller Blade shape
bmesh.ops.create_cube(bm, size=1.0)
bmesh.ops.scale(bm, vec=(0.42, 0.04, 0.012), verts=bm.verts)
# Center hub cylinder
bmesh.ops.create_cone(
    bm,
    cap_ends=True,
    cap_triangles=False,
    segments=16,
    radius1=0.035,
    radius2=0.035,
    depth=0.025,
)
bm.to_mesh(spray_mesh)
bm.free()
spray_obj.data.materials.append(mat_dark_plastic)

# Cutlery Basket (In Lower Rack Front Right)
basket_mesh = bpy.data.meshes.new("Basket_Mesh")
basket_obj = bpy.data.objects.new("Cutlery_Basket", basket_mesh)
basket_obj.parent = lower_rack_root
basket_obj.location = (0.13, -RD / 2 + 0.07, 0.015)
bpy.context.scene.collection.objects.link(basket_obj)

bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
bmesh.ops.scale(bm, vec=(0.11, 0.18, 0.095), verts=bm.verts)
bmesh.ops.translate(bm, vec=(0, 0, 0.095 / 2), verts=bm.verts)
bm.to_mesh(basket_mesh)
bm.free()
basket_obj.data.materials.append(mat_dark_plastic)


# Loaded Dishes (Ceramic Plates in Lower Rack for Realism & Detail)
def add_plate(name, loc, rot_x):
    plate_mesh = bpy.data.meshes.new(name + "_Mesh")
    plate_obj = bpy.data.objects.new(name, plate_mesh)
    plate_obj.parent = lower_rack_root
    plate_obj.location = loc
    plate_obj.rotation_euler = (math.radians(rot_x), 0, 0)
    bpy.context.scene.collection.objects.link(plate_obj)

    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_triangles=False,
        segments=24,
        radius1=0.11,
        radius2=0.07,
        depth=0.018,
    )
    bm.to_mesh(plate_mesh)
    bm.free()
    plate_obj.data.materials.append(mat_plate_ceramic)

    for p in plate_obj.data.polygons:
        p.use_smooth = True


# Place a row of plates in lower rack tines
for idx in range(5):
    add_plate(
        f"Plate_{idx+1}",
        loc=(-0.14, -RD / 2 + 0.08 + idx * 0.055, 0.07),
        rot_x=15,
    )

# Glasses in Upper Rack
for g_idx, (gx, gy) in enumerate(
    [(-0.15, -0.1), (-0.15, 0.05), (0.15, -0.1), (0.15, 0.05)]
):
    glass_mesh = bpy.data.meshes.new(f"Glass_{g_idx}_Mesh")
    glass_obj = bpy.data.objects.new(f"Glass_{g_idx}", glass_mesh)
    glass_obj.parent = upper_rack_root
    glass_obj.location = (gx, gy, 0.06)
    # Upside down
    glass_obj.rotation_euler = (math.radians(180), 0, 0)
    bpy.context.scene.collection.objects.link(glass_obj)

    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_triangles=False,
        segments=16,
        radius1=0.038,
        radius2=0.03,
        depth=0.09,
    )
    bm.to_mesh(glass_mesh)
    bm.free()
    glass_obj.data.materials.append(mat_glass)

# ==============================================================================
# 8. ORIENTATION & SCENE SETUP
# ==============================================================================
# Rotate main root slightly for a clear dynamic three-quarter view preset
root.rotation_euler = (math.radians(5), math.radians(0), math.radians(-32))
import mathutils
