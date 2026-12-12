import bpy
import bmesh
import math
import mathutils

# -----------------------------------------------------------------------------
# 1. Clear Default Scene & Initialize
# -----------------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)

# Ensure 3D cursor is at origin
bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)

# Set render engine to Blender 5.0 standard EEVEE
bpy.context.scene.render.engine = 'BLENDER_EEVEE'


# -----------------------------------------------------------------------------
# 2. Material Helper
# -----------------------------------------------------------------------------
def create_principled_material(name, color, metallic=0.0, roughness=0.5):
    mat = bpy.data.materials.new(name=name)
    if mat.node_tree:
        nodes = mat.node_tree.nodes
        bsdf = nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = color
            bsdf.inputs["Metallic"].default_value = metallic
            bsdf.inputs["Roughness"].default_value = roughness
    return mat

# Charcoal Frame Material (Dark Slate / Charcoal)
mat_charcoal = create_principled_material(
    name="Mat_DarkCharcoalFrame",
    color=(0.04, 0.04, 0.045, 1.0),
    metallic=0.15,
    roughness=0.45
)

# Copper / Rose-Gold Louver Material
mat_copper = create_principled_material(
    name="Mat_CopperRoseGoldLouvers",
    color=(0.86, 0.42, 0.30, 1.0),
    metallic=0.95,
    roughness=0.22
)

# Hardware Material (Polished Rose-Gold Accent)
mat_hardware = create_principled_material(
    name="Mat_CopperHardware",
    color=(0.90, 0.52, 0.35, 1.0),
    metallic=0.98,
    roughness=0.15
)


# -----------------------------------------------------------------------------
# 3. Geometry Helpers (bmesh)
# -----------------------------------------------------------------------------
def generate_arch_path(radius, height_straight, num_arch_segments=40, num_leg_segments=16):
    """
    Generates a 3D path (points and unit tangents) for an inverted U arch.
    Starts at bottom-left, goes up, curves over the arch, and down right.
    """
    path = []
    tangents = []
    
    # Left vertical leg (bottom to arch start)
    for i in range(num_leg_segments):
        z = height_straight * (i / num_leg_segments)
        path.append(mathutils.Vector((-radius, 0.0, z)))
        tangents.append(mathutils.Vector((0.0, 0.0, 1.0)))
        
    # Semi-circular arch top (theta from pi to 0)
    for i in range(num_arch_segments + 1):
        theta = math.pi * (1.0 - i / num_arch_segments)
        x = radius * math.cos(theta)
        z = height_straight + radius * math.sin(theta)
        path.append(mathutils.Vector((x, 0.0, z)))
        tx = math.sin(theta)
        tz = -math.cos(theta)
        tangents.append(mathutils.Vector((tx, 0.0, tz)).normalized())
        
    # Right vertical leg (arch end to bottom)
    for i in range(1, num_leg_segments + 1):
        z = height_straight * (1.0 - i / num_leg_segments)
        path.append(mathutils.Vector((radius, 0.0, z)))
        tangents.append(mathutils.Vector((0.0, 0.0, -1.0)))
        
    return path, tangents


def create_profile_sweep(bm, path_points, path_tangents, profile_uvs, smooth_faces=True):
    """
    Sweeps a 2D profile (u=outward in XZ plane, v=depth in Y) along a 3D path.
    """
    grid_verts = []
    for p, T in zip(path_points, path_tangents):
        # Outward normal in XZ plane
        N = mathutils.Vector((-T.z, 0.0, T.x))
        Y_dir = mathutils.Vector((0.0, 1.0, 0.0))
        row = []
        for u, v in profile_uvs:
            co = p + u * N + v * Y_dir
            row.append(bm.verts.new(co))
        grid_verts.append(row)
    
    faces = []
    for i in range(len(grid_verts) - 1):
        r1 = grid_verts[i]
        r2 = grid_verts[i + 1]
        for j in range(len(profile_uvs) - 1):
            v1 = r1[j]
            v2 = r1[j + 1]
            v3 = r2[j + 1]
            v4 = r2[j]
            f = bm.faces.new((v1, v2, v3, v4))
            f.smooth = smooth_faces
            faces.append(f)
            
    # Cap path ends (bottom left and bottom right)
    cap_left = bm.faces.new(grid_verts[0])
    cap_right = bm.faces.new(reversed(grid_verts[-1]))
    cap_left.smooth = False
    cap_right.smooth = False
    
    return faces


