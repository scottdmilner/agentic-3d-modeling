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

# 6. Eye Material
mat_eye = bpy.data.materials.new(name="Mat_Eye")
mat_eye.use_nodes = True
bsdf_eye = mat_eye.node_tree.nodes.get("Principled BSDF")
bsdf_eye.inputs['Base Color'].default_value = (0.01, 0.01, 0.01, 1.0)
bsdf_eye.inputs['Roughness'].default_value = 0.05

# ==============================================================================
# HELPER MESH GENERATORS
# ==============================================================================

def create_feather_blade_mesh(name, length=0.12, width=0.03, curvature=0.006):
    """Generates a sleek, contoured feather blade mesh along +Y axis."""
    bm = bmesh.new()
    segments = 6
    rows = []
    for i in range(segments + 1):
        t = i / segments
        y = t * length
        w = width * math.sin(math.pi * (t ** 0.6)) if t > 0 else 0.002
        z = -curvature * (t ** 1.5)
        
        v_mid = bm.verts.new((0, y, z + 0.0015))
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

# ==============================================================================
# BIRD STREAMLINED BODY & HEAD GEOMETRY
# ==============================================================================

def body_profile(u):
    """Analytic smooth profile functions for bird torso, neck, and head."""
    b_torso = math.exp(-((u - 0.40) / 0.28) ** 2)
    b_head = math.exp(-((u - 0.88) / 0.12) ** 2)
    
    r_x = 0.088 * b_torso + 0.042 * b_head
    r_yf = 0.105 * b_torso + 0.048 * b_head
    r_yb = 0.085 * b_torso + 0.042 * b_head
    
    taper = math.sin(math.pi * u) ** 0.35
    r_x *= taper
    r_yf *= taper
    r_yb *= taper
    
    y_c = -0.03 + 0.07 * math.sin(math.pi * (u ** 0.8)) * (1.0 - 0.2 * u)
    return y_c, max(0.005, r_x), max(0.005, r_yf), max(0.005, r_yb)

bm_body = bmesh.new()
n_rings = 32
n_points = 24
rings_verts = []

for r in range(n_rings + 1):
    u = r / n_rings
    z = 0.10 + 0.34 * u
    y_c, r_x, r_yf, r_yb = body_profile(u)
    
    if r == 0 or r == n_rings:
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

# Connect bottom pole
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

# Connect top pole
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

# Procedural vertex color gradient (Light gray chest/head to dark charcoal back)
color_layer = body_mesh.color_attributes.new(name="Col", type='FLOAT_COLOR', domain='POINT')
c_dark = Vector((0.12, 0.13, 0.15, 1.0))
c_light = Vector((0.85, 0.86, 0.90, 1.0))

for i, v in enumerate(body_mesh.vertices):
    co = v.co
    z_norm = (co.z - 0.10) / 0.34
    y_norm = (co.y + 0.10) / 0.20
    front_bias = max(0.0, min(1.0, y_norm * 0.7 + z_norm * 0.3))
    
    if co.y < -0.02 and co.z < 0.32:
        front_bias *= 0.15
        
    col = c_dark.lerp(c_light, front_bias)
    color_layer.data[i].color = (col.x, col.y, col.z, col.w)

body_obj.data.materials.append(mat_body)

mod_sub = body_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_sub.levels = 2
mod_sub.render_levels = 2
for f in body_mesh.polygons:
    f.use_smooth = True

# ==============================================================================
# SALMON-PINK BEAK & EMBEDDED EYES
# ==============================================================================

# Short, slightly curved salmon-pink beak snug against head front
bm_beak = bmesh.new()
length_beak = 0.065
segs_beak = 12
rings_beak = 10

beak_grid = []
for r in range(rings_beak + 1):
    t = r / rings_beak
    rad = 0.016 * (1.0 - t ** 0.75) + 0.001
    y = t * length_beak
    z_drop = -0.010 * (t ** 1.8)
    
    ring = []
    for i in range(segs_beak):
        ang = 2 * math.pi * i / segs_beak
        bx = rad * 0.8 * math.cos(ang)
        bz = rad * math.sin(ang) + z_drop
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

bm_beak.faces.new(beak_grid[rings_beak])
beak_mesh = bpy.data.meshes.new("BeakMesh")
bm_beak.to_mesh(beak_mesh)
bm_beak.free()

beak_obj = bpy.data.objects.new("Beak", beak_mesh)
beak_obj.location = Vector((0, 0.065, 0.395))
beak_obj.rotation_euler = Euler((math.radians(-5), 0, 0))
beak_obj.data.materials.append(mat_beak)
beak_obj.modifiers.new("Subsurf", 'SUBSURF').levels = 1
for f in beak_mesh.polygons:
    f.use_smooth = True
bpy.context.collection.objects.link(beak_obj)

