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

# Create Metaball container for organic lobe fusion
mball_data = bpy.data.metaballs.new("CauliflowerCoralMeta")
mball_obj = bpy.data.objects.new("CauliflowerCoral", mball_data)
bpy.context.collection.objects.link(mball_obj)

mball_data.resolution = 0.04
mball_data.render_resolution = 0.035

# 1. Base Core: Solid central mass around origin to anchor all branching lobes
for _ in range(25):
    rx = random.uniform(-0.35, 0.35)
    ry = random.uniform(-0.30, 0.30)
    rz = random.uniform(0.05, 0.25)
    elem = mball_data.elements.new(type='BALL')
    elem.co = (rx, ry, rz)
    elem.radius = random.uniform(0.25, 0.35)

# Helper function to place a continuous overlapping sequence of metaballs
def add_metaball_chain(mball_data, start_pos, end_pos, radius_start, radius_end, steps=10, curve_lift=0.0):
    chain_elems = []
    for s in range(steps):
        t = s / float(steps - 1) if steps > 1 else 0.5
        arc = math.sin(t * math.pi) * curve_lift
        px = start_pos[0] + (end_pos[0] - start_pos[0]) * t
        py = start_pos[1] + (end_pos[1] - start_pos[1]) * t
        pz = start_pos[2] + (end_pos[2] - start_pos[2]) * t + arc

        r = radius_start + (radius_end - radius_start) * t
        elem = mball_data.elements.new(type='BALL')
        elem.co = (px, py, pz)
        elem.radius = r
        chain_elems.append((px, py, pz, r))
    return chain_elems

# 2. Main Branching Lobes (Radiating outward and upward in defined rings)
# Ring definitions: (count, min_elevation_deg, max_elevation_deg, reach_xy, reach_z)
rings = [
    (5, 65, 80, 0.55, 0.95),  # Top inner lobes
    (7, 40, 60, 0.90, 0.70),  # Mid elevation lobes
    (6, 20, 35, 1.25, 0.40),  # Low outer lobes
]

for ring_idx, (num_lobes, min_elev, max_elev, reach_xy, reach_z) in enumerate(rings):
    angle_step = (2.0 * math.pi) / num_lobes
    angle_offset = ring_idx * 0.4  # Stagger angles between rings

    for i in range(num_lobes):
        theta = i * angle_step + angle_offset + random.uniform(-0.1, 0.1)
        elev_rad = math.radians(random.uniform(min_elev, max_elev))

        # Destination for the main lobe tip region
        target_x = math.cos(theta) * reach_xy * 1.10
        target_y = math.sin(theta) * reach_xy * 0.90  # Slightly oval cross section
        target_z = math.sin(elev_rad) * reach_z + 0.15

        start_x = math.cos(theta) * 0.18
        start_y = math.sin(theta) * 0.18
        start_z = 0.12

        # Split point where main lobe branches into floret clusters (at 60% length)
        split_x = start_x + (target_x - start_x) * 0.60
        split_y = start_y + (target_y - start_y) * 0.60
        split_z = start_z + (target_z - start_z) * 0.60

        # Primary Lobe Stem (Thick trunk extending from core)
        add_metaball_chain(
            mball_data,
            (start_x, start_y, start_z),
            (split_x, split_y, split_z),
            radius_start=0.20,
            radius_end=0.15,
            steps=10,
            curve_lift=0.04
        )

        # 3. Sub-lobes / Floret Clusters (Secondary branching extending outward)
        num_sub_branches = 3
        for k in range(num_sub_branches):
            # Fan out laterally relative to main theta angle
            fan_angle = theta + (k - 1) * 0.32 + random.uniform(-0.06, 0.06)
            sub_reach_xy = reach_xy * random.uniform(0.95, 1.12)

            sub_target_x = math.cos(fan_angle) * sub_reach_xy * 1.10
            sub_target_y = math.sin(fan_angle) * sub_reach_xy * 0.90
            sub_target_z = target_z + random.uniform(-0.05, 0.08)

            sub_chain = add_metaball_chain(
                mball_data,
                (split_x, split_y, split_z),
                (sub_target_x, sub_target_y, sub_target_z),
                radius_start=0.14,
                radius_end=0.10,
                steps=8,
                curve_lift=0.02
            )

            # 4. Dense Verrucae / Polyp Knobs along sub-lobes and tips
            # Center offsets are kept strictly smaller than parent radii to guarantee full fusion
            for px, py, pz, pradius in sub_chain[3:]:  # Focus on upper half and tips
                num_knobs = random.randint(2, 4)
                for _ in range(num_knobs):
                    k_offset_x = random.uniform(-0.04, 0.04)
                    k_offset_y = random.uniform(-0.04, 0.04)
                    k_offset_z = random.uniform(0.01, 0.05)

                    elem = mball_data.elements.new(type='BALL')
                    elem.co = (px + k_offset_x, py + k_offset_y, pz + k_offset_z)
                    elem.radius = pradius * random.uniform(0.65, 0.85)

