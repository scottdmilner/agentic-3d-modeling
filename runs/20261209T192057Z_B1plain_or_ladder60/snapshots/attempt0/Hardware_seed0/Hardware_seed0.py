import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing scene objects
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# Material Setup: Dark Teal-Green Metallic
# ---------------------------------------------------------
mat = bpy.data.materials.new(name="DarkTealMetallic")
mat.use_nodes = True
nodes = mat.node_tree.nodes

# Clear default nodes to ensure clean setup
nodes.clear()

node_output = nodes.new(type='ShaderNodeOutputMaterial')
node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')

# Connect BSDF to Output
mat.node_tree.links.new(node_bsdf.outputs['Surface'], node_output.inputs['Surface'])

# Configure Dark Teal Metallic Finish
# Deep teal-green color tuple (R, G, B, A)
node_bsdf.inputs['Base Color'].default_value = (0.012, 0.11, 0.09, 1.0)
node_bsdf.inputs['Metallic'].default_value = 0.95
node_bsdf.inputs['Roughness'].default_value = 0.15

# ---------------------------------------------------------
# Mesh Generation
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("BathroomFixtureMesh")
obj = bpy.data.objects.new("BathroomFixture", mesh)
bpy.context.scene.collection.objects.link(obj)

bm = bmesh.new()

def create_lathe(bm, profile_points, segments=36):
    """Generates a rotational body along the Y-axis from (radius, y_position) tuples."""
    rings = []
    for r, y in profile_points:
        ring = []
        for i in range(segments):
            angle = 2.0 * math.pi * i / segments
            x = r * math.cos(angle)
            z = r * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        rings.append(ring)
    
    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for j in range(segments):
            nj = (j + 1) % segments
            bm.faces.new([r1[j], r2[j], r2[nj], r1[nj]])
            
    if profile_points[0][0] == 0.0:
        bmesh.ops.remove_doubles(bm, verts=rings[0], dist=0.0001)
    if profile_points[-1][0] == 0.0:
        bmesh.ops.remove_doubles(bm, verts=rings[-1], dist=0.0001)

# 1. Circular Wall-Mount Rosette & Extension Stem (along Y-axis)
# Profile defined as (Radius, Y-Distance from Wall)
rosette_profile = [
    (0.000, 0.000),      # Back wall center cap
    (0.038, 0.000),      # Flat wall mount contact rim
    (0.038, 0.005),      # Outer edge height
    (0.035, 0.009),      # Beveled outer step
    (0.033, 0.010),      # Decorative inset ring
    (0.018, 0.016),      # Slanted transition to collar
    (0.014, 0.020),      # Main collar radius
    (0.0135, 0.055),     # Extending neck stem
    (0.0160, 0.062),     # Flare outwards to meet central junction hub
]
create_lathe(bm, rosette_profile, segments=40)

# 2. Central Vertical Swivel Hub Block at Y = 0.065
hub_center = Vector((0.0, 0.065, 0.0))
hub_segments = 36

# Vertical profile of the central junction cylinder (Radius, Z-Position)
hub_profile = [
    (0.000, -0.026),
    (0.014, -0.026),
    (0.016, -0.024),
    (0.016, -0.002),
    (0.015, -0.001),     # Micro groove divider for dual-arm swivel look
    (0.015,  0.001),
    (0.016,  0.002),
    (0.016,  0.024),
    (0.014,  0.026),
    (0.000,  0.026),
]

hub_rings = []
for r, z in hub_profile:
    ring = []
    for i in range(hub_segments):
        angle = 2.0 * math.pi * i / hub_segments
        x = r * math.cos(angle)
        y = hub_center.y + r * math.sin(angle)
        v = bm.verts.new((x, y, z))
        ring.append(v)
    hub_rings.append(ring)

for i in range(len(hub_rings) - 1):
    r1 = hub_rings[i]
    r2 = hub_rings[i+1]
    for j in range(hub_segments):
        nj = (j + 1) % hub_segments
        bm.faces.new([r1[j], r2[j], r2[nj], r1[nj]])

