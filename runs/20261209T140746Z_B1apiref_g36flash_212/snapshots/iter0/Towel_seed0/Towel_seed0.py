import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

# -----------------------------------------------------------------------------
# 1. SCENE CLEARING & INITIAL SETUP
# -----------------------------------------------------------------------------
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()
bpy.context.scene.cursor.location = (0, 0, 0)

# Set render engine for Blender 5.0 compatibility if needed
if hasattr(bpy.context.scene.render, "engine"):
    bpy.context.scene.render.engine = 'BLENDER_EEVEE'

# -----------------------------------------------------------------------------
# 2. MATERIAL CREATION (Blender 5.0 compliant)
# -----------------------------------------------------------------------------
mat_body = bpy.data.materials.new(name="Towel_SkyBlue")
bsdf_body = mat_body.node_tree.nodes.get("Principled BSDF")
if bsdf_body:
    bsdf_body.inputs['Base Color'].default_value = (0.32, 0.64, 0.84, 1.0)
    bsdf_body.inputs['Roughness'].default_value = 0.95

mat_light = bpy.data.materials.new(name="Towel_LightBlue")
bsdf_light = mat_light.node_tree.nodes.get("Principled BSDF")
if bsdf_light:
    bsdf_light.inputs['Base Color'].default_value = (0.52, 0.78, 0.92, 1.0)
    bsdf_light.inputs['Roughness'].default_value = 0.90

mat_stripe = bpy.data.materials.new(name="Towel_TealStripe")
bsdf_stripe = mat_stripe.node_tree.nodes.get("Principled BSDF")
if bsdf_stripe:
    bsdf_stripe.inputs['Base Color'].default_value = (0.05, 0.55, 0.46, 1.0)
    bsdf_stripe.inputs['Roughness'].default_value = 0.60

# -----------------------------------------------------------------------------
# 3. BASE TOWEL MESH GENERATION (Multi-layer serpentine fold stack)
# -----------------------------------------------------------------------------
towel_mesh = bpy.data.meshes.new("FoldedBathTowelMesh")
towel_obj = bpy.data.objects.new("FoldedBathTowel", towel_mesh)
bpy.context.collection.objects.link(towel_obj)
bpy.context.view_layer.objects.active = towel_obj
towel_obj.select_set(True)

towel_obj.data.materials.append(mat_body)    # Material Slot 0
towel_obj.data.materials.append(mat_light)   # Material Slot 1
towel_obj.data.materials.append(mat_stripe)  # Material Slot 2

def generate_towel_profile():
    """Generates 2D centerline profile (X, Z, Normal_X, Normal_Z, Layer_ID) for 6 stacked folds."""
    profile = []
    
    # Define 6 layers: (start_x, end_x, z_base, direction, layer_id)
    layers = [
        (-0.165,  0.165, 0.012,  1, 0),
        ( 0.165, -0.155, 0.038, -1, 1),
        (-0.155,  0.155, 0.064,  1, 2),
        ( 0.155, -0.145, 0.090, -1, 3),
        (-0.145,  0.145, 0.116,  1, 4),
        ( 0.145, -0.135, 0.142, -1, 5),
    ]
    
    r_turn = 0.013  # Turn arc radius
    
    for idx, (x_start, x_end, z_base, direction, layer_id) in enumerate(layers):
        n_pts = 40
        for i in range(n_pts):
            t = i / (n_pts - 1)
            x = x_start + t * (x_end - x_start)
            # Gentle middle swell to simulate soft cloth bulk
            z = z_base + 0.0055 * (1.0 - (x / 0.17)**2)
            profile.append((x, z, 0.0, 1.0, layer_id))
            
        # Add 180-degree turn connecting to the next layer
        if idx < len(layers) - 1:
            next_z_base = layers[idx+1][2]
            center_x = x_end
            center_z = (z_base + next_z_base) * 0.5
            
            n_arc = 18
            if direction == 1:
                start_ang, end_ang = -math.pi / 2, math.pi / 2
            else:
                start_ang, end_ang = math.pi / 2, 3 * math.pi / 2
                
            for i in range(1, n_arc):
                ang = start_ang + (i / n_arc) * (end_ang - start_ang)
                x = center_x + r_turn * math.cos(ang)
                z = center_z + r_turn * math.sin(ang)
                nx, nz = math.cos(ang), math.sin(ang)
                profile.append((x, z, nx, nz, layer_id))

    return profile