# Convert Metaball to Mesh object
bpy.context.view_layer.objects.active = mball_obj
mball_obj.select_set(True)
bpy.ops.object.convert(target='MESH')

coral_obj = bpy.context.active_object
coral_obj.name = "CauliflowerCoral"

# Cleanup step: Ensure geometry is 100% connected by keeping only the main connected mesh component
bm = bmesh.new()
bm.from_mesh(coral_obj.data)

visited = set()
components = []

for v in bm.verts:
    if v not in visited:
        comp = []
        queue = [v]
        visited.add(v)
        while queue:
            curr = queue.pop()
            comp.append(curr)
            for edge in curr.link_edges:
                nbr = edge.other_vert(curr)
                if nbr not in visited:
                    visited.add(nbr)
                    queue.append(nbr)
        components.append(comp)

if len(components) > 1:
    components.sort(key=len, reverse=True)
    to_delete = []
    for comp in components[1:]:
        to_delete.extend(comp)
    bmesh.ops.delete(bm, geom=to_delete, context='VERTS')
    bm.to_mesh(coral_obj.data)

bm.free()

# Ground the object so it sits precisely at Z=0
min_z = min(v.co.z for v in coral_obj.data.vertices)
for v in coral_obj.data.vertices:
    v.co.z -= min_z

# Enable Smooth Shading
for poly in coral_obj.data.polygons:
    poly.use_smooth = True

# Add Macro Organic Displacement (lobe undulations and ridges)
tex_macro = bpy.data.textures.new("CoralMacroNoise", type='CLOUDS')
tex_macro.noise_scale = 0.28
tex_macro.noise_depth = 3

mod_macro = coral_obj.modifiers.new(name="MacroDisplace", type='DISPLACE')
mod_macro.texture = tex_macro
mod_macro.strength = 0.032

# Add Granular Surface Displacement (verrucae / polyp bumps)
tex_verrucae = bpy.data.textures.new("VerrucaeGranular", type='CLOUDS')
tex_verrucae.noise_scale = 0.02
tex_verrucae.noise_depth = 4

mod_verrucae = coral_obj.modifiers.new(name="VerrucaeDisplace", type='DISPLACE')
mod_verrucae.texture = tex_verrucae
mod_verrucae.strength = 0.015

# Add Subdivision Surface Modifier for smooth high-resolution surface
mod_subsurf = coral_obj.modifiers.new(name="Subsurface", type='SUBSURF')
mod_subsurf.levels = 1
mod_subsurf.render_levels = 2

# Create Material with warm sandy beige, tan, and subtle green-gray undertones
mat = bpy.data.materials.new(name="CauliflowerCoralMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

node_out = nodes.new(type='ShaderNodeOutputMaterial')
node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')

# Procedural noise for color distribution
node_tex_coord = nodes.new(type='ShaderNodeTexCoord')
node_noise = nodes.new(type='ShaderNodeTexNoise')
node_noise.inputs['Scale'].default_value = 3.5
node_noise.inputs['Detail'].default_value = 4.0
node_noise.inputs['Roughness'].default_value = 0.65

node_ramp = nodes.new(type='ShaderNodeValToRGB')
ramp = node_ramp.color_ramp

# Color Palette: Deep Tan -> Sandy Beige -> Light Tan -> Green-Gray Tint
ramp.elements[0].position = 0.15
ramp.elements[0].color = (0.48, 0.38, 0.27, 1.0)  # Crevice tan/brown

elem1 = ramp.elements.new(0.45)
elem1.color = (0.78, 0.68, 0.53, 1.0)  # Main sandy beige

elem2 = ramp.elements.new(0.72)
elem2.color = (0.84, 0.76, 0.62, 1.0)  # Light tan floret highlights

ramp.elements[1].position = 0.92
ramp.elements[1].color = (0.47, 0.53, 0.45, 1.0)  # Faint green-gray undertone

# Link texture and color ramp to BSDF
links.new(node_tex_coord.outputs['Object'], node_noise.inputs['Vector'])
links.new(node_noise.outputs['Factor'], node_ramp.inputs['Factor'])
links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

# Set material properties compatible across Blender versions
if 'Roughness' in node_bsdf.inputs:
    node_bsdf.inputs['Roughness'].default_value = 0.85
if 'Subsurface Weight' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Weight'].default_value = 0.18
elif 'Subsurface' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface'].default_value = 0.18

if 'Subsurface Radius' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Radius'].default_value = (0.8, 0.6, 0.4)

coral_obj.data.materials.append(mat)
