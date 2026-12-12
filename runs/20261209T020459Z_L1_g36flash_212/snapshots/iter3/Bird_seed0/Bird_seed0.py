import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler
import random

# Clear existing objects in scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

random.seed(101)

# ==============================================================================
# MATERIALS SETUP
# ==============================================================================

# 1. Main Body Material (Uses Vertex Color gradient for pale gray head/chest & charcoal back)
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
# HELPER MESH GENERATORS
# ==============================================================================

def create_cylinder_mesh(name, radius1=0.015, radius2=0.012, depth=0.2, segments=12):
    """Generates a parametric tapered cylinder mesh cleanly."""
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

def create_feather_mesh(name, length=0.2, width=0.045, curve=0.006):
    """Generates a flat procedural feather blade mesh with slight curve to fit flush against body."""
    bm = bmesh.new()
    steps = 8
    rows = []
    for i in range(steps + 1):
        t = i / steps
        w = width * math.sin(t * math.pi) if t > 0 else 0.004
        y = t * length
        z = -curve * (t**1.5)
        
        v_mid = bm.verts.new((0, y, z + 0.001))
        v_left = bm.verts.new((-w * 0.5, y, z))
        v_right = bm.verts.new((w * 0.5, y, z))
        rows.append((v_mid, v_left, v_right))
        
    for i in range(steps):
        v_mid1, v_left1, v_right1 = rows[i]
        v_mid2, v_left2, v_right2 = rows[i + 1]
        bm.faces.new((v_mid1, v_mid2, v_left2, v_left1))
        bm.faces.new((v_mid1, v_right1, v_right2, v_mid2))
        
    fmesh = bpy.data.meshes.new(name)
    bm.to_mesh(fmesh)
    bm.free()
    for f in fmesh.polygons:
        f.use_smooth = True
    return fmesh

# ==============================================================================
# SMOOTH TEARDROP ANATOMICAL BIRD TORSO & HEAD
# ==============================================================================

bm_body = bmesh.new()

ring_count = 28
verts_per_ring = 32
ring_verts_grid = []

def get_body_profile(t):
    """Smooth continuous anatomical cross-sections from tail base to crown top."""
    if t < 0.2:
        k = t / 0.2
        z = 0.22 + 0.16 * k
        rx = 0.08 + 0.12 * k
        ry = 0.10 + 0.13 * k
        cy = -0.16 + 0.06 * k
    elif t < 0.5:
        k = (t - 0.2) / 0.3
        z = 0.38 + 0.26 * k
        rx = 0.20 + 0.07 * math.sin(k * math.pi)
        ry = 0.23 + 0.07 * math.sin(k * math.pi)
        cy = -0.10 + 0.12 * k
    elif t < 0.75:
        k = (t - 0.5) / 0.25
        z = 0.64 + 0.20 * k
        rx = 0.26 * (1.0 - 0.45 * k)
        ry = 0.28 * (1.0 - 0.45 * k)
        cy = 0.02 + 0.03 * math.sin(k * math.pi)
    elif t < 0.92:
        k = (t - 0.75) / 0.17
        z = 0.84 + 0.20 * k
        head_factor = math.sin(k * math.pi * 0.5)
        rx = 0.143 + 0.022 * head_factor
        ry = 0.154 + 0.022 * head_factor
        cy = 0.05 + 0.02 * k
    else:
        k = (t - 0.92) / 0.08
        z = 1.04 + 0.14 * (1.0 - (1.0 - k)**2)
        rx = 0.165 * math.sqrt(max(0.001, 1.0 - k**1.5))
        ry = 0.176 * math.sqrt(max(0.001, 1.0 - k**1.5))
        cy = 0.07 - 0.03 * k
    return z, rx, ry, cy

# Bottom pole vertex cap
v_bottom = bm_body.verts.new((0.0, -0.16, 0.21))

for j in range(ring_count):
    t = j / (ring_count - 1)
    z, rx, ry, cy = get_body_profile(t)
    ring = []
    for i in range(verts_per_ring):
        angle = 2.0 * math.pi * i / verts_per_ring
        vx = rx * math.cos(angle)
        vy = cy + ry * math.sin(angle)
        vz = z
        ring.append(bm_body.verts.new((vx, vy, vz)))
    ring_verts_grid.append(ring)

# Bottom cap faces
for i in range(verts_per_ring):
    v1 = ring_verts_grid[0][i]
    v2 = ring_verts_grid[0][(i + 1) % verts_per_ring]
    bm_body.faces.new((v_bottom, v1, v2))

