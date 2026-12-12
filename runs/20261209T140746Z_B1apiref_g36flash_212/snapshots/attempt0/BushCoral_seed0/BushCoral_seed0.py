import math
import random
from typing import List, Tuple
import bpy
import bmesh
import mathutils
from mathutils import Vector, Matrix, Quaternion

# Set seed for reproducible procedural branching
random.seed(101)


def clear_scene():
    """Clear existing scene objects and reset 3D cursor."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

    bpy.context.scene.cursor.location = (0, 0, 0)


class BranchPath:
    def __init__(self, points: List[Vector], radii: List[float]):
        self.points = points
        self.radii = radii


def grow_branch(paths: List[BranchPath], start_pos: Vector, initial_dir: Vector,
                start_radius: float, length: float, num_steps: int,
                depth: int, max_depth: int):
    """Recursively grow organic bush coral branches with noise wobble and tapering."""
    points = [start_pos.copy()]
    radii = [start_radius]

    curr_pos = start_pos.copy()
    curr_dir = initial_dir.normalized()
    curr_radius = start_radius
    step_len = length / num_steps

    for step in range(1, num_steps + 1):
        # Organic upward bias + lateral curl noise
        up_bias = Vector((0.0, 0.0, 0.12))
        noise_vec = Vector((
            random.uniform(-0.16, 0.16),
            random.uniform(-0.16, 0.16),
            random.uniform(-0.04, 0.12)
        ))

        curr_dir = (curr_dir + up_bias + noise_vec).normalized()
        curr_pos = curr_pos + curr_dir * step_len

        # Radius tapering towards finger tips
        taper = 0.94 if depth == 0 else (0.91 if depth == 1 else 0.88)
        curr_radius *= taper

        points.append(curr_pos.copy())
        radii.append(curr_radius)

        # Sub-branching splits
        if depth < max_depth:
            split_chance = 0.45 if depth == 0 else 0.35
            if step >= 3 and step < num_steps - 1 and random.random() < split_chance:
                rand_vec = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1)))
                rand_axis = curr_dir.cross(rand_vec)
                if rand_axis.length > 1e-4:
                    rand_axis.normalize()
                else:
                    rand_axis = Vector((1, 0, 0))

                split_angle = random.uniform(math.radians(25), math.radians(48))
                sub_dir = Quaternion(rand_axis, split_angle) @ curr_dir

                sub_radius = curr_radius * 0.82
                sub_length = length * random.uniform(0.55, 0.8)
                sub_steps = max(4, int(num_steps * 0.65))

                grow_branch(
                    paths=paths,
                    start_pos=curr_pos.copy(),
                    initial_dir=sub_dir,
                    start_radius=sub_radius,
                    length=sub_length,
                    num_steps=sub_steps,
                    depth=depth + 1,
                    max_depth=max_depth
                )

    paths.append(BranchPath(points, radii))


def generate_coral_tree_paths() -> List[BranchPath]:
    """Generate dense bush-like branching layout radiating from base."""
    paths = []
    num_primary = 8

    for i in range(num_primary):
        azimuth = (i / num_primary) * 2.0 * math.pi + random.uniform(-0.18, 0.18)
        elevation = random.uniform(math.radians(20), math.radians(55))

        dir_x = math.sin(elevation) * math.cos(azimuth)
        dir_y = math.sin(elevation) * math.sin(azimuth)
        dir_z = math.cos(elevation)

        initial_dir = Vector((dir_x, dir_y, dir_z)).normalized()
        start_pos = Vector((dir_x * 0.12, dir_y * 0.12, 0.06))

        grow_branch(
            paths=paths,
            start_pos=start_pos,
            initial_dir=initial_dir,
            start_radius=0.26,
            length=1.35,
            num_steps=10,
            depth=0,
            max_depth=2
        )

    return paths


def compute_frames(points: List[Vector]) -> List[Tuple[Vector, Vector, Vector]]:
    """Compute rotation-minimizing parallel transport frames along 3D path."""
    frames = []
    n_pts = len(points)
    if n_pts < 2:
        return frames

    t0 = (points[1] - points[0]).normalized()
    if abs(t0.z) < 0.9:
        n0 = t0.cross(Vector((0, 0, 1))).normalized()
    else:
        n0 = t0.cross(Vector((1, 0, 0))).normalized()
    b0 = t0.cross(n0).normalized()
    frames.append((t0, n0, b0))

    for i in range(1, n_pts):
        prev_t, prev_n, prev_b = frames[-1]
        if i < n_pts - 1:
            curr_t = (points[i + 1] - points[i - 1]).normalized()
        else:
            curr_t = (points[i] - points[i - 1]).normalized()

        axis = prev_t.cross(curr_t)
        if axis.length > 1e-6:
            axis.normalize()
            angle = math.acos(max(-1.0, min(1.0, prev_t.dot(curr_t))))
            rot = Quaternion(axis, angle)
            curr_n = (rot @ prev_n).normalized()
            curr_b = curr_t.cross(curr_n).normalized()
        else:
            curr_n = prev_n.copy()
            curr_b = prev_b.copy()

        frames.append((curr_t, curr_n, curr_b))

    return frames


def build_coral_mesh(paths: List[BranchPath]) -> bpy.types.Object:
    """Construct 3D tubular quad mesh with rounded caps for all branches in BMesh."""
    bm = bmesh.new()
    segments_ring = 14

    for path in paths:
        pts = path.points
        radii = path.radii
        n_pts = len(pts)
        if n_pts < 2:
            continue

        frames = compute_frames(pts)
        ring_verts_list = []

        for i in range(n_pts):
            center = pts[i]
            r = radii[i]
            t, n, b = frames[i]

            ring_verts = []
            for k in range(segments_ring):
                theta = (k / segments_ring) * 2.0 * math.pi
                pos = center + r * (math.cos(theta) * n + math.sin(theta) * b)
                v = bm.verts.new(pos)
                ring_verts.append(v)
            ring_verts_list.append(ring_verts)

        # Bridge cylinder rings
        for i in range(n_pts - 1):
            r1 = ring_verts_list[i]
            r2 = ring_verts_list[i + 1]
            for k in range(segments_ring):
                k_next = (k + 1) % segments_ring
                v1, v2 = r1[k], r1[k_next]
                v3, v4 = r2[k_next], r2[k]
                bm.faces.new((v1, v2, v3, v4))

        # Base bottom cap
        base_center_v = bm.verts.new(pts[0] - frames[0][0] * (radii[0] * 0.4))
        for k in range(segments_ring):
            k_next = (k + 1) % segments_ring
            bm.faces.new((ring_verts_list[0][k_next], ring_verts_list[0][k], base_center_v))

        # Rounded dome cap for finger tip
        tip_center = pts[-1]
        tip_tangent = frames[-1][0]
        tip_r = radii[-1]

        dome_center = tip_center + tip_tangent * (tip_r * 0.45)
        dome_r = tip_r * 0.65
        dome_verts = []
        for k in range(segments_ring):
            theta = (k / segments_ring) * 2.0 * math.pi
            pos = dome_center + dome_r * (math.cos(theta) * frames[-1][1] + math.sin(theta) * frames[-1][2])
            v = bm.verts.new(pos)
            dome_verts.append(v)

        last_ring = ring_verts_list[-1]
        for k in range(segments_ring):
            k_next = (k + 1) % segments_ring
            bm.faces.new((last_ring[k], last_ring[k_next], dome_verts[k_next], dome_verts[k]))

        apex_v = bm.verts.new(tip_center + tip_tangent * (tip_r * 1.05))
        for k in range(segments_ring):
            k_next = (k + 1) % segments_ring
            bm.faces.new((dome_verts[k], dome_verts[k_next], apex_v))

    # Add central base core to join roots naturally
    base_bm = bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=0.4)
    for v in base_bm['verts']:
        v.co.z = max(-0.02, v.co.z * 0.55)
        v.co.x *= 1.25
        v.co.y *= 1.25

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.015)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("CoralBaseMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("CoralBush", mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def apply_granular_surface_noise(obj: bpy.types.Object):
    """Subdivide branch mesh and displace vertices for granular porous skeleton texture."""
    mod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod.levels = 2
    mod.render_levels = 2

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)

    mesh = obj.data
    mesh.calc_normals_split()

    for v in mesh.vertices:
        p_high = v.co * 9.5
        n_high = mathutils.noise.fractal(p_high, 0.5, 2.0, 4)

        p_macro = v.co * 2.2
        n_macro = mathutils.noise.noise(p_macro)

        disp = (n_high * 0.011) + (n_macro * 0.022)
        v.co += v.normal * disp

    mesh.update()


def create_polyp_bump_mesh() -> bpy.types.Object:
    """Construct a single corallite polyp cup template mesh."""
    bm = bmesh.new()
    segments = 8
    radius = 0.018
    height = 0.015

    r_base = radius * 0.75
    r_mid = radius * 1.12
    r_top = radius * 0.90

    v_base, v_mid, v_top, v_inner = [], [], [], []

    for k in range(segments):
        theta = (k / segments) * 2.0 * math.pi
        c, s = math.cos(theta), math.sin(theta)

        v_base.append(bm.verts.new(Vector((c * r_base, s * r_base, 0.0))))
        v_mid.append(bm.verts.new(Vector((c * r_mid, s * r_mid, height * 0.45))))
        v_top.append(bm.verts.new(Vector((c * r_top, s * r_top, height))))
        v_inner.append(bm.verts.new(Vector((c * r_base * 0.35, s * r_base * 0.35, height * 0.35))))

    v_center = bm.verts.new(Vector((0, 0, height * 0.15)))

    for k in range(segments):
        k_next = (k + 1) % segments
        bm.faces.new((v_base[k], v_base[k_next], v_mid[k_next], v_mid[k]))
        bm.faces.new((v_mid[k], v_mid[k_next], v_top[k_next], v_top[k]))
        bm.faces.new((v_top[k], v_top[k_next], v_inner[k_next], v_inner[k]))
        bm.faces.new((v_inner[k], v_inner[k_next], v_center))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("PolypCupMesh")
    bm.to_mesh(mesh)
    bm.free()

    polyp_obj = bpy.data.objects.new("PolypCupTemplate", mesh)
    bpy.context.collection.objects.link(polyp_obj)
    polyp_obj.hide_viewport = True
    polyp_obj.hide_render = True
    return polyp_obj


def setup_polyp_geonodes(coral_obj: bpy.types.Object, polyp_obj: bpy.types.Object):
    """Scatter polyp corallite bumps across coral branches using GeoNodes."""
    mod = coral_obj.modifiers.new(name="PolypScatter", type='NODES')
    ng = bpy.data.node_groups.new(name="PolypScatterNodes", type='GeometryNodeTree')
    mod.node_group = ng

    in_sock = ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.move(in_sock, 0)
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')

    nodes = ng.nodes
    links = ng.links

    node_in = nodes.new('NodeGroupInput')
    node_out = nodes.new('NodeGroupOutput')

    distribute = nodes.new('GeometryNodeDistributePointsOnFaces')
    distribute.distribute_method = 'POISSON'
    distribute.inputs['Distance Min'].default_value = 0.021
    distribute.inputs['Density Max'].default_value = 3800.0

    obj_info = nodes.new('GeometryNodeObjectInfo')
    obj_info.inputs['Object'].default_value = polyp_obj

    rand_scale = nodes.new('FunctionNodeRandomValue')
    rand_scale.data_type = 'FLOAT_VECTOR'
    rand_scale.inputs['Min'].default_value = (0.75, 0.75, 0.75)
    rand_scale.inputs['Max'].default_value = (1.25, 1.25, 1.25)

    instance = nodes.new('GeometryNodeInstanceOnPoints')
    realize = nodes.new('GeometryNodeRealizeInstances')
    join = nodes.new('GeometryNodeJoinGeometry')

    # Link node tree
    links.new(node_in.outputs['Geometry'], distribute.inputs['Mesh'])
    links.new(distribute.outputs['Points'], instance.inputs['Points'])
    links.new(distribute.outputs['Rotation'], instance.inputs['Rotation'])

    links.new(obj_info.outputs['Geometry'], instance.inputs['Instance'])
    links.new(rand_scale.outputs['Value'], instance.inputs['Scale'])

    links.new(instance.outputs['Instances'], realize.inputs['Geometry'])

    links.new(node_in.outputs['Geometry'], join.inputs['Geometry'])
    links.new(realize.outputs['Geometry'], join.inputs['Geometry'])
    links.new(join.outputs['Geometry'], node_out.inputs['Geometry'])

    # Apply modifier to freeze polyps as real mesh geometry
    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)

    # Clean up template polyp object
    bpy.data.objects.remove(polyp_obj, do_unlink=True)


def main():
    clear_scene()

    # 1. Procedurally grow 3D bush branching system
    paths = generate_coral_tree_paths()

    # 2. Build smooth 3D tube geometry
    coral_obj = build_coral_mesh(paths)

    # 3. Apply granular skeletal surface displacement
    apply_granular_surface_noise(coral_obj)

    # 4. Generate & scatter polyp cup bumps as detailed surface geometry
    polyp_template = create_polyp_bump_mesh()
    setup_polyp_geonodes(coral_obj, polyp_template)

    # 5. Finalize shading & selection
    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)
    bpy.ops.object.shade_smooth()


main()
