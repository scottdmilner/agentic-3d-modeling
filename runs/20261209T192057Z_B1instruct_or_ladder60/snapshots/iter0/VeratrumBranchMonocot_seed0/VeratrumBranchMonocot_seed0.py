import math
import bmesh
import bpy
from mathutils import Matrix, Vector

# ------------------------------------------------------------------------------
# 1. Setup & Scene Cleanup
# ------------------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)

# ------------------------------------------------------------------------------
# 2. Materials Setup
# ------------------------------------------------------------------------------
def create_materials():
    # Primary botanical green for stem and lower leaves
    mat_green = bpy.data.materials.new(name="Veratrum_Green")
    mat_green.use_nodes = True
    nodes_g = mat_green.node_tree.nodes
    bsdf_g = nodes_g.get("Principled BSDF")
    if bsdf_g:
        bsdf_g.inputs["Base Color"].default_value = (0.12, 0.38, 0.08, 1.0)
        bsdf_g.inputs["Roughness"].default_value = 0.35

    # Yellowish-green for spiraling upper bracts
    mat_yellow_green = bpy.data.materials.new(name="Veratrum_YellowGreen")
    mat_yellow_green.use_nodes = True
    nodes_yg = mat_yellow_green.node_tree.nodes
    bsdf_yg = nodes_yg.get("Principled BSDF")
    if bsdf_yg:
        bsdf_yg.inputs["Base Color"].default_value = (0.36, 0.52, 0.10, 1.0)
        bsdf_yg.inputs["Roughness"].default_value = 0.40

    return mat_green, mat_yellow_green

mat_green, mat_yellow_green = create_materials()

# ------------------------------------------------------------------------------
# 3. Parametric Helper Functions
# ------------------------------------------------------------------------------
TOTAL_HEIGHT = 1.25

def get_stem_offset(z):
    """Adds a subtle natural organic wobble to the upright stalk."""
    t = z / TOTAL_HEIGHT
    dx = 0.007 * math.sin(t * math.pi * 2.5)
    dy = 0.005 * math.cos(t * math.pi * 1.8)
    return dx, dy

def get_stem_radius(z):
    """Tapers stem from base to tip."""
    t = max(0.0, min(1.0, z / TOTAL_HEIGHT))
    return 0.022 * ((1.0 - t) ** 0.75) + 0.004 * t

# ------------------------------------------------------------------------------
# 4. Geometry Generation Helpers
# ------------------------------------------------------------------------------
def merge_bmesh(source_bm, target_bm, transform_mat=None, material_index=0):
    """Utility to copy faces/verts from source_bm into target_bm with transformation."""
    vert_map = {}
    for v in source_bm.verts:
        co = transform_mat @ v.co if transform_mat else v.co.copy()
        nv = target_bm.verts.new(co)
        vert_map[v] = nv

    source_bm.verts.ensure_lookup_table()
    source_bm.faces.ensure_lookup_table()

    for f in source_bm.faces:
        try:
            nf = target_bm.faces.new([vert_map[v] for v in f.verts])
            nf.material_index = material_index
        except ValueError:
            pass  # Avoid duplicated face geometry

def cap_circle_quads(bm, ring_verts, reverse=False):
    """Caps a ring of even-numbered vertices with all-quad geometry."""
    N = len(ring_verts)
    mid_z = ring_verts[0].co.z
    mid_x = sum(v.co.x for v in ring_verts) / N
    mid_y = sum(v.co.y for v in ring_verts) / N

    inner_verts = []
    for v in ring_verts:
        co = v.co
        ix = mid_x + (co.x - mid_x) * 0.4
        iy = mid_y + (co.y - mid_y) * 0.4
        iz = co.z
        inner_verts.append(bm.verts.new((ix, iy, iz)))

    # Outer ring quad faces
    for j in range(N):
        j_next = (j + 1) % N
        if reverse:
            bm.faces.new((ring_verts[j_next], ring_verts[j], inner_verts[j], inner_verts[j_next]))
        else:
            bm.faces.new((ring_verts[j], ring_verts[j_next], inner_verts[j_next], inner_verts[j]))

    # Central quad bridge
    half = N // 2
    for j in range(half - 1):
        v1 = inner_verts[j]
        v2 = inner_verts[j + 1]
        v3 = inner_verts[N - 2 - j]
        v4 = inner_verts[N - 1 - j]
        if reverse:
            bm.faces.new((v4, v3, v2, v1))
        else:
            bm.faces.new((v1, v2, v3, v4))

