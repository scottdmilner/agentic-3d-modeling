import bpy
import bmesh
import mathutils
import math
import random

# Fix random seed for reproducible dense fuzz pattern
random.seed(42)

# Clear existing objects in scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# Remove orphan data blocks
for block in (bpy.data.meshes, bpy.data.materials, bpy.data.curves):
    for item in list(block):
        if item.users == 0:
            block.remove(item)

def get_fiber_color(pos, t_strand, rand_offset):
    """Calculates vertex color based on height gradient (reddish-orange top to cream-yellow bottom),
    strand variation, and root darkening."""
    # pos.z range is roughly -0.15 to +0.15
    z_norm = max(0.0, min(1.0, (pos.z + 0.13) / 0.26))
    
    if z_norm > 0.5:
        # Upper hemisphere: warm golden tan to reddish-orange
        u = (z_norm - 0.5) * 2.0
        r_base = 0.72 + u * 0.15
        g_base = 0.44 - u * 0.12
        b_base = 0.18 - u * 0.08
    else:
        # Lower hemisphere: warm golden tan to light cream-yellow
        d = (0.5 - z_norm) * 2.0
        r_base = 0.72 + d * 0.14
        g_base = 0.44 + d * 0.28
        b_base = 0.18 + d * 0.24

    # Strand individual color variation
    r = max(0.0, min(1.0, r_base + rand_offset * 0.08))
    g = max(0.0, min(1.0, g_base + rand_offset * 0.07))
    b = max(0.0, min(1.0, b_base + rand_offset * 0.05))

    # Darken fibrous roots near shell surface
    if t_strand < 0.22:
        dark = 0.32 + 0.68 * (t_strand / 0.22)
        r *= dark
        g *= dark
        b *= dark

    return (r, g, b, 1.0)

