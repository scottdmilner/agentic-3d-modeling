import bpy
import bmesh
import math
from mathutils import Vector

# ------------------------------------------------------------------------------
# 1. Clear Scene
# ------------------------------------------------------------------------------
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# ------------------------------------------------------------------------------
# 2. Setup Materials
# ------------------------------------------------------------------------------
def create_leaf_materials():
    # Upper Leaf Surface (Bright Green)
    mat_upper = bpy.data.materials.new(name="BananaLeaf_Upper")
    mat_upper.use_nodes = True
    bsdf_u = mat_upper.node_tree.nodes.get("Principled BSDF")
    if bsdf_u:
        bsdf_u.inputs['Base Color'].default_value = (0.10, 0.46, 0.05, 1.0)
        bsdf_u.inputs['Roughness'].default_value = 0.28
        if 'Subsurface Weight' in bsdf_u.inputs:
            bsdf_u.inputs['Subsurface Weight'].default_value = 0.15

    # Under Leaf Surface (Darker Green)
    mat_under = bpy.data.materials.new(name="BananaLeaf_Under")
    mat_under.use_nodes = True
    bsdf_d = mat_under.node_tree.nodes.get("Principled BSDF")
    if bsdf_d:
        bsdf_d.inputs['Base Color'].default_value = (0.04, 0.22, 0.03, 1.0)
        bsdf_d.inputs['Roughness'].default_value = 0.50

    # Midrib / Petiole Stem Material (Pale Yellowish-Green)
    mat_midrib = bpy.data.materials.new(name="BananaLeaf_Midrib")
    mat_midrib.use_nodes = True
    bsdf_m = mat_midrib.node_tree.nodes.get("Principled BSDF")
    if bsdf_m:
        bsdf_m.inputs['Base Color'].default_value = (0.28, 0.50, 0.12, 1.0)
        bsdf_m.inputs['Roughness'].default_value = 0.38

    return mat_upper, mat_under, mat_midrib

mat_upper, mat_under, mat_midrib = create_leaf_materials()

# ------------------------------------------------------------------------------
# 3. Leaf Geometric Parameters
# ------------------------------------------------------------------------------
LENGTH = 2.4             # Total length (meters)
PETIOLE_LEN = 0.35       # Bare stem length at base
BLADE_LEN = LENGTH - PETIOLE_LEN
MAX_HALF_WIDTH = 0.42    # Half-width at widest part of leaf blade (84cm total width)

NY = 100                 # Grid resolution along length
NX = 20                  # Half-width resolution (40 quads across blade width)

def get_spine_point(t):
    """Calculates central spine position along an organic curve."""
    y = t * LENGTH
    # Smooth upward arch in mid-section with natural tip drooping downward
    z = 0.22 * math.sin(t * math.pi * 0.85) - 0.28 * (t ** 1.8)
    return Vector((0.0, y, z))

def get_blade_half_width(t):
    """Calculates broad elliptical silhouette typical of banana leaves."""
    y = t * LENGTH
    if y < PETIOLE_LEN:
        return 0.0
    
    t_b = (y - PETIOLE_LEN) / BLADE_LEN
    # Flares quickly from petiole into a broad ellipse before smoothly tapering to tip
    w = MAX_HALF_WIDTH * (math.sin(t_b * math.pi) ** 0.55) * (1.0 - 0.15 * t_b)
    
    # Subtle natural margin slits along lateral veins
    tears = [
        (0.30, 0.035, 0.08),
        (0.55, 0.040, 0.10),
        (0.78, 0.030, 0.08),
    ]
    for tc, tw, depth in tears:
        dt = abs(t_b - tc)
        if dt < tw:
            f = (dt / tw) ** 0.5
            w *= (1.0 - (1.0 - f) * depth)
            
    return max(w, 0.0)

# ------------------------------------------------------------------------------
# 4. Construct Leaf Blade Mesh (Thin 2D Sheet with V-Keel Profile)
# ------------------------------------------------------------------------------
bm_blade = bmesh.new()
grid_verts = []

