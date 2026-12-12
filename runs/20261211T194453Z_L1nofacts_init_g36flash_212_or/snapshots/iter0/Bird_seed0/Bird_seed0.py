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
    """Generates a parametric tapered cylinder mesh cleanly using stored references."""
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

def create_feather_mesh(name, length=0.2, width=0.05, curve=0.02):
    """Generates a procedural feather blade mesh with a central ridge."""
    bm = bmesh.new()
    steps = 6
    rows = []
    for i in range(steps + 1):
        t = i / steps
        w = width * math.sin(t * math.pi) if t > 0 else 0.005
        y = t * length
        z = -curve * math.sin(t * math.pi)
        
        v_mid = bm.verts.new((0, y, z + 0.003))
        v_left = bm.verts.new((-w * 0.5, y, z))
        v_right = bm.verts.new((w * 0.5, y, z))
        rows.append((v_mid, v_left, v_right))
        
    for i in range(steps):
        v_mid1, v_left1, v_right1 = rows[i]
        v_mid2, v_left2, v_right2 = rows[i + 1]
        # Left side quads
        bm.faces.new((v_mid1, v_mid2, v_left2, v_left1))
        # Right side quads
        bm.faces.new((v_mid1, v_right1, v_right2, v_mid2))
        
    fmesh = bpy.data.meshes.new(name)
    bm.to_mesh(fmesh)
    bm.free()
    for f in fmesh.polygons:
        f.use_smooth = True
    return fmesh

# ==============================================================================
# BIRD BODY & HEAD GEOMETRY
# ==============================================================================

bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=36, radius=1.0, location=(0, 0, 0))
body_obj = bpy.context.active_object
body_obj.name = "Bird_Body"

mesh = body_obj.data

# Deform UV sphere into plump, upright shorebird body shape
for v in mesh.vertices:
    x, y, z = v.co
    
    # Scale & profile along Z (height)
    if z > 0.4:
        # Head & upper neck region
        head_t = (z - 0.4) / 0.6
        r_scale = 0.38 - 0.08 * math.sin(head_t * math.pi)
        x *= r_scale
        y = y * r_scale + 0.05 * head_t  # Head slightly forward
        z = 0.75 + z * 0.45
    else:
        # Torso & belly region
        torso_t = (z + 1.0) / 1.4
        x *= (0.35 + 0.25 * math.sin(torso_t * math.pi))
        
        # Plump chest forward (+Y), back taper (-Y)
        if y > 0:
            y *= 0.55 + 0.2 * math.sin(torso_t * math.pi)
        else:
            y *= 0.45
            
        z = 0.35 + (z + 1.0) * 0.45

    v.co = Vector((x, y, z))

# Procedural vertex colors for feather plumage transition
color_layer = mesh.color_attributes.new(name="Col", type='FLOAT_COLOR', domain='POINT')
c_dark = Vector((0.12, 0.13, 0.15, 1.0))       # Dark charcoal back/wings
c_light = Vector((0.78, 0.80, 0.84, 1.0))      # Pale gray chest/head

for i, v in enumerate(mesh.vertices):
    co = v.co
    height_factor = (co.z - 0.35) / 0.85
    front_factor = (co.y + 0.1) / 0.4
    
    blend = height_factor * 0.5 + front_factor * 0.5
    blend = max(0.0, min(1.0, blend))
    
    if co.y < -0.05 and co.z < 0.95:
        blend *= 0.2
        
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

# Salmon-pink slightly curved beak
bm_beak = bmesh.new()
beak_length = 0.22
ring_segs = 16
length_segs = 8

beak_grid = []
for j in range(length_segs + 1):
    t = j / length_segs
    radius = (0.055 * (1.0 - t**0.8)) + 0.005
    y_pos = t * beak_length
    z_drop = -0.04 * (t**1.8)
    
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
beak_obj.location = Vector((0, 0.20, 1.10))
beak_obj.rotation_euler = Euler((math.radians(5), 0, 0))
beak_obj.data.materials.append(mat_beak)

mod_beak = beak_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_beak.levels = 1
for f in beak_mesh.polygons:
    f.use_smooth = True

