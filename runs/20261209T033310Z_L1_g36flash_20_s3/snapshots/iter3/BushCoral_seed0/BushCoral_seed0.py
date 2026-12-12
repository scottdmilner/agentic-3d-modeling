import math
import random
import bpy
import mathutils
from mathutils import Matrix, Vector

# ---------------------------------------------------------
# Clear default scene
# ---------------------------------------------------------
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# ---------------------------------------------------------
# Noise & Displacement Utilities
# ---------------------------------------------------------
def pseudo_noise(x, y, z):
    """Fast deterministic pseudo-random 3D noise for surface granulation."""
    return math.sin(x * 123.4 + y * 234.5 + z * 345.6) * math.cos(x * 321.1 - y * 432.1 + z * 154.3)

def compute_polyp_bump(s, theta, world_pos, tip_factor):
    """
    Computes local surface displacement for coral verrucae (polyp bumps)
    and micro-granulation.
    """
    # Overlapping spiral sine waves create distinct raised nodules
    f1 = math.cos(s * 140.0 + theta * 6.0)
    f2 = math.cos(s * 110.0 - theta * 5.0 + 1.4)
    f3 = math.sin(s * 170.0 + theta * 4.0 + 0.8)

    comb = f1 + f2 + 0.55 * f3 - 0.65
    bump = max(0.0, comb)
    
    # Scale down polyp bumps near the very tip of fingers
    polyp_height = math.pow(bump, 1.3) * 0.0038 * tip_factor

    # Fine granular roughness across the entire skin
    granulation = pseudo_noise(world_pos.x, world_pos.y, world_pos.z) * 0.0007

    return polyp_height, granulation, bump

def get_vertex_color(pos, dist_from_center, bump_val, is_tip):
    """
    Generates warm pink-salmon to sandy beige color palette with depth variation.
    """
    z = pos.z
    # Height factor (0 at base, 1 near top of bush)
    h_factor = max(0.0, min(1.0, z / 0.48))
    
    # Base palette colors
    c_beige = Vector((0.86, 0.72, 0.58))    # Sandy beige base
    c_salmon = Vector((0.92, 0.46, 0.40))   # Warm pink-salmon branch
    c_tip = Vector((0.96, 0.60, 0.52))      # Bright warm coral tip

    # Height-based transition
    col = c_beige.lerp(c_salmon, h_factor)

    # Upper branch tips get vibrant salmon/pink hue
    if z > 0.22 or is_tip:
        t_val = max(0.0, min(1.0, (z - 0.22) / 0.25))
        if is_tip:
            t_val = max(t_val, 0.8)
        col = col.lerp(c_tip, t_val * 0.7)

    # Polyp bump depth variation (highlight bumps, deepen crevices)
    if bump_val > 0.1:
        col = col + Vector((0.04, 0.03, 0.02))
    else:
        col = col - Vector((0.04, 0.03, 0.03))

    # Clamp RGB channels
    r = max(0.0, min(1.0, col.x))
    g = max(0.0, min(1.0, col.y))
    b = max(0.0, min(1.0, col.z))

    return (r, g, b, 1.0)

# ---------------------------------------------------------
# Frame Calculation (Parallel Transport to avoid twisting)
# ---------------------------------------------------------
def compute_frames(points):
    n = len(points)
    tangents = []
    for i in range(n):
        if i == 0:
            t = (points[1] - points[0]).normalized()
        elif i == n - 1:
            t = (points[-1] - points[-2]).normalized()
        else:
            t = (points[i + 1] - points[i - 1]).normalized()
        tangents.append(t)

    t0 = tangents[0]
    up = Vector((0, 0, 1))
    if abs(t0.dot(up)) > 0.9:
        up = Vector((1, 0, 0))
    u0 = t0.cross(up).normalized()
    v0 = t0.cross(u0).normalized()

    normals = [u0]
    binormals = [v0]

    for i in range(1, n):
        t_prev = tangents[i - 1]
        t_curr = tangents[i]
        axis = t_prev.cross(t_curr)
        if axis.length > 1e-6:
            angle = t_prev.angle(t_curr)
            axis.normalize()
            rot = Matrix.Rotation(angle, 3, axis)
            u_curr = (rot @ normals[-1]).normalized()
        else:
            u_curr = normals[-1].copy()

        u_curr = (u_curr - t_curr * t_curr.dot(u_curr)).normalized()
        v_curr = t_curr.cross(u_curr).normalized()

        normals.append(u_curr)
        binormals.append(v_curr)

    return tangents, normals, binormals

