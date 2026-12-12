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

bsdf_node.inputs['Base Color'].default_value = (0.010, 0.115, 0.090, 1.0)
bsdf_node.inputs['Metallic'].default_value = 0.95
bsdf_node.inputs['Roughness'].default_value = 0.12

mat.node_tree.links.new(bsdf_node.outputs['BSDF'], output_node.inputs['Surface'])


# --- Quad Topology Generators ---

def map_square_to_disk(u, v):
    """Maps square coordinates [-1, 1]^2 to circular disk coordinates using standard equal-area mapping."""
    if u == 0.0 and v == 0.0:
        return 0.0, 0.0
    x = u * math.sqrt(max(0.0, 1.0 - (v * v) / 2.0))
    y = v * math.sqrt(max(0.0, 1.0 - (u * u) / 2.0))
    return x, y


def get_orthonormal_frame(axis):
    """Computes an orthonormal coordinate frame (X_ax, Y_ax, Z_ax) given a Z-axis direction."""
    Z_ax = Vector(axis).normalized()
    if abs(Z_ax.z) < 0.9:
        ref = Vector((0.0, 0.0, 1.0))
    else:
        ref = Vector((1.0, 0.0, 0.0))
    X_ax = Z_ax.cross(ref).normalized()
    Y_ax = Z_ax.cross(X_ax).normalized()
    return X_ax, Y_ax, Z_ax


def get_boundary_grid_indices(N_g):
    """Returns the perimeter grid index coordinates for an N_g x N_g quad grid in counter-clockwise order."""
    indices = []
    # Bottom edge (j = 0)
    for i in range(N_g):
        indices.append((i, 0))
    # Right edge (i = N_g)
    for j in range(N_g):
        indices.append((N_g, j))
    # Top edge (j = N_g)
    for i in range(N_g, 0, -1):
        indices.append((i, N_g))
    # Left edge (i = 0)
    for j in range(N_g, 0, -1):
        indices.append((0, j))
    return indices


def create_quad_cylinder_mesh(bm, center, axis_dir, radius, depth, N_g=4, height_segments=2, top_dome=False, bottom_dome=False):
    """Generates a cylinder/disc/sphere with 100% quad topology (quad grid caps, zero triangle fans)."""
    X_ax, Y_ax, Z_ax = get_orthonormal_frame(axis_dir)
    center = Vector(center)

    # 2D mapped coordinates
    grid_2d = {}
    for i in range(N_g + 1):
        u = -1.0 + 2.0 * i / N_g
        for j in range(N_g + 1):
            v = -1.0 + 2.0 * j / N_g
            x_m, y_m = map_square_to_disk(u, v)
            grid_2d[(i, j)] = (x_m * radius, y_m * radius)

    b_indices = get_boundary_grid_indices(N_g)
    num_b = len(b_indices)

    grid_bot_verts = {}
    grid_top_verts = {}
    ring_verts = []

    z_bot = -depth / 2.0
    for (i, j), (x_m, y_m) in grid_2d.items():
        r_sq = x_m * x_m + y_m * y_m
        dz = 0.0
        if bottom_dome:
            r = math.sqrt(r_sq)
            dz = -math.sqrt(max(0.0, radius * radius - r * r))
        pos = center + X_ax * x_m + Y_ax * y_m + Z_ax * (z_bot + dz)
        grid_bot_verts[(i, j)] = bm.verts.new(pos)

    z_top = depth / 2.0
    for (i, j), (x_m, y_m) in grid_2d.items():
        r_sq = x_m * x_m + y_m * y_m
        dz = 0.0
        if top_dome:
            r = math.sqrt(r_sq)
            dz = math.sqrt(max(0.0, radius * radius - r * r))
        pos = center + X_ax * x_m + Y_ax * y_m + Z_ax * (z_top + dz)
        grid_top_verts[(i, j)] = bm.verts.new(pos)

    # Perimeter rings for side walls
    ring_0 = [grid_bot_verts[idx] for idx in b_indices]
    ring_verts.append(ring_0)

    for k in range(1, height_segments):
        t = k / height_segments
        z_k = z_bot + t * depth
        ring_k = []
        for idx in b_indices:
            x_m, y_m = grid_2d[idx]
            pos = center + X_ax * x_m + Y_ax * y_m + Z_ax * z_k
            ring_k.append(bm.verts.new(pos))
        ring_verts.append(ring_k)

    ring_top = [grid_top_verts[idx] for idx in b_indices]
    ring_verts.append(ring_top)

    # Bottom Cap Faces (quads facing -Z)
    for i in range(N_g):
        for j in range(N_g):
            v00 = grid_bot_verts[(i, j)]
            v10 = grid_bot_verts[(i + 1, j)]
            v11 = grid_bot_verts[(i + 1, j + 1)]
            v01 = grid_bot_verts[(i, j + 1)]
            bm.faces.new((v00, v01, v11, v10))

    # Top Cap Faces (quads facing +Z)
    for i in range(N_g):
        for j in range(N_g):
            v00 = grid_top_verts[(i, j)]
            v10 = grid_top_verts[(i + 1, j)]
            v11 = grid_top_verts[(i + 1, j + 1)]
            v01 = grid_top_verts[(i, j + 1)]
            bm.faces.new((v00, v10, v11, v01))

    # Side Wall Faces (quads)
    for k in range(height_segments):
        r_a = ring_verts[k]
        r_b = ring_verts[k + 1]
        for m in range(num_b):
            m_next = (m + 1) % num_b
            v_a1 = r_a[m]
            v_a2 = r_a[m_next]
            v_b1 = r_b[m]
            v_b2 = r_b[m_next]
            bm.faces.new((v_a1, v_a2, v_b2, v_b1))


