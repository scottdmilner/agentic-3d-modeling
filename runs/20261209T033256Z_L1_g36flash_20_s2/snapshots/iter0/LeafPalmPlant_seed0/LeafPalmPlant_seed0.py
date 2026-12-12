import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear all existing objects in the scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

# ---------------------------------------------------------
# 1. PARAMETERS & CONFIGURATION
# ---------------------------------------------------------
num_segments = 28               # Number of palm leaf segments/folds
u_count = num_segments * 2 + 1  # Alternating peaks and valleys
v_count = 24                    # Radial subdivisions along each segment

fan_angle = math.radians(210)   # Total angular spread of the palmate blade
start_angle = -fan_angle / 2.0

r_inner = 0.06                  # Attachment radius at hastula
r_outer_base = 1.35             # Maximum length of central segments

stem_length = 1.6               # Petiole stem length
stem_subdivs = 32
stem_radial_pts = 14

# ---------------------------------------------------------
# 2. BUILD PALM BLADE MESH
# ---------------------------------------------------------
mesh_blade = bpy.data.meshes.new("PalmBladeMesh")
obj_blade = bpy.data.objects.new("PalmBlade", mesh_blade)
bpy.context.scene.collection.objects.link(obj_blade)

bm_blade = bmesh.new()
grid_verts = []

for u in range(u_count):
    u_frac = u / (u_count - 1)
    angle = start_angle + u_frac * fan_angle
    
    # Segment profile shape envelope (longer in center, shorter towards outer sides)
    center_factor = math.cos((u_frac - 0.5) * math.pi)
    length_factor = 0.52 + 0.48 * (center_factor ** 0.65)
    
    # Alternating fold structure (Peaks vs Valleys)
    is_peak = (u % 2 == 0)
    tip_extension = 1.14 if is_peak else 0.86  # Jagged radiating tips
    
    row = []
    for v in range(v_count):
        v_frac = v / (v_count - 1)
        
        # Calculate radius for current vertex
        r_max = r_outer_base * length_factor
        if v == v_count - 1:
            r_max *= tip_extension
        
        r = r_inner + (r_max - r_inner) * (v_frac ** 0.92)
        
        # Base polar-to-Cartesian position
        x = r * math.sin(angle)
        y = r * math.cos(angle)
        z = 0.0
        
        # Fold height (accordion displacement perpendicular to blade plane)
        fold_sign = 1.0 if is_peak else -1.0
        fold_amp = 0.085 * (v_frac ** 0.75) * (0.3 + 0.7 * center_factor)
        z += fold_sign * fold_amp
        
        # Overall blade cupping (transverse curvature)
        cupping = -0.14 * math.sin(u_frac * math.pi) * (v_frac ** 1.2)
        z += cupping
        
        # Natural droop along the length of outer segments
        droop = -0.38 * (v_frac ** 2.2) * (0.55 + 0.45 * center_factor)
        y_shift = -0.18 * (v_frac ** 2.0)
        z += droop
        y += y_shift
        
        vert = bm_blade.verts.new((x, y, z))
        row.append(vert)
        
    grid_verts.append(row)

# Create quad faces across the radial grid
for u in range(u_count - 1):
    for v in range(v_count - 1):
        v1 = grid_verts[u][v]
        v2 = grid_verts[u+1][v]
        v3 = grid_verts[u+1][v+1]
        v4 = grid_verts[u][v+1]
        bm_blade.faces.new((v1, v2, v3, v4))

bm_blade.to_mesh(mesh_blade)
bm_blade.free()

# Add subtle thickness to the blade
mod_sol = obj_blade.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_sol.thickness = 0.0035
mod_sol.offset = 0.0

# ---------------------------------------------------------
# 3. BUILD PETIOLE STEM MESH
# ---------------------------------------------------------
mesh_stem = bpy.data.meshes.new("PalmStemMesh")
obj_stem = bpy.data.objects.new("PalmStem", mesh_stem)
bpy.context.scene.collection.objects.link(obj_stem)

bm_stem = bmesh.new()