# ---------------------------------------------------------
# Procedural Bush Coral Skeleton Generation
# ---------------------------------------------------------
def generate_coral_skeleton():
    random.seed(2024)

    branches = []
    queue = []

    # Primary main branches radiating outward and upward from base
    num_primaries = 10
    for i in range(num_primaries):
        angle = (2.0 * math.pi * i / num_primaries) + random.uniform(-0.12, 0.12)
        inclination = math.radians(random.uniform(32, 54))

        dx = math.sin(inclination) * math.cos(angle)
        dy = math.sin(inclination) * math.sin(angle)
        dz = math.cos(inclination)

        start_p = Vector((dx * 0.035, dy * 0.035, 0.025))
        start_d = Vector((dx, dy, dz)).normalized()
        radius = random.uniform(0.038, 0.046)
        length = random.uniform(0.18, 0.23)

        queue.append((start_p, start_d, radius, 0, length))

    # Inner vertical branches to fill center of bush
    for i in range(4):
        angle = random.uniform(0, 2 * math.pi)
        inclination = math.radians(random.uniform(12, 24))
        dx = math.sin(inclination) * math.cos(angle)
        dy = math.sin(inclination) * math.sin(angle)
        dz = math.cos(inclination)

        start_p = Vector((dx * 0.02, dy * 0.02, 0.04))
        start_d = Vector((dx, dy, dz)).normalized()
        radius = random.uniform(0.035, 0.042)
        length = random.uniform(0.20, 0.25)

        queue.append((start_p, start_d, radius, 0, length))

    while queue:
        start_p, start_d, start_r, depth, length = queue.pop(0)

        num_steps = max(14, int(length / 0.007))
        step_len = length / num_steps

        curr_p = start_p.copy()
        curr_d = start_d.copy()

        path_points = [curr_p.copy()]
        path_radii = [start_r]

        end_r = max(0.011, start_r * random.uniform(0.65, 0.75))
        if depth >= 2:
            end_r = 0.0095  # Finger tip radius

        for step in range(1, num_steps + 1):
            t = step / num_steps
            r = (1.0 - t) * start_r + t * end_r

            # Upward phototropic bias & organic wriggle
            up_bias = Vector((0, 0, 0.14 * t))
            noise = Vector((
                random.uniform(-0.05, 0.05),
                random.uniform(-0.05, 0.05),
                random.uniform(-0.02, 0.05)
            ))

            curr_d = (curr_d + up_bias + noise).normalized()
            curr_p = curr_p + curr_d * step_len

            path_points.append(curr_p.copy())
            path_radii.append(r)

        branches.append((path_points, path_radii, depth))

        # Sub-branching (Depth 0 -> 1 -> 2)
        if depth < 2:
            num_children = random.choice([2, 2, 3])
            end_p = path_points[-1]
            end_d = curr_d.copy()

            for c in range(num_children):
                spread_angle = math.radians(random.uniform(24, 42))
                rot_around_parent = (2.0 * math.pi * c / num_children) + random.uniform(-0.35, 0.35)

                perp = end_d.cross(Vector((0, 0, 1)))
                if perp.length < 0.1:
                    perp = end_d.cross(Vector((1, 0, 0)))
                perp.normalize()

                rot1 = Matrix.Rotation(rot_around_parent, 3, end_d)
                side_dir = rot1 @ perp
                rot2 = Matrix.Rotation(spread_angle, 3, side_dir)

                child_d = (rot2 @ end_d).normalized()
                child_length = length * random.uniform(0.72, 0.88)

                queue.append((end_p, child_d, end_r, depth + 1, child_length))

    return branches