def add_box(bm, center, size, rotation_euler=None, smooth=False):
    dx, dy, dz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
    local_verts = [
        mathutils.Vector((-dx, -dy, -dz)),
        mathutils.Vector(( dx, -dy, -dz)),
        mathutils.Vector(( dx,  dy, -dz)),
        mathutils.Vector((-dx,  dy, -dz)),
        mathutils.Vector((-dx, -dy,  dz)),
        mathutils.Vector(( dx, -dy,  dz)),
        mathutils.Vector(( dx,  dy,  dz)),
        mathutils.Vector((-dx,  dy,  dz)),
    ]
    
    rot_mat = rotation_euler.to_matrix() if rotation_euler else mathutils.Matrix.Identity(3)
    
    bm_verts = []
    for v in local_verts:
        co = center + rot_mat @ v
        bm_verts.append(bm.verts.new(co))
        
    faces_idx = [
        (0, 3, 2, 1), # bottom
        (4, 5, 6, 7), # top
        (0, 1, 5, 4), # front (+Y / -Y depending on normal)
        (2, 3, 7, 6), # back
        (0, 4, 7, 3), # left
        (1, 2, 6, 5), # right
    ]
    bm_faces = []
    for f in faces_idx:
        face = bm.faces.new([bm_verts[i] for i in f])
        face.smooth = smooth
        bm_faces.append(face)
    return bm_verts, bm_faces


def add_cylinder(bm, p1, p2, radius, segments=16, smooth=True):
    v_dir = p2 - p1
    height = v_dir.length
    if height < 1e-6:
        return [], []
    
    axis = v_dir.normalized()
    if abs(axis.z) < 0.9:
        perp = axis.cross(mathutils.Vector((0, 0, 1))).normalized()
    else:
        perp = axis.cross(mathutils.Vector((1, 0, 0))).normalized()
    binormal = axis.cross(perp).normalized()
    
    ring1, ring2 = [], []
    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        off = radius * (math.cos(angle) * perp + math.sin(angle) * binormal)
        ring1.append(bm.verts.new(p1 + off))
        ring2.append(bm.verts.new(p2 + off))
        
    faces = []
    for i in range(segments):
        i_next = (i + 1) % segments
        f = bm.faces.new((ring1[i], ring1[i_next], ring2[i_next], ring2[i]))
        f.smooth = smooth
        faces.append(f)
        
    c1 = bm.faces.new(reversed(ring1))
    c2 = bm.faces.new(ring2)
    c1.smooth = False
    c2.smooth = False
    faces.extend([c1, c2])
    return ring1 + ring2, faces


# -----------------------------------------------------------------------------
# 4. Build Object 1: Dark Charcoal Frame Assembly
# -----------------------------------------------------------------------------
bm_frame = bmesh.new()

# Dimensions
H_STRAIGHT = 2.2
R_CASING_PATH = 0.69
R_INNER_FRAME = 0.69

# 4.1 Outer Arch Moulding Casing
path_casing, tang_casing = generate_arch_path(R_CASING_PATH, H_STRAIGHT, num_arch_segments=48)
profile_casing = [
    (0.00, -0.06), # Back inner corner
    (0.00,  0.06), # Front inner corner
    (0.02,  0.06), # Front step
    (0.02,  0.04), # Recess step
    (0.05,  0.04), # Facet
    (0.08,  0.025),# Bevel facet
    (0.11,  0.02), # Outer face
    (0.12,  0.00), # Bevel edge
    (0.12, -0.06), # Back outer corner
]
create_profile_sweep(bm_frame, path_casing, tang_casing, profile_casing, smooth_faces=True)

# 4.2 Inner Door Arch Sub-Frame
path_inner, tang_inner = generate_arch_path(R_INNER_FRAME, H_STRAIGHT, num_arch_segments=48)
profile_inner_frame = [
    (-0.06, -0.04),
    (-0.06,  0.04),
    ( 0.00,  0.04),
    ( 0.00, -0.04),
]
create_profile_sweep(bm_frame, path_inner, tang_inner, profile_inner_frame, smooth_faces=False)

# 4.3 Central Vertical Mullion / Stile
stile_height = H_STRAIGHT + R_INNER_FRAME
add_box(
    bm_frame,
    center=mathutils.Vector((0.0, 0.0, stile_height * 0.5)),
    size=(0.07, 0.08, stile_height),
    smooth=False
)

# 4.4 Bottom Rails (Left & Right Door Leaves)
rail_width = 0.63 - 0.035
rail_center_left = -0.035 - rail_width * 0.5
rail_center_right = 0.035 + rail_width * 0.5
rail_height = 0.18

add_box(
    bm_frame,
    center=mathutils.Vector((rail_center_left, 0.0, rail_height * 0.5)),
    size=(rail_width, 0.08, rail_height),
    smooth=False
)
add_box(
    bm_frame,
    center=mathutils.Vector((rail_center_right, 0.0, rail_height * 0.5)),
    size=(rail_width, 0.08, rail_height),
    smooth=False
)