# Torso side quad faces
for j in range(ring_count - 1):
    for i in range(verts_per_ring):
        v1 = ring_verts_grid[j][i]
        v2 = ring_verts_grid[j][(i + 1) % verts_per_ring]
        v3 = ring_verts_grid[j + 1][(i + 1) % verts_per_ring]
        v4 = ring_verts_grid[j + 1][i]
        bm_body.faces.new((v1, v2, v3, v4))

# Crown top cap face
top_ring = ring_verts_grid[-1]
bm_body.faces.new(reversed(top_ring))

body_mesh = bpy.data.meshes.new("BirdBodyMesh")
bm_body.to_mesh(body_mesh)
bm_body.free()

body_obj = bpy.data.objects.new("Bird_Body", body_mesh)
bpy.context.collection.objects.link(body_obj)

# Procedural vertex colors for feather plumage transition
color_layer = body_mesh.color_attributes.new(name="Col", type='FLOAT_COLOR', domain='POINT')
c_dark = Vector((0.12, 0.13, 0.15, 1.0))       # Dark charcoal back/wings
c_light = Vector((0.80, 0.82, 0.85, 1.0))      # Pale gray chest/head

for i, v in enumerate(body_mesh.vertices):
    co = v.co
    h_factor = (co.z - 0.22) / 0.96
    f_factor = (co.y + 0.10) / 0.35
    
    blend = h_factor * 0.45 + f_factor * 0.55
    blend = max(0.0, min(1.0, blend))
    
    if co.y < -0.02 and co.z < 0.90:
        blend *= 0.15
        
    final_col = c_dark.lerp(c_light, blend)
    color_layer.data[i].color = (final_col.x, final_col.y, final_col.z, final_col.w)

body_obj.data.materials.append(mat_body)

mod_sub = body_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_sub.levels = 2
mod_sub.render_levels = 2
for f in body_mesh.polygons:
    f.use_smooth = True

# ==============================================================================
# BEAK & EYES
# ==============================================================================

# Curved salmon-pink beak
bm_beak = bmesh.new()
beak_length = 0.22
ring_segs = 16
length_segs = 10

beak_grid = []
for j in range(length_segs + 1):
    t = j / length_segs
    radius = (0.048 * (1.0 - t**0.85)) + 0.003
    y_pos = t * beak_length
    z_drop = -0.035 * (t**1.7)
    
    ring = []
    for i in range(ring_segs):
        ang = 2 * math.pi * i / ring_segs
        bx = radius * math.cos(ang) * 0.75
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
beak_obj.location = Vector((0, 0.18, 1.05))
beak_obj.rotation_euler = Euler((math.radians(4), 0, 0))
beak_obj.data.materials.append(mat_beak)
bpy.context.collection.objects.link(beak_obj)

mod_beak = beak_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_beak.levels = 1
for f in beak_mesh.polygons:
    f.use_smooth = True

# Eyes (Dark glossy spheres)
for side in [-1, 1]:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=16, radius=0.032, location=(side * 0.125, 0.11, 1.08))
    eye_obj = bpy.context.active_object
    eye_obj.name = f"Eye_{'L' if side==-1 else 'R'}"
    eye_obj.data.materials.append(mat_eye)
    for f in eye_obj.data.polygons:
        f.use_smooth = True

# ==============================================================================
# FOLDED WING STRUCTURES & FEATHER LAYERS (FLAT & FLUSH AGAINST BODY)
# ==============================================================================

