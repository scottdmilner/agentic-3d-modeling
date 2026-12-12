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
        bsdf_u.inputs['Base Color'].default_value = (0.12, 0.45, 0.06, 1.0)
        bsdf_u.inputs['Roughness'].default_value = 0.32
        if 'Subsurface Weight' in bsdf_u.inputs:
            bsdf_u.inputs['Subsurface Weight'].default_value = 0.12

    # Under Leaf Surface (Darker Green)
    mat_under = bpy.data.materials.new(name="BananaLeaf_Under")
    mat_under.use_nodes = True
    bsdf_d = mat_under.node_tree.nodes.get("Principled BSDF")
    if bsdf_d:
        bsdf_d.inputs['Base Color'].default_value = (0.04, 0.20, 0.03, 1.0)
        bsdf_d.inputs['Roughness'].default_value = 0.55

    # Midrib / Petiole Stem Material (Pale Yellowish-Green)
    mat_midrib = bpy.data.materials.new(name="BananaLeaf_Midrib")
    mat_midrib.use_nodes = True
    bsdf_m = mat_midrib.node_tree.nodes.get("Principled BSDF")
    if bsdf_m:
        bsdf_m.inputs['Base Color'].default_value = (0.26, 0.50, 0.10, 1.0)
        bsdf_m.inputs['Roughness'].default_value = 0.40

    return mat_upper, mat_under, mat_midrib

mat_upper, mat_under, mat_midrib = create_leaf_materials()

# ------------------------------------------------------------------------------
# 3. Leaf Geometric Parameters
# ------------------------------------------------------------------------------
LENGTH = 2.4             # Total length (meters)
PETIOLE_LEN = 0.40       # Bare stem length at base
BLADE_LEN = LENGTH - PETIOLE_LEN
MAX_HALF_WIDTH = 0.36    # Half-width at widest part of leaf blade

NY = 130                 # Grid resolution along length
NX = 22                  # Half-width resolution (44 quads across blade)

def get_spine_point(t_y):
    """Calculates central spine position along an organic double-curve (S-arc)."""
    y = (t_y - 0.35) * LENGTH
    # Gentle upward arch transitioning into a natural drooping tip
    z = 0.16 * math.sin(t_y * math.pi * 0.85) - 0.32 * (t_y ** 1.75)
    return Vector((0.0, y, z))

def get_blade_half_width(t_y):
    """Calculates blade width profile with natural lateral tears/slits."""
    y_rel = t_y * LENGTH
    if y_rel < PETIOLE_LEN:
        return 0.0
    
    t_b = (y_rel - PETIOLE_LEN) / BLADE_LEN
    # Broad elliptical silhouette typical of banana leaves
    w = MAX_HALF_WIDTH * (math.sin(t_b * math.pi) ** 0.55) * (1.0 - 0.16 * t_b)
    
    # Natural leaf margin tears along lateral veins
    tears = [
        (0.26, 0.045, 0.45),
        (0.46, 0.050, 0.60),
        (0.65, 0.040, 0.42),
        (0.80, 0.035, 0.55),
        (0.90, 0.025, 0.35)
    ]
    for tc, tw, depth in tears:
        dt = abs(t_b - tc)
        if dt < tw:
            f = (dt / tw) ** 0.5
            w *= (1.0 - (1.0 - f) * depth)
            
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
    mr_r = 0.016 * (1.0 - 0.75 * t_y) + 0.003  # Midrib radius
    
    row = []
    for j in range(-NX, NX + 1):
        u = j / NX
        abs_u = abs(u)
        
        if w > 0.001:
            x = math.copysign((abs_u ** 0.92) * w, u)
        else:
            x = u * mr_r * 1.1
            
        # Lateral vein sweep angle (~75 degrees back from midrib)
        vein_y_pos = spine.y - abs(x) * 0.30
        
        # Fine parallel vein ridges along the blade surface
        vein_freq = 150.0
        vein_h = 0.0013 * math.sin(vein_y_pos * vein_freq) if (w > 0.001 and abs_u > 0.03) else 0.0
        
        # Secondary undulating structural folds
        fold_freq = 28.0
        fold_h = 0.006 * math.sin(vein_y_pos * fold_freq) * abs_u if w > 0.001 else 0.0
        
        # Transverse droop: leaf blade curves downwards toward margins
        droop = -0.15 * (abs_u ** 1.65) * (1.0 + 0.2 * math.sin(t_y * math.pi)) if w > 0.001 else 0.0
        
        # Edge wiggling / margin wave
        edge_wave = 0.0045 * math.sin(spine.y * 26.0 + u * 9.0) * (abs_u ** 2) if w > 0.001 else 0.0
        
        # Top midrib shallow channel depression
        groove = -0.0028 * (1.0 - (abs(x) / (mr_r * 1.6)) ** 2) if abs(x) < mr_r * 1.6 else 0.0

        z = spine.z + droop + vein_h + fold_h + edge_wave + groove
        
        v = bm_blade.verts.new((x, spine.y, z))
        row.append(v)
        
    grid_verts.append(row)

# Create grid faces for the blade surface
for i in range(NY):
    for j in range(2 * NX):
        v1 = grid_verts[i][j]
        v2 = grid_verts[i][j + 1]
        v3 = grid_verts[i + 1][j + 1]
        v4 = grid_verts[i + 1][j]
        face = bm_blade.faces.new((v1, v2, v3, v4))
        face.material_index = 0  # Upper Leaf Material Slot

# ------------------------------------------------------------------------------
# 5. Construct Central Midrib Stem Tube
# ------------------------------------------------------------------------------
bm_midrib = bmesh.new()
prev_ring = None

for i in range(NY + 1):
    t_y = i / NY
    spine = get_spine_point(t_y)
    mr_r = 0.016 * (1.0 - 0.75 * t_y) + 0.003
    
    # 6-segment semi-cylindrical cross-section along the underside spine
    ring = []
    for s in range(7):
        angle = math.pi * (s / 6.0)  # 0 to pi (underside bulge)
        dx = mr_r * 1.1 * math.cos(angle)
        dz = -mr_r * 1.25 * math.sin(angle)
        v = bm_midrib.verts.new((dx, spine.y, spine.z + dz))
        ring.append(v)
        
    if prev_ring:
        for s in range(6):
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
# 7. Add Modifiers for Thickness & Smoothness
# ------------------------------------------------------------------------------
# Solidify Modifier (gives leaf real double-sided geometry and assigns underside material)
mod_solid = final_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.0018
mod_solid.offset = -1.0
mod_solid.material_offset = 1  # Automatically assigns Slot 1 (mat_under) to lower surface

# Subdivision Surface Modifier (silky smooth organic curvature)
mod_subsurf = final_obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Slightly tilt object for ideal elevated viewing posture
final_obj.rotation_euler = (math.radians(10), math.radians(-5), math.radians(15))