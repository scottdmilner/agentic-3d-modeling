import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler
import random

# Clear existing objects in scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

random.seed(42)

# ==============================================================================
# MATERIALS SETUP
# ==============================================================================

# 1. Main Body Material (Vertex Color gradient for pale gray head/chest & charcoal back)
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
node_bsdf.inputs['Roughness'].default_value = 0.70
links_body.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

# 2. Dark Charcoal Feathers (Wings & Tail)
mat_dark = bpy.data.materials.new(name="Mat_DarkFeather")
mat_dark.use_nodes = True
bsdf_dark = mat_dark.node_tree.nodes.get("Principled BSDF")
bsdf_dark.inputs['Base Color'].default_value = (0.12, 0.13, 0.15, 1.0)
bsdf_dark.inputs['Roughness'].default_value = 0.60

# 3. White Feather Highlight Material
mat_white = bpy.data.materials.new(name="Mat_WhiteHighlight")
mat_white.use_nodes = True
bsdf_white = mat_white.node_tree.nodes.get("Principled BSDF")
bsdf_white.inputs['Base Color'].default_value = (0.92, 0.93, 0.95, 1.0)
bsdf_white.inputs['Roughness'].default_value = 0.50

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

# 6. Eye Material
mat_eye = bpy.data.materials.new(name="Mat_Eye")
mat_eye.use_nodes = True
bsdf_eye = mat_eye.node_tree.nodes.get("Principled BSDF")
bsdf_eye.inputs['Base Color'].default_value = (0.01, 0.01, 0.01, 1.0)
bsdf_eye.inputs['Roughness'].default_value = 0.05

# ==============================================================================
# STREAMLINED PLUMP BODY & ROUNDED HEAD GEOMETRY
# ==============================================================================

bm_body = bmesh.new()
n_rings = 36
n_points = 28
rings_verts = []

for r in range(n_rings + 1):
    u = r / n_rings
    
    if u < 0.72:
        # Torso and Neck region
        t = u / 0.72
        z = 0.08 + 0.27 * t
        y_c = 0.025 * math.sin(math.pi * t) - 0.012 * (1.0 - t)
        
        rad_scale = math.sin(math.pi * (t ** 0.55))
        r_x = 0.092 * rad_scale
        r_yf = 0.118 * rad_scale
        r_yb = 0.088 * rad_scale
    else:
        # Smoothly rounded head dome
        th = (u - 0.72) / 0.28  # 0 to 1
        z = 0.35 + 0.085 * math.sin(th * math.pi * 0.5)
        y_c = 0.035 + 0.008 * math.sin(th * math.pi)
        
        head_rad = 0.048 * math.cos(th * math.pi * 0.5)
        r_x = max(0.002, head_rad * 0.96)
        r_yf = max(0.002, head_rad * 1.04)
        r_yb = max(0.002, head_rad * 0.90)

    if r == 0:
        v = bm_body.verts.new((0, y_c, z))
        rings_verts.append([v])
    elif r == n_rings:
        v = bm_body.verts.new((0, y_c, z))
        rings_verts.append([v])
    else:
        ring = []
        for i in range(n_points):
            angle = 2 * math.pi * i / n_points
            sin_a = math.sin(angle)
            cos_a = math.cos(angle)
            
            x = r_x * sin_a
            r_y = r_yf if cos_a >= 0 else r_yb
            y = y_c + r_y * cos_a
            
            v = bm_body.verts.new((x, y, z))
            ring.append(v)
        rings_verts.append(ring)

# Connect bottom pole cap
v_bot = rings_verts[0][0]
for i in range(n_points):
    v1 = rings_verts[1][i]
    v2 = rings_verts[1][(i + 1) % n_points]
    bm_body.faces.new((v_bot, v2, v1))

# Connect body rings
for r in range(1, n_rings - 1):
    r1 = rings_verts[r]
    r2 = rings_verts[r + 1]
    for i in range(n_points):
        bm_body.faces.new((r1[i], r1[(i + 1) % n_points], r2[(i + 1) % n_points], r2[i]))

