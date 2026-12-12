import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, noise

# Clear existing objects and data from scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for collection in [bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.images]:
    for item in collection:
        collection.remove(item)

# Seed for reproducible organic branching structure
random.seed(42)

def build_coral_skeleton():
    verts = []
    edges = []
    radii = []

    def add_vert(pos, r):
        idx = len(verts)
        verts.append(pos)
        radii.append(r)
        return idx

    def generate_branch(start_idx, start_pos, dir_vec, length, start_r, end_r, depth, max_depth):
        num_segments = 4
        prev_idx = start_idx
        curr_pos = start_pos.copy()
        dir_vec = dir_vec.normalized()

        for step in range(1, num_segments + 1):
            t = step / num_segments
            r = start_r + (end_r - start_r) * t

            # Radial vector away from central vertical axis
            horizontal_dir = Vector((curr_pos.x, curr_pos.y, 0))
            if horizontal_dir.length > 0.001:
                horizontal_dir.normalize()
            else:
                horizontal_dir = Vector((1, 0, 0))

            # Blend growth direction with outward flare and slight upward tendency
            growth_dir = (dir_vec * 0.65 + horizontal_dir * 0.28 + Vector((0, 0, 0.15))).normalized()

            # Random organic variation/wobble
            jitter = Vector((
                random.uniform(-0.07, 0.07),
                random.uniform(-0.07, 0.07),
                random.uniform(-0.03, 0.04)
            ))
            step_vec = (growth_dir + jitter).normalized() * (length / num_segments)
            curr_pos = curr_pos + step_vec

            curr_idx = add_vert(curr_pos, r)
            edges.append((prev_idx, curr_idx))
            prev_idx = curr_idx

        if depth < max_depth:
            if depth == 1:
                num_splits = random.choice([3, 4, 4])
            elif depth == 2:
                num_splits = random.choice([2, 3, 3])
            else:
                num_splits = random.choice([2, 2, 3])

            base_angle = random.uniform(0, 2 * math.pi)

            for i in range(num_splits):
                angle = base_angle + i * (2 * math.pi / num_splits) + random.uniform(-0.25, 0.25)
                out_dir = Vector((math.cos(angle), math.sin(angle), random.uniform(0.35, 0.85))).normalized()
                child_dir = (dir_vec * 0.40 + out_dir * 0.60).normalized()

                child_start_r = end_r * 0.90
                child_end_r = child_start_r * 0.72
                child_length = length * random.uniform(0.75, 0.88)

                generate_branch(
                    prev_idx, curr_pos, child_dir, child_length,
                    child_start_r, child_end_r, depth + 1, max_depth
                )

    # Base trunk
    root_pos = Vector((0, 0, 0))
    root_idx = add_vert(root_pos, 0.30)

    trunk_mid = Vector((0, 0, 0.12))
    trunk_top = Vector((0, 0, 0.26))
    trunk_mid_idx = add_vert(trunk_mid, 0.28)
    trunk_top_idx = add_vert(trunk_top, 0.25)
    
    edges.append((root_idx, trunk_mid_idx))
    edges.append((trunk_mid_idx, trunk_top_idx))

    # Main primary branches from base
    num_primaries = 6
    for i in range(num_primaries):
        angle = i * (2 * math.pi / num_primaries) + random.uniform(-0.15, 0.15)
        tilt = random.uniform(0.45, 0.75)
        p_dir = Vector((math.cos(angle) * tilt, math.sin(angle) * tilt, math.cos(tilt))).normalized()

        generate_branch(
            trunk_top_idx, trunk_top, p_dir,
            length=0.45, start_r=0.20, end_r=0.15,
            depth=1, max_depth=4
        )

    return verts, edges, radii

# Generate skeleton data
verts, edges, radii = build_coral_skeleton()

# Create initial mesh object
base_mesh = bpy.data.meshes.new("CoralSkeleton")
base_mesh.from_pydata(verts, edges, [])
base_mesh.update()

coral_obj = bpy.data.objects.new("Coral", base_mesh)
bpy.context.collection.objects.link(coral_obj)
bpy.context.view_layer.objects.active = coral_obj
coral_obj.select_set(True)

