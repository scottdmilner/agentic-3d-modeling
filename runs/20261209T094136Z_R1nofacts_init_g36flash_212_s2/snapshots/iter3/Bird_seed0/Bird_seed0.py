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

# 1. Main Body Material (Vertex color gradient: pale gray head/chest & charcoal back)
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

def create_flat_feather_mesh(name, length=0.020, width=0.011, curve=0.001):
    """Generates a compact quad-strip covert feather scale lying flat along -Y."""
    bm = bmesh.new()
    steps = 5
    rows = []
    for i in range(steps + 1):
        t = i / steps
        w = width * math.sin(t * math.pi * 0.85 + 0.15) if t > 0 else 0.002
        y = -t * length
        z = -curve * (t**1.5)
        
        v_l = bm.verts.new((-w * 0.5, y, z))
        v_r = bm.verts.new((w * 0.5, y, z))
        rows.append((v_l, v_r))
        
    for i in range(steps):
        l1, r1 = rows[i]
        l2, r2 = rows[i + 1]
        bm.faces.new((l1, r1, r2, l2))
        
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for f in mesh.polygons:
        f.use_smooth = True
    return mesh

# ==============================================================================
# BIRD BODY GEOMETRY (Smooth rounded head silhouette, plump torso)
# ==============================================================================

def build_bird_body():
    bm = bmesh.new()
    n_rings = 36
    n_segs = 32
    
    rings = []
    for r in range(n_rings + 1):
        u = r / n_rings  # 0 (top of head dome) to 1 (base of body)
        z = 0.25 - 0.38 * u
        
        if u < 0.22:  # Rounded Crown / Head Dome (spherical curvature profile)
            t = u / 0.22
            rad_factor = math.sqrt(max(0.001, 1.0 - (1.0 - t)**2))
            rx = 0.054 * rad_factor
            ry = 0.058 * rad_factor
            y_center = 0.015 * t
        elif u < 0.36:  # Smooth Neck transition into nape
            t = (u - 0.22) / 0.14
            rx = 0.054 - 0.004 * math.sin(t * math.pi)
            ry = 0.058 - 0.003 * math.sin(t * math.pi)
            y_center = 0.015 + 0.010 * t
        elif u < 0.80:  # Chest & Torso (Plump shorebird profile)
            t = (u - 0.36) / 0.44
            shape = math.sin(t * math.pi)
            rx = 0.050 + 0.033 * shape
            ry = 0.055 + 0.043 * shape
            y_center = 0.025 * (1.0 - t) + (-0.020) * t
        else:  # Rump / Abdomen taper
            t = (u - 0.80) / 0.20
            shape = math.cos(t * math.pi * 0.5)
            rx = 0.050 * shape
            ry = 0.055 * shape
            y_center = -0.020 - 0.035 * t

        if r == 0:
            v = bm.verts.new((0, 0, 0.25))
            rings.append([v])
        elif r == n_rings:
            v = bm.verts.new((0, y_center, z))
            rings.append([v])
        else:
            ring_verts = []
            for s in range(n_segs):
                phi = 2 * math.pi * s / n_segs
                x = rx * math.sin(phi)
                y_scale = ry * (1.08 if math.cos(phi) > 0 else 0.95)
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
    
    # Procedural vertex colors (Pale gray head/chest to dark charcoal back)
    color_layer = mesh.color_attributes.new(name="Col", type='FLOAT_COLOR', domain='POINT')
    c_dark = Vector((0.12, 0.13, 0.15, 1.0))
    c_light = Vector((0.82, 0.84, 0.87, 1.0))

    for i, v in enumerate(mesh.vertices):
        co = v.co
        t_head = max(0.0, (co.z - 0.08) / 0.17)
        t_front = max(0.0, (co.y + 0.01) / 0.09)
        blend = max(0.0, min(1.0, 0.45 * t_head + 0.55 * t_front))
        
        if co.y < -0.01 and co.z < 0.08:
            blend *= 0.15
            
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
# SOLID VOLUMETRIC FOLDED WINGS & COMPACT COVERTS
# ==============================================================================

