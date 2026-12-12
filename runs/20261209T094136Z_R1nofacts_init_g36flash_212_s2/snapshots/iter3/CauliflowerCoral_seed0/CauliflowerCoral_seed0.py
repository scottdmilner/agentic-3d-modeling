import math
import random
import bpy
import bmesh

# Clear default scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Set seed for reproducible organic structure
random.seed(101)

# Create Metaball container for continuous organic lobe fusion
mball_data = bpy.data.metaballs.new("CauliflowerCoralMeta")
mball_obj = bpy.data.objects.new("CauliflowerCoral", mball_data)
bpy.context.collection.objects.link(mball_obj)

# Fine resolution for seamless, crisp fusion of branching lobes
mball_data.resolution = 0.045
mball_data.render_resolution = 0.045
mball_data.threshold = 0.5

# Helper function to add continuous overlapping sphere chain along a path
def add_sphere_chain(start_pos, end_pos, start_r, end_r, num_steps=6):
    sx, sy, sz = start_pos
    ex, ey, ez = end_pos
    for s in range(num_steps):
        t = s / float(max(1, num_steps - 1))
        # Add slight organic wobble along the stem
        wobble_x = random.uniform(-0.02, 0.02) * math.sin(t * math.pi)
        wobble_y = random.uniform(-0.02, 0.02) * math.sin(t * math.pi)
        wobble_z = random.uniform(-0.01, 0.01)
        
        px = sx + (ex - sx) * t + wobble_x
        py = sy + (ey - sy) * t + wobble_y
        pz = sz + (ez - sz) * t + wobble_z
        
        r = start_r + (end_r - start_r) * t
        
        elem = mball_data.elements.new(type='BALL')
        elem.co = (px, py, pz)
        elem.radius = r

# 1. Base Core Trunk (Solid central mass ensuring all primary branches merge at base)
num_base_balls = 30
for i in range(num_base_balls):
    ang = (i / float(num_base_balls)) * 2.0 * math.pi
    rad = random.uniform(0.0, 0.75)
    bx = rad * math.cos(ang) * 1.2
    by = rad * math.sin(ang) * 0.95
    bz = random.uniform(0.05, 0.35) * (1.0 - (rad / 0.85)**2) + 0.1
    
    elem = mball_data.elements.new(type='BALL')
    elem.co = (bx, by, bz)
    elem.radius = random.uniform(0.25, 0.38)

# 2. Primary Branching Lobes radiating in a low, wide dome profile
num_primary_lobes = 54

for i in range(num_primary_lobes):
    # Fibonacci dome distribution for tight, uniform packing
    inclination = math.acos(1.0 - 0.75 * (i + 0.5) / num_primary_lobes)
    azimuth = i * 2.39996323  # Golden angle
    
    # Low and wide envelope (cauliflower mound shape)
    r_xy = 1.45 * math.sin(inclination)
    target_z = 0.92 * math.cos(inclination) + 0.12
    
    target_x = r_xy * math.cos(azimuth) * 1.15
    target_y = r_xy * math.sin(azimuth) * 0.95
    
    # Start branch inside the central core
    start_x = target_x * 0.25
    start_y = target_y * 0.25
    start_z = 0.18
    
    primary_start = (start_x, start_y, start_z)
    primary_end = (target_x, target_y, target_z)
    
    # Generate continuous primary stem
    add_sphere_chain(primary_start, primary_end, start_r=0.22, end_r=0.15, num_steps=7)
    
    # 3. Secondary Floret Lobes (Splitting near tip into 3-5 continuous sub-branches)
    num_florets = random.randint(3, 5)
    for f in range(num_florets):
        f_angle = (f / float(num_florets)) * 2.0 * math.pi + random.uniform(-0.25, 0.25)
        f_spread = random.uniform(0.12, 0.22)
        
        floret_end_x = target_x + math.cos(f_angle) * f_spread
        floret_end_y = target_y + math.sin(f_angle) * f_spread
        floret_end_z = target_z + random.uniform(0.04, 0.14)
        
        # Branch originates from 75% along primary branch path (guaranteed overlap)
        floret_start_x = start_x + (target_x - start_x) * 0.75
        floret_start_y = start_y + (target_y - start_y) * 0.75
        floret_start_z = start_z + (target_z - start_z) * 0.75
        
        floret_start = (floret_start_x, floret_start_y, floret_start_z)
        floret_end = (floret_end_x, floret_end_y, floret_end_z)
        
        add_sphere_chain(floret_start, floret_end, start_r=0.13, end_r=0.10, num_steps=5)
        
        # 4. Surface Polyp Knobs / Verrucae on floret tips (deeply overlapping)
        num_knobs = random.randint(2, 4)
        for k in range(num_knobs):
            k_ang = (k / float(num_knobs)) * 2.0 * math.pi + random.uniform(-0.3, 0.3)
            k_dist = random.uniform(0.04, 0.08)
            knob_x = floret_end_x + math.cos(k_ang) * k_dist
            knob_y = floret_end_y + math.sin(k_ang) * k_dist
            knob_z = floret_end_z + random.uniform(0.02, 0.06)
            
            knob_start = (floret_end_x, floret_end_y, floret_end_z)
            knob_end = (knob_x, knob_y, knob_z)
            
            add_sphere_chain(knob_start, knob_end, start_r=0.09, end_r=0.07, num_steps=3)