# 4.5 Central Reveal Seam Strip
add_box(
    bm_frame,
    center=mathutils.Vector((0.0, 0.042, H_STRAIGHT * 0.5)),
    size=(0.015, 0.01, H_STRAIGHT),
    smooth=False
)


# -----------------------------------------------------------------------------
# 5. Build Object 2: Copper / Rose-Gold Louver Slats
# -----------------------------------------------------------------------------
bm_louvers = bmesh.new()

# Slats parameters
HALF_DEPTH = 0.024
HALF_THICK = 0.003
TILT_RAD = math.radians(22.0)
COS_T = math.cos(TILT_RAD)
SIN_T = math.sin(TILT_RAD)

# 2D cross-section rotated around X-axis
local_yz_corners = []
for y_raw, z_raw in [(-HALF_DEPTH, -HALF_THICK), (HALF_DEPTH, -HALF_THICK), 
                     (HALF_DEPTH, HALF_THICK), (-HALF_DEPTH, HALF_THICK)]:
    y_rot = y_raw * COS_T - z_raw * SIN_T
    z_rot = y_raw * SIN_T + z_raw * COS_T
    local_yz_corners.append((y_rot, z_rot))

Z_START = 0.19
Z_STEP = 0.036
R_ARCH_INNER = 0.63

z_curr = Z_START
max_z_limit = H_STRAIGHT + R_ARCH_INNER

while z_curr < max_z_limit:
    # Compute X boundaries for Left and Right inset sections at current Z
    if z_curr <= H_STRAIGHT:
        x_outer_left = -0.625
        x_outer_right = 0.625
    else:
        z_over = z_curr - H_STRAIGHT
        if z_over >= R_ARCH_INNER:
            break
        x_arch = math.sqrt(max(0.0, R_ARCH_INNER**2 - z_over**2))
        x_outer_left = max(-0.625, -x_arch + 0.010)
        x_outer_right = min(0.625, x_arch - 0.010)
        
    x_inner_left = -0.040
    x_inner_right = 0.040
    
    # Left Slat
    w_left = x_inner_left - x_outer_left
    if w_left >= 0.03:
        # Build slat box
        v_left = []
        # Vertices at x_outer_left
        for y_r, z_r in local_yz_corners:
            v_left.append(bm_louvers.verts.new((x_outer_left, y_r, z_curr + z_r)))
        # Vertices at x_inner_left
        for y_r, z_r in local_yz_corners:
            v_left.append(bm_louvers.verts.new((x_inner_left, y_r, z_curr + z_r)))
            
        faces_left = [
            (v_left[3], v_left[2], v_left[1], v_left[0]),
            (v_left[4], v_left[5], v_left[6], v_left[7]),
            (v_left[0], v_left[1], v_left[5], v_left[4]),
            (v_left[1], v_left[2], v_left[6], v_left[5]),
            (v_left[2], v_left[3], v_left[7], v_left[6]),
            (v_left[3], v_left[0], v_left[4], v_left[7]),
        ]
        for f_verts in faces_left:
            f = bm_louvers.faces.new(f_verts)
            f.smooth = False

    # Right Slat
    w_right = x_outer_right - x_inner_right
    if w_right >= 0.03:
        v_right = []
        for y_r, z_r in local_yz_corners:
            v_right.append(bm_louvers.verts.new((x_inner_right, y_r, z_curr + z_r)))
        for y_r, z_r in local_yz_corners:
            v_right.append(bm_louvers.verts.new((x_outer_right, y_r, z_curr + z_r)))
            
        faces_right = [
            (v_right[3], v_right[2], v_right[1], v_right[0]),
            (v_right[4], v_right[5], v_right[6], v_right[7]),
            (v_right[0], v_right[1], v_right[5], v_right[4]),
            (v_right[1], v_right[2], v_right[6], v_right[5]),
            (v_right[2], v_right[3], v_right[7], v_right[6]),
            (v_right[3], v_right[0], v_right[4], v_right[7]),
        ]
        for f_verts in faces_right:
            f = bm_louvers.faces.new(f_verts)
            f.smooth = False

    z_curr += Z_STEP


# -----------------------------------------------------------------------------
# 6. Build Object 3: Copper Hardware & Accents
# -----------------------------------------------------------------------------
bm_hardware = bmesh.new()

