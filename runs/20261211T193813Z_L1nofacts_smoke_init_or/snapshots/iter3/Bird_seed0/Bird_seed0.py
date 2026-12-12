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
# BIRD BODY & HEAD GEOMETRY (Smooth Dome Head & Plump Torso)
# ==============================================================================

bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=36, radius=1.0, location=(0, 0, 0))
body_obj = bpy.context.active_object
body_obj.name = "Bird_Body"

mesh = body_obj.data

# Deform UV sphere directly using relative sphere coordinates to preserve a perfectly smooth dome top cap
for v in mesh.vertices:
    x0, y0, z0 = v.co  # Spherical surface coordinates (-1 to +1)
    
    # Normalized height 0 (bottom) to 1 (top of head)
    z_norm = (z0 + 1.0) / 2.0
    
    # Torso and Head radius envelope profile
    r_torso = 0.34 * math.exp(-((z_norm - 0.35) / 0.30)**2)
    r_head = 0.22 * math.exp(-((z_norm - 0.85) / 0.18)**2)
    r = max(r_torso, r_head) + 0.04 * (1.0 - (z_norm - 0.5)**2)
    
    # Scale x0, y0 smoothly so top pole naturally converges to a smooth rounded dome head
    x = x0 * r * 0.85
    y_shift = 0.08 * math.exp(-((z_norm - 0.40) / 0.30)**2) + 0.05 * math.exp(-((z_norm - 0.85) / 0.20)**2)
    y = y0 * r * 0.95 + y_shift
    
    # Smooth upright height mapping
    z = 0.15 + (z0 + 1.0) * 0.48 + 0.04 * (1.0 - z0**2)
    
    v.co = Vector((x, y, z))

# Vertex color gradient: Light gray on chest/head, dark charcoal on back/spine
color_layer = mesh.color_attributes.new(name="Col", type='FLOAT_COLOR', domain='POINT')
c_dark = Vector((0.12, 0.13, 0.15, 1.0))       # Dark charcoal back
c_light = Vector((0.84, 0.86, 0.90, 1.0))      # Pale light gray chest/face

for i, v in enumerate(mesh.vertices):
    co = v.co
    front_blend = math.sin(max(0.0, min(1.0, (co.y + 0.05) / 0.35)) * math.pi * 0.5)
    height_blend = max(0.0, min(1.0, (co.z - 0.70) / 0.35))
    
    blend = max(front_blend, height_blend * 0.85)
    if co.y < -0.05 and co.z < 0.80:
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
    radius = (0.045 * (1.0 - t**0.85)) + 0.004
    y_pos = t * beak_length
    z_drop = -0.035 * (t**1.8)
    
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
beak_obj.location = Vector((0, 0.19, 0.98))
beak_obj.rotation_euler = Euler((math.radians(6), 0, 0))
beak_obj.data.materials.append(mat_beak)

mod_beak = beak_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_beak.levels = 1
for f in beak_mesh.polygons:
    f.use_smooth = True

bpy.context.collection.objects.link(beak_obj)

# Eyes embedded smoothly into head mesh
for side in [-1, 1]:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=16, radius=0.026, location=(side * 0.085, 0.135, 0.995))
    eye_obj = bpy.context.active_object
    eye_obj.name = f"Eye_{'L' if side==-1 else 'R'}"
    eye_obj.data.materials.append(mat_eye)
    for f in eye_obj.data.polygons:
        f.use_smooth = True

# ==============================================================================
# FOLDED WINGS (Solid Volumetric Wing Masses Flush Against Torso Flank)
# ==============================================================================

