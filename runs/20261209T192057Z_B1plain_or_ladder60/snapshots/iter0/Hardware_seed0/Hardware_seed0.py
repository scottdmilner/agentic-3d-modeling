import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing scene objects completely
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# Material Setup: Dark Teal-Green Metallic
# ---------------------------------------------------------
mat = bpy.data.materials.new(name="DarkTealMetallic")
mat.use_nodes = True
nodes = mat.node_tree.nodes

# Retrieve default Principled BSDF node
bsdf = nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs["Base Color"].default_value = (0.012, 0.11, 0.09, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.95
    bsdf.inputs["Roughness"].default_value = 0.15

# ---------------------------------------------------------
# Mesh Generation with BMesh
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("BathroomFixtureMesh")
obj = bpy.data.objects.new("BathroomFixture", mesh)
bpy.context.scene.collection.objects.link(obj)

bm = bmesh.new()

def create_lathe_y(bm, profile, segments=48):
    """Generates rotational body along the Y-axis from (radius, y_position) tuples."""
    rings = []
    for r, y in profile:
        ring = []
        if r == 0.0:
            v = bm.verts.new((0.0, y, 0.0))
            ring = [v] * segments
        else:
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
        r1_is_pt = (profile[i][0] == 0.0)
        r2_is_pt = (profile[i+1][0] == 0.0)

        if r1_is_pt and r2_is_pt:
            continue
        elif r1_is_pt:
            v_center = r1[0]
            for j in range(segments):
                nj = (j + 1) % segments
                bm.faces.new([v_center, r2[nj], r2[j]])
        elif r2_is_pt:
            v_center = r2[0]
            for j in range(segments):
                nj = (j + 1) % segments
                bm.faces.new([r1[j], r1[nj], v_center])
        else:
            for j in range(segments):
                nj = (j + 1) % segments
                bm.faces.new([r1[j], r2[j], r2[nj], r1[nj]])

def create_lathe_z(bm, profile, center_y, segments=48):
    """Generates vertical rotational body along the Z-axis centered at Y=center_y."""
    rings = []
    for r, z in profile:
        ring = []
        if r == 0.0:
            v = bm.verts.new((0.0, center_y, z))
            ring = [v] * segments
        else:
            for i in range(segments):
                angle = 2.0 * math.pi * i / segments
                x = r * math.cos(angle)
                y = center_y + r * math.sin(angle)
                v = bm.verts.new((x, y, z))
                ring.append(v)
        rings.append(ring)

    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        r1_is_pt = (profile[i][0] == 0.0)
        r2_is_pt = (profile[i+1][0] == 0.0)

        if r1_is_pt and r2_is_pt:
            continue
        elif r1_is_pt:
            v_center = r1[0]
            for j in range(segments):
                nj = (j + 1) % segments
                bm.faces.new([v_center, r2[nj], r2[j]])
        elif r2_is_pt:
            v_center = r2[0]
            for j in range(segments):
                nj = (j + 1) % segments
                bm.faces.new([r1[j], r1[nj], v_center])
        else:
            for j in range(segments):
                nj = (j + 1) % segments
                bm.faces.new([r1[j], r2[j], r2[nj], r1[nj]])

def add_angled_rod(bm, start_center, angle_deg, length, radius, segments=24):
    """Generates a horizontal cylindrical rod extending outward at angle_deg in X-Y plane."""
    angle_rad = math.radians(angle_deg)
    dir_v = Vector((math.cos(angle_rad), math.sin(angle_rad), 0.0))
    perp_v = Vector((-math.sin(angle_rad), math.cos(angle_rad), 0.0))
    up_v = Vector((0.0, 0.0, 1.0))

    rod_profile = [
        (radius, 0.0),
        (radius, length - 0.014),
        (radius * 1.35, length - 0.010),
        (radius * 1.35, length - 0.005),
        (radius * 0.9, length - 0.002),
        (0.0, length)
    ]

    rings = []
    for r, dist in rod_profile:
        center_pt = start_center + dir_v * dist
        ring = []
        if r == 0.0:
            v = bm.verts.new(center_pt)
            ring = [v] * segments
        else:
            for i in range(segments):
                a = 2.0 * math.pi * i / segments
                offset = perp_v * (r * math.cos(a)) + up_v * (r * math.sin(a))
                v = bm.verts.new(center_pt + offset)
                ring.append(v)
        rings.append(ring)

    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        r1_is_pt = (rod_profile[i][0] == 0.0)
        r2_is_pt = (rod_profile[i+1][0] == 0.0)

        if r1_is_pt and r2_is_pt:
            continue
        elif r1_is_pt:
            v_center = r1[0]
            for j in range(segments):
                nj = (j + 1) % segments
                bm.faces.new([v_center, r2[nj], r2[j]])
        elif r2_is_pt:
            v_center = r2[0]
            for j in range(segments):
                nj = (j + 1) % segments
                bm.faces.new([r1[j], r1[nj], v_center])
        else:
            for j in range(segments):
                nj = (j + 1) % segments
                bm.faces.new([r1[j], r2[j], r2[nj], r1[nj]])

# 1. Circular Wall-Mount Rosette & Extension Stem
rosette_profile = [
    (0.000, 0.000),      # Back plate wall contact center
    (0.036, 0.000),      # Wall contact outer rim radius
    (0.036, 0.004),      # Lip thickness
    (0.033, 0.007),      # Outer bevel step
    (0.031, 0.008),      # Decorative inset step
    (0.027, 0.012),      # Slanted collar transition
    (0.015, 0.018),      # Extension stem base
    (0.013, 0.055),      # Forward neck stem cylinder
    (0.016, 0.063),      # Flared junction connector
]
create_lathe_y(bm, rosette_profile, segments=48)

# 2. Central Vertical Junction Block / Swivel Hub
hub_y = 0.065
hub_profile = [
    (0.000, -0.032),
    (0.012, -0.032),
    (0.015, -0.029),
    (0.015, -0.002),
    (0.014, -0.001),     # Micro division seam line
    (0.014,  0.001),
    (0.015,  0.002),
    (0.015,  0.029),
    (0.012,  0.032),
    (0.000,  0.032),
]
create_lathe_z(bm, hub_profile, center_y=hub_y, segments=48)

# 3. Two Protruding Cylindrical Horizontal Rods at Different Angles
# Upper Rod: extends forward-right at +15 degrees angle
add_angled_rod(
    bm,
    start_center=Vector((0.0, hub_y, 0.016)),
    angle_deg=15.0,
    length=0.20,
    radius=0.007,
    segments=24
)

# Lower Rod: extends forward-right at +55 degrees angle (distinct angle spread)
add_angled_rod(
    bm,
    start_center=Vector((0.0, hub_y, -0.016)),
    angle_deg=55.0,
    length=0.20,
    radius=0.007,
    segments=24
)

# 4. Small Mounting Hardware Detail: Underbody Set-Screw Recess
screw_center = Vector((0.0, 0.025, -0.0135))
screw_rings = []
for r, y_off in [(0.0025, 0.0), (0.0025, -0.0015), (0.0, -0.0015)]:
    ring = []
    if r == 0.0:
        v = bm.verts.new((screw_center.x, screw_center.y + y_off, screw_center.z))
        ring = [v] * 6
    else:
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
    bm.faces.new([screw_rings[1][j], screw_rings[1][nj], screw_rings[2][0]])

# ---------------------------------------------------------
# Finalize Mesh & Materials
# ---------------------------------------------------------
bm.to_mesh(mesh)
bm.free()

# Set smooth shading on faces
for poly in mesh.polygons:
    poly.use_smooth = True

mesh.update()

# Assign dark teal-green metallic material
obj.data.materials.append(mat)

# Add subtle Bevel modifier for sharp metallic specular edge highlights
bevel_mod = obj.modifiers.new(name="Bevel", type='BEVEL')
bevel_mod.width = 0.0005
bevel_mod.segments = 2
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(35)