def create_stem_bmesh(height=TOTAL_HEIGHT, segs_z=60, segs_r=16):
    """Creates a smooth central stalk with quad topology."""
    bm = bmesh.new()
    rings = []

    for i in range(segs_z + 1):
        t = i / segs_z
        z = t * height
        r = get_stem_radius(z)
        dx, dy = get_stem_offset(z)

        ring = []
        for j in range(segs_r):
            theta = (j / segs_r) * 2.0 * math.pi
            x = dx + r * math.cos(theta)
            y = dy + r * math.sin(theta)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        rings.append(ring)

    # Quad sides
    for i in range(segs_z):
        for j in range(segs_r):
            j_next = (j + 1) % segs_r
            bm.faces.new((rings[i][j], rings[i][j_next], rings[i + 1][j_next], rings[i + 1][j]))

    # Quad end caps
    cap_circle_quads(bm, rings[0], reverse=True)
    cap_circle_quads(bm, rings[-1], reverse=False)

    return bm

def generate_leaf_bmesh(
    length,
    width,
    num_ribs=7,
    length_segs=20,
    width_segs_per_rib=2,
    pleat_depth=0.012,
    pitch_start=math.radians(15),
    pitch_end=math.radians(75),
    r_stem=0.02,
    wrap_angle=math.radians(200),
):
    """
    Generates a pleated leaf/bract structure with parallel longitudinal folds
    and a base that clasps tightly around the stem.
    """
    bm = bmesh.new()

    cols = num_ribs * width_segs_per_rib + 1
    rows = length_segs

    spine_pts = []
    spine_pitches = []
    curr_y = 0.0
    curr_z = 0.0
    dt = 1.0 / (rows - 1)

    for r in range(rows):
        t = r * dt
        pitch = pitch_start + (pitch_end - pitch_start) * (t ** 0.85)

        if r > 0:
            ds = length * dt
            curr_y += ds * math.sin(pitch)
            curr_z += ds * math.cos(pitch)

        spine_pts.append((curr_y, curr_z))
        spine_pitches.append(pitch)

    grid_verts = []

    for r in range(rows):
        t = r * dt
        spine_y, spine_z = spine_pts[r]
        pitch = spine_pitches[r]

        # Leaf profile envelope (narrow base -> wide blade -> pointed tip)
        if t < 0.14:
            w_factor = 0.35 + 0.65 * (t / 0.14)
        else:
            rel_t = (t - 0.14) / 0.86
            w_factor = math.sin((1.0 - rel_t) * (math.pi / 2.0)) ** 0.75

        curr_w = width * w_factor
        clasp_factor = max(0.0, 1.0 - (t / 0.16) ** 1.3)

        row_v = []
        for c in range(cols):
            u = (c / (cols - 1)) - 0.5  # -0.5 to +0.5

            x_flat = u * curr_w

            # Longitudinal V-shaped pleats (characteristic of Veratrum)
            rib_phase = u * num_ribs * math.pi * 2.0
            fold = math.cos(rib_phase)
            margin_atten = 1.0 - (2.0 * abs(u)) ** 3.5
            p_offset = pleat_depth * fold * margin_atten * (1.0 - clasp_factor * 0.8) * (1.0 - t * 0.65)

            # Boat-shaped transverse curvature
            c_offset = -0.12 * curr_w * (u * 2.0) ** 2 * (1.0 - clasp_factor)
            z_local = p_offset + c_offset

            # Unclasped geometry
            cos_p = math.cos(pitch)
            sin_p = math.sin(pitch)

            y_unclasped = -r_stem + spine_y - z_local * sin_p
            z_unclasped = spine_z + z_local * cos_p
            x_unclasped = x_flat

            # Clasping geometry around stem axis
            angle_clasp = u * wrap_angle
            r_clasp = r_stem + 0.0012 + z_local * 0.4
            x_clasped = r_clasp * math.sin(angle_clasp)
            y_clasped = -r_clasp * math.cos(angle_clasp)
            z_clasped = spine_z

            # Blend clasp into leaf blade
            x_final = x_clasped * clasp_factor + x_unclasped * (1.0 - clasp_factor)
            y_final = y_clasped * clasp_factor + y_unclasped * (1.0 - clasp_factor)
            z_final = z_clasped * clasp_factor + z_unclasped * (1.0 - clasp_factor)

            v = bm.verts.new((x_final, y_final, z_final))
            row_v.append(v)

        grid_verts.append(row_v)

    # Create quad faces
    for r in range(rows - 1):
        for c in range(cols - 1):
            v1 = grid_verts[r][c]
            v2 = grid_verts[r][c + 1]
            v3 = grid_verts[r + 1][c + 1]
            v4 = grid_verts[r + 1][c]
            bm.faces.new((v1, v2, v3, v4))

    return bm