# Embedded Eyes in natural head sockets
for side in [-1, 1]:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=16, radius=0.010, location=(side * 0.027, 0.042, 0.405))
    eye_obj = bpy.context.active_object
    eye_obj.name = f"Eye_{'L' if side==-1 else 'R'}"
    eye_obj.data.materials.append(mat_eye)
    for f in eye_obj.data.polygons:
        f.use_smooth = True

# ==============================================================================
# FLAT, LAYERED TAIL FAN (HORIZONTAL EXTENSION)
# ==============================================================================

# Tail root wedge connecting smoothly to torso rear
bm_tbase = bmesh.new()
bmesh.ops.create_cone(bm_tbase, cap_ends=True, radius1=0.035, radius2=0.012, depth=0.10, segments=12)
tbase_mesh = bpy.data.meshes.new("TailBaseMesh")
bm_tbase.to_mesh(tbase_mesh)
bm_tbase.free()

tbase_obj = bpy.data.objects.new("TailBase", tbase_mesh)
tbase_obj.location = Vector((0, -0.10, 0.205))
tbase_obj.rotation_euler = Euler((math.radians(-85), 0, 0))
tbase_obj.scale = Vector((1.1, 0.4, 1.0))
tbase_obj.data.materials.append(mat_dark)
bpy.context.collection.objects.link(tbase_obj)

# Flat, horizontal fanned tail feathers extending backward (-Y)
f_tail_mesh = create_feather_blade_mesh("FeatherTail", length=0.15, width=0.030, curvature=0.002)
n_tail = 12

for i in range(n_tail):
    t = i / (n_tail - 1)
    spread_angle = math.radians((t - 0.5) * 36)
    
    # Root position on rear base
    x_pos = (t - 0.5) * 0.038
    y_pos = -0.10 - 0.012 * (1.0 - math.cos((t - 0.5) * math.pi))
    z_pos = 0.205 - 0.003 * abs(i - (n_tail - 1) / 2.0)
    
    t_obj = bpy.data.objects.new(f"TailFeather_{i}", f_tail_mesh)
    t_obj.location = Vector((x_pos, y_pos, z_pos))
    
    # Rotate feather so local +Y points in -Y (backward) with slight downward slant and fan spread
    t_obj.rotation_euler = Euler((
        math.radians(-6),
        math.radians((t - 0.5) * 4),
        math.radians(180) + spread_angle
    ))
    t_obj.data.materials.append(mat_dark)
    bpy.context.collection.objects.link(t_obj)

# ==============================================================================
# FLUSH, LAYERED FOLDED WINGS HUGGING BODY SIDES
# ==============================================================================

def create_wing_mantle_mesh(side=-1):
    """Sculpted wing mantle volume fitted tightly against the body torso."""
    bm = bmesh.new()
    steps = 14
    ring_segs = 12
    rings = []
    
    for step in range(steps + 1):
        t = step / steps
        px = side * (0.058 + 0.012 * math.sin(math.pi * t) - 0.022 * (t ** 2))
        py = 0.03 - 0.24 * t
        pz = 0.32 - 0.13 * t
        pos = Vector((px, py, pz))
        
        rad = max(0.003, 0.028 * math.sin(math.pi * (t ** 0.5)) if t > 0 else 0.004)
        ring = []
        for i in range(ring_segs):
            ang = 2 * math.pi * i / ring_segs
            rx = rad * 0.40 * math.cos(ang)
            rz = rad * math.sin(ang)
            ring.append(bm.verts.new(pos + Vector((rx, 0, rz))))
        rings.append(ring)
        
    for step in range(steps):
        r1 = rings[step]
        r2 = rings[step + 1]
        for i in range(ring_segs):
            bm.faces.new((r1[i], r1[(i + 1) % ring_segs], r2[(i + 1) % ring_segs], r2[i]))
            
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[steps])
    
    mesh = bpy.data.meshes.new(f"WingMantle_{'L' if side==-1 else 'R'}")
    bm.to_mesh(mesh)
    bm.free()
    for f in mesh.polygons:
        f.use_smooth = True
    return mesh

