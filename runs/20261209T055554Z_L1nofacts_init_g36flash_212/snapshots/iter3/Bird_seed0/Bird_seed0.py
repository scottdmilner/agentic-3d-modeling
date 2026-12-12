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
bsdf_dark.inputs['Base Color'].default_value = (0.11, 0.12, 0.14, 1.0)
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
bsdf_beak.inputs['Base Color'].default_value = (0.95, 0.45, 0.35, 1.0)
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
# BIRD BODY GEOMETRY (Smooth neck transition, plump chest, sleek form)
# ==============================================================================

bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=36, radius=1.0, location=(0, 0, 0))
body_obj = bpy.context.active_object
body_obj.name = "Bird_Body"

mesh = body_obj.data

# Deform UV sphere with continuous smooth curves to eliminate sharp cuts at neck
for v in mesh.vertices:
    x0, y0, z0 = v.co
    u = (z0 + 1.0) / 2.0  # Normalized height 0.0 to 1.0
    
    # Smooth neck waist using Gaussian curve centered at u = 0.72
    neck_factor = 1.0 - 0.22 * math.exp(-((u - 0.72) / 0.10)**2)
    
    # Smooth chest bulge forward (Y offset) centered at u = 0.45
    y_chest = 0.14 * math.exp(-((u - 0.45) / 0.22)**2)
    
    # Scale profile for body width and depth
    scale_x = (0.40 * math.sin(u * math.pi)**0.70 + 0.04) * neck_factor
    scale_y = (0.42 * math.sin(u * math.pi)**0.70 + 0.04) * neck_factor
    
    # Transform coordinates continuously
    x_new = x0 * scale_x
    y_new = y0 * scale_y + y_chest
    z_new = 0.20 + 0.95 * u
    
    v.co = Vector((x_new, y_new, z_new))

# Procedural vertex colors: pale gray head/chest transitioning smoothly to charcoal back
color_layer = mesh.color_attributes.new(name="Col", type='FLOAT_COLOR', domain='POINT')
c_dark = Vector((0.11, 0.12, 0.14, 1.0))       # Dark charcoal back
c_light = Vector((0.82, 0.84, 0.88, 1.0))      # Lighter pale gray chest/head

for i, v in enumerate(mesh.vertices):
    co = v.co
    height_factor = (co.z - 0.20) / 0.95
    front_factor = (co.y + 0.12) / 0.45
    
    blend = height_factor * 0.40 + front_factor * 0.60
    blend = max(0.0, min(1.0, blend))
    
    if co.y < 0.02 and co.z < 0.85:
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
# BEAK & EYES (Thicker base, curved shorebird/gull bill)
# ==============================================================================

# Reshaped beak: thicker at base with a graceful downward curve
bm_beak = bmesh.new()
beak_length = 0.26
ring_segs = 16
length_segs = 12

beak_grid = []
for j in range(length_segs + 1):
    t = j / length_segs
    
    # Substantial base tapering smoothly to tip
    r_x = (0.055 * (1.0 - 0.85 * (t**0.7))) + 0.005
    r_z = (0.062 * (1.0 - 0.85 * (t**0.7))) + 0.005
    
    y_pos = t * beak_length
    # Gentle downward curve along the beak length
    z_drop = -0.05 * (t**1.6)
    
    ring = []
    for i in range(ring_segs):
        ang = 2 * math.pi * i / ring_segs
        bx = r_x * math.cos(ang)
        bz = r_z * math.sin(ang) + z_drop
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
beak_obj.location = Vector((0, 0.24, 0.94))
beak_obj.rotation_euler = Euler((math.radians(8), 0, 0))
beak_obj.data.materials.append(mat_beak)

mod_beak = beak_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_beak.levels = 1
for f in beak_mesh.polygons:
    f.use_smooth = True

bpy.context.collection.objects.link(beak_obj)

# Eyes (Dark glossy spheres cleanly set into head sides)
for side in [-1, 1]:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=16, radius=0.035, location=(side * 0.10, 0.16, 0.96))
    eye_obj = bpy.context.active_object
    eye_obj.name = f"Eye_{'L' if side==-1 else 'R'}"
    eye_obj.data.materials.append(mat_eye)
    for f in eye_obj.data.polygons:
        f.use_smooth = True

# ==============================================================================
# DISTINCT FOLDED WINGS (Volumetric body-hugging wing forms & primary feathers)
# ==============================================================================

