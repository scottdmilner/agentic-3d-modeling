import bpy
import bmesh
import math
from mathutils import Vector, Euler
import random

# Clear existing objects in scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

random.seed(101)

# ==============================================================================
# MATERIALS SETUP
# ==============================================================================

# 1. Main Body Material (Vertex Color attribute: pale gray chest/head & charcoal back)
mat_body = bpy.data.materials.new(name="Mat_BirdBody")
mat_body.use_nodes = True
nodes_body = mat_body.node_tree.nodes
links_body = mat_body.node_tree.links
nodes_body.clear()

node_out = nodes_body.new(type='ShaderNodeOutputMaterial')
node_bsdf = nodes_body.new(type='ShaderNodeBsdfPrincipled')
node_attr = nodes_body.new(type='ShaderNodeAttribute')
node_attr.attribute_name = "Col"

links_body.new(node_attr.outputs['Color'], node_bsdf.inputs['Base Color'])
node_bsdf.inputs['Roughness'].default_value = 0.75
links_body.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

# 2. Dark Charcoal Feathers (Wings & Tail)
mat_dark = bpy.data.materials.new(name="Mat_DarkFeather")
mat_dark.use_nodes = True
bsdf_dark = mat_dark.node_tree.nodes.get("Principled BSDF")
bsdf_dark.inputs['Base Color'].default_value = (0.12, 0.13, 0.15, 1.0)
bsdf_dark.inputs['Roughness'].default_value = 0.65

# 3. White Feather Highlight Material
mat_white = bpy.data.materials.new(name="Mat_WhiteHighlight")
mat_white.use_nodes = True
bsdf_white = mat_white.node_tree.nodes.get("Principled BSDF")
bsdf_white.inputs['Base Color'].default_value = (0.92, 0.93, 0.95, 1.0)
bsdf_white.inputs['Roughness'].default_value = 0.55

# 4. Salmon Pink Beak Material
mat_beak = bpy.data.materials.new(name="Mat_Beak")
mat_beak.use_nodes = True
bsdf_beak = mat_beak.node_tree.nodes.get("Principled BSDF")
bsdf_beak.inputs['Base Color'].default_value = (0.96, 0.48, 0.38, 1.0)
bsdf_beak.inputs['Roughness'].default_value = 0.35

# 5. Orange-Red Feet Material
mat_feet = bpy.data.materials.new(name="Mat_Feet")
mat_feet.use_nodes = True
bsdf_feet = mat_feet.node_tree.nodes.get("Principled BSDF")
bsdf_feet.inputs['Base Color'].default_value = (0.92, 0.25, 0.08, 1.0)
bsdf_feet.inputs['Roughness'].default_value = 0.45

# 6. Glossy Black Eye Material
mat_eye = bpy.data.materials.new(name="Mat_Eye")
mat_eye.use_nodes = True
bsdf_eye = mat_eye.node_tree.nodes.get("Principled BSDF")
bsdf_eye.inputs['Base Color'].default_value = (0.01, 0.01, 0.01, 1.0)
bsdf_eye.inputs['Roughness'].default_value = 0.05

# ==============================================================================
# HELPER FUNCTIONS
# ==============================================================================

def create_cylinder_mesh(name, radius1=0.015, radius2=0.012, depth=0.2, segments=12):
    """Generates a parametric tapered cylinder mesh."""
    bm = bmesh.new()
    half_d = depth / 2.0
    
    r1_verts = [bm.verts.new((radius1 * math.cos(2 * math.pi * i / segments), radius1 * math.sin(2 * math.pi * i / segments), -half_d)) for i in range(segments)]
    r2_verts = [bm.verts.new((radius2 * math.cos(2 * math.pi * i / segments), radius2 * math.sin(2 * math.pi * i / segments), half_d)) for i in range(segments)]
    
    for i in range(segments):
        v1 = r1_verts[i]
        v2 = r1_verts[(i + 1) % segments]
        v3 = r2_verts[(i + 1) % segments]
        v4 = r2_verts[i]
        bm.faces.new((v1, v2, v3, v4))
        
    bm.faces.new(list(reversed(r1_verts)))
    bm.faces.new(r2_verts)
    
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for f in mesh.polygons:
        f.use_smooth = True
    return mesh

# ==============================================================================
# EGG-SHAPED TORSO & SMOOTH ROUNDED HEAD CROWN
# ==============================================================================

bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=48, radius=1.0, location=(0, 0, 0))
body_obj = bpy.context.active_object
body_obj.name = "Bird_Body"
mesh = body_obj.data

