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
    mat_upper = bpy.data.materials.new(name="BananaLeaf_Upper")
    mat_upper.use_nodes = True
    bsdf_u = mat_upper.node_tree.nodes.get("Principled BSDF")
    if bsdf_u:
        bsdf_u.inputs['Base Color'].default_value = (0.12, 0.45, 0.06, 1.0)
        bsdf_u.inputs['Roughness'].default_value = 0.35
        if 'Subsurface Weight' in bsdf_u.inputs:
            bsdf_u.inputs['Subsurface Weight'].default_value = 0.12

    mat_under = bpy.data.materials.new(name="BananaLeaf_Under")
    mat_under.use_nodes = True
    bsdf_d = mat_under.node_tree.nodes.get("Principled BSDF")
    if bsdf_d:
        bsdf_d.inputs['Base Color'].default_value = (0.04, 0.20, 0.03, 1.0)
        bsdf_d.inputs['Roughness'].default_value = 0.55

    mat_midrib = bpy.data.materials.new(name="BananaLeaf_Midrib")
    mat_midrib.use_nodes = True
    bsdf_m = mat_midrib.node_tree.nodes.get("Principled BSDF")
    if bsdf_m:
        bsdf_m.inputs['Base Color'].default_value = (0.26, 0.50, 0.10, 1.0)
        bsdf_m.inputs['Roughness'].default_value = 0.40

    return mat_upper, mat_under, mat_midrib

mat_upper, mat_under, mat_midrib = create_leaf_materials()

# ------------------------------------------------------------------------------
# 3. Geometric Parameters
# ------------------------------------------------------------------------------
LENGTH = 2.5             # Total length (m)
PETIOLE_LEN = 0.40       # Stem length at base
BLADE_LEN = LENGTH - PETIOLE_LEN
MAX_HALF_WIDTH = 0.38    # Maximum blade half-width

NY = 160                 # Fine resolution along length
NX = 28                  # Resolution across half-width

def get_spine_point(t_y):
    """Calculates central spine position along an organic double-curve."""
    y = (t_y - 0.25) * LENGTH
    z = 0.22 * math.sin(t_y * math.pi * 0.75) - 0.32 * (t_y ** 1.8)
    return Vector((0.0, y, z))

def get_blade_half_width(t_y):
    """Calculates broad elliptical blade outline with natural tears."""
    y_rel = t_y * LENGTH
    if y_rel < PETIOLE_LEN:
        return 0.0
    
    t_b = (y_rel - PETIOLE_LEN) / BLADE_LEN
    w = MAX_HALF_WIDTH * (math.sin(t_b * math.pi) ** 0.52) * (1.0 - 0.18 * t_b)
    
    # Natural margin tears along lateral veins
    tears = [
        (0.30, 0.035, 0.40),
        (0.52, 0.040, 0.55),
        (0.72, 0.030, 0.38),
        (0.88, 0.025, 0.30)
    ]
    for tc, tw, depth in tears:
        dt = abs(t_b - tc)
        if dt < tw:
            f = (dt / tw) ** 0.6
            w *= (1.0 - (1.0 - f) * depth)
            
    return max(w, 0.0)

# ------------------------------------------------------------------------------
# 4. Construct Leaf Blade Mesh
# ------------------------------------------------------------------------------
bm_blade = bmesh.new()
grid_verts = []
u_coordinates = []