def add_wing_coverts(side):
    """Adds flush covert feather scales along the upper outer wing surface."""
    covert_mesh = create_flat_feather_mesh("Covert_Mesh", length=0.020, width=0.011, curve=0.001)
    
    for row in range(2):
        for col in range(4):
            t = 0.15 + col * 0.08 + row * 0.04
            lt = t / 0.35 if t <= 0.35 else (t - 0.35) / 0.65
            if t <= 0.35:
                cy = 0.040 - 0.045 * lt
                cz = 0.095 - 0.030 * lt
                cx = side * (0.052 + 0.015 * math.sin(lt * math.pi * 0.5))
                thick = 0.022 * math.sin((lt * 0.7 + 0.3) * math.pi * 0.5)
            else:
                cy = -0.005 - 0.155 * lt
                cz = 0.065 - 0.095 * lt
                cx = side * (0.067 - 0.052 * lt)
                thick = 0.022 * (1.0 - lt * 0.85)

            px = cx + side * (thick * 0.5 + 0.001)
            py = cy + (row * 0.006 - 0.003)
            pz = cz + 0.006 - row * 0.008
            
            f_obj = bpy.data.objects.new(f"WingCovert_{'L' if side==-1 else 'R'}_{row}_{col}", covert_mesh)
            f_obj.location = Vector((px, py, pz))
            
            tangent = Vector((side * (-0.01), -0.15, -0.08)).normalized()
            rot_q = tangent.to_track_quat('-Y', 'Z')
            f_obj.rotation_euler = rot_q.to_euler()
            f_obj.rotation_euler.y += math.radians(side * 6)
            
            if (row + col) % 2 == 0:
                f_obj.data.materials.append(mat_white)
            else:
                f_obj.data.materials.append(mat_dark)
                
            bpy.context.collection.objects.link(f_obj)

def build_folded_wing(side=-1):
    """Constructs a solid volumetric folded wing hugging the side of the body."""
    bm_wing = bmesh.new()
    n_steps = 16
    n_cross = 12
    sections = []
    
    for i in range(n_steps + 1):
        t = i / n_steps
        
        if t < 0.35:
            lt = t / 0.35
            cy = 0.040 - 0.045 * lt
            cz = 0.095 - 0.030 * lt
            cx_inner = side * (0.052 + 0.015 * math.sin(lt * math.pi * 0.5))
            thick = 0.022 * math.sin((lt * 0.7 + 0.3) * math.pi * 0.5)
            h_val = 0.038 + 0.012 * lt
        else:
            lt = (t - 0.35) / 0.65
            cy = -0.005 - 0.155 * lt
            cz = 0.065 - 0.095 * lt
            cx_inner = side * (0.067 - 0.052 * lt)
            thick = max(0.003, 0.022 * (1.0 - lt * 0.85))
            h_val = max(0.004, 0.050 * (1.0 - lt * 0.75))
            
        ring = []
        for j in range(n_cross):
            phi = 2 * math.pi * j / n_cross
            dx = side * (thick * 0.5 * (1.0 + math.cos(phi)))
            dz = h_val * 0.5 * math.sin(phi)
            
            x = cx_inner + dx
            y = cy
            z = cz + dz
            ring.append(bm_wing.verts.new((x, y, z)))
        sections.append(ring)
        
    for i in range(n_steps):
        for j in range(n_cross):
            v1 = sections[i][j]
            v2 = sections[i][(j + 1) % n_cross]
            v3 = sections[i + 1][(j + 1) % n_cross]
            v4 = sections[i + 1][j]
            bm_wing.faces.new((v1, v2, v3, v4))
            
    bm_wing.faces.new(reversed(sections[0]))
    bm_wing.faces.new(sections[-1])
    
    wing_mesh = bpy.data.meshes.new(f"WingVolumetricMesh_{'L' if side==-1 else 'R'}")
    bm_wing.to_mesh(wing_mesh)
    bm_wing.free()
    
    wing_shell = bpy.data.objects.new(f"WingVolumetric_{'L' if side==-1 else 'R'}", wing_mesh)
    wing_shell.data.materials.append(mat_dark)
    for f in wing_mesh.polygons:
        f.use_smooth = True
    sub = wing_shell.modifiers.new("Subsurf", 'SUBSURF')
    sub.levels = 2
    sub.render_levels = 2
    bpy.context.collection.objects.link(wing_shell)
    
    add_wing_coverts(side)
    return wing_shell

