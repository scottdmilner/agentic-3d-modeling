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
        bsdf_u.inputs['Base Color'].default_value = (0.10, 0.48, 0.07, 1.0)
        bsdf_u.inputs['Roughness'].default_value = 0.30
        if 'Subsurface Weight' in bsdf_u.inputs:
            bsdf_u.inputs['Subsurface Weight'].default_value = 0.10

    # Under Leaf Surface (Darker Green)
    mat_under = bpy.data.materials.new(name="BananaLeaf_Under")
    mat_under.use_nodes = True
    bsdf_d = mat_under.node_tree.nodes.get("Principled BSDF")
    if bsdf_d:
        bsdf_d.inputs['Base Color'].default_value = (0.03, 0.18, 0.04, 1.0)
        bsdf_d.inputs['Roughness'].default_value = 0.60

    # Midrib / Petiole Stem Material (Pale Yellowish-Green)
    mat_midrib = bpy.data.materials.new(name="BananaLeaf_Midrib")
    mat_midrib.use_nodes = True
    bsdf_m = mat_midrib.node_tree.nodes.get("Principled BSDF")
    if bsdf_m:
        bsdf_m.inputs['Base Color'].default_value = (0.28, 0.52, 0.12, 1.0)
        bsdf_m.inputs['Roughness'].default_value = 0.38

    return mat_upper, mat_under, mat_midrib

mat_upper, mat_under, mat_midrib = create_leaf_materials()

# ------------------------------------------------------------------------------
# 3. Leaf Geometric Parameters
# ------------------------------------------------------------------------------
LENGTH = 2.4             # Total leaf length (meters)
PETIOLE_LEN = 0.40       # Bare stem length at base
BLADE_LEN = LENGTH - PETIOLE_LEN
MAX_HALF_WIDTH = 0.42    # Broad elliptical half-width (0.84m total blade width)

NY = 140                 # Spine resolution along length
NX = 24                  # Half-width resolution (48 quads across blade)

def smoothstep(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)

def get_spine_point(t_y):
    """Calculates central spine position along a natural organic arc."""
    y = t_y * LENGTH
    # Gentle upward arch transitioning into a natural drooping tip
    z = 0.18 * math.sin(t_y * math.pi * 0.75) - 0.28 * (t_y ** 1.8)
    return Vector((0.0, y, z))

def get_blade_half_width(t_y):
    """Calculates broad elliptical blade profile with subtle margin tears."""
    y_rel = t_y * LENGTH
    if y_rel < PETIOLE_LEN:
        return 0.0
    
    t_b = (y_rel - PETIOLE_LEN) / BLADE_LEN
    # Broad oblong / elliptical silhouette typical of banana leaves
    w = MAX_HALF_WIDTH * (math.sin(t_b * math.pi * 0.96) ** 0.48) * (1.0 - 0.18 * t_b)
    
    # Natural leaf margin tears along lateral veins
    tears = [
        (0.24, 0.025, 0.38),
        (0.48, 0.030, 0.45),
        (0.68, 0.025, 0.40),
        (0.85, 0.020, 0.30)
    ]
    for tc, tw, depth in tears:
        dt = abs(t_b - tc)
        if dt < tw:
            f = (dt / tw) ** 0.55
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
    mr_r = 0.020 * (1.0 - 0.78 * t_y) + 0.003  # Midrib radius
    
    row = []
    for j in range(-NX, NX + 1):
        u = j / NX
        abs_u = abs(u)
        
        if w > 0.001:
            x = math.copysign((abs_u ** 0.95) * w, u)
        else:
            x = u * mr_r * 1.05

        # Lateral vein sweep: rows angle outward/forward (~78 degrees from midrib)
        y_pos = spine.y + abs(x) * 0.22
        t_y_pos = min(max(y_pos / LENGTH, 0.0), 1.0)
        spine_at_y = get_spine_point(t_y_pos)
        
        if w > 0.001:
            # Broad, shallow cross-sectional curvature (slight V-rise near midrib, gentle droop at edges)
            arch = (0.035 * math.sin(abs_u * math.pi * 0.85) - 0.045 * (abs_u ** 2.0)) * (w / MAX_HALF_WIDTH)
            
            # Crisp parallel lateral vein ridges running directly along the angled quad rows
            vein_ridge = 0.0015 * math.sin(i * 1.0 * math.pi) * smoothstep(abs_u * 1.2)
            
            # Subtle organic edge wave near margins
            edge_wave = 0.0025 * math.sin(t_y * 28.0 + u * 6.0) * (abs_u ** 3)
            
            # Shallow channel depression over the central midrib
            groove = -0.0025 * (1.0 - (abs_u / 0.12) ** 2) if abs_u < 0.12 else 0.0
        else:
            arch = 0.0
            vein_ridge = 0.0
            edge_wave = 0.0
            groove = 0.0

        z = spine_at_y.z + arch + vein_ridge + edge_wave + groove
        
        v = bm_blade.verts.new((x, y_pos, z))
        row.append(v)
        
    grid_verts.append(row)

# Create quad faces for the blade surface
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
    mr_r = 0.020 * (1.0 - 0.78 * t_y) + 0.003
    
    # 6-segment semi-cylindrical cross-section along the underside spine
    ring = []
    for s in range(7):
        angle = math.pi * (s / 6.0)  # 0 to pi (underside bulge)
        dx = mr_r * 1.0 * math.cos(angle)
        dz = -mr_r * 1.2 * math.sin(angle)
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

# Center geometry around origin for elegant presentation
final_obj.location = Vector((0.0, -LENGTH * 0.45, 0.0))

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
# Solidify Modifier (gives leaf realistic double-sided geometry and assigns underside material)
mod_solid = final_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.0016
mod_solid.offset = -1.0
mod_solid.material_offset = 1  # Assigns Slot 1 (mat_under) to lower surface

# Subdivision Surface Modifier (silky smooth organic curvature)
mod_subsurf = final_obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Slightly tilt object for ideal elevated viewing posture
final_obj.rotation_euler = (math.radians(12), math.radians(-6), math.radians(20))