# Connect top head pole cap
v_top = rings_verts[n_rings][0]
r_last = rings_verts[n_rings - 1]
for i in range(n_points):
    v1 = r_last[i]
    v2 = r_last[(i + 1) % n_points]
    bm_body.faces.new((v_top, v1, v2))

body_mesh = bpy.data.meshes.new("BirdBodyMesh")
bm_body.to_mesh(body_mesh)
bm_body.free()

body_obj = bpy.data.objects.new("Bird_Body", body_mesh)
bpy.context.collection.objects.link(body_obj)

# Procedural vertex color gradient (Light pale gray chest/head, dark charcoal back)
color_layer = body_mesh.color_attributes.new(name="Col", type='FLOAT_COLOR', domain='POINT')
c_dark = Vector((0.12, 0.13, 0.15, 1.0))
c_light = Vector((0.86, 0.88, 0.91, 1.0))

for i, v in enumerate(body_mesh.vertices):
    co = v.co
    z_norm = (co.z - 0.08) / 0.35
    y_norm = (co.y + 0.08) / 0.20
    
    # Front-facing and upper head area gets pale color
    front_bias = max(0.0, min(1.0, y_norm * 0.65 + z_norm * 0.45))
    if co.y < -0.01 and co.z < 0.32:
        front_bias *= 0.10
        
    col = c_dark.lerp(c_light, front_bias)
    color_layer.data[i].color = (col.x, col.y, col.z, col.w)

body_obj.data.materials.append(mat_body)
mod_sub = body_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_sub.levels = 2
mod_sub.render_levels = 2

for f in body_mesh.polygons:
    f.use_smooth = True

# ==============================================================================
# SALMON-PINK BEAK & LATERAL EYES
# ==============================================================================

# Short, slightly curved salmon-pink beak aligned smoothly with front profile of skull
bm_beak = bmesh.new()
length_beak = 0.055
rings_beak = 12
segs_beak = 12

beak_grid = []
for r in range(rings_beak + 1):
    t = r / rings_beak
    rad_x = 0.0125 * (1.0 - t ** 0.8) + 0.0008
    rad_z = 0.0140 * (1.0 - t ** 0.8) + 0.0008
    y = t * length_beak
    z_drop = -0.007 * (t ** 1.6)
    
    ring = []
    for i in range(segs_beak):
        ang = 2 * math.pi * i / segs_beak
        bx = rad_x * math.cos(ang)
        bz = rad_z * math.sin(ang) + z_drop
        ring.append(bm_beak.verts.new((bx, y, bz)))
    beak_grid.append(ring)

for r in range(rings_beak):
    for i in range(segs_beak):
        bm_beak.faces.new((
            beak_grid[r][i],
            beak_grid[r][(i + 1) % segs_beak],
            beak_grid[r + 1][(i + 1) % segs_beak],
            beak_grid[r + 1][i]
        ))

bm_beak.faces.new(list(reversed(beak_grid[0])))
bm_beak.faces.new(beak_grid[rings_beak])

beak_mesh = bpy.data.meshes.new("BeakMesh")
bm_beak.to_mesh(beak_mesh)
bm_beak.free()

beak_obj = bpy.data.objects.new("Beak", beak_mesh)
beak_obj.location = Vector((0, 0.078, 0.392))
beak_obj.rotation_euler = Euler((math.radians(-8), 0, 0))
beak_obj.data.materials.append(mat_beak)
beak_obj.modifiers.new("Subsurf", 'SUBSURF').levels = 1
for f in beak_mesh.polygons:
    f.use_smooth = True
bpy.context.collection.objects.link(beak_obj)

# Embedded Eyes placed naturally on the LATERAL sides of head mesh
for side in [-1, 1]:
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=16, ring_count=16, radius=0.0095,
        location=(side * 0.041, 0.046, 0.396)
    )
    eye_obj = bpy.context.active_object
    eye_obj.name = f"Eye_{'L' if side==-1 else 'R'}"
    eye_obj.data.materials.append(mat_eye)
    for f in eye_obj.data.polygons:
        f.use_smooth = True