def build_folded_wing(side=-1):
    """Constructs a volumetric, sculpted folded wing that clearly stands out on the side of the body."""
    bm = bmesh.new()
    
    num_sections = 14
    pts_per_sec = 16
    sec_rings = []
    
    for s in range(num_sections):
        t = s / (num_sections - 1)
        
        # Wing path defining a prominent folded wing along the body side extending back
        cx = side * (0.17 - 0.08 * t + 0.04 * math.sin(t * math.pi))
        cy = 0.16 - 0.52 * t
        cz = 0.78 - 0.32 * t - 0.05 * (t**2)
        center = Vector((cx, cy, cz))
        
        # Cross section dimensions (volumetric shoulder area tapering towards tail)
        width_out = (0.065 * (1.0 - 0.70 * (t**0.6)) + 0.008)  # Bulge outward
        height_sec = (0.12 * (1.0 - 0.65 * (t**0.7)) + 0.015)  # Vertical thickness
        
        # Wing orientation angles along body curve
        tilt_roll = side * math.radians(20 + 15 * t)
        tilt_pitch = math.radians(15 + 10 * t)
        
        ring = []
        for i in range(pts_per_sec):
            ang = 2 * math.pi * i / pts_per_sec
            
            # Sculpted airfoil cross-section profile
            lx = width_out * math.cos(ang)
            lz = height_sec * math.sin(ang)
            
            # Flatten inner side facing body for clean fit
            if (side < 0 and lx < 0) or (side > 0 and lx > 0):
                lx *= 0.45
                
            # Apply local rotations
            rx = lx * math.cos(tilt_roll) - lz * math.sin(tilt_roll)
            rz = lx * math.sin(tilt_roll) + lz * math.cos(tilt_roll)
            
            ry = -rz * math.sin(tilt_pitch)
            rz_final = rz * math.cos(tilt_pitch)
            
            v_pos = center + Vector((rx, ry, rz_final))
            ring.append(bm.verts.new(v_pos))
            
        sec_rings.append(ring)
        
    for s in range(num_sections - 1):
        for i in range(pts_per_sec):
            v1 = sec_rings[s][i]
            v2 = sec_rings[s][(i + 1) % pts_per_sec]
            v3 = sec_rings[s + 1][(i + 1) % pts_per_sec]
            v4 = sec_rings[s + 1][i]
            bm.faces.new((v1, v2, v3, v4))
            
    bm.faces.new(list(reversed(sec_rings[0])))
    bm.faces.new(sec_rings[-1])
    
    wing_mesh = bpy.data.meshes.new(f"WingMesh_{'L' if side==-1 else 'R'}")
    bm.to_mesh(wing_mesh)
    bm.free()
    
    wing_obj = bpy.data.objects.new(f"Wing_{'L' if side==-1 else 'R'}", wing_mesh)
    wing_obj.data.materials.append(mat_dark)
    
    mod_w = wing_obj.modifiers.new("Subsurf", 'SUBSURF')
    mod_w.levels = 2
    for f in wing_mesh.polygons:
        f.use_smooth = True
        
    bpy.context.collection.objects.link(wing_obj)
    
    # Distinct Layered Primary Flight Feathers sweeping past body towards tail
    for p_i in range(6):
        bm_p = bmesh.new()
        p_len = 0.22 - p_i * 0.02
        p_w = 0.028
        
        v0 = bm_p.verts.new((0, 0, 0))
        v1 = bm_p.verts.new((side * p_w, -p_len * 0.5, 0.003))
        v2 = bm_p.verts.new((0, -p_len, 0))
        v3 = bm_p.verts.new((-side * p_w * 0.4, -p_len * 0.5, -0.003))
        bm_p.faces.new((v0, v1, v2, v3))
        
        p_mesh = bpy.data.meshes.new(f"PrimaryFeather_{p_i}")
        bm_p.to_mesh(p_mesh)
        bm_p.free()
        
        p_obj = bpy.data.objects.new(f"Primary_{'L' if side==-1 else 'R'}_{p_i}", p_mesh)
        p_obj.location = Vector((side * (0.09 - p_i * 0.012), -0.20 - p_i * 0.03, 0.54 - p_i * 0.025))
        p_obj.rotation_euler = Euler((math.radians(24), math.radians(side * 6), math.radians(-side * 4)))
        p_obj.data.materials.append(mat_dark)
        for f in p_mesh.polygons:
            f.use_smooth = True
        bpy.context.collection.objects.link(p_obj)

    # White feather highlight patches on upper wing coverts
    for h_i in range(5):
        bm_h = bmesh.new()
        h_w = 0.022
        h_l = 0.05
        v0 = bm_h.verts.new((0, 0, 0))
        v1 = bm_h.verts.new((side * h_w, -h_l * 0.5, 0.002))
        v2 = bm_h.verts.new((0, -h_l, 0))
        v3 = bm_h.verts.new((-side * h_w * 0.3, -h_l * 0.5, -0.002))
        bm_h.faces.new((v0, v1, v2, v3))
        
        h_mesh = bpy.data.meshes.new(f"Highlight_{h_i}")
        bm_h.to_mesh(h_mesh)
        bm_h.free()
        
        h_obj = bpy.data.objects.new(f"Highlight_{'L' if side==-1 else 'R'}_{h_i}", h_mesh)
        h_obj.location = Vector((side * 0.18, 0.04 - h_i * 0.045, 0.73 - h_i * 0.045))
        h_obj.rotation_euler = Euler((math.radians(18), math.radians(side * 22), math.radians(-side * 4)))
        h_obj.data.materials.append(mat_white)
        for f in h_mesh.polygons:
            f.use_smooth = True
        bpy.context.collection.objects.link(h_obj)