def create_folded_wing_base(side=-1):
    """Constructs a smooth, solid folded wing body flush against the side of the bird."""
    bm = bmesh.new()
    
    spine = [
        (Vector((side * 0.18, 0.14, 0.80)), 0.035, 0.06, math.radians(-15 * side)),
        (Vector((side * 0.23, 0.02, 0.72)), 0.040, 0.09, math.radians(-10 * side)),
        (Vector((side * 0.21, -0.12, 0.61)), 0.035, 0.09, math.radians(-5 * side)),
        (Vector((side * 0.15, -0.28, 0.52)), 0.025, 0.07, 0.0),
        (Vector((side * 0.08, -0.42, 0.45)), 0.015, 0.04, 0.0),
        (Vector((side * 0.04, -0.50, 0.42)), 0.005, 0.01, 0.0),
    ]
    
    segs = len(spine)
    ring_sides = 12
    grid = []
    
    for s_idx, (center, rx, ry, tilt) in enumerate(spine):
        ring = []
        rot_m = Matrix.Rotation(tilt, 3, 'Y')
        for i in range(ring_sides):
            ang = 2.0 * math.pi * i / ring_sides
            x_scale = rx
            if (side == -1 and math.cos(ang) > 0) or (side == 1 and math.cos(ang) < 0):
                x_scale *= 0.5
                
            local_v = Vector((x_scale * math.cos(ang), ry * math.sin(ang), 0.0))
            local_v = rot_m @ local_v
            v_pos = center + local_v
            ring.append(bm.verts.new(v_pos))
        grid.append(ring)
        
    for s in range(segs - 1):
        for i in range(ring_sides):
            v1 = grid[s][i]
            v2 = grid[s][(i + 1) % ring_sides]
            v3 = grid[s + 1][(i + 1) % ring_sides]
            v4 = grid[s + 1][i]
            bm.faces.new((v1, v2, v3, v4))
            
    bm.faces.new(grid[-1])
    bm.faces.new(list(reversed(grid[0])))
    
    mesh = bpy.data.meshes.new(f"WingBaseMesh_{'L' if side==-1 else 'R'}")
    bm.to_mesh(mesh)
    bm.free()
    
    for f in mesh.polygons:
        f.use_smooth = True
        
    w_obj = bpy.data.objects.new(f"WingBase_{'L' if side==-1 else 'R'}", mesh)
    w_obj.data.materials.append(mat_dark)
    bpy.context.collection.objects.link(w_obj)
    
    mod = w_obj.modifiers.new("Subsurf", 'SUBSURF')
    mod.levels = 1
    return w_obj

mesh_feather_long = create_feather_mesh("FeatherLong", length=0.25, width=0.038, curve=0.005)
mesh_feather_med = create_feather_mesh("FeatherMed", length=0.16, width=0.034, curve=0.004)
mesh_feather_short = create_feather_mesh("FeatherShort", length=0.10, width=0.028, curve=0.003)

def populate_wing_feathers(side=-1):
    """Adds flush feather layers lying flat against the body/wing base in a natural resting pose."""
    wing_feathers = []
    
    # Primary flight feathers along outer lower edge (pointing down and backwards along body)
    prim_count = 8
    for i in range(prim_count):
        t = i / (prim_count - 1)
        pos = Vector((
            side * (0.21 - 0.12 * t),
            -0.05 - 0.32 * t,
            0.67 - 0.18 * t
        ))
        f_obj = bpy.data.objects.new(f"Primary_{'L' if side==-1 else 'R'}_{i}", mesh_feather_long)
        f_obj.location = pos
        # Rotation angles orienting feather flat along the body slope pointing back-downwards
        rot_x = math.radians(203 + i * 1.5)
        rot_y = math.radians(-side * (18 - i * 1.0))
        rot_z = math.radians(-side * (8 + i * 1.0))
        f_obj.rotation_euler = Euler((rot_x, rot_y, rot_z))
        f_obj.scale = Vector((0.9, 0.95 + 0.1 * t, 0.8))
        f_obj.data.materials.append(mat_dark)
        bpy.context.collection.objects.link(f_obj)
        wing_feathers.append(f_obj)
        
    # Layered coverts lying flat with scattered white highlights
    covert_rows = [
        (mesh_feather_med, 7, Vector((side*0.22, 0.10, 0.76)), Vector((side*0.18, -0.22, 0.58)), 
         200, -side * 22, -side * 10, 0.35),
        
        (mesh_feather_short, 8, Vector((side*0.23, 0.14, 0.80)), Vector((side*0.19, -0.14, 0.65)), 
         198, -side * 25, -side * 10, 0.45),
        
        (mesh_feather_short, 7, Vector((side*0.21, 0.16, 0.83)), Vector((side*0.18, -0.06, 0.72)), 
         195, -side * 28, -side * 10, 0.30),
    ]

    for row_idx, (f_mesh, count, p_start, p_end, rx, ry, rz, white_prob) in enumerate(covert_rows):
        for i in range(count):
            t = i / max(1, count - 1)
            pos = p_start.lerp(p_end, t)
            pos.x += side * 0.005 * math.sin(t * math.pi)
            
            f_obj = bpy.data.objects.new(f"Covert_{'L' if side==-1 else 'R'}_{row_idx}_{i}", f_mesh)
            f_obj.location = pos
            f_obj.rotation_euler = Euler((math.radians(rx + (i - count / 2.0) * 1.2), math.radians(ry), math.radians(rz)))
            
            if random.random() < white_prob:
                f_obj.data.materials.append(mat_white)
            else:
                f_obj.data.materials.append(mat_dark)
                
            bpy.context.collection.objects.link(f_obj)
            wing_feathers.append(f_obj)
            
    return wing_feathers

