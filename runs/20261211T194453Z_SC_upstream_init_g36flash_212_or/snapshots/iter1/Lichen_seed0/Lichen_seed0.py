import bpy
import bmesh
import math
import random
from mathutils import Vector

# Clear existing scene completely
bpy.ops.wm.read_factory_settings(use_empty=True)

# Create Muted Sage Green Material
mat = bpy.data.materials.new(name="MutedSageLichen")
mat.use_nodes = True
nodes = mat.node_tree.nodes
bsdf = nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs['Base Color'].default_value = (0.26, 0.36, 0.24, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.75
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.22
    if 'Subsurface Color' in bsdf.inputs:
        bsdf.inputs['Subsurface Color'].default_value = (0.32, 0.42, 0.28, 1.0)

# Create Main Mesh Object
mesh = bpy.data.meshes.new("LichenMesh")
obj = bpy.data.objects.new("Lichen Rosette", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

def create_fan_lobe(bm, origin, angle, length, max_width, arc_angle=0.7, 
                    u_res=8, v_res=10, ruffle_amp=0.08, ruffle_freq=3.5, 
                    curl=0.15, dome_height=0.08, seed=0):
    """
    Creates a fan-shaped, ruffled foliose lichen thallus lobe with rounded margins.
    """
    rng = random.Random(seed)
    phase = rng.uniform(0, 100)
    
    grid = []
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    
    for i in range(u_res + 1):
        row = []
        u = i / u_res  # 0 at center/base, 1 at outer tip
        
        # Radial distance and fan width expanding outward
        r_curr = u * length
        w_curr = (0.15 + 0.85 * math.pow(u, 0.6)) * max_width
        
        for j in range(v_res + 1):
            v = (j / v_res) - 0.5  # -0.5 to 0.5 across fan width
            
            # Fan spread angle
            theta = v * arc_angle * u
            
            # Coordinates in local fan space
            lx = r_curr * math.sin(theta) + v * w_curr * (1.0 - u * 0.4)
            ly = r_curr * math.cos(theta)
            
            # Low arch dome height along length
            lz = math.sin(u * math.pi * 0.85) * dome_height
            
            # Margins & ruffling intensity increases toward outer tips
            margin_dist = abs(v) * 2.0  # 0 at middle, 1 at edge
            ruffle = math.sin(v * math.pi * 2 * ruffle_freq + u * 5.0 + phase) * ruffle_amp * (u * u) * (0.3 + 0.7 * margin_dist)
            
            # Turned-up lobe edges
            edge_turn = math.pow(margin_dist, 2.0) * curl * u
            
            # Rounded scalloped outer edge
            scallop = math.sin(v * math.pi * 5.0 + phase) * 0.05 * (u * u)
            ly += scallop
            
            lz += ruffle + edge_turn
            
            # Smoothly taper height at base origin
            if u < 0.2:
                lz *= (u / 0.2)
                
            # Global rotation around rosette center
            gx = origin.x + (lx * cos_a - ly * sin_a)
            gy = origin.y + (lx * sin_a + ly * cos_a)
            gz = origin.z + lz
            
            vert = bm.verts.new((gx, gy, gz))
            row.append(vert)
        grid.append(row)
        
    # Build quad geometry
    for i in range(u_res):
        for j in range(v_res):
            v1 = grid[i][j]
            v2 = grid[i+1][j]
            v3 = grid[i+1][j+1]
            v4 = grid[i][j+1]
            f = bm.faces.new((v1, v2, v3, v4))
            f.smooth = True

# Reproducible organic rosette generation
random.seed(42)

# Central mound base mesh for solid organic core integration
bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.35)
for v in bm.verts:
    v.co.z = v.co.z * 0.25 + 0.04
    v.co.x += random.uniform(-0.02, 0.02)
    v.co.y += random.uniform(-0.02, 0.02)

# Layer 1: Outer Large Spreading Thalli
num_outer = 20
for i in range(num_outer):
    angle = (i / num_outer) * 2 * math.pi + random.uniform(-0.08, 0.08)
    dist = random.uniform(0.1, 0.24)
    origin = Vector((math.cos(angle) * dist, math.sin(angle) * dist, random.uniform(0.01, 0.03)))
    create_fan_lobe(
        bm, origin=origin, angle=angle,
        length=random.uniform(1.8, 2.4),
        max_width=random.uniform(1.0, 1.4),
        arc_angle=0.6, u_res=8, v_res=10,
        ruffle_amp=random.uniform(0.08, 0.14),
        ruffle_freq=random.uniform(2.5, 3.8),
        curl=random.uniform(0.1, 0.18),
        dome_height=random.uniform(0.08, 0.14),
        seed=i
    )

# Layer 2: Middle Overlapping Ring
num_mid = 24
for i in range(num_mid):
    angle = (i / num_mid) * 2 * math.pi + random.uniform(-0.1, 0.1)
    dist = random.uniform(0.05, 0.16)
    origin = Vector((math.cos(angle) * dist, math.sin(angle) * dist, random.uniform(0.04, 0.08)))
    create_fan_lobe(
        bm, origin=origin, angle=angle,
        length=random.uniform(1.2, 1.6),
        max_width=random.uniform(0.75, 1.1),
        arc_angle=0.7, u_res=7, v_res=8,
        ruffle_amp=random.uniform(0.06, 0.11),
        ruffle_freq=random.uniform(3.0, 4.2),
        curl=random.uniform(0.12, 0.2),
        dome_height=random.uniform(0.07, 0.12),
        seed=100 + i
    )

# Layer 3: Inner Cluster Ring
num_inner = 20
for i in range(num_inner):
    angle = (i / num_inner) * 2 * math.pi + random.uniform(-0.12, 0.12)
    dist = random.uniform(0.02, 0.1)
    origin = Vector((math.cos(angle) * dist, math.sin(angle) * dist, random.uniform(0.07, 0.12)))
    create_fan_lobe(
        bm, origin=origin, angle=angle,
        length=random.uniform(0.7, 1.1),
        max_width=random.uniform(0.55, 0.85),
        arc_angle=0.8, u_res=6, v_res=8,
        ruffle_amp=random.uniform(0.05, 0.09),
        ruffle_freq=random.uniform(3.5, 4.8),
        curl=random.uniform(0.14, 0.22),
        dome_height=random.uniform(0.05, 0.10),
        seed=200 + i
    )

# Layer 4: Central Rounded Crown Lobes
num_core = 16
for i in range(num_core):
    angle = (i / num_core) * 2 * math.pi + random.uniform(-0.15, 0.15)
    dist = random.uniform(0.0, 0.06)
    origin = Vector((math.cos(angle) * dist, math.sin(angle) * dist, random.uniform(0.10, 0.15)))
    create_fan_lobe(
        bm, origin=origin, angle=angle,
        length=random.uniform(0.4, 0.7),
        max_width=random.uniform(0.4, 0.6),
        arc_angle=0.85, u_res=5, v_res=6,
        ruffle_amp=0.04, ruffle_freq=3.0, curl=0.12,
        dome_height=0.04, seed=300 + i
    )

# Central Apothecia (cupped fruiting bodies)
for k in range(16):
    a_ang = random.uniform(0, 2 * math.pi)
    a_dist = random.uniform(0.04, 0.45)
    a_pos = Vector((math.cos(a_ang) * a_dist, math.sin(a_ang) * a_dist, 0.08 + (0.45 - a_dist) * 0.15))
    
    rad = random.uniform(0.05, 0.11)
    segs = 12
    
    rim_verts = []
    bot_verts = []
    for s in range(segs):
        sa = (s / segs) * 2 * math.pi
        sw = 1.0 + random.uniform(-0.06, 0.06)
        rx = a_pos.x + math.cos(sa) * rad * sw
        ry = a_pos.y + math.sin(sa) * rad * sw
        rz = a_pos.z + 0.035
        
        bx = a_pos.x + math.cos(sa) * rad * 0.55 * sw
        by = a_pos.y + math.sin(sa) * rad * 0.55 * sw
        bz = a_pos.z
        
        rim_verts.append(bm.verts.new((rx, ry, rz)))
        bot_verts.append(bm.verts.new((bx, by, bz)))
        
    center_in = bm.verts.new((a_pos.x, a_pos.y, a_pos.z + 0.012))
    center_bot = bm.verts.new((a_pos.x, a_pos.y, a_pos.z - 0.01))
    
    for s in range(segs):
        ns = (s + 1) % segs
        f1 = bm.faces.new((center_in, rim_verts[s], rim_verts[ns]))
        f1.smooth = True
        f2 = bm.faces.new((rim_verts[s], bot_verts[s], bot_verts[ns], rim_verts[ns]))
        f2.smooth = True
        f3 = bm.faces.new((bot_verts[s], center_bot, bot_verts[ns]))
        f3.smooth = True

# Convert bmesh to object mesh
bm.to_mesh(mesh)
bm.free()

# Material Assignment
if obj.data.materials:
    obj.data.materials[0] = mat
else:
    obj.data.materials.append(mat)

# Modifiers for thickness and smoothness
mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.02
mod_solid.offset = -0.1

mod_subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Final scene position
obj.location = (0, 0, 0)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
bpy.ops.object.shade_smooth()