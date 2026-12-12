import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix

# Clear existing scene objects
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)


def generate_coral_skeleton():
    random.seed(2025)
    spline_data_list = []

    # Number of main primary trunks diverging from the center
    num_main_branches = 9
    base_pos = Vector((0, 0, 0.015))

    for i in range(num_main_branches):
        # Radial angle around z-axis with jitter
        angle = (2 * math.pi * i) / num_main_branches + random.uniform(-0.15, 0.15)
        
        # Outward spread angle from vertical (28 to 44 degrees to ensure clear gaps)
        spread_tilt = math.radians(random.uniform(28, 44))

        dir_x = math.cos(angle) * math.sin(spread_tilt)
        dir_y = math.sin(angle) * math.sin(spread_tilt)
        dir_z = math.cos(spread_tilt)
        main_dir = Vector((dir_x, dir_y, dir_z)).normalized()

        # Primary branch curve parameters
        length1 = random.uniform(0.10, 0.14)
        r_start = random.uniform(0.017, 0.021)
        r_mid = r_start * random.uniform(0.82, 0.88)

        # Generate primary branch points
        p0 = base_pos + Vector((math.cos(angle) * 0.012, math.sin(angle) * 0.012, 0.0))
        p1 = p0 + main_dir * (length1 * 0.5) + Vector((dir_x * 0.012, dir_y * 0.012, 0.008))
        p2 = p0 + main_dir * length1

        pts1 = [p0, p1, p2]
        radii1 = [r_start, (r_start + r_mid) * 0.5, r_mid]
        spline_data_list.append((pts1, radii1))

        # Secondary finger-like sub-branches extending from top of primary branch
        num_sub = random.choice([2, 3])
        sub_base_angle = random.uniform(0, 2 * math.pi)

        # Coordinate frame for sub-branching relative to main direction
        up = main_dir
        side1 = up.cross(Vector((0, 0, 1)) if abs(up.z) < 0.9 else Vector((1, 0, 0))).normalized()
        side2 = up.cross(side1).normalized()

        for j in range(num_sub):
            sub_angle = sub_base_angle + (j * 2 * math.pi / num_sub) + random.uniform(-0.25, 0.25)
            sub_tilt = math.radians(random.uniform(18, 32))

            sub_dir = (
                side1 * math.cos(sub_angle) * math.sin(sub_tilt) +
                side2 * math.sin(sub_angle) * math.sin(sub_tilt) +
                up * math.cos(sub_tilt)
            ).normalized()

            length2 = random.uniform(0.065, 0.095)
            r_sub_start = r_mid * 0.85
            r_sub_tip = r_sub_start * random.uniform(0.65, 0.75)

            sp0 = p2.copy()
            sp1 = sp0 + sub_dir * (length2 * 0.5) + Vector((sub_dir.x * 0.006, sub_dir.y * 0.006, 0.004))
            sp2 = sp0 + sub_dir * length2
            sp3 = sp2 + sub_dir * 0.005  # Rounded tip extension

            pts2 = [sp0, sp1, sp2, sp3]
            radii2 = [r_sub_start, (r_sub_start + r_sub_tip) * 0.5, r_sub_tip, r_sub_tip * 0.45]

            # Occasional tertiary finger split (some branches split again)
            if random.random() < 0.45:
                spline_data_list.append((pts2[:3], radii2[:3]))
                num_tert = 2
                t_base_angle = random.uniform(0, 2 * math.pi)
                for k in range(num_tert):
                    t_angle = t_base_angle + k * math.pi + random.uniform(-0.2, 0.2)
                    t_tilt = math.radians(random.uniform(14, 24))
                    t_dir = (
                        side1 * math.cos(t_angle) * math.sin(t_tilt) +
                        side2 * math.sin(t_angle) * math.sin(t_tilt) +
                        sub_dir * math.cos(t_tilt)
                    ).normalized()
                    t_len = random.uniform(0.035, 0.055)

                    tp0 = sp2.copy()
                    tp1 = tp0 + t_dir * t_len
                    tp2 = tp1 + t_dir * 0.004

                    r_t_start = r_sub_tip * 0.85
                    r_t_tip = r_t_start * 0.60
                    spline_data_list.append(([tp0, tp1, tp2], [r_t_start, r_t_tip, r_t_tip * 0.4]))
            else:
                spline_data_list.append((pts2, radii2))

    return spline_data_list


