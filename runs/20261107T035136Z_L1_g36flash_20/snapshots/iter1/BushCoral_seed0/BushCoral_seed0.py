import math
import random
import bpy
import bmesh
from mathutils import Vector

# Clear existing scene objects
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)


def get_orthonormal_basis(v):
    v = v.normalized()
    up = Vector((0, 0, 1)) if abs(v.z) < 0.9 else Vector((1, 0, 0))
    x_axis = v.cross(up).normalized()
    y_axis = x_axis.cross(v).normalized()
    return x_axis, y_axis


def get_child_directions(parent_dir, count, spread_angle_rad, pos):
    x_axis, y_axis = get_orthonormal_basis(parent_dir)
    outward = Vector((pos.x, pos.y, 0))
    if outward.length > 0.001:
        outward.normalize()
    else:
        outward = Vector((1, 0, 0))

    dirs = []
    base_angle = random.uniform(0, 2 * math.pi)
    for i in range(count):
        angle = base_angle + (i * 2 * math.pi / count) + random.uniform(-0.25, 0.25)
        tilt = spread_angle_rad * random.uniform(0.75, 1.15)
        d_local = (
            x_axis * math.cos(angle) * math.sin(tilt)
            + y_axis * math.sin(angle) * math.sin(tilt)
            + parent_dir * math.cos(tilt)
        ).normalized()

        d_blend = (d_local + outward * 0.18 + Vector((0, 0, 0.22))).normalized()
        dirs.append(d_blend)
    return dirs


def generate_coral_skeleton():
    random.seed(101)
    spline_data_list = []

    # 1. Add spreading basal holdfast lobes to form an organic base at ground level
    num_base_lobes = 7
    for i in range(num_base_lobes):
        angle = (2 * math.pi * i) / num_base_lobes + random.uniform(-0.2, 0.2)
        dist = random.uniform(0.065, 0.095)
        dir_vec = Vector((math.cos(angle), math.sin(angle), 0.12)).normalized()
        pts = [
            Vector((0, 0, 0.008)),
            Vector((dir_vec.x * dist * 0.5, dir_vec.y * dist * 0.5, 0.005)),
            Vector((dir_vec.x * dist, dir_vec.y * dist, 0.002)),
        ]
        radii = [0.042, 0.028, 0.015]
        spline_data_list.append((pts, radii))

    # 2. Main branching tree
    def grow_branch(start_pos, start_dir, start_radius, depth, max_depth):
        path_pts = []
        path_radii = []

        if depth == 0:
            length = 0.065
            steps = 5
            end_radius = start_radius * 0.88
        elif depth == 1:
            length = 0.07
            steps = 6
            end_radius = start_radius * 0.84
        elif depth == 2:
            length = 0.06
            steps = 6
            end_radius = start_radius * 0.80
        elif depth == 3:
            length = 0.05
            steps = 5
            end_radius = start_radius * 0.78
        else:
            length = 0.04
            steps = 5
            end_radius = start_radius * 0.75

        curr_pos = start_pos.copy()
        curr_dir = start_dir.normalized()
        step_len = length / steps

        for i in range(steps + 1):
            t = i / float(steps)
            r = start_radius + (end_radius - start_radius) * t

            if depth == max_depth:
                if t > 0.65:
                    r *= 1.0 + 0.15 * math.sin((t - 0.65) / 0.35 * math.pi)
                if i == steps:
                    r *= 0.75  # Keep tips sufficiently thick to prevent isolated fragments

            path_pts.append(curr_pos.copy())
            path_radii.append(max(r, 0.008))

            if i < steps:
                wobble = Vector((
                    random.uniform(-0.06, 0.06),
                    random.uniform(-0.06, 0.06),
                    random.uniform(-0.01, 0.06)
                ))

                outward = Vector((curr_pos.x, curr_pos.y, 0))
                if outward.length > 0.01:
                    outward.normalize()
                else:
                    outward = Vector((random.uniform(-1, 1), random.uniform(-1, 1), 0)).normalized()

                up_bias = Vector((0, 0, 0.12))
                curr_dir = (curr_dir + wobble + outward * 0.14 + up_bias).normalized()
                curr_pos += curr_dir * step_len

        spline_data_list.append((path_pts, path_radii))

        if depth < max_depth:
            if depth == 0:
                num_children = random.choice([5, 6])
            elif depth == 1:
                num_children = random.choice([3, 4])
            elif depth == 2:
                num_children = random.choice([2, 3])
            elif depth == 3:
                num_children = 2
            else:
                num_children = 0

            if num_children > 0:
                spread_angle = math.radians(random.uniform(28, 42) if depth > 0 else random.uniform(35, 50))
                child_dirs = get_child_directions(curr_dir, num_children, spread_angle, curr_pos)
                for c_dir in child_dirs:
                    grow_branch(curr_pos, c_dir, end_radius, depth + 1, max_depth)

    trunk_start = Vector((0, 0, 0))
    trunk_dir = Vector((0, 0, 1))
    trunk_radius = 0.045

    grow_branch(trunk_start, trunk_dir, trunk_radius, depth=0, max_depth=4)
    return spline_data_list


