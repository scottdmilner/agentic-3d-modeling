import bpy
import bmesh
import mathutils
from mathutils import Vector
import math

# Clear existing scene objects
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

def clamp(val, min_v=0.0, max_v=1.0):
    return max(min_v, min(max_v, val))

def smoothstep(edge0, edge1, x):
    t = clamp((x - edge0) / (edge1 - edge0))
    return t * t * (3.0 - 2.0 * t)

# Base Icosphere for high detail
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=6, radius=1.0, location=(0, 0, 0))
coral_obj = bpy.context.active_object
coral_obj.name = "BrainCoral"
mesh = coral_obj.data

bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.ensure_lookup_table()

color_layer = bm.loops.layers.color.new("Col")

def brain_pattern(pos):
    """
    Generates continuous, smooth labyrinthine brain folds using domain-warped noise.
    """
    # Smooth domain warping
    p = pos * 3.2
    
    # Primary offset vectors
    ox = mathutils.noise.noise(p + Vector((0.0, 0.0, 0.0)))
    oy = mathutils.noise.noise(p + Vector((4.3, 1.2, 2.8)))
    oz = mathutils.noise.noise(p + Vector((1.7, 5.4, 0.9)))
    warp1 = Vector((ox, oy, oz)) - Vector((0.5, 0.5, 0.5))
    
    p2 = p + warp1 * 1.2
    
    # Secondary warp
    ox2 = mathutils.noise.noise(p2 + Vector((3.1, 0.5, 1.4)))
    oy2 = mathutils.noise.noise(p2 + Vector((0.8, 2.7, 4.1)))
    oz2 = mathutils.noise.noise(p2 + Vector((2.2, 1.1, 3.6)))
    warp2 = Vector((ox2, oy2, oz2)) - Vector((0.5, 0.5, 0.5))
    
    p_final = p2 + warp2 * 0.6
    
    # Primary continuous meander wave
    val = mathutils.noise.noise(p_final)
    # Sinusoidal fold profile
    meander = math.sin(val * 14.0)
    
    # Secondary micro-septa along ridges (fine coral texture)
    septa = (mathutils.noise.noise(pos * 25.0) - 0.5) * 0.08
    
    # Combined ridge value (-1 = valley/groove, +1 = ridge crest)
    ridge_val = meander + septa
    
    # Smooth height displacement (flat valleys, distinct ridge walls)
    disp = math.tanh(ridge_val * 1.5) * 0.085
    
    return disp, ridge_val

for v in bm.verts:
    orig_pos = v.co.copy()
    norm_pos = orig_pos.normalized()
    
    # Base attachment fade (bottom flattens)
    mask = smoothstep(-0.85, -0.2, orig_pos.z)
    
    disp_val, ridge_factor = brain_pattern(norm_pos)
    
    # Displace radially
    displaced_pos = orig_pos + norm_pos * (disp_val * mask)
    
    # Shape into rounded dome resting on ground (Z >= 0)
    x = displaced_pos.x * 1.15
    y = displaced_pos.y * 1.15
    z = displaced_pos.z * 0.85 + 0.75
    
    # Flatten base attachment
    if z < 0.12:
        fade = max(0.0, z / 0.12)
        z = max(0.0, z)
        x *= (0.85 + 0.15 * fade)
        y *= (0.85 + 0.15 * fade)
        
    v.co = Vector((x, y, z))
    
    # Color mapping: Warm beige/tan on crests, pale green tint in valley grooves
    # Normalize ridge factor into [0, 1]
    norm_rf = clamp((ridge_factor + 1.0) * 0.5)
    
    # Colors:
    # Deep Valley: Soft pale green / sage
    c_valley = Vector((0.38, 0.48, 0.36))
    # Mid slope: Sandy tan
    c_mid = Vector((0.72, 0.62, 0.48))
    # Crest: Warm light beige
    c_crest = Vector((0.88, 0.80, 0.68))
    
    if norm_rf < 0.45:
        t = norm_rf / 0.45
        col_vec = c_valley.lerp(c_mid, smoothstep(0.0, 1.0, t))
    else:
        t = (norm_rf - 0.45) / 0.55
        col_vec = c_mid.lerp(c_crest, smoothstep(0.0, 1.0, t))
        
    # Subtle organic color variation
    c_noise = (mathutils.noise.noise(orig_pos * 8.0) - 0.5) * 0.04
    col_vec += Vector((c_noise, c_noise * 0.8, c_noise * 0.5))
    
    col = (
        clamp(col_vec.x),
        clamp(col_vec.y),
        clamp(col_vec.z),
        1.0
    )
    
    for loop in v.link_loops:
        loop[color_layer] = col

bm.to_mesh(mesh)
bm.free()

# Smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

# Subdivision for smooth renders
sub_mod = coral_obj.modifiers.new(name="Subsurf", type='SUBSURF')
sub_mod.levels = 1
sub_mod.render_levels = 2

# Shader Material setup
mat = bpy.data.materials.new(name="BrainCoralMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

node_output = nodes.new(type='ShaderNodeOutputMaterial')
node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
node_attr = nodes.new(type='ShaderNodeAttribute')
node_attr.attribute_name = "Col"

node_bsdf.inputs['Roughness'].default_value = 0.65

if 'Subsurface Weight' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Weight'].default_value = 0.15
elif 'Subsurface' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface'].default_value = 0.15

links.new(node_attr.outputs['Color'], node_bsdf.inputs['Base Color'])
links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])

coral_obj.data.materials.append(mat)