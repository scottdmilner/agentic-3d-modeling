import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# Create dark teal-green glossy metallic material
mat = bpy.data.materials.new(name="DarkTealMetallic")
mat.use_nodes = True
nodes = mat.node_tree.nodes
nodes.clear()

output_node = nodes.new(type='ShaderNodeOutputMaterial')
bsdf_node = nodes.new(type='ShaderNodeBsdfPrincipled')

bsdf_node.inputs['Base Color'].default_value = (0.008, 0.12, 0.095, 1.0)
bsdf_node.inputs['Metallic'].default_value = 0.95
bsdf_node.inputs['Roughness'].default_value = 0.12

mat.node_tree.links.new(bsdf_node.outputs['BSDF'], output_node.inputs['Surface'])


# --- Strict Quad Topology Geometric Generators ---

def get_orthonormal_frame(axis):
    """Computes an orthonormal coordinate frame (X_ax, Y_ax, Z_ax) given a Z-axis direction vector."""
    Z_ax = Vector(axis).normalized()
    if abs(Z_ax.z) < 0.85:
        ref = Vector((0.0, 0.0, 1.0))
    else:
        ref = Vector((1.0, 0.0, 0.0))
    X_ax = Z_ax.cross(ref).normalized()
    Y_ax = Z_ax.cross(X_ax).normalized()
    return X_ax, Y_ax, Z_ax


def add_quad_cap(bm, center, X_ax, Y_ax, Z_ax, radius, is_top=True, dome_height=0.0):
    """
    Generates a 4x4 quad grid cap (16 quads, 25 verts) mapped to a circle of radius R.
    Perimeter consists of 16 evenly spaced boundary vertices with 100% quad topology.
    """
    grid_verts = {}
    
    for i in range(5):
        for j in range(5):
            if i == 0 or i == 4 or j == 0 or j == 4:
                # Determine perimeter index k in [0..15] counter-clockwise
                if j == 0:
                    k = i
                elif i == 4:
                    k = 4 + j
                elif j == 4:
                    k = 8 + (4 - i)
                else:
                    k = 12 + (4 - j)
                
                theta = -math.pi / 4.0 + k * (2.0 * math.pi / 16.0)
                x = radius * math.cos(theta)
                y = radius * math.sin(theta)
                r_norm = 1.0
            else:
                # Interior grid mapped smoothly using square-to-disk transform
                u = -1.0 + 2.0 * (i / 4.0)
                v = -1.0 + 2.0 * (j / 4.0)
                x = radius * u * math.sqrt(max(0.0, 1.0 - (v * v) / 2.0))
                y = radius * v * math.sqrt(max(0.0, 1.0 - (u * u) / 2.0))
                r_norm = math.sqrt(x * x + y * y) / radius

            dz = 0.0
            if dome_height > 0.0:
                dz = dome_height * math.sqrt(max(0.0, 1.0 - r_norm * r_norm))
                if not is_top:
                    dz = -dz

            pos = center + X_ax * x + Y_ax * y + Z_ax * dz
            grid_verts[(i, j)] = bm.verts.new(pos)

    # Build 16 quad faces
    for i in range(4):
        for j in range(4):
            v00 = grid_verts[(i, j)]
            v10 = grid_verts[(i + 1, j)]
            v11 = grid_verts[(i + 1, j + 1)]
            v01 = grid_verts[(i, j + 1)]
            if is_top:
                bm.faces.new((v00, v10, v11, v01))
            else:
                bm.faces.new((v00, v01, v11, v10))

    # Collect perimeter vertices in CCW order around +Z_ax
    b_indices = []
    for i in range(4):
        b_indices.append((i, 0))
    for j in range(4):
        b_indices.append((4, j))
    for i in range(4, 0, -1):
        b_indices.append((i, 4))
    for j in range(4, 0, -1):
        b_indices.append((0, j))

    boundary_verts = [grid_verts[idx] for idx in b_indices]
    return grid_verts, boundary_verts


