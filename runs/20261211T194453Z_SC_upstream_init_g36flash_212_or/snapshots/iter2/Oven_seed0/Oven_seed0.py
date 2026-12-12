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
# Material Helper
# ----------------------------------------------------
def create_material(name, color, metallic=0.0, roughness=0.5, emission=None, bump_noise=False):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    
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
                bsdf.inputs["Emission Strength"].default_value = 10.0
                
        if bump_noise:
            tex_noise = nodes.new(type="ShaderNodeTexNoise")
            tex_noise.inputs["Scale"].default_value = 220.0
            bump = nodes.new(type="ShaderNodeBump")
            bump.inputs["Strength"].default_value = 0.08
            bump.inputs["Distance"].default_value = 0.01
            links.new(tex_noise.outputs["Factor"], bump.inputs["Height"])
            links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
            
    return mat

# Darker, richer materials for realistic contrast
mat_body = create_material("Stone_Gray_Metallic", (0.05, 0.055, 0.06, 1.0), metallic=0.7, roughness=0.35, bump_noise=True)
mat_dark = create_material("Dark_Trim", (0.015, 0.015, 0.018, 1.0), metallic=0.2, roughness=0.5)
mat_glass = create_material("Black_Glass", (0.002, 0.002, 0.004, 1.0), metallic=0.1, roughness=0.02)
mat_cast_iron = create_material("Cast_Iron", (0.012, 0.012, 0.014, 1.0), metallic=0.15, roughness=0.8)
mat_chrome = create_material("Chrome", (0.85, 0.86, 0.88, 1.0), metallic=0.98, roughness=0.08)
mat_brass = create_material("Brass", (0.7, 0.48, 0.12, 1.0), metallic=0.9, roughness=0.2)
mat_screen = create_material("Screen_BG", (0.002, 0.005, 0.005, 1.0), metallic=0.0, roughness=0.1)
mat_led = create_material("LED_Cyan", (0.0, 0.95, 1.0, 1.0), metallic=0.0, roughness=0.1, emission=(0.0, 0.95, 1.0, 1.0))

# Root Collection Object
root = bpy.data.objects.new("Gas_Range", None)
bpy.context.collection.objects.link(root)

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
# 1. Main Cabinet Body & Base
# ----------------------------------------------------
# Main cabinet block
body_main = add_box("Cabinet_Body", (0.0, 0.0, -0.05), (0.74, 0.60, 0.62), mat_body)
bv_body = body_main.modifiers.new(name="Bevel", type="BEVEL")
bv_body.width = 0.006
bv_body.segments = 2

# Feet (4 corners)
foot_positions = [
    (-0.33, -0.26, -0.38),
    (0.33, -0.26, -0.38),
    (-0.33, 0.26, -0.38),
    (0.33, 0.26, -0.38),
]
for i, pos in enumerate(foot_positions):
    add_cylinder(f"Foot_{i+1}", pos, radius=0.025, depth=0.04, material=mat_dark)

# Kickplate (bottom front recess)
add_box("Kickplate", (0.0, -0.27, -0.37), (0.71, 0.04, 0.04), mat_dark)

# Side Accents / Trim
add_box("Side_Trim_L", (-0.371, 0.0, -0.05), (0.002, 0.58, 0.60), mat_dark)
add_box("Side_Trim_R", (0.371, 0.0, -0.05), (0.002, 0.58, 0.60), mat_dark)

# ----------------------------------------------------
# 2. Lower Storage Drawer
# ----------------------------------------------------
add_box("Storage_Drawer", (0.0, -0.305, -0.30), (0.72, 0.02, 0.10), mat_body)
add_box("Drawer_Handle", (0.0, -0.32, -0.28), (0.24, 0.012, 0.012), mat_chrome)