# ==============================================================================
# SOLID, SMOOTH FOLDED WINGS (HUGGING BODY SIDES)
# ==============================================================================

def create_folded_wing_volume(side=-1):
    """Creates a smooth, solid continuous folded wing mesh hugging the torso contour."""
    bm = bmesh.new()
    steps = 18
    ring_segs = 12
    rings = []
    
    for s in range(steps + 1):
        t = s / steps
        
        if t < 0.35:
            # Upper shoulder mantle segment
            t_sub = t / 0.35
            wx = side * (0.058 + 0.026 * math.sin(t_sub * math.pi * 0.5))
            wy = 0.05 - 0.11 * t_sub
            wz = 0.32 - 0.04 * t_sub
            w_thick = 0.020 * math.sin((t_sub + 0.2) * math.pi * 0.6)
            w_height = 0.042 * (0.75 + 0.25 * math.sin(t_sub * math.pi))
        else:
            # Primary & secondary flight feather taper reaching back toward tail
            t_sub = (t - 0.35) / 0.65
            wx = side * (0.084 - 0.062 * (t_sub ** 0.85))
            wy = -0.06 - 0.16 * t_sub
            wz = 0.28 - 0.11 * t_sub
            w_thick = max(0.003, 0.020 * (1.0 - t_sub) + 0.002)
            w_height = max(0.007, 0.042 * (1.0 - 0.72 * t_sub))
            
        pos = Vector((wx, wy, wz))
        
        ring = []
        for i in range(ring_segs):
            ang = 2 * math.pi * i / ring_segs
            cx = math.cos(ang)
            cz = math.sin(ang)
            
            # Flatten inner side (facing body) and contour outer surface
            rx_val = w_thick * (0.45 if cx * side < 0 else 1.0)
            rz_val = w_height * 0.5
            
            pt = pos + Vector((side * cx * rx_val, 0, cz * rz_val))
            ring.append(bm.verts.new(pt))
        rings.append(ring)
        
    for s in range(steps):
        r1 = rings[s]
        r2 = rings[s + 1]
        for i in range(ring_segs):
            bm.faces.new((r1[i], r1[(i + 1) % ring_segs], r2[(i + 1) % ring_segs], r2[i]))
            
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[steps])
    
    mesh = bpy.data.meshes.new(f"FoldedWingMesh_{'L' if side==-1 else 'R'}")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_wing_covert_plate(side=-1, is_highlight=False):
    """Creates a smooth layered covert panel fitting flush on top of the main wing surface."""
    bm = bmesh.new()
    steps = 10
    ring_segs = 8
    rings = []
    
    y_shift = -0.02 if is_highlight else 0.0
    z_shift = -0.01 if is_highlight else 0.0
    x_off = 0.004 if is_highlight else 0.002
    
    for s in range(steps + 1):
        t = s / steps
        wx = side * (0.062 + 0.024 * math.sin(t * math.pi * 0.8) + x_off)
        wy = 0.035 - 0.12 * t + y_shift
        wz = 0.315 - 0.05 * t + z_shift
        
        w_thick = max(0.002, 0.010 * math.sin(t * math.pi))
        w_height = max(0.006, 0.025 * math.sin(t * math.pi))
        pos = Vector((wx, wy, wz))
        
        ring = []
        for i in range(ring_segs):
            ang = 2 * math.pi * i / ring_segs
            cx = math.cos(ang)
            cz = math.sin(ang)
            pt = pos + Vector((side * cx * w_thick, 0, cz * w_height))
            ring.append(bm.verts.new(pt))
        rings.append(ring)
        
    for s in range(steps):
        r1 = rings[s]
        r2 = rings[s + 1]
        for i in range(ring_segs):
            bm.faces.new((r1[i], r1[(i + 1) % ring_segs], r2[(i + 1) % ring_segs], r2[i]))
            
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[steps])
    
    mesh = bpy.data.meshes.new(f"WingCovert_{'HL' if is_highlight else 'Base'}_{'L' if side==-1 else 'R'}")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

