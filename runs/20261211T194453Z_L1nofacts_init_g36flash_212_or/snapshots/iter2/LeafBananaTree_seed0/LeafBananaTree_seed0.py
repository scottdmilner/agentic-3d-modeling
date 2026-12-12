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
        bsdf_u.inputs['Base Color'].default_value = (0.10, 0.42, 0.05, 1.0)
        bsdf_u.inputs['Roughness'].default_value = 0.32

    # Under Leaf Surface (Darker/Duller Green)
    mat_under = bpy.data.materials.new(name="BananaLeaf_Under")
    mat_under.use_nodes = True
    bsdf_d = mat_under.node_tree.nodes.get("Principled BSDF")
    if bsdf_d:
        bsdf_d.inputs['Base Color'].default_value = (0.05, 0.22, 0.04, 1.0)
        bsdf_d.inputs['Roughness'].default_value = 0.55

    # Midrib / Petiole Stem Material (Pale Yellowish-Green)
    mat_midrib = bpy.data.materials.new(name="BananaLeaf_Midrib")
    mat_midrib.use_nodes = True
    bsdf_m = mat_midrib.node_tree.nodes.get("Principled BSDF")
    if bsdf_m:
        bsdf_m.inputs['Base Color'].default_value = (0.22, 0.48, 0.08, 1.0)
        bsdf_m.inputs['Roughness'].default_value = 0.40

    return mat_upper, mat_under, mat_midrib

mat_upper, mat_under, mat_midrib = create_leaf_materials()

# ------------------------------------------------------------------------------
# 3. Geometric Parameters
# ------------------------------------------------------------------------------
LENGTH = 2.4             # Total length (meters)
PETIOLE_LEN = 0.45       # Stem length at base before blade begins
BLADE_LEN = LENGTH - PETIOLE_LEN
MAX_HALF_WIDTH = 0.34    # Peak half-width of the broad blade surface

NY = 100                 # Longitudinal grid resolution
NX = 20                  # Lateral grid resolution per side (40 quads wide across full blade)

def get_spine_pt(t_y):
    """Calculates central spine position along an organic double-curve."""
    y = t_y * LENGTH
    # Gentle upward arch transitioning into natural drooping tip
    z = 0.18 * math.sin(t_y * math.pi * 0.8) - 0.22 * (t_y ** 1.8)
    return Vector((0.0, y, z))

def get_blade_half_width(t_y):
    """Calculates overall blade outline width profile."""
    y = t_y * LENGTH
    if y < PETIOLE_LEN:
        return 0.0
    t_b = (y - PETIOLE_LEN) / BLADE_LEN
    # Smooth broad elliptical silhouette with tapered ends
    return MAX_HALF_WIDTH * (math.sin(t_b * math.pi) ** 0.45) * (1.0 - 0.25 * (t_b ** 1.5))

# ------------------------------------------------------------------------------
# 4. Construct Symmetrical Leaf Blade Mesh
# ------------------------------------------------------------------------------
bm_blade = bmesh.new()
grid_verts = []

# Natural leaf margin tears (t_center, side: +1 right / -1 left, depth, width)
tears = [
    (0.22, 1, 0.35, 0.03),
    (0.38, -1, 0.45, 0.035),
    (0.52, 1, 0.50, 0.04),
    (0.68, -1, 0.40, 0.03),
    (0.81, 1, 0.45, 0.025),
    (0.88, -1, 0.30, 0.02),
]