# 6.1 Handles (Modern Vertical Pull Bars)
for x_side in [-0.075, 0.075]:
    # Front Main Handle Bar
    add_cylinder(
        bm_hardware,
        p1=mathutils.Vector((x_side, 0.085, 0.90)),
        p2=mathutils.Vector((x_side, 0.085, 1.35)),
        radius=0.012,
        segments=20,
        smooth=True
    )
    # Front Standoff Supports
    add_cylinder(
        bm_hardware,
        p1=mathutils.Vector((x_side, 0.035, 1.30)),
        p2=mathutils.Vector((x_side, 0.085, 1.30)),
        radius=0.008,
        segments=16,
        smooth=True
    )
    add_cylinder(
        bm_hardware,
        p1=mathutils.Vector((x_side, 0.035, 0.95)),
        p2=mathutils.Vector((x_side, 0.085, 0.95)),
        radius=0.008,
        segments=16,
        smooth=True
    )
    
    # Back Main Handle Bar
    add_cylinder(
        bm_hardware,
        p1=mathutils.Vector((x_side, -0.085, 0.90)),
        p2=mathutils.Vector((x_side, -0.085, 1.35)),
        radius=0.012,
        segments=20,
        smooth=True
    )
    # Back Standoff Supports
    add_cylinder(
        bm_hardware,
        p1=mathutils.Vector((x_side, -0.035, 1.30)),
        p2=mathutils.Vector((x_side, -0.085, 1.30)),
        radius=0.008,
        segments=16,
        smooth=True
    )
    add_cylinder(
        bm_hardware,
        p1=mathutils.Vector((x_side, -0.035, 0.95)),
        p2=mathutils.Vector((x_side, -0.085, 0.95)),
        radius=0.008,
        segments=16,
        smooth=True
    )

    # Keyhole Escutcheon Plates
    add_box(
        bm_hardware,
        center=mathutils.Vector((x_side, 0.042, 0.82)),
        size=(0.04, 0.008, 0.07),
        smooth=False
    )
    add_box(
        bm_hardware,
        center=mathutils.Vector((x_side, -0.042, 0.82)),
        size=(0.04, 0.008, 0.07),
        smooth=False
    )
    # Key Cylinder detail
    add_cylinder(
        bm_hardware,
        p1=mathutils.Vector((x_side, 0.040, 0.82)),
        p2=mathutils.Vector((x_side, 0.048, 0.82)),
        radius=0.008,
        segments=16,
        smooth=True
    )

# 6.2 Door Hinges
hinge_heights = [0.35, 1.25, 2.05]
for z_h in hinge_heights:
    for x_h in [-0.685, 0.685]:
        add_cylinder(
            bm_hardware,
            p1=mathutils.Vector((x_h, 0.045, z_h - 0.05)),
            p2=mathutils.Vector((x_h, 0.045, z_h + 0.05)),
            radius=0.010,
            segments=16,
            smooth=True
        )
        add_box(
            bm_hardware,
            center=mathutils.Vector((x_h, 0.025, z_h)),
            size=(0.04, 0.035, 0.08),
            smooth=False
        )

# 6.3 Ground Threshold Plate
add_box(
    bm_hardware,
    center=mathutils.Vector((0.0, 0.0, 0.008)),
    size=(1.62, 0.22, 0.016),
    smooth=False
)


# -----------------------------------------------------------------------------
# 7. Convert BMesh to Blender Objects & Assign Materials
# -----------------------------------------------------------------------------

# Mesh 1: Charcoal Frame
mesh_frame = bpy.data.meshes.new("Mesh_DarkCharcoalFrame")
bm_frame.to_mesh(mesh_frame)
bm_frame.free()
obj_frame = bpy.data.objects.new("Arched_Door_Frame", mesh_frame)
obj_frame.data.materials.append(mat_charcoal)
bpy.context.scene.collection.objects.link(obj_frame)

# Mesh 2: Copper Louver Slats
mesh_louvers = bpy.data.meshes.new("Mesh_CopperLouvers")
bm_louvers.to_mesh(mesh_louvers)
bm_louvers.free()
obj_louvers = bpy.data.objects.new("Copper_Louver_Slats", mesh_louvers)
obj_louvers.data.materials.append(mat_copper)
bpy.context.scene.collection.objects.link(obj_louvers)

# Mesh 3: Copper Hardware
mesh_hardware = bpy.data.meshes.new("Mesh_CopperHardware")
bm_hardware.to_mesh(mesh_hardware)
bm_hardware.free()
obj_hardware = bpy.data.objects.new("Door_Hardware", mesh_hardware)
obj_hardware.data.materials.append(mat_hardware)
bpy.context.scene.collection.objects.link(obj_hardware)

# Set frame object as active
bpy.context.view_layer.objects.active = obj_frame
obj_frame.select_set(True)
obj_louvers.select_set(True)
obj_hardware.select_set(True)