def create_quad_arm_mesh(bm, start_pos, arm_dir, arm_length, hook_height, radius=0.0075, N_g=4):
    """Generates a continuous horizontal arm + elbow bend + vertical hook with 100% quad topology."""
    arm_dir = Vector(arm_dir).normalized()
    up_dir = Vector((0.0, 0.0, 1.0))

    p0 = Vector(start_pos)
    p1 = p0 + arm_dir * arm_length

    # Build spine path points
    spine = [p0, p1]

    # Elbow curve (smooth 90-degree arc)
    R_e = 0.012
    num_elbow_steps = 4
    for step in range(1, num_elbow_steps + 1):
        phi = (math.pi / 2.0) * (step / num_elbow_steps)
        offset = arm_dir * (R_e * math.sin(phi)) + up_dir * (R_e * (1.0 - math.cos(phi)))
        spine.append(p1 + offset)

    p_elbow_top = spine[-1]
    p_tip = p_elbow_top + up_dir * hook_height
    spine.append(p_tip)

    num_spine = len(spine)

    # Compute orientation frame for each spine node
    frames = []
    for i in range(num_spine):
        if i == 0:
            T = (spine[1] - spine[0]).normalized()
        elif i == num_spine - 1:
            T = (spine[-1] - spine[-2]).normalized()
        else:
            T = (spine[i + 1] - spine[i - 1]).normalized()

        X_ax, Y_ax, Z_ax = get_orthonormal_frame(T)
        frames.append((X_ax, Y_ax, Z_ax))

    # Precompute 2D quad grid pattern
    grid_2d = {}
    for i in range(N_g + 1):
        u = -1.0 + 2.0 * i / N_g
        for j in range(N_g + 1):
            v = -1.0 + 2.0 * j / N_g
            x_m, y_m = map_square_to_disk(u, v)
            grid_2d[(i, j)] = (x_m * radius, y_m * radius)

    b_indices = get_boundary_grid_indices(N_g)
    num_b = len(b_indices)

    # 1. Base Cap (Flat Quad Cap facing back at start)
    X0, Y0, T0 = frames[0]
    grid_start_verts = {}
    for (i, j), (x_m, y_m) in grid_2d.items():
        pos = spine[0] + X0 * x_m + Y0 * y_m
        grid_start_verts[(i, j)] = bm.verts.new(pos)

    for i in range(N_g):
        for j in range(N_g):
            v00 = grid_start_verts[(i, j)]
            v10 = grid_start_verts[(i + 1, j)]
            v11 = grid_start_verts[(i + 1, j + 1)]
            v01 = grid_start_verts[(i, j + 1)]
            bm.faces.new((v00, v01, v11, v10))

    # Rings along path
    rings = []
    ring0 = [grid_start_verts[idx] for idx in b_indices]
    rings.append(ring0)

    for s_idx in range(1, num_spine - 1):
        Xs, Ys, Ts = frames[s_idx]
        ring_s = []
        for idx in b_indices:
            x_m, y_m = grid_2d[idx]
            pos = spine[s_idx] + Xs * x_m + Ys * y_m
            ring_s.append(bm.verts.new(pos))
        rings.append(ring_s)

    # 2. Tip Cap (Domed Quad Cap at hook tip)
    X_end, Y_end, T_end = frames[-1]
    grid_end_verts = {}
    for (i, j), (x_m, y_m) in grid_2d.items():
        r_sq = x_m * x_m + y_m * y_m
        r = math.sqrt(r_sq)
        dz = math.sqrt(max(0.0, radius * radius - r * r))
        pos = spine[-1] + X_end * x_m + Y_end * y_m + T_end * dz
        grid_end_verts[(i, j)] = bm.verts.new(pos)

    for i in range(N_g):
        for j in range(N_g):
            v00 = grid_end_verts[(i, j)]
            v10 = grid_end_verts[(i + 1, j)]
            v11 = grid_end_verts[(i + 1, j + 1)]
            v01 = grid_end_verts[(i, j + 1)]
            bm.faces.new((v00, v10, v11, v01))

    ring_end = [grid_end_verts[idx] for idx in b_indices]
    rings.append(ring_end)

    # Side quad tube faces
    for s in range(len(rings) - 1):
        r_a = rings[s]
        r_b = rings[s + 1]
        for m in range(num_b):
            m_next = (m + 1) % num_b
            v_a1 = r_a[m]
            v_a2 = r_a[m_next]
            v_b1 = r_b[m]
            v_b2 = r_b[m_next]
            bm.faces.new((v_a1, v_a2, v_b2, v_b1))