# Parametric deformation into plump rounded torso with distinct smooth head crown
for v in mesh.vertices:
    x0, y0, z0 = v.co
    t = (z0 + 1.0) / 2.0  # 0 at rump bottom, 1 at head crown top
    
    # Smooth vertical stretch
    z_out = 0.18 + 0.67 * (t ** 0.95)
    
    # Smooth sigmoid transition weight between body and head
    w_head = 1.0 / (1.0 + math.exp(-(t - 0.65) * 18.0))
    
    # Body radius profiles (plump egg-shape)
    t_body = min(1.0, t / 0.65)
    r_body_x = 0.13 + 0.19 * math.sin(t_body * math.pi * 0.85)
    r_body_y = 0.14 + 0.21 * math.sin(t_body * math.pi * 0.85)
    
    # Head radius profiles (distinct rounded sphere dome)
    t_head = max(0.0, (t - 0.65) / 0.35)
    r_head_x = 0.15 + 0.03 * math.sin(t_head * math.pi)
    r_head_y = 0.16 + 0.03 * math.sin(t_head * math.pi)
    
    # Blend body into head smoothly
    r_x = r_body_x * (1.0 - w_head) + r_head_x * w_head
    r_y = r_body_y * (1.0 - w_head) + r_head_y * w_head
    
    # Posture offsets (forward chest, gentle back slope, slight head posture)
    chest_push = 0.11 * (math.sin(t_body * math.pi) ** 1.3) if y0 > 0 else 0.0
    back_push = -0.03 * math.sin(t_body * math.pi) if y0 < 0 else 0.0
    head_push = 0.05 * w_head
    
    x_out = x0 * r_x
    y_out = y0 * r_y + (chest_push + back_push) * (1.0 - w_head) + head_push
    
    v.co = Vector((x_out, y_out, z_out))

# Procedural vertex colors for feather plumage
color_layer = mesh.color_attributes.new(name="Col", type='FLOAT_COLOR', domain='POINT')
c_dark = Vector((0.14, 0.15, 0.18, 1.0))       # Dark charcoal back/rump
c_light = Vector((0.82, 0.84, 0.88, 1.0))      # Pale gray chest & head

for i, v in enumerate(mesh.vertices):
    co = v.co
    height_factor = (co.z - 0.18) / 0.67
    front_factor = (co.y + 0.10) / 0.40
    
    blend = height_factor * 0.45 + front_factor * 0.55
    if co.y < -0.02 and co.z < 0.65:
        blend *= 0.15
        
    blend = max(0.0, min(1.0, blend))
    final_col = c_dark.lerp(c_light, blend)
    color_layer.data[i].color = (final_col.x, final_col.y, final_col.z, final_col.w)

body_obj.data.materials.append(mat_body)

mod_sub = body_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_sub.levels = 2
mod_sub.render_levels = 2
for f in mesh.polygons:
    f.use_smooth = True

# ==============================================================================
# BEAK & EYES
# ==============================================================================

# Short, slightly curved salmon-pink beak
bm_beak = bmesh.new()
beak_length = 0.18
ring_segs = 16
length_segs = 10

beak_grid = []
for j in range(length_segs + 1):
    t = j / length_segs
    radius = (0.038 * (1.0 - t ** 0.85)) + 0.003
    y_pos = t * beak_length
    z_drop = -0.025 * (t ** 1.7)
    
    ring = []
    for i in range(ring_segs):
        ang = 2 * math.pi * i / ring_segs
        bx = radius * math.cos(ang) * 0.85
        bz = radius * math.sin(ang) + z_drop
        ring.append(bm_beak.verts.new((bx, y_pos, bz)))
    beak_grid.append(ring)

for j in range(length_segs):
    for i in range(ring_segs):
        v1 = beak_grid[j][i]
        v2 = beak_grid[j][(i + 1) % ring_segs]
        v3 = beak_grid[j + 1][(i + 1) % ring_segs]
        v4 = beak_grid[j + 1][i]
        bm_beak.faces.new((v1, v2, v3, v4))

beak_mesh = bpy.data.meshes.new("BeakMesh")
bm_beak.to_mesh(beak_mesh)
bm_beak.free()

beak_obj = bpy.data.objects.new("Beak", beak_mesh)
beak_obj.location = Vector((0, 0.16, 0.74))
beak_obj.rotation_euler = Euler((math.radians(6), 0, 0))
beak_obj.data.materials.append(mat_beak)

mod_beak = beak_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_beak.levels = 1
for f in beak_mesh.polygons:
    f.use_smooth = True

