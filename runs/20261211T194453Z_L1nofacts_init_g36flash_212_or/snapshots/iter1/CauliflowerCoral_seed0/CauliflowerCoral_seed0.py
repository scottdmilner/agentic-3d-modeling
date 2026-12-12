import math
import random
import bpy

# Clear default scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Set seed for reproducible organic structure
random.seed(101)

# Create Metaball container for organic lobe fusion
mball_data = bpy.data.metaballs.new("CauliflowerCoralMeta")
mball_obj = bpy.data.objects.new("CauliflowerCoral", mball_data)
bpy.context.collection.objects.link(mball_obj)

mball_data.resolution = 0.04
mball_data.render_resolution = 0.04

# 1. Solid Central Core & Foundation Plate (ensures zero disconnected/floating elements)
for r_step in [0.0, 0.2, 0.4, 0.65]:
    num_pts = 1 if r_step == 0 else int(r_step * 18)
    for i in range(num_pts):
        ang = i * (2.0 * math.pi / max(1, num_pts)) + random.uniform(-0.1, 0.1)
        dist = r_step + random.uniform(-0.04, 0.04)
        bx = dist * math.cos(ang) * 1.15
        by = dist * math.sin(ang) * 0.95
        bz = random.uniform(0.08, 0.22)
        elem = mball_data.elements.new(type='BALL')
        elem.co = (bx, by, bz)
        elem.radius = 0.32 + random.uniform(-0.02, 0.02)

# 2. Main Upward-Reaching Branching Lobes (Pocillopora structure)
num_primary_lobes = 38

for i in range(num_primary_lobes):
    # Fibonacci dome distribution for tight packing in low/wide envelope
    phi = i * 2.39996323  # Golden angle
    inclination = math.acos(1.0 - 0.76 * (i + 0.5) / num_primary_lobes)

    # Direction vectors scaling to a broad dome
    dir_x = math.sin(inclination) * math.cos(phi) * 1.25
    dir_y = math.sin(inclination) * math.sin(phi) * 1.02
    dir_z = math.cos(inclination) * 0.78 + 0.12

    branch_len = random.uniform(0.75, 1.05)
    start_pos = (dir_x * 0.12, dir_y * 0.12, 0.12)
    end_pos = (dir_x * branch_len, dir_y * branch_len, dir_z * branch_len + 0.05)

    # Step densely along each lobe path to ensure continuous, thick fusion
    steps = 12
    for s in range(steps):
        t = s / float(steps - 1)
        px = start_pos[0] + (end_pos[0] - start_pos[0]) * t
        py = start_pos[1] + (end_pos[1] - start_pos[1]) * t
        pz = start_pos[2] + (end_pos[2] - start_pos[2]) * t

        # Subtle organic waviness along stem
        px += math.sin(t * math.pi) * random.uniform(-0.025, 0.025)
        py += math.sin(t * math.pi) * random.uniform(-0.025, 0.025)

        # Thick, well-overlapping stem radii
        radius = 0.22 - 0.04 * t + random.uniform(-0.01, 0.01)

        elem = mball_data.elements.new(type='BALL')
        elem.co = (px, py, pz)
        elem.radius = radius

    # 3. Cauliflower Floret Sub-knobs (Cluster tips at ends of main lobes)
    num_florets = random.randint(3, 5)
    for f in range(num_florets):
        f_angle = (f / float(num_florets)) * 2.0 * math.pi + random.uniform(-0.25, 0.25)
        # Tight offset keeps florets firmly attached to main lobe tip
        f_dist = random.uniform(0.06, 0.11)

        fx = end_pos[0] + math.cos(f_angle) * f_dist
        fy = end_pos[1] + math.sin(f_angle) * f_dist
        fz = end_pos[2] + random.uniform(0.02, 0.08)

        floret_elem = mball_data.elements.new(type='BALL')
        floret_elem.co = (fx, fy, fz)
        floret_elem.radius = random.uniform(0.12, 0.15)

        # 4. Surface Verrucae Bumps (directly merged onto floret heads)
        num_verrucae = random.randint(2, 4)
        for v in range(num_verrucae):
            v_ang = random.uniform(0, 2.0 * math.pi)
            v_dist = random.uniform(0.035, 0.075)
            vx = fx + math.cos(v_ang) * v_dist
            vy = fy + math.sin(v_ang) * v_dist
            vz = fz + random.uniform(-0.01, 0.04)

            v_elem = mball_data.elements.new(type='BALL')
            v_elem.co = (vx, vy, vz)
            v_elem.radius = random.uniform(0.065, 0.088)

# Convert Metaball to Mesh object
bpy.context.view_layer.objects.active = mball_obj
mball_obj.select_set(True)
bpy.ops.object.convert(target='MESH')

coral_obj = bpy.context.active_object
coral_obj.name = "CauliflowerCoral"

# Ground object so base sits flush at Z=0
min_z = min(v.co.z for v in coral_obj.data.vertices)
for v in coral_obj.data.vertices:
    v.co.z -= min_z

# Enable Smooth Shading
for poly in coral_obj.data.polygons:
    poly.use_smooth = True

# Macro Organic Displacement (lobe undulating irregularities)
tex_macro = bpy.data.textures.new("CoralMacroNoise", type='CLOUDS')
tex_macro.noise_scale = 0.28
tex_macro.noise_depth = 3

mod_macro = coral_obj.modifiers.new(name="MacroDisplace", type='DISPLACE')
mod_macro.texture = tex_macro
mod_macro.strength = 0.035

# Granular Surface Displacement (verrucae / polyp bump texture)
tex_verrucae = bpy.data.textures.new("VerrucaeGranular", type='CLOUDS')
tex_verrucae.noise_scale = 0.022
tex_verrucae.noise_depth = 4

mod_verrucae = coral_obj.modifiers.new(name="VerrucaeDisplace", type='DISPLACE')
mod_verrucae.texture = tex_verrucae
mod_verrucae.strength = 0.016

# Subdivision Surface Modifier for smooth high-fidelity geometry
mod_subsurf = coral_obj.modifiers.new(name="Subsurface", type='SUBSURF')
mod_subsurf.levels = 1
mod_subsurf.render_levels = 2