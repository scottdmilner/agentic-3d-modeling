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
# Materials Setup
# ---------------------------------------------------------
# 1. Skin Material (Olive green with dark speckles & bumpy leathery texture)
mat_skin = bpy.data.materials.new(name="Chameleon_Skin")
mat_skin.use_nodes = True
nodes = mat_skin.node_tree.nodes
links = mat_skin.node_tree.links
nodes.clear()

out_node = nodes.new('ShaderNodeOutputMaterial')
bsdf_skin = nodes.new('ShaderNodeBsdfPrincipled')
bsdf_skin.inputs['Roughness'].default_value = 0.5

tex_coord = nodes.new('ShaderNodeTexCoord')
noise_speckle = nodes.new('ShaderNodeTexNoise')
noise_speckle.inputs['Scale'].default_value = 45.0
noise_speckle.inputs['Detail'].default_value = 5.0

ramp_speckle = nodes.new('ShaderNodeValToRGB')
ramp_speckle.color_ramp.elements[0].position = 0.42
ramp_speckle.color_ramp.elements[0].color = (0.04, 0.07, 0.02, 1.0) # Dark speckles
ramp_speckle.color_ramp.elements[1].position = 0.52
ramp_speckle.color_ramp.elements[1].color = (0.16, 0.32, 0.08, 1.0) # Deep olive green

bump_skin = nodes.new('ShaderNodeBump')
bump_skin.inputs['Strength'].default_value = 0.45
bump_skin.inputs['Distance'].default_value = 0.01

voronoi_bump = nodes.new('ShaderNodeTexVoronoi')
voronoi_bump.inputs['Scale'].default_value = 80.0

links.new(tex_coord.outputs['Object'], noise_speckle.inputs['Vector'])
links.new(noise_speckle.outputs['Factor'], ramp_speckle.inputs['Factor'])
links.new(ramp_speckle.outputs['Color'], bsdf_skin.inputs['Base Color'])

links.new(tex_coord.outputs['Object'], voronoi_bump.inputs['Vector'])
links.new(voronoi_bump.outputs['Distance'], bump_skin.inputs['Height'])
links.new(bump_skin.outputs['Normal'], bsdf_skin.inputs['Normal'])
links.new(bsdf_skin.outputs['BSDF'], out_node.inputs['Surface'])

# 2. Eye Material (Bright yellow-green iris with dark pupil)
mat_eye = bpy.data.materials.new(name="Chameleon_Eye")
mat_eye.use_nodes = True
nodes_e = mat_eye.node_tree.nodes
links_e = mat_eye.node_tree.links
nodes_e.clear()

out_e = nodes_e.new('ShaderNodeOutputMaterial')
bsdf_eye = nodes_e.new('ShaderNodeBsdfPrincipled')
bsdf_eye.inputs['Roughness'].default_value = 0.1

tex_coord_e = nodes_e.new('ShaderNodeTexCoord')
mapping_e = nodes_e.new('ShaderNodeMapping')
gradient_e = nodes_e.new('ShaderNodeTexGradient')
gradient_e.gradient_type = 'SPHERICAL'

ramp_eye = nodes_e.new('ShaderNodeValToRGB')
ramp_eye.color_ramp.elements[0].position = 0.12
ramp_eye.color_ramp.elements[0].color = (0.02, 0.03, 0.01, 1.0) # Dark pupil
ramp_eye.color_ramp.elements[1].position = 0.18
ramp_eye.color_ramp.elements[1].color = (0.75, 0.90, 0.10, 1.0) # Vibrant yellow-green iris

links_e.new(tex_coord_e.outputs['Object'], mapping_e.inputs['Vector'])
links_e.new(mapping_e.outputs['Vector'], gradient_e.inputs['Vector'])
links_e.new(gradient_e.outputs['Color'], ramp_eye.inputs['Factor'])
links_e.new(ramp_eye.outputs['Color'], bsdf_eye.inputs['Base Color'])
links_e.new(bsdf_eye.outputs['BSDF'], out_e.inputs['Surface'])