# ----------------------------------------------------
# 3. Main Oven Compartment Door
# ----------------------------------------------------
oven_door = add_box("Oven_Door_Frame", (0.0, -0.305, -0.02), (0.72, 0.03, 0.42), mat_body)
bv_door = oven_door.modifiers.new(name="Bevel", type="BEVEL")
bv_door.width = 0.005
bv_door.segments = 2

# Oven Window Glass & Trim
add_box("Oven_Glass_Window", (0.0, -0.322, -0.01), (0.52, 0.008, 0.28), mat_glass)
add_box("Oven_Glass_Chrome_Trim", (0.0, -0.324, -0.01), (0.535, 0.004, 0.295), mat_chrome)

# Horizontal Bar Handle
handle_z = 0.15
handle_y = -0.38
add_cylinder("Oven_Handle_Bar", (0.0, handle_y, handle_z), radius=0.014, depth=0.62, rotation=(0, math.pi / 2, 0), material=mat_chrome)
add_cylinder("Oven_Handle_Mount_L", (-0.25, -0.34, handle_z), radius=0.011, depth=0.06, rotation=(math.pi / 2, 0, 0), material=mat_chrome)
add_cylinder("Oven_Handle_Mount_R", (0.25, -0.34, handle_z), radius=0.011, depth=0.06, rotation=(math.pi / 2, 0, 0), material=mat_chrome)

# ----------------------------------------------------
# 4. Cooktop Surface & Burners
# ----------------------------------------------------
cooktop_z = 0.26

# Outer Rim Frame & Black Glass Surface
add_box("Cooktop_Rim", (0.0, -0.005, cooktop_z), (0.74, 0.60, 0.025), mat_dark)
add_box("Cooktop_Glass", (0.0, -0.01, cooktop_z + 0.013), (0.70, 0.55, 0.008), mat_glass)

# 4 Burners Grid Positions
burner_positions = [
    ("FL", -0.19, -0.14, 1.1),
    ("FR", 0.19, -0.14, 0.85),
    ("BL", -0.19, 0.13, 1.0),
    ("BR", 0.19, 0.13, 1.0),
]

for tag, bx, by, scale in burner_positions:
    add_cylinder(f"Burner_Well_{tag}", (bx, by, cooktop_z + 0.016), radius=0.088 * scale, depth=0.006, material=mat_dark)
    add_cylinder(f"Burner_Brass_{tag}", (bx, by, cooktop_z + 0.023), radius=0.042 * scale, depth=0.014, material=mat_brass)
    add_cylinder(f"Burner_Crown_{tag}", (bx, by, cooktop_z + 0.030), radius=0.045 * scale, depth=0.005, material=mat_dark)
    add_cylinder(f"Burner_Cap_{tag}", (bx, by, cooktop_z + 0.034), radius=0.047 * scale, depth=0.004, material=mat_cast_iron)
    add_cylinder(f"Igniter_{tag}", (bx + 0.044 * scale, by, cooktop_z + 0.023), radius=0.003, depth=0.012, material=mat_chrome)

# ----------------------------------------------------
# 5. Cast Iron Gas Burner Grates (4 Grid Grates)
# ----------------------------------------------------
def build_grate(cx, cy, base_z, tag):
    # Outer frame square
    add_box(f"Grate_L_{tag}", (cx - 0.145, cy, base_z + 0.01), (0.02, 0.25, 0.018), mat_cast_iron)
    add_box(f"Grate_R_{tag}", (cx + 0.145, cy, base_z + 0.01), (0.02, 0.25, 0.018), mat_cast_iron)
    add_box(f"Grate_F_{tag}", (cx, cy - 0.115, base_z + 0.01), (0.27, 0.02, 0.018), mat_cast_iron)
    add_box(f"Grate_B_{tag}", (cx, cy + 0.115, base_z + 0.01), (0.27, 0.02, 0.018), mat_cast_iron)

    # Center Ring
    add_cylinder(f"Grate_Ring_{tag}", (cx, cy, base_z + 0.008), radius=0.068, depth=0.014, material=mat_cast_iron)

    # Radiating Fingers
    for i in range(8):
        angle = i * (math.pi / 4.0)
        r_in, r_out = 0.026, (0.11 if i % 2 == 1 else 0.13)
        mid_r = (r_in + r_out) / 2.0
        fx = cx + math.cos(angle) * mid_r
        fy = cy + math.sin(angle) * mid_r
        finger = add_box(f"Grate_Finger_{i}_{tag}", (fx, fy, base_z + 0.012), (r_out - r_in, 0.012, 0.016), mat_cast_iron)
        finger.rotation_euler.z = angle