def create_encrusting_base_mesh():
    """Generates an organic encrusting base pad at ground level."""
    bm = bmesh.new()
    num_pts = 28
    height = 0.022

    bot_verts = []
    top_verts = []

    for i in range(num_pts):
        angle = (2 * math.pi * i) / num_pts
        r_var = 0.070 + 0.015 * math.sin(4 * angle) + 0.010 * math.cos(6 * angle) + random.uniform(-0.004, 0.004)
        x = math.cos(angle) * r_var
        y = math.sin(angle) * r_var

        v_bot = bm.verts.new((x, y, 0.0))
        bot_verts.append(v_bot)

        z_top = height + random.uniform(-0.002, 0.003)
        v_top = bm.verts.new((x * 0.50, y * 0.50, z_top))
        top_verts.append(v_top)

    bm.verts.ensure_lookup_table()

    for i in range(num_pts):
        i_next = (i + 1) % num_pts
        bm.faces.new([bot_verts[i], bot_verts[i_next], top_verts[i_next], top_verts[i]])

    bm.faces.new(top_verts[::-1])
    bm.faces.new(bot_verts)

    mesh = bpy.data.meshes.new("OrganicBaseMesh")
    bm.to_mesh(mesh)
    bm.free()

    base_obj = bpy.data.objects.new("CoralBase", mesh)
    bpy.context.collection.objects.link(base_obj)
    return base_obj


def create_polyps_mesh(target_obj, count=2200):
    """Creates thousands of small raised hemispherical polyp domes distributed on branch surfaces."""
    bm_target = bmesh.new()
    bm_target.from_mesh(target_obj.data)
    bm_target.faces.ensure_lookup_table()

    # Select faces on upper branch regions (height > 0.03)
    valid_faces = [f for f in bm_target.faces if f.calc_center_median().z > 0.03]
    if not valid_faces:
        bm_target.free()
        return None

    random.seed(42)
    sampled_polyps = []

    for _ in range(count):
        f = random.choice(valid_faces)
        center = f.calc_center_median()
        norm = f.normal.normalized()

        # Local tangent vectors for slight position dispersion across face
        up_ref = Vector((0, 0, 1)) if abs(norm.z) < 0.9 else Vector((1, 0, 0))
        tangent = norm.cross(up_ref).normalized()
        bitangent = norm.cross(tangent).normalized()

        offset = tangent * random.uniform(-0.0025, 0.0025) + bitangent * random.uniform(-0.0025, 0.0025)
        pos = center + offset
        sampled_polyps.append((pos, norm))

    bm_target.free()

    # Build polyp bump geometries in bmesh
    bm_polyps = bmesh.new()
    num_sides = 6

    for pos, norm in sampled_polyps:
        r = random.uniform(0.0018, 0.0026)
        h = random.uniform(0.0013, 0.0019)

        # Rotation matrix aligning dome Z-axis to surface normal
        rot = norm.to_track_quat('Z', 'Y').to_matrix().to_4x4()

        # Base ring
        ring0 = []
        for i in range(num_sides):
            a = 2 * math.pi * i / num_sides
            lv = Vector((r * math.cos(a), r * math.sin(a), 0.0))
            ring0.append(bm_polyps.verts.new(pos + rot @ lv))

        # Mid ring
        ring1 = []
        r_mid = r * 0.75
        h_mid = h * 0.65
        for i in range(num_sides):
            a = 2 * math.pi * i / num_sides
            lv = Vector((r_mid * math.cos(a), r_mid * math.sin(a), h_mid))
            ring1.append(bm_polyps.verts.new(pos + rot @ lv))

        # Apex vertex
        apex_v = bm_polyps.verts.new(pos + rot @ Vector((0.0, 0.0, h)))

        # Create dome faces
        for i in range(num_sides):
            i_next = (i + 1) % num_sides
            bm_polyps.faces.new([ring0[i], ring0[i_next], ring1[i_next], ring1[i]])
            bm_polyps.faces.new([ring1[i], ring1[i_next], apex_v])

    polyps_mesh = bpy.data.meshes.new("PolypsMesh")
    bm_polyps.to_mesh(polyps_mesh)
    bm_polyps.free()

    polyps_obj = bpy.data.objects.new("CoralPolyps", polyps_mesh)
    bpy.context.collection.objects.link(polyps_obj)
    return polyps_obj


# --- 1. Build curve object for finger-like branches ---
spline_data = generate_coral_skeleton()

