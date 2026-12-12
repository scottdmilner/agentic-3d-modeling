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

# 1. Main Body Material (Vertex Color gradient: pale gray chest/head & charcoal back)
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
# INTEGRATED PLUMP BIRD BODY & HEAD
# ==============================================================================

bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=36, radius=1.0, location=(0, 0, 0))
body_obj = bpy.context.active_object
body_obj.name = "Bird_Body"
mesh = body_obj.data

# Smooth continuous deformation into an upright, plump shorebird body
for v in mesh.vertices:
    x, y, z = v.co
    
    # tz goes smoothly from 0.0 (bottom base) to 1.0 (head top)
    tz = (z + 1.0) / 2.0
    
    # Monotonic height mapping (prevents topology inversions/folding)
    z_out = 0.35 + 0.70 * (tz ** 0.85)
    
    # Radial profile along body height
    r = 0.10 + 0.34 * math.sin(tz * math.pi) ** 0.8
    
    # Smooth neck transition
    neck_factor = 1.0 - 0.22 * math.exp(-((tz - 0.72) / 0.10) ** 2)
    
    # Smooth head bulge
    head_factor = 1.0 + 0.16 * math.exp(-((tz - 0.88) / 0.08) ** 2)
    
    s = r * neck_factor * head_factor
    x_out = x * s * 0.90
    
    # Forward chest bulge and back contour slope
    y_base = y * s * 0.85
    chest_push = 0.0
    if y > 0:
        chest_push = 0.14 * math.sin(max(0.0, min(1.0, (tz - 0.15) / 0.55)) * math.pi) ** 1.8
        
    head_shift = 0.0
    if tz > 0.65:
        head_shift = 0.05 * ((tz - 0.65) / 0.35) ** 1.2
        
    if y < 0:
        y_base *= (1.0 - 0.12 * math.sin(tz * math.pi) ** 2)
        
    y_out = y_base + chest_push + head_shift
    v.co = Vector((x_out, y_out, z_out))

# Procedural vertex colors for feather plumage transition
color_layer = mesh.color_attributes.new(name="Col", type='FLOAT_COLOR', domain='POINT')
c_dark = Vector((0.12, 0.13, 0.15, 1.0))       # Dark charcoal back
c_light = Vector((0.80, 0.82, 0.86, 1.0))      # Pale gray chest & head

for i, v in enumerate(mesh.vertices):
    co = v.co
    height_factor = (co.z - 0.35) / 0.70
    front_factor = (co.y + 0.10) / 0.45
    
    blend = height_factor * 0.45 + front_factor * 0.55
    blend = max(0.0, min(1.0, blend))
    
    if co.y < -0.02 and co.z < 0.90:
        blend *= 0.15
        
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
beak_length = 0.20
ring_segs = 16
length_segs = 8

beak_grid = []
for j in range(length_segs + 1):
    t = j / length_segs
    radius = (0.042 * (1.0 - t ** 0.8)) + 0.004
    y_pos = t * beak_length
    z_drop = -0.03 * (t ** 1.8)
    
    ring = []
    for i in range(ring_segs):
        ang = 2 * math.pi * i / ring_segs
        bx = radius * math.cos(ang) * 0.8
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
beak_obj.location = Vector((0, 0.18, 0.96))
beak_obj.rotation_euler = Euler((math.radians(4), 0, 0))
beak_obj.data.materials.append(mat_beak)

mod_beak = beak_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_beak.levels = 1
for f in beak_mesh.polygons:
    f.use_smooth = True

bpy.context.collection.objects.link(beak_obj)

# Glossy black eyes
for side in [-1, 1]:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=16, radius=0.028, location=(side * 0.085, 0.13, 0.99))
    eye_obj = bpy.context.active_object
    eye_obj.name = f"Eye_{'L' if side==-1 else 'R'}"
    eye_obj.data.materials.append(mat_eye)
    for f in eye_obj.data.polygons:
        f.use_smooth = True

# ==============================================================================
# FOLDED WINGS (FLATTENED ALONG BODY SIDES)
# ==============================================================================

