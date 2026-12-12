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

def create_cylinder_mesh(name, radius1=0.015, radius2=0.012, depth=0.2, segments=12):
    """Generates a parametric tapered cylinder mesh cleanly."""
    bm = bmesh.new()
    half_d = depth / 2.0
    
    r1_verts = [bm.verts.new((radius1 * math.cos(2 * math.pi * i / segments), radius1 * math.sin(2 * math.pi * i / segments), -half_d)) for i in range(segments)]
    r2_verts = [bm.verts.new((radius2 * math.cos(2 * math.pi * i / segments), radius2 * math.sin(2 * math.pi * i / segments), half_d)) for i in range(segments)]
    
    for i in range(segments):
        bm.faces.new((r1_verts[i], r1_verts[(i + 1) % segments], r2_verts[(i + 1) % segments], r2_verts[i]))
        
    bm.faces.new(list(reversed(r1_verts)))
    bm.faces.new(r2_verts)
    
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for f in mesh.polygons:
        f.use_smooth = True
    return mesh

def create_feather_blade_mesh(name, length=0.12, width=0.03, curvature=0.006):
    """Generates a sleek, contoured feather blade mesh."""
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
    b_torso = math.exp(-((u - 0.35) / 0.28) ** 2)
    b_head = math.exp(-((u - 0.88) / 0.12) ** 2)
    
    r_x = 0.085 * b_torso + 0.050 * b_head
    r_yf = 0.100 * b_torso + 0.054 * b_head
    r_yb = 0.082 * b_torso + 0.048 * b_head
    
    taper = math.sin(math.pi * u) ** 0.35
    r_x *= taper
    r_yf *= taper
    r_yb *= taper
    
    y_c = -0.04 + 0.08 * math.sin(math.pi * (u ** 0.8)) * (1.0 - 0.3 * u)
    return y_c, max(0.002, r_x), max(0.002, r_yf), max(0.002, r_yb)

bm_body = bmesh.new()
n_rings = 32
n_points = 24
rings_verts = []

for r in range(n_rings + 1):
    u = r / n_rings
    z = 0.11 + 0.34 * u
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
c_light = Vector((0.82, 0.84, 0.88, 1.0))

for i, v in enumerate(body_mesh.vertices):
    co = v.co
    z_norm = (co.z - 0.11) / 0.34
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
# SALMON-PINK BEAK & EYE MESHES
# ==============================================================================

bm_beak = bmesh.new()
length_beak = 0.075
segs_beak = 12
rings_beak = 10

beak_grid = []
for r in range(rings_beak + 1):
    t = r / rings_beak
    rad = 0.018 * (1.0 - t ** 0.75) + 0.001
    y = t * length_beak
    z_drop = -0.012 * (t ** 1.8)
    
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
beak_obj.location = Vector((0, 0.065, 0.40))
beak_obj.rotation_euler = Euler((math.radians(-5), 0, 0))
beak_obj.data.materials.append(mat_beak)
beak_obj.modifiers.new("Subsurf", 'SUBSURF').levels = 1
for f in beak_mesh.polygons:
    f.use_smooth = True
bpy.context.collection.objects.link(beak_obj)

# Eyes (Dark glossy spheres)
for side in [-1, 1]:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=16, radius=0.012, location=(side * 0.042, 0.045, 0.415))
    eye_obj = bpy.context.active_object
    eye_obj.name = f"Eye_{'L' if side==-1 else 'R'}"
    eye_obj.data.materials.append(mat_eye)
    for f in eye_obj.data.polygons:
        f.use_smooth = True

# ==============================================================================
# FLUSH FOLDED WINGS & DEFINED TAIL
# ==============================================================================

