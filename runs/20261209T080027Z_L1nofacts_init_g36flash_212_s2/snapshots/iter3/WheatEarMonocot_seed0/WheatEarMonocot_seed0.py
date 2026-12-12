import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear existing objects in scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

# Set random seed for repeatable procedural generation
random.seed(42)

# Create new BMesh for wheat ear assembly
bm = bmesh.new()
color_layer = bm.loops.layers.color.new("Color")

TOTAL_HEIGHT = 0.32  # 32 cm total height

def get_rachis_transform(z_norm):
    """
    Calculates position, rotation matrix, and tangent for the curved stem/rachis.
    Applies a smooth, graceful upward curve along the main Z axis.
    """
    z = z_norm * TOTAL_HEIGHT
    
    # Continuous arching curve along the stem
    curve_factor = z_norm ** 1.6
    x = 0.048 * curve_factor
    y = 0.016 * math.sin(z_norm * math.pi * 0.85) * curve_factor
    
    # Derivatives for exact tangent calculation
    dx_dz = (0.048 * 1.6 * (z_norm ** 0.6)) / TOTAL_HEIGHT
    dy_dz = (0.016 * math.pi * 0.85 * math.cos(z_norm * math.pi * 0.85) * curve_factor +
             0.016 * math.sin(z_norm * math.pi * 0.85) * 1.6 * (z_norm ** 0.6)) / TOTAL_HEIGHT
    
    pos = Vector((x, y, z))
    tangent = Vector((dx_dz, dy_dz, 1.0)).normalized()
    
    up = Vector((0, 0, 1))
    if abs(tangent.dot(up)) > 0.999:
        normal = Vector((1, 0, 0))
    else:
        normal = tangent.cross(up).cross(tangent).normalized()
    binormal = tangent.cross(normal).normalized()
    
    rot_mat = Matrix((
        (normal.x, binormal.x, tangent.x),
        (normal.y, binormal.y, tangent.y),
        (normal.z, binormal.z, tangent.z)
    ))
    return pos, rot_mat, tangent


def build_rachis(bm, color_layer):
    """Generates the central curved stem (rachis) with visible internode ridges."""
    segments = 60
    sides = 10
    prev_ring = []
    stem_color = (0.42, 0.48, 0.22, 1.0)  # Muted green-gold stem

    for i in range(segments + 1):
        z_norm = i / segments
        pos, rot_mat, _ = get_rachis_transform(z_norm)

        # Stem thickness profile (tapers slightly toward tip, with subtle nodes)
        if z_norm < 0.28:
            rad = 0.0022 * (1.0 - 0.15 * (z_norm / 0.28))
        else:
            t_head = (z_norm - 0.28) / 0.72
            # Subtle node swelling along the rachis
            node_bump = 0.0002 * math.sin(t_head * math.pi * 22) ** 4
            rad = 0.0018 * (1.0 - 0.50 * t_head) + node_bump

        normal = rot_mat @ Vector((1, 0, 0))
        binormal = rot_mat @ Vector((0, 1, 0))

        ring = []
        for s in range(sides):
            angle = (s / sides) * 2 * math.pi
            offset = (normal * math.cos(angle) + binormal * math.sin(angle)) * rad
            v = bm.verts.new(pos + offset)
            ring.append(v)

        if prev_ring:
            for s in range(sides):
                s_next = (s + 1) % sides
                f = bm.faces.new((prev_ring[s], prev_ring[s_next], ring[s_next], ring[s]))
                f.smooth = True
                for loop in f.loops:
                    loop[color_layer] = stem_color

        prev_ring = ring