def build_folded_wing(side=-1):
    """Constructs a sleek, solid folded wing mesh fitting flush against the body flank."""
    bm = bmesh.new()
    rows = 8
    cols = 4
    
    wing_grid = []
    for r in range(rows):
        t_row = r / (rows - 1)  # 0 at shoulder, 1 at wing tip
        
        # Profile curve along the flank of the body
        y_center = 0.10 - 0.50 * t_row
        z_center = 0.78 - 0.32 * (t_row ** 0.85)
        x_center = side * (0.21 + 0.03 * math.sin(t_row * math.pi) - 0.15 * (t_row ** 2))
        
        wing_height = (1.0 - t_row * 0.82) * 0.16
        thickness = (1.0 - t_row * 0.88) * 0.03
        
        row_v = []
        for c in range(cols):
            t_col = c / (cols - 1)  # 0 inner (against body), 1 outer surface
            
            z_off = (0.5 - t_col) * wing_height
            x_off = side * thickness * math.sin(t_col * math.pi)
            if c == 0:
                x_off = 0.0
                
            vx = x_center + x_off
            vy = y_center
            vz = z_center + z_off
            row_v.append(bm.verts.new((vx, vy, vz)))
        wing_grid.append(row_v)
        
    for r in range(rows - 1):
        for c in range(cols - 1):
            v1 = wing_grid[r][c]
            v2 = wing_grid[r][c + 1]
            v3 = wing_grid[r + 1][c + 1]
            v4 = wing_grid[r + 1][c]
            bm.faces.new((v1, v2, v3, v4))
            
    wing_mesh = bpy.data.meshes.new(f"WingMesh_{'L' if side==-1 else 'R'}")
    bm.to_mesh(wing_mesh)
    bm.free()
    
    wing_obj = bpy.data.objects.new(f"Wing_{'L' if side==-1 else 'R'}", wing_mesh)
    wing_obj.data.materials.append(mat_dark)
    for f in wing_mesh.polygons:
        f.use_smooth = True
        
    mod = wing_obj.modifiers.new("Subsurf", 'SUBSURF')
    mod.levels = 1
    bpy.context.collection.objects.link(wing_obj)
    
    # Layered covert feather highlights (white & dark patches flush on wing surface)
    num_patches = 9
    for i in range(num_patches):
        t_pos = 0.12 + 0.48 * (i / num_patches)
        y_p = 0.10 - 0.50 * t_pos + random.uniform(-0.015, 0.015)
        z_p = 0.78 - 0.32 * (t_pos ** 0.85) + random.uniform(-0.02, 0.02)
        x_p = side * (0.225 + 0.025 * math.sin(t_pos * math.pi))
        
        bm_patch = bmesh.new()
        pw, pl = 0.024, 0.045
        v1 = bm_patch.verts.new((-pw * 0.5, 0, 0))
        v2 = bm_patch.verts.new((pw * 0.5, 0, 0))
        v3 = bm_patch.verts.new((pw * 0.3, -pl, -0.003))
        v4 = bm_patch.verts.new((-pw * 0.3, -pl, -0.003))
        bm_patch.faces.new((v1, v2, v3, v4))
        
        pmesh = bpy.data.meshes.new(f"HighlightPatch_{i}")
        bm_patch.to_mesh(pmesh)
        bm_patch.free()
        
        p_obj = bpy.data.objects.new(f"Highlight_{'L' if side==-1 else 'R'}_{i}", pmesh)
        p_obj.location = Vector((x_p, y_p, z_p))
        p_obj.rotation_euler = Euler((math.radians(52), math.radians(side * 12), math.radians(-side * 5)))
        p_obj.data.materials.append(mat_white if random.random() < 0.60 else mat_dark)
        for f in pmesh.polygons:
            f.use_smooth = True
        bpy.context.collection.objects.link(p_obj)

build_folded_wing(side=-1)  # Left wing
build_folded_wing(side=1)   # Right wing

# ==============================================================================
# COHESIVE FAN TAIL
# ==============================================================================