build_folded_wing(side=-1)
build_folded_wing(side=1)

# ==============================================================================
# TAPERED DOWNWARD-ANGLED TAIL FAN
# ==============================================================================

def build_tail():
    """Generates a layered, tapered tail fan angled downward following folded wings."""
    bm = bmesh.new()
    n_feathers = 10
    
    for i in range(n_feathers):
        t = i / (n_feathers - 1)  # 0 to 1 across tail width
        center_dist = abs(t - 0.5) * 2.0  # 0 at center, 1 at outer edges
        
        # Central feathers are longer (0.130), outer feathers shorter (0.102)
        length = 0.130 - 0.028 * (center_dist**1.5)
        
        # Fan angle spreading outward (-14 deg to +14 deg)
        angle = math.radians((t - 0.5) * 28)
        
        # Root positions tightly grouped at rump base to integrate seamlessly
        x0 = (t - 0.5) * 0.014
        y0 = -0.075
        z0 = -0.018 - 0.006 * (center_dist**2)
        
        # Direction vector angled downward (~27 degrees down)
        dir_vec = Vector((math.sin(angle) * 0.15, -math.cos(angle) * 0.88, -0.45)).normalized()
        right_vec = Vector((math.cos(angle), math.sin(angle), 0.0)).normalized()
        up_vec = dir_vec.cross(right_vec).normalized()
        
        steps = 6
        max_w = 0.018 - 0.003 * center_dist
        feather_verts = []
        
        for s in range(steps + 1):
            st = s / steps
            w = max_w * math.sin(st * math.pi * 0.85 + 0.15) if st > 0 else 0.003
            
            p_center = Vector((x0, y0, z0)) + dir_vec * (st * length)
            p_center += up_vec * (0.004 * math.sin(st * math.pi))
            
            v_l = bm.verts.new(p_center - right_vec * (w * 0.5))
            v_r = bm.verts.new(p_center + right_vec * (w * 0.5))
            feather_verts.append((v_l, v_r))
            
        for s in range(steps):
            l1, r1 = feather_verts[s]
            l2, r2 = feather_verts[s + 1]
            bm.faces.new((l1, r1, r2, l2))
            
    mesh = bpy.data.meshes.new("TailFanMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    tail_obj = bpy.data.objects.new("Tail_Fan", mesh)
    tail_obj.data.materials.append(mat_dark)
    for f in mesh.polygons:
        f.use_smooth = True
        
    sub = tail_obj.modifiers.new("Subsurf", 'SUBSURF')
    sub.levels = 1
    bpy.context.collection.objects.link(tail_obj)
    return tail_obj

build_tail()

# ==============================================================================
# SALMON-PINK BEAK WITH DOWNWARD CURVED MANDIBLE & EMBEDDED EYES
# ==============================================================================

def build_beak():
    """Generates a plump beak with a slightly downward curved upper mandible."""
    bm_beak = bmesh.new()
    beak_len = 0.068
    n_ring = 12
    n_side = 16
    grid = []

    for j in range(n_ring + 1):
        t = j / n_ring
        
        # Thicker base, smooth taper to tip
        taper = (1.0 - 0.88 * (t**0.85))
        rx = 0.018 * taper + 0.001
        rz = 0.022 * taper + 0.001
        
        y_pos = t * beak_len
        # Downward curve of beak axis
        z_drop = -0.018 * (t**1.7)
        
        ring = []
        for i in range(n_side):
            ang = 2 * math.pi * i / n_side
            sin_a = math.sin(ang)
            cos_a = math.cos(ang)
            
            bx = rx * cos_a
            bz = rz * sin_a + z_drop
            
            # Subtle downward hook on upper mandible tip
            if sin_a > 0 and t > 0.4:
                bz -= 0.006 * ((t - 0.4) / 0.6)**2 * sin_a
                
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
    beak_obj.location = Vector((0, 0.050, 0.180))
    beak_obj.rotation_euler = Euler((math.radians(-4), 0, 0))
    beak_obj.data.materials.append(mat_beak)
    for f in beak_mesh.polygons:
        f.use_smooth = True
    sub_beak = beak_obj.modifiers.new("Subsurf", 'SUBSURF')
    sub_beak.levels = 1
    bpy.context.collection.objects.link(beak_obj)
    return beak_obj

build_beak()

# Embedded dark glossy eyes
for side in [-1, 1]:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=16, radius=0.0085, location=(side * 0.040, 0.042, 0.195))
    eye_obj = bpy.context.active_object
    eye_obj.name = f"Eye_{'L' if side==-1 else 'R'}"
    eye_obj.data.materials.append(mat_eye)
    for f in eye_obj.data.polygons:
        f.use_smooth = True