create_folded_wing_base(side=-1)
populate_wing_feathers(side=-1)

create_folded_wing_base(side=1)
populate_wing_feathers(side=1)

# Tail Feathers (flat resting pose pointing backwards/downwards)
tail_count = 7
p_start_tail = Vector((-0.06, -0.26, 0.52))
p_end_tail = Vector((0.06, -0.26, 0.52))

for i in range(tail_count):
    t = i / max(1, tail_count - 1)
    pos = p_start_tail.lerp(p_end_tail, t)
    pos.y -= 0.03 * (1.0 - abs(t - 0.5) * 2)**2
    
    t_obj = bpy.data.objects.new(f"TailFeather_{i}", mesh_feather_long)
    t_obj.location = pos
    
    fan_angle = math.radians((t - 0.5) * 16)
    t_obj.rotation_euler = Euler((math.radians(202), fan_angle, 0))
    t_obj.scale = Vector((1.0, 1.25, 0.8))
    t_obj.data.materials.append(mat_dark)
    bpy.context.collection.objects.link(t_obj)

# ==============================================================================
# LEGS & CLAWED FEET (Orange-Red)
# ==============================================================================

def build_foot(side=-1):
    """Constructs orange-red legs and clawed feet in resting perching pose."""
    hip_pos = Vector((side * 0.11, -0.02, 0.38))
    ankle_pos = Vector((side * 0.12, 0.02, 0.16))
    
    # Feathered Thigh
    thigh_mesh = create_cylinder_mesh(f"ThighMesh_{'L' if side==-1 else 'R'}", radius1=0.055, radius2=0.03, depth=0.14, segments=12)
    thigh_obj = bpy.data.objects.new(f"Thigh_{'L' if side==-1 else 'R'}", thigh_mesh)
    thigh_obj.location = hip_pos.lerp(ankle_pos, 0.3)
    thigh_obj.rotation_euler = Euler((math.radians(-15), math.radians(side * 8), 0))
    thigh_obj.data.materials.append(mat_body)
    bpy.context.collection.objects.link(thigh_obj)

    # Lower Leg (Tarsus)
    tarsus_mesh = create_cylinder_mesh(f"TarsusMesh_{'L' if side==-1 else 'R'}", radius1=0.015, radius2=0.013, depth=0.20, segments=12)
    tarsus_obj = bpy.data.objects.new(f"Tarsus_{'L' if side==-1 else 'R'}", tarsus_mesh)
    tarsus_obj.location = ankle_pos.lerp(hip_pos, 0.3)
    tarsus_obj.rotation_euler = Euler((math.radians(10), math.radians(-side * 5), 0))
    tarsus_obj.data.materials.append(mat_feet)
    bpy.context.collection.objects.link(tarsus_obj)

    # Ankle Sphere
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=12, radius=0.018, location=ankle_pos)
    ankle_obj = bpy.context.active_object
    ankle_obj.name = f"Ankle_{'L' if side==-1 else 'R'}"
    ankle_obj.data.materials.append(mat_feet)
    for f in ankle_obj.data.polygons:
        f.use_smooth = True

    # Toes (3 front, 1 hind hallux)
    toe_configs = [
        (math.radians(-30), 0.15),   # Inner front toe
        (math.radians(0),   0.18),   # Middle front toe
        (math.radians(30),  0.15),   # Outer front toe
        (math.radians(180), 0.12),   # Rear toe (Hallux)
    ]

    for toe_idx, (angle, toe_len) in enumerate(toe_configs):
        bm_toe = bmesh.new()
        segments = 6
        num_sides = 8
        
        ring_verts = []
        for i in range(segments + 1):
            t = i / segments
            knuckle = 0.0025 * math.sin(t * math.pi * 3) if t < 0.8 else 0.0
            r = max(0.003, (0.011 * (1.0 - t * 0.7)) + knuckle)
            
            fwd = t * toe_len
            drop = -0.035 * (t**2) if angle != math.radians(180) else -0.018 * (t**2)
            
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

        # Sharp claw tip cone
        claw_fwd = toe_len + 0.030
        claw_drop = (-0.035 if angle != math.radians(180) else -0.018) - 0.022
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

build_foot(side=-1)
build_foot(side=1)

# ==============================================================================
# FINAL ALIGNMENT & SELECTION
# ==============================================================================

bpy.ops.object.select_all(action='DESELECT')
body_obj.select_set(True)
bpy.context.view_layer.objects.active = body_obj