bmesh.ops.remove_doubles(bm, verts=hub_rings[0], dist=0.0001)
bmesh.ops.remove_doubles(bm, verts=hub_rings[-1], dist=0.0001)

# 3. Two Protruding Cylindrical Horizontal Rods at Different Angles
def add_horizontal_rod(z_height, angle_degrees, arm_length, rod_radius, end_cap_radius):
    """Creates a horizontal cylindrical rod extending outward at a specified angle."""
    angle_rad = math.radians(angle_degrees)
    dir_vec = Vector((math.cos(angle_rad), math.sin(angle_rad), 0.0))
    perp_vec = Vector((-math.sin(angle_rad), math.cos(angle_rad), 0.0))
    
    start_pos = hub_center + Vector((0.0, 0.0, z_height)) + dir_vec * 0.012
    segments = 24
    
    # Rod longitudinal profile: (radius, distance along vector)
    rod_profile = [
        (rod_radius, 0.0),
        (rod_radius, arm_length - 0.010),
        (end_cap_radius, arm_length - 0.007),    # Decorative end stopper flange
        (end_cap_radius, arm_length - 0.003),
        (end_cap_radius - 0.002, arm_length),     # Smooth bevel tip
        (0.0, arm_length)                        # Closed center end cap
    ]
    
    rings = []
    for r, dist in rod_profile:
        center_pt = start_pos + dir_vec * dist
        ring = []
        for i in range(segments):
            a = 2.0 * math.pi * i / segments
            offset = (perp_vec * math.cos(a) + Vector((0.0, 0.0, 1.0)) * math.sin(a)) * r
            v = bm.verts.new(center_pt + offset)
            ring.append(v)
        rings.append(ring)
        
    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for j in range(segments):
            nj = (j + 1) % segments
            bm.faces.new([r1[j], r2[j], r2[nj], r1[nj]])
            
    bmesh.ops.remove_doubles(bm, verts=rings[-1], dist=0.0001)

# Upper Rod: angled forward at +12 degrees from horizontal axis
add_horizontal_rod(
    z_height=0.013, 
    angle_degrees=12.0, 
    arm_length=0.18, 
    rod_radius=0.007, 
    end_cap_radius=0.010
)

# Lower Rod: angled forward at +38 degrees (distinct different angle outward)
add_horizontal_rod(
    z_height=-0.013, 
    angle_degrees=38.0, 
    arm_length=0.18, 
    rod_radius=0.007, 
    end_cap_radius=0.010
)

# 4. Small Mounting Hardware Detail: Underbody Set-Screw Hole
screw_center = Vector((0.0, 0.022, -0.014))
screw_rings = []
for r, y_off in [(0.0025, 0.0), (0.0025, -0.0015), (0.0, -0.0015)]:
    ring = []
    for i in range(6):
        a = 2.0 * math.pi * i / 6
        x = screw_center.x + r * math.cos(a)
        z = screw_center.z + r * math.sin(a)
        v = bm.verts.new((x, screw_center.y + y_off, z))
        ring.append(v)
    screw_rings.append(ring)

for j in range(6):
    nj = (j + 1) % 6
    bm.faces.new([screw_rings[0][j], screw_rings[0][nj], screw_rings[1][nj], screw_rings[1][j]])
bmesh.ops.remove_doubles(bm, verts=screw_rings[2], dist=0.0001)

# ---------------------------------------------------------
# Finalize Mesh and Object Properties
# ---------------------------------------------------------
bm.to_mesh(mesh)
bm.free()

mesh.calc_normals()

# Assign material to object
obj.data.materials.append(mat)

# Smooth shading across all faces
for poly in mesh.polygons:
    poly.use_smooth = True

# Add subtle Bevel modifier to produce crisp metallic edge highlights
bevel_mod = obj.modifiers.new(name="Bevel", type='BEVEL')
bevel_mod.width = 0.0005
bevel_mod.segments = 2
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(35)