# ==============================================================================
# LEGS & CLAWED FEET
# ==============================================================================

def build_legs():
    leg_objs = []
    
    for side in [-1, 1]:
        # Feathered Thigh
        thigh_mesh = create_cylinder_mesh("ThighMesh", radius1=0.024, radius2=0.013, depth=0.065, segments=12)
        thigh_obj = bpy.data.objects.new(f"Thigh_{'L' if side==-1 else 'R'}", thigh_mesh)
        thigh_obj.location = Vector((side * 0.035, -0.005, -0.07))
        thigh_obj.rotation_euler = Euler((math.radians(12), math.radians(side * 8), 0))
        thigh_obj.data.materials.append(mat_body)
        bpy.context.collection.objects.link(thigh_obj)
        leg_objs.append(thigh_obj)
        
        # Orange-Red Tarsus (Lower Leg)
        tarsus_pos = Vector((side * 0.038, 0.005, -0.135))
        tarsus_mesh = create_cylinder_mesh("TarsusMesh", radius1=0.0065, radius2=0.0055, depth=0.09, segments=12)
        tarsus_obj = bpy.data.objects.new(f"Tarsus_{'L' if side==-1 else 'R'}", tarsus_mesh)
        tarsus_obj.location = tarsus_pos
        tarsus_obj.rotation_euler = Euler((math.radians(-5), math.radians(-side * 3), 0))
        tarsus_obj.data.materials.append(mat_feet)
        bpy.context.collection.objects.link(tarsus_obj)
        leg_objs.append(tarsus_obj)
        
        # Ankle Joint
        ankle_pos = Vector((side * 0.038, 0.010, -0.178))
        bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=10, radius=0.0075, location=ankle_pos)
        ankle_obj = bpy.context.active_object
        ankle_obj.name = f"Ankle_{'L' if side==-1 else 'R'}"
        ankle_obj.data.materials.append(mat_feet)
        for f in ankle_obj.data.polygons:
            f.use_smooth = True
        leg_objs.append(ankle_obj)
        
        # Clawed Toes (3 Front, 1 Rear Hallux)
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
                r = max(0.0015, (0.0042 * (1.0 - t * 0.6)) + knuckle)
                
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
            claw_fwd = toe_len + 0.011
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

# Set active object to main body
bpy.ops.object.select_all(action='DESELECT')
body_obj.select_set(True)
bpy.context.view_layer.objects.active = body_obj