def add_quad_cylinder(bm, center, axis_dir, radius, depth, height_segments=1, domed_top=False, domed_bot=False):
    """
    Generates a cylinder along axis_dir with quad grid caps and perfectly closed 16-edge side loops.
    Max vertex degree is 4 (zero 5-poles or 6-poles).
    """
    X_ax, Y_ax, Z_ax = get_orthonormal_frame(axis_dir)
    center = Vector(center)

    half_d = depth / 2.0
    bot_center = center - Z_ax * half_d
    top_center = center + Z_ax * half_d

    dome_top_h = radius if domed_top else 0.0
    dome_bot_h = radius if domed_bot else 0.0

    _, bot_b_verts = add_quad_cap(bm, bot_center, X_ax, Y_ax, Z_ax, radius, is_top=False, dome_height=dome_bot_h)
    _, top_b_verts = add_quad_cap(bm, top_center, X_ax, Y_ax, Z_ax, radius, is_top=True, dome_height=dome_top_h)

    # Build intermediate longitudinal side rings
    rings = [bot_b_verts]

    for s in range(1, height_segments):
        t = s / float(height_segments)
        ring_center = bot_center + Z_ax * (t * depth)
        ring_s = []
        for k in range(16):
            theta = -math.pi / 4.0 + k * (2.0 * math.pi / 16.0)
            x = radius * math.cos(theta)
            y = radius * math.sin(theta)
            pos = ring_center + X_ax * x + Y_ax * y
            ring_s.append(bm.verts.new(pos))
        rings.append(ring_s)

    rings.append(top_b_verts)

    # Build side wall quad faces
    for s in range(len(rings) - 1):
        r_curr = rings[s]
        r_next = rings[s + 1]
        for k in range(16):
            k_next = (k + 1) % 16
            v0 = r_curr[k]
            v1 = r_curr[k_next]
            v2 = r_next[k_next]
            v3 = r_next[k]
            bm.faces.new((v0, v1, v2, v3))


def add_quad_arm(bm, start_pos, arm_dir, arm_length, hook_height, radius=0.0075, bend_radius=0.014):
    """
    Generates a continuous horizontal rod extending along arm_dir, bending 90 deg up into a vertical hook.
    100% quad topology throughout the tube body and domed tip cap.
    """
    arm_dir = Vector(arm_dir).normalized()
    up_dir = Vector((0.0, 0.0, 1.0))
    side_dir = arm_dir.cross(up_dir).normalized()

    p0 = Vector(start_pos)
    p1 = p0 + arm_dir * arm_length

    spine_points = [p0, p1]
    spine_frames = [(side_dir, up_dir, arm_dir), (side_dir, up_dir, arm_dir)]

    # Smooth 90-degree elbow arc
    num_arc_steps = 6
    for step in range(1, num_arc_steps + 1):
        phi = (math.pi / 2.0) * (step / float(num_arc_steps))
        pos = p1 + arm_dir * (bend_radius * math.sin(phi)) + up_dir * (bend_radius * (1.0 - math.cos(phi)))
        tangent = (arm_dir * math.cos(phi) + up_dir * math.sin(phi)).normalized()
        normal_up = (-arm_dir * math.sin(phi) + up_dir * math.cos(phi)).normalized()
        spine_points.append(pos)
        spine_frames.append((side_dir, normal_up, tangent))

    # Vertical tip segment
    p_tip_start = spine_points[-1]
    num_tip_steps = 3
    for step in range(1, num_tip_steps + 1):
        t = step / float(num_tip_steps)
        pos = p_tip_start + up_dir * (hook_height * t)
        spine_points.append(pos)
        spine_frames.append((side_dir, -arm_dir, up_dir))

    num_spine = len(spine_points)

    # Flat quad cap at arm base
    X0, Y0, T0 = spine_frames[0]
    _, ring_start = add_quad_cap(bm, p0, X0, Y0, T0, radius, is_top=False, dome_height=0.0)

    # Domed quad cap at vertical hook tip
    Xend, Yend, Tend = spine_frames[-1]
    _, ring_end = add_quad_cap(bm, spine_points[-1], Xend, Yend, Tend, radius, is_top=True, dome_height=radius)

    # Intermediate tube rings
    rings = [ring_start]
    for s in range(1, num_spine - 1):
        pos_s = spine_points[s]
        Xs, Ys, _ = spine_frames[s]
        ring_s = []
        for k in range(16):
            theta = -math.pi / 4.0 + k * (2.0 * math.pi / 16.0)
            x = radius * math.cos(theta)
            y = radius * math.sin(theta)
            p_k = pos_s + Xs * x + Ys * y
            ring_s.append(bm.verts.new(p_k))
        rings.append(ring_s)

    rings.append(ring_end)

    # Quad side faces connecting rings
    for s in range(len(rings) - 1):
        r_curr = rings[s]
        r_next = rings[s + 1]
        for k in range(16):
            k_next = (k + 1) % 16
            v0 = r_curr[k]
            v1 = r_curr[k_next]
            v2 = r_next[k_next]
            v3 = r_next[k]
            bm.faces.new((v0, v1, v2, v3))