def build_wing(side=-1):
    """Builds a flush folded wing with layered flight feathers hugging body sides."""
    # Mantle volume attached cleanly at shoulder
    m_mesh = create_wing_mantle_mesh(side=side)
    m_obj = bpy.data.objects.new(f"WingMantleObj_{'L' if side==-1 else 'R'}", m_mesh)
    m_obj.data.materials.append(mat_dark)
    bpy.context.collection.objects.link(m_obj)
    
    # Layered Feathers flush along wing surface contour
    f_long = create_feather_blade_mesh("FeatherLong", length=0.13, width=0.025, curvature=0.004)
    f_med = create_feather_blade_mesh("FeatherMed", length=0.09, width=0.022, curvature=0.003)
    f_short = create_feather_blade_mesh("FeatherShort", length=0.055, width=0.018, curvature=0.002)
    
    configs = [
        (f_long, 8, 0.35, 0.98, 0.001, -0.003, 0.0),    # Primaries
        (f_med, 8, 0.15, 0.75, 0.003, 0.001, 0.10),    # Secondaries
        (f_short, 10, 0.04, 0.55, 0.005, 0.005, 0.40),  # Greater Coverts (with highlights)
        (f_short, 9, 0.00, 0.38, 0.006, 0.008, 0.50),  # Lesser Coverts (with highlights)
    ]
    
    for layer_idx, (f_mesh, count, t_start, t_end, x_off, z_off, white_prob) in enumerate(configs):
        for i in range(count):
            t = t_start + (t_end - t_start) * (i / max(1, count - 1))
            
            px = side * (0.058 + 0.012 * math.sin(math.pi * t) - 0.022 * (t ** 2) + x_off)
            py = 0.03 - 0.24 * t
            pz = 0.32 - 0.13 * t + z_off
            pos = Vector((px, py, pz))
            
            t_next = min(1.0, t + 0.08)
            p_next = Vector((
                side * (0.058 + 0.012 * math.sin(math.pi * t_next) - 0.022 * (t_next ** 2) + x_off),
                0.03 - 0.24 * t_next,
                0.32 - 0.13 * t_next + z_off
            ))
            
            fwd = (p_next - pos).normalized()
            up = Vector((side * 0.4, 0.0, 0.9)).normalized()
            right = fwd.cross(up).normalized()
            up = right.cross(fwd).normalized()
            
            mat_rot = Matrix((
                (right.x, fwd.x, up.x),
                (right.y, fwd.y, up.y),
                (right.z, fwd.z, up.z)
            )).to_4x4()
            
            f_obj = bpy.data.objects.new(f"WingFeather_{'L' if side==-1 else 'R'}_{layer_idx}_{i}", f_mesh)
            f_obj.matrix_world = Matrix.Translation(pos) @ mat_rot
            f_obj.rotation_euler.rotate(Euler((
                math.radians(random.uniform(-2, 2)),
                math.radians(random.uniform(-2, 2)),
                math.radians(random.uniform(-2, 2))
            )))
            
            if random.random() < white_prob:
                f_obj.data.materials.append(mat_white)
            else:
                f_obj.data.materials.append(mat_dark)
                
            bpy.context.collection.objects.link(f_obj)

build_wing(side=-1) # Left Wing
build_wing(side=1)  # Right Wing

# ==============================================================================
# CONTINUOUS UNIFIED LEGS & ORANGE-RED FEET WITH CLAWED TOES
# ==============================================================================

def build_leg(side=-1):
    """Builds a continuous, fully-connected leg structure anchored into torso down to clawed toes."""
    bm = bmesh.new()
    
    # 1. Main Leg Shaft Nodes (Thigh embedded inside body -> Knee -> Tarsus -> Ankle)
    nodes = [
        (Vector((side * 0.040, 0.005, 0.170)), 0.022),  # Root deep inside body mesh
        (Vector((side * 0.042, 0.012, 0.125)), 0.017),  # Thigh exit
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
    
    # 2. Four Clawed Toes branching seamlessly from Ankle node
    ankle_pos = nodes[-1][0]
    toe_angles = [
        (math.radians(-28), 0.052),  # Inner front toe
        (math.radians(0),   0.065),  # Middle front toe
        (math.radians(28),  0.052),  # Outer front toe
        (math.radians(180), 0.038),  # Rear hallux
    ]
    
    for toe_idx, (ang, toe_len) in enumerate(toe_angles):
        toe_segs = 5
        toe_sides = 8
        toe_rings = []
        
        for i in range(toe_segs + 1):
            t = i / toe_segs
            knuckle = 0.0008 * math.sin(t * math.pi * 2) if t < 0.8 else 0.0
            r = max(0.0012, 0.0045 * (1.0 - t * 0.65) + knuckle)
            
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
                bm.faces.new((toe_rings[i][k], toe_rings[i][(k + 1) % toe_sides], toe_rings[i + 1][(k + 1) % toe_sides], toe_rings[i + 1][k]))
                
        # Sharp claw tip cone
        claw_fwd = toe_len + 0.010
        claw_drop = (-0.024 if ang != math.radians(180) else -0.012) - 0.006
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

build_leg(side=-1) # Left Leg
build_leg(side=1)  # Right Leg

# ==============================================================================
# FINAL SCENE ACTIVATION
# ==============================================================================

bpy.ops.object.select_all(action='DESELECT')
body_obj.select_set(True)
bpy.context.view_layer.objects.active = body_obj