for side in [-1, 1]:
    # Main dark wing volume
    wing_m = create_folded_wing_volume(side=side)
    wing_obj = bpy.data.objects.new(f"Wing_Main_{'L' if side==-1 else 'R'}", wing_m)
    wing_obj.data.materials.append(mat_dark)
    wing_obj.modifiers.new("Subsurf", 'SUBSURF').levels = 2
    for f in wing_m.polygons:
        f.use_smooth = True
    bpy.context.collection.objects.link(wing_obj)
    
    # Sleek dark covert shell overlay
    covert_m = create_wing_covert_plate(side=side, is_highlight=False)
    covert_obj = bpy.data.objects.new(f"Wing_Covert_{'L' if side==-1 else 'R'}", covert_m)
    covert_obj.data.materials.append(mat_dark)
    covert_obj.modifiers.new("Subsurf", 'SUBSURF').levels = 1
    for f in covert_m.polygons:
        f.use_smooth = True
    bpy.context.collection.objects.link(covert_obj)

    # Sleek white highlight wing band overlay
    hl_m = create_wing_covert_plate(side=side, is_highlight=True)
    hl_obj = bpy.data.objects.new(f"Wing_Highlight_{'L' if side==-1 else 'R'}", hl_m)
    hl_obj.data.materials.append(mat_white)
    hl_obj.modifiers.new("Subsurf", 'SUBSURF').levels = 1
    for f in hl_m.polygons:
        f.use_smooth = True
    bpy.context.collection.objects.link(hl_obj)

# ==============================================================================
# UNIFIED TAIL FAN
# ==============================================================================

def create_feather_blade_mesh(name, length=0.15, width=0.028, curvature=0.003):
    """Generates a smooth feather blade mesh along +Y axis."""
    bm = bmesh.new()
    segments = 6
    rows = []
    for i in range(segments + 1):
        t = i / segments
        y = t * length
        w = width * math.sin(math.pi * (t ** 0.6)) if t > 0 else 0.002
        z = -curvature * (t ** 1.5)
        
        v_mid = bm.verts.new((0, y, z + 0.001))
        v_l = bm.verts.new((-w * 0.5, y, z))
        v_r = bm.verts.new((w * 0.5, y, z))
        rows.append((v_mid, v_l, v_r))
        
    for i in range(segments):
        m1, l1, r1 = rows[i]
        m2, l2, r2 = rows[i + 1]
        bm.faces.new((m1, m2, l2, l1))
        bm.faces.new((m1, r1, r2, m2))
        
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for f in mesh.polygons:
        f.use_smooth = True
    return mesh

f_tail_mesh = create_feather_blade_mesh("FeatherTail", length=0.14, width=0.028, curvature=0.002)
n_tail = 10

for i in range(n_tail):
    t = i / (n_tail - 1)
    spread_angle = math.radians((t - 0.5) * 28)
    
    x_pos = (t - 0.5) * 0.032
    y_pos = -0.09 - 0.008 * (1.0 - math.cos((t - 0.5) * math.pi))
    z_pos = 0.20 - 0.003 * abs(i - (n_tail - 1) / 2.0)
    
    t_obj = bpy.data.objects.new(f"TailFeather_{i}", f_tail_mesh)
    t_obj.location = Vector((x_pos, y_pos, z_pos))
    t_obj.rotation_euler = Euler((
        math.radians(-5),
        math.radians((t - 0.5) * 3),
        math.radians(180) + spread_angle
    ))
    t_obj.data.materials.append(mat_dark)
    bpy.context.collection.objects.link(t_obj)

# ==============================================================================
# CONTINUOUS LEGS & ORANGE-RED FEET WITH CLAWED TOES
# ==============================================================================

