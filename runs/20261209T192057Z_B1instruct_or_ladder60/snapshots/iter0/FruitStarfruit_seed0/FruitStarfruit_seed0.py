import math
import random
import bpy
import bmesh
import mathutils
from mathutils import Vector, Color

# Clear existing objects and materials
bpy.ops.wm.read_factory_settings(use_empty=True)
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

def fill_boundary_with_quad_grid(bm, boundary_verts, flip_normals=False):
    """Fills a closed loop of 4 * N boundary vertices with an N x N quad grid using Coons patch interpolation."""
    num_verts = len(boundary_verts)
    assert num_verts % 4 == 0, "Boundary must have 4 * N vertices"
    N = num_verts // 4

    grid_verts = [[None for _ in range(N + 1)] for _ in range(N + 1)]

    # Edge 0 (Bottom): j=0, i from 0 to N-1
    for i in range(N):
        grid_verts[i][0] = boundary_verts[i]

    # Edge 1 (Right): i=N, j from 0 to N-1
    for j in range(N):
        grid_verts[N][j] = boundary_verts[N + j]

    # Edge 2 (Top): j=N, i from N down to 1
    for i_idx in range(N):
        i = N - i_idx
        grid_verts[i][N] = boundary_verts[2 * N + i_idx]

    # Edge 3 (Left): i=0, j from N down to 1
    for j_idx in range(N):
        j = N - j_idx
        grid_verts[0][j] = boundary_verts[3 * N + j_idx]

    def get_pos(v):
        return v.co.copy()

    p00 = get_pos(grid_verts[0][0])
    pN0 = get_pos(grid_verts[N][0])
    pNN = get_pos(grid_verts[N][N])
    p0N = get_pos(grid_verts[0][N])

    # Create interior vertices
    for i in range(1, N):
        s = i / N
        p_bot = get_pos(grid_verts[i][0])
        p_top = get_pos(grid_verts[i][N])

        for j in range(1, N):
            t = j / N
            p_left = get_pos(grid_verts[0][j])
            p_right = get_pos(grid_verts[N][j])

            # Transfinite Coons patch interpolation formula
            pos = (
                (1 - t) * p_bot + t * p_top +
                (1 - s) * p_left + s * p_right -
                (
                    (1 - s) * (1 - t) * p00 +
                    s * (1 - t) * pN0 +
                    (1 - s) * t * p0N +
                    s * t * pNN
                )
            )
            grid_verts[i][j] = bm.verts.new(pos)

    # Create quad faces
    for i in range(N):
        for j in range(N):
            v00 = grid_verts[i][j]
            v10 = grid_verts[i + 1][j]
            v11 = grid_verts[i + 1][j + 1]
            v01 = grid_verts[i][j + 1]

            if flip_normals:
                bm.faces.new((v00, v01, v11, v10))
            else:
                bm.faces.new((v00, v10, v11, v01))


# ==============================================================================
# BUILD STARFRUIT BODY MESH
# ==============================================================================

body_mesh = bpy.data.meshes.new("Starfruit_Body_Mesh")
body_obj = bpy.data.objects.new("Starfruit_Body", body_mesh)
bpy.context.scene.collection.objects.link(body_obj)

bm = bmesh.new()

NZ = 36          # Number of longitudinal rings
NTHETA = 40      # 5 lobes * 8 vertices per lobe = 40 vertices per ring
HALF_LEN = 1.15

grid_verts = []

