import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

# ----------------------------------------------------
# Clear existing objects in the scene
# ----------------------------------------------------
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# ----------------------------------------------------
# Material setup (Light Green Taro Leaf)
# ----------------------------------------------------
mat = bpy.data.materials.new(name="TaroGreen")
mat.use_nodes = True
nodes = mat.node_tree.nodes
principled = nodes.get("Principled BSDF")
if principled:
    # Light green color with slight yellow warmth
    principled.inputs['Base Color'].default_value = (0.28, 0.58, 0.18, 1.0)
    principled.inputs['Roughness'].default_value = 0.32
    if 'Subsurface Weight' in principled.inputs:
        principled.inputs['Subsurface Weight'].default_value = 0.15
        if 'Subsurface Color' in principled.inputs:
            principled.inputs['Subsurface Color'].default_value = (0.35, 0.65, 0.15, 1.0)

# ----------------------------------------------------
# Main BMesh construction for the entire Taro plant
# ----------------------------------------------------
master_bm = bmesh.new()

def add_taro_leaf_to_bmesh(bm, scale=1.0, M=22, N=9):
    """
    Generates a single heart/arrow shaped taro leaf blade mesh
    with clean quad topology and realistic curvature.
    """
    L = 0.9 * scale
    W = 0.65 * scale
    
    M_lobe = int(M * 0.26)
    L_lobe = L * 0.32
    L_front = L * 0.68
    
    verts_grid = []
    
    for i in range(M + 1):
        row = []
        if i <= M_lobe:
            frac = i / M_lobe
            y_raw = -L_lobe * (1.0 - frac)
        else:
            frac = (i - M_lobe) / (M - M_lobe)
            y_raw = L_front * frac
            
        # Leaf width profile
        if y_raw >= 0:
            ny = y_raw / L_front
            w = W * math.sin(math.pi * (ny ** 0.58)) * ((1.0 - ny) ** 0.5) * 1.55
        else:
            ny = abs(y_raw) / L_lobe
            w = W * 0.72 * math.sqrt(max(0.0, 1.0 - ny**2))
            
        for j in range(-N, N + 1):
            v_norm = j / N
            x = v_norm * w
            
            # Peltate sinus notch at rear attachment
            y = y_raw
            if y_raw < 0:
                depth_factor = 0.12 + 0.88 * (abs(v_norm) ** 1.35)
                y = y_raw * depth_factor
                
            # 3D Curvature & drooping profile
            z_fold = -abs(x) * 0.14
            ny_total = y / L_front if y >= 0 else y / L_lobe
            z_arch = -0.10 * (ny_total ** 2) * L if y >= 0 else -0.04 * (ny_total ** 2) * L
            z_cup = 0.04 * (1.0 - (v_norm ** 2)) * W
            z_tip = -0.18 * (max(0.0, ny_total) ** 3) * L
            
            z = z_fold + z_arch + z_cup + z_tip
            
            # Midrib ridge on underside
            if j == 0:
                z -= 0.018 * scale
            elif abs(j) == 1:
                z -= 0.008 * scale
                
            v = bm.verts.new((x, y, z))
            row.append(v)
        verts_grid.append(row)
        
    # Create quad faces for leaf blade
    leaf_verts = []
    for i in range(M):
        for j in range(2 * N):
            v1 = verts_grid[i][j]
            v2 = verts_grid[i][j+1]
            v3 = verts_grid[i+1][j+1]
            v4 = verts_grid[i+1][j]
            face = bm.faces.new((v1, v2, v3, v4))
            leaf_verts.extend([v1, v2, v3, v4])
            
    return verts_grid

def add_petiole_to_bmesh(bm, curve_pts, r_base=0.035, r_top=0.018, radial_segments=10):
    """
    Generates a curved tubular petiole (stalk) along path curve_pts.
    """
    num_pts = len(curve_pts)
    ring_verts_list = []
    
    for k, pt in enumerate(curve_pts):
        t = k / (num_pts - 1)
        r = r_base * (1.0 - t) + r_top * t
        
        if k < num_pts - 1:
            tangent = (curve_pts[k+1] - pt).normalized()
        else:
            tangent = (pt - curve_pts[k-1]).normalized()
            
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.85:
            up = Vector((0, 1, 0))
            
        binormal = tangent.cross(up).normalized()
        normal = binormal.cross(tangent).normalized()
        
        ring = []
        for s in range(radial_segments):
            angle = 2.0 * math.pi * s / radial_segments
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            
            # Slightly flattened inner channel cross-section
            r_factor = r
            if cos_a < 0:
                r_factor *= (1.0 + 0.18 * cos_a)
                
            v_pos = pt + (binormal * cos_a + normal * sin_a) * r_factor
            v = bm.verts.new(v_pos)
            ring.append(v)
        ring_verts_list.append(ring)
        
    for k in range(num_pts - 1):
        for s in range(radial_segments):
            s_next = (s + 1) % radial_segments
            v1 = ring_verts_list[k][s]
            v2 = ring_verts_list[k][s_next]
            v3 = ring_verts_list[k+1][s_next]
            v4 = ring_verts_list[k+1][s]
            bm.faces.new((v1, v2, v3, v4))