def build_leg(side=-1):
    """Builds a continuous leg structure anchored into body down to clawed toes."""
    bm = bmesh.new()
    
    # 1. Main Leg Shaft Nodes
    nodes = [
        (Vector((side * 0.040, 0.005, 0.170)), 0.020),  # Embedded upper thigh root
        (Vector((side * 0.042, 0.012, 0.125)), 0.015),  # Lower thigh
        (Vector((side * 0.044, 0.020, 0.080)), 0.008),  # Knee joint
        (Vector((side * 0.046, 0.025, 0.028)), 0.006),  # Ankle joint
    ]
    
    segs = 10
    rings = []
    for pos, rad in nodes:
        ring = []
        for i in range(segs):
            ang = 2 * math.pi * i / segs
            rx = rad * math.cos(ang)
            ry = rad * math.sin(ang)
            ring.append(bm.verts.new(pos + Vector((rx, ry, 0))))
        rings.append(ring)
        
    for r in range(len(rings) - 1):
        r1 = rings[r]
        r2 = rings[r + 1]
        for i in range(segs):
            bm.faces.new((r1[i], r1[(i + 1) % segs], r2[(i + 1) % segs], r2[i]))
            
    bm.faces.new(list(reversed(rings[0])))
    
    # 2. Four Clawed Toes branching seamlessly from Ankle
    ankle_pos = nodes[-1][0]
    toe_angles = [
        (math.radians(-26), 0.050),  # Inner front toe
        (math.radians(0),   0.062),  # Middle front toe
        (math.radians(26),  0.050),  # Outer front toe
        (math.radians(180), 0.036),  # Rear hallux
    ]
    
    for toe_idx, (ang, toe_len) in enumerate(toe_angles):
        toe_segs = 5
        toe_sides = 8
        toe_rings = []
        
        for i in range(toe_segs + 1):
            t = i / toe_segs
            knuckle = 0.0007 * math.sin(t * math.pi * 2) if t < 0.8 else 0.0
            r = max(0.0012, 0.0042 * (1.0 - t * 0.65) + knuckle)
            
            fwd = t * toe_len
            drop = -0.024 * (t ** 1.4) if ang != math.radians(180) else -0.012 * (t ** 1.4)
            
            t_ring = []
            for k in range(toe_sides):
                rot_ang = 2 * math.pi * k / toe_sides
                rx = r * math.cos(rot_ang)
                ry = r * math.sin(rot_ang)
                
                vx = ankle_pos.x + fwd * math.sin(ang) + rx * math.cos(ang)
                vy = ankle_pos.y + fwd * math.cos(ang) - rx * math.sin(ang)
                vz = ankle_pos.z + drop + ry
                t_ring.append(bm.verts.new((vx, vy, vz)))
            toe_rings.append(t_ring)
            
        for i in range(toe_segs):
            for k in range(toe_sides):
                bm.faces.new((
                    toe_rings[i][k],
                    toe_rings[i][(k + 1) % toe_sides],
                    toe_rings[i + 1][(k + 1) % toe_sides],
                    toe_rings[i + 1][k]
                ))
                
        # Sharp claw tip cone
        claw_fwd = toe_len + 0.009
        claw_drop = (-0.024 if ang != math.radians(180) else -0.012) - 0.005
        v_claw = bm.verts.new((
            ankle_pos.x + claw_fwd * math.sin(ang),
            ankle_pos.y + claw_fwd * math.cos(ang),
            ankle_pos.z + claw_drop
        ))
        
        for k in range(toe_sides):
            bm.faces.new((toe_rings[toe_segs][k], toe_rings[toe_segs][(k + 1) % toe_sides], v_claw))
            
    leg_mesh = bpy.data.meshes.new(f"LegMesh_{'L' if side==-1 else 'R'}")
    bm.to_mesh(leg_mesh)
    bm.free()
    
    leg_obj = bpy.data.objects.new(f"Leg_{'L' if side==-1 else 'R'}", leg_mesh)
    leg_obj.data.materials.append(mat_feet)
    for f in leg_mesh.polygons:
        f.use_smooth = True
    bpy.context.collection.objects.link(leg_obj)

build_leg(side=-1)  # Left Leg
build_leg(side=1)   # Right Leg

# ==============================================================================
# FINAL SCENE ACTIVATION
# ==============================================================================

bpy.ops.object.select_all(action='DESELECT')
body_obj.select_set(True)
bpy.context.view_layer.objects.active = body_obj