for i in range(NY + 1):
    t_y = i / NY
    spine = get_spine_pt(t_y)
    w = get_blade_half_width(t_y)
    
    t_b = max(0.0, (t_y * LENGTH - PETIOLE_LEN) / BLADE_LEN) if w > 0 else 0.0
    
    row = []
    for j in range(-NX, NX + 1):
        u = j / NX
        abs_u = abs(u)
        sign_u = 1.0 if u >= 0 else -1.0
        
        if w > 0.001:
            # Symmetrical x displacement across center axis
            x_base = sign_u * (abs_u ** 0.92) * w
            
            # Localized margin notches without severing the main blade body
            notch_depth = 0.0
            for tc, side, depth, tw in tears:
                if side == 0 or (side > 0 and u > 0) or (side < 0 and u < 0):
                    dt = abs(t_b - tc)
                    if dt < tw:
                        f = ((1.0 - dt / tw) ** 2) * depth
                        if f > notch_depth:
                            notch_depth = f
                            
            margin_blend = max(0.0, (abs_u - 0.35) / 0.65) if abs_u > 0.35 else 0.0
            x = x_base * (1.0 - notch_depth * margin_blend)
            
            # Gentle cross-sectional curvature: subtle V-channel near midrib and light margin droop
            v_angle = 0.035 * (1.0 - math.exp(-12.0 * abs_u))
            droop = -0.06 * (abs_u ** 1.8) * (1.0 + 0.3 * t_b)
            
            # Fine lateral vein ripples running diagonally outward
            y_vein = spine.y - abs(x) * 0.18
            vein_ripple = 0.0012 * math.sin(y_vein * 110.0) * (1.0 - 0.2 * abs_u)
            
            # Edge wave undulation
            edge_wave = 0.003 * math.sin(spine.y * 18.0) * (abs_u ** 2)
            
            z = spine.z + v_angle + droop + vein_ripple + edge_wave
        else:
            x = u * 0.015
            z = spine.z
            
        v = bm_blade.verts.new((x, spine.y, z))
        row.append(v)
        
    grid_verts.append(row)

# Create quad grid faces for the leaf blade
for i in range(NY):
    for j in range(2 * NX):
        v1 = grid_verts[i][j]
        v2 = grid_verts[i][j + 1]
        v3 = grid_verts[i + 1][j + 1]
        v4 = grid_verts[i + 1][j]
        f = bm_blade.faces.new((v1, v2, v3, v4))
        f.material_index = 0  # Upper Leaf Surface

# ------------------------------------------------------------------------------
# 5. Construct Central Midrib Cylinder Tube
# ------------------------------------------------------------------------------
bm_midrib = bmesh.new()
RAD_SEGMENTS = 12
prev_ring = None

for i in range(NY + 1):
    t_y = i / NY
    spine = get_spine_pt(t_y)
    
    spine_next = get_spine_pt(min(1.0, t_y + 0.005))
    tangent = (spine_next - spine).normalized()
    right = Vector((1.0, 0.0, 0.0))
    up = tangent.cross(right).normalized()
    
    radius = 0.018 * (1.0 - 0.75 * t_y) + 0.003
    center_offset = spine - up * (radius * 0.3)
    
    ring = []
    for s in range(RAD_SEGMENTS):
        angle = (2.0 * math.pi * s) / RAD_SEGMENTS
        offset = right * (radius * math.cos(angle)) + up * (radius * math.sin(angle))
        v = bm_midrib.verts.new(center_offset + offset)
        ring.append(v)
        
    if prev_ring:
        for s in range(RAD_SEGMENTS):
            next_s = (s + 1) % RAD_SEGMENTS
            f = bm_midrib.faces.new((prev_ring[s], prev_ring[next_s], ring[next_s], ring[s]))
            f.material_index = 2  # Midrib Stem Material
            
    prev_ring = ring

# ------------------------------------------------------------------------------
# 6. Build and Combine Objects
# ------------------------------------------------------------------------------
mesh_blade = bpy.data.meshes.new("BananaLeaf_BladeMesh")
bm_blade.to_mesh(mesh_blade)
bm_blade.free()

mesh_midrib = bpy.data.meshes.new("BananaLeaf_MidribMesh")
bm_midrib.to_mesh(mesh_midrib)
bm_midrib.free()

obj_blade = bpy.data.objects.new("BananaLeaf_Blade", mesh_blade)
obj_midrib = bpy.data.objects.new("BananaLeaf_Midrib", mesh_midrib)

bpy.context.collection.objects.link(obj_blade)
bpy.context.collection.objects.link(obj_midrib)

# Join Blade and Midrib into single geometry object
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
# 7. Modifiers (Solidify Thickness & Subdivision)
# ------------------------------------------------------------------------------
mod_solid = final_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.0015
mod_solid.offset = -1.0
mod_solid.material_offset = 1  # Assigns slot 1 (mat_under) to underside faces

mod_subsurf = final_obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Orientation for elevated viewing posture
final_obj.rotation_euler = (math.radians(12), math.radians(-6), math.radians(20))