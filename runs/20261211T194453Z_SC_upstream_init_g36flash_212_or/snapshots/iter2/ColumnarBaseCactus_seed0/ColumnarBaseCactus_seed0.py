import bpy
import math
from mathutils import Vector, Matrix

def clear_scene():
    """Clear default scene objects."""
    bpy.ops.wm.read_factory_settings(use_empty=True)

def sample_bezier_cubic(p0, p1, p2, p3, num_samples=100):
    """Sample points along a cubic Bezier curve."""
    pts = []
    for i in range(num_samples):
        t = i / (num_samples - 1)
        pt = ((1 - t)**3) * p0 + 3 * ((1 - t)**2) * t * p1 + 3 * (1 - t) * (t**2) * p2 + (t**3) * p3
        pts.append(pt)
    return pts

def compute_frames(pts):
    """Compute continuous parallel transport reference frames along a path."""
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

def create_cactus_stem(name, pts, num_ribs=12, r_mean=0.42, rib_depth=0.07, verts_per_ring=96):
    """Create a cactus stem with smooth sinusoidal lobed ribs."""
    tangents, normals, binormals = compute_frames(pts)
    num_rings = len(pts)

    verts = []
    faces = []

    for i in range(num_rings):
        center = pts[i]
        N = normals[i]
        B = binormals[i]
        t = i / (num_rings - 1)

        # Radius tapering for smooth rounded dome top and tapered base
        if t < 0.05:
            rf = math.sin((t / 0.05) * (math.pi / 2)) * 0.3 + 0.7
        elif t > 0.88:
            dt = (t - 0.88) / 0.12
            rf = math.sqrt(max(0.001, 1.0 - dt * dt))
        else:
            rf = 1.0

        for j in range(verts_per_ring):
            angle = 2.0 * math.pi * j / verts_per_ring
            # Smooth lobed rib profile (harmonic formula for rounded crests and U-grooves)
            r_profile = r_mean + rib_depth * math.cos(num_ribs * angle) - 0.015 * math.cos(2 * num_ribs * angle)
            r = max(0.01, r_profile * rf)

            u = r * math.cos(angle)
            v = r * math.sin(angle)

            pos = center + u * N + v * B
            verts.append(pos)

    # Side quad faces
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

    num_samples = 100

    # 1. Main Stem Path (Vertical with slight organic sway)
    main_pts = []
    for i in range(num_samples):
        t = i / (num_samples - 1)
        z = 4.5 * t
        x = 0.03 * math.sin(t * math.pi)
        y = 0.02 * math.cos(t * math.pi) - 0.02
        main_pts.append(Vector((x, y, z)))

    # 2. Left Curved Branch Arm Path
    arm_p0 = Vector((-0.1, 0.0, 1.25))
    arm_p1 = Vector((-0.9, 0.0, 1.05))
    arm_p2 = Vector((-1.25, 0.0, 1.85))
    arm_p3 = Vector((-1.25, 0.0, 3.00))

    arm_pts = sample_bezier_cubic(arm_p0, arm_p1, arm_p2, arm_p3, num_samples)

    # 3. Create Main Stem & Side Branch Arm
    main_obj = create_cactus_stem("MainStem", main_pts, num_ribs=12, r_mean=0.42, rib_depth=0.07, verts_per_ring=96)
    arm_obj = create_cactus_stem("SideArm", arm_pts, num_ribs=10, r_mean=0.32, rib_depth=0.055, verts_per_ring=80)

    # 4. Join meshes into one object
    bpy.ops.object.select_all(action='DESELECT')
    main_obj.select_set(True)
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = main_obj
    bpy.ops.object.join()

    cactus_obj = main_obj
    cactus_obj.name = "ColumnarCactus"

    # 5. Seamless Voxel Remesh to join stem and branch cleanly without boolean artifacts
    remesh_mod = cactus_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh_mod.mode = 'VOXEL'
    remesh_mod.voxel_size = 0.022
    remesh_mod.adaptivity = 0.0
    remesh_mod.use_smooth_shade = True

    bpy.ops.object.modifier_apply(modifier=remesh_mod.name)

    # 6. Smooth modifier to refine remeshed surface
    smooth_mod = cactus_obj.modifiers.new(name="Smooth", type='SMOOTH')
    smooth_mod.factor = 0.5
    smooth_mod.iterations = 2
    bpy.ops.object.modifier_apply(modifier=smooth_mod.name)

    # 7. Final Subdivision Surface for smooth production finish
    subsurf_mod = cactus_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf_mod.levels = 1
    subsurf_mod.render_levels = 1

    # Ensure smooth shading on all polygons
    for poly in cactus_obj.data.polygons:
        poly.use_smooth = True

build_columnar_cactus()