for i in range(NY + 1):
    t_y = i / NY
    spine = get_spine_point(t_y)
    w = get_blade_half_width(t_y)
    mr_r = 0.016 * (1.0 - 0.75 * t_y) + 0.003
    
    row = []
    for j in range(-NX, NX + 1):
        u = j / NX
        abs_u = abs(u)
        
        if w > 0.001:
            x = math.copysign((abs_u ** 0.95) * w, u)
        else:
            x = u * mr_r * 1.0
            
        # Lateral vein angle sweep (~75 degrees from midrib)
        vein_y_pos = spine.y - abs(x) * 0.28
        
        # Subtle parallel vein ridges across upper surface (smooth, not blocky)
        vein_freq = 110.0
        vein_h = 0.0007 * (math.sin(vein_y_pos * vein_freq) ** 2) if (w > 0.001 and abs_u > 0.02) else 0.0
        
        # Soft macro surface curvature
        macro_h = 0.002 * math.sin(vein_y_pos * 8.0) * abs_u if w > 0.001 else 0.0
        
        # Smooth downward arch toward blade edges
        droop = -0.12 * (abs_u ** 1.6) * (1.0 + 0.15 * math.sin(t_y * math.pi)) if w > 0.001 else 0.0
        
        # Slight organic edge wave
        edge_wave = 0.002 * math.sin(spine.y * 20.0 + u * 8.0) * (abs_u ** 2) if w > 0.001 else 0.0
        
        # Midrib top groove channel
        groove = -0.002 * (1.0 - (abs(x) / (mr_r * 1.5)) ** 2) if abs(x) < mr_r * 1.5 else 0.0

        z = spine.z + droop + vein_h + macro_h + edge_wave + groove
        
        v = bm_blade.verts.new((x, spine.y, z))
        row.append(v)
        u_coordinates.append(abs_u)
        
    grid_verts.append(row)

# Create surface faces
for i in range(NY):
    for j in range(2 * NX):
        v1 = grid_verts[i][j]
        v2 = grid_verts[i][j + 1]
        v3 = grid_verts[i + 1][j + 1]
        v4 = grid_verts[i + 1][j]
        face = bm_blade.faces.new((v1, v2, v3, v4))
        face.material_index = 0

# ------------------------------------------------------------------------------
# 5. Construct Central Midrib Stem Tube
# ------------------------------------------------------------------------------
bm_midrib = bmesh.new()
prev_ring = None

for i in range(NY + 1):
    t_y = i / NY
    spine = get_spine_point(t_y)
    mr_r = 0.016 * (1.0 - 0.75 * t_y) + 0.003
    
    ring = []
    num_seg = 8
    for s in range(num_seg + 1):
        angle = math.pi * (s / float(num_seg))
        dx = mr_r * 1.05 * math.cos(angle)
        dz = -mr_r * 1.35 * math.sin(angle)
        v = bm_midrib.verts.new((dx, spine.y, spine.z + dz))
        ring.append(v)
        
    if prev_ring:
        for s in range(num_seg):
            f = bm_midrib.faces.new((prev_ring[s], prev_ring[s + 1], ring[s + 1], ring[s]))
            f.material_index = 2
            
    prev_ring = ring

# ------------------------------------------------------------------------------
# 6. Build Objects & Set Vertex Weights for Edge Tapering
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

# Thickness vertex group on blade: full thickness near midrib, tapering thin at edges
vg_blade = obj_blade.vertex_groups.new(name="Thickness")
for idx, abs_u in enumerate(u_coordinates):
    weight = max(0.12, 1.0 - (abs_u ** 2.2) * 0.88)
    vg_blade.add([idx], weight, 'REPLACE')

# Thickness vertex group on midrib: full thickness
vg_midrib = obj_midrib.vertex_groups.new(name="Thickness")
vg_midrib.add(list(range(len(mesh_midrib.vertices))), 1.0, 'REPLACE')

# Join Blade and Midrib into a single mesh
bpy.ops.object.select_all(action='DESELECT')
obj_blade.select_set(True)
obj_midrib.select_set(True)
bpy.context.view_layer.objects.active = obj_blade
bpy.ops.object.join()

final_obj = bpy.context.active_object
final_obj.name = "Banana_Leaf"

final_obj.data.materials.append(mat_upper)
final_obj.data.materials.append(mat_under)
final_obj.data.materials.append(mat_midrib)

for poly in final_obj.data.polygons:
    poly.use_smooth = True

# ------------------------------------------------------------------------------
# 7. Add Modifiers (Edge-tapered Solidify + Subsurf)
# ------------------------------------------------------------------------------
mod_solid = final_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.0025
mod_solid.offset = -1.0
mod_solid.vertex_group = "Thickness"
mod_solid.material_offset = 1

mod_subsurf = final_obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Slightly tilt object for an elevated viewing angle
final_obj.rotation_euler = (math.radians(10), math.radians(-5), math.radians(15))