# --- Construct Hardware Assembly ---

bm = bmesh.new()

# 1. Wall-Mount Rosette Assembly (Stepped backplate mounted on Y=0 wall plane + forward stem)
add_quad_cylinder(bm, center=(0, 0.003, 0), axis_dir=(0, 1, 0), radius=0.042, depth=0.006, height_segments=1)
add_quad_cylinder(bm, center=(0, 0.008, 0), axis_dir=(0, 1, 0), radius=0.035, depth=0.004, height_segments=1)
add_quad_cylinder(bm, center=(0, 0.013, 0), axis_dir=(0, 1, 0), radius=0.026, depth=0.006, height_segments=1)
add_quad_cylinder(bm, center=(0, 0.028, 0), axis_dir=(0, 1, 0), radius=0.014, depth=0.024, height_segments=2)

# 2. Central Pivot Hub Assembly
add_quad_cylinder(bm, center=(0, 0.045, 0), axis_dir=(0, 0, 1), radius=0.013, depth=0.080, height_segments=4)
add_quad_cylinder(bm, center=(0, 0.045, 0.042), axis_dir=(0, 0, 1), radius=0.015, depth=0.004, domed_top=True)
add_quad_cylinder(bm, center=(0, 0.045, -0.042), axis_dir=(0, 0, 1), radius=0.015, depth=0.004, domed_bot=True)

# Arm Swivel Collars/Knuckles
add_quad_cylinder(bm, center=(0, 0.045, 0.018), axis_dir=(0, 0, 1), radius=0.0165, depth=0.014, height_segments=1)
add_quad_cylinder(bm, center=(0, 0.045, -0.018), axis_dir=(0, 0, 1), radius=0.0165, depth=0.014, height_segments=1)

# 3. Upper Swivel Rod (Angle = 12 degrees outward)
angle1 = math.radians(12.0)
dir1 = Vector((math.cos(angle1), math.sin(angle1), 0.0))
start1 = Vector((0, 0.045, 0.018)) + dir1 * 0.015
add_quad_arm(bm, start_pos=start1, arm_dir=dir1, arm_length=0.21, hook_height=0.024, radius=0.0075)

# 4. Lower Swivel Rod (Angle = 48 degrees outward)
angle2 = math.radians(48.0)
dir2 = Vector((math.cos(angle2), math.sin(angle2), 0.0))
start2 = Vector((0, 0.045, -0.018)) + dir2 * 0.015
add_quad_arm(bm, start_pos=start2, arm_dir=dir2, arm_length=0.24, hook_height=0.024, radius=0.0075)

# Ensure normal orientation
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Convert BMesh to Mesh Object
mesh_data = bpy.data.meshes.new("BathroomHardwareMesh")
bm.to_mesh(mesh_data)
bm.free()

final_obj = bpy.data.objects.new("BathroomHardwareFixture", mesh_data)
bpy.context.collection.objects.link(final_obj)
bpy.context.view_layer.objects.active = final_obj
final_obj.select_set(True)

# Set smooth shading
for poly in final_obj.data.polygons:
    poly.use_smooth = True

# Assign Material
final_obj.data.materials.append(mat)

# Add Bevel modifier for sharp metallic bevel highlights
bevel_mod = final_obj.modifiers.new(name="Bevel", type='BEVEL')
bevel_mod.width = 0.0006
bevel_mod.segments = 2
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(35)