def create_wing_mantle_mesh(side=-1):
    """Sculpted wing mantle volume flush against the body side."""
    bm = bmesh.new()
    steps = 12
    ring_segs = 12
    rings = []
    
    for step in range(steps + 1):
        t = step / steps
        px = side * (0.075 + 0.02 * math.sin(math.pi * t) - 0.05 * (t ** 2))
        py = 0.05 - 0.31 * t
        pz = 0.34 - 0.18 * t
        pos = Vector((px, py, pz))
        
        rad = max(0.003, 0.035 * math.sin(math.pi * (t ** 0.5)) if t > 0 else 0.005)
        ring = []
        for i in range(ring_segs):
            ang = 2 * math.pi * i / ring_segs
            rx = rad * 0.45 * math.cos(ang)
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
    """Builds a flush folded wing with layered overlapping flight feathers."""
    # Mantle volume
    m_mesh = create_wing_mantle_mesh(side=side)
    m_obj = bpy.data.objects.new(f"WingMantleObj_{'L' if side==-1 else 'R'}", m_mesh)
    m_obj.data.materials.append(mat_dark)
    bpy.context.collection.objects.link(m_obj)
    
    # Layered Feathers flush to wing surface
    f_long = create_feather_blade_mesh("FeatherLong", length=0.14, width=0.028, curvature=0.006)
    f_med = create_feather_blade_mesh("FeatherMed", length=0.10, width=0.024, curvature=0.005)
    f_short = create_feather_blade_mesh("FeatherShort", length=0.06, width=0.020, curvature=0.004)
    
    configs = [
        (f_long, 7, 0.40, 0.98, 0.002, -0.005, 0.0),    # Primaries
        (f_med, 8, 0.20, 0.75, 0.004, 0.002, 0.10),    # Secondaries
        (f_short, 10, 0.05, 0.55, 0.006, 0.008, 0.35),  # Greater Coverts (with highlights)
        (f_short, 9, 0.00, 0.40, 0.008, 0.012, 0.45),  # Lesser Coverts (with highlights)
    ]
    
    for layer_idx, (f_mesh, count, t_start, t_end, x_off, z_off, white_prob) in enumerate(configs):
        for i in range(count):
            t = t_start + (t_end - t_start) * (i / max(1, count - 1))
            
            px = side * (0.075 + 0.02 * math.sin(math.pi * t) - 0.045 * (t ** 2) + x_off)
            py = 0.05 - 0.31 * t
            pz = 0.34 - 0.18 * t + z_off
            pos = Vector((px, py, pz))
            
            t_next = min(1.0, t + 0.1)
            p_next = Vector((
                side * (0.075 + 0.02 * math.sin(math.pi * t_next) - 0.045 * (t_next ** 2) + x_off),
                0.05 - 0.31 * t_next,
                0.34 - 0.18 * t_next + z_off
            ))
            
            fwd = (p_next - pos).normalized()
            out = Vector((side * 0.8, 0.2, 0.4)).normalized()
            right = fwd.cross(out).normalized()
            up = right.cross(fwd).normalized()
            
            mat_rot = Matrix((
                (right.x, fwd.x, up.x),
                (right.y, fwd.y, up.y),
                (right.z, fwd.z, up.z)
            )).to_4x4()
            
            f_obj = bpy.data.objects.new(f"WingFeather_{'L' if side==-1 else 'R'}_{layer_idx}_{i}", f_mesh)
            f_obj.matrix_world = Matrix.Translation(pos) @ mat_rot
            f_obj.rotation_euler.rotate(Euler((
                math.radians(random.uniform(-3, 3)),
                math.radians(random.uniform(-3, 3)),
                math.radians(random.uniform(-3, 3))
            )))
            
            if random.random() < white_prob:
                f_obj.data.materials.append(mat_white)
            else:
                f_obj.data.materials.append(mat_dark)
                
            bpy.context.collection.objects.link(f_obj)

build_wing(side=-1) # Left Wing
build_wing(side=1)  # Right Wing

# Defined Tail Structure
bm_tbase = bmesh.new()
bmesh.ops.create_cone(bm_tbase, cap_ends=True, radius1=0.038, radius2=0.01, depth=0.16, segments=12)
tbase_mesh = bpy.data.meshes.new("TailBaseMesh")
bm_tbase.to_mesh(tbase_mesh)
bm_tbase.free()

tbase_obj = bpy.data.objects.new("TailBase", tbase_mesh)
tbase_obj.location = Vector((0, -0.15, 0.19))
tbase_obj.rotation_euler = Euler((math.radians(78), 0, 0))
tbase_obj.scale = Vector((1.0, 0.35, 1.0))
tbase_obj.data.materials.append(mat_dark)
bpy.context.collection.objects.link(tbase_obj)

f_tail_mesh = create_feather_blade_mesh("FeatherTail", length=0.16, width=0.026, curvature=0.003)
n_tail = 10
for i in range(n_tail):
    t = i / (n_tail - 1)
    angle_fan = math.radians((t - 0.5) * 26)
    
    pos = Vector((
        (t - 0.5) * 0.035,
        -0.12 - 0.02 * math.cos((t - 0.5) * math.pi),
        0.20 - 0.01 * abs(t - 0.5)
    ))
    
    t_obj = bpy.data.objects.new(f"TailFeather_{i}", f_tail_mesh)
    t_obj.location = pos
    t_obj.rotation_euler = Euler((
        math.radians(102),
        math.radians((t - 0.5) * -12),
        angle_fan
    ))
    t_obj.data.materials.append(mat_dark)
    bpy.context.collection.objects.link(t_obj)

# ==============================================================================
# LEGS & ORANGE-RED FEET WITH CLAWED TOES
# ==============================================================================

