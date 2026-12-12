import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear all existing objects in the scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# Remove orphan meshes/curves
for block in bpy.data.meshes:
    bpy.data.meshes.remove(block)
for block in bpy.data.curves:
    bpy.data.curves.remove(block)

# Function to calculate ovate leaf blade width at normalized length position v (0 to 1)
def get_blade_width(v, max_width=1.5):
    if v <= 0.0 or v >= 1.0:
        return 0.001
    # Broad ovate shape: widest in the lower-middle section (~v=0.35)
    return max_width * math.sin(math.pi * (v ** 0.62)) * (1.0 - 0.22 * v)

# Function to calculate leaf 3D surface elevation (cupping and curvature)
def get_surface_z(u, v, length=2.2):
    # u is normalized width (-1 to 1), v is normalized length (0 to 1)
    # Gentle cupping across width (edges curve upwards)
    cup = -0.15 * (1.0 - u**2) * math.sin(math.pi * v)
    
    # Longitudinal gentle bend (S-curve stem-to-tip arch)
    arch = 0.12 * math.sin(math.pi * (v ** 1.1))
    
    # Subtle edge wave for organic feel
    wave = 0.012 * (u**2) * math.sin(2.5 * math.pi * v)
    
    # Central vein depressed groove on upper surface
    groove = -0.018 * math.exp(- (u * 7.0)**2)
    
    return cup + arch + wave + groove

# --- 1. BUILD LEAF BLADE MESH ---
blade_mesh = bpy.data.meshes.new("LeafBladeMesh")
blade_obj = bpy.data.objects.new("LeafBlade", blade_mesh)
bpy.context.collection.objects.link(blade_obj)

bm = bmesh.new()

L_blade = 2.2
W_blade = 1.45
N_u = 24  # Width resolution
N_v = 40  # Length resolution

grid_verts = []

for j in range(N_v + 1):
    v_ratio = j / N_v
    y = v_ratio * L_blade
    w = get_blade_width(v_ratio, W_blade)
    
    row = []
    for i in range(N_u + 1):
        u_ratio = -1.0 + 2.0 * (i / N_u)
        x = u_ratio * (w / 2.0)
        z = get_surface_z(u_ratio, v_ratio, L_blade)
        
        vert = bm.verts.new((x, y, z))
        row.append(vert)
    grid_verts.append(row)

# Create quad faces for blade grid
for j in range(N_v):
    for i in range(N_u):
        v1 = grid_verts[j][i]
        v2 = grid_verts[j][i+1]
        v3 = grid_verts[j+1][i+1]
        v4 = grid_verts[j+1][i]
        bm.faces.new((v1, v2, v3, v4))

bm.to_mesh(blade_mesh)
bm.free()

# Add Solidify Modifier to blade for thin physical thickness
solid_mod = blade_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
solid_mod.thickness = 0.012
solid_mod.offset = -0.2

# --- 2. BUILD PETIOLE & MIDRIB (CENTRAL VEIN) ---
# Construct a smooth tapered tube running from petiole base through the blade centerline to the tip
curve_data = bpy.data.curves.new('MidribCurve', type='CURVE')
curve_data.dimensions = '3D'
curve_data.fill_mode = 'FULL'
curve_data.bevel_depth = 1.0  # Controlled via taper / radius per point

spline = curve_data.splines.new('BEZIER')

# Spine keypoints from petiole base (y < 0) through blade (0 <= y <= L_blade)
petiole_len = 0.65
num_spine_pts = 12

spline.bezier_points.add(num_spine_pts - 1)

for idx in range(num_spine_pts):
    t = idx / (num_spine_pts - 1)
    
    if t < 0.25:
        # Petiole section
        p_factor = t / 0.25  # 0 to 1
        y = -petiole_len * (1.0 - p_factor)
        x = 0.0
        # Petiole curves slightly downward and back up to base
        z = -0.12 * math.cos(p_factor * math.pi * 0.5) - 0.02
        radius = 0.038 - 0.008 * p_factor
    else:
        # Midrib inside leaf blade
        v_ratio = (t - 0.25) / 0.75  # 0 to 1
        y = v_ratio * L_blade
        x = 0.0
        z = get_surface_z(0.0, v_ratio, L_blade) - 0.005  # Positioned along bottom ridge
        radius = 0.030 * (1.0 - 0.85 * v_ratio)  # Taper towards tip

    pt = spline.bezier_points[idx]
    pt.co = Vector((x, y, z))
    pt.radius = radius
    pt.handle_left_type = 'AUTO'
    pt.handle_right_type = 'AUTO'

midrib_obj = bpy.data.objects.new("MidribPetiole", curve_data)
bpy.context.collection.objects.link(midrib_obj)

# --- 3. BUILD SECONDARY VEINS ---
vein_objects = []
num_vein_pairs = 7

for k in range(num_vein_pairs):
    v_start = 0.12 + 0.11 * k
    if v_start >= 0.88:
        break
        
    y_start = v_start * L_blade
    z_start = get_surface_z(0.0, v_start, L_blade) - 0.004
    
    # Generate left and right veins
    for side in [-1, 1]:
        vein_curve = bpy.data.curves.new(f'VeinCurve_{k}_{side}', type='CURVE')
        vein_curve.dimensions = '3D'
        vein_spline = vein_curve.splines.new('BEZIER')
        vein_spline.bezier_points.add(2)  # Total 3 points
        
        # Target end point near leaf margin further up the blade
        v_end = min(v_start + 0.12, 0.95)
        w_end = get_blade_width(v_end, W_blade) * 0.82
        
        x_end = side * (w_end / 2.0)
        y_end = v_end * L_blade
        z_end = get_surface_z(side * 0.82, v_end, L_blade) - 0.002
        
        # Mid control point for graceful outward curve
        x_mid = side * (w_end / 3.0)
        y_mid = (y_start + y_end) * 0.5 - 0.04
        z_mid = get_surface_z(side * 0.35, (v_start + v_end) * 0.5, L_blade) - 0.003

        pts = [(0.0, y_start, z_start), (x_mid, y_mid, z_mid), (x_end, y_end, z_end)]
        radii = [0.012 * (1.0 - 0.08 * k), 0.008 * (1.0 - 0.08 * k), 0.002]
        
        for p_i in range(3):
            b_pt = vein_spline.bezier_points[p_i]
            b_pt.co = Vector(pts[p_i])
            b_pt.radius = radii[p_i]
            b_pt.handle_left_type = 'AUTO'
            b_pt.handle_right_type = 'AUTO'
            
        v_obj = bpy.data.objects.new(f"SecondaryVein_{k}_{side}", vein_curve)
        bpy.context.collection.objects.link(v_obj)
        vein_objects.append(v_obj)

# --- 4. CONVERT ALL CURVES TO MESHES & COMBINE ---
bpy.ops.object.select_all(action='DESELECT')

# Convert curve objects to mesh
curve_objs = [midrib_obj] + vein_objects
for c_obj in curve_objs:
    c_obj.select_set(True)
    bpy.context.view_layer.objects.active = c_obj

bpy.ops.object.convert(target='MESH')

# Select blade and apply solidify modifier
blade_obj.select_set(True)
bpy.context.view_layer.objects.active = blade_obj
bpy.ops.object.modifier_apply(modifier="Solidify")

# Select all parts and join into single object
for obj in curve_objs + [blade_obj]:
    obj.select_set(True)

bpy.context.view_layer.objects.active = blade_obj
bpy.ops.object.join()

final_leaf = bpy.context.active_object
final_leaf.name = "Broad_Ovate_Leaf"

# --- 5. SMOOTHING AND FINAL SUBDIVISION ---
# Add Subdivision Surface for high fidelity organic smoothness
subsurf_mod = final_leaf.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf_mod.levels = 2
subsurf_mod.render_levels = 2

# Set shade smooth on all polygons
for poly in final_leaf.data.polygons:
    poly.use_smooth = True

# --- 6. ORIENTATION FOR THREE-QUARTER PRESENTATION ---
# Center origin near leaf center of mass and apply gentle tilt
leaf_mesh_data = final_leaf.data

# Center geometry around origin
bbox_center = 0.125 * sum((Vector(b) for b in final_leaf.bound_box), Vector())
for vert in leaf_mesh_data.vertices:
    vert.co -= Vector((0, L_blade * 0.45, 0))

# Orient for dynamic 3/4 perspective view
final_leaf.rotation_euler = (math.radians(20), math.radians(-15), math.radians(35))

# Unselect everything to leave scene clean
bpy.ops.object.select_all(action='DESELECT')
final_leaf.select_set(True)
bpy.context.view_layer.objects.active = final_leaf