build_folded_wing(side=-1) # Left Wing
build_folded_wing(side=1)  # Right Wing

# Sleek Tail Feathers Assembly extending cleanly backward
bm_tail = bmesh.new()
tail_count = 7
for i in range(tail_count):
    t = i / max(1, tail_count - 1)
    x_off = (t - 0.5) * 0.09
    y_off = -0.34 - abs(t - 0.5) * 0.02
    z_off = 0.44 - abs(t - 0.5) * 0.01
    
    t_len = 0.25
    t_w = 0.024
    
    v0 = bm_tail.verts.new((x_off, y_off, z_off))
    v1 = bm_tail.verts.new((x_off + t_w, y_off - t_len * 0.5, z_off - 0.05))
    v2 = bm_tail.verts.new((x_off, y_off - t_len, z_off - 0.10))
    v3 = bm_tail.verts.new((x_off - t_w, y_off - t_len * 0.5, z_off - 0.05))
    bm_tail.faces.new((v0, v1, v2, v3))

tail_mesh = bpy.data.meshes.new("TailMesh")
bm_tail.to_mesh(tail_mesh)
bm_tail.free()

tail_obj = bpy.data.objects.new("Tail", tail_mesh)
tail_obj.data.materials.append(mat_dark)
for f in tail_mesh.polygons:
    f.use_smooth = True
bpy.context.collection.objects.link(tail_obj)

# ==============================================================================
# LEGS & CLAWED FEET (Orange-Red upright perching pose)
# ==============================================================================

def build_foot(side=-1):
    """Constructs an orange-red leg and clawed foot in perching pose."""
    leg_objects = []
    
    hip_pos = Vector((side * 0.11, 0.02, 0.42))
    ankle_pos = Vector((side * 0.12, 0.04, 0.18))
    
    # Upper Feathered Thigh
    thigh_mesh = create_cylinder_mesh("ThighMesh", radius1=0.045, radius2=0.025, depth=0.14, segments=12)
    thigh_obj = bpy.data.objects.new(f"Thigh_{'L' if side==-1 else 'R'}", thigh_mesh)
    thigh_obj.location = hip_pos.lerp(ankle_pos, 0.3)
    thigh_obj.rotation_euler = Euler((math.radians(-15), math.radians(side*10), 0))
    thigh_obj.data.materials.append(mat_body)
    bpy.context.collection.objects.link(thigh_obj)
    leg_objects.append(thigh_obj)

    # Lower Leg (Tarsus) - Orange Red cylinder
    tarsus_mesh = create_cylinder_mesh("TarsusMesh", radius1=0.015, radius2=0.013, depth=0.22, segments=12)
    tarsus_obj = bpy.data.objects.new(f"Tarsus_{'L' if side==-1 else 'R'}", tarsus_mesh)
    tarsus_obj.location = ankle_pos.lerp(hip_pos, 0.3)
    tarsus_obj.rotation_euler = Euler((math.radians(10), math.radians(-side*5), 0))
    tarsus_obj.data.materials.append(mat_feet)
    bpy.context.collection.objects.link(tarsus_obj)
    leg_objects.append(tarsus_obj)

    # Ankle Joint
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=12, radius=0.018, location=ankle_pos)
    ankle_obj = bpy.context.active_object
    ankle_obj.name = f"Ankle_{'L' if side==-1 else 'R'}"
    ankle_obj.data.materials.append(mat_feet)
    for f in ankle_obj.data.polygons:
        f.use_smooth = True

    # Toes (3 front, 1 hind hallux)
    toe_configs = [
        (math.radians(-32), 0.15),   # Inner front toe
        (math.radians(0),   0.19),   # Middle front toe
        (math.radians(32),  0.15),   # Outer front toe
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
        claw_fwd = toe_len + 0.03
        claw_drop = (-0.04 if angle != math.radians(180) else -0.02) - 0.022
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
