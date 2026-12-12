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
# ALL-QUAD GEOMETRY GENERATORS (NO POLES / UV SPHERE TRIS / N-GONS)
# ==============================================================================

def create_quad_sphere_mesh(name, radius=1.0, levels=2):
    """Generates a perfect quad-only sphere mesh by subdividing a cube."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("TempQuadSphere", mesh)
    bpy.context.collection.objects.link(obj)
    
    mod = obj.modifiers.new("Subsurf", 'SUBSURF')
    mod.levels = levels
    mod.render_levels = levels
    
    depsgraph = bpy.context.evaluated_depsgraph_get()
    obj_eval = obj.evaluated_get(depsgraph)
    mesh_eval = bpy.data.meshes.new_from_object(obj_eval)
    
    bpy.context.collection.objects.unlink(obj)
    bpy.data.objects.remove(obj)
    bpy.data.meshes.remove(mesh)
    
    mesh_eval.name = name
    for v in mesh_eval.vertices:
        v.co = v.co.normalized() * radius
    for f in mesh_eval.polygons:
        f.use_smooth = True
        
    return mesh_eval

def create_cylinder_mesh(name, radius1=0.015, radius2=0.012, depth=0.2):
    """
    Generates a 100% quad-topology tapered cylinder using a 3x3 squircle grid cap.
    Eliminates all n-gon caps and triangle fans.
    """
    bm = bmesh.new()
    half_d = depth / 2.0
    coords = [-1.0, 0.0, 1.0]
    
    def squircle(x, y):
        if x == 0 and y == 0:
            return 0.0, 0.0
        u = x * math.sqrt(1.0 - 0.5 * y * y)
        v = y * math.sqrt(1.0 - 0.5 * x * x)
        return u, v

    grid_bot = []
    grid_top = []
    for ca in range(3):
        row_b = []
        row_t = []
        for cb in range(3):
            sx, sy = squircle(coords[ca], coords[cb])
            row_b.append(bm.verts.new((sx * radius1, sy * radius1, -half_d)))
            row_t.append(bm.verts.new((sx * radius2, sy * radius2, half_d)))
        grid_bot.append(row_b)
        grid_top.append(row_t)

    # Bottom quad cap (4 quads)
    for ca in range(2):
        for cb in range(2):
            bm.faces.new((grid_bot[ca][cb], grid_bot[ca][cb+1], grid_bot[ca+1][cb+1], grid_bot[ca+1][cb]))

    # Top quad cap (4 quads)
    for ca in range(2):
        for cb in range(2):
            bm.faces.new((grid_top[ca][cb], grid_top[ca+1][cb], grid_top[ca+1][cb+1], grid_top[ca][cb+1]))

    # Outer side quads (8 quad faces)
    perim = [(0,0), (1,0), (2,0), (2,1), (2,2), (1,2), (0,2), (0,1)]
    for p in range(8):
        ca1, cb1 = perim[p]
        ca2, cb2 = perim[(p + 1) % 8]
        v_b1 = grid_bot[ca1][cb1]
        v_b2 = grid_bot[ca2][cb2]
        v_t1 = grid_top[ca1][cb1]
        v_t2 = grid_top[ca2][cb2]
        bm.faces.new((v_b1, v_b2, v_t2, v_t1))

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for f in mesh.polygons:
        f.use_smooth = True
    return mesh

def create_feather_mesh(name, length=0.2, width=0.05, curve=0.02):
    """Generates a procedural feather blade mesh with pure quad topology."""
    bm = bmesh.new()
    steps = 6
    rows = []
    for i in range(steps + 1):
        t = i / steps
        w = max(0.003, width * math.sin(t * math.pi))
        y = t * length
        z = -curve * math.sin(t * math.pi)
        
        v_mid = bm.verts.new((0, y, z + 0.003))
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
# BIRD BODY & HEAD GEOMETRY (ALL-QUAD BASE)
# ==============================================================================

body_mesh = create_quad_sphere_mesh("Bird_Body_Mesh", radius=1.0, levels=3)
body_obj = bpy.data.objects.new("Bird_Body", body_mesh)
bpy.context.collection.objects.link(body_obj)

# Deform Quad-Sphere into plump, upright shorebird body shape
for v in body_mesh.vertices:
    x, y, z = v.co
    
    if z > 0.4:
        # Head & upper neck region
        head_t = (z - 0.4) / 0.6
        r_scale = 0.38 - 0.08 * math.sin(head_t * math.pi)
        x *= r_scale
        y = y * r_scale + 0.05 * head_t
        z = 0.75 + z * 0.45
    else:
        # Torso & belly region
        torso_t = (z + 1.0) / 1.4
        x *= (0.35 + 0.25 * math.sin(torso_t * math.pi))
        
        if y > 0:
            y *= 0.55 + 0.2 * math.sin(torso_t * math.pi)
        else:
            y *= 0.45
            
        z = 0.35 + (z + 1.0) * 0.45

    v.co = Vector((x, y, z))

# Procedural vertex colors for feather plumage transition
color_layer = body_mesh.color_attributes.new(name="Col", type='FLOAT_COLOR', domain='POINT')
c_dark = Vector((0.12, 0.13, 0.15, 1.0))
c_light = Vector((0.78, 0.80, 0.84, 1.0))

for i, v in enumerate(body_mesh.vertices):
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
mod_sub.levels = 1
mod_sub.render_levels = 1

# ==============================================================================
# BEAK & EYES (ALL-QUAD TOPOLOGY)
# ==============================================================================

def create_beak_mesh():
    """Generates a curved salmon-pink beak mesh with 100% quad topology."""
    bm = bmesh.new()
    beak_length = 0.22
    length_segs = 8
    coords = [-1.0, 0.0, 1.0]
    
    def squircle(x, y):
        if x == 0 and y == 0:
            return 0.0, 0.0
        u = x * math.sqrt(1.0 - 0.5 * y * y)
        v = y * math.sqrt(1.0 - 0.5 * x * x)
        return u, v

    slices = []
    for j in range(length_segs + 1):
        t = j / length_segs
        radius = (0.055 * (1.0 - t**0.8)) + 0.003
        y_pos = t * beak_length
        z_drop = -0.04 * (t**1.8)

        grid = []
        for ca in range(3):
            row = []
            for cb in range(3):
                sx, sy = squircle(coords[ca], coords[cb])
                bx = sx * radius * 0.75
                bz = sy * radius + z_drop
                row.append(bm.verts.new((bx, y_pos, bz)))
            grid.append(row)
        slices.append(grid)

    # Base cap (4 quads facing back)
    for ca in range(2):
        for cb in range(2):
            bm.faces.new((slices[0][ca][cb], slices[0][ca][cb+1], slices[0][ca+1][cb+1], slices[0][ca+1][cb]))

    # Tip cap (4 quads facing tip)
    s_last = length_segs
    for ca in range(2):
        for cb in range(2):
            bm.faces.new((slices[s_last][ca][cb], slices[s_last][ca+1][cb], slices[s_last][ca+1][cb+1], slices[s_last][ca][cb+1]))

    # Side quads
    perim = [(0,0), (1,0), (2,0), (2,1), (2,2), (1,2), (0,2), (0,1)]
    for j in range(length_segs):
        for p in range(8):
            ca1, cb1 = perim[p]
            ca2, cb2 = perim[(p + 1) % 8]
            v_b1 = slices[j][ca1][cb1]
            v_b2 = slices[j][ca2][cb2]
            v_t1 = slices[j+1][ca1][cb1]
            v_t2 = slices[j+1][ca2][cb2]
            bm.faces.new((v_b1, v_b2, v_t2, v_t1))

    beak_mesh = bpy.data.meshes.new("BeakMesh")
    bm.to_mesh(beak_mesh)
    bm.free()
    for f in beak_mesh.polygons:
        f.use_smooth = True
    return beak_mesh

beak_mesh = create_beak_mesh()
beak_obj = bpy.data.objects.new("Beak", beak_mesh)
beak_obj.location = Vector((0, 0.20, 1.10))
beak_obj.rotation_euler = Euler((math.radians(5), 0, 0))
beak_obj.data.materials.append(mat_beak)
bpy.context.collection.objects.link(beak_obj)

# Quad-Sphere Eyes
for side in [-1, 1]:
    eye_mesh = create_quad_sphere_mesh(f"EyeMesh_{'L' if side==-1 else 'R'}", radius=0.035, levels=2)
    eye_obj = bpy.data.objects.new(f"Eye_{'L' if side==-1 else 'R'}", eye_mesh)
    eye_obj.location = Vector((side * 0.125, 0.14, 1.13))
    eye_obj.data.materials.append(mat_eye)
    bpy.context.collection.objects.link(eye_obj)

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
        # Primary flight feathers
        (mesh_feather_long, 8, Vector((side*0.20, 0.05, 0.75)), Vector((side*0.08, -0.45, 0.45)), 
         Euler((math.radians(70), math.radians(side*15), math.radians(-side*10))), (0.9, 1.1), 0.0),
        
        # Secondary feathers
        (mesh_feather_med, 9, Vector((side*0.22, 0.10, 0.78)), Vector((side*0.12, -0.35, 0.52)), 
         Euler((math.radians(60), math.radians(side*20), math.radians(-side*5))), (0.85, 1.05), 0.0),
        
        # Greater Coverts
        (mesh_feather_med, 10, Vector((side*0.23, 0.12, 0.80)), Vector((side*0.14, -0.28, 0.58)), 
         Euler((math.radians(50), math.radians(side*25), 0)), (0.7, 0.9), 0.35),
        
        # Median & Lesser Coverts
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

build_wing(side=-1)
build_wing(side=1)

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
# LEGS & CLAWED FEET (ALL-QUAD TOPOLOGY)
# ==============================================================================

def build_toe_mesh(angle, toe_len):
    """Constructs a fully quad-topologized toe and curved claw tip."""
    bm = bmesh.new()
    segments = 8
    coords = [-1.0, 0.0, 1.0]
    
    def squircle(x, y):
        if x == 0 and y == 0:
            return 0.0, 0.0
        u = x * math.sqrt(1.0 - 0.5 * y * y)
        v = y * math.sqrt(1.0 - 0.5 * x * x)
        return u, v

    slices = []
    for i in range(segments + 1):
        t = i / segments
        if t < 0.75:
            knuckle = 0.0025 * math.sin(t / 0.75 * math.pi * 3)
            r = 0.012 * (1.0 - t * 0.5) + knuckle
            fwd = t * toe_len
            drop = -0.03 * (t**2) if angle != math.radians(180) else -0.015 * (t**2)
        else:
            claw_t = (t - 0.75) / 0.25
            r = max(0.001, 0.006 * (1.0 - claw_t**0.8) + 0.0008)
            fwd = toe_len + claw_t * 0.035
            drop = (-0.03 if angle != math.radians(180) else -0.015) - 0.025 * (claw_t**1.5)

        dx = fwd * math.sin(angle)
        dy = fwd * math.cos(angle)
        dz = drop

        grid = []
        for ca in range(3):
            row = []
            for cb in range(3):
                sx, sy = squircle(coords[ca], coords[cb])
                rx = sx * r
                ry = sy * r
                vx = dx + rx * math.cos(angle)
                vy = dy - rx * math.sin(angle)
                vz = dz + ry
                row.append(bm.verts.new((vx, vy, vz)))
            grid.append(row)
        slices.append(grid)

    # Base cap (4 quads)
    for ca in range(2):
        for cb in range(2):
            bm.faces.new((slices[0][ca][cb], slices[0][ca][cb+1], slices[0][ca+1][cb+1], slices[0][ca+1][cb]))

    # Tip cap (4 quads)
    s_last = segments
    for ca in range(2):
        for cb in range(2):
            bm.faces.new((slices[s_last][ca][cb], slices[s_last][ca+1][cb], slices[s_last][ca+1][cb+1], slices[s_last][ca][cb+1]))

    # Outer side quads
    perim = [(0,0), (1,0), (2,0), (2,1), (2,2), (1,2), (0,2), (0,1)]
    for i in range(segments):
        for p in range(8):
            ca1, cb1 = perim[p]
            ca2, cb2 = perim[(p + 1) % 8]
            v_b1 = slices[i][ca1][cb1]
            v_b2 = slices[i][ca2][cb2]
            v_t1 = slices[i+1][ca1][cb1]
            v_t2 = slices[i+1][ca2][cb2]
            bm.faces.new((v_b1, v_b2, v_t2, v_t1))

    toe_mesh = bpy.data.meshes.new("ToeMesh")
    bm.to_mesh(toe_mesh)
    bm.free()
    for f in toe_mesh.polygons:
        f.use_smooth = True
    return toe_mesh

def build_foot(side=-1):
    """Constructs orange-red legs and clawed feet using clean quad topology."""
    leg_objects = []
    
    hip_pos = Vector((side * 0.12, 0.02, 0.42))
    ankle_pos = Vector((side * 0.13, 0.04, 0.18))
    
    # Upper Feathered Thigh (Quad Cylinder)
    thigh_mesh = create_cylinder_mesh("ThighMesh", radius1=0.06, radius2=0.03, depth=0.15)
    thigh_obj = bpy.data.objects.new(f"Thigh_{'L' if side==-1 else 'R'}", thigh_mesh)
    thigh_obj.location = hip_pos.lerp(ankle_pos, 0.3)
    thigh_obj.rotation_euler = Euler((math.radians(-15), math.radians(side*10), 0))
    thigh_obj.data.materials.append(mat_body)
    bpy.context.collection.objects.link(thigh_obj)
    leg_objects.append(thigh_obj)

    # Lower Leg Tarsus (Quad Cylinder)
    tarsus_mesh = create_cylinder_mesh("TarsusMesh", radius1=0.016, radius2=0.014, depth=0.22)
    tarsus_obj = bpy.data.objects.new(f"Tarsus_{'L' if side==-1 else 'R'}", tarsus_mesh)
    tarsus_obj.location = ankle_pos.lerp(hip_pos, 0.3)
    tarsus_obj.rotation_euler = Euler((math.radians(10), math.radians(-side*5), 0))
    tarsus_obj.data.materials.append(mat_feet)
    bpy.context.collection.objects.link(tarsus_obj)
    leg_objects.append(tarsus_obj)

    # Ankle Joint (Quad Sphere)
    ankle_mesh = create_quad_sphere_mesh(f"AnkleMesh_{'L' if side==-1 else 'R'}", radius=0.02, levels=2)
    ankle_obj = bpy.data.objects.new(f"Ankle_{'L' if side==-1 else 'R'}", ankle_mesh)
    ankle_obj.location = ankle_pos
    ankle_obj.data.materials.append(mat_feet)
    bpy.context.collection.objects.link(ankle_obj)

    # Toes (3 front, 1 hind hallux)
    toe_configs = [
        (math.radians(-32), 0.16),
        (math.radians(0),   0.20),
        (math.radians(32),  0.16),
        (math.radians(180), 0.13),
    ]

    for toe_idx, (angle, toe_len) in enumerate(toe_configs):
        toe_mesh = build_toe_mesh(angle, toe_len)
        toe_obj = bpy.data.objects.new(f"Toe_{'L' if side==-1 else 'R'}_{toe_idx}", toe_mesh)
        toe_obj.location = ankle_pos
        toe_obj.data.materials.append(mat_feet)
        bpy.context.collection.objects.link(toe_obj)
        leg_objects.append(toe_obj)

    return leg_objects

build_foot(side=-1)
build_foot(side=1)

# ==============================================================================
# FINAL ALIGNMENT & SELECTION
# ==============================================================================

bpy.ops.object.select_all(action='DESELECT')
body_obj.select_set(True)
bpy.context.view_layer.objects.active = body_obj