# Generate profile and sweep across Y
profile_pts = generate_towel_profile()
n_y = 36
y_min, y_max = -0.21, 0.21

bm = bmesh.new()
grid_verts = []

for i_y in range(n_y):
    t_y = i_y / (n_y - 1)
    y = y_min + t_y * (y_max - y_min)
    row = []
    
    # Hem curvature near side edges (Y ends)
    edge_taper = 1.0 - 0.06 * (((abs(y) - 0.17) / 0.04)**2 if abs(y) > 0.17 else 0.0)
    
    for x, z, nx, nz, layer_id in profile_pts:
        # Slight organic sag along depth
        z_mod = z * edge_taper + 0.002 * math.cos(y * 15.0)
        v = bm.verts.new((x, y, z_mod))
        row.append(v)
    grid_verts.append(row)

# Create quads for surface grid
for i_y in range(n_y - 1):
    for i_x in range(len(profile_pts) - 1):
        v0 = grid_verts[i_y][i_x]
        v1 = grid_verts[i_y][i_x + 1]
        v2 = grid_verts[i_y + 1][i_x + 1]
        v3 = grid_verts[i_y + 1][i_x]
        face = bm.faces.new((v0, v1, v2, v3))
        # Inner layers slightly lighter blue slot assignment
        layer_id = profile_pts[i_x][4]
        face.material_index = 1 if layer_id in (1, 3) else 0

bm.to_mesh(towel_mesh)
bm.free()

# -----------------------------------------------------------------------------
# 4. SOLIDIFY & SUBDIVIDE TOWEL BODY
# -----------------------------------------------------------------------------
# Solidify to give fabric realistic plush thickness
mod_sol = towel_obj.modifiers.new("Solidify", 'SOLIDIFY')
mod_sol.thickness = 0.013
mod_sol.offset = 0.0
mod_sol.use_even_offset = True
bpy.ops.object.modifier_apply(modifier=mod_sol.name)

# Subdivide for high-density fluff displacement
mod_sub = towel_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_sub.levels = 2
mod_sub.render_levels = 2
bpy.ops.object.modifier_apply(modifier=mod_sub.name)

# -----------------------------------------------------------------------------
# 5. ACCENT STRIPE RIBBONS (Green / Teal Woven Detail)
# -----------------------------------------------------------------------------
def add_accent_stripe_ribbon(obj, center_x, layer_z, width=0.004, raise_offset=0.0075):
    """Adds raised thin green/teal stripe bands along the folded edges."""
    bm_stripe = bmesh.new()
    bm_stripe.from_mesh(obj.data)
    
    y_start, y_end = -0.208, 0.208
    n_seg = 32
    
    # Create ribbon loop
    v_top = []
    v_bot = []
    
    for i in range(n_seg):
        ty = i / (n_seg - 1)
        y = y_start + ty * (y_end - y_start)
        
        # Upper and lower edge of thin stripe
        x1 = center_x - width * 0.5
        x2 = center_x + width * 0.5
        z = layer_z + raise_offset + 0.001 * math.sin(y * 20.0)
        
        vt1 = bm_stripe.verts.new((x1, y, z))
        vt2 = bm_stripe.verts.new((x2, y, z))
        v_top.append(vt1)
        v_bot.append(vt2)
        
    for i in range(n_seg - 1):
        f = bm_stripe.faces.new((v_top[i], v_bot[i], v_bot[i+1], v_top[i+1]))
        f.material_index = 2  # Teal stripe material slot
        
    bm_stripe.to_mesh(obj.data)
    bm_stripe.free()