bpy.context.collection.objects.link(beak_obj)

# Eyes (Dark glossy spheres)
for side in [-1, 1]:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=16, radius=0.035, location=(side * 0.125, 0.14, 1.13))
    eye_obj = bpy.context.active_object
    eye_obj.name = f"Eye_{'L' if side==-1 else 'R'}"
    eye_obj.data.materials.append(mat_eye)
    for f in eye_obj.data.polygons:
        f.use_smooth = True

# ==============================================================================
# FEATHER & WING GEOMETRY
# ==============================================================================

mesh_feather_long = create_feather_mesh("FeatherLong", length=0.35, width=0.055, curve=0.025)
mesh_feather_med = create_feather_mesh("FeatherMed", length=0.22, width=0.048, curve=0.015)
mesh_feather_short = create_feather_mesh("FeatherShort", length=0.13, width=0.04, curve=0.010)

def build_wing(side=-1):
    """Builds a dense layered folded wing on one side of the body."""
    wing_group = []
    
    layers = [
        # Primary flight feathers (Long, dark charcoal, extending back past tail base)
        (mesh_feather_long, 8, Vector((side*0.20, 0.05, 0.75)), Vector((side*0.08, -0.45, 0.45)), 
         Euler((math.radians(70), math.radians(side*15), math.radians(-side*10))), (0.9, 1.1), 0.0),
        
        # Secondary feathers
        (mesh_feather_med, 9, Vector((side*0.22, 0.10, 0.78)), Vector((side*0.12, -0.35, 0.52)), 
         Euler((math.radians(60), math.radians(side*20), math.radians(-side*5))), (0.85, 1.05), 0.0),
        
        # Greater Coverts (with scattered white highlights)
        (mesh_feather_med, 10, Vector((side*0.23, 0.12, 0.80)), Vector((side*0.14, -0.28, 0.58)), 
         Euler((math.radians(50), math.radians(side*25), 0)), (0.7, 0.9), 0.35),
        
        # Median & Lesser Coverts (Short, overlapping dense layer)
        (mesh_feather_short, 12, Vector((side*0.24, 0.15, 0.82)), Vector((side*0.16, -0.20, 0.65)), 
         Euler((math.radians(40), math.radians(side*30), 0)), (0.7, 1.0), 0.40),
        
        (mesh_feather_short, 10, Vector((side*0.22, 0.18, 0.85)), Vector((side*0.18, -0.10, 0.72)), 
         Euler((math.radians(30), math.radians(side*35), 0)), (0.6, 0.9), 0.25),
    ]

    for layer_idx, (f_mesh, count, p_start, p_end, base_rot, s_range, white_prob) in enumerate(layers):
        for i in range(count):
            t = i / max(1, count - 1)
            pos = p_start.lerp(p_end, t)
            pos.x += side * 0.03 * math.sin(t * math.pi)
            pos.z += 0.02 * math.sin(t * math.pi)
            
            f_obj = bpy.data.objects.new(f"WingFeather_{'L' if side==-1 else 'R'}_{layer_idx}_{i}", f_mesh)
            f_obj.location = pos
            
            rot = Euler((
                base_rot.x + math.radians((random.random()-0.5)*8),
                base_rot.y + math.radians((random.random()-0.5)*8),
                base_rot.z + math.radians((random.random()-0.5)*8)
            ))
            f_obj.rotation_euler = rot
            
            s = random.uniform(s_range[0], s_range[1])
            f_obj.scale = Vector((s, s, s))
            
            if random.random() < white_prob:
                f_obj.data.materials.append(mat_white)
            else:
                f_obj.data.materials.append(mat_dark)
                
            bpy.context.collection.objects.link(f_obj)
            wing_group.append(f_obj)
            
    return wing_group

build_wing(side=-1) # Left Wing
build_wing(side=1)  # Right Wing

# Tail Feathers
tail_count = 7
p_start_tail = Vector((-0.08, -0.32, 0.52))
p_end_tail = Vector((0.08, -0.32, 0.52))

