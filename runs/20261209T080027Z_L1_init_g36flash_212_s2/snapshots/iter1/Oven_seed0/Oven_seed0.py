import math
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

# Clean scene
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()

for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)


# Material Helper (Blender 5.0 / 4.0+ compatible)
def create_material(name, color, metallic=0.0, roughness=0.5, emission=None):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = metallic
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = roughness
        if emission:
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = emission
            elif "Emission" in bsdf.inputs:
                bsdf.inputs["Emission"].default_value = emission
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = 6.0
    return mat


# Create Range Materials
mat_body = create_material(
    "Body_StoneGray", (0.20, 0.21, 0.23, 1.0), metallic=0.65, roughness=0.38
)
mat_dark_metal = create_material(
    "Dark_Trim", (0.07, 0.08, 0.09, 1.0), metallic=0.4, roughness=0.3
)
mat_glass = create_material(
    "Black_Glass", (0.015, 0.015, 0.02, 1.0), metallic=0.1, roughness=0.04
)
mat_cast_iron = create_material(
    "Cast_Iron", (0.06, 0.06, 0.07, 1.0), metallic=0.15, roughness=0.7
)
mat_chrome = create_material(
    "Chrome_Stainless", (0.82, 0.84, 0.87, 1.0), metallic=0.95, roughness=0.12
)
mat_brass = create_material(
    "Burner_Brass", (0.72, 0.52, 0.18, 1.0), metallic=0.85, roughness=0.25
)
mat_screen_bg = create_material(
    "Display_Screen", (0.01, 0.015, 0.015, 1.0), metallic=0.0, roughness=0.1
)
mat_led = create_material(
    "LED_Cyan",
    (0.0, 0.9, 1.0, 1.0),
    metallic=0.0,
    roughness=0.1,
    emission=(0.0, 0.9, 1.0, 1.0),
)

# Root Object
root = bpy.data.objects.new("Gas_Kitchen_Range", None)
bpy.context.collection.objects.link(root)


# Geometry Helpers
def add_box(name, location, size, material=None, parent=root):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    if material:
        obj.data.materials.append(material)
    if parent:
        obj.parent = parent
    return obj


def add_cylinder(
    name,
    location,
    radius,
    depth,
    rotation=(0, 0, 0),
    vertices=32,
    material=None,
    parent=root,
):
    bpy.ops.mesh.primitive_cylinder_add(
        radius=radius,
        depth=depth,
        location=location,
        rotation=rotation,
        vertices=vertices,
    )
    obj = bpy.context.active_object
    obj.name = name
    if material:
        obj.data.materials.append(material)
    if parent:
        obj.parent = parent
    return obj


# ----------------------------------------------------
# 1. Main Cabinet Body & Base
# ----------------------------------------------------
# Base Shell
body_main = add_box(
    "Cabinet_Body", (0.0, 0.0, 0.46), (0.76, 0.62, 0.84), mat_body
)
bevel_body = body_main.modifiers.new(name="Bevel", type="BEVEL")
bevel_body.width = 0.008
bevel_body.segments = 3

# Kickplate (bottom front recess)
add_box("Kickplate", (0.0, -0.28, 0.02), (0.74, 0.06, 0.04), mat_dark_metal)

# Adjustable Feet (4 corners)
foot_positions = [
    (-0.34, -0.26, 0.02),
    (0.34, -0.26, 0.02),
    (-0.34, 0.26, 0.02),
    (0.34, 0.26, 0.02),
]
for i, pos in enumerate(foot_positions):
    add_cylinder(
        f"Foot_{i+1}", pos, radius=0.025, depth=0.04, material=mat_dark_metal
    )

# Side panel decorative seam grooves
add_box(
    "Side_Seam_L",
    (-0.381, 0.0, 0.46),
    (0.002, 0.58, 0.80),
    mat_dark_metal,
)
add_box(
    "Side_Seam_R",
    (0.381, 0.0, 0.46),
    (0.002, 0.58, 0.80),
    mat_dark_metal,
)


# ----------------------------------------------------
# 2. Lower Storage Drawer
# ----------------------------------------------------
add_box("Storage_Drawer", (0.0, -0.315, 0.085), (0.75, 0.03, 0.07), mat_body)
add_box(
    "Drawer_Handle_Lip",
    (0.0, -0.328, 0.11),
    (0.24, 0.015, 0.01),
    mat_chrome,
)


