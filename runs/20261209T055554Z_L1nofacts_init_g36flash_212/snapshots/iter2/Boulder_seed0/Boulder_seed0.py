import bpy
import bmesh
import math
import mathutils
from mathutils import Vector

# Clear existing objects and meshes
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for mesh in bpy.data.meshes:
    bpy.data.meshes.remove(mesh)

# ---------------------------------------------------------
# NOISE AND VORONOI FUNCTIONS
# ---------------------------------------------------------
def raw_noise(v):
    return mathutils.noise.noise(v)

def fbm(p, octaves=4, lacunarity=2.0, gain=0.5):
    val = 0.0
    amp = 1.0
    total_amp = 0.0
    p_curr = p.copy()
    for _ in range(octaves):
        val += raw_noise(p_curr) * amp
        total_amp += amp
        amp *= gain
        p_curr = p_curr * lacunarity
    return val / total_amp if total_amp > 0 else 0.0

def cell_voronoi(p, scale=1.0):
    ps = p * scale
    ix = math.floor(ps.x)
    iy = math.floor(ps.y)
    iz = math.floor(ps.z)
    
    min_dist1 = 10.0
    min_dist2 = 10.0
    
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                cx, cy, cz = ix + dx, iy + dy, iz + dz
                # Deterministic spatial hash
                h1 = math.sin(cx * 12.9898 + cy * 78.233 + cz * 37.719) * 43758.5453
                h2 = math.sin(cx * 39.346 + cy * 11.135 + cz * 83.156) * 43758.5453
                h3 = math.sin(cx * 73.156 + cy * 52.129 + cz * 19.156) * 43758.5453
                
                ox = h1 - math.floor(h1)
                oy = h2 - math.floor(h2)
                oz = h3 - math.floor(h3)
                
                cell_pt = Vector((cx + ox, cy + oy, cz + oz))
                d = (ps - cell_pt).length
                if d < min_dist1:
                    min_dist2 = min_dist1
                    min_dist1 = d
                elif d < min_dist2:
                    min_dist2 = d
                    
    return min_dist1, min_dist2, min_dist2 - min_dist1

# ---------------------------------------------------------
# GEOMETRY CREATION
# ---------------------------------------------------------
bm = bmesh.new()

# Start from a Cube base to avoid the equatorial icosphere seam
bmesh.ops.create_cube(bm, size=2.0)

# Initial subdivision for structural resolution
bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=5, use_grid_fill=True)

# Base structural shaping - blocky slab with rounded edges
for v in bm.verts:
    p = v.co.copy()
    
    # Scale to wide low-profile boulder proportions
    p.x *= 2.3
    p.y *= 1.6
    p.z *= 0.95
    
    # Partial spherization: blend box with ellipsoid for natural blocky rock walls
    dir_vec = p.normalized()
    radius_target = Vector((dir_vec.x * 2.3, dir_vec.y * 1.6, dir_vec.z * 0.95)).length
    spherical_p = dir_vec * radius_target
    p = p * 0.60 + spherical_p * 0.40
    
    # Macro asymmetrical rock warping
    warp_x = fbm(p * 0.4 + Vector((1.5, 2.3, 0.7)), octaves=3) - 0.5
    warp_y = fbm(p * 0.4 + Vector((3.1, 0.4, 4.2)), octaves=3) - 0.5
    warp_z = fbm(p * 0.4 + Vector((0.8, 5.1, 2.9)), octaves=3) - 0.5
    
    p.x += warp_x * 0.7
    p.y += warp_y * 0.6
    p.z += warp_z * 0.4
    
    # Irregular flat-topped plateau with natural tilt
    if p.z > 0.15:
        dz = p.z - 0.15
        p.z = 0.15 + dz * 0.25 + (p.x * 0.06 - p.y * 0.08)
        
    # Grounded base flaring
    if p.z < -0.3:
        flare = 1.0 + (-p.z - 0.3) * 0.3
        p.x *= flare
        p.y *= flare
        
    v.co = p

bm.normal_update()
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Secondary subdivision for detail displacement
bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=1, use_grid_fill=True)
bm.normal_update()
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# ---------------------------------------------------------
# DETAIL DISPLACEMENT PASS
# ---------------------------------------------------------
for v in bm.verts:
    p = v.co.copy()
    n = v.normal.copy()
    
    # 1. Cellular Voronoi macro facets (fractured rock faces)
    d1_l, d2_l, edge_l = cell_voronoi(p, scale=0.75)
    macro_facets = (edge_l - 0.35) * 0.30
    
    # 2. Medium Voronoi sub-facets
    d1_m, d2_m, edge_m = cell_voronoi(p, scale=1.8)
    medium_facets = (edge_m - 0.30) * 0.12
    
    # 3. Horizontal Sedimentary Strata & Terraced Ledges
    z_distorted = p.z * 3.8 + fbm(p * 1.1, octaves=3) * 0.7
    layer_idx = math.floor(z_distorted)
    layer_frac = z_distorted - layer_idx
    strata_step = math.pow(layer_frac, 0.35) if layer_frac < 0.5 else 1.0 - math.pow(1.0 - layer_frac, 0.35)
    strata_disp = (strata_step - 0.5) * 0.18
    
    # Side-wall shelf overhangs
    wall_mask = max(0.0, 1.0 - abs(n.z) * 1.3)
    shelf_disp = math.sin(z_distorted * math.pi * 2.0) * 0.10 * wall_mask
    
    # 4. Multi-scale Weathering & Erosion Pitting
    pit1 = raw_noise(p * 5.5)
    pit2 = raw_noise(p * 12.0)
    
    pitting = 0.0
    if pit1 > 0.54:
        pitting -= math.pow((pit1 - 0.54) * 2.17, 2.0) * 0.25
    if pit2 > 0.60:
        pitting -= math.pow((pit2 - 0.60) * 2.50, 1.8) * 0.10
        
    # 5. Fine Granular Sandstone Texture
    grain = (fbm(p * 22.0, octaves=2) - 0.5) * 0.035
    
    # Combined normal displacement
    total_disp = macro_facets + medium_facets + strata_disp + shelf_disp + pitting + grain
    v.co = p + n * total_disp

bm.normal_update()
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

for f in bm.faces:
    f.smooth = True

# Convert bmesh to mesh object
mesh = bpy.data.meshes.new("SandstoneBoulderMesh")
bm.to_mesh(mesh)
bm.free()

boulder_obj = bpy.data.objects.new("SandstoneBoulder", mesh)
bpy.context.collection.objects.link(boulder_obj)

# Make active
boulder_obj.select_set(True)
bpy.context.view_layer.objects.active = boulder_obj

# Add Decimate modifier to create crisp angular rock facets across uniform regions
decimate = boulder_obj.modifiers.new(name="PlanarFacets", type='DECIMATE')
decimate.decimate_type = 'COLLAPSE'
decimate.ratio = 0.65

# Add Bevel modifier to round sharp decimated edges into weathered facets
bevel = boulder_obj.modifiers.new(name="RockBevel", type='BEVEL')
bevel.width = 0.02
bevel.segments = 1
bevel.limit_method = 'ANGLE'
bevel.angle_limit = math.radians(30.0)

# Position bottom of boulder near Z=0 origin
bpy.context.view_layer.update()
bbox = [boulder_obj.matrix_world @ Vector(corner) for corner in boulder_obj.bound_box]
min_z = min(c.z for c in bbox)
boulder_obj.location.z -= min_z

mesh.update()