# Add Skin modifier to build 3D volume around skeleton
skin_mod = coral_obj.modifiers.new(name="Skin", type='SKIN')

# Assign vertex radii for skinning
skin_vertices = coral_obj.data.skin_vertices[0].data
for i, r in enumerate(radii):
    skin_vertices[i].radius = (r, r)

# Add Subdivision Surface for smooth rounded branches
subsurf_mod = coral_obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf_mod.levels = 2
subsurf_mod.render_levels = 2

# Evaluate modifiers to get high-density base mesh
depsgraph = bpy.context.evaluated_depsgraph_get()
obj_eval = coral_obj.evaluated_get(depsgraph)
mesh_eval = bpy.data.meshes.new_from_object(obj_eval)

coral_obj.modifiers.clear()
coral_obj.data = mesh_eval

# Clean up topology and set smooth shading
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.normals_make_consistent(inside=False)
bpy.ops.mesh.remove_doubles(threshold=0.002)
bpy.ops.object.mode_set(mode='OBJECT')

for poly in coral_obj.data.polygons:
    poly.use_smooth = True

# Granular surface displacement via noise math
mesh_data = coral_obj.data
mesh_data.calc_normals_split()

for v in mesh_data.vertices:
    p = v.co
    n = v.normal

    # Multi-scale procedural displacement for rough granular texture
    n_large = noise.fractal(p * 1.8, 1.0, 2.0, 3)
    n_med = noise.fractal(p * 7.0, 0.8, 2.0, 3)
    n_fine = noise.fractal(p * 38.0, 0.5, 2.0, 2)

    # Fade out displacement near base attachment
    base_factor = min(1.0, max(0.0, (p.z - 0.05) / 0.2))
    disp = (n_large * 0.032 + n_med * 0.014 + n_fine * 0.005) * base_factor
    v.co += n * disp

mesh_data.update()

# Construct prototype corallite polyp geometry
def create_polyp_proto():
    bm = bmesh.new()
    segments = 8
    radius_outer = 0.028
    height = 0.016

    base_verts = [bm.verts.new(Vector((radius_outer * math.cos(2*math.pi*i/segments), 
                                       radius_outer * math.sin(2*math.pi*i/segments), 
                                       0))) for i in range(segments)]

    rim_radius = 0.031
    rim_verts = [bm.verts.new(Vector((rim_radius * math.cos(2*math.pi*i/segments), 
                                      rim_radius * math.sin(2*math.pi*i/segments), 
                                      height))) for i in range(segments)]

    pit_radius = 0.014
    pit_depth = 0.004
    pit_verts = [bm.verts.new(Vector((pit_radius * math.cos(2*math.pi*i/segments), 
                                      pit_radius * math.sin(2*math.pi*i/segments), 
                                      pit_depth))) for i in range(segments)]

    center_vert = bm.verts.new(Vector((0, 0, 0.001)))

    for i in range(segments):
        next_i = (i + 1) % segments
        bm.faces.new([base_verts[i], base_verts[next_i], rim_verts[next_i], rim_verts[i]])
        bm.faces.new([rim_verts[i], rim_verts[next_i], pit_verts[next_i], pit_verts[i]])
        bm.faces.new([pit_verts[i], pit_verts[next_i], center_vert])

    bm.normal_update()
    poly_mesh = bpy.data.meshes.new("PolypProto")
    bm.to_mesh(poly_mesh)
    bm.free()
    return poly_mesh

polyp_proto = create_polyp_proto()

# Scatter polyp bumps across coral branch surfaces
bm_coral = bmesh.new()
bm_coral.from_mesh(coral_obj.data)
bm_coral.faces.ensure_lookup_table()

bm_polyp = bmesh.new()
bm_polyp.from_mesh(polyp_proto)

candidate_faces = [f for f in bm_coral.faces if f.center.z > 0.08]
random.shuffle(candidate_faces)
selected_faces = candidate_faces[:int(len(candidate_faces) * 0.65)]