# Define stem centerline path (gently curved upright to base)
stem_rings = []
for i in range(stem_subdivs):
    t = i / (stem_subdivs - 1)
    
    # Position along curve (from top blade attachment down to base)
    sy = 0.05 - (stem_length * 0.42) * (t ** 1.1)
    sz = 0.01 - stem_length * t + 0.12 * math.sin(t * math.pi)
    sx = 0.0
    center = Vector((sx, sy, sz))
    
    # Calculate local orientation frame along curve path
    if i < stem_subdivs - 1:
        t_next = (i + 1) / (stem_subdivs - 1)
        next_center = Vector((0.0, 0.05 - (stem_length * 0.42) * (t_next ** 1.1), 0.01 - stem_length * t_next + 0.12 * math.sin(t_next * math.pi)))
        tangent = (next_center - center).normalized()
    else:
        tangent = Vector((0.0, -0.42, -1.0)).normalized()
        
    normal = Vector((1.0, 0.0, 0.0))
    binormal = tangent.cross(normal).normalized()
    normal = binormal.cross(tangent).normalized()
    
    # Cross-section radii with gentle bottom-to-top taper
    rx = 0.028 * (1.0 - 0.35 * (1.0 - t))
    ry = 0.038 * (1.0 - 0.35 * (1.0 - t))
    
    # Generate profiled cross-section ring (convex rounded bottom, flattened top)
    ring_verts = []
    for r in range(stem_radial_pts):
        ang = 2.0 * math.pi * r / stem_radial_pts
        cos_a = math.cos(ang)
        sin_a = math.sin(ang)
        
        # D-shape cross-section adjustment
        local_x = rx * sin_a
        local_y = ry * cos_a
        if local_y > 0:
            local_y *= 0.55  # Flatten upper surface
            
        pt = center + normal * local_x + binormal * local_y
        vert = bm_stem.verts.new(pt)
        ring_verts.append(vert)
        
    stem_rings.append(ring_verts)

# Connect stem rings with quad faces
for i in range(stem_subdivs - 1):
    r1 = stem_rings[i]
    r2 = stem_rings[i+1]
    for r in range(stem_radial_pts):
        r_next = (r + 1) % stem_radial_pts
        v1 = r1[r]
        v2 = r1[r_next]
        v3 = r2[r_next]
        v4 = r2[r]
        bm_stem.faces.new((v1, v2, v3, v4))

# Cap the bottom end of stem
bm_stem.faces.new(reversed(stem_rings[-1]))

bm_stem.to_mesh(mesh_stem)
bm_stem.free()

# ---------------------------------------------------------
# 4. BUILD HASTULA (CENTRAL STEM-BLADE JUNCTION FLANGE)
# ---------------------------------------------------------
mesh_hastula = bpy.data.meshes.new("HastulaMesh")
obj_hastula = bpy.data.objects.new("Hastula", mesh_hastula)
bpy.context.scene.collection.objects.link(obj_hastula)

bm_hast = bmesh.new()

# Spearhead/triangular boss geometry
hast_pts = [
    Vector((0.0, 0.16, 0.035)),     # Tip extending into leaf
    Vector((-0.045, 0.05, 0.015)),   # Left corner
    Vector((0.045, 0.05, 0.015)),    # Right corner
    Vector((0.0, 0.02, 0.04)),      # Top central crest
    Vector((0.0, 0.04, -0.02)),     # Bottom center
]

h_verts = [bm_hast.verts.new(p) for p in hast_pts]

# Triangular faces for top hastula shield
bm_hast.faces.new((h_verts[0], h_verts[1], h_verts[3]))
bm_hast.faces.new((h_verts[0], h_verts[3], h_verts[2]))
bm_hast.faces.new((h_verts[1], h_verts[2], h_verts[3]))
# Bottom attachment face
bm_hast.faces.new((h_verts[0], h_verts[2], h_verts[4]))
bm_hast.faces.new((h_verts[0], h_verts[4], h_verts[1]))
bm_hast.faces.new((h_verts[1], h_verts[4], h_verts[2]))

bm_hast.to_mesh(mesh_hastula)
bm_hast.free()

# ---------------------------------------------------------
# 5. CONSOLIDATE AND SHADE OBJECT
# ---------------------------------------------------------
# Apply modifier on blade prior to joining
depsgraph = bpy.context.evaluated_depsgraph_get()
obj_blade_eval = obj_blade.evaluated_get(depsgraph)
mesh_from_eval = bpy.data.meshes.new_from_object(obj_blade_eval)
obj_blade.modifiers.clear()
obj_blade.data = mesh_from_eval

# Select objects to join into a single mesh model
for o in [obj_blade, obj_stem, obj_hastula]:
    o.select_set(True)

bpy.context.view_layer.objects.active = obj_blade
bpy.ops.object.join()

final_obj = bpy.context.active_object
final_obj.name = "Fan_Palm_Leaf"

# Smooth shading across the joined geometry
for poly in final_obj.data.polygons:
    poly.use_smooth = True

# Center orientation for clean perspective viewing
final_obj.location = (0.0, 0.0, 0.5)
final_obj.rotation_euler = (math.radians(15), math.radians(-5), math.radians(10))

# Deselect all for clean final scene state
bpy.ops.object.select_all(action='DESELECT')
final_obj.select_set(True)