def create_folded_wing_mesh(name="FoldedWing", side=-1):
    """Creates a thick, volumetric folded wing mass tucked flush against the bird's flank."""
    bm = bmesh.new()
    steps = 18
    ring_segs = 14
    
    # Wing trajectory hugging the side of the body flank tightly
    spine = []
    for i in range(steps + 1):
        t = i / steps
        wx = side * (0.175 - 0.085 * (t**1.1))
        wy = 0.08 - 0.46 * t
        wz = 0.76 - 0.34 * t + 0.03 * math.sin(t * math.pi)
        spine.append(Vector((wx, wy, wz)))
        
    rings = []
    for i in range(steps + 1):
        t = i / steps
        pos = spine[i]
        
        if i < steps:
            tangent = (spine[i+1] - pos).normalized()
        else:
            tangent = (pos - spine[i-1]).normalized()
            
        outward = Vector((side * 0.85, 0.15, 0.1)).normalized()
        up = tangent.cross(outward).normalized()
        outward = up.cross(tangent).normalized()
        
        # Volumetric cross-section: substantial thickness and realistic height profile
        w = 0.125 * math.sin((0.08 + 0.84 * t) * math.pi) + 0.018 * (1.0 - t)
        th = 0.052 * math.sin((0.08 + 0.84 * t) * math.pi) + 0.012 * (1.0 - t) + 0.006
        
        ring = []
        for s in range(ring_segs):
            ang = 2 * math.pi * s / ring_segs
            cos_a = math.cos(ang)
            sin_a = math.sin(ang)
            # Flatten slightly on the inner side facing body, bulge outward on exterior
            rx = cos_a * th * (1.1 if cos_a > 0 else 0.75)
            rz = sin_a * w
            
            v_co = pos + outward * rx + up * rz
            ring.append(bm.verts.new(v_co))
        rings.append(ring)
        
    for i in range(steps):
        for s in range(ring_segs):
            v1 = rings[i][s]
            v2 = rings[i][(s + 1) % ring_segs]
            v3 = rings[i + 1][(s + 1) % ring_segs]
            v4 = rings[i + 1][s]
            bm.faces.new((v1, v2, v3, v4))
            
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    
    wmesh = bpy.data.meshes.new(name)
    bm.to_mesh(wmesh)
    bm.free()
    
    for f in wmesh.polygons:
        f.use_smooth = True
    return wmesh

# Build left and right tucked folded wings
for side in [-1, 1]:
    s_name = 'L' if side == -1 else 'R'
    w_mesh = create_folded_wing_mesh(f"WingMesh_{s_name}", side=side)
    w_obj = bpy.data.objects.new(f"Wing_{s_name}", w_mesh)
    w_obj.data.materials.append(mat_dark)
    
    mod_sub_w = w_obj.modifiers.new("Subsurf", 'SUBSURF')
    mod_sub_w.levels = 1
    bpy.context.collection.objects.link(w_obj)
    
    # White feather highlights lying flat on outer wing coverts
    for h_idx in range(4):
        ht = (h_idx + 1) / 5.0
        h_pos = Vector((side * (0.21 - 0.035 * ht), 0.02 - 0.15 * ht, 0.71 - 0.09 * ht))
        
        bm_h = bmesh.new()
        hw, hl = 0.022, 0.055
        v0 = bm_h.verts.new((-hw*0.5, 0, 0))
        v1 = bm_h.verts.new((hw*0.5, 0, 0))
        v2 = bm_h.verts.new((hw*0.4, -hl, -0.003))
        v3 = bm_h.verts.new((-hw*0.4, -hl, -0.003))
        bm_h.faces.new((v0, v1, v2, v3))
        
        hmesh = bpy.data.meshes.new(f"WingHighlightMesh_{s_name}_{h_idx}")
        bm_h.to_mesh(hmesh)
        bm_h.free()
        
        h_obj = bpy.data.objects.new(f"WingHighlight_{s_name}_{h_idx}", hmesh)
        h_obj.location = h_pos
        h_obj.rotation_euler = Euler((math.radians(35 + h_idx * 5), math.radians(side * 8), math.radians(-side * 5)))
        h_obj.data.materials.append(mat_white)
        for f in hmesh.polygons:
            f.use_smooth = True
        bpy.context.collection.objects.link(h_obj)

# ==============================================================================
# TAIL STRUCTURE (Cohesive Tapered 3D Tail)
# ==============================================================================

