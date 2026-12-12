import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing objects in scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# Create dark teal-green glossy metallic material
mat = bpy.data.materials.new(name="DarkTealMetallic")
mat.use_nodes = True
nodes = mat.node_tree.nodes
nodes.clear()

output_node = nodes.new(type='ShaderNodeOutputMaterial')
bsdf_node = nodes.new(type='ShaderNodeBsdfPrincipled')

# Set dark teal metallic color and smooth glossy finish
bsdf_node.inputs['Base Color'].default_value = (0.012, 0.110, 0.085, 1.0)
bsdf_node.inputs['Metallic'].default_value = 0.95
bsdf_node.inputs['Roughness'].default_value = 0.12

mat.node_tree.links.new(bsdf_node.outputs['BSDF'], output_node.inputs['Surface'])

# Create mesh and object
mesh = bpy.data.meshes.new("ToiletPaperHolderMesh")
obj = bpy.data.objects.new("ToiletPaperHolder", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

def add_open_lathe(bm, profile, segments=48, axis='Y', offset=Vector((0, 0, 0))):
    """Generates a surface of revolution from a 2D profile list of (radius, position)."""
    rings = []
    for r, pos in profile:
        ring = []
        if r == 0.0:
            if axis == 'Y':
                v = bm.verts.new(offset + Vector((0, pos, 0)))
            else:
                v = bm.verts.new(offset + Vector((0, 0, pos)))
            ring.append(v)
        else:
            for i in range(segments):
                ang = 2 * math.pi * i / segments
                ca, sa = math.cos(ang), math.sin(ang)
                if axis == 'Y':
                    pt = Vector((r * ca, pos, r * sa))
                else:
                    pt = Vector((r * ca, r * sa, pos))
                v = bm.verts.new(offset + pt)
                ring.append(v)
        rings.append(ring)

    for idx in range(len(rings) - 1):
        r1, r2 = rings[idx], rings[idx + 1]
        if len(r1) == 1:
            cv = r1[0]
            for i in range(segments):
                i_next = (i + 1) % segments
                bm.faces.new([cv, r2[i], r2[i_next]])
        elif len(r2) == 1:
            cv = r2[0]
            for i in range(segments):
                i_next = (i + 1) % segments
                bm.faces.new([cv, r2[i_next], r2[i]])
        else:
            for i in range(segments):
                i_next = (i + 1) % segments
                bm.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])

def add_ring_lathe(bm, profile_loop, segments=36, offset=Vector((0, 0, 0))):
    """Generates a solid ring/collar by spinning a closed profile loop around the local Z axis."""
    n_pts = len(profile_loop)
    grid = []
    for r, z in profile_loop:
        ring = []
        for i in range(segments):
            ang = 2 * math.pi * i / segments
            v = bm.verts.new(offset + Vector((r * math.cos(ang), r * math.sin(ang), z)))
            ring.append(v)
        grid.append(ring)

    for p in range(n_pts):
        p_next = (p + 1) % n_pts
        r1, r2 = grid[p], grid[p_next]
        for s in range(segments):
            s_next = (s + 1) % segments
            bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])

def add_tube_polyline(bm, points, radius=0.0085, sides=24):
    """Sweeps a cylinder tube along a 3D polyline path."""
    if len(points) < 2:
        return []
    
    rings = []
    for i, pt in enumerate(points):
        if i == 0:
            tangent = (points[1] - points[0]).normalized()
        elif i == len(points) - 1:
            tangent = (points[-1] - points[-2]).normalized()
        else:
            t1 = (points[i] - points[i-1]).normalized()
            t2 = (points[i+1] - points[i]).normalized()
            tangent = (t1 + t2).normalized()

        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.9:
            up = Vector((1, 0, 0))
        norm = tangent.cross(up).normalized()
        binorm = tangent.cross(norm).normalized()

        ring = []
        for s in range(sides):
            ang = 2 * math.pi * s / sides
            vec = (norm * math.cos(ang) + binorm * math.sin(ang)) * radius
            v = bm.verts.new(pt + vec)
            ring.append(v)
        rings.append(ring)

    for i in range(len(rings) - 1):
        r1, r2 = rings[i], rings[i + 1]
        for s in range(sides):
            s_next = (s + 1) % sides
            bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])

    return rings[-1]

# 1. Circular Wall-Mount Rosette & Extension Neck
rosette_profile = [
    (0.000, 0.000),
    (0.044, 0.000),
    (0.044, 0.004),
    (0.040, 0.007),
    (0.040, 0.013),
    (0.035, 0.016),
    (0.035, 0.020),
    (0.022, 0.025),
    (0.015, 0.030),
    (0.015, 0.048),
]
add_open_lathe(bm, rosette_profile, segments=48, axis='Y', offset=Vector((0, 0, 0)))

# 2. Vertical Central Pivot Column
pivot_center = Vector((0, 0.048, 0))
pivot_profile = [
    (0.000,  0.054),
    (0.008,  0.053),
    (0.017,  0.048),
    (0.014,  0.043),
    (0.014, -0.043),
    (0.017, -0.048),
    (0.008, -0.053),
    (0.000, -0.054),
]
add_open_lathe(bm, pivot_profile, segments=36, axis='Z', offset=pivot_center)

# 3. Two Swiveling Horizontal Cylindrical Rods
def build_swivel_rod(z_offset, angle_deg, length):
    collar_center = pivot_center + Vector((0, 0, z_offset))
    
    # Collar mounting ring around pivot column
    collar_profile = [
        (0.0145,  0.013),
        (0.0195,  0.012),
        (0.0195, -0.012),
        (0.0145, -0.013),
    ]
    add_ring_lathe(bm, collar_profile, segments=36, offset=collar_center)

    # Rod direction vector in horizontal plane
    rad = math.radians(angle_deg)
    dir_xy = Vector((math.cos(rad), math.sin(rad), 0.0))
    
    p_start = collar_center + dir_xy * 0.016
    straight_len = length - 0.035
    p_straight = p_start + dir_xy * straight_len
    
    points = [p_start, p_straight]
    
    # Smooth 90-degree arc turning upward at the rod tip
    arc_r = 0.018
    arc_steps = 8
    for i in range(1, arc_steps + 1):
        t = (math.pi / 2) * (i / arc_steps)
        dx = arc_r * math.sin(t)
        dz = arc_r * (1.0 - math.cos(t))
        pt = p_straight + dir_xy * dx + Vector((0, 0, dz))
        points.append(pt)
        
    # Vertical tip extension
    p_top = points[-1] + Vector((0, 0, 0.022))
    points.append(p_top)

    # Build cylindrical rod
    add_tube_polyline(bm, points, radius=0.0085, sides=24)

    # Rounded decorative cap button at the tip
    dome_profile = [
        (0.0085, 0.000),
        (0.0078, 0.0025),
        (0.0055, 0.0045),
        (0.0000, 0.0055),
    ]
    add_open_lathe(bm, dome_profile, segments=24, axis='Z', offset=p_top)

# Upper rod extending at 15 degrees angle
build_swivel_rod(z_offset=0.018, angle_deg=15.0, length=0.21)

# Lower rod extending at a different angle (50 degrees)
build_swivel_rod(z_offset=-0.018, angle_deg=50.0, length=0.24)

# Finalize Mesh
bm.to_mesh(mesh)
bm.free()

# Assign material
obj.data.materials.append(mat)

# Apply smooth shading to faces
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Bevel modifier for crisp metallic edge highlights
bevel_mod = obj.modifiers.new(name="Bevel", type='BEVEL')
bevel_mod.width = 0.0006
bevel_mod.segments = 2
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(35)