# ---------------------------------------------------------
# Build Mesh Geometry
# ---------------------------------------------------------
def build_coral_mesh():
    branches = generate_coral_skeleton()

    verts = []
    faces = []
    vert_colors = []

    RING_VERTS = 16

    # 1. Generate Base Stump at origin
    stump_rings = 6
    stump_indices = []
    for i in range(stump_rings):
        t = i / (stump_rings - 1)
        z = t * 0.075
        r = (1.0 - t * 0.65) * 0.135
        ring_v = []
        for j in range(RING_VERTS):
            theta = 2.0 * math.pi * j / RING_VERTS
            nx = math.cos(theta)
            ny = math.sin(theta)
            
            # Granular noise on stump
            g = pseudo_noise(nx * r * 10, ny * r * 10, z * 10) * 0.001
            px = (r + g) * nx
            py = (r + g) * ny
            pz = z

            pos = Vector((px, py, pz))
            color = get_vertex_color(pos, r, 0.0, False)

            v_idx = len(verts)
            verts.append(pos)
            vert_colors.append(color)
            ring_v.append(v_idx)
        stump_indices.append(ring_v)

    # Faces for stump rings
    for i in range(stump_rings - 1):
        for j in range(RING_VERTS):
            j_next = (j + 1) % RING_VERTS
            faces.append((stump_indices[i][j], stump_indices[i][j_next],
                          stump_indices[i + 1][j_next], stump_indices[i + 1][j]))

    # Bottom fan closing base at Z=0
    bottom_center_idx = len(verts)
    verts.append(Vector((0, 0, 0)))
    vert_colors.append(get_vertex_color(Vector((0, 0, 0)), 0, 0, False))
    for j in range(RING_VERTS):
        j_next = (j + 1) % RING_VERTS
        faces.append((stump_indices[0][j_next], stump_indices[0][j], bottom_center_idx))

    # 2. Build Branch Tubes
    for branch_idx, (points, radii, depth) in enumerate(branches):
        tangents, normals, binormals = compute_frames(points)
        num_pts = len(points)
        branch_rings = []
        arc_length = 0.0

        for i in range(num_pts):
            if i > 0:
                arc_length += (points[i] - points[i - 1]).length

            p = points[i]
            r = radii[i]
            T = tangents[i]
            U = normals[i]
            V = binormals[i]

            # Smoothly fade out polyp bumps right at tip end
            tip_factor = min(1.0, (num_pts - 1 - i) / 4.0)

            ring_v = []
            for j in range(RING_VERTS):
                theta = 2.0 * math.pi * j / RING_VERTS
                cos_t = math.cos(theta)
                sin_t = math.sin(theta)

                normal_vec = (cos_t * U + sin_t * V).normalized()
                smooth_pos = p + r * normal_vec

                # Compute corallite bumps & granulation
                p_height, gran, bump_val = compute_polyp_bump(arc_length, theta, smooth_pos, tip_factor)
                disp_pos = smooth_pos + normal_vec * (p_height + gran)

                is_tip = (i >= num_pts - 2)
                color = get_vertex_color(disp_pos, p.length, bump_val, is_tip)

                v_idx = len(verts)
                verts.append(disp_pos)
                vert_colors.append(color)
                ring_v.append(v_idx)

            branch_rings.append(ring_v)

        # Quads along branch body
        for i in range(num_pts - 1):
            for j in range(RING_VERTS):
                j_next = (j + 1) % RING_VERTS
                faces.append((branch_rings[i][j], branch_rings[i][j_next],
                              branch_rings[i + 1][j_next], branch_rings[i + 1][j]))

        # Smooth rounded hemispherical finger tips
        last_p = points[-1]
        last_r = radii[-1]
        last_T = tangents[-1]
        last_U = normals[-1]
        last_V = binormals[-1]

        # Cap Ring 1 (0.6 * r offset)
        cap1_p = last_p + last_T * (last_r * 0.45)
        cap1_r = last_r * 0.65
        cap1_v = []
        for j in range(RING_VERTS):
            theta = 2.0 * math.pi * j / RING_VERTS
            normal_vec = (math.cos(theta) * last_U + math.sin(theta) * last_V).normalized()
            pos = cap1_p + cap1_r * normal_vec
            color = get_vertex_color(pos, pos.length, 0.0, True)

            v_idx = len(verts)
            verts.append(pos)
            vert_colors.append(color)
            cap1_v.append(v_idx)

        for j in range(RING_VERTS):
            j_next = (j + 1) % RING_VERTS
            faces.append((branch_rings[-1][j], branch_rings[-1][j_next], cap1_v[j_next], cap1_v[j]))

        # Cap Tip Vertex (1.0 * r offset)
        tip_pos = last_p + last_T * (last_r * 0.95)
        tip_v_idx = len(verts)
        verts.append(tip_pos)
        vert_colors.append(get_vertex_color(tip_pos, tip_pos.length, 0.0, True))

        for j in range(RING_VERTS):
            j_next = (j + 1) % RING_VERTS
            faces.append((cap1_v[j], cap1_v[j_next], tip_v_idx))

    return verts, faces, vert_colors

# ---------------------------------------------------------
# Create Mesh Object in Blender
# ---------------------------------------------------------
verts, faces, vert_colors = build_coral_mesh()

mesh = bpy.data.meshes.new("BushCoralMesh")
obj = bpy.data.objects.new("BushCoral", mesh)

bpy.context.collection.objects.link(obj)

# Construct geometry from python arrays
mesh.from_pydata(verts, [], faces)
mesh.update()

# Set smooth shading across all polygons
mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))

# Assign Vertex Colors
color_layer = mesh.color_attributes.new(name="Col", type='FLOAT_COLOR', domain='POINT')
for i, col in enumerate(vert_colors):
    color_layer.data[i].color = col

# Add Subdivision Surface Modifier for smooth organic curves
subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 1

# ---------------------------------------------------------
# Material & Shader Setup
# ---------------------------------------------------------
mat = bpy.data.materials.new(name="CoralMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

output_node = nodes.new(type='ShaderNodeOutputMaterial')
bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
attr_node = nodes.new(type='ShaderNodeAttribute')
attr_node.attribute_name = "Col"

# Connect Vertex Color attribute to Base Color
links.new(attr_node.outputs['Color'], bsdf.inputs['Base Color'])

# Configure organic material properties
if 'Roughness' in bsdf.inputs:
    bsdf.inputs['Roughness'].default_value = 0.48

# Handle version differences for Subsurface Scattering in Blender 4/5
if 'Subsurface Weight' in bsdf.inputs:
    bsdf.inputs['Subsurface Weight'].default_value = 0.18
elif 'Subsurface' in bsdf.inputs:
    bsdf.inputs['Subsurface'].default_value = 0.18

if 'Subsurface Color' in bsdf.inputs:
    bsdf.inputs['Subsurface Color'].default_value = (0.95, 0.48, 0.40, 1.0)

links.new(bsdf.outputs['BSDF'], output_node.inputs['Surface'])
obj.data.materials.append(mat)

# Select object & place at origin
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
obj.location = (0, 0, 0)