# Add stripe accent groups near the visible top and front fold edges
stripe_positions = [
    (0.050, 0.148, 0.0035),
    (0.062, 0.147, 0.0035),
    (0.078, 0.146, 0.0050),  # Wider main accent stripe
    (0.125, 0.120, 0.0035),
    (0.136, 0.118, 0.0035),
]

for sx, sz, sw in stripe_positions:
    add_accent_stripe_ribbon(towel_obj, center_x=sx, layer_z=sz, width=sw)

# -----------------------------------------------------------------------------
# 6. TERRY CLOTH SURFACE NOISE & FLUFF DISPLACEMENT
# -----------------------------------------------------------------------------
def apply_terry_fluff_displacement(obj, seed=101):
    random.seed(seed)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    
    for v in bm.verts:
        p = v.co
        
        # 1. Soft macro organic folds
        macro = math.sin(p.x * 24.0 + p.y * 18.0) * math.cos(p.z * 32.0)
        macro += math.cos(p.y * 30.0 - p.x * 15.0) * 0.6
        
        # 2. Dense terry cloth micro-bump fluff
        micro = math.sin(p.x * 190.0 + p.y * 230.0 + p.z * 160.0)
        micro += math.cos(p.x * 250.0 - p.y * 210.0 + p.z * 270.0)
        micro += math.sin(p.y * 340.0 + p.z * 310.0) * 0.5
        
        # Combined offset along normal vector
        disp = (macro * 0.0022) + (micro * 0.0013)
        v.co += v.normal * disp

    bm.to_mesh(obj.data)
    bm.free()

apply_terry_fluff_displacement(towel_obj)

# -----------------------------------------------------------------------------
# 7. PHYSICAL MICRO TERRY LOOPS (Instanced loop geometry)
# -----------------------------------------------------------------------------
def add_physical_terry_loops(obj, count=1400):
    """Scatters tiny physical U-shaped terry loops across top and side surfaces."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    
    random.seed(42)
    
    for _ in range(count):
        # Scatter across top layer and front folds
        rx = random.uniform(-0.14, 0.14)
        ry = random.uniform(-0.195, 0.195)
        
        # Height estimation based on towel top fold contour
        rz = 0.144 + 0.0075 * (1.0 - (rx / 0.16)**2) + random.uniform(-0.001, 0.003)
        
        loop_center = Vector((rx, ry, rz))
        
        # Tiny 4-vertex arch loop
        r_loop = random.uniform(0.0012, 0.0020)
        h_loop = random.uniform(0.0020, 0.0032)
        rot_ang = random.uniform(0, math.pi * 2)
        
        v0 = loop_center + Vector((-r_loop * math.cos(rot_ang), -r_loop * math.sin(rot_ang), 0))
        v1 = loop_center + Vector((-r_loop * 0.5 * math.cos(rot_ang), -r_loop * 0.5 * math.sin(rot_ang), h_loop))
        v2 = loop_center + Vector((r_loop * 0.5 * math.cos(rot_ang), r_loop * 0.5 * math.sin(rot_ang), h_loop))
        v3 = loop_center + Vector((r_loop * math.cos(rot_ang), r_loop * math.sin(rot_ang), 0))
        
        bv0 = bm.verts.new(v0)
        bv1 = bm.verts.new(v1)
        bv2 = bm.verts.new(v2)
        bv3 = bm.verts.new(v3)
        
        # Make arch faces
        f = bm.faces.new((bv0, bv1, bv2, bv3))
        f.material_index = 0 if random.random() > 0.3 else 1

    bm.to_mesh(obj.data)
    bm.free()

add_physical_terry_loops(towel_obj)

# -----------------------------------------------------------------------------
# 8. FINAL CLEANUP & SHADING SETUP
# -----------------------------------------------------------------------------
# Ensure shade smooth
bm_final = bmesh.new()
bm_final.from_mesh(towel_obj.data)
for f in bm_final.faces:
    f.smooth = True
bm_final.to_mesh(towel_obj.data)
bm_final.free()

towel_obj.data.update()

# Position camera angle view fit at origin
towel_obj.location = (0, 0, 0)
towel_obj.rotation_euler = (0, 0, 0)