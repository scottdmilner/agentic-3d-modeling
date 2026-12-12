import bpy
import bmesh
import math

# Clear existing scene objects, meshes, and materials
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

# Define 2D rotational profile (Radius r, Height z) in meters
# Continuous closed profile starting from center top, going along upper floor,
# up the incline, along the raised rim, rounding the outer edge lip, returning
# along the underside, forming the foot ring base, and closing at center bottom.
profile = [
    # Top Surface - Central shallow well floor
    (0.0000, 0.0060),
    (0.0350, 0.0060),
    (0.0700, 0.0065),
    
    # Well to Rim Incline
    (0.0780, 0.0078),
    (0.0880, 0.0115),
    (0.0980, 0.0165),
    
    # Raised Rim Border
    (0.1100, 0.0210),
    (0.1250, 0.0250),
    (0.1370, 0.0272),
    
    # Outer Edge Lip Curve
    (0.1400, 0.0262),
    (0.1408, 0.0240),
    (0.1395, 0.0218),
    
    # Underside Rim Contour
    (0.1340, 0.0200),
    (0.1180, 0.0165),
    (0.1000, 0.0125),
    (0.0880, 0.0085),
    
    # Protruding Foot Ring Base (drops to Z=0 contact plane)
    (0.0840, 0.0035),
    (0.0820, 0.0000),  # Foot ring outer contact edge
    (0.0760, 0.0000),  # Foot ring inner contact edge
    (0.0740, 0.0035),
    
    # Center Underside Base Floor
    (0.0700, 0.0048),
    (0.0350, 0.0048),
    (0.0000, 0.0048)
]

num_segments = 64
mesh = bpy.data.meshes.new("DinnerPlateMesh")
plate_obj = bpy.data.objects.new("DinnerPlate", mesh)
bpy.context.collection.objects.link(plate_obj)

bm = bmesh.new()

# Create vertices arranged in concentric rings around Z axis
ring_verts = []
for r, z in profile:
    if r == 0.0:
        # Pole vertex at center
        v = bm.verts.new((0.0, 0.0, z))
        ring_verts.append([v])
    else:
        ring = []
        for s in range(num_segments):
            angle = 2.0 * math.pi * s / num_segments
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        ring_verts.append(ring)

# Connect rings with faces ensuring consistent outward normal orientation
for i in range(len(profile) - 1):
    r_curr = ring_verts[i]
    r_next = ring_verts[i + 1]
    
    if len(r_curr) == 1:
        # Top center triangle fan
        v_center = r_curr[0]
        for s in range(num_segments):
            s_next = (s + 1) % num_segments
            bm.faces.new((v_center, r_next[s], r_next[s_next]))
            
    elif len(r_next) == 1:
        # Bottom center triangle fan
        v_center = r_next[0]
        for s in range(num_segments):
            s_next = (s + 1) % num_segments
            bm.faces.new((r_curr[s], v_center, r_curr[s_next]))
            
    else:
        # Quad ring between adjacent profile points
        for s in range(num_segments):
            s_next = (s + 1) % num_segments
            bm.faces.new((r_curr[s], r_next[s], r_next[s_next], r_curr[s_next]))

bm.to_mesh(mesh)
bm.free()

# Set smooth shading for all faces
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Subdivision Surface Modifier for smooth ceramic curvature
subsurf = plate_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Create dark navy-blue ceramic material
mat = bpy.data.materials.new(name="DarkNavyCeramic")
mat.use_nodes = True
nodes = mat.node_tree.nodes
principled = nodes.get("Principled BSDF")
if principled:
    if "Base Color" in principled.inputs:
        principled.inputs["Base Color"].default_value = (0.012, 0.032, 0.095, 1.0)
    if "Roughness" in principled.inputs:
        principled.inputs["Roughness"].default_value = 0.18

plate_obj.data.materials.append(mat)

# Make object active and selected
bpy.context.view_layer.objects.active = plate_obj
plate_obj.select_set(True)