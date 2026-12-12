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
        bsdf_u.inputs['Base Color'].default_value = (0.12, 0.48, 0.06, 1.0)
        bsdf_u.inputs['Roughness'].default_value = 0.28
        if 'Subsurface Weight' in bsdf_u.inputs:
            bsdf_u.inputs['Subsurface Weight'].default_value = 0.15

    # Under Leaf Surface (Darker Green)
    mat_under = bpy.data.materials.new(name="BananaLeaf_Under")
    mat_under.use_nodes = True
    bsdf_d = mat_under.node_tree.nodes.get("Principled BSDF")
    if bsdf_d:
        bsdf_d.inputs['Base Color'].default_value = (0.04, 0.20, 0.03, 1.0)
        bsdf_d.inputs['Roughness'].default_value = 0.50

    # Midrib / Petiole Stem Material (Pale Yellowish-Green)
    mat_midrib = bpy.data.materials.new(name="BananaLeaf_Midrib")
    mat_midrib.use_nodes = True
    bsdf_m = mat_midrib.node_tree.nodes.get("Principled BSDF")
    if bsdf_m:
        bsdf_m.inputs['Base Color'].default_value = (0.28, 0.52, 0.12, 1.0)
        bsdf_m.inputs['Roughness'].default_value = 0.35

    return mat_upper, mat_under, mat_midrib

mat_upper, mat_under, mat_midrib = create_leaf_materials()

# ------------------------------------------------------------------------------
# 3. Leaf Geometric Parameters & Profiles
# ------------------------------------------------------------------------------
LENGTH = 2.50             # Total length (meters)
PETIOLE_LEN = 0.45       # Bare petiole stem length at base
BLADE_LEN = LENGTH - PETIOLE_LEN
MAX_HALF_WIDTH = 0.38    # Half-width at widest part of leaf blade

NY = 140                 # Longitudinal grid resolution
NX = 24                  # Transverse grid resolution per half-blade (48 quads across)

def get_spine_point(t_y):
    """Calculates central spine position along a natural arching double curve."""
    y = (t_y - 0.35) * LENGTH
    # Organic arching midrib: rises gently in lower half, curves gracefully downward to tip
    z = 0.22 * math.sin(t_y * math.pi * 0.75) - 0.30 * (t_y ** 1.8)
    return Vector((0.0, y, z))

def get_midrib_radius(t_y):
    """Calculates tapered midrib stem radius from thick base to slender tip."""
    return 0.024 * (1.0 - 0.90 * (t_y ** 0.85)) + 0.0018

def get_blade_half_width(t_y):
    """Calculates smooth elliptical blade outline with realistic lateral tears."""
    y_rel = t_y * LENGTH
    if y_rel < PETIOLE_LEN:
        return 0.0
    
    t_b = (y_rel - PETIOLE_LEN) / BLADE_LEN
    # Broad elliptical banana leaf silhouette
    w = MAX_HALF_WIDTH * (math.sin(t_b * math.pi * 0.95) ** 0.5) * (1.0 - 0.20 * t_b)
    
    # Smooth lateral margin tears along vein paths
    tears = [
        (0.28, 0.030, 0.35),
        (0.50, 0.035, 0.45),
        (0.70, 0.030, 0.35),
        (0.85, 0.025, 0.40),
    ]
    for tc, tw, depth in tears:
        dt = abs(t_b - tc)
        if dt < tw:
            f = math.cos((dt / tw) * math.pi * 0.5)
            w *= (1.0 - f * depth)
            
    return max(w, 0.0)

# ------------------------------------------------------------------------------
# 4. Construct Leaf Blade Mesh
# ------------------------------------------------------------------------------
bm_blade = bmesh.new()
grid_verts = []