# ----------------------------------------------------
# Generate Central Base / Corm Hub
# ----------------------------------------------------
def add_corm_base(bm, radius=0.08, height=0.15, segments=12, rings=5):
    """Generates the central clumping base where petioles originate."""
    base_rings = []
    for r_idx in range(rings + 1):
        t = r_idx / rings
        z = t * height - 0.05
        current_r = radius * math.sin(math.pi * (t ** 0.5)) * 1.1 + 0.02
        ring = []
        for s in range(segments):
            angle = 2.0 * math.pi * s / segments
            x = math.cos(angle) * current_r
            y = math.sin(angle) * current_r
            v = bm.verts.new((x, y, z))
            ring.append(v)
        base_rings.append(ring)
        
    for r_idx in range(rings):
        for s in range(segments):
            s_next = (s + 1) % segments
            v1 = base_rings[r_idx][s]
            v2 = base_rings[r_idx][s_next]
            v3 = base_rings[r_idx+1][s_next]
            v4 = base_rings[r_idx+1][s]
            bm.faces.new((v1, v2, v3, v4))

add_corm_base(master_bm)

# ----------------------------------------------------
# Plant Arrangement Configurations (Leaves & Stalks)
# ----------------------------------------------------
leaf_configs = [
    # (azimuth_deg, height, outward_reach, scale, tilt_deg, droop_extra)
    (0,    1.35, 0.52, 1.05, 38, 5),
    (52,   1.20, 0.46, 0.90, 44, 8),
    (115,  1.45, 0.58, 1.15, 32, 2),
    (170,  1.10, 0.42, 0.82, 50, 12),
    (225,  1.30, 0.50, 1.00, 40, 6),
    (280,  1.50, 0.60, 1.20, 28, 0),
    (330,  0.95, 0.36, 0.72, 58, 15),
    # Inner young emergent leaves
    (85,   0.85, 0.22, 0.55, 20, -2),
    (250,  0.75, 0.18, 0.48, 15, -4),
]

for az_deg, stalk_h, stalk_out, scale, tilt_deg, droop_extra in leaf_configs:
    az_rad = math.radians(az_deg)
    tilt_rad = math.radians(tilt_deg)
    
    # Calculate curved petiole path points from base to leaf
    dir_out = Vector((math.cos(az_rad), math.sin(az_rad), 0.0))
    p0 = dir_out * 0.03 + Vector((0, 0, 0.02))
    p1 = p0 + Vector((0, 0, stalk_h * 0.45)) + dir_out * (stalk_out * 0.15)
    p2 = p0 + Vector((0, 0, stalk_h * 0.85)) + dir_out * (stalk_out * 0.65)
    p3 = p0 + Vector((0, 0, stalk_h)) + dir_out * stalk_out
    
    # Subdivide path for smooth curve
    num_pts = 16
    curve_pts = []
    for k in range(num_pts):
        t = k / (num_pts - 1)
        # Cubic Bezier interpolation
        pt = ((1-t)**3)*p0 + 3*((1-t)**2)*t*p1 + 3*(1-t)*(t**2)*p2 + (t**3)*p3
        curve_pts.append(pt)
        
    # Generate Petiole
    r_b = 0.032 * scale
    r_t = 0.016 * scale
    add_petiole_to_bmesh(master_bm, curve_pts, r_base=r_b, r_top=r_t)
    
    # Generate Leaf Blade in a local BMesh
    leaf_bm = bmesh.new()
    add_taro_leaf_to_bmesh(leaf_bm, scale=scale)
    
    # Rotate and translate leaf blade to attach seamlessly to petiole end
    # Stalk tip direction
    tangent = (curve_pts[-1] - curve_pts[-2]).normalized()
    
    # Orient leaf relative to stalk end
    rot_az = Matrix.Rotation(az_rad, 4, 'Z')
    rot_tilt = Matrix.Rotation(tilt_rad + math.radians(droop_extra), 4, 'X')
    rot_align = Matrix.Rotation(math.radians(-90), 4, 'X') # Point blade outward
    
    transform_mat = Matrix.Translation(p3) @ rot_az @ rot_tilt @ rot_align
    
    bmesh.ops.transform(leaf_bm, matrix=transform_mat)
    
    # Merge leaf BMesh into master BMesh
    leaf_bm.to_mesh(bpy.data.meshes.new("temp"))
    master_bm.from_mesh(bpy.data.meshes["temp"])
    bpy.data.meshes.remove(bpy.data.meshes["temp"])
    leaf_bm.free()

# ----------------------------------------------------
# Finalize Mesh and Object in Blender
# ----------------------------------------------------
mesh_data = bpy.data.meshes.new("TaroPlantMesh")
master_bm.to_mesh(mesh_data)
master_bm.free()

taro_obj = bpy.data.objects.new("TaroPlant", mesh_data)
bpy.context.collection.objects.link(taro_obj)
bpy.context.view_layer.objects.active = taro_obj
taro_obj.select_set(True)

# Assign Material
if len(taro_obj.data.materials) == 0:
    taro_obj.data.materials.append(mat)

# ----------------------------------------------------
# Add Modifiers for Smooth Organic Surface & Thickness
# ----------------------------------------------------
# 1. Solidify modifier to give thin leaf blade realistic thickness
mod_solid = taro_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.0028
mod_solid.offset = 0.0

# 2. Subdivision Surface modifier for ultra-smooth curves
mod_subsurf = taro_obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Enable Smooth Shading across all faces
for poly in mesh_data.polygons:
    poly.use_smooth = True

# Ensure correct placement at origin
taro_obj.location = (0, 0, 0)