for iz in range(NZ):
    v_factor = iz / (NZ - 1)
    z_raw = -HALF_LEN + v_factor * (2.0 * HALF_LEN)
    uz = z_raw / HALF_LEN  # Range [-1, 1]

    # Clamped envelope factor for body width
    uz_clamp = max(-0.96, min(0.96, uz))
    width_scale = math.pow(1.0 - uz_clamp**2, 0.38) * (1.0 - 0.05 * uz) + 0.04

    # Star lobe depth factor fading smoothly near ends
    star_depth = max(0.0, 1.0 - abs(uz)**5.0)

    # Gentle natural twist along length
    twist = 0.12 * math.sin(math.pi * uz / 1.8)

    # Organic subtle asymmetry along center line
    bend_x = 0.04 * (1.0 - uz**2) * math.sin(math.pi * uz)
    bend_y = 0.02 * (1.0 - uz**2) * math.cos(math.pi * uz)

    ring = []
    for itheta in range(NTHETA):
        theta_0 = (2.0 * math.pi * itheta) / NTHETA
        theta = theta_0 + twist

        # 5 star lobes
        alpha = 5.0 * theta
        t_lobe = (math.cos(alpha) + 1.0) / 2.0  # 1 at ridge peak, 0 at valley bottom

        # Non-linear lobe shape for distinct fins
        f_t = 0.22 * t_lobe + 0.78 * math.pow(t_lobe, 2.3)

        R_min = 0.42
        R_max = 1.12
        R_star = R_min + (R_max - R_min) * f_t
        R_circle = (R_min + R_max) * 0.52

        R = width_scale * (R_circle + star_depth * (R_star - R_circle))

        z_pos = z_raw
        # Create top stem cavity depression
        if uz > 0.85:
            cavity_factor = ((uz - 0.85) / 0.15)**2
            z_pos -= 0.16 * cavity_factor * (1.0 - (R / 1.2))

        x = R * math.cos(theta) + bend_x
        y = R * math.sin(theta) + bend_y

        v = bm.verts.new((x, y, z_pos))
        ring.append(v)

    grid_verts.append(ring)

# Create quad faces between rings
for iz in range(NZ - 1):
    for itheta in range(NTHETA):
        itheta_next = (itheta + 1) % NTHETA
        v1 = grid_verts[iz][itheta]
        v2 = grid_verts[iz][itheta_next]
        v3 = grid_verts[iz + 1][itheta_next]
        v4 = grid_verts[iz + 1][itheta]
        bm.faces.new((v1, v2, v3, v4))

# Quad Cap for Bottom End
bottom_ring_0 = grid_verts[0]

# Inset 1
ring_b1 = []
for i, v in enumerate(bottom_ring_0):
    p = v.co * 0.72 + Vector((0, 0, -0.04))
    ring_b1.append(bm.verts.new(p))
for i in range(NTHETA):
    i_next = (i + 1) % NTHETA
    bm.faces.new((bottom_ring_0[i], bottom_ring_0[i_next], ring_b1[i_next], ring_b1[i]))

# Inset 2
ring_b2 = []
for i, v in enumerate(ring_b1):
    p = v.co * 0.45 + Vector((0, 0, -0.02))
    ring_b2.append(bm.verts.new(p))
for i in range(NTHETA):
    i_next = (i + 1) % NTHETA
    bm.faces.new((ring_b1[i], ring_b1[i_next], ring_b2[i_next], ring_b2[i]))

# Fill center of bottom with 10x10 quad grid
fill_boundary_with_quad_grid(bm, ring_b2, flip_normals=True)


# Quad Cap for Top Stem Cavity
top_ring_0 = grid_verts[NZ - 1]

# Inset 1 (Cavity sloping inwards)
ring_t1 = []
for i, v in enumerate(top_ring_0):
    p = v.co * 0.70 + Vector((0, 0, -0.05))
    ring_t1.append(bm.verts.new(p))
for i in range(NTHETA):
    i_next = (i + 1) % NTHETA
    bm.faces.new((top_ring_0[i], ring_t1[i], ring_t1[i_next], top_ring_0[i_next]))

# Inset 2
ring_t2 = []
for i, v in enumerate(ring_t1):
    p = v.co * 0.42 + Vector((0, 0, -0.03))
    ring_t2.append(bm.verts.new(p))
for i in range(NTHETA):
    i_next = (i + 1) % NTHETA
    bm.faces.new((ring_t1[i], ring_t2[i], ring_t2[i_next], ring_t1[i_next]))

# Fill center cavity with 10x10 quad grid
fill_boundary_with_quad_grid(bm, ring_t2, flip_normals=False)

# Smooth shading and recalculate face normals
for f in bm.faces:
    f.smooth = True

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(body_mesh)
bm.free()


# ==============================================================================
# BUILD STEM MESH
# ==============================================================================

