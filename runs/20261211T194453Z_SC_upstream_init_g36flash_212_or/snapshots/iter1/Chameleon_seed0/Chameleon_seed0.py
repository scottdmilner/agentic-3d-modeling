import bpy
import bmesh
import mathutils
import math

# Clear existing scene objects and materials
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)
for tex in list(bpy.data.textures):
    bpy.data.textures.remove(tex, do_unlink=True)

# ---------------------------------------------------------
# Create Main Mesh
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("ChameleonMesh")
obj = bpy.data.objects.new("Chameleon", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

N_RINGS = 80
N_SEG = 24

def get_body_profile(u):
    # u: 0.0 (snout tip) -> 1.0 (tail tip)
    if u < 0.12:  # Head & Snout
        t = u / 0.12
        y = 1.4 - 0.5 * t
        z = 0.08 + 0.12 * math.sin(t * math.pi * 0.5)
        w = 0.05 + 0.18 * math.sin(t * math.pi * 0.5)
        h = 0.06 + 0.20 * math.sin(t * math.pi * 0.5)
        r = 0.04 * t
    elif u < 0.45:  # Wide Compressed Torso
        t = (u - 0.12) / 0.33
        y = 0.9 - 1.4 * t
        z = 0.20 + 0.05 * math.sin(t * math.pi)
        w = 0.23 + 0.15 * math.sin(t * math.pi)
        h = 0.26 + 0.06 * math.sin(t * math.pi)
        r = 0.04 + 0.03 * math.sin(t * math.pi)
    else:  # Long Tapered Tail
        t = (u - 0.45) / 0.55
        y = -0.5 - 2.2 * t
        z = 0.20 * ((1.0 - t) ** 1.2) + 0.02
        w = 0.23 * ((1.0 - t) ** 1.5) + 0.015
        h = 0.26 * ((1.0 - t) ** 1.5) + 0.015
        r = 0.04 * ((1.0 - t) ** 2)
    
    x_off = 0.0
    if u > 0.45:
        tt = (u - 0.45) / 0.55
        x_off = 0.35 * math.sin(tt * math.pi * 1.2)
        
    return mathutils.Vector((x_off, y, z)), w, h, r

rings = []
for i in range(N_RINGS):
    u = i / (N_RINGS - 1)
    center, w, h, r = get_body_profile(u)
    
    ring = []
    for j in range(N_SEG):
        angle = 2.0 * math.pi * j / N_SEG
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        
        # Spinal ridge along dorsal top
        d_angle = abs(angle - math.pi / 2.0)
        if d_angle > math.pi:
            d_angle = 2 * math.pi - d_angle
        ridge_factor = math.exp(-(d_angle ** 2) / 0.08)
        
        px = center.x + w * cos_a
        py = center.y
        pz = center.z + h * sin_a + r * ridge_factor
        
        v = bm.verts.new((px, py, pz))
        ring.append(v)
    rings.append(ring)

# Connect body rings
for i in range(N_RINGS - 1):
    r1 = rings[i]
    r2 = rings[i+1]
    for j in range(N_SEG):
        jn = (j + 1) % N_SEG
        bm.faces.new((r1[j], r1[jn], r2[jn], r2[j]))

# Caps
snout_v = bm.verts.new((0, 1.42, 0.08))
tail_v = bm.verts.new((0.35 * math.sin(1.2 * math.pi), -2.72, 0.02))

for j in range(N_SEG):
    jn = (j + 1) % N_SEG
    bm.faces.new((snout_v, rings[0][jn], rings[0][j]))
    bm.faces.new((tail_v, rings[-1][j], rings[-1][jn]))

# ---------------------------------------------------------
# Conical Eye Turrets & Bulging Yellow-Green Eyes
# ---------------------------------------------------------
eye_faces = []

def create_eye(side_sign):
    eye_center = mathutils.Vector((side_sign * 0.18, 1.12, 0.18))
    dir_out = mathutils.Vector((side_sign * 0.85, 0.2, 0.2)).normalized()
    up = mathutils.Vector((0, 0, 1))
    right = dir_out.cross(up).normalized()
    up_dir = right.cross(dir_out).normalized()
    
    # Eye turret
    turret_rings = 5
    turret_segs = 12
    prev_ring = None
    for r in range(turret_rings):
        t = r / (turret_rings - 1)
        rad = 0.11 * math.sin(t * math.pi * 0.8 + 0.2)
        dist = t * 0.08
        
        ring_verts = []
        for s in range(turret_segs):
            ang = 2 * math.pi * s / turret_segs
            p = eye_center + dir_out * dist + (math.cos(ang) * right + math.sin(ang) * up_dir) * rad
            ring_verts.append(bm.verts.new(p))
            
        if prev_ring:
            for s in range(turret_segs):
                sn = (s + 1) % turret_segs
                bm.faces.new((prev_ring[s], prev_ring[sn], ring_verts[sn], ring_verts[s]))
        prev_ring = ring_verts

    # Eye dome (Material slot index 1)
    eye_ball_center = eye_center + dir_out * 0.07
    ball_rings = 6
    ball_segs = 12
    ball_grid = []
    
    for r in range(ball_rings):
        phi = (math.pi * 0.5) * (r / (ball_rings - 1))
        rad = 0.07 * math.cos(phi)
        dist = 0.07 * math.sin(phi)
        
        ring = []
        for s in range(ball_segs):
            ang = 2 * math.pi * s / ball_segs
            p = eye_ball_center + dir_out * dist + (math.cos(ang) * right + math.sin(ang) * up_dir) * rad
            v = bm.verts.new(p)
            ring.append(v)
        ball_grid.append(ring)
        
    for r in range(ball_rings - 1):
        for s in range(ball_segs):
            sn = (s + 1) % ball_segs
            f = bm.faces.new((ball_grid[r][s], ball_grid[r][sn], ball_grid[r+1][sn], ball_grid[r+1][s]))
            f.material_index = 1
            eye_faces.append(f)

create_eye(-1.0)
create_eye(1.0)

# ---------------------------------------------------------
# Sprawled Limbs with Grasping Feet
# ---------------------------------------------------------
def create_limb(side_sign, is_front):
    if is_front:
        hip = mathutils.Vector((side_sign * 0.20, 0.75, 0.18))
        knee = mathutils.Vector((side_sign * 0.48, 0.82, 0.08))
        ankle = mathutils.Vector((side_sign * 0.52, 0.68, 0.02))
    else:
        hip = mathutils.Vector((side_sign * 0.20, -0.35, 0.18))
        knee = mathutils.Vector((side_sign * 0.50, -0.28, 0.08))
        ankle = mathutils.Vector((side_sign * 0.54, -0.42, 0.02))

    leg_pts = [hip, knee, ankle]
    N_LEG_SEG = 8
    rads = [0.06, 0.045, 0.035]
    
    prev_ring = None
    for idx, (p1, p2) in enumerate(zip(leg_pts[:-1], leg_pts[1:])):
        subdivs = 4
        for s in range(subdivs + (1 if idx == 1 else 0)):
            t = s / subdivs
            pos = p1.lerp(p2, t)
            cur_rad = (1 - t) * rads[idx] + t * rads[idx+1]
            
            tangent = (p2 - p1).normalized()
            up = mathutils.Vector((0, 0, 1))
            side = tangent.cross(up).normalized()
            if side.length < 0.001:
                side = mathutils.Vector((1, 0, 0))
            norm = side.cross(tangent).normalized()
            
            ring = []
            for j in range(N_LEG_SEG):
                ang = 2 * math.pi * j / N_LEG_SEG
                v_pos = pos + (math.cos(ang) * side + math.sin(ang) * norm) * cur_rad
                ring.append(bm.verts.new(v_pos))
                
            if prev_ring:
                for j in range(N_LEG_SEG):
                    jn = (j + 1) % N_LEG_SEG
                    bm.faces.new((prev_ring[j], prev_ring[jn], ring[jn], ring[j]))
            prev_ring = ring

    # Multi-toed feet
    toe_angles = [-0.5, 0.0, 0.5] if is_front else [-0.6, -0.1, 0.4]
    for ta in toe_angles:
        fwd = mathutils.Vector((side_sign * math.cos(ta), math.sin(ta), -0.1)).normalized()
        t_base = ankle
        t_tip = ankle + fwd * 0.12
        t_tip.z = 0.005
        
        side_v = mathutils.Vector((-fwd.y, fwd.x, 0)).normalized() * 0.015
        v1 = bm.verts.new(t_base + side_v)
        v2 = bm.verts.new(t_base - side_v)
        v3 = bm.verts.new(t_tip)
        bm.faces.new((v1, v2, v3))

create_limb(-1.0, True)
create_limb(1.0, True)
create_limb(-1.0, False)
create_limb(1.0, False)

# Set smooth shading
for f in bm.faces:
    f.smooth = True

bm.to_mesh(mesh)
bm.free()
mesh.update()

# ---------------------------------------------------------
# Modifiers (Subdivision + Bumpy Skin Displace)
# ---------------------------------------------------------
subd = obj.modifiers.new("Subsurf", 'SUBSURF')
subd.levels = 2
subd.render_levels = 2

disp = obj.modifiers.new("SkinBumps", 'DISPLACE')
skin_tex = bpy.data.textures.new("SkinVoronoi", type='VORONOI')
skin_tex.noise_scale = 0.02
disp.texture = skin_tex
disp.strength = 0.008

# ---------------------------------------------------------
# Procedural Materials (Isotropic Object-Space Speckled Skin)
# ---------------------------------------------------------
mat_skin = bpy.data.materials.new(name="Chameleon_Skin")
mat_skin.use_nodes = True
nodes_s = mat_skin.node_tree.nodes
links_s = mat_skin.node_tree.links
nodes_s.clear()

out_s = nodes_s.new('ShaderNodeOutputMaterial')
bsdf_s = nodes_s.new('ShaderNodeBsdfPrincipled')
bsdf_s.inputs['Roughness'].default_value = 0.55

tex_coord = nodes_s.new('ShaderNodeTexCoord')
noise_node = nodes_s.new('ShaderNodeTexNoise')
noise_node.inputs['Scale'].default_value = 35.0
noise_node.inputs['Detail'].default_value = 4.0

ramp_node = nodes_s.new('ShaderNodeValToRGB')
ramp_node.color_ramp.elements[0].position = 0.46
ramp_node.color_ramp.elements[0].color = (0.05, 0.08, 0.03, 1.0) # Dark speckles
ramp_node.color_ramp.elements[1].position = 0.56
ramp_node.color_ramp.elements[1].color = (0.18, 0.32, 0.07, 1.0) # Deep olive green

bump_node = nodes_s.new('ShaderNodeBump')
bump_node.inputs['Strength'].default_value = 0.35
bump_node.inputs['Distance'].default_value = 0.01

# Object coords prevent noise stretching across elongated body
links_s.new(tex_coord.outputs['Object'], noise_node.inputs['Vector'])
links_s.new(noise_node.outputs['Factor'], ramp_node.inputs['Factor'])
links_s.new(ramp_node.outputs['Color'], bsdf_s.inputs['Base Color'])
links_s.new(noise_node.outputs['Factor'], bump_node.inputs['Height'])
links_s.new(bump_node.outputs['Normal'], bsdf_s.inputs['Normal'])
links_s.new(bsdf_s.outputs['BSDF'], out_s.inputs['Surface'])

# Eye Material
mat_eye = bpy.data.materials.new(name="Chameleon_Eye")
mat_eye.use_nodes = True
nodes_e = mat_eye.node_tree.nodes
links_e = mat_eye.node_tree.links
nodes_e.clear()

out_e = nodes_e.new('ShaderNodeOutputMaterial')
bsdf_e = nodes_e.new('ShaderNodeBsdfPrincipled')
bsdf_e.inputs['Base Color'].default_value = (0.65, 0.85, 0.12, 1.0) # Yellow-Green
bsdf_e.inputs['Roughness'].default_value = 0.1
links_e.new(bsdf_e.outputs['BSDF'], out_e.inputs['Surface'])

obj.data.materials.append(mat_skin)
obj.data.materials.append(mat_eye)