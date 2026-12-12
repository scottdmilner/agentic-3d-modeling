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
    # Muted sage green color in sRGB/Linear space
    bsdf.inputs['Base Color'].default_value = (0.24, 0.34, 0.22, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.8
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.25
    if 'Subsurface Color' in bsdf.inputs:
        bsdf.inputs['Subsurface Color'].default_value = (0.3, 0.4, 0.25, 1.0)

# Create Main Mesh Object
mesh = bpy.data.meshes.new("LichenMesh")
obj = bpy.data.objects.new("Lichen Rosette", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

def add_lobe(bm, origin, direction_angle, length, width_tip, 
             length_res=10, width_res=10, ruffle_freq=3.0, 
             ruffle_amp=0.15, edge_curl=0.25, tilt=0.1, z_curve=0.15, seed=0):
    """
    Generates an organic, ruffled, leaf-like lichen lobe in the bmesh.
    """
    rng = random.Random(seed)
    phase_offset = rng.uniform(0, 100)
    
    verts_grid = []
    cos_a = math.cos(direction_angle)
    sin_a = math.sin(direction_angle)
    
    for i in range(length_res + 1):
        row = []
        u = i / length_res  # 0 at base (center), 1 at tip (outer edge)
        
        # Leaf expands towards tip
        w_curr = (0.12 + 0.88 * math.pow(u, 0.65)) * width_tip
        wobble_x = math.sin(u * math.pi * 2.5 + phase_offset) * 0.04 * u
        
        for j in range(width_res + 1):
            v = (j / width_res) - 0.5  # -0.5 to 0.5 across lobe width
            
            # Local coordinates
            lx = v * w_curr + wobble_x
            ly = u * length
            lz = 0.0
            
            # Longitudinal arch curve
            lz += math.sin(u * math.pi) * z_curve
            
            # Marginal ruffling (wavy leaf edges, increasing towards tip)
            edge_factor = math.pow(abs(v) * 2.0, 1.4)
            ruffle = math.sin(v * math.pi * 2 * ruffle_freq + u * 7.0 + phase_offset) * ruffle_amp * u * edge_factor
            
            # Turned-up/scalloped edges
            curl = edge_factor * edge_factor * edge_curl * u
            
            # Incised leaf tip notches
            scallop = math.cos(v * math.pi * 4.0) * 0.06 * (u * u)
            ly += scallop
            
            lz += ruffle + curl
            
            # Taper base to anchor point
            if u < 0.25:
                lz *= (u / 0.25)
            
            # Tilt lobe upward
            lz_tilted = lz * math.cos(tilt) - ly * math.sin(tilt)
            ly_tilted = lz * math.sin(tilt) + ly * math.cos(tilt)
            
            # Global rotation around rosette center
            wx = origin.x + (lx * cos_a - ly_tilted * sin_a)
            wy = origin.y + (lx * sin_a + ly_tilted * cos_a)
            wz = origin.z + lz_tilted
            
            v_elem = bm.verts.new((wx, wy, wz))
            row.append(v_elem)
            
        verts_grid.append(row)
        
    # Generate quad faces for the lobe grid
    for i in range(length_res):
        for j in range(width_res):
            v1 = verts_grid[i][j]
            v2 = verts_grid[i+1][j]
            v3 = verts_grid[i+1][j+1]
            v4 = verts_grid[i][j+1]
            face = bm.faces.new((v1, v2, v3, v4))
            face.smooth = True

def add_apothecium(bm, center, radius=0.12, height=0.06, segments=12):
    """
    Generates a cup-like lichen fruiting body (apothecium).
    """
    top_verts = []
    bot_verts = []
    
    for i in range(segments):
        ang = (i / segments) * 2 * math.pi
        dx = math.cos(ang) * radius
        dy = math.sin(ang) * radius
        rim_wobble = 1.0 + math.sin(i * 3.0) * 0.08
        
        v_top = bm.verts.new((center.x + dx * rim_wobble, center.y + dy * rim_wobble, center.z + height))
        v_bot = bm.verts.new((center.x + dx * 0.5 * rim_wobble, center.y + dy * 0.5 * rim_wobble, center.z))
        top_verts.append(v_top)
        bot_verts.append(v_bot)
        
    v_center_in = bm.verts.new((center.x, center.y, center.z + height * 0.35))
    v_center_bot = bm.verts.new((center.x, center.y, center.z - 0.01))
    
    for i in range(segments):
        ni = (i + 1) % segments
        f1 = bm.faces.new((v_center_in, top_verts[i], top_verts[ni]))
        f1.smooth = True
        f2 = bm.faces.new((top_verts[i], bot_verts[i], bot_verts[ni], top_verts[ni]))
        f2.smooth = True
        f3 = bm.faces.new((bot_verts[i], v_center_bot, bot_verts[ni]))
        f3.smooth = True

# Reproducible organic generation
random.seed(101)

# Layer 1: Outer Spreading Lobes (Large, low profile)
num_outer = 24
for i in range(num_outer):
    angle = (i / num_outer) * 2 * math.pi + random.uniform(-0.08, 0.08)
    dist = random.uniform(0.1, 0.28)
    origin = Vector((math.cos(angle) * dist, math.sin(angle) * dist, 0.0))
    add_lobe(
        bm, origin=origin, direction_angle=angle,
        length=random.uniform(2.0, 2.6),
        width_tip=random.uniform(0.9, 1.3),
        length_res=12, width_res=10,
        ruffle_freq=random.uniform(2.5, 3.8),
        ruffle_amp=random.uniform(0.15, 0.24),
        edge_curl=random.uniform(0.18, 0.32),
        tilt=random.uniform(0.02, 0.08),
        z_curve=random.uniform(0.12, 0.22),
        seed=i
    )

# Layer 2: Mid-tier Overlapping Lobes
num_mid = 30
for i in range(num_mid):
    angle = (i / num_mid) * 2 * math.pi + random.uniform(-0.12, 0.12)
    dist = random.uniform(0.05, 0.22)
    origin = Vector((math.cos(angle) * dist, math.sin(angle) * dist, random.uniform(0.08, 0.16)))
    add_lobe(
        bm, origin=origin, direction_angle=angle,
        length=random.uniform(1.2, 1.8),
        width_tip=random.uniform(0.65, 1.0),
        length_res=10, width_res=8,
        ruffle_freq=random.uniform(3.0, 4.5),
        ruffle_amp=random.uniform(0.12, 0.2),
        edge_curl=random.uniform(0.22, 0.38),
        tilt=random.uniform(0.12, 0.22),
        z_curve=random.uniform(0.15, 0.25),
        seed=100 + i
    )

# Layer 3: Inner Dense Cluster Lobes
num_inner = 36
for i in range(num_inner):
    angle = (i / num_inner) * 2 * math.pi + random.uniform(-0.18, 0.18)
    dist = random.uniform(0.02, 0.14)
    origin = Vector((math.cos(angle) * dist, math.sin(angle) * dist, random.uniform(0.16, 0.28)))
    add_lobe(
        bm, origin=origin, direction_angle=angle,
        length=random.uniform(0.7, 1.2),
        width_tip=random.uniform(0.45, 0.75),
        length_res=8, width_res=8,
        ruffle_freq=random.uniform(3.5, 5.0),
        ruffle_amp=random.uniform(0.09, 0.16),
        edge_curl=random.uniform(0.28, 0.45),
        tilt=random.uniform(0.2, 0.38),
        z_curve=random.uniform(0.1, 0.2),
        seed=200 + i
    )

# Layer 4: Central Micro-Lobe Crown
num_core = 24
for i in range(num_core):
    angle = random.uniform(0, 2 * math.pi)
    dist = random.uniform(0.0, 0.12)
    origin = Vector((math.cos(angle) * dist, math.sin(angle) * dist, random.uniform(0.26, 0.38)))
    add_lobe(
        bm, origin=origin, direction_angle=angle,
        length=random.uniform(0.35, 0.65),
        width_tip=random.uniform(0.3, 0.5),
        length_res=6, width_res=6,
        ruffle_freq=4.0, ruffle_amp=0.08, edge_curl=0.35,
        tilt=random.uniform(0.3, 0.55), z_curve=0.08,
        seed=300 + i
    )

# Add Central Apothecia (cup structures)
for k in range(18):
    ang = random.uniform(0, 2 * math.pi)
    r = random.uniform(0.08, 0.65)
    z_base = 0.12 + (1.0 - r / 0.65) * 0.24
    c_pos = Vector((math.cos(ang) * r, math.sin(ang) * r, z_base))
    add_apothecium(bm, center=c_pos, radius=random.uniform(0.05, 0.13), height=random.uniform(0.035, 0.07))

# Build Mesh
bm.to_mesh(mesh)
bm.free()

# Assign Material
if obj.data.materials:
    obj.data.materials[0] = mat
else:
    obj.data.materials.append(mat)

# Apply Modifiers for Organic Thickness and Smooth Subdivisions
mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.022
mod_solid.offset = -0.1

mod_subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Final Object Positioning
obj.location = (0, 0, 0)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
bpy.ops.object.shade_smooth()