# Convert Metaball container to a unified Mesh object
bpy.context.view_layer.objects.active = mball_obj
mball_obj.select_set(True)
bpy.ops.object.convert(target='MESH')

coral_obj = bpy.context.active_object
coral_obj.name = "CauliflowerCoral"

# Ensure ZERO floating geometry: Remove any disconnected mesh islands using BMesh
bm = bmesh.new()
bm.from_mesh(coral_obj.data)

visited = set()
islands = []

for v in bm.verts:
    if v not in visited:
        island = []
        queue = [v]
        visited.add(v)
        while queue:
            curr = queue.pop()
            island.append(curr)
            for edge in curr.link_edges:
                other = edge.other_vert(curr)
                if other not in visited:
                    visited.add(other)
                    queue.append(other)
        islands.append(island)

# Keep only the main connected coral body
if len(islands) > 1:
    islands.sort(key=lambda isl: len(isl), reverse=True)
    verts_to_delete = []
    for isl in islands[1:]:
        verts_to_delete.extend(isl)
    bmesh.ops.delete(bm, geom=verts_to_delete, context='VERTS')

bm.to_mesh(coral_obj.data)
bm.free()
coral_obj.data.update()

# Ground the entire model precisely at Z=0
min_z = min(v.co.z for v in coral_obj.data.vertices)
for v in coral_obj.data.vertices:
    v.co.z -= min_z

# Enable Smooth Shading across all polygons
for poly in coral_obj.data.polygons:
    poly.use_smooth = True

# Add Macro Organic Displacement for lobe undulations
tex_macro = bpy.data.textures.new("CoralMacroNoise", type='CLOUDS')
tex_macro.noise_scale = 0.28
tex_macro.noise_depth = 3

mod_macro = coral_obj.modifiers.new(name="MacroDisplace", type='DISPLACE')
mod_macro.texture = tex_macro
mod_macro.strength = 0.032

# Add Granular Surface Displacement (fine tactile verrucae / polyp bumps)
tex_verrucae = bpy.data.textures.new("VerrucaeGranular", type='CLOUDS')
tex_verrucae.noise_scale = 0.018
tex_verrucae.noise_depth = 4

mod_verrucae = coral_obj.modifiers.new(name="VerrucaeDisplace", type='DISPLACE')
mod_verrucae.texture = tex_verrucae
mod_verrucae.strength = 0.016

# Add Subdivision Surface Modifier for smooth high-detail geometry
mod_subsurf = coral_obj.modifiers.new(name="Subsurface", type='SUBSURF')
mod_subsurf.levels = 1
mod_subsurf.render_levels = 2