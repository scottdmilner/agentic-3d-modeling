import bpy
import bmesh
import math
import random
from mathutils import Vector, Quaternion, Matrix

# -----------------------------------------------------------------------------
# Scene Cleanup
# -----------------------------------------------------------------------------
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for m in bpy.data.meshes:
    bpy.data.meshes.remove(m)
for c in bpy.data.curves:
    bpy.data.curves.remove(c)

bpy.context.scene.cursor.location = (0, 0, 0)

# -----------------------------------------------------------------------------
# Dead Tree Generator (Procedural Branching + Knobby Joints + Bark Deformation)
# -----------------------------------------------------------------------------
random.seed(101)

# Storage for curve splines data: list of lists of (position_vec, radius_float)
splines_data = []

def add_branch_spline(pts):
    """Stores a list of (Vector, radius) points representing a spline."""
    if len(pts) >= 2:
        splines_data.append(pts)

def get_perpendicular(v):
    """Returns a unit vector perpendicular to input vector v."""
    v_norm = v.normalized()
    if abs(v_norm.z) < 0.9:
        perp = v_norm.cross(Vector((0, 0, 1)))
    else:
        perp = v_norm.cross(Vector((1, 0, 0)))
    return perp.normalized()

def grow_branch(start_pos, start_dir, start_radius, depth=0, max_depth=3):
    """Recursively generates gnarled branches with knobby joints at split points."""
    num_segs = random.randint(5, 8) if depth < 2 else random.randint(3, 6)
    seg_length = (1.2 / (depth + 1.2)) * random.uniform(0.7, 1.2)
    
    current_pos = start_pos.copy()
    current_dir = start_dir.normalized()
    current_radius = start_radius

    # Target end radius for this branch segment
    radius_taper = random.uniform(0.55, 0.72)
    end_radius = max(0.008, start_radius * radius_taper)

    pts = [(current_pos.copy(), current_radius)]
    
    for i in range(num_segs):
        t = (i + 1) / num_segs
        # Gnarled path perturbation (dead tree crooked angles)
        perp = get_perpendicular(current_dir)
        rot_axis = Quaternion(current_dir, random.uniform(0, 2 * math.pi)) @ perp
        bend_angle = math.radians(random.uniform(8, 22) * (1.0 + depth * 0.3))
        rot_q = Quaternion(rot_axis, bend_angle)
        
        current_dir = (rot_q @ current_dir).normalized()
        current_pos += current_dir * seg_length
        
        # Calculate interpolated radius
        r = start_radius * (1.0 - t) + end_radius * t
        
        # Occasional knobby bulge mid-branch (scarring / knot)
        if random.random() < 0.25 and 0 < i < num_segs - 1:
            r *= random.uniform(1.25, 1.45)
            
        current_radius = r
        pts.append((current_pos.copy(), current_radius))

    add_branch_spline(pts)

    # Branching logic
    if depth < max_depth:
        # Number of children at split point
        num_children = random.randint(2, 3) if depth < 2 else random.randint(1, 2)
        
        # Knobby joint knot at split point: enlarge last point of parent
        pts[-1] = (pts[-1][0], pts[-1][1] * random.uniform(1.3, 1.5))
        
        # Split point position & base child radius
        split_pos = pts[-1][0].copy()
        child_base_radius = current_radius * random.uniform(0.65, 0.8)

        # Spread angles for children
        for c in range(num_children):
            perp_child = get_perpendicular(current_dir)
            angle_offset = (2.0 * math.pi / num_children) * c + random.uniform(-0.4, 0.4)
            rot_around_parent = Quaternion(current_dir, angle_offset)
            branch_out_axis = rot_around_parent @ perp_child
            
            divergence_angle = math.radians(random.uniform(28, 55))
            child_dir = Quaternion(branch_out_axis, divergence_angle) @ current_dir
            
            # Recurse
            grow_branch(split_pos, child_dir, child_base_radius, depth + 1, max_depth)

# -----------------------------------------------------------------------------
# 1. Main Trunk Generation
# -----------------------------------------------------------------------------
trunk_segs = 12
trunk_height = 3.2
trunk_start_r = 0.48
trunk_end_r = 0.22

trunk_pts = []
curr_pos = Vector((0, 0, 0))
curr_dir = Vector((0, 0, 1))

for i in range(trunk_segs + 1):
    t = i / trunk_segs
    z = t * trunk_height
    
    # Slight gnarled trunk curvature
    offset_x = math.sin(t * math.pi * 1.5) * 0.18 + math.sin(t * 7.0) * 0.04
    offset_y = math.cos(t * math.pi * 1.2) * 0.14 + math.cos(t * 5.0) * 0.03
    
    pos = Vector((offset_x, offset_y, z))
    
    # Tapering + Flaring base
    r = trunk_start_r * (1.0 - t) + trunk_end_r * t
    if t < 0.15:
        # Base widening at ground level
        flare = (1.0 - (t / 0.15))**2 * 0.35
        r += flare
        
    # Knobby knot on trunk
    if i in (4, 8):
        r *= 1.3
        
    trunk_pts.append((pos, r))

add_branch_spline(trunk_pts)