stem_mesh = bpy.data.meshes.new("Starfruit_Stem_Mesh")
stem_obj = bpy.data.objects.new("Starfruit_Stem", stem_mesh)
bpy.context.scene.collection.objects.link(stem_obj)

bm_stem = bmesh.new()

STEM_NZ = 12
STEM_NTHETA = 12  # 3 x 4 = 12 boundary verts for clean 3x3 quad grid cap

stem_grid = []
stem_start_z = 0.98
stem_length = 0.38

for iz in range(STEM_NZ):
    tf = iz / (STEM_NZ - 1)
    
    # Stem flare at base, slightly tapering upward
    r_stem = 0.085 * (1.0 - 0.35 * tf + 0.4 * math.exp(-6.0 * tf))
    
    # Curved stem trajectory
    sz = stem_start_z + tf * stem_length
    sx = 0.08 * (tf**1.6)
    sy = 0.04 * (tf**1.4)
    
    stem_twist = 0.3 * tf

    ring = []
    for itheta in range(STEM_NTHETA):
        stheta = (2.0 * math.pi * itheta) / STEM_NTHETA + stem_twist
        
        # Subtle non-circular irregularity for natural stem bark
        r_var = r_stem * (1.0 + 0.06 * math.sin(3.0 * stheta))
        
        px = sx + r_var * math.cos(stheta)
        py = sy + r_var * math.sin(stheta)
        pz = sz
        
        v = bm_stem.verts.new((px, py, pz))
        ring.append(v)
    stem_grid.append(ring)

# Faces along stem length
for iz in range(STEM_NZ - 1):
    for itheta in range(STEM_NTHETA):
        itheta_next = (itheta + 1) % STEM_NTHETA
        v1 = stem_grid[iz][itheta]
        v2 = stem_grid[iz][itheta_next]
        v3 = stem_grid[iz + 1][itheta_next]
        v4 = stem_grid[iz + 1][itheta]
        bm_stem.faces.new((v1, v2, v3, v4))

# Stem Base Inset Quad Fill inside cavity
stem_base_ring = stem_grid[0]
stem_base_inner = []
for v in stem_base_ring:
    p = v.co * 0.5 + Vector((0, 0, -0.01))
    stem_base_inner.append(bm_stem.verts.new(p))
for i in range(STEM_NTHETA):
    i_next = (i + 1) % STEM_NTHETA
    bm_stem.faces.new((stem_base_ring[i], stem_base_inner[i], stem_base_inner[i_next], stem_base_ring[i_next]))
fill_boundary_with_quad_grid(bm_stem, stem_base_inner, flip_normals=True)

# Stem Top Cap Quad Fill
stem_top_ring = stem_grid[STEM_NZ - 1]
fill_boundary_with_quad_grid(bm_stem, stem_top_ring, flip_normals=False)

for f in bm_stem.faces:
    f.smooth = True

bmesh.ops.recalc_face_normals(bm_stem, faces=bm_stem.faces)
bm_stem.to_mesh(stem_mesh)
bm_stem.free()

# Parent stem to fruit body
stem_obj.parent = body_obj


# ==============================================================================
# VERTEX COLORS (Procedural Shading Attributes)
# ==============================================================================

# 1. Starfruit Body Vertex Colors
body_color_attr = body_mesh.color_attributes.new(name="Col", type="FLOAT_COLOR", domain="POINT")

# Color definitions
COLOR_CREAM_YELLOW  = (0.88, 0.82, 0.32, 1.0)  # Main body pale cream yellow
COLOR_GREEN_REDGE   = (0.50, 0.72, 0.20, 1.0)  # Ridge edge green highlight
COLOR_GROOVE_SHADE  = (0.80, 0.68, 0.22, 1.0)  # Soft groove shading
COLOR_STEM_CAVITY   = (0.52, 0.58, 0.22, 1.0)  # Slightly green near stem cavity