# ------------------------------------------------------------------------------
# 5. Build Assembly
# ------------------------------------------------------------------------------
master_bm = bmesh.new()

# A. Main Stalk
stem_bm = create_stem_bmesh()
merge_bmesh(stem_bm, master_bm, transform_mat=None, material_index=0)
stem_bm.free()

# B. Spreading Lower Leaves
num_lower_leaves = 6
for i in range(num_lower_leaves):
    t_base = i / (num_lower_leaves - 1)
    z_attach = 0.04 + t_base * 0.14
    r_attach = get_stem_radius(z_attach)
    dx, dy = get_stem_offset(z_attach)

    rot_angle = i * math.radians(62.0) + math.radians(15.0)

    leaf_bm = generate_leaf_bmesh(
        length=0.44 - t_base * 0.06,
        width=0.155 - t_base * 0.02,
        num_ribs=7,
        length_segs=20,
        pleat_depth=0.014,
        pitch_start=math.radians(18),
        pitch_end=math.radians(78),
        r_stem=r_attach,
        wrap_angle=math.radians(210)
    )

    rot_mat = Matrix.Rotation(rot_angle, 4, 'Z')
    trans_mat = Matrix.Translation(Vector((dx, dy, z_attach)))
    transform_mat = trans_mat @ rot_mat

    merge_bmesh(leaf_bm, master_bm, transform_mat=transform_mat, material_index=0)
    leaf_bm.free()

# C. Dense Spiraling Upper Bracts
num_bracts = 68
golden_angle = 2.39996323  # ~137.5 degrees phyllotaxis

for i in range(num_bracts):
    t = i / (num_bracts - 1.0)
    z_attach = 0.16 + t * 1.04
    r_attach = get_stem_radius(z_attach)
    dx, dy = get_stem_offset(z_attach)

    rot_angle = i * golden_angle

    bract_length = 0.22 * ((1.0 - t) ** 1.15) + 0.024
    bract_width = bract_length * (0.38 - 0.12 * t)
    num_ribs = 5 if t < 0.65 else 3

    p_start = math.radians(12.0 + 8.0 * (1.0 - t))
    p_end = math.radians(58.0 * ((1.0 - t) ** 0.85) + 12.0)

    bract_bm = generate_leaf_bmesh(
        length=bract_length,
        width=bract_width,
        num_ribs=num_ribs,
        length_segs=15,
        pleat_depth=0.011 * (bract_length / 0.22),
        pitch_start=p_start,
        pitch_end=p_end,
        r_stem=r_attach,
        wrap_angle=math.radians(190)
    )

    rot_mat = Matrix.Rotation(rot_angle, 4, 'Z')
    trans_mat = Matrix.Translation(Vector((dx, dy, z_attach)))
    transform_mat = trans_mat @ rot_mat

    # Transition from green lower bracts to yellowish-green upper bracts
    mat_idx = 0 if t < 0.22 else 1

    merge_bmesh(bract_bm, master_bm, transform_mat=transform_mat, material_index=mat_idx)
    bract_bm.free()

# Update BMesh normals cleanly
master_bm.normal_update()

# ------------------------------------------------------------------------------
# 6. Final Object Creation & Modifiers
# ------------------------------------------------------------------------------
mesh = bpy.data.meshes.new("Veratrum_Branch_Mesh")
master_bm.to_mesh(mesh)
master_bm.free()

branch_obj = bpy.data.objects.new("Veratrum_Branch", mesh)
bpy.context.scene.collection.objects.link(branch_obj)

# Assign Materials
branch_obj.data.materials.append(mat_green)
branch_obj.data.materials.append(mat_yellow_green)

# Set Smooth Shading across all faces
mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
mesh.update()

# Add Solidify Modifier to give leaves organic physical thickness
mod_solid = branch_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.0012
mod_solid.offset = 0.0

# Add Subdivision Surface Modifier for clean curved surfaces
mod_subsurf = branch_obj.modifiers.new(name="Subsurf", type='SUBSURF')
mod_subsurf.levels = 1
mod_subsurf.render_levels = 2