def build_cohesive_tail():
    """Constructs a solid, cohesive fan/wedge tail securely attached to the rear."""
    bm = bmesh.new()
    num_feathers = 10
    tail_len = 0.25
    
    verts_base = []
    verts_tip = []
    
    for i in range(num_feathers):
        t = i / (num_feathers - 1)
        spread_angle = math.radians((t - 0.5) * 32)
        
        # Base vertex attached smoothly to rump
        x_b = (t - 0.5) * 0.08
        y_b = -0.19 - 0.02 * (1.0 - abs(t - 0.5) * 2) ** 2
        z_b = 0.52
        
        # Tip vertex extending back and slightly down
        x_t = (t - 0.5) * 0.16
        y_t = y_b - tail_len * math.cos(spread_angle)
        z_t = z_b - tail_len * math.sin(math.radians(16))
        
        v_b = bm.verts.new((x_b, y_b, z_b))
        v_t = bm.verts.new((x_t, y_t, z_t))
        verts_base.append(v_b)
        verts_tip.append(v_t)
        
    for i in range(num_feathers - 1):
        v1 = verts_base[i]
        v2 = verts_base[i + 1]
        v3 = verts_tip[i + 1]
        v4 = verts_tip[i]
        bm.faces.new((v1, v2, v3, v4))
        
    tail_mesh = bpy.data.meshes.new("TailMesh")
    bm.to_mesh(tail_mesh)
    bm.free()
    
    tail_obj = bpy.data.objects.new("Bird_Tail", tail_mesh)
    tail_obj.data.materials.append(mat_dark)
    for f in tail_mesh.polygons:
        f.use_smooth = True
        
    mod = tail_obj.modifiers.new("Solidify", 'SOLIDIFY')
    mod.thickness = 0.008
    
    bpy.context.collection.objects.link(tail_obj)

build_cohesive_tail()

# ==============================================================================
# LEGS & CLAWED FEET (ORANGE-RED)
# ==============================================================================

def build_foot(side=-1):
    """Constructs orange-red leg and clawed foot in standing pose."""
    leg_objects = []
    
    hip_pos = Vector((side * 0.10, 0.02, 0.44))
    knee_pos = Vector((side * 0.10, 0.03, 0.31))
    ankle_pos = Vector((side * 0.10, 0.05, 0.16))
    
    # Feathered Thigh
    thigh_mesh = create_cylinder_mesh("ThighMesh", radius1=0.045, radius2=0.025, depth=0.13, segments=12)
    thigh_obj = bpy.data.objects.new(f"Thigh_{'L' if side==-1 else 'R'}", thigh_mesh)
    thigh_obj.location = hip_pos.lerp(knee_pos, 0.5)
    thigh_obj.rotation_euler = Euler((math.radians(-10), math.radians(side * 5), 0))
    thigh_obj.data.materials.append(mat_body)
    bpy.context.collection.objects.link(thigh_obj)
    leg_objects.append(thigh_obj)

    # Lower Leg (Tarsus) - Orange Red cylinder
    tarsus_mesh = create_cylinder_mesh("TarsusMesh", radius1=0.013, radius2=0.011, depth=0.15, segments=12)
    tarsus_obj = bpy.data.objects.new(f"Tarsus_{'L' if side==-1 else 'R'}", tarsus_mesh)
    tarsus_obj.location = knee_pos.lerp(ankle_pos, 0.5)
    tarsus_obj.rotation_euler = Euler((math.radians(8), math.radians(-side * 3), 0))
    tarsus_obj.data.materials.append(mat_feet)
    bpy.context.collection.objects.link(tarsus_obj)
    leg_objects.append(tarsus_obj)

    # Ankle Sphere
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=12, radius=0.016, location=ankle_pos)
    ankle_obj = bpy.context.active_object
    ankle_obj.name = f"Ankle_{'L' if side==-1 else 'R'}"
    ankle_obj.data.materials.append(mat_feet)
    for f in ankle_obj.data.polygons:
        f.use_smooth = True

    # Toes (3 front, 1 hind hallux)
    toe_configs = [
        (math.radians(-28), 0.14),   # Inner front toe
        (math.radians(0),   0.17),   # Middle front toe
        (math.radians(28),  0.14),   # Outer front toe
        (math.radians(180), 0.11),   # Rear toe (Hallux)
    ]

    for toe_idx, (angle, toe_len) in enumerate(toe_configs):
        bm_toe = bmesh.new()
        segments = 5
        num_sides = 8
        
        ring_verts = []
        for i in range(segments + 1):
            t = i / segments
            knuckle = 0.002 * math.sin(t * math.pi * 3) if t < 0.8 else 0.0
            r = max(0.0025, (0.010 * (1.0 - t * 0.7)) + knuckle)
            
            fwd = t * toe_len
            drop = -0.02 * (t ** 2) if angle != math.radians(180) else -0.01 * (t ** 2)
            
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
        claw_fwd = toe_len + 0.028
        claw_drop = (-0.02 if angle != math.radians(180) else -0.01) - 0.018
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