bpy.context.collection.objects.link(beak_obj)

# Glossy black eyes
for side in [-1, 1]:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=16, radius=0.026, location=(side * 0.09, 0.11, 0.77))
    eye_obj = bpy.context.active_object
    eye_obj.name = f"Eye_{'L' if side==-1 else 'R'}"
    eye_obj.data.materials.append(mat_eye)
    for f in eye_obj.data.polygons:
        f.use_smooth = True

# ==============================================================================
# ELONGATED FOLDED WINGS (FLUSH ALONG BODY FLANKS EXTENDING TOWARD TAIL)
# ==============================================================================

def build_folded_wing(side=-1):
    """Constructs an elongated folded wing flush along the body flank."""
    bm = bmesh.new()
    num_rings = 22
    ring_segs = 14
    wing_grid = []
    
    for r in range(num_rings):
        t = r / (num_rings - 1)  # 0 at shoulder, 1 at wingtip past tail base
        
        # Smooth curved wing path extending from shoulder far back along flank
        x_c = side * (0.17 + 0.065 * math.sin(t * math.pi * 0.7) - 0.12 * (t ** 2))
        y_c = 0.08 - 0.58 * t
        z_c = 0.63 - 0.32 * (t ** 0.85)
        center = Vector((x_c, y_c, z_c))
        
        # Wing cross-sectional dimensions
        height = max(0.012, 0.17 * math.sin((1.0 - t * 0.65) * math.pi * 0.5))
        thickness = max(0.005, 0.045 * (1.0 - 0.82 * t))
        
        ring_verts = []
        for i in range(ring_segs):
            ang = 2 * math.pi * i / ring_segs
            cos_a = math.cos(ang)
            sin_a = math.sin(ang)
            
            # Flatten inner side facing body, rounded outer surface
            w_factor = thickness * 0.35 if (side * cos_a < 0) else thickness * 1.0
            
            dx = cos_a * w_factor
            dz = sin_a * (height * 0.5)
            
            v_pos = center + Vector((dx, 0, dz))
            ring_verts.append(bm.verts.new(v_pos))
            
        wing_grid.append(ring_verts)
        
    for r in range(num_rings - 1):
        for i in range(ring_segs):
            v1 = wing_grid[r][i]
            v2 = wing_grid[r][(i + 1) % ring_segs]
            v3 = wing_grid[r + 1][(i + 1) % ring_segs]
            v4 = wing_grid[r + 1][i]
            bm.faces.new((v1, v2, v3, v4))
            
    bm.faces.new(wing_grid[0])
    bm.faces.new(list(reversed(wing_grid[-1])))
    
    wing_mesh = bpy.data.meshes.new(f"WingMesh_{'L' if side==-1 else 'R'}")
    bm.to_mesh(wing_mesh)
    bm.free()
    
    wing_obj = bpy.data.objects.new(f"Wing_{'L' if side==-1 else 'R'}", wing_mesh)
    wing_obj.data.materials.append(mat_dark)
    for f in wing_mesh.polygons:
        f.use_smooth = True
        
    mod = wing_obj.modifiers.new("Subsurf", 'SUBSURF')
    mod.levels = 2
    mod.render_levels = 2
    bpy.context.collection.objects.link(wing_obj)
    
    # Layered covert feather highlights scattered flush along the upper wing surface
    num_coverts = 10
    for i in range(num_coverts):
        t_pos = 0.08 + 0.48 * (i / num_coverts)
        x_p = side * (0.19 + 0.02 * math.sin(t_pos * math.pi))
        y_p = 0.08 - 0.52 * t_pos
        z_p = 0.63 - 0.30 * (t_pos ** 0.85) + 0.012
        
        bm_patch = bmesh.new()
        pw, pl = 0.026, 0.052
        v1 = bm_patch.verts.new((-pw * 0.5, 0, 0))
        v2 = bm_patch.verts.new((pw * 0.5, 0, 0))
        v3 = bm_patch.verts.new((pw * 0.35, -pl, -0.002))
        v4 = bm_patch.verts.new((-pw * 0.35, -pl, -0.002))
        bm_patch.faces.new((v1, v2, v3, v4))
        
        pmesh = bpy.data.meshes.new(f"HighlightPatch_{i}")
        bm_patch.to_mesh(pmesh)
        bm_patch.free()
        
        p_obj = bpy.data.objects.new(f"Highlight_{'L' if side==-1 else 'R'}_{i}", pmesh)
        p_obj.location = Vector((x_p, y_p, z_p))
        p_obj.rotation_euler = Euler((math.radians(42), math.radians(side * 14), math.radians(-side * 8)))
        p_obj.data.materials.append(mat_white if i % 2 == 0 else mat_dark)
        
        mod_solid = p_obj.modifiers.new("Solidify", 'SOLIDIFY')
        mod_solid.thickness = 0.003
        
        for f in pmesh.polygons:
            f.use_smooth = True
        bpy.context.collection.objects.link(p_obj)

