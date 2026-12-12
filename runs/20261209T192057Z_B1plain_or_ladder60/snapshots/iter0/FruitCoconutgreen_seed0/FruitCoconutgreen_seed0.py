import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear default scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# Coconut dimensions
HEIGHT = 0.22   # Total height in meters (~22 cm)
RADIUS = 0.088  # Maximum radius in meters (~17.6 cm diameter)

# -------------------------------------------------------------------------
# 1. Main Coconut Body
# -------------------------------------------------------------------------
body_mesh = bpy.data.meshes.new("Coconut_Body_Mesh")
body_obj = bpy.data.objects.new("Green_Coconut", body_mesh)
bpy.context.collection.objects.link(body_obj)

bm = bmesh.new()

segments = 64
rings = 48

verts_grid = []

for i in range(rings + 1):
    v_row = []
    # v_angle goes from 0 (top pole) to pi (bottom pole)
    v_angle = math.pi * i / rings
    z_raw = math.cos(v_angle) # +1 at top, -1 at bottom
    
    for j in range(segments):
        u_angle = 2.0 * math.pi * j / segments
        
        # Base spherical coordinates
        x_raw = math.sin(v_angle) * math.cos(u_angle)
        y_raw = math.sin(v_angle) * math.sin(u_angle)
        
        # Coconut Morphology Deformations:
        # 1. Three-fold subtle longitudinal ridges (characteristic carpel structure)
        theta = math.atan2(y_raw, x_raw)
        ridge_mult = 1.0 + 0.025 * math.cos(3.0 * theta - math.pi / 6.0)
        
        # 2. Vertical profile curve (wider below middle, tapering toward top crown)
        if z_raw >= 0:
            # Upper taper towards top crown
            r_profile = math.sin(v_angle) * (1.0 - 0.20 * (z_raw ** 1.4))
            z_pos = z_raw * (HEIGHT * 0.5)
        else:
            # Lower fuller base with slight flattening at the very bottom
            z_abs = abs(z_raw)
            r_profile = math.sin(v_angle) * (1.0 + 0.07 * (z_abs ** 0.8))
            if z_abs > 0.88:
                # Flatten the base slightly
                z_pos = -HEIGHT * 0.5 * (0.88 + 0.12 * math.sin((1.0 - z_abs) / 0.12 * (math.pi / 2.0)))
            else:
                z_pos = z_raw * (HEIGHT * 0.5)

        # 3. Raised ring at the crown (surrounding the flower scar area)
        crown_ring_bump = 0.0
        if 0.12 < v_angle < 0.35:
            crown_ring_bump = 0.0035 * math.sin((v_angle - 0.12) / (0.35 - 0.12) * math.pi)
            
        final_x = x_raw * RADIUS * r_profile * ridge_mult
        final_y = y_raw * RADIUS * r_profile * ridge_mult
        final_z = z_pos + crown_ring_bump
        
        vert = bm.verts.new((final_x, final_y, final_z))
        v_row.append(vert)
        
    verts_grid.append(v_row)

# Create quad faces across the grid
for i in range(rings):
    for j in range(segments):
        v1 = verts_grid[i][j]
        v2 = verts_grid[i][(j + 1) % segments]
        v3 = verts_grid[i + 1][(j + 1) % segments]
        v4 = verts_grid[i + 1][j]
        
        if i == 0:
            bm.faces.new((v1, v3, v4))
        elif i == rings - 1:
            bm.faces.new((v1, v2, v3))
        else:
            bm.faces.new((v1, v2, v3, v4))

bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
bm.to_mesh(body_mesh)
bm.free()


# -------------------------------------------------------------------------
# 2. Three-Part Flower Scar (Calyx Sepals) at Crown
# -------------------------------------------------------------------------
calyx_mesh = bpy.data.meshes.new("Calyx_Mesh")
calyx_obj = bpy.data.objects.new("Calyx", calyx_mesh)
bpy.context.collection.objects.link(calyx_obj)

bm_c = bmesh.new()
top_z = HEIGHT * 0.5 - 0.001

# Create 3 distinct triangular sepals around the crown center
for k in range(3):
    angle = k * (2.0 * math.pi / 3.0) + math.pi / 6.0
    
    # Inner base point
    v_in = bm_c.verts.new((0.003 * math.cos(angle), 0.003 * math.sin(angle), top_z + 0.004))
    
    # Outer tip resting on crown
    tip_r = 0.024
    v_tip = bm_c.verts.new((tip_r * math.cos(angle), tip_r * math.sin(angle), top_z + 0.001))
    
    # Left & Right lobe sides
    side_r = 0.016
    a_left = angle - math.radians(35)
    a_right = angle + math.radians(35)
    
    v_left = bm_c.verts.new((side_r * math.cos(a_left), side_r * math.sin(a_left), top_z + 0.0035))
    v_right = bm_c.verts.new((side_r * math.cos(a_right), side_r * math.sin(a_right), top_z + 0.0035))
    
    # Form sepal face
    bm_c.faces.new((v_in, v_left, v_tip, v_right))

