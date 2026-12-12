import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    """Clear default scene objects."""
    bpy.ops.wm.read_factory_settings(use_empty=True)

def sample_bezier_cubic(p0, p1, p2, p3, num_samples=80):
    """Sample points along a cubic Bezier curve."""
    pts = []
    for i in range(num_samples):
        t = i / (num_samples - 1)
        pt = ((1 - t)**3) * p0 + 3 * ((1 - t)**2) * t * p1 + 3 * (1 - t) * (t**2) * p2 + (t**3) * p3
        pts.append(pt)
    return pts

def compute_frames(pts):
    """Compute continuous parallel transport reference frames along a 3D path."""
    n_pts = len(pts)
    tangents = []
    for i in range(n_pts):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == n_pts - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        tangents.append(t)

    normals = []
    binormals = []

    t0 = tangents[0]
    up = Vector((0, 1, 0)) if abs(t0.y) < 0.9 else Vector((1, 0, 0))
    n0 = t0.cross(up).normalized()
    b0 = t0.cross(n0).normalized()

    normals.append(n0)
    binormals.append(b0)

    for i in range(1, n_pts):
        t_prev = tangents[i - 1]
        t_curr = tangents[i]
        n_prev = normals[i - 1]

        v = t_prev.cross(t_curr)
        if v.length < 1e-6:
            n_curr = n_prev
        else:
            axis = v.normalized()
            angle = math.acos(max(-1.0, min(1.0, t_prev.dot(t_curr))))
            rot = Matrix.Rotation(angle, 3, axis)
            n_curr = (rot @ n_prev).normalized()

        n_curr = (n_curr - t_curr * t_curr.dot(n_curr)).normalized()
        b_curr = t_curr.cross(n_curr).normalized()

        normals.append(n_curr)
        binormals.append(b_curr)

    return tangents, normals, binormals

def create_ribbed_stem(name, pts, num_ribs, r_outer, r_inner, radius_factors, pts_per_rib=6):
    """Create a cactus stem with smooth lobed cross-sections along a 3D path."""
    tangents, normals, binormals = compute_frames(pts)
    num_rings = len(pts)
    verts_per_ring = num_ribs * pts_per_rib

    verts = []
    faces = []

    for i in range(num_rings):
        center = pts[i]
        N = normals[i]
        B = binormals[i]
        rf = radius_factors[i]

        for j in range(verts_per_ring):
            angle = 2.0 * math.pi * j / verts_per_ring
            # Smooth lobed rib profile formula
            rib_factor = (0.5 + 0.5 * math.cos(num_ribs * angle)) ** 0.65
            r = (r_inner + (r_outer - r_inner) * rib_factor) * rf

            u = r * math.cos(angle)
            v = r * math.sin(angle)

            pos = center + u * N + v * B
            verts.append(pos)

    # Tube side faces
    for i in range(num_rings - 1):
        ring1 = i * verts_per_ring
        ring2 = (i + 1) * verts_per_ring
        for j in range(verts_per_ring):
            j_next = (j + 1) % verts_per_ring
            v1 = ring1 + j
            v2 = ring1 + j_next
            v3 = ring2 + j_next
            v4 = ring2 + j
            faces.append([v1, v2, v3, v4])

    # Bottom cap
    bottom_center_idx = len(verts)
    verts.append(pts[0])
    for j in range(verts_per_ring):
        j_next = (j + 1) % verts_per_ring
        faces.append([bottom_center_idx, j_next, j])

    # Top cap
    top_center_idx = len(verts)
    verts.append(pts[-1])
    last_ring = (num_rings - 1) * verts_per_ring
    for j in range(verts_per_ring):
        j_next = (j + 1) % verts_per_ring
        faces.append([top_center_idx, last_ring + j, last_ring + j_next])

    mesh = bpy.data.meshes.new(name + "_mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj

def build_columnar_cactus():
    clear_scene()

    num_samples = 90

    # 1. Main Vertical Trunk Path & Radius Profile
    main_pts = []
    main_rf = []
    for i in range(num_samples):
        t = i / (num_samples - 1)
        z = 4.6 * t
        x = 0.03 * math.sin(t * math.pi * 2)
        y = 0.02 * math.cos(t * math.pi * 2) - 0.02
        main_pts.append(Vector((x, y, z)))

        if t < 0.06:
            f = 0.75 + 0.25 * (t / 0.06)
        elif t > 0.88:
            dt = (t - 0.88) / 0.12
            f = math.sqrt(max(0.0, 1.0 - dt * dt))
            f = max(f, 0.03)
        else:
            f = 1.0
        main_rf.append(f)

    # 2. Side Arm Path & Radius Profile (emerging seamlessly from lower left)
    arm_p0 = Vector((0.0, 0.0, 1.30))
    arm_p1 = Vector((-0.75, 0.0, 1.30))
    arm_p2 = Vector((-1.25, 0.0, 1.95))
    arm_p3 = Vector((-1.25, 0.0, 3.10))

    arm_pts = sample_bezier_cubic(arm_p0, arm_p1, arm_p2, arm_p3, num_samples)
    arm_rf = []
    for i in range(num_samples):
        t = i / (num_samples - 1)
        # Base flare to form a natural organic shoulder joint
        if t < 0.22:
            base_f = 1.25 - 0.25 * (t / 0.22)
        else:
            base_f = 1.0

        if t > 0.85:
            dt = (t - 0.85) / 0.15
            top_f = math.sqrt(max(0.0, 1.0 - dt * dt))
            top_f = max(top_f, 0.03)
        else:
            top_f = 1.0

        arm_rf.append(base_f * top_f)

    # 3. Build Main Stem and Arm Meshes
    main_obj = create_ribbed_stem("MainStem", main_pts, num_ribs=12, r_outer=0.45, r_inner=0.31, radius_factors=main_rf)
    arm_obj = create_ribbed_stem("SideArm", arm_pts, num_ribs=12, r_outer=0.33, r_inner=0.23, radius_factors=arm_rf)

    # 4. Boolean Union to merge trunk and arm into a single manifold geometry
    bpy.context.view_layer.objects.active = main_obj
    main_obj.select_set(True)
    arm_obj.select_set(True)

    bool_mod = main_obj.modifiers.new(name="UnionBranch", type='BOOLEAN')
    bool_mod.operation = 'UNION'
    bool_mod.object = arm_obj
    bool_mod.solver = 'EXACT'

    bpy.ops.object.modifier_apply(modifier=bool_mod.name)
    bpy.data.objects.remove(arm_obj, do_unlink=True)

    # 5. Voxel Remesh to completely reconstruct topology at the branch socket,
    # eliminating all pinched vertices, slivers, and boolean creasing.
    remesh_mod = main_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh_mod.mode = 'VOXEL'
    remesh_mod.voxel_size = 0.032
    remesh_mod.adaptivity = 0.0
    bpy.ops.object.modifier_apply(modifier=remesh_mod.name)

    # 6. Smooth modifier to blend the joint smoothly into the surrounding ribs
    smooth_mod = main_obj.modifiers.new(name="SmoothJunction", type='SMOOTH')
    smooth_mod.factor = 0.55
    smooth_mod.iterations = 4

    # 7. Subdivision surface modifier for smooth, lobed rib contours
    subsurf_mod = main_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf_mod.levels = 1
    subsurf_mod.render_levels = 2

    # 8. Final setup & shading
    main_obj.name = "ColumnarCactus"
    bpy.ops.object.shade_smooth()
    main_obj.select_set(True)

build_columnar_cactus()