def build_leg(side=-1):
    """Builds an upright leg with clawed toes."""
    # Feathered upper thigh connection
    thigh_mesh = create_cylinder_mesh("ThighMesh", radius1=0.022, radius2=0.014, depth=0.06, segments=12)
    thigh_obj = bpy.data.objects.new(f"Thigh_{'L' if side==-1 else 'R'}", thigh_mesh)
    thigh_obj.location = Vector((side * 0.045, 0.005, 0.125))
    thigh_obj.rotation_euler = Euler((math.radians(15), math.radians(side * 8), 0))
    thigh_obj.data.materials.append(mat_body)
    bpy.context.collection.objects.link(thigh_obj)

    # Bare Tarsus (Leg shaft)
    tarsus_mesh = create_cylinder_mesh("TarsusMesh", radius1=0.006, radius2=0.005, depth=0.08, segments=10)
    tarsus_obj = bpy.data.objects.new(f"Tarsus_{'L' if side==-1 else 'R'}", tarsus_mesh)
    tarsus_obj.location = Vector((side * 0.048, 0.018, 0.065))
    tarsus_obj.rotation_euler = Euler((math.radians(-10), math.radians(-side * 3), 0))
    tarsus_obj.data.materials.append(mat_feet)
    bpy.context.collection.objects.link(tarsus_obj)

    # Ankle joint
    bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=10, radius=0.0075, location=(side * 0.05, 0.025, 0.025))
    ankle_obj = bpy.context.active_object
    ankle_obj.name = f"Ankle_{'L' if side==-1 else 'R'}"
    ankle_obj.data.materials.append(mat_feet)
    for f in ankle_obj.data.polygons:
        f.use_smooth = True

    # 4 Clawed toes resting on ground
    toe_angles = [
        (math.radians(-28), 0.055),  # Inner front toe
        (math.radians(0),   0.068),  # Middle front toe
        (math.radians(28),  0.055),  # Outer front toe
        (math.radians(180), 0.042),  # Rear hallux
    ]
    
    ankle_pos = Vector((side * 0.05, 0.025, 0.025))
    
    for toe_idx, (ang, toe_len) in enumerate(toe_angles):
        bm_toe = bmesh.new()
        segs = 5
        sides = 8
        
        rings = []
        for i in range(segs + 1):
            t = i / segs
            knuckle = 0.001 * math.sin(t * math.pi * 2) if t < 0.8 else 0.0
            r = max(0.0012, 0.0045 * (1.0 - t * 0.6) + knuckle)
            
            fwd = t * toe_len
            drop = -0.022 * (t ** 1.5) if ang != math.radians(180) else -0.012 * (t ** 1.5)
            
            ring = []
            for k in range(sides):
                rot_ang = 2 * math.pi * k / sides
                rx = r * math.cos(rot_ang)
                ry = r * math.sin(rot_ang)
                
                vx = fwd * math.sin(ang) + rx * math.cos(ang)
                vy = fwd * math.cos(ang) - rx * math.sin(ang)
                vz = drop + ry
                ring.append(bm_toe.verts.new((vx, vy, vz)))
            rings.append(ring)
            
        for i in range(segs):
            for k in range(sides):
                bm_toe.faces.new((rings[i][k], rings[i][(k + 1) % sides], rings[i + 1][(k + 1) % sides], rings[i + 1][k]))
                
        # Sharp claw tip cone
        claw_fwd = toe_len + 0.012
        claw_drop = (-0.022 if ang != math.radians(180) else -0.012) - 0.008
        v_claw = bm_toe.verts.new((claw_fwd * math.sin(ang), claw_fwd * math.cos(ang), claw_drop))
        
        for k in range(sides):
            bm_toe.faces.new((rings[segs][k], rings[segs][(k + 1) % sides], v_claw))
            
        toe_mesh = bpy.data.meshes.new(f"Toe_{toe_idx}")
        bm_toe.to_mesh(toe_mesh)
        bm_toe.free()
        
        toe_obj = bpy.data.objects.new(f"Toe_{'L' if side==-1 else 'R'}_{toe_idx}", toe_mesh)
        toe_obj.location = ankle_pos
        toe_obj.data.materials.append(mat_feet)
        for f in toe_mesh.polygons:
            f.use_smooth = True
            
        bpy.context.collection.objects.link(toe_obj)

build_leg(side=-1) # Left leg
build_leg(side=1)  # Right leg

# ==============================================================================
# FINAL SCENE ACTIVATION
# ==============================================================================

bpy.ops.object.select_all(action='DESELECT')
body_obj.select_set(True)
bpy.context.view_layer.objects.active = body_obj