grate_z = cooktop_z + 0.018
build_grate(-0.19, -0.14, grate_z, "FL")
build_grate(0.19, -0.14, grate_z, "FR")
build_grate(-0.19, 0.13, grate_z, "BL")
build_grate(0.19, 0.13, grate_z, "BR")

# ----------------------------------------------------
# 6. Back Control Panel (Solidly attached at rear)
# ----------------------------------------------------
# Backsplash Main Housing attached solidly to cabinet top back
backsplash_center_z = 0.38
backsplash_y = 0.265

backsplash = add_box("Backsplash_Housing", (0.0, backsplash_y, backsplash_center_z), (0.74, 0.07, 0.22), mat_body)

# Chrome Top Cap
add_box("Backsplash_Cap", (0.0, backsplash_y, backsplash_center_z + 0.11), (0.742, 0.072, 0.012), mat_chrome)

# Control Panel Front Faceplate
panel_face_y = backsplash_y - 0.036
add_box("Control_Face", (0.0, panel_face_y, backsplash_center_z), (0.71, 0.005, 0.19), mat_dark)

# 5 Round Control Knobs
knob_x_coords = [-0.27, -0.16, -0.05, 0.16, 0.27]
knob_names = ["Knob_FL", "Knob_BL", "Knob_Oven", "Knob_BR", "Knob_FR"]

for name, kx in zip(knob_names, knob_x_coords):
    ky = panel_face_y - 0.012
    kz = backsplash_center_z - 0.02
    rot = (math.pi / 2, 0, 0)

    # Bezel & Dial
    add_cylinder(f"{name}_Bezel", (kx, ky, kz), radius=0.026, depth=0.008, rotation=rot, material=mat_chrome)
    add_cylinder(f"{name}_Dial", (kx, ky - 0.01, kz), radius=0.021, depth=0.02, rotation=rot, material=mat_dark)
    # Pointer Ridge
    ridge = add_box(f"{name}_Ridge", (kx, ky - 0.021, kz), (0.005, 0.008, 0.038), mat_chrome)

# ----------------------------------------------------
# 7. Digital Clock Display ("12:01")
# ----------------------------------------------------
display_x = 0.05
display_z = backsplash_center_z + 0.045
display_y = panel_face_y - 0.006

# Screen Glass & Frame
add_box("Display_Glass", (display_x, display_y, display_z), (0.13, 0.006, 0.055), mat_screen)
add_box("Display_Frame", (display_x, display_y + 0.002, display_z), (0.138, 0.004, 0.062), mat_chrome)

def build_led_digit(char, cx, cz, cy, scale=0.0065):
    w = scale
    t = scale * 0.22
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
    }

    if char in char_map:
        for seg in char_map[char]:
            rx, rz, is_h = seg_defs[seg]
            sx = (w * 0.82) if is_h else t
            sz = t if is_h else (w * 0.82)
            add_box(f"LED_{cx:.3f}_{seg}", (cx + rx, cy - 0.004, cz + rz), (sx * 2, sy, sz * 2), mat_led)
    elif char == ":":
        dot_s = t * 1.3
        add_box("LED_Colon_T", (cx, cy - 0.004, cz + w * 0.65), (dot_s, sy, dot_s), mat_led)
        add_box("LED_Colon_B", (cx, cy - 0.004, cz - w * 0.65), (dot_s, sy, dot_s), mat_led)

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