build_folded_wing(side=-1)  # Left wing
build_folded_wing(side=1)   # Right wing

# ==============================================================================
# TAPERED LAYERED FEATHER TAIL FAN
# ==============================================================================

def build_feather_blade(length=0.32, width=0.034):
    """Generates a sleek individual feather blade with central ridge."""
    bm = bmesh.new()
    segs = 8
    
    verts_left = []
    verts_right = []
    verts_center = []
    
    for i in range(segs + 1):
        t = i / segs
        y = -t * length
        w = width * math.sin(t * math.pi * 0.85) if t < 0.85 else width * (1.0 - t) / 0.15 * 0.8
        z_curve = -0.015 * (t ** 1.8)
        z_ridge = 0.003 * math.sin(t * math.pi)
        
        v_l = bm.verts.new((-w * 0.5, y, z_curve))
        v_c = bm.verts.new((0.0, y, z_curve + z_ridge))
        v_r = bm.verts.new((w * 0.5, y, z_curve))
        
        verts_left.append(v_l)
        verts_center.append(v_c)
        verts_right.append(v_r)
        
    for i in range(segs):
        bm.faces.new((verts_left[i], verts_center[i], verts_center[i+1], verts_left[i+1]))
        bm.faces.new((verts_center[i], verts_right[i], verts_right[i+1], verts_center[i+1]))
        
    mesh = bpy.data.meshes.new("FeatherBlade")
    bm.to_mesh(mesh)
    bm.free()
    for f in mesh.polygons:
        f.use_smooth = True
    return mesh

def build_tail_fan():
    """Constructs a tapered fan of overlapping feathers extending naturally from rump."""
    num_rectrices = 12
    tail_base = Vector((0, -0.18, 0.46))
    
    feather_mesh = build_feather_blade(length=0.34, width=0.035)
    
    for i in range(num_rectrices):
        t = i / (num_rectrices - 1)
        angle_deg = (t - 0.5) * 36.0  # Fan spread
        
        feather_obj = bpy.data.objects.new(f"Tail_Rectrix_{i}", feather_mesh)
        feather_obj.location = tail_base + Vector(((t - 0.5) * 0.04, -0.01 * (1.0 - abs(t - 0.5) * 2)**2, 0.0))
        feather_obj.rotation_euler = Euler((math.radians(16), math.radians((t - 0.5) * 6), math.radians(angle_deg)))
        feather_obj.data.materials.append(mat_dark)
        
        mod_solid = feather_obj.modifiers.new("Solidify", 'SOLIDIFY')
        mod_solid.thickness = 0.003
        
        bpy.context.collection.objects.link(feather_obj)
        
    # Overlapping rump coverts base (seamless attachment to body)
    bm_coverts = bmesh.new()
    cov_mesh = build_feather_blade(length=0.16, width=0.06)
    cov_obj = bpy.data.objects.new("Rump_Coverts", cov_mesh)
    cov_obj.location = tail_base + Vector((0, 0.04, 0.02))
    cov_obj.rotation_euler = Euler((math.radians(22), 0, 0))
    cov_obj.data.materials.append(mat_dark)
    
    mod_c_solid = cov_obj.modifiers.new("Solidify", 'SOLIDIFY')
    mod_c_solid.thickness = 0.005
    bpy.context.collection.objects.link(cov_obj)

build_tail_fan()

# ==============================================================================
# LEGS & CLAWED FEET (ORANGE-RED)
# ==============================================================================