def generate_coir_fibers():
    """Generates a high-density mesh composed of ~9,000 curved fibrous strands."""
    verts = []
    vert_colors = []
    faces = []

    # Coconut outer shell dimensions
    Rx, Ry, Rz = 0.110, 0.108, 0.125
    
    num_strands = 9200
    golden_ratio = (1.0 + math.sqrt(5.0)) / 2.0

    for i in range(num_strands):
        # Fibonacci sphere sampling for uniform root distribution
        z_sample = 1.0 - 2.0 * (i + 0.5) / num_strands
        r_sample = math.sqrt(max(0.0, 1.0 - z_sample * z_sample))
        phi = 2.0 * math.pi * i / golden_ratio

        x0 = r_sample * math.cos(phi) * Rx
        y0 = r_sample * math.sin(phi) * Ry
        z0 = z_sample * Rz
        p0 = mathutils.Vector((x0, y0, z0))

        # Surface normal
        norm = mathutils.Vector((x0 / (Rx * Rx), y0 / (Ry * Ry), z0 / (Rz * Rz))).normalized()

        # Categorize strands into inner dense matted, mid overlapping, and wild stray
        strand_type = random.random()
        if strand_type < 0.42:
            # Inner dense matted layer
            num_steps = 5
            step_len = random.uniform(0.005, 0.008)
            root_r, tip_r = 0.00075, 0.00015
            out_weight = 0.12
        elif strand_type < 0.82:
            # Mid overlapping layer
            num_steps = 6
            step_len = random.uniform(0.007, 0.011)
            root_r, tip_r = 0.00085, 0.00020
            out_weight = 0.28
        else:
            # Outer wild stray layer
            num_steps = 7
            step_len = random.uniform(0.010, 0.016)
            root_r, tip_r = 0.00095, 0.00022
            out_weight = 0.52

        # Primary tangent swirl direction around coconut
        swirl_axis = mathutils.Vector((0.15, -0.08, 0.98)).normalized()
        tangent = norm.cross(swirl_axis)
        if tangent.length < 0.05:
            tangent = norm.cross(mathutils.Vector((1.0, 0.0, 0.0)))
        tangent.normalize()

        # Randomize swirl orientation per strand
        rot_angle = random.uniform(-1.4, 1.4)
        tangent = mathutils.Quaternion(norm, rot_angle) @ tangent

        rand_offset = random.uniform(-0.6, 0.6)
        curr_pos = p0.copy()
        curr_norm = norm.copy()

        strand_start_idx = len(verts)

        for s in range(num_steps):
            t_strand = s / float(num_steps)
            radius = root_r * (1.0 - t_strand) + tip_r * t_strand

            # Evolve direction vector with curl turbulence
            dir_vec = (curr_norm * out_weight + tangent * (1.0 - out_weight)).normalized()
            turb = mathutils.Vector((
                random.uniform(-0.35, 0.35),
                random.uniform(-0.35, 0.35),
                random.uniform(-0.35, 0.35)
            ))
            dir_vec = (dir_vec + turb).normalized()

            # Orthonormal basis for 3-sided prism cross-section
            u = dir_vec.cross(mathutils.Vector((0.0, 0.0, 1.0)))
            if u.length < 0.01:
                u = dir_vec.cross(mathutils.Vector((1.0, 0.0, 0.0)))
            u.normalize()
            v = dir_vec.cross(u).normalize()

            # Calculate color for current ring
            col = get_fiber_color(curr_pos, t_strand, rand_offset)

            # 3 vertices per ring
            a0, a1, a2 = 0.0, 2.094395, 4.188790
            ring_v0 = curr_pos + radius * (math.cos(a0) * u + math.sin(a0) * v)
            ring_v1 = curr_pos + radius * (math.cos(a1) * u + math.sin(a1) * v)
            ring_v2 = curr_pos + radius * (math.cos(a2) * u + math.sin(a2) * v)

            verts.extend([ring_v0, ring_v1, ring_v2])
            vert_colors.extend([col, col, col])

            # Advance along trajectory
            curr_pos += dir_vec * step_len
            curr_norm = (curr_pos - mathutils.Vector((0, 0, 0))).normalized()

        # Connect ring segments with quad faces
        for s in range(num_steps - 1):
            r1 = strand_start_idx + s * 3
            r2 = strand_start_idx + (s + 1) * 3
            faces.append((r1 + 0, r1 + 1, r2 + 1, r2 + 0))
            faces.append((r1 + 1, r1 + 2, r2 + 2, r2 + 1))
            faces.append((r1 + 2, r1 + 0, r2 + 0, r2 + 2))

        # Tip cap vertex
        tip_pos = curr_pos + dir_vec * (step_len * 0.5)
        tip_idx = len(verts)
        verts.append(tip_pos)
        tip_col = get_fiber_color(tip_pos, 1.0, rand_offset)
        vert_colors.append(tip_col)

        last_r = strand_start_idx + (num_steps - 1) * 3
        faces.append((last_r + 0, last_r + 1, tip_idx))
        faces.append((last_r + 1, last_r + 2, tip_idx))
        faces.append((last_r + 2, last_r + 0, tip_idx))

    # Construct Blender mesh
    mesh = bpy.data.meshes.new("CoirFibersMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    # Assign vertex colors via point color attributes
    color_attr = mesh.color_attributes.new(name="Color", type='FLOAT_COLOR', domain='POINT')
    flat_colors = [c for col in vert_colors for c in col]
    color_attr.data.foreach_set('color', flat_colors)

    fibers_obj = bpy.data.objects.new("CoirFibers", mesh)
    return fibers_obj

def create_inner_shell():
    """Generates the inner coconut shell core with 3 germination eyes."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=36, v_segments=28, radius=1.0)

    eye_centers = [
        mathutils.Vector((0.022 * math.cos(a), 0.022 * math.sin(a), 0.112))
        for a in [0.0, 2.0 * math.pi / 3.0, 4.0 * math.pi / 3.0]
    ]

    for v in bm.verts:
        x = v.co.x * 0.106
        y = v.co.y * 0.104
        z = v.co.z * 0.120
        pos = mathutils.Vector((x, y, z))

        # Recess the three eyes near top pole
        for eye in eye_centers:
            dist = (pos - eye).length
            if dist < 0.026:
                indent = ((1.0 - dist / 0.026) ** 2) * 0.012
                pos -= pos.normalized() * indent

        # Micro surface noise
        pos += pos.normalized() * random.uniform(-0.0008, 0.0008)
        v.co = pos

    mesh = bpy.data.meshes.new("CoconutShellMesh")
    bm.to_mesh(mesh)
    bm.free()

    # Assign dark woody vertex colors
    color_attr = mesh.color_attributes.new(name="Color", type='FLOAT_COLOR', domain='POINT')
    shell_colors = []
    for v in mesh.vertices:
        c = random.uniform(0.85, 1.15)
        shell_colors.extend([0.18 * c, 0.10 * c, 0.05 * c, 1.0])
    color_attr.data.foreach_set('color', shell_colors)

    shell_obj = bpy.data.objects.new("CoconutShell", mesh)
    return shell_obj

def create_coir_material():
    """Creates material reading geometry vertex color attribute."""
    mat = bpy.data.materials.new(name="CoirMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    nodes.clear()

    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_attr = nodes.new(type='ShaderNodeAttribute')
    node_attr.attribute_name = "Color"

    links.new(node_attr.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

    node_bsdf.inputs['Roughness'].default_value = 0.88

    return mat

# --- Build Assembly ---
shell_obj = create_inner_shell()
fibers_obj = generate_coir_fibers()

scene_collection = bpy.context.scene.collection
scene_collection.objects.link(shell_obj)
scene_collection.objects.link(fibers_obj)

# Create and apply procedural material
coir_mat = create_coir_material()
shell_obj.data.materials.append(coir_mat)
fibers_obj.data.materials.append(coir_mat)

# Join shell and fibers into single cohesive object
bpy.ops.object.select_all(action='DESELECT')
shell_obj.select_set(True)
fibers_obj.select_set(True)
bpy.context.view_layer.objects.active = fibers_obj
bpy.ops.object.join()

coconut_obj = bpy.context.active_object
coconut_obj.name = "HairyCoconut"
coconut_obj.location = (0.0, 0.0, 0.0)

# Set smooth shading on final combined mesh
mesh = coconut_obj.data
mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
mesh.update()