# ----------------------------------------------------
# 3. Main Oven Compartment & Door
# ----------------------------------------------------
# Oven Door Outer Frame
oven_door = add_box(
    "Oven_Door_Frame", (0.0, -0.325, 0.44), (0.75, 0.04, 0.60), mat_body
)
bevel_door = oven_door.modifiers.new(name="Bevel", type="BEVEL")
bevel_door.width = 0.006
bevel_door.segments = 2

# Door Glass Window Inset
add_box(
    "Oven_Door_Glass",
    (0.0, -0.342, 0.46),
    (0.54, 0.012, 0.38),
    mat_glass,
)
add_box(
    "Oven_Glass_Chrome_Trim",
    (0.0, -0.344, 0.46),
    (0.555, 0.006, 0.395),
    mat_chrome,
)

# Horizontal Tubular Door Handle
handle_z = 0.69
handle_y = -0.405
# Main horizontal bar
handle_bar = add_cylinder(
    "Door_Handle_Bar",
    (0.0, handle_y, handle_z),
    radius=0.014,
    depth=0.64,
    rotation=(0, math.pi / 2, 0),
    material=mat_chrome,
)

# Handle Stanchion Mounts (Left and Right)
add_cylinder(
    "Door_Handle_Mount_L",
    (-0.26, -0.365, handle_z),
    radius=0.012,
    depth=0.07,
    rotation=(math.pi / 2, 0, 0),
    material=mat_chrome,
)
add_cylinder(
    "Door_Handle_Mount_R",
    (0.26, -0.365, handle_z),
    radius=0.012,
    depth=0.07,
    rotation=(math.pi / 2, 0, 0),
    material=mat_chrome,
)


# ----------------------------------------------------
# 4. Cooktop Surface & Gas Burners
# ----------------------------------------------------
# Perimeter Frame Rim
add_box(
    "Cooktop_Rim", (0.0, -0.005, 0.89), (0.762, 0.63, 0.03), mat_dark_metal
)

# Black Glass Cooktop Surface
add_box(
    "Cooktop_Glass_Surface",
    (0.0, -0.01, 0.902),
    (0.72, 0.57, 0.01),
    mat_glass,
)

# 4 Burner Locations (FL, FR, BL, BR)
burner_configs = [
    {"name": "FL_Power", "pos": (-0.20, -0.16), "scale": 1.15},
    {"name": "FR_Simmer", "pos": (0.20, -0.16), "scale": 0.85},
    {"name": "BL_Standard", "pos": (-0.20, 0.15), "scale": 1.00},
    {"name": "BR_Standard", "pos": (0.20, 0.15), "scale": 1.00},
]

for b in burner_configs:
    bx, by = b["pos"]
    s = b["scale"]

    # Recessed Cooktop Basin Well
    add_cylinder(
        f"Burner_Well_{b['name']}",
        (bx, by, 0.905),
        radius=0.095 * s,
        depth=0.008,
        material=mat_dark_metal,
    )

    # Brass Burner Core / Rings
    add_cylinder(
        f"Burner_Brass_Base_{b['name']}",
        (bx, by, 0.915),
        radius=0.045 * s,
        depth=0.016,
        material=mat_brass,
    )

    # Slotted Burner Crown Rim
    add_cylinder(
        f"Burner_Crown_{b['name']}",
        (bx, by, 0.923),
        radius=0.048 * s,
        depth=0.006,
        material=mat_dark_metal,
    )

    # Cast Iron Top Cap
    add_cylinder(
        f"Burner_Cap_{b['name']}",
        (bx, by, 0.928),
        radius=0.050 * s,
        depth=0.005,
        material=mat_cast_iron,
    )

    # Spark Igniter Pin
    add_cylinder(
        f"Igniter_{b['name']}",
        (bx + 0.048 * s, by, 0.915),
        radius=0.0035,
        depth=0.014,
        material=mat_chrome,
    )


