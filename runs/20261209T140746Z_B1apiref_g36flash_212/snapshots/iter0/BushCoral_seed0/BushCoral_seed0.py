import math
import random
from typing import List, Tuple
import bpy
import bmesh
import mathutils
from mathutils import Vector, Quaternion

# Set seed for reproducible procedural coral growth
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
        # Upward phototropic bias + lateral random wobble
        up_bias = Vector((0.0, 0.0, 0.15))
        noise_vec = Vector((
            random.uniform(-0.16, 0.16),
            random.uniform(-0.16, 0.16),
            random.uniform(-0.04, 0.12)
        ))

        curr_dir = (curr_dir + up_bias + noise_vec).normalized()
        curr_pos = curr_pos + curr_dir * step_len

        # Radius tapering towards tips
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
    num_primary = 12

    for i in range(num_primary):
        azimuth = (i / num_primary) * 2.0 * math.pi + random.uniform(-0.15, 0.15)
        elevation = random.uniform(math.radians(22), math.radians(58))

        dir_x = math.sin(elevation) * math.cos(azimuth)
        dir_y = math.sin(elevation) * math.sin(azimuth)
        dir_z = math.cos(elevation)

        initial_dir = Vector((dir_x, dir_y, dir_z)).normalized()
        start_pos = Vector((dir_x * 0.12, dir_y * 0.12, 0.05))

        grow_branch(
            paths=paths,
            start_pos=start_pos,
            initial_dir=initial_dir,
            start_radius=0.25,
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

        if curr_t.length < 1e-6:
            curr_t = prev_t.copy()

        axis = prev_t.cross(curr_t)
        if axis.length > 1e-6:
            axis.normalize()
            dot_val = max(-1.0, min(1.0, prev_t.dot(curr_t)))
            angle = math.acos(dot_val)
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
    segments_ring = 12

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

        dome_center = tip_center + tip_tangent * (tip_r * 0.5)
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

        apex_v = bm.verts.new(tip_center + tip_tangent * (tip_r * 1.1))
        for k in range(segments_ring):
            k_next = (k + 1) % segments_ring
            bm.faces.new((dome_verts[k], dome_verts[k_next], apex_v))

    # Add central base mound to join roots naturally
    base_bm = bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=0.45)
    for v in base_bm['verts']:
        v.co.z = max(-0.02, v.co.z * 0.48)
        v.co.x *= 1.35
        v.co.y *= 1.35

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.015)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("CoralBaseMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("CoralBush", mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def noise3d(p: Vector) -> float:
    """Deterministic multi-frequency trigonometric 3D noise."""
    x, y, z = p.x, p.y, p.z
    n = math.sin(x * 12.3 + y * 7.4 + z * 9.1)
    n += math.sin(x * 27.1 - y * 19.3 + z * 31.7) * 0.5
    n += math.sin(x * 53.4 + y * 41.2 - z * 47.9) * 0.25
    return n / 1.75


def apply_granular_surface_noise(obj: bpy.types.Object):
    """Subdivide branch mesh and displace vertices for granular skeleton texture."""
    mod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod.levels = 1
    mod.render_levels = 1

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)

    mesh = obj.data
    mesh.update()

    for v in mesh.vertices:
        p = v.co
        disp = (noise3d(p * 14.0) * 0.009) + (noise3d(p * 3.5) * 0.016)
        v.co += v.normal * disp

    mesh.update()


def add_polyp_cup(bm: bmesh.types.BMesh, center: Vector, normal: Vector, radius: float = 0.012):
    """Add a detailed 3D corallite polyp bump directly into the bmesh."""
    if normal.length < 1e-4:
        normal = Vector((0, 0, 1))
    else:
        normal = normal.normalized()

    if abs(normal.z) < 0.9:
        tangent = normal.cross(Vector((0, 0, 1))).normalized()
    else:
        tangent = normal.cross(Vector((1, 0, 0))).normalized()
    bitangent = normal.cross(tangent).normalized()

    segments = 6
    h_rim = 0.0065
    r_outer = radius * 1.2
    r_rim = radius * 0.9
    h_inner = 0.0015

    v_outer = []
    v_rim = []

    for k in range(segments):
        th = (k / segments) * 2.0 * math.pi
        c, s = math.cos(th), math.sin(th)

        off_outer = tangent * (c * r_outer) + bitangent * (s * r_outer)
        v_outer.append(bm.verts.new(center + off_outer))

        off_rim = tangent * (c * r_rim) + bitangent * (s * r_rim) + normal * h_rim
        v_rim.append(bm.verts.new(center + off_rim))

    v_center = bm.verts.new(center + normal * h_inner)

    # Outer wall faces
    for k in range(segments):
        kn = (k + 1) % segments
        bm.faces.new((v_outer[k], v_outer[kn], v_rim[kn], v_rim[k]))

    # Inner cup depression faces
    for k in range(segments):
        kn = (k + 1) % segments
        bm.faces.new((v_rim[k], v_rim[kn], v_center))


def scatter_polyp_bumps(obj: bpy.types.Object):
    """Scatter corallite polyp bumps across branch surfaces."""
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)

    # Pre-extract face centers and normals before altering bmesh topology
    candidates = []
    for f in bm.faces:
        c = f.calc_center_median()
        if c.z > 0.05 and f.calc_area() > 0.00005:
            candidates.append((c, f.normal.copy()))

    random.shuffle(candidates)
    num_polyps = min(1600, len(candidates))
    selected = candidates[:num_polyps]

    for center, normal in selected:
        r_polyp = random.uniform(0.010, 0.014)
        add_polyp_cup(bm, center, normal, radius=r_polyp)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def main():
    clear_scene()

    # 1. Procedurally grow 3D bush branching paths
    paths = generate_coral_tree_paths()

    # 2. Build smooth 3D tube geometry
    coral_obj = build_coral_mesh(paths)

    # 3. Apply granular skeletal surface displacement
    apply_granular_surface_noise(coral_obj)

    # 4. Scatter 3D polyp corallite bumps across branches
    scatter_polyp_bumps(coral_obj)

    # 5. Finalize smooth shading & active object state
    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)
    bpy.ops.object.shade_smooth()


main()