for i, vert in enumerate(body_mesh.vertices):
    x, y, z = vert.co
    uz = z / HALF_LEN
    
    # Calculate angular lobe coordinate
    theta = math.atan2(y, x)
    alpha = 5.0 * theta
    t_lobe = (math.cos(alpha) + 1.0) / 2.0  # 1 at ridge peak, 0 at valley
    
    w_ridge = math.pow(t_lobe, 3.5)
    w_groove = math.pow(1.0 - t_lobe, 2.0)
    w_cavity = max(0.0, (uz - 0.75) / 0.25)
    
    # Base blending
    r = COLOR_CREAM_YELLOW[0] * (1.0 - 0.4 * w_ridge - 0.2 * w_groove) + COLOR_GREEN_REDGE[0] * (0.6 * w_ridge) + COLOR_GROOVE_SHADE[0] * (0.3 * w_groove)
    g = COLOR_CREAM_YELLOW[1] * (1.0 - 0.4 * w_ridge - 0.2 * w_groove) + COLOR_GREEN_REDGE[1] * (0.6 * w_ridge) + COLOR_GROOVE_SHADE[1] * (0.3 * w_groove)
    b = COLOR_CREAM_YELLOW[2] * (1.0 - 0.4 * w_ridge - 0.2 * w_groove) + COLOR_GREEN_REDGE[2] * (0.6 * w_ridge) + COLOR_GROOVE_SHADE[2] * (0.3 * w_groove)
    
    # Stem cavity green tint blend
    if w_cavity > 0.0:
        r = r * (1.0 - 0.5 * w_cavity) + COLOR_STEM_CAVITY[0] * (0.5 * w_cavity)
        g = g * (1.0 - 0.5 * w_cavity) + COLOR_STEM_CAVITY[1] * (0.5 * w_cavity)
        b = b * (1.0 - 0.5 * w_cavity) + COLOR_STEM_CAVITY[2] * (0.5 * w_cavity)

    body_color_attr.data[i].color = (r, g, b, 1.0)


# 2. Stem Vertex Colors
stem_color_attr = stem_mesh.color_attributes.new(name="Col", type="FLOAT_COLOR", domain="POINT")

COLOR_STEM_BROWN = (0.32, 0.21, 0.12, 1.0)
COLOR_STEM_GREEN = (0.40, 0.38, 0.18, 1.0)

for i, vert in enumerate(stem_mesh.vertices):
    z = vert.co.z
    tf = max(0.0, min(1.0, (z - stem_start_z) / stem_length))
    
    # Blend from greenish base to dry brown tip
    r = COLOR_STEM_GREEN[0] * (1.0 - tf) + COLOR_STEM_BROWN[0] * tf
    g = COLOR_STEM_GREEN[1] * (1.0 - tf) + COLOR_STEM_BROWN[1] * tf
    b = COLOR_STEM_GREEN[2] * (1.0 - tf) + COLOR_STEM_BROWN[2] * tf
    
    stem_color_attr.data[i].color = (r, g, b, 1.0)


# ==============================================================================
# MATERIALS SETUP
# ==============================================================================

def create_starfruit_material(name, is_stem=False):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new(type="ShaderNodeOutputMaterial")
    bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")

    # Vertex Color attribute node
    attr = nodes.new(type="ShaderNodeAttribute")
    attr.attribute_name = "Col"

    links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

    if is_stem:
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = 0.75
    else:
        # Smooth waxy surface setup
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = 0.22
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.35
        elif "Clearcoat" in bsdf.inputs:
            bsdf.inputs["Clearcoat"].default_value = 0.35
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.15
        elif "Subsurface" in bsdf.inputs:
            bsdf.inputs["Subsurface"].default_value = 0.15

    return mat

mat_body = create_starfruit_material("Starfruit_Body_Mat", is_stem=False)
mat_stem = create_starfruit_material("Starfruit_Stem_Mat", is_stem=True)

body_obj.data.materials.append(mat_body)
stem_obj.data.materials.append(mat_stem)


# ==============================================================================
# MODIFIERS (Subdivision Surface for Organic Smoothness)
# ==============================================================================

subsurf_body = body_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf_body.levels = 2
subsurf_body.render_levels = 2

subsurf_stem = stem_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf_stem.levels = 1
subsurf_stem.render_levels = 1

# Ensure object selection state
bpy.ops.object.select_all(action='DESELECT')
body_obj.select_set(True)
bpy.context.view_layer.objects.active = body_obj