# ---------------------------------------------------------
# Build Mesh Geometry
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("ChameleonMesh")
obj = bpy.data.objects.new("Chameleon", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

N_RINGS = 90
N_SEG = 24

def body_profile(u):
    # u: 0.0 (snout) -> 1.0 (tail tip)
    if u < 0.10: # Snout & Head front
        t = u / 0.10
        y = 1.3 - 0.4 * t
        z = 0.05 + 0.12 * math.sin(t * math.pi * 0.5)
        w = 0.04 + 0.18 * math.sin(t * math.pi * 0.5)
        h = 0.06 + 0.16 * math.sin(t * math.pi * 0.5)
        ridge = 0.05 * t
    elif u < 0.22: # Head crest (Casque) & Neck
        t = (u - 0.10) / 0.12
        y = 0.9 - 0.4 * t
        z = 0.17 + 0.06 * math.sin(t * math.pi)
        w = 0.22 - 0.04 * t
        h = 0.22 + 0.05 * math.sin(t * math.pi)
        # Prominent casque/crest peak
        ridge = 0.05 + 0.12 * math.sin(t * math.pi)
    elif u < 0.50: # Flattened wide torso
        t = (u - 0.22) / 0.28
        y = 0.5 - 1.4 * t
        z = 0.16 + 0.03 * math.sin(t * math.pi)
        w = 0.26 + 0.12 * math.sin(t * math.pi) # Wide flattened body
        h = 0.20 + 0.04 * math.sin(t * math.pi)
        ridge = 0.06 + 0.03 * math.sin(t * math.pi) # Spinal ridge
    else: # Long tapered tail extending out behind
        t = (u - 0.50) / 0.50
        y = -0.9 - 2.4 * t
        fade = (1.0 - t) ** 1.3
        z = 0.14 * fade + 0.02
        w = 0.25 * fade + 0.015
        h = 0.20 * fade + 0.015
        ridge = 0.06 * (1.0 - t) ** 2.0

    # Gentle horizontal tail S-curve
    x_off = 0.0
    if u > 0.48:
        tt = (u - 0.48) / 0.52
        x_off = 0.25 * math.sin(tt * math.pi * 1.1)

    return mathutils.Vector((x_off, y, z)), w, h, ridge

# Generate Main Body & Tail Loft
rings = []
for i in range(N_RINGS):
    u = i / (N_RINGS - 1)
    center, w, h, ridge = body_profile(u)
    
    ring = []
    for j in range(N_SEG):
        angle = 2.0 * math.pi * j / N_SEG
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        
        # Calculate crest/ridge displacement at top of section
        d_angle = abs(angle - math.pi / 2.0)
        if d_angle > math.pi:
            d_angle = 2 * math.pi - d_angle
        ridge_factor = math.exp(-(d_angle ** 2) / 0.06)
        
        px = center.x + w * cos_a
        py = center.y
        pz = center.z + h * sin_a + ridge * ridge_factor
        
        v = bm.verts.new((px, py, pz))
        ring.append(v)
    rings.append(ring)

# Bridge body rings
for i in range(N_RINGS - 1):
    r1 = rings[i]
    r2 = rings[i+1]
    for j in range(N_SEG):
        jn = (j + 1) % N_SEG
        bm.faces.new((r1[j], r1[jn], r2[jn], r2[j]))

# Cap snout and tail tip
snout_v = bm.verts.new((0, 1.32, 0.05))
tail_end_center, _, _, _ = body_profile(1.0)
tail_v = bm.verts.new(tail_end_center)

for j in range(N_SEG):
    jn = (j + 1) % N_SEG
    bm.faces.new((snout_v, rings[0][jn], rings[0][j]))
    bm.faces.new((tail_v, rings[-1][j], rings[-1][jn]))


# ---------------------------------------------------------
# Conical Eye Turrets with Yellow-Green Eyes
# ---------------------------------------------------------
def create_eye_assembly(side):
    # side: -1 for left, +1 for right
    eye_pos = mathutils.Vector((side * 0.17, 1.05, 0.18))
    dir_out = mathutils.Vector((side * 0.9, 0.1, 0.15)).normalized()
    up = mathutils.Vector((0, 0, 1))
    right = dir_out.cross(up).normalized()
    up_dir = right.cross(dir_out).normalized()

    # 1. Conical Skin Turret
    n_t_rings = 6
    n_t_segs = 16
    prev_r = None
    for r in range(n_t_rings):
        t = r / (n_t_rings - 1)
        rad = 0.11 * math.sin(t * math.pi * 0.85 + 0.15)
        dist = t * 0.09
        ring_v = []
        for s in range(n_t_segs):
            ang = 2 * math.pi * s / n_t_segs
            p = eye_pos + dir_out * dist + (math.cos(ang) * right + math.sin(ang) * up_dir) * rad
            ring_v.append(bm.verts.new(p))
        if prev_r:
            for s in range(n_t_segs):
                sn = (s + 1) % n_t_segs
                bm.faces.new((prev_r[s], prev_r[sn], ring_v[sn], ring_v[s]))
        prev_r = ring_v

    # 2. Eye Dome (Assigned to Eye Material Slot 1)
    eye_center = eye_pos + dir_out * 0.075
    n_b_rings = 7
    n_b_segs = 16
    ball_grid = []
    for r in range(n_b_rings):
        phi = (math.pi * 0.5) * (r / (n_b_rings - 1))
        rad = 0.07 * math.cos(phi)
        dist = 0.07 * math.sin(phi)
        ring_v = []
        for s in range(n_b_segs):
            ang = 2 * math.pi * s / n_b_segs
            p = eye_center + dir_out * dist + (math.cos(ang) * right + math.sin(ang) * up_dir) * rad
            v = bm.verts.new(p)
            ring_v.append(v)
        ball_grid.append(ring_v)

    for r in range(n_b_rings - 1):
        for s in range(n_b_segs):
            sn = (s + 1) % n_b_segs
            f = bm.faces.new((ball_grid[r][s], ball_grid[r][sn], ball_grid[r+1][sn], ball_grid[r+1][s]))
            f.material_index = 1 # Eye material

create_eye_assembly(-1.0)
create_eye_assembly(1.0)


# ---------------------------------------------------------
# Sprawled Limbs with Grasping Toes
# ---------------------------------------------------------
def create_chameleon_leg(side, is_front):
    if is_front:
        hip = mathutils.Vector((side * 0.22, 0.65, 0.14))
        knee = mathutils.Vector((side * 0.44, 0.72, 0.18))  # Elbow raised up/out
        ankle = mathutils.Vector((side * 0.48, 0.58, 0.02))
    else:
        hip = mathutils.Vector((side * 0.22, -0.40, 0.14))
        knee = mathutils.Vector((side * 0.46, -0.32, 0.18)) # Knee raised up/out
        ankle = mathutils.Vector((side * 0.50, -0.48, 0.02))

    # Build limb segments
    pts = [hip, knee, ankle]
    rads = [0.055, 0.042, 0.030]
    n_seg = 10
    
    prev_ring = None
    for seg_idx in range(len(pts) - 1):
        p1, p2 = pts[seg_idx], pts[seg_idx + 1]
        r1, r2 = rads[seg_idx], rads[seg_idx + 1]
        subdivs = 4
        for s in range(subdivs + (1 if seg_idx == 1 else 0)):
            t = s / subdivs
            pos = p1.lerp(p2, t)
            cur_r = (1 - t) * r1 + t * r2
            
            tangent = (p2 - p1).normalized()
            up = mathutils.Vector((0, 0, 1))
            side_v = tangent.cross(up).normalized()
            if side_v.length < 0.001:
                side_v = mathutils.Vector((1, 0, 0))
            norm = side_v.cross(tangent).normalized()
            
            ring = []
            for j in range(n_seg):
                ang = 2 * math.pi * j / n_seg
                v_pos = pos + (math.cos(ang) * side_v + math.sin(ang) * norm) * cur_r
                ring.append(bm.verts.new(v_pos))
                
            if prev_ring:
                for j in range(n_seg):
                    jn = (j + 1) % n_seg
                    bm.faces.new((prev_ring[j], prev_ring[jn], ring[jn], ring[j]))
            prev_ring = ring

    # Multi-toed grasping foot (Zygodactylous toes)
    toe_dirs = [
        mathutils.Vector((side * 0.8, 0.6, -0.2)).normalized(),
        mathutils.Vector((side * 0.9, 0.0, -0.2)).normalized(),
        mathutils.Vector((side * 0.6, -0.8, -0.2)).normalized()
    ]
    for fwd in toe_dirs:
        t_base = ankle
        t_mid = ankle + fwd * 0.07 + mathutils.Vector((0, 0, 0.01))
        t_tip = ankle + fwd * 0.13
        t_tip.z = 0.002
        
        # Simple triangular toe mesh
        width_v = mathutils.Vector((-fwd.y, fwd.x, 0)).normalized() * 0.012
        v0 = bm.verts.new(t_base - width_v)
        v1 = bm.verts.new(t_base + width_v)
        v2 = bm.verts.new(t_mid + width_v * 0.7)
        v3 = bm.verts.new(t_mid - width_v * 0.7)
        v4 = bm.verts.new(t_tip)
        
        bm.faces.new((v0, v1, v2, v3))
        bm.faces.new((v3, v2, v4))

create_chameleon_leg(-1.0, True)
create_chameleon_leg(1.0, True)
create_chameleon_leg(-1.0, False)
create_chameleon_leg(1.0, False)


# Shade smooth all faces
for f in bm.faces:
    f.smooth = True

bm.to_mesh(mesh)
bm.free()
mesh.update()

# ---------------------------------------------------------
# Apply Modifiers
# ---------------------------------------------------------
# Subdivision Surface for organic smoothness
subd = obj.modifiers.new("Subsurf", 'SUBSURF')
subd.levels = 2
subd.render_levels = 2

# Skin bump displacement modifier
disp = obj.modifiers.new("SkinBumps", 'DISPLACE')
skin_tex = bpy.data.textures.new("SkinVoronoi", type='VORONOI')
skin_tex.noise_scale = 0.018
disp.texture = skin_tex
disp.strength = 0.006

# Assign Materials to Object Slots
obj.data.materials.append(mat_skin)
obj.data.materials.append(mat_eye)