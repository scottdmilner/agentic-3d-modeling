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
    # pos.z range is roughly -0.13 to +0.13
    z_norm = max(0.0, min(1.0, (pos.z + 0.13) / 0.26))
    
    if z_norm > 0.5:
        # Upper hemisphere: warm golden tan to reddish-orange
        u = (z_norm - 0.5) * 2.0
        r_base = 0.74 + u * 0.16
        g_base = 0.43 - u * 0.14
        b_base = 0.16 - u * 0.08
    else:
        # Lower hemisphere: warm golden tan to light cream-yellow
        d = (0.5 - z_norm) * 2.0
        r_base = 0.74 + d * 0.10
        g_base = 0.43 + d * 0.26
        b_base = 0.16 + d * 0.22

    # Strand individual color variation
    r = max(0.0, min(1.0, r_base + rand_offset * 0.08))
    g = max(0.0, min(1.0, g_base + rand_offset * 0.07))
    b = max(0.0, min(1.0, b_base + rand_offset * 0.05))

    # Darken fibrous roots near shell surface
    if t_strand < 0.25:
        dark = 0.30 + 0.70 * (t_strand / 0.25)
        r *= dark
        g *= dark
        b *= dark

    return (r, g, b, 1.0)

def generate_coir_fibers():
    """Generates a high-density mesh of curved fibrous ribbon strands covering the shell."""
    verts = []
    vert_colors = []
    faces = []

    # Outer shell dimensions
    Rx, Ry, Rz = 0.110, 0.108, 0.125
    
    num_strands = 8500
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

        # Categorize strands into inner dense matted, mid overlapping, and wild stray layers
        strand_type = random.random()
        if strand_type < 0.55:
            # Inner dense matted layer
            num_steps = 5
            step_len = random.uniform(0.006, 0.009)
            root_w, tip_w = 0.0015, 0.0004
            out_weight = 0.16
        elif strand_type < 0.88:
            # Mid overlapping layer
            num_steps = 6
            step_len = random.uniform(0.009, 0.013)
            root_w, tip_w = 0.0017, 0.0005
            out_weight = 0.34
        else:
            # Outer wild stray layer
            num_steps = 7
            step_len = random.uniform(0.013, 0.019)
            root_w, tip_w = 0.0019, 0.0006
            out_weight = 0.56

        # Swirl direction around coconut axis
        swirl_axis = mathutils.Vector((0.12, -0.06, 0.98)).normalized()
        tangent = norm.cross(swirl_axis)
        if tangent.length < 0.01:
            tangent = norm.cross(mathutils.Vector((1.0, 0.0, 0.0)))
        tangent = tangent.normalized()

        # Randomize swirl orientation per strand
        rot_angle = random.uniform(-1.2, 1.2)
        tangent = mathutils.Quaternion(norm, rot_angle) @ tangent

        rand_offset = random.uniform(-0.5, 0.5)
        curr_pos = p0.copy()
        curr_norm = norm.copy()

        strand_start_idx = len(verts)

        for s in range(num_steps + 1):
            t_strand = s / float(num_steps)
            width = root_w * (1.0 - t_strand) + tip_w * t_strand

            # Evolve direction vector with turbulence
            dir_vec = (curr_norm * out_weight + tangent * (1.0 - out_weight)).normalized()
            turb = mathutils.Vector((
                random.uniform(-0.3, 0.3),
                random.uniform(-0.3, 0.3),
                random.uniform(-0.3, 0.3)
            ))
            dir_vec = (dir_vec + turb).normalized()

            # Side vector for ribbon width
            side = dir_vec.cross(curr_norm)
            if side.length < 0.01:
                side = dir_vec.cross(mathutils.Vector((1.0, 0.0, 0.0)))
            side = side.normalized()

            col = get_fiber_color(curr_pos, t_strand, rand_offset)

            # Two vertices per step (ribbon cross section)
            v_left = curr_pos - side * (width * 0.5)
            v_right = curr_pos + side * (width * 0.5)

            verts.append(v_left)
            verts.append(v_right)
            vert_colors.append(col)
            vert_colors.append(col)

            if s < num_steps:
                curr_pos += dir_vec * step_len
                curr_norm = curr_pos.normalized()

        # Construct quad ribbon faces
        for s in range(num_steps):
            r1 = strand_start_idx + s * 2
            r2 = strand_start_idx + (s + 1) * 2
            faces.append((r1, r1 + 1, r2 + 1, r2))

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
    """Generates the inner coconut shell core underneath the fibers."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=36, v_segments=28, radius=1.0)

    for v in bm.verts:
        x = v.co.x * 0.108
        y = v.co.y * 0.106
        z = v.co.z * 0.123
        pos = mathutils.Vector((x, y, z))

        # Micro surface distortion
        pos += pos.normalized() * random.uniform(-0.001, 0.001)
        v.co = pos

    mesh = bpy.data.meshes.new("CoconutShellMesh")
    bm.to_mesh(mesh)
    bm.free()

    # Assign dark woody vertex colors
    color_attr = mesh.color_attributes.new(name="Color", type='FLOAT_COLOR', domain='POINT')
    shell_colors = []
    for v in mesh.vertices:
        c = random.uniform(0.85, 1.15)
        shell_colors.extend([0.16 * c, 0.09 * c, 0.04 * c, 1.0])
    color_attr.data.foreach_set('color', shell_colors)

    shell_obj = bpy.data.objects.new("CoconutShell", mesh)
    return shell_obj

def create_coir_material():
    """Creates procedural material using geometry vertex color attribute."""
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

    node_bsdf.inputs['Roughness'].default_value = 0.85

    return mat

# --- Build Assembly ---
shell_obj = create_inner_shell()
fibers_obj = generate_coir_fibers()

scene_collection = bpy.context.scene.collection
scene_collection.objects.link(shell_obj)
scene_collection.objects.link(fibers_obj)

# Create and assign material
coir_mat = create_coir_material()
shell_obj.data.materials.append(coir_mat)
fibers_obj.data.materials.append(coir_mat)

# Join shell and fibers into single object
bpy.ops.object.select_all(action='DESELECT')
shell_obj.select_set(True)
fibers_obj.select_set(True)
bpy.context.view_layer.objects.active = fibers_obj
bpy.ops.object.join()

coconut_obj = bpy.context.active_object
coconut_obj.name = "HairyCoconut"
coconut_obj.location = (0.0, 0.0, 0.0)

# Smooth shading for faces
mesh = coconut_obj.data
for poly in mesh.polygons:
    poly.use_smooth = True
mesh.update()