def build_foot(side=-1):
    """Constructs orange-red leg and clawed foot in standing pose."""
    leg_objects = []
    
    hip_pos = Vector((side * 0.09, 0.02, 0.38))
    knee_pos = Vector((side * 0.09, 0.03, 0.26))
    ankle_pos = Vector((side * 0.09, 0.05, 0.12))
    
    # Feathered Thigh
    thigh_mesh = create_cylinder_mesh("ThighMesh", radius1=0.042, radius2=0.022, depth=0.12, segments=12)
    thigh_obj = bpy.data.objects.new(f"Thigh_{'L' if side==-1 else 'R'}", thigh_mesh)
    thigh_obj.location = hip_pos.lerp(knee_pos, 0.5)
    thigh_obj.rotation_euler = Euler((math.radians(-10), math.radians(side * 5), 0))
    thigh_obj.data.materials.append(mat_body)
    bpy.context.collection.objects.link(thigh_obj)
    leg_objects.append(thigh_obj)

    # Lower Leg (Tarsus) - Orange Red cylinder
    tarsus_mesh = create_cylinder_mesh("TarsusMesh", radius1=0.012, radius2=0.010, depth=0.14, segments=12)
    tarsus_obj = bpy.data.objects.new(f"Tarsus_{'L' if side==-1 else 'R'}", tarsus_mesh)
    tarsus_obj.location = knee_pos.lerp(ankle_pos, 0.5)
    tarsus_obj.rotation_euler = Euler((math.radians(8), math.radians(-side * 3), 0))
    tarsus_obj.data.materials.append(mat_feet)
    bpy.context.collection.objects.link(tarsus_obj)
    leg_objects.append(tarsus_obj)

    # Ankle Joint
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=12, radius=0.015, location=ankle_pos)
    ankle_obj = bpy.context.active_object
    ankle_obj.name = f"Ankle_{'L' if side==-1 else 'R'}"
    ankle_obj.data.materials.append(mat_feet)
    for f in ankle_obj.data.polygons:
        f.use_smooth = True

    # Toes (3 front, 1 hind hallux)
    toe_configs = [
        (math.radians(-28), 0.13),   # Inner front toe
        (math.radians(0),   0.16),   # Middle front toe
        (math.radians(28),  0.13),   # Outer front toe
        (math.radians(180), 0.10),   # Rear toe (Hallux)
    ]

    for toe_idx, (angle, toe_len) in enumerate(toe_configs):
        bm_toe = bmesh.new()
        segments = 5
        num_sides = 8
        
        ring_verts = []
        for i in range(segments + 1):
            t = i / segments
            knuckle = 0.002 * math.sin(t * math.pi * 3) if t < 0.8 else 0.0
            r = max(0.0025, (0.0095 * (1.0 - t * 0.7)) + knuckle)
            
            fwd = t * toe_len
            drop = -0.018 * (t ** 2) if angle != math.radians(180) else -0.01 * (t ** 2)
            
            dx = fwd * math.sin(angle)
            dy = fwd * math.cos(angle)
            dz = drop
            
            ring = []
            for k in range(num_sides):
                rot_ang = 2 * math.pi * k / num_sides
                rx = r * math.cos(rot_ang)
                ry = r * math.sin(rot_ang)
                
                vx = dx + rx * math.cos(angle)
                vy = dy - rx * math.sin(angle)
                vz = dz + ry
                ring.append(bm_toe.verts.new((vx, vy, vz)))
            ring_verts.append(ring)

        for i in range(segments):
            for k in range(num_sides):
                v1 = ring_verts[i][k]
                v2 = ring_verts[i][(k + 1) % num_sides]
                v3 = ring_verts[i + 1][(k + 1) % num_sides]
                v4 = ring_verts[i + 1][k]
                bm_toe.faces.new((v1, v2, v3, v4))

        # Curved sharp claw tip
        claw_fwd = toe_len + 0.026
        claw_drop = (-0.018 if angle != math.radians(180) else -0.01) - 0.016
        claw_tip = Vector((claw_fwd * math.sin(angle), claw_fwd * math.cos(angle), claw_drop))
        
        v_claw = bm_toe.verts.new(claw_tip)
        for k in range(num_sides):
            v1 = ring_verts[segments][k]
            v2 = ring_verts[segments][(k + 1) % num_sides]
            bm_toe.faces.new((v1, v2, v_claw))

        toe_mesh = bpy.data.meshes.new(f"Toe_{toe_idx}")
        bm_toe.to_mesh(toe_mesh)
        bm_toe.free()
        
        toe_obj = bpy.data.objects.new(f"Toe_{'L' if side==-1 else 'R'}_{toe_idx}", toe_mesh)
        toe_obj.location = ankle_pos
        toe_obj.data.materials.append(mat_feet)
        for f in toe_mesh.polygons:
            f.use_smooth = True
            
        bpy.context.collection.objects.link(toe_obj)
        leg_objects.append(toe_obj)

    return leg_objects

build_foot(side=-1)  # Left foot
build_foot(side=1)   # Right foot

# ==============================================================================
# FINAL SELECTION
# ==============================================================================

bpy.ops.object.select_all(action='DESELECT')
body_obj.select_set(True)
bpy.context.view_layer.objects.active = body_obj
