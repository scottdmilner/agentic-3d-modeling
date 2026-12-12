import math
import bpy

# ----------------------------------------------------
# Clean Scene
# ----------------------------------------------------
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()

for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

# ----------------------------------------------------
# Material Helper Functions
# ----------------------------------------------------
def create_stone_metal_material():
    mat = bpy.data.materials.new(name="Stone_Gray_Metallic")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.22, 0.23, 0.25, 1.0)
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = 0.55
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = 0.38

        # Noise bump texture for stone grain
        tex_noise = nodes.new(type="ShaderNodeTexNoise")
        tex_noise.inputs["Scale"].default_value = 180.0

        bump = nodes.new(type="ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.06
        bump.inputs["Distance"].default_value = 0.01

        links.new(tex_noise.outputs["Factor"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def create_basic_material(name, color, metallic=0.0, roughness=0.5, emission=None):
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
                bsdf.inputs["Emission Strength"].default_value = 8.0
    return mat


# Create Materials
mat_body = create_stone_metal_material()
mat_dark = create_basic_material("Dark_Trim", (0.05, 0.05, 0.06, 1.0), metallic=0.3, roughness=0.4)
mat_glass = create_basic_material("Black_Glass", (0.01, 0.01, 0.015, 1.0), metallic=0.1, roughness=0.03)
mat_cast_iron = create_basic_material("Cast_Iron", (0.07, 0.07, 0.08, 1.0), metallic=0.2, roughness=0.75)
mat_chrome = create_basic_material("Chrome", (0.8, 0.82, 0.85, 1.0), metallic=0.95, roughness=0.1)
mat_brass = create_basic_material("Brass", (0.7, 0.5, 0.15, 1.0), metallic=0.85, roughness=0.25)
mat_screen = create_basic_material("Screen_BG", (0.005, 0.01, 0.01, 1.0), metallic=0.0, roughness=0.1)
mat_led = create_basic_material("LED_Cyan", (0.0, 0.95, 1.0, 1.0), metallic=0.0, roughness=0.1, emission=(0.0, 0.95, 1.0, 1.0))

# Root Collection Object
root = bpy.data.objects.new("Gas_Range", None)
bpy.context.collection.objects.link(root)

# Helper Primitive Functions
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

def add_cylinder(name, location, radius, depth, rotation=(0, 0, 0), vertices=32, material=None, parent=root):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, location=location, rotation=rotation, vertices=vertices)
    obj = bpy.context.active_object
    obj.name = name
    if material:
        obj.data.materials.append(material)
    if parent:
        obj.parent = parent
    return obj

# ----------------------------------------------------
# 1. Main Cabinet Body (Vertically Centered at Z ~ 0)
# ----------------------------------------------------
# Main cabinet body block: height 0.68, width 0.72, depth 0.58
body_main = add_box("Cabinet_Body", (0.0, 0.0, -0.10), (0.72, 0.58, 0.68), mat_body)
bevel_body = body_main.modifiers.new(name="Bevel", type="BEVEL")
bevel_body.width = 0.006
bevel_body.segments = 2

# Feet (4 corners)
foot_positions = [
    (-0.32, -0.24, -0.46),
    (0.32, -0.24, -0.46),
    (-0.32, 0.24, -0.46),
    (0.32, 0.24, -0.46),
]
for i, pos in enumerate(foot_positions):
    add_cylinder(f"Foot_{i+1}", pos, radius=0.022, depth=0.04, material=mat_dark)

# Kickplate (bottom front recess)
add_box("Kickplate", (0.0, -0.26, -0.45), (0.70, 0.05, 0.04), mat_dark)

# Side Trim Lines
add_box("Side_Trim_L", (-0.361, 0.0, -0.10), (0.002, 0.56, 0.66), mat_dark)
add_box("Side_Trim_R", (0.361, 0.0, -0.10), (0.002, 0.56, 0.66), mat_dark)

# ----------------------------------------------------
# 2. Lower Storage Drawer
# ----------------------------------------------------
add_box("Storage_Drawer", (0.0, -0.295, -0.38), (0.71, 0.025, 0.10), mat_body)
add_box("Drawer_Handle", (0.0, -0.31, -0.36), (0.22, 0.012, 0.01), mat_chrome)

# ----------------------------------------------------
# 3. Main Oven Compartment Door
# ----------------------------------------------------
oven_door = add_box("Oven_Door_Frame", (0.0, -0.30, -0.07), (0.71, 0.035, 0.48), mat_body)
bevel_door = oven_door.modifiers.new(name="Bevel", type="BEVEL")
bevel_door.width = 0.005
bevel_door.segments = 2

# Oven Window Glass
add_box("Oven_Glass_Window", (0.0, -0.318, -0.06), (0.50, 0.01, 0.32), mat_glass)
add_box("Oven_Glass_Chrome_Trim", (0.0, -0.32, -0.06), (0.515, 0.005, 0.335), mat_chrome)

# Horizontal Bar Handle
handle_z = 0.12
handle_y = -0.375
add_cylinder("Oven_Handle_Bar", (0.0, handle_y, handle_z), radius=0.013, depth=0.60, rotation=(0, math.pi / 2, 0), material=mat_chrome)
add_cylinder("Oven_Handle_Mount_L", (-0.24, -0.335, handle_z), radius=0.01, depth=0.065, rotation=(math.pi / 2, 0, 0), material=mat_chrome)
add_cylinder("Oven_Handle_Mount_R", (0.24, -0.335, handle_z), radius=0.01, depth=0.065, rotation=(math.pi / 2, 0, 0), material=mat_chrome)

# ----------------------------------------------------
# 4. Cooktop Surface & Burners
# ----------------------------------------------------
cooktop_z = 0.245

# Outer Rim Frame
add_box("Cooktop_Rim", (0.0, -0.005, cooktop_z), (0.725, 0.59, 0.025), mat_dark)

# Black Glass Surface
add_box("Cooktop_Glass", (0.0, -0.01, cooktop_z + 0.013), (0.68, 0.54, 0.008), mat_glass)

# 4 Burner Grid Positions
burner_positions = [
    ("FL", -0.18, -0.14, 1.1),
    ("FR", 0.18, -0.14, 0.85),
    ("BL", -0.18, 0.13, 1.0),
    ("BR", 0.18, 0.13, 1.0),
]

for tag, bx, by, scale in burner_positions:
    # Well inset
    add_cylinder(f"Burner_Well_{tag}", (bx, by, cooktop_z + 0.016), radius=0.088 * scale, depth=0.006, material=mat_dark)
    # Brass inner core
    add_cylinder(f"Burner_Brass_{tag}", (bx, by, cooktop_z + 0.023), radius=0.042 * scale, depth=0.014, material=mat_brass)
    # Slotted Crown
    add_cylinder(f"Burner_Crown_{tag}", (bx, by, cooktop_z + 0.030), radius=0.045 * scale, depth=0.005, material=mat_dark)
    # Cast Iron Top Cap
    add_cylinder(f"Burner_Cap_{tag}", (bx, by, cooktop_z + 0.034), radius=0.047 * scale, depth=0.004, material=mat_cast_iron)
    # Spark Igniter
    add_cylinder(f"Igniter_{tag}", (bx + 0.044 * scale, by, cooktop_z + 0.023), radius=0.003, depth=0.012, material=mat_chrome)

# ----------------------------------------------------
# 5. Cast Iron Gas Burner Grates (4 Grid Grates)
# ----------------------------------------------------
def build_grate(cx, cy, base_z, tag):
    parts = []
    # Outer frame square
    parts.append(add_box(f"Grate_L_{tag}", (cx - 0.145, cy, base_z + 0.01), (0.02, 0.25, 0.016), mat_cast_iron))
    parts.append(add_box(f"Grate_R_{tag}", (cx + 0.145, cy, base_z + 0.01), (0.02, 0.25, 0.016), mat_cast_iron))
    parts.append(add_box(f"Grate_F_{tag}", (cx, cy - 0.115, base_z + 0.01), (0.27, 0.02, 0.016), mat_cast_iron))
    parts.append(add_box(f"Grate_B_{tag}", (cx, cy + 0.115, base_z + 0.01), (0.27, 0.02, 0.016), mat_cast_iron))

    # Center Ring
    parts.append(add_cylinder(f"Grate_Ring_{tag}", (cx, cy, base_z + 0.008), radius=0.068, depth=0.012, material=mat_cast_iron))

    # Radiating Fingers
    for i in range(8):
        angle = i * (math.pi / 4.0)
        r_in, r_out = 0.026, (0.11 if i % 2 == 1 else 0.13)
        mid_r = (r_in + r_out) / 2.0
        fx = cx + math.cos(angle) * mid_r
        fy = cy + math.sin(angle) * mid_r
        finger = add_box(f"Grate_Finger_{i}_{tag}", (fx, fy, base_z + 0.012), (r_out - r_in, 0.011, 0.014), mat_cast_iron)
        finger.rotation_euler.z = angle
        parts.append(finger)

    # Join into single grate object
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    grate = bpy.context.active_object
    grate.name = f"Grate_{tag}"
    bv = grate.modifiers.new(name="Bevel", type="BEVEL")
    bv.width = 0.002
    bv.segments = 2
    grate.parent = root

build_grate(-0.18, -0.14, cooktop_z + 0.018, "FL")
build_grate(0.18, -0.14, cooktop_z + 0.018, "FR")
build_grate(-0.18, 0.13, cooktop_z + 0.018, "BL")
build_grate(0.18, 0.13, cooktop_z + 0.018, "BR")

# ----------------------------------------------------
# 6. Back Control Panel (Backsplash Console)
# ----------------------------------------------------
panel_z = 0.38
panel_y = 0.25

# Backsplash Main Housing
backsplash = add_box("Backsplash_Housing", (0.0, panel_y + 0.02, panel_z + 0.05), (0.725, 0.07, 0.20), mat_body)
backsplash.rotation_euler.x = -math.radians(7.0)

# Chrome Top Cap
add_box("Backsplash_Cap", (0.0, panel_y + 0.03, panel_z + 0.15), (0.728, 0.065, 0.012), mat_chrome)

# Control Panel Dark Face
add_box("Control_Face", (0.0, panel_y - 0.005, panel_z + 0.045), (0.70, 0.01, 0.17), mat_dark)

# 5 Round Knobs
knob_x_coords = [-0.26, -0.15, -0.04, 0.15, 0.26]
knob_names = ["Knob_FL", "Knob_BL", "Knob_Oven", "Knob_BR", "Knob_FR"]

for name, kx in zip(knob_names, knob_x_coords):
    ky = panel_y - 0.015
    kz = panel_z + 0.025
    rot = (math.radians(83.0), 0, 0)

    # Bezel
    add_cylinder(f"{name}_Bezel", (kx, ky, kz), radius=0.025, depth=0.006, rotation=rot, material=mat_chrome)
    # Main Dial
    add_cylinder(f"{name}_Dial", (kx, ky - 0.01, kz), radius=0.020, depth=0.02, rotation=rot, material=mat_dark)
    # Pointer Grip Ridge
    ridge = add_box(f"{name}_Ridge", (kx, ky - 0.021, kz), (0.005, 0.008, 0.038), mat_chrome)
    ridge.rotation_euler.x = math.radians(-7.0)

# ----------------------------------------------------
# 7. Digital Clock Display ("12:01")
# ----------------------------------------------------
display_x = 0.05
display_z = panel_z + 0.08
display_y = panel_y - 0.012

# Screen Glass & Frame
add_box("Display_Glass", (display_x, display_y, display_z), (0.13, 0.006, 0.055), mat_screen)
add_box("Display_Frame", (display_x, display_y + 0.002, display_z), (0.138, 0.004, 0.062), mat_chrome)

# 7-Segment Digit Builder
def build_led_digit(char, cx, cz, cy, scale=0.0065):
    w = scale
    t = scale * 0.22
    sy = t
    rot_x = math.radians(-7.0)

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
    }

    if char in char_map:
        for seg in char_map[char]:
            rx, rz, is_h = seg_defs[seg]
            sx = (w * 0.82) if is_h else t
            sz = t if is_h else (w * 0.82)
            seg_box = add_box(f"LED_{cx:.3f}_{seg}", (cx + rx, cy - 0.004, cz + rz), (sx * 2, sy, sz * 2), mat_led)
            seg_box.rotation_euler.x = rot_x
    elif char == ":":
        dot_s = t * 1.3
        d1 = add_box("LED_Colon_T", (cx, cy - 0.004, cz + w * 0.65), (dot_s, sy, dot_s), mat_led)
        d2 = add_box("LED_Colon_B", (cx, cy - 0.004, cz - w * 0.65), (dot_s, sy, dot_s), mat_led)
        d1.rotation_euler.x = rot_x
        d2.rotation_euler.x = rot_x

# Render "12:01"
build_led_digit("1", display_x - 0.040, display_z, display_y)
build_led_digit("2", display_x - 0.020, display_z, display_y)
build_led_digit(":", display_x, display_z, display_y)
build_led_digit("0", display_x + 0.020, display_z, display_y)
build_led_digit("1", display_x + 0.040, display_z, display_y)

# ----------------------------------------------------
# 8. Smooth Shading Setup
# ----------------------------------------------------
for obj in bpy.data.objects:
    if obj.type == "MESH":
        if any(k in obj.name for k in ["Foot", "Dial", "Bezel", "Cap", "Bar", "Well", "Grate_Ring"]):
            for poly in obj.data.polygons:
                poly.use_smooth = True