# ----------------------------------------------------
# 5. Heavy Cast Iron Gas Burner Grates
# ----------------------------------------------------
def build_burner_grate(center_x, center_y, base_z, name_tag):
    grate_parts = []

    # Outer Square Frame Bars
    grate_parts.append(
        add_box(
            f"Grate_Outer_L_{name_tag}",
            (center_x - 0.155, center_y, base_z + 0.012),
            (0.022, 0.27, 0.018),
            mat_cast_iron,
        )
    )
    grate_parts.append(
        add_box(
            f"Grate_Outer_R_{name_tag}",
            (center_x + 0.155, center_y, base_z + 0.012),
            (0.022, 0.27, 0.018),
            mat_cast_iron,
        )
    )
    grate_parts.append(
        add_box(
            f"Grate_Outer_F_{name_tag}",
            (center_x, center_y - 0.124, base_z + 0.012),
            (0.288, 0.022, 0.018),
            mat_cast_iron,
        )
    )
    grate_parts.append(
        add_box(
            f"Grate_Outer_B_{name_tag}",
            (center_x, center_y + 0.124, base_z + 0.012),
            (0.288, 0.022, 0.018),
            mat_cast_iron,
        )
    )

    # Central Cast Iron Support Ring
    ring = add_cylinder(
        f"Grate_Ring_{name_tag}",
        (center_x, center_y, base_z + 0.010),
        radius=0.072,
        depth=0.014,
        material=mat_cast_iron,
    )
    grate_parts.append(ring)

    # 8 Radiating Support Fingers
    for i in range(8):
        angle = i * (math.pi / 4.0)
        r_in = 0.028
        r_out = 0.115 if (i % 2 == 1) else 0.138
        length = r_out - r_in
        mid_r = (r_in + r_out) / 2.0

        fx = center_x + math.cos(angle) * mid_r
        fy = center_y + math.sin(angle) * mid_r
        fz = base_z + 0.014

        finger = add_box(
            f"Grate_Finger_{i}_{name_tag}",
            (fx, fy, fz),
            (length, 0.012, 0.016),
            mat_cast_iron,
        )
        finger.rotation_euler.z = angle
        grate_parts.append(finger)

    # Join Grate Parts into single cohesive object
    bpy.ops.object.select_all(action="DESELECT")
    for part in grate_parts:
        part.select_set(True)
    bpy.context.view_layer.objects.active = grate_parts[0]
    bpy.ops.object.join()

    grate_obj = bpy.context.active_object
    grate_obj.name = f"Grate_{name_tag}"

    bevel = grate_obj.modifiers.new(name="Bevel", type="BEVEL")
    bevel.width = 0.0025
    bevel.segments = 2

    grate_obj.parent = root
    return grate_obj


# Create 4 Grates (Left & Right continuous pairs)
build_burner_grate(-0.19, -0.15, 0.908, "FL")
build_burner_grate(0.19, -0.15, 0.908, "FR")
build_burner_grate(-0.19, 0.15, 0.908, "BL")
build_burner_grate(0.19, 0.15, 0.908, "BR")


# ----------------------------------------------------
# 6. Back Control Panel (Backsplash Console)
# ----------------------------------------------------
# Main Backsplash Housing (Angled Console)
backsplash = add_box(
    "Backsplash_Housing", (0.0, 0.275, 1.03), (0.76, 0.08, 0.22), mat_body
)
backsplash.rotation_euler.x = -math.radians(8.0)

bevel_bs = backsplash.modifiers.new(name="Bevel", type="BEVEL")
bevel_bs.width = 0.006
bevel_bs.segments = 2

# Stainless Top Cap Rim
add_box(
    "Backsplash_Top_Cap",
    (0.0, 0.285, 1.135),
    (0.762, 0.075, 0.015),
    mat_chrome,
)

# Control Panel Face Inset
add_box(
    "Control_Panel_Face",
    (0.0, 0.245, 1.025),
    (0.73, 0.01, 0.19),
    mat_dark_metal,
)


# Control Knobs (5 Round Knobs along console)
knob_x_positions = [-0.28, -0.17, -0.06, 0.17, 0.28]
knob_names = [
    "Knob_Burner_FL",
    "Knob_Burner_BL",
    "Knob_Oven_Temp",
    "Knob_Burner_BR",
    "Knob_Burner_FR",
]