curve_data = bpy.data.curves.new('CoralSkeleton', type='CURVE')
curve_data.dimensions = '3D'
curve_data.bevel_depth = 1.0  # Scales with point.radius
curve_data.bevel_resolution = 6

for path_pts, path_radii in spline_data:
    spline = curve_data.splines.new('BEZIER')
    spline.bezier_points.add(len(path_pts) - 1)
    for idx, (pt, r) in enumerate(zip(path_pts, path_radii)):
        bp = spline.bezier_points[idx]
        bp.co = pt
        bp.radius = r
        bp.handle_left_type = 'AUTO'
        bp.handle_right_type = 'AUTO'

branch_obj = bpy.data.objects.new('CoralBranchesObj', curve_data)
bpy.context.collection.objects.link(branch_obj)

# --- 2. Build organic base mesh ---
base_obj = create_encrusting_base_mesh()

# --- 3. Convert branches to mesh & join with base ---
bpy.context.view_layer.objects.active = branch_obj
branch_obj.select_set(True)
bpy.ops.object.convert(target='MESH')

base_obj.select_set(True)
bpy.ops.object.join()
coral_obj = bpy.context.active_object
coral_obj.name = "BushCoral"

# --- 4. First Voxel Remesh to cleanly merge base and branches ---
remesh_mod1 = coral_obj.modifiers.new(name="VoxelRemesh1", type='REMESH')
remesh_mod1.mode = 'VOXEL'
remesh_mod1.voxel_size = 0.0022
remesh_mod1.adaptivity = 0.0

bpy.context.view_layer.objects.active = coral_obj
coral_obj.select_set(True)
bpy.ops.object.modifier_apply(modifier=remesh_mod1.name)

# Smooth base connection
smooth_mod1 = coral_obj.modifiers.new(name="Smooth1", type='SMOOTH')
smooth_mod1.factor = 0.5
smooth_mod1.iterations = 3
bpy.ops.object.modifier_apply(modifier=smooth_mod1.name)

# --- 5. Scatter and fuse raised polyp bumps ---
polyps_obj = create_polyps_mesh(coral_obj, count=2200)

if polyps_obj:
    polyps_obj.select_set(True)
    coral_obj.select_set(True)
    bpy.context.view_layer.objects.active = coral_obj
    bpy.ops.object.join()

    # High-resolution voxel remesh to fuse polyp bumps into branch skin
    remesh_mod2 = coral_obj.modifiers.new(name="VoxelRemesh2", type='REMESH')
    remesh_mod2.mode = 'VOXEL'
    remesh_mod2.voxel_size = 0.0016
    remesh_mod2.adaptivity = 0.0
    bpy.ops.object.modifier_apply(modifier=remesh_mod2.name)

    # Soften remesh steps while keeping raised polyp bumps distinct
    smooth_mod2 = coral_obj.modifiers.new(name="Smooth2", type='SMOOTH')
    smooth_mod2.factor = 0.35
    smooth_mod2.iterations = 2
    bpy.ops.object.modifier_apply(modifier=smooth_mod2.name)

# --- 6. Fine Granular Micro-Texture Surface Displacement ---
tex_grain = bpy.data.textures.new('CoralGrainTexture', 'CLOUDS')
tex_grain.noise_scale = 0.0025

disp_grain = coral_obj.modifiers.new(name="DispGrain", type='DISPLACE')
disp_grain.texture = tex_grain
disp_grain.strength = 0.00045
disp_grain.mid_level = 0.5
bpy.ops.object.modifier_apply(modifier=disp_grain.name)

# --- 7. Clean up orphan geometry & set smooth shading ---
bm = bmesh.new()
bm.from_mesh(coral_obj.data)
bm.faces.ensure_lookup_table()

unvisited = set(bm.faces)
islands = []

while unvisited:
    start_face = unvisited.pop()
    island = [start_face]
    queue = [start_face]
    while queue:
        f = queue.pop()
        for edge in f.edges:
            for nf in edge.link_faces:
                if nf in unvisited:
                    unvisited.remove(nf)
                    island.append(nf)
                    queue.append(nf)
    islands.append(island)

if len(islands) > 1:
    islands.sort(key=len, reverse=True)
    faces_to_delete = []
    for small_island in islands[1:]:
        faces_to_delete.extend(small_island)
    bmesh.ops.delete(bm, geom=faces_to_delete, context='FACES')
    orphan_verts = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=orphan_verts, context='VERTS')

bm.to_mesh(coral_obj.data)
bm.free()
coral_obj.data.update()

bpy.ops.object.shade_smooth()