def add_plump_chaff_hull(bm, matrix, width, height, depth, color, color_layer):
    """
    Generates a distinctly plump, bulbous boat-shaped chaff hull (glume/lemma)
    featuring a strong dorsal keel and rounded convex belly.
    """
    rows = 11
    cols = 9
    verts_grid = []

    for r in range(rows):
        v = r / (rows - 1)
        row_verts = []

        # Teardrop envelope: expands quickly at base, plump midsection, tapering tip
        w_factor = math.sin(math.pi * (v ** 0.5)) * (1.0 - 0.18 * v)
        d_factor = math.sin(math.pi * (v ** 0.4)) * (1.0 - 0.12 * v)

        w = width * w_factor
        d = depth * d_factor

        for c in range(cols):
            u = (c / (cols - 1)) - 0.5  # Range -0.5 to 0.5
            x = u * w * 2.0
            
            # Convex rounded boat hull profile
            y = d * math.cos(u * math.pi)
            if y < 0:
                y = 0.0

            # Pronounced dorsal keel ridge running down the center
            keel = math.cos(u * math.pi) ** 3
            y += depth * 0.40 * keel * math.sin(math.pi * v)

            z = v * height
            local_p = Vector((x, y, z))
            world_p = matrix @ local_p
            vert = bm.verts.new(world_p)
            row_verts.append(vert)
        verts_grid.append(row_verts)

    faces = []
    for r in range(rows - 1):
        for c in range(cols - 1):
            v1 = verts_grid[r][c]
            v2 = verts_grid[r][c + 1]
            v3 = verts_grid[r + 1][c + 1]
            v4 = verts_grid[r + 1][c]
            f = bm.faces.new((v1, v2, v3, v4))
            faces.append(f)

    for f in faces:
        f.smooth = True
        for loop in f.loops:
            loop[color_layer] = color

    return verts_grid[-1][cols // 2]  # Tip vertex for awn attachment


def add_grain_kernel(bm, matrix, size, color_layer):
    """Generates a plump, solid wheat grain kernel nestled within chaff hulls."""
    grain_color = (0.58, 0.48, 0.22, 1.0)
    top_v = bm.verts.new(matrix @ Vector((0, 0, size.z * 0.5)))
    bot_v = bm.verts.new(matrix @ Vector((0, 0, -size.z * 0.5)))

    rings = []
    subd_u = 8
    subd_v = 5

    for iv in range(1, subd_v):
        v_ang = (iv / subd_v) * math.pi
        z = size.z * math.cos(v_ang) * 0.5
        r_slice = math.sin(v_ang)
        ring = []
        for iu in range(subd_u):
            u_ang = (iu / subd_u) * 2 * math.pi
            x = size.x * r_slice * math.cos(u_ang) * 0.5
            y = size.y * r_slice * math.sin(u_ang) * 0.5
            if math.cos(u_ang) > 0.2:  # Ventral crease indentation
                y *= 0.55
            v = bm.verts.new(matrix @ Vector((x, y, z)))
            ring.append(v)
        rings.append(ring)

    for iu in range(subd_u):
        iu_next = (iu + 1) % subd_u
        f = bm.faces.new((top_v, rings[0][iu], rings[0][iu_next]))
        f.smooth = True
        for loop in f.loops:
            loop[color_layer] = grain_color

    for iv in range(len(rings) - 1):
        for iu in range(subd_u):
            iu_next = (iu + 1) % subd_u
            f = bm.faces.new((rings[iv][iu], rings[iv + 1][iu], rings[iv + 1][iu_next], rings[iv][iu_next]))
            f.smooth = True
            for loop in f.loops:
                loop[color_layer] = grain_color

    last_ring = rings[-1]
    for iu in range(subd_u):
        iu_next = (iu + 1) % subd_u
        f = bm.faces.new((bot_v, last_ring[iu_next], last_ring[iu]))
        f.smooth = True
        for loop in f.loops:
            loop[color_layer] = grain_color


def add_awn(bm, start_pos, direction, length, base_rad, color, color_layer, curve_dir):
    """Generates a slender, bristly awn projecting smoothly from a lemma tip."""
    segments = 12
    sides = 4
    prev_ring = []

    path_points = []
    for i in range(segments + 1):
        t = i / segments
        pos = start_pos + direction * (length * t) + curve_dir * (0.010 * (t ** 1.6))
        rad = base_rad * (1.0 - 0.88 * t)
        path_points.append((pos, rad, t))

    for i, (pos, rad, t) in enumerate(path_points):
        if i < segments:
            tangent = (path_points[i + 1][0] - pos).normalized()
        else:
            tangent = (pos - path_points[i - 1][0]).normalized()

        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.9:
            normal = Vector((1, 0, 0))
        else:
            normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()

        ring = []
        for s in range(sides):
            angle = (s / sides) * 2 * math.pi + (math.pi / 4)
            offset = (normal * math.cos(angle) + binormal * math.sin(angle)) * rad
            v = bm.verts.new(pos + offset)
            ring.append(v)

        if prev_ring:
            for s in range(sides):
                s_next = (s + 1) % sides
                f = bm.faces.new((prev_ring[s], prev_ring[s_next], ring[s_next], ring[s]))
                f.smooth = True
                # Color gradient from green-gold base to pale golden awn tip
                awn_color = (
                    color[0] + (0.75 - color[0]) * t,
                    color[1] + (0.68 - color[1]) * t,
                    color[2] + (0.38 - color[2]) * t,
                    1.0
                )
                for loop in f.loops:
                    loop[color_layer] = awn_color

        prev_ring = ring


# --- 1. Build Central Curved Stem ---
build_rachis(bm, color_layer)

# --- 2. Build Tightly Packed Overlapping Spikelets (Distichous Wheat Ear Structure) ---
num_nodes = 24  # Distichous levels along spike
ear_start_norm = 0.28
ear_end_norm = 0.96

glume_color = (0.62, 0.55, 0.25, 1.0)
lemma_color = (0.67, 0.59, 0.27, 1.0)

for i in range(num_nodes):
    t = i / (num_nodes - 1)
    z_norm = ear_start_norm + t * (ear_end_norm - ear_start_norm)
    pos, rot_mat, rachis_tangent = get_rachis_transform(z_norm)

    # Spikelet size envelope (plump midsection, smooth tapering toward ends)
    if t < 0.15:
        scale = 0.60 + 0.40 * (t / 0.15)
    elif t > 0.75:
        scale = 1.0 - 0.55 * ((t - 0.75) / 0.25) ** 1.1
    else:
        scale = 1.0
    scale = max(0.40, min(1.05, scale))

    # Alternate left-right distichous arrangement along rachis
    side = 1.0 if (i % 2 == 0) else -1.0
    side_angle = math.radians(90.0 * side)
    tilt_up = math.radians(30.0 - 12.0 * t + random.uniform(-1.5, 1.5))
    yaw_twist = math.radians(12.0 * side + random.uniform(-2.0, 2.0))

    local_rot = (
        Matrix.Rotation(side_angle, 4, 'Z') @
        Matrix.Rotation(tilt_up, 4, 'X') @
        Matrix.Rotation(yaw_twist, 4, 'Y')
    )
    sp_matrix = Matrix.Translation(pos) @ rot_mat.to_4x4() @ local_rot

    # Dimensions for plump chaff bodies
    chaff_w = 0.0090 * scale   # Width of chaff
    chaff_h = 0.0210 * scale   # Height of chaff hull
    chaff_d = 0.0065 * scale   # Plump depth thickness

    # --- OUTER GLUMES (Two thick cupping boat hulls at base of spikelet) ---
    g1_mat = sp_matrix @ Matrix.Translation(Vector((-0.0025 * scale, 0.0010 * scale, 0))) @ Matrix.Rotation(math.radians(-14), 4, 'Y')
    add_plump_chaff_hull(bm, g1_mat, width=chaff_w * 0.9, height=chaff_h * 0.82, depth=chaff_d * 0.85, color=glume_color, color_layer=color_layer)

    g2_mat = sp_matrix @ Matrix.Translation(Vector((0.0025 * scale, -0.0010 * scale, 0))) @ Matrix.Rotation(math.radians(14), 4, 'Y') @ Matrix.Rotation(math.radians(180), 4, 'Z')
    add_plump_chaff_hull(bm, g2_mat, width=chaff_w * 0.9, height=chaff_h * 0.82, depth=chaff_d * 0.85, color=glume_color, color_layer=color_layer)

    # --- INNER FLORETS / GRAIN KERNELS (Plump boat-shaped lemmas + grains) ---
    
    # Primary Floret 1 (Left side floret)
    f1_mat = sp_matrix @ Matrix.Translation(Vector((-0.0015 * scale, 0.0018 * scale, 0.003 * scale))) @ Matrix.Rotation(math.radians(-7), 4, 'Y')
    f1_tip = add_plump_chaff_hull(bm, f1_mat, width=chaff_w, height=chaff_h, depth=chaff_d, color=lemma_color, color_layer=color_layer)
    add_grain_kernel(bm, f1_mat @ Matrix.Translation(Vector((0, 0.0015 * scale, 0.008 * scale))), size=Vector((0.0055 * scale, 0.0045 * scale, 0.012 * scale)), color_layer=color_layer)

    awn1_dir = (sp_matrix.to_3x3() @ Vector((-0.08, 0.12, 0.98))).normalized()
    curve1_dir = (sp_matrix.to_3x3() @ Vector((0.18, 0.15, 0.10))).normalized()
    add_awn(bm, f1_tip.co, awn1_dir, length=0.046 * scale, base_rad=0.00042 * scale, color=lemma_color, color_layer=color_layer, curve_dir=curve1_dir)

    # Primary Floret 2 (Right side floret)
    f2_mat = sp_matrix @ Matrix.Translation(Vector((0.0015 * scale, -0.0006 * scale, 0.003 * scale))) @ Matrix.Rotation(math.radians(7), 4, 'Y') @ Matrix.Rotation(math.radians(175), 4, 'Z')
    f2_tip = add_plump_chaff_hull(bm, f2_mat, width=chaff_w, height=chaff_h, depth=chaff_d, color=lemma_color, color_layer=color_layer)
    add_grain_kernel(bm, f2_mat @ Matrix.Translation(Vector((0, 0.0015 * scale, 0.008 * scale))), size=Vector((0.0055 * scale, 0.0045 * scale, 0.012 * scale)), color_layer=color_layer)

    awn2_dir = (sp_matrix.to_3x3() @ Vector((0.08, -0.12, 0.98))).normalized()
    curve2_dir = (sp_matrix.to_3x3() @ Vector((-0.18, -0.15, 0.10))).normalized()
    add_awn(bm, f2_tip.co, awn2_dir, length=0.048 * scale, base_rad=0.00042 * scale, color=lemma_color, color_layer=color_layer, curve_dir=curve2_dir)

    # Secondary Central Floret 3 (Tucked center floret for heavy plump look)
    if scale > 0.65:
        f3_mat = sp_matrix @ Matrix.Translation(Vector((0, 0.0010 * scale, 0.006 * scale))) @ Matrix.Rotation(math.radians(4), 4, 'X')
        f3_tip = add_plump_chaff_hull(bm, f3_mat, width=chaff_w * 0.85, height=chaff_h * 0.90, depth=chaff_d * 0.85, color=lemma_color, color_layer=color_layer)
        add_grain_kernel(bm, f3_mat @ Matrix.Translation(Vector((0, 0.0012 * scale, 0.007 * scale))), size=Vector((0.0048 * scale, 0.0040 * scale, 0.010 * scale)), color_layer=color_layer)

        awn3_dir = (sp_matrix.to_3x3() @ Vector((0, 0.05, 0.99))).normalized()
        curve3_dir = (sp_matrix.to_3x3() @ Vector((0, 0.20, 0.10))).normalized()
        add_awn(bm, f3_tip.co, awn3_dir, length=0.042 * scale, base_rad=0.00038 * scale, color=lemma_color, color_layer=color_layer, curve_dir=curve3_dir)


# --- 3. Terminal Apex Spikelet ---
top_pos, top_rot, _ = get_rachis_transform(0.975)
top_matrix = Matrix.Translation(top_pos) @ top_rot.to_4x4() @ Matrix.Rotation(math.radians(5), 4, 'X')
scale_top = 0.45

term_l = add_plump_chaff_hull(bm, top_matrix @ Matrix.Translation(Vector((-0.0008, 0, 0))), width=0.0065 * scale_top, height=0.016 * scale_top, depth=0.0045 * scale_top, color=lemma_color, color_layer=color_layer)
term_r = add_plump_chaff_hull(bm, top_matrix @ Matrix.Translation(Vector((0.0008, 0, 0))) @ Matrix.Rotation(math.radians(180), 4, 'Z'), width=0.0065 * scale_top, height=0.016 * scale_top, depth=0.0045 * scale_top, color=lemma_color, color_layer=color_layer)

top_awn_dir = (top_rot @ Vector((0, 0.04, 0.99))).normalized()
top_curve1 = (top_rot @ Vector((0.15, 0.12, 0.10))).normalized()
top_curve2 = (top_rot @ Vector((-0.15, -0.12, 0.10))).normalized()
add_awn(bm, term_l.co, top_awn_dir, length=0.038, base_rad=0.00032, color=lemma_color, color_layer=color_layer, curve_dir=top_curve1)
add_awn(bm, term_r.co, top_awn_dir, length=0.040, base_rad=0.00032, color=lemma_color, color_layer=color_layer, curve_dir=top_curve2)


# --- 4. Finalize Mesh and Apply Material ---
mesh = bpy.data.meshes.new("Wheat_Ear_Mesh")
bm.to_mesh(mesh)
bm.free()

mesh_obj = bpy.data.objects.new("Wheat_Ear", mesh)
bpy.context.collection.objects.link(mesh_obj)

# Create Procedural Material using Vertex Color Attribute
mat = bpy.data.materials.new(name="Wheat_Gold_Green")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

output_node = nodes.new(type='ShaderNodeOutputMaterial')
principled = nodes.new(type='ShaderNodeBsdfPrincipled')
attr_node = nodes.new(type='ShaderNodeAttribute')
attr_node.attribute_name = "Color"

principled.inputs['Roughness'].default_value = 0.45

# Compatible handling of Subsurface property across Blender versions
if 'Subsurface Weight' in principled.inputs:
    principled.inputs['Subsurface Weight'].default_value = 0.12
elif 'Subsurface' in principled.inputs:
    principled.inputs['Subsurface'].default_value = 0.12

links.new(attr_node.outputs['Color'], principled.inputs['Base Color'])
links.new(principled.outputs['BSDF'], output_node.inputs['Surface'])

mesh_obj.data.materials.append(mat)
mesh.update()