for name, kx in zip(knob_names, knob_x_positions):
    ky = 0.235
    kz = 1.00
    rot = (math.radians(82.0), 0, 0)

    # Chrome Bezel Ring
    add_cylinder(
        f"{name}_Bezel",
        (kx, ky, kz),
        radius=0.027,
        depth=0.008,
        rotation=rot,
        material=mat_chrome,
    )

    # Main Dial Body
    add_cylinder(
        f"{name}_Dial",
        (kx, ky - 0.012, kz),
        radius=0.022,
        depth=0.024,
        rotation=rot,
        material=mat_dark_metal,
    )

    # Raised Ridge / Pointer Grip
    ridge = add_box(
        f"{name}_Ridge",
        (kx, ky - 0.024, kz),
        (0.006, 0.01, 0.042),
        mat_chrome,
    )
    ridge.rotation_euler.x = math.radians(-8.0)

    # Indicator Tick Dot
    add_cylinder(
        f"{name}_Tick",
        (kx, ky + 0.002, kz + 0.032),
        radius=0.002,
        depth=0.004,
        rotation=rot,
        material=mat_chrome,
    )


# ----------------------------------------------------
# 7. Digital Clock Display ("12:01")
# ----------------------------------------------------
display_center_x = 0.0
display_center_z = 1.065
display_y = 0.236

# Screen Background & Chrome Frame
add_box(
    "Display_Screen_BG",
    (display_center_x, display_y, display_center_z),
    (0.14, 0.008, 0.065),
    mat_screen_bg,
)
add_box(
    "Display_Screen_Frame",
    (display_center_x, display_y - 0.001, display_center_z),
    (0.148, 0.004, 0.073),
    mat_chrome,
)


# Procedural 7-Segment LED Digit Builder
def build_7segment_char(char, cx, cz, cy, scale=0.0075, parent=root):
    w = scale  # segment half-length
    t = scale * 0.24  # segment thickness
    sy = t

    seg_defs = {
        "a": (0, 2 * w, True),
        "b": (w, w, False),
        "c": (w, -w, False),
        "d": (0, -2 * w, True),
        "e": (-w, -w, False),
        "f": (-w, w, False),
        "g": (0, 0, True),
    }

    char_map = {
        "0": ["a", "b", "c", "d", "e", "f"],
        "1": ["b", "c"],
        "2": ["a", "b", "g", "e", "d"],
        "3": ["a", "b", "c", "d", "g"],
    }

    if char in char_map:
        for seg_id in char_map[char]:
            rx, rz, is_h = seg_defs[seg_id]
            sx = (w * 0.85) if is_h else t
            sz = t if is_h else (w * 0.85)

            seg_box = add_box(
                f"LED_{cx:.3f}_{seg_id}",
                (cx + rx, cy - 0.005, cz + rz),
                (sx * 2, sy, sz * 2),
                mat_led,
                parent,
            )
            seg_box.rotation_euler.x = math.radians(-8.0)
    elif char == ":":
        dot_sz = t * 1.4
        d1 = add_box(
            "LED_Colon_Top",
            (cx, cy - 0.005, cz + w * 0.7),
            (dot_sz, sy, dot_sz),
            mat_led,
            parent,
        )
        d2 = add_box(
            "LED_Colon_Bot",
            (cx, cy - 0.005, cz - w * 0.7),
            (dot_sz, sy, dot_sz),
            mat_led,
            parent,
        )
        d1.rotation_euler.x = math.radians(-8.0)
        d2.rotation_euler.x = math.radians(-8.0)


# Render "12:01" on screen
build_7segment_char("1", -0.042, display_center_z, display_y)
build_7segment_char("2", -0.020, display_center_z, display_y)
build_7segment_char(":", 0.000, display_center_z, display_y)
build_7segment_char("0", 0.020, display_center_z, display_y)
build_7segment_char("1", 0.042, display_center_z, display_y)

# Status Indicator Dots next to clock
add_cylinder(
    "Status_LED_Bake",
    (-0.058, display_y - 0.004, display_center_z - 0.022),
    radius=0.002,
    depth=0.003,
    rotation=(math.radians(82.0), 0, 0),
    material=mat_led,
)
add_cylinder(
    "Status_LED_Timer",
    (0.058, display_y - 0.004, display_center_z - 0.022),
    radius=0.002,
    depth=0.003,
    rotation=(math.radians(82.0), 0, 0),
    material=mat_led,
)


# ----------------------------------------------------
# 8. Final Shading Setup
# ----------------------------------------------------
for obj in bpy.data.objects:
    if obj.type == "MESH":
        # Smooth shading for smooth curve objects
        if any(
            k in obj.name for k in ["Foot", "Dial", "Bevel", "Cap", "Bar", "Well"]
        ):
            for poly in obj.data.polygons:
                poly.use_smooth = True