def create_organic_base_mesh():
    bm = bmesh.new()
    num_pts = 24
    height = 0.025

    bot_verts = []
    top_verts = []

    for i in range(num_pts):
        angle = (2 * math.pi * i) / num_pts
        r_var = 0.078 + 0.022 * math.sin(3 * angle) + 0.014 * math.cos(5 * angle) + random.uniform(-0.006, 0.006)
        x = math.cos(angle) * r_var
        y = math.sin(angle) * r_var

        v_bot = bm.verts.new((x, y, 0.0))
        bot_verts.append(v_bot)

        z_top = height + random.uniform(-0.002, 0.004)
        v_top = bm.verts.new((x * 0.45, y * 0.45, z_top))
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


# 1. Build curve object for branches
spline_data = generate_coral_skeleton()

curve_data = bpy.data.curves.new('CoralSkeleton', type='CURVE')
curve_data.dimensions = '3D'
curve_data.bevel_depth = 1.0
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

# 2. Build organic encrusting base mesh
base_obj = create_organic_base_mesh()

# 3. Join branches and base into single mesh
bpy.context.view_layer.objects.active = branch_obj
branch_obj.select_set(True)
bpy.ops.object.convert(target='MESH')

base_obj.select_set(True)
bpy.ops.object.join()
coral_obj = bpy.context.active_object
coral_obj.name = "BushCoral"

# 4. Voxel Remesh for seamless organic fusion
remesh_mod = coral_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
remesh_mod.mode = 'VOXEL'
remesh_mod.voxel_size = 0.0025
remesh_mod.adaptivity = 0.0

bpy.context.view_layer.objects.active = coral_obj
coral_obj.select_set(True)
bpy.ops.object.modifier_apply(modifier=remesh_mod.name)

# Smooth mesh step edges
smooth_mod = coral_obj.modifiers.new(name="Smooth", type='SMOOTH')
smooth_mod.factor = 0.5
smooth_mod.iterations = 3
bpy.ops.object.modifier_apply(modifier=smooth_mod.name)

# 5. Add Surface Detail Displacements (Macro noise, Polyp Voronoi bumps, Micro grain)

# Macro Noise (branch shape variation)
tex_macro = bpy.data.textures.new('CoralMacroNoise', 'CLOUDS')
tex_macro.noise_scale = 0.06

disp_macro = coral_obj.modifiers.new(name="DispMacro", type='DISPLACE')
disp_macro.texture = tex_macro
disp_macro.strength = 0.003
disp_macro.mid_level = 0.5

# Voronoi Polyp Bumps
tex_polyps = bpy.data.textures.new('CoralPolyps', 'VORONOI')
tex_polyps.noise_scale = 0.005

disp_polyps = coral_obj.modifiers.new(name="DispPolyps", type='DISPLACE')
disp_polyps.texture = tex_polyps
disp_polyps.strength = 0.0018
disp_polyps.mid_level = 0.5

# Fine Granular Micro-Texture
tex_grain = bpy.data.textures.new('CoralGrain', 'CLOUDS')
tex_grain.noise_scale = 0.0015

disp_grain = coral_obj.modifiers.new(name="DispGrain", type='DISPLACE')
disp_grain.texture = tex_grain
disp_grain.strength = 0.0005
disp_grain.mid_level = 0.5

# Apply displacements to bake geometry
bpy.ops.object.modifier_apply(modifier=disp_macro.name)
bpy.ops.object.modifier_apply(modifier=disp_polyps.name)
bpy.ops.object.modifier_apply(modifier=disp_grain.name)

# 6. Island Cleanup Pass: Remove any floating disconnected vertices/faces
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

# 7. Procedural Shader Material (Warm Pink-Salmon to Sandy Beige)
mat = bpy.data.materials.new(name="CoralMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

output = nodes.new("ShaderNodeOutputMaterial")
bsdf = nodes.new("ShaderNodeBsdfPrincipled")

geom = nodes.new("ShaderNodeNewGeometry")
sep = nodes.new("ShaderNodeSeparateXYZ")

map_range = nodes.new("ShaderNodeMapRange")
map_range.inputs[1].default_value = 0.01  # From Min
map_range.inputs[2].default_value = 0.28  # From Max
map_range.inputs[3].default_value = 0.0   # To Min
map_range.inputs[4].default_value = 1.0   # To Max

ramp = nodes.new("ShaderNodeValToRGB")
# Sandy beige at base
ramp.color_ramp.elements[0].position = 0.0
ramp.color_ramp.elements[0].color = (0.86, 0.72, 0.58, 1.0)

# Warm salmon mid-branch
elem_mid = ramp.color_ramp.elements.new(0.5)
elem_mid.color = (0.92, 0.52, 0.44, 1.0)

# Pink-salmon tips
ramp.color_ramp.elements[2].position = 1.0
ramp.color_ramp.elements[2].color = (0.96, 0.40, 0.42, 1.0)

links.new(geom.outputs["Position"], sep.inputs["Vector"])
links.new(sep.outputs["Z"], map_range.inputs["Value"])
links.new(map_range.outputs["Result"], ramp.inputs["Fac"])

if "Base Color" in bsdf.inputs:
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
else:
    links.new(ramp.outputs[0], bsdf.inputs[0])

if "Roughness" in bsdf.inputs:
    bsdf.inputs["Roughness"].default_value = 0.78

links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

coral_obj.data.materials.append(mat)