for f in selected_faces:
    center = f.center
    normal = f.normal.normalized()

    rot = Vector((0, 0, 1)).rotation_difference(normal).to_matrix().to_4x4()
    spin_angle = random.uniform(0, 2 * math.pi)
    rot_spin = Matrix.Rotation(spin_angle, 4, normal)
    s = random.uniform(0.72, 1.25)
    scale_mat = Matrix.Scale(s, 4)

    trans_mat = Matrix.Translation(center) @ rot_spin @ rot @ scale_mat

    temp_verts = []
    for v in bm_polyp.verts:
        new_pos = trans_mat @ v.co
        temp_verts.append(bm_coral.verts.new(new_pos))

    bm_polyp.faces.ensure_lookup_table()
    for pf in bm_polyp.faces:
        v_list = [temp_verts[pv.index] for pv in pf.verts]
        bm_coral.faces.new(v_list)

bm_coral.to_mesh(coral_obj.data)
bm_coral.free()
bm_polyp.free()
bpy.data.meshes.remove(polyp_proto)

coral_obj.data.update()
for poly in coral_obj.data.polygons:
    poly.use_smooth = True

# Generate procedural vertex colors (Sandy Beige to Warm Pink-Salmon with depth variation)
mesh = coral_obj.data
color_layer = mesh.color_attributes.new(name="CoralColor", type='FLOAT_COLOR', domain='POINT')

z_coords = [v.co.z for v in mesh.vertices]
min_z, max_z = min(z_coords), max(z_coords)
z_range = max(0.001, max_z - min_z)

for i, v in enumerate(mesh.vertices):
    p = v.co
    norm_z = (p.z - min_z) / z_range

    color_noise = noise.fractal(p * 4.5, 0.5, 2.0, 2) * 0.14
    radial_dist = math.sqrt(p.x**2 + p.y**2)
    outer_factor = min(1.0, radial_dist / 1.1)

    blend_factor = min(1.0, max(0.0, norm_z * 0.70 + outer_factor * 0.30 + color_noise))

    if blend_factor < 0.28:
        # Sandy beige base
        t = blend_factor / 0.28
        r = 0.84 + t * 0.04
        g = 0.72 - t * 0.14
        b = 0.58 - t * 0.14
    elif blend_factor < 0.72:
        # Warm pink-salmon mid-branches
        t = (blend_factor - 0.28) / 0.44
        r = 0.88 + t * 0.05
        g = 0.58 - t * 0.09
        b = 0.44 + t * 0.04
    else:
        # Bright coral-pink tips
        t = (blend_factor - 0.72) / 0.28
        r = 0.93 + t * 0.04
        g = 0.49 + t * 0.08
        b = 0.48 + t * 0.04

    # Darken inner core recesses for depth variation
    if norm_z < 0.35 and radial_dist < 0.45:
        r *= 0.82
        g *= 0.82
        b *= 0.82

    color_layer.data[i].color = (r, g, b, 1.0)

# Procedural material with Subsurface Scattering for waxy organic feel
mat = bpy.data.materials.new(name="CoralMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

node_output = nodes.new('ShaderNodeOutputMaterial')
node_output.location = (400, 0)

node_bsdf = nodes.new('ShaderNodeBsdfPrincipled')
node_bsdf.location = (0, 0)

node_attr = nodes.new('ShaderNodeAttribute')
node_attr.attribute_name = "CoralColor"
node_attr.location = (-300, 100)

links.new(node_attr.outputs['Color'], node_bsdf.inputs['Base Color'])

if 'Subsurface Weight' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Weight'].default_value = 0.20
elif 'Subsurface' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface'].default_value = 0.20

if 'Subsurface Color' in node_bsdf.inputs:
    links.new(node_attr.outputs['Color'], node_bsdf.inputs['Subsurface Color'])

if 'Roughness' in node_bsdf.inputs:
    node_bsdf.inputs['Roughness'].default_value = 0.72

links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])

if len(coral_obj.data.materials) == 0:
    coral_obj.data.materials.append(mat)
else:
    coral_obj.data.materials[0] = mat

# Center object base at origin (0,0,0)
bpy.ops.object.select_all(action='DESELECT')
coral_obj.select_set(True)
bpy.context.view_layer.objects.active = coral_obj

bbox = [coral_obj.matrix_world @ Vector(corner) for corner in coral_obj.bound_box]
min_z = min(corner.z for corner in bbox)
coral_obj.location.z -= min_z
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)