# --- Construct All Fixture Components into BMesh ---

bm = bmesh.new()

# 1. Wall Mount Rosette (Stepped Backplate + Stem)
create_quad_cylinder_mesh(bm, center=(0, 0.003, 0), axis_dir=(0, 1, 0), radius=0.045, depth=0.006, N_g=4)
create_quad_cylinder_mesh(bm, center=(0, 0.009, 0), axis_dir=(0, 1, 0), radius=0.038, depth=0.006, N_g=4)
create_quad_cylinder_mesh(bm, center=(0, 0.015, 0), axis_dir=(0, 1, 0), radius=0.030, depth=0.006, N_g=4)
create_quad_cylinder_mesh(bm, center=(0, 0.030, 0), axis_dir=(0, 1, 0), radius=0.015, depth=0.024, N_g=4)

# 2. Central Pivot Hub Assembly
create_quad_cylinder_mesh(bm, center=(0, 0.045, 0), axis_dir=(0, 0, 1), radius=0.013, depth=0.096, N_g=4, height_segments=4)
create_quad_cylinder_mesh(bm, center=(0, 0.045, 0.048), axis_dir=(0, 0, 1), radius=0.0145, depth=0.0, N_g=4, top_dome=True, bottom_dome=True)
create_quad_cylinder_mesh(bm, center=(0, 0.045, -0.048), axis_dir=(0, 0, 1), radius=0.0145, depth=0.0, N_g=4, top_dome=True, bottom_dome=True)
create_quad_cylinder_mesh(bm, center=(0, 0.045, 0), axis_dir=(0, 0, 1), radius=0.016, depth=0.010, N_g=4)

# 3. Upper Swivel Arm (Angle = 12 degrees)
create_quad_cylinder_mesh(bm, center=(0, 0.045, 0.022), axis_dir=(0, 0, 1), radius=0.0175, depth=0.012, N_g=4)

rad1 = math.radians(12.0)
dir1 = (math.cos(rad1), math.sin(rad1), 0.0)
start1 = Vector((0, 0.045, 0.022)) + Vector(dir1) * 0.016
create_quad_arm_mesh(bm, start_pos=start1, arm_dir=dir1, arm_length=0.20, hook_height=0.025, radius=0.0075, N_g=4)

# 4. Lower Swivel Arm (Angle = 55 degrees)
create_quad_cylinder_mesh(bm, center=(0, 0.045, -0.022), axis_dir=(0, 0, 1), radius=0.0175, depth=0.012, N_g=4)

rad2 = math.radians(55.0)
dir2 = (math.cos(rad2), math.sin(rad2), 0.0)
start2 = Vector((0, 0.045, -0.022)) + Vector(dir2) * 0.016
create_quad_arm_mesh(bm, start_pos=start2, arm_dir=dir2, arm_length=0.23, hook_height=0.025, radius=0.0075, N_g=4)

# Clean up coincident equatorial sphere vertices & recalculate normals
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Convert BMesh to Mesh Object
mesh_data = bpy.data.meshes.new("BathroomHardwareMesh")
bm.to_mesh(mesh_data)
bm.free()

final_obj = bpy.data.objects.new("BathroomHardwareFixture", mesh_data)
bpy.context.collection.objects.link(final_obj)
bpy.context.view_layer.objects.active = final_obj
final_obj.select_set(True)

# Smooth shading across all faces
for poly in final_obj.data.polygons:
    poly.use_smooth = True

# Apply Material
final_obj.data.materials.append(mat)

# Add Bevel modifier for clean metallic highlights
bevel_mod = final_obj.modifiers.new(name="Bevel", type='BEVEL')
bevel_mod.width = 0.0008
bevel_mod.segments = 2
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(30)