for i in range(NY + 1):
    t_y = i / NY
    spine = get_spine_point(t_y)
    w = get_blade_half_width(t_y)
    mr_r = get_midrib_radius(t_y)
    
    row = []
    for j in range(-NX, NX + 1):
        u = j / NX
        abs_u = abs(u)
        
        if w > 0.0005:
            x = math.copysign((abs_u ** 0.95) * w, u)
        else:
            x = u * mr_r * 0.8
            
        # Lateral vein angle: ~75 degrees angled back from midrib
        vein_y_pos = spine.y - abs(x) * math.tan(math.radians(15.0))
        
        # Fine parallel lateral vein ridges across the blade surface
        vein_spacing = 0.016  # 1.6 cm lateral vein pitch
        vein_phase = (vein_y_pos / vein_spacing) * 2.0 * math.pi
        vein_h = 0.0007 * math.cos(vein_phase) if (w > 0.001 and abs_u > 0.04) else 0.0
        
        # Smooth blade curvature: gentle central arch and delicate drooping edge profile
        arch = 0.025 * math.sin(abs_u * math.pi) * (1.0 - 0.3 * t_y) if w > 0.001 else 0.0
        droop = -0.11 * (abs_u ** 1.8) * (1.0 + 0.15 * math.sin(t_y * math.pi)) if w > 0.001 else 0.0
        
        # Top midrib shallow channel depression
        groove = -0.003 * (1.0 - (abs(x) / (mr_r * 1.5)) ** 2) if abs(x) < mr_r * 1.5 else 0.0

        z = spine.z + arch + droop + vein_h + groove
        
        v = bm_blade.verts.new((x, spine.y, z))
        row.append(v)
        
    grid_verts.append(row)

# Create blade surface grid faces
for i in range(NY):
    for j in range(2 * NX):
        v1 = grid_verts[i][j]
        v2 = grid_verts[i][j + 1]
        v3 = grid_verts[i + 1][j + 1]
        v4 = grid_verts[i + 1][j]
        face = bm_blade.faces.new((v1, v2, v3, v4))
        face.material_index = 0  # Upper Leaf Material Slot

# ------------------------------------------------------------------------------
# 5. Construct Tapered Central Midrib Tube
# ------------------------------------------------------------------------------
bm_midrib = bmesh.new()
prev_ring = None
N_SEG = 8

for i in range(NY + 1):
    t_y = i / NY
    spine = get_spine_point(t_y)
    mr_r = get_midrib_radius(t_y)
    
    # Smooth semi-cylindrical keel under the leaf midrib
    ring = []
    for s in range(N_SEG + 1):
        angle = math.pi * (s / float(N_SEG))
        dx = mr_r * 1.0 * math.cos(angle)
        dz = -mr_r * 1.25 * math.sin(angle)
        v = bm_midrib.verts.new((dx, spine.y, spine.z + dz))
        ring.append(v)
        
    if prev_ring:
        for s in range(N_SEG):
            f = bm_midrib.faces.new((prev_ring[s], prev_ring[s + 1], ring[s + 1], ring[s]))
            f.material_index = 2  # Midrib Material Slot
            
    prev_ring = ring

# ------------------------------------------------------------------------------
# 6. Build & Combine Objects into Final Scene Mesh
# ------------------------------------------------------------------------------
mesh_blade = bpy.data.meshes.new("BananaLeaf_BladeMesh")
bm_blade.to_mesh(mesh_blade)
bm_blade.free()

mesh_midrib = bpy.data.meshes.new("BananaLeaf_MidribMesh")
bm_midrib.to_mesh(mesh_midrib)
bm_midrib.free()

obj_blade = bpy.data.objects.new("BananaLeaf", mesh_blade)
obj_midrib = bpy.data.objects.new("BananaLeaf_Midrib", mesh_midrib)

bpy.context.collection.objects.link(obj_blade)
bpy.context.collection.objects.link(obj_midrib)

# Join Blade and Midrib into single object
bpy.ops.object.select_all(action='DESELECT')
obj_blade.select_set(True)
obj_midrib.select_set(True)
bpy.context.view_layer.objects.active = obj_blade
bpy.ops.object.join()

final_obj = bpy.context.active_object
final_obj.name = "Banana_Leaf"

# Assign Material Slots
final_obj.data.materials.append(mat_upper)   # Slot 0: Upper Surface
final_obj.data.materials.append(mat_under)   # Slot 1: Under Surface
final_obj.data.materials.append(mat_midrib)  # Slot 2: Midrib Stem

# Set Shade Smooth
for poly in final_obj.data.polygons:
    poly.use_smooth = True

# ------------------------------------------------------------------------------
# 7. Add Modifiers for Thin Realistic Leaf Surface
# ------------------------------------------------------------------------------
# Thin Solidify Modifier (prevents blocky accordion edges)
mod_solid = final_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.0008
mod_solid.offset = -1.0
mod_solid.material_offset = 1  # Assigns Slot 1 (mat_under) to underside surface

# Subdivision Surface Modifier (smooth organic leaf curvature)
mod_subsurf = final_obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Slightly tilt object for an attractive elevated presentation posture
final_obj.rotation_euler = (math.radians(12), math.radians(-6), math.radians(15))