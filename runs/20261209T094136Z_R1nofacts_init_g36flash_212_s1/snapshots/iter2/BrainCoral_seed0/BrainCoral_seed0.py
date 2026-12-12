import bpy
import bmesh
import mathutils
from mathutils import Vector
import math

# Clear existing objects in the scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

def smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)

# Create high-density base Icosphere for brain coral geometry
# Subdivision 6 gives 40,962 vertices / 81,920 faces - ideal for fine procedural displacement
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=6, radius=1.0, location=(0, 0, 0))
coral_obj = bpy.context.active_object
coral_obj.name = "BrainCoral"
mesh = coral_obj.data

# Use BMesh to deform vertices and assign vertex color attributes
bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.ensure_lookup_table()

# Create color attribute layer for organic surface shading
color_layer = bm.loops.layers.color.new("Col")

def calculate_brain_surface(pos):
    """
    Computes continuous labyrinthine ridge-and-groove displacement 
    and secondary septa details for a given position on the sphere.
    """
    # 1. Multi-stage domain warping to twist the noise into organic meanders
    p1 = pos * 2.2
    w1_x = mathutils.noise.noise(p1 + Vector((0.0, 0.0, 0.0)))
    w1_y = mathutils.noise.noise(p1 + Vector((5.2, 1.3, 0.8)))
    w1_z = mathutils.noise.noise(p1 + Vector((1.8, 8.5, 3.1)))
    warp1 = Vector((w1_x, w1_y, w1_z)) - Vector((0.5, 0.5, 0.5))

    p2 = p1 * 1.5 + warp1 * 1.4
    w2_x = mathutils.noise.noise(p2 + Vector((2.7, 0.4, 1.1)))
    w2_y = mathutils.noise.noise(p2 + Vector((0.1, 3.9, 2.2)))
    w2_z = mathutils.noise.noise(p2 + Vector((1.4, 1.8, 0.5)))
    warp2 = Vector((w2_x, w2_y, w2_z)) - Vector((0.5, 0.5, 0.5))

    p_final = p2 + warp2 * 0.5

    # 2. Continuous 3D scalar noise mapped through sine function to create winding brain folds
    base_noise = mathutils.noise.noise(p_final * 1.2)
    meander_freq = 30.0  # Controls density of labyrinth folds
    sine_val = math.sin(base_noise * meander_freq)

    # 3. Shape ridge/groove profile (flat-topped meander walls, U-shaped valleys)
    abs_s = abs(sine_val)
    shaped_ridge = math.pow(abs_s, 0.5) * (1.0 if sine_val >= 0 else -1.0)

    # 4. Fine radial/transverse septa ribbing (micro texture along ridges and grooves)
    septa_noise = mathutils.noise.noise(pos * 38.0)
    septa_detail = (septa_noise - 0.5) * 0.014

    # 5. Macro shape irregularity (natural organic lumpiness)
    macro_lump = (mathutils.noise.noise(pos * 1.6) - 0.5) * 0.06

    # Total radial displacement magnitude
    total_displacement = (shaped_ridge * 0.075) + septa_detail + macro_lump
    return total_displacement, shaped_ridge

# Apply deformations and vertex coloring
for v in bm.verts:
    orig_pos = v.co.copy()
    norm_pos = orig_pos.normalized()

    # Calculate labyrinth displacement and ridge factor (-1 = groove, +1 = ridge crest)
    disp_val, ridge_factor = calculate_brain_surface(norm_pos)

    # Base transition mask (fades out labyrinth patterns smoothly into flat attachment base)
    base_mask = smoothstep(-0.85, -0.3, orig_pos.z)
    
    # Displace vertex along radial normal
    displaced_pos = orig_pos + norm_pos * (disp_val * base_mask)

    # Transform sphere into dome shape resting at Z=0
    # Slightly squish vertically and broaden X/Y for a compact dome appearance
    final_pos = Vector((displaced_pos.x * 1.05, displaced_pos.y * 1.05, displaced_pos.z * 0.72 + 0.62))

    # Flatten and tuck in the bottom base attachment area
    if final_pos.z < 0.1:
        fade = max(0.0, final_pos.z / 0.1)
        final_pos.z = max(0.0, final_pos.z)
        tuck_scale = 0.88 + 0.12 * fade
        final_pos.x *= tuck_scale
        final_pos.y *= tuck_scale

    v.co = final_pos

    # Generate reef surface vertex coloring based on groove/ridge depth
    # Range of ridge_factor mapped to 0..1
    rf = max(0.0, min(1.0, (ridge_factor + 1.0) * 0.5))

    # Color palette:
    # Groove bottom: pale green / olive tint
    # Mid slope: warm tan / sandy beige
    # Ridge crest: light warm beige / cream
    if rf < 0.4:
        t = rf / 0.4
        r = 0.46 + 0.16 * t
        g = 0.53 + 0.08 * t
        b = 0.41 + 0.10 * t
    elif rf < 0.75:
        t = (rf - 0.4) / 0.35
        r = 0.62 + 0.17 * t
        g = 0.61 + 0.10 * t
        b = 0.51 + 0.12 * t
    else:
        t = (rf - 0.75) / 0.25
        r = 0.79 + 0.10 * t
        g = 0.71 + 0.11 * t
        b = 0.63 + 0.10 * t

    # Subtle natural color noise variation
    c_noise = (mathutils.noise.noise(orig_pos * 12.0) - 0.5) * 0.035
    col = (
        max(0.0, min(1.0, r + c_noise)),
        max(0.0, min(1.0, g + c_noise)),
        max(0.0, min(1.0, b + c_noise)),
        1.0
    )

    for loop in v.link_loops:
        loop[color_layer] = col

# Write updated geometry back to mesh
bm.to_mesh(mesh)
bm.free()

# Set smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Subdivision Surface modifier for smooth curvature
sub_mod = coral_obj.modifiers.new(name="Subsurf", type='SUBSURF')
sub_mod.levels = 1
sub_mod.render_levels = 2

# Create procedural reef material utilizing vertex colors
mat = bpy.data.materials.new(name="BrainCoralMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

node_output = nodes.new(type='ShaderNodeOutputMaterial')
node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
node_attr = nodes.new(type='ShaderNodeAttribute')
node_attr.attribute_name = "Col"

# Shader surface properties
node_bsdf.inputs['Roughness'].default_value = 0.75

# Add subtle subsurface scattering for organic translucency if supported
if 'Subsurface Weight' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Weight'].default_value = 0.12
elif 'Subsurface' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface'].default_value = 0.12

# Connect color attribute to BSDF base color
links.new(node_attr.outputs['Color'], node_bsdf.inputs['Base Color'])
links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])

# Assign material to object
coral_obj.data.materials.append(mat)