bm_c.to_mesh(calyx_mesh)
bm_c.free()

# Add thickness to calyx lobes
mod_sol = calyx_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_sol.thickness = 0.0018
mod_sol.offset = 1.0


# -------------------------------------------------------------------------
# 3. Short Pale Green Stalk / Stem
# -------------------------------------------------------------------------
bpy.ops.mesh.primitive_cylinder_add(
    radius=0.0055,
    depth=0.028,
    vertices=24,
    location=(0.001, 0.001, top_z + 0.013)
)
stem_obj = bpy.context.active_object
stem_obj.name = "Stalk"

# Give stem an organic slight tilt and flared cut top
stem_obj.rotation_euler = (math.radians(7), math.radians(-4), math.radians(20))

# Flare top faces of stem slightly
stem_mesh = stem_obj.data
for v in stem_mesh.vertices:
    if v.co.z > 0.01:
        v.co.x *= 1.35
        v.co.y *= 1.35


# -------------------------------------------------------------------------
# 4. Join Parts & Apply Smooth Finish
# -------------------------------------------------------------------------
bpy.ops.object.select_all(action='DESELECT')
body_obj.select_set(True)
calyx_obj.select_set(True)
stem_obj.select_set(True)
bpy.context.view_layer.objects.active = body_obj

bpy.ops.object.join()

# Final object reference
coconut = bpy.context.active_object
coconut.name = "Young_Green_Coconut"

# Apply Smooth Shading
for poly in coconut.data.polygons:
    poly.use_smooth = True

# Subdivision Surface for high fidelity smooth husk
subsurf = coconut.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2


# -------------------------------------------------------------------------
# 5. Material & Subtle Color Gradient
# -------------------------------------------------------------------------
mat = bpy.data.materials.new(name="Young_Coconut_Husk")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

# Create Shader Nodes for smooth vertical gradient
node_output = nodes.new(type='ShaderNodeOutputMaterial')
node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
node_tex_coord = nodes.new(type='ShaderNodeTexCoord')
node_sep_xyz = nodes.new(type='ShaderNodeSeparateXYZ')
node_ramp = nodes.new(type='ShaderNodeValToRGB')

# Position nodes cleanly
node_output.location = (400, 0)
node_bsdf.location = (100, 0)
node_ramp.location = (-200, 0)
node_sep_xyz.location = (-400, 0)
node_tex_coord.location = (-600, 0)

# Connect coordinates to drive vertical gradient along Z axis
links.new(node_tex_coord.outputs['Object'], node_sep_xyz.inputs['Vector'])
links.new(node_sep_xyz.outputs['Z'], node_ramp.inputs['Factor'])
links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])

# Configure Color Ramp (Bottom: pale white-green -> Mid: bright fresh green -> Top: darker green)
ramp = node_ramp.color_ramp
ramp.interpolation = 'LINEAR'

# Key 0: Base (Light white-green)
ramp.elements[0].position = 0.15
ramp.elements[0].color = (0.72, 0.88, 0.62, 1.0)

# Key 1: Middle body (Bright fresh green)
ramp.elements[1].position = 0.50
ramp.elements[1].color = (0.18, 0.58, 0.08, 1.0)

# Key 2: Upper crown (Darker forest green)
elem_top = ramp.elements.new(0.85)
elem_top.color = (0.07, 0.32, 0.04, 1.0)

# Key 3: Stem & Flower Scar accent
elem_stem = ramp.elements.new(0.96)
elem_stem.color = (0.45, 0.58, 0.28, 1.0)

# Set Material Properties for Smooth, Glossy Young Husk Surface
if 'Roughness' in node_bsdf.inputs:
    node_bsdf.inputs['Roughness'].default_value = 0.22

if 'Specular IOR Level' in node_bsdf.inputs:
    node_bsdf.inputs['Specular IOR Level'].default_value = 0.55
elif 'Specular' in node_bsdf.inputs:
    node_bsdf.inputs['Specular'].default_value = 0.55

# Assign material
coconut.data.materials.append(mat)

# Ensure object is perfectly centered at origin sitting upright
coconut.location = (0.0, 0.0, 0.0)
coconut.scale = (1.0, 1.0, 1.0)