for i in range(tail_count):
    t = i / max(1, tail_count - 1)
    pos = p_start_tail.lerp(p_end_tail, t)
    pos.y -= 0.05 * (1.0 - abs(t - 0.5)*2)**2
    
    t_obj = bpy.data.objects.new(f"TailFeather_{i}", mesh_feather_long)
    t_obj.location = pos
    
    fan_angle = math.radians((t - 0.5) * 30)
    t_obj.rotation_euler = Euler((math.radians(75), fan_angle, 0))
    t_obj.scale = Vector((1.1, 1.25, 1.0))
    t_obj.data.materials.append(mat_dark)
    bpy.context.collection.objects.link(t_obj)

# ==============================================================================
# LEGS & CLAWED FEET (Orange-Red)
# ==============================================================================

def build_foot(side=-1):
    """Constructs a detailed orange-red leg and clawed foot in perching pose."""
    leg_objects = []
    
    hip_pos = Vector((side * 0.12, 0.02, 0.42))
    ankle_pos = Vector((side * 0.13, 0.04, 0.18))
    
    # Upper Feathered Thigh
    thigh_mesh = create_cylinder_mesh("ThighMesh", radius1=0.06, radius2=0.03, depth=0.15, segments=12)
    thigh_obj = bpy.data.objects.new(f"Thigh_{'L' if side==-1 else 'R'}", thigh_mesh)
    thigh_obj.location = hip_pos.lerp(ankle_pos, 0.3)
    thigh_obj.rotation_euler = Euler((math.radians(-15), math.radians(side*10), 0))
    thigh_obj.data.materials.append(mat_body)
    bpy.context.collection.objects.link(thigh_obj)
    leg_objects.append(thigh_obj)

    # Lower Leg (Tarsus) - Orange Red cylinder
    tarsus_mesh = create_cylinder_mesh("TarsusMesh", radius1=0.016, radius2=0.014, depth=0.22, segments=12)
    tarsus_obj = bpy.data.objects.new(f"Tarsus_{'L' if side==-1 else 'R'}", tarsus_mesh)
    tarsus_obj.location = ankle_pos.lerp(hip_pos, 0.3)
    tarsus_obj.rotation_euler = Euler((math.radians(10), math.radians(-side*5), 0))
    tarsus_obj.data.materials.append(mat_feet)
    bpy.context.collection.objects.link(tarsus_obj)
    leg_objects.append(tarsus_obj)

    # Foot Joint / Ankle Sphere
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=12, radius=0.02, location=ankle_pos)
    ankle_obj = bpy.context.active_object
    ankle_obj.name = f"Ankle_{'L' if side==-1 else 'R'}"
    ankle_obj.data.materials.append(mat_feet)
    for f in ankle_obj.data.polygons:
        f.use_smooth = True

    # Toes (3 front, 1 hind hallux)
    toe_configs = [
        (math.radians(-32), 0.16),   # Inner front toe
        (math.radians(0),   0.20),   # Middle front toe
        (math.radians(32),  0.16),   # Outer front toe
        (math.radians(180), 0.13),   # Rear toe (Hallux)
    ]

    for toe_idx, (angle, toe_len) in enumerate(toe_configs):
        bm_toe = bmesh.new()
        segments = 6
        num_sides = 8
        
        # Segmented toe tube storing vertex references safely
        ring_verts = []
        for i in range(segments + 1):
            t = i / segments
            knuckle = 0.003 * math.sin(t * math.pi * 3) if t < 0.8 else 0.0
            r = max(0.003, (0.012 * (1.0 - t * 0.7)) + knuckle)
            
            fwd = t * toe_len
            drop = -0.04 * (t**2) if angle != math.radians(180) else -0.02 * (t**2)
            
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
        claw_fwd = toe_len + 0.035
        claw_drop = (-0.04 if angle != math.radians(180) else -0.02) - 0.025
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

build_foot(side=-1) # Left foot
build_foot(side=1)  # Right foot

# ==============================================================================
# FINAL ALIGNMENT & SELECTION
# ==============================================================================

bpy.ops.object.select_all(action='DESELECT')
body_obj.select_set(True)
bpy.context.view_layer.objects.active = body_obj