def create_tail_structure():
    """Constructs a smooth, tapered, cohesive tail structure extending from lower rear."""
    bm = bmesh.new()
    steps = 14
    ring_segs = 12
    length = 0.35
    
    rings = []
    for i in range(steps + 1):
        t = i / steps
        y = -0.16 - t * length
        z = 0.50 - t * 0.14 - 0.02 * math.sin(t * math.pi)
        
        # Smooth tail fan profile: gracefully tapering towards tip
        w = 0.075 * (1.0 - 0.45 * t) + 0.035 * math.sin(t * math.pi * 0.8)
        th = 0.016 * (1.0 - 0.7 * t) + 0.003
        
        pos = Vector((0.0, y, z))
        ring = []
        for s in range(ring_segs):
            ang = 2 * math.pi * s / ring_segs
            rx = math.cos(ang) * w
            rz = math.sin(ang) * th
            ring.append(bm.verts.new(pos + Vector((rx, 0, rz))))
        rings.append(ring)
        
    for i in range(steps):
        for s in range(ring_segs):
            v1 = rings[i][s]
            v2 = rings[i][(s + 1) % ring_segs]
            v3 = rings[i + 1][(s + 1) % ring_segs]
            v4 = rings[i + 1][s]
            bm.faces.new((v1, v2, v3, v4))
            
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    
    tmesh = bpy.data.meshes.new("TailWedgeMesh")
    bm.to_mesh(tmesh)
    bm.free()
    
    for f in tmesh.polygons:
        f.use_smooth = True
    return tmesh

tail_mesh = create_tail_structure()
tail_obj = bpy.data.objects.new("Bird_Tail", tail_mesh)
tail_obj.data.materials.append(mat_dark)

mod_sub_t = tail_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_sub_t.levels = 1
bpy.context.collection.objects.link(tail_obj)

# ==============================================================================
# LEGS & CLAWED FEET (Orange-Red)
# ==============================================================================

def build_foot(side=-1):
    """Constructs an orange-red leg and clawed foot in standing/perching pose."""
    leg_objects = []
    
    hip_pos = Vector((side * 0.10, 0.01, 0.38))
    ankle_pos = Vector((side * 0.11, 0.03, 0.16))
    
    # Upper Feathered Thigh
    thigh_mesh = create_cylinder_mesh("ThighMesh", radius1=0.045, radius2=0.025, depth=0.14, segments=12)
    thigh_obj = bpy.data.objects.new(f"Thigh_{'L' if side==-1 else 'R'}", thigh_mesh)
    thigh_obj.location = hip_pos.lerp(ankle_pos, 0.3)
    thigh_obj.rotation_euler = Euler((math.radians(-12), math.radians(side*8), 0))
    thigh_obj.data.materials.append(mat_body)
    bpy.context.collection.objects.link(thigh_obj)
    leg_objects.append(thigh_obj)

    # Lower Leg (Tarsus) - Orange Red cylinder
    tarsus_mesh = create_cylinder_mesh("TarsusMesh", radius1=0.014, radius2=0.012, depth=0.18, segments=12)
    tarsus_obj = bpy.data.objects.new(f"Tarsus_{'L' if side==-1 else 'R'}", tarsus_mesh)
    tarsus_obj.location = ankle_pos.lerp(hip_pos, 0.3)
    tarsus_obj.rotation_euler = Euler((math.radians(8), math.radians(-side*4), 0))
    tarsus_obj.data.materials.append(mat_feet)
    bpy.context.collection.objects.link(tarsus_obj)
    leg_objects.append(tarsus_obj)

    # Foot Joint / Ankle Sphere
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=12, radius=0.018, location=ankle_pos)
    ankle_obj = bpy.context.active_object
    ankle_obj.name = f"Ankle_{'L' if side==-1 else 'R'}"
    ankle_obj.data.materials.append(mat_feet)
    for f in ankle_obj.data.polygons:
        f.use_smooth = True

    # Toes (3 front, 1 rear hallux)
    toe_configs = [
        (math.radians(-28), 0.14),   # Inner front toe
        (math.radians(0),   0.17),   # Middle front toe
        (math.radians(28),  0.14),   # Outer front toe
        (math.radians(180), 0.11),   # Rear toe (Hallux)
    ]

    for toe_idx, (angle, toe_len) in enumerate(toe_configs):
        bm_toe = bmesh.new()
        segments = 6
        num_sides = 8
        
        ring_verts = []
        for i in range(segments + 1):
            t = i / segments
            knuckle = 0.0025 * math.sin(t * math.pi * 3) if t < 0.8 else 0.0
            r = max(0.0025, (0.010 * (1.0 - t * 0.65)) + knuckle)
            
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
        claw_fwd = toe_len + 0.028
        claw_drop = (-0.035 if angle != math.radians(180) else -0.018) - 0.02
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