# -----------------------------------------------------------------------------
# 2. Base Root Flares (Anchor Roots into Ground)
# -----------------------------------------------------------------------------
num_roots = 7
for r_idx in range(num_roots):
    angle = (2.0 * math.pi / num_roots) * r_idx + random.uniform(-0.2, 0.2)
    root_dir = Vector((math.cos(angle), math.sin(angle), -0.3)).normalized()
    root_start = Vector((math.cos(angle) * 0.25, math.sin(angle) * 0.25, 0.4))
    
    root_pts = []
    r_pos = root_start.copy()
    r_radius = 0.22
    
    for r_step in range(5):
        rt = r_step / 4.0
        root_pts.append((r_pos.copy(), r_radius * (1.0 - rt * 0.75)))
        r_pos += root_dir * random.uniform(0.18, 0.28)
        r_pos.z = max(0.0, r_pos.z - 0.08) # flatten near ground
        
    add_branch_spline(root_pts)

# -----------------------------------------------------------------------------
# 3. Primary Limbs & Twigs Network
# -----------------------------------------------------------------------------
# Split main trunk top into major scaffolding branches
trunk_top_pos = trunk_pts[-1][0]
trunk_top_r = trunk_pts[-1][1] * 1.35 # Knobby joint top

num_main_limbs = 4
for m in range(num_main_limbs):
    limb_angle = (2.0 * math.pi / num_main_limbs) * m + random.uniform(-0.3, 0.3)
    limb_dir = Vector((
        math.cos(limb_angle) * random.uniform(0.7, 1.0),
        math.sin(limb_angle) * random.uniform(0.7, 1.0),
        random.uniform(0.5, 0.85)
    )).normalized()
    
    grow_branch(trunk_top_pos, limb_dir, trunk_top_r * 0.65, depth=0, max_depth=3)

# Additional lower side-branches off trunk for sparse dead look
for side_z in [1.5, 2.2]:
    side_angle = random.uniform(0, 2 * math.pi)
    side_dir = Vector((math.cos(side_angle), math.sin(side_angle), random.uniform(0.2, 0.6))).normalized()
    side_pos = Vector((math.sin(side_z) * 0.1, math.cos(side_z) * 0.1, side_z))
    grow_branch(side_pos, side_dir, 0.14, depth=1, max_depth=3)

# -----------------------------------------------------------------------------
# 4. Construct Curve Object and Generate Mesh
# -----------------------------------------------------------------------------
curve_data = bpy.data.curves.new('DeadTreeCurve', type='CURVE')
curve_data.dimensions = '3D'
curve_data.fill_mode = 'FULL'
curve_data.bevel_depth = 1.0  # Scales with point.radius
curve_data.bevel_resolution = 5 # 10-sided cylinder per branch cross section

for spline_pts in splines_data:
    spline = curve_data.splines.new('POLY')
    spline.points.add(len(spline_pts) - 1)
    for idx, (p_co, p_r) in enumerate(spline_pts):
        spline.points[idx].co = (p_co.x, p_co.y, p_co.z, 1.0)
        spline.points[idx].radius = p_r

tree_obj = bpy.data.objects.new('Dead_Tree', curve_data)
bpy.context.collection.objects.link(tree_obj)

# Convert curve to mesh geometry
bpy.context.view_layer.objects.active = tree_obj
tree_obj.select_set(True)
bpy.ops.object.convert(target='MESH')

# -----------------------------------------------------------------------------
# 5. BMesh Post-Processing (Bark Grooves, Knobby Relief & Welding)
# -----------------------------------------------------------------------------
bm = bmesh.new()
bm.from_mesh(tree_obj.data)

# Weld overlapping branch joints
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.002)

# Procedural Bark & Knobby Surface Displacement
for v in bm.verts:
    pos = v.co
    height = pos.z
    dist_xy = math.sqrt(pos.x**2 + pos.y**2)
    angle = math.atan2(pos.y, pos.x)
    
    # Scale displacement down on fine twigs so they don't distort into spikeballs
    scale_factor = min(1.0, dist_xy * 2.5 + height * 0.2)
    
    # Longitudinal bark ridges
    bark_ridge = math.sin(angle * 12.0 + height * 4.0) * 0.012 * scale_factor
    
    # Weathered gnarled noise
    gnarl_noise = (
        math.sin(pos.x * 8.0 + pos.z * 5.0) *
        math.cos(pos.y * 8.0 - pos.z * 3.0)
    ) * 0.015 * scale_factor
    
    # Heavy root flaring grooves at Z ~ 0
    root_groove = 0.0
    if height < 0.8:
        flare_t = 1.0 - (height / 0.8)
        root_groove = (math.sin(angle * 7.0)**2) * 0.06 * flare_t
        
    # Total displacement along vertex normal
    disp = bark_ridge + gnarl_noise + root_groove
    v.co += v.normal * disp

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(tree_obj.data)
bm.free()

# -----------------------------------------------------------------------------
# 6. Smooth Shading & Subdivision Surface Modifier
# -----------------------------------------------------------------------------
# Per-face smooth shading
for f in tree_obj.data.polygons:
    f.use_smooth = True

# Add Subdivision Surface modifier for clean gnarled silhouette
subsurf = tree_obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 2

# Final mesh update
tree_obj.data.update()
