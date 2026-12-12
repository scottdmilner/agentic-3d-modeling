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

def create_flat_feather_mesh(name, length=0.10, width=0.022, curve=0.005):
    """Generates a thin, sleek feather blade lying flat along its length direction (-Y)."""
    bm = bmesh.new()
    steps = 8
    rows = []
    for i in range(steps + 1):
        t = i / steps
        w = width * math.sin(t * math.pi * 0.85 + 0.15) if t > 0 else 0.002
        y = -t * length
        z = -curve * (t**1.5)
        
        v_mid = bm.verts.new((0, y, z + 0.001))
        v_l = bm.verts.new((-w * 0.5, y, z))
        v_r = bm.verts.new((w * 0.5, y, z))
        rows.append((v_mid, v_l, v_r))
        
    for i in range(steps):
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
# BIRD BODY GEOMETRY (Upright Egg/Oval Shape, deeper Y than wide X)
# ==============================================================================

def build_bird_body():
    bm = bmesh.new()
    n_rings = 32
    n_segs = 32
    
    rings = []
    for r in range(n_rings + 1):
        u = r / n_rings  # 0 (top of head) to 1 (base of body)
        z = 0.26 - 0.38 * u
        
        if u < 0.25:  # Head region
            t = u / 0.25
            rad_factor = math.sin(t * math.pi * 0.5)
            rx = 0.052 * rad_factor
            ry = 0.060 * rad_factor
            y_center = 0.02 * t
        elif u < 0.40:  # Neck transition
            t = (u - 0.25) / 0.15
            rx = 0.052 * (1.0 - 0.12 * math.sin(t * math.pi))
            ry = 0.060 * (1.0 - 0.10 * math.sin(t * math.pi))
            y_center = 0.02 + 0.01 * t
        elif u < 0.80:  # Chest & Torso (deeper front-to-back than side-to-side)
            t = (u - 0.40) / 0.40
            shape = math.sin(t * math.pi)
            rx = 0.048 + 0.032 * shape  # Width X: max 0.080
            ry = 0.056 + 0.044 * shape  # Depth Y: max 0.100 (deeper than wide!)
            y_center = 0.03 * (1.0 - t) + (-0.02) * t
        else:  # Lower abdomen / rump taper
            t = (u - 0.80) / 0.20
            shape = math.cos(t * math.pi * 0.5)
            rx = 0.048 * shape
            ry = 0.056 * shape
            y_center = -0.02 - 0.04 * t

        if r == 0:
            v = bm.verts.new((0, 0, 0.26))
            rings.append([v])
        elif r == n_rings:
            v = bm.verts.new((0, y_center, z))
            rings.append([v])
        else:
            ring_verts = []
            for s in range(n_segs):
                phi = 2 * math.pi * s / n_segs
                x = rx * math.sin(phi)
                y_scale = ry * (1.08 if math.cos(phi) > 0 else 0.95)  # Plump chest forward
                y = y_center + y_scale * math.cos(phi)
                v = bm.verts.new((x, y, z))
                ring_verts.append(v)
            rings.append(ring_verts)

    # Build faces
    for s in range(n_segs):
        bm.faces.new((rings[0][0], rings[1][(s + 1) % n_segs], rings[1][s]))

    for r in range(1, n_rings - 1):
        for s in range(n_segs):
            v1 = rings[r][s]
            v2 = rings[r][(s + 1) % n_segs]
            v3 = rings[r + 1][(s + 1) % n_segs]
            v4 = rings[r + 1][s]
            bm.faces.new((v1, v2, v3, v4))

    for s in range(n_segs):
        bm.faces.new((rings[n_rings][0], rings[n_rings - 1][s], rings[n_rings - 1][(s + 1) % n_segs]))

    mesh = bpy.data.meshes.new("BirdBodyMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    body_obj = bpy.data.objects.new("Bird_Body", mesh)
    bpy.context.collection.objects.link(body_obj)
    
    # Procedural vertex colors (Pale gray head/chest to charcoal back)
    color_layer = mesh.color_attributes.new(name="Col", type='FLOAT_COLOR', domain='POINT')
    c_dark = Vector((0.12, 0.13, 0.15, 1.0))
    c_light = Vector((0.80, 0.82, 0.85, 1.0))

    for i, v in enumerate(mesh.vertices):
        co = v.co
        t_head = max(0.0, (co.z - 0.10) / 0.16)
        t_front = max(0.0, (co.y + 0.02) / 0.10)
        blend = max(0.0, min(1.0, 0.4 * t_head + 0.6 * t_front))
        
        if co.y < -0.01 and co.z < 0.10:
            blend *= 0.2
            
        final_col = c_dark.lerp(c_light, blend)
        color_layer.data[i].color = (final_col.x, final_col.y, final_col.z, final_col.w)

    body_obj.data.materials.append(mat_body)
    
    for f in mesh.polygons:
        f.use_smooth = True
        
    sub = body_obj.modifiers.new("Subsurf", 'SUBSURF')
    sub.levels = 2
    sub.render_levels = 2
    
    return body_obj

body_obj = build_bird_body()

# ==============================================================================
# FOLDED WINGS & TAIL (No sharp spikes, flush to torso)
# ==============================================================================

def build_folded_wing(side=-1):
    """Constructs a smooth folded wing hugging the body flank with flat overlaid feathers."""
    wing_objs = []
    
    # Smooth Wing Base Shell
    bm_wing = bmesh.new()
    n_length = 14
    n_width = 5
    wing_grid = []
    
    for i in range(n_length + 1):
        t = i / n_length
        if t < 0.4:
            lt = t / 0.4
            px = side * (0.065 + 0.015 * math.sin(lt * math.pi * 0.5))
            py = 0.035 - 0.065 * lt
            pz = 0.09 - 0.05 * lt
        else:
            lt = (t - 0.4) / 0.6
            px = side * (0.080 - 0.055 * lt)
            py = -0.03 - 0.14 * lt
            pz = 0.04 - 0.09 * lt
            
        w_max = 0.042 * math.sin(t * math.pi * 0.85 + 0.15) if t < 0.95 else 0.004
        thickness = 0.010 * (1.0 - t * 0.7)
        
        row = []
        for j in range(n_width + 1):
            w_t = (j / n_width - 0.5) * 2.0
            nx = side * math.cos(w_t * 0.5)
            x = px + nx * w_max * 0.5
            y = py
            z = pz + w_t * thickness
            row.append(bm_wing.verts.new((x, y, z)))
        wing_grid.append(row)
        
    for i in range(n_length):
        for j in range(n_width):
            v1 = wing_grid[i][j]
            v2 = wing_grid[i][j + 1]
            v3 = wing_grid[i + 1][j + 1]
            v4 = wing_grid[i + 1][j]
            bm_wing.faces.new((v1, v2, v3, v4))
            
    wing_mesh = bpy.data.meshes.new(f"WingBaseMesh_{'L' if side==-1 else 'R'}")
    bm_wing.to_mesh(wing_mesh)
    bm_wing.free()
    
    wing_shell = bpy.data.objects.new(f"WingBase_{'L' if side==-1 else 'R'}", wing_mesh)
    wing_shell.data.materials.append(mat_dark)
    for f in wing_mesh.polygons:
        f.use_smooth = True
    sub = wing_shell.modifiers.new("Subsurf", 'SUBSURF')
    sub.levels = 1
    bpy.context.collection.objects.link(wing_shell)
    wing_objs.append(wing_shell)
    
    # Flat layered feathers along wing contour
    f_mesh_prim = create_flat_feather_mesh("Feather_Prim", length=0.11, width=0.022, curve=0.006)
    f_mesh_cov = create_flat_feather_mesh("Feather_Cov", length=0.055, width=0.016, curve=0.003)
    
    # Primaries
    n_prim = 7
    for k in range(n_prim):
        t = 0.35 + 0.60 * (k / (n_prim - 1))
        px = side * (0.076 - 0.050 * t)
        py = 0.01 - 0.17 * t
        pz = 0.065 - 0.11 * t
        
        f_obj = bpy.data.objects.new(f"Feather_Prim_{'L' if side==-1 else 'R'}_{k}", f_mesh_prim)
        f_obj.location = Vector((px, py, pz))
        
        tangent = Vector((-side * 0.05, -0.17, -0.11)).normalized()
        rot_q = tangent.to_track_quat('-Y', 'Z')
        f_obj.rotation_euler = rot_q.to_euler()
        f_obj.rotation_euler.y += math.radians(side * 10)
        
        f_obj.data.materials.append(mat_dark)
        bpy.context.collection.objects.link(f_obj)
        wing_objs.append(f_obj)
        
    # Coverts with scattered white highlights
    n_cov = 9
    for row in range(2):
        for k in range(n_cov):
            t = 0.05 + 0.65 * (k / (n_cov - 1))
            px = side * (0.066 - 0.038 * t + row * side * 0.005)
            py = 0.032 - 0.13 * t + row * 0.008
            pz = 0.085 - 0.085 * t + row * 0.012
            
            f_obj = bpy.data.objects.new(f"Feather_Cov_{'L' if side==-1 else 'R'}_{row}_{k}", f_mesh_cov)
            f_obj.location = Vector((px, py, pz))
            
            tangent = Vector((-side * 0.04, -0.13, -0.08)).normalized()
            rot_q = tangent.to_track_quat('-Y', 'Z')
            f_obj.rotation_euler = rot_q.to_euler()
            f_obj.rotation_euler.y += math.radians(side * 12)
            
            if random.random() < 0.35:
                f_obj.data.materials.append(mat_white)
            else:
                f_obj.data.materials.append(mat_dark)
                
            bpy.context.collection.objects.link(f_obj)
            wing_objs.append(f_obj)
            
    return wing_objs

build_folded_wing(side=-1)
build_folded_wing(side=1)

# Tail (Neat fan wedge extending behind rump)
def build_tail():
    tail_objs = []
    n_feathers = 9
    tail_mesh = create_flat_feather_mesh("TailFeatherMesh", length=0.14, width=0.024, curve=0.005)
    
    for i in range(n_feathers):
        t = i / (n_feathers - 1)
        angle = math.radians((t - 0.5) * 24)
        
        x = (t - 0.5) * 0.040
        y = -0.095 - 0.01 * math.cos((t - 0.5) * math.pi)
        z = -0.035 - 0.012 * (1.0 - math.cos((t - 0.5) * math.pi))
        
        t_obj = bpy.data.objects.new(f"Tail_Feather_{i}", tail_mesh)
        t_obj.location = Vector((x, y, z))
        t_obj.rotation_euler = Euler((math.radians(-10), math.radians(0), angle))
        t_obj.data.materials.append(mat_dark)
        
        bpy.context.collection.objects.link(t_obj)
        tail_objs.append(t_obj)
        
    return tail_objs

build_tail()

# ==============================================================================
# BEAK & EYES
# ==============================================================================

# Salmon-pink beak
bm_beak = bmesh.new()
beak_len = 0.075
n_ring = 8
n_side = 12
grid = []

for j in range(n_ring + 1):
    t = j / n_ring
    radius = 0.017 * (1.0 - t**0.75) + 0.001
    y_pos = t * beak_len
    z_drop = -0.012 * (t**1.6)
    
    ring = []
    for i in range(n_side):
        ang = 2 * math.pi * i / n_side
        bx = radius * math.cos(ang) * 0.70
        bz = radius * math.sin(ang) + z_drop
        ring.append(bm_beak.verts.new((bx, y_pos, bz)))
    grid.append(ring)

for j in range(n_ring):
    for i in range(n_side):
        v1 = grid[j][i]
        v2 = grid[j][(i + 1) % n_side]
        v3 = grid[j + 1][(i + 1) % n_side]
        v4 = grid[j + 1][i]
        bm_beak.faces.new((v1, v2, v3, v4))

beak_mesh = bpy.data.meshes.new("BeakMesh")
bm_beak.to_mesh(beak_mesh)
bm_beak.free()

beak_obj = bpy.data.objects.new("Beak", beak_mesh)
beak_obj.location = Vector((0, 0.065, 0.19))
beak_obj.rotation_euler = Euler((math.radians(-4), 0, 0))
beak_obj.data.materials.append(mat_beak)
for f in beak_mesh.polygons:
    f.use_smooth = True
sub_beak = beak_obj.modifiers.new("Subsurf", 'SUBSURF')
sub_beak.levels = 1
bpy.context.collection.objects.link(beak_obj)

# Dark glossy eyes
for side in [-1, 1]:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=16, radius=0.011, location=(side * 0.040, 0.048, 0.202))
    eye_obj = bpy.context.active_object
    eye_obj.name = f"Eye_{'L' if side==-1 else 'R'}"
    eye_obj.data.materials.append(mat_eye)
    for f in eye_obj.data.polygons:
        f.use_smooth = True

# ==============================================================================
# LEGS & CLAWED FEET (Positioned under center of mass)
# ==============================================================================

def build_legs():
    leg_objs = []
    
    for side in [-1, 1]:
        # Smooth Thigh (Feathered base tapering into leg)
        thigh_mesh = create_cylinder_mesh("ThighMesh", radius1=0.026, radius2=0.014, depth=0.065, segments=12)
        thigh_obj = bpy.data.objects.new(f"Thigh_{'L' if side==-1 else 'R'}", thigh_mesh)
        thigh_obj.location = Vector((side * 0.035, -0.005, -0.07))
        thigh_obj.rotation_euler = Euler((math.radians(12), math.radians(side * 8), 0))
        thigh_obj.data.materials.append(mat_body)
        bpy.context.collection.objects.link(thigh_obj)
        leg_objs.append(thigh_obj)
        
        # Orange-Red Tarsus (Slender lower leg)
        tarsus_pos = Vector((side * 0.038, 0.005, -0.135))
        tarsus_mesh = create_cylinder_mesh("TarsusMesh", radius1=0.007, radius2=0.006, depth=0.09, segments=12)
        tarsus_obj = bpy.data.objects.new(f"Tarsus_{'L' if side==-1 else 'R'}", tarsus_mesh)
        tarsus_obj.location = tarsus_pos
        tarsus_obj.rotation_euler = Euler((math.radians(-5), math.radians(-side * 3), 0))
        tarsus_obj.data.materials.append(mat_feet)
        bpy.context.collection.objects.link(tarsus_obj)
        leg_objs.append(tarsus_obj)
        
        # Ankle Joint
        ankle_pos = Vector((side * 0.038, 0.010, -0.178))
        bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=10, radius=0.008, location=ankle_pos)
        ankle_obj = bpy.context.active_object
        ankle_obj.name = f"Ankle_{'L' if side==-1 else 'R'}"
        ankle_obj.data.materials.append(mat_feet)
        for f in ankle_obj.data.polygons:
            f.use_smooth = True
        leg_objs.append(ankle_obj)
        
        # Clawed Toes
        toe_configs = [
            (math.radians(-28), 0.055),  # Inner front
            (math.radians(0),   0.068),  # Middle front
            (math.radians(28),  0.055),  # Outer front
            (math.radians(180), 0.042),  # Hallux (rear)
        ]
        
        for toe_idx, (angle, toe_len) in enumerate(toe_configs):
            bm_toe = bmesh.new()
            n_seg = 6
            n_sides = 8
            ring_verts = []
            
            for i in range(n_seg + 1):
                t = i / n_seg
                knuckle = 0.001 * math.sin(t * math.pi * 3) if t < 0.85 else 0.0
                r = max(0.0015, (0.0045 * (1.0 - t * 0.6)) + knuckle)
                
                fwd = t * toe_len
                drop = -0.008 * (t**2) if angle != math.radians(180) else -0.004 * (t**2)
                
                dx = fwd * math.sin(angle)
                dy = fwd * math.cos(angle)
                dz = drop
                
                ring = []
                for k in range(n_sides):
                    phi = 2 * math.pi * k / n_sides
                    rx = r * math.cos(phi)
                    ry = r * math.sin(phi)
                    vx = dx + rx * math.cos(angle)
                    vy = dy - rx * math.sin(angle)
                    vz = dz + ry
                    ring.append(bm_toe.verts.new((vx, vy, vz)))
                ring_verts.append(ring)
                
            for i in range(n_seg):
                for k in range(n_sides):
                    v1 = ring_verts[i][k]
                    v2 = ring_verts[i][(k + 1) % n_sides]
                    v3 = ring_verts[i + 1][(k + 1) % n_sides]
                    v4 = ring_verts[i + 1][k]
                    bm_toe.faces.new((v1, v2, v3, v4))
                    
            # Sharp claw tip
            claw_fwd = toe_len + 0.012
            claw_drop = (-0.008 if angle != math.radians(180) else -0.004) - 0.006
            claw_tip = Vector((claw_fwd * math.sin(angle), claw_fwd * math.cos(angle), claw_drop))
            v_claw = bm_toe.verts.new(claw_tip)
            for k in range(n_sides):
                v1 = ring_verts[n_seg][k]
                v2 = ring_verts[n_seg][(k + 1) % n_sides]
                bm_toe.faces.new((v1, v2, v_claw))
                
            t_mesh = bpy.data.meshes.new(f"ToeMesh_{toe_idx}")
            bm_toe.to_mesh(t_mesh)
            bm_toe.free()
            
            t_obj = bpy.data.objects.new(f"Toe_{'L' if side==-1 else 'R'}_{toe_idx}", t_mesh)
            t_obj.location = ankle_pos
            t_obj.data.materials.append(mat_feet)
            for f in t_mesh.polygons:
                f.use_smooth = True
            bpy.context.collection.objects.link(t_obj)
            leg_objs.append(t_obj)
            
    return leg_objs

build_legs()

# Select main bird body
bpy.ops.object.select_all(action='DESELECT')
body_obj.select_set(True)
bpy.context.view_layer.objects.active = body_obj