for i in range(NY + 1):
    t = i / NY
    y = t * LENGTH
    spine = get_spine_point(t)
    w = get_blade_half_width(t)
    
    row = []
    for j in range(-NX, NX + 1):
        u = j / NX
        abs_u = abs(u)
        
        x = u * w
        
        if w > 0.001:
            # Shallow V-shape keel (blade angles upward from central midrib)
            z_v = abs_u * w * math.tan(math.radians(11.0))
            
            # Soft downward curvature toward outer margins
            z_droop = -0.05 * (abs_u ** 2.2) * (w / MAX_HALF_WIDTH)
            
            # Fine parallel lateral veins running at ~75 degree angle to midrib
            vein_y = y - abs(x) / math.tan(math.radians(75.0))
            vein_h = 0.0009 * math.sin(vein_y * 140.0) * (1.0 - 0.4 * abs_u)
            
            # Subtle edge ripple
            edge_ripple = 0.0025 * math.sin(y * 28.0 + u * 7.0) * (abs_u ** 2.5)
            
            z = spine.z + z_v + z_droop + vein_h + edge_ripple
        else:
            z = spine.z
            
        v = bm_blade.verts.new((x, y, z))
        row.append(v)
        
    grid_verts.append(row)

# Create grid faces for blade surface
for i in range(NY):
    for j in range(2 * NX):
        v1 = grid_verts[i][j]
        v2 = grid_verts[i][j + 1]
        v3 = grid_verts[i + 1][j + 1]
        v4 = grid_verts[i + 1][j]
        face = bm_blade.faces.new((v1, v2, v3, v4))
        face.material_index = 0  # Upper Leaf Material Slot

mesh_blade = bpy.data.meshes.new("BananaLeaf_BladeMesh")
bm_blade.to_mesh(mesh_blade)
bm_blade.free()

# ------------------------------------------------------------------------------
# 5. Construct Midrib / Petiole Tube Mesh
# ------------------------------------------------------------------------------
bm_midrib = bmesh.new()
prev_ring = None
first_ring = None
N_MIDRIB_SEG = 8

for i in range(NY + 1):
    t = i / NY
    y = t * LENGTH
    spine = get_spine_point(t)
    
    # Radius tapers smoothly from petiole base (0.020m) to tip (0.003m)
    r = 0.020 * (1.0 - 0.85 * t) + 0.003
    
    ring = []
    for s in range(N_MIDRIB_SEG):
        angle = s * (2.0 * math.pi / N_MIDRIB_SEG)
        dx = r * math.cos(angle)
        dz = r * math.sin(angle) - r * 0.35
        v = bm_midrib.verts.new((dx, y, spine.z + dz))
        ring.append(v)
        
    if first_ring is None:
        first_ring = ring

    if prev_ring:
        for s in range(N_MIDRIB_SEG):
            s_next = (s + 1) % N_MIDRIB_SEG
            f = bm_midrib.faces.new((prev_ring[s], prev_ring[s_next], ring[s_next], ring[s]))
            f.material_index = 2  # Midrib Material Slot
            
    prev_ring = ring

# Cap petiole base
if first_ring:
    bm_midrib.faces.new(reversed(first_ring)).material_index = 2

mesh_midrib = bpy.data.meshes.new("BananaLeaf_MidribMesh")
bm_midrib.to_mesh(mesh_midrib)
bm_midrib.free()

# ------------------------------------------------------------------------------
# 6. Objects Creation, Modifiers & Assembly
# ------------------------------------------------------------------------------
obj_blade = bpy.data.objects.new("BananaLeaf_Blade", mesh_blade)
obj_midrib = bpy.data.objects.new("BananaLeaf_Midrib", mesh_midrib)

bpy.context.collection.objects.link(obj_blade)
bpy.context.collection.objects.link(obj_midrib)

# Add material slots to both objects
for obj in (obj_blade, obj_midrib):
    obj.data.materials.append(mat_upper)   # Slot 0: Upper Surface
    obj.data.materials.append(mat_under)   # Slot 1: Under Surface
    obj.data.materials.append(mat_midrib)  # Slot 2: Midrib Stem

# Solidify blade sheet into realistic thin leaf volume
bpy.context.view_layer.objects.active = obj_blade
obj_blade.select_set(True)

mod_solid = obj_blade.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.0016
mod_solid.offset = -1.0
mod_solid.material_offset = 1  # Assigns Slot 1 (mat_under) to lower leaf surface

# Apply Solidify modifier
bpy.ops.object.modifier_apply(modifier=mod_solid.name)

# Join Blade and Midrib into a single combined object
bpy.ops.object.select_all(action='DESELECT')
obj_blade.select_set(True)
obj_midrib.select_set(True)
bpy.context.view_layer.objects.active = obj_blade
bpy.ops.object.join()

final_obj = bpy.context.active_object
final_obj.name = "Banana_Leaf"

# Subdivision Surface Modifier for smooth organic curvature
mod_subsurf = final_obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Set Shade Smooth
for poly in final_obj.data.polygons:
    poly.use_smooth = True

# Dynamic elevated viewing posture
final_obj.rotation_euler = (math.radians(12), math.radians(-6), math.radians(18))