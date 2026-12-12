import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear existing scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

def create_elongated_leaf():
    mesh = bpy.data.meshes.new("ElongatedLeafMesh")
    obj = bpy.data.objects.new("ElongatedLeaf", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    Ny = 72      # Longitudinal steps along leaf length
    Nx = 10      # Transverse steps across leaf width
    L = 3.8      # Total length

    # Curve function for spine (arch + gentle lateral sweep)
    def get_spine_point(t):
        y = (t - 0.25) * L
        z = 0.32 * math.sin(math.pi * (t ** 0.8)) - 0.18 * (t ** 1.3)
        x = 0.10 * math.sin(math.pi * t)
        return Vector((x, y, z))

    v_top = []
    v_bot = []

    for i in range(Ny):
        t = i / (Ny - 1)

        dt = 0.001
        p_curr = get_spine_point(t)
        p_next = get_spine_point(min(1.0, t + dt))
        p_prev = get_spine_point(max(0.0, t - dt))

        T = (p_next - p_prev).normalized()

        ref_up = Vector((0.0, 0.0, 1.0))
        if abs(T.z) > 0.9:
            ref_up = Vector((1.0, 0.0, 0.0))

        R = T.cross(ref_up).normalized()
        U = R.cross(T).normalized()

        # Natural subtle twist
        twist = math.radians(12.0) * math.sin(math.pi * t) * math.sqrt(t)
        rot = Matrix.Rotation(twist, 3, T)
        R = rot @ R
        U = rot @ U

        # Transition from petiole stem to leaf blade
        if t < 0.10:
            k_blade = 0.0
            tb = 0.0
            W = 0.018 + 0.005 * (t / 0.10)
        else:
            k_blade = min(1.0, (t - 0.10) / 0.05)
            tb = (t - 0.10) / 0.90
            w_shape = math.sin(math.pi * (tb ** 0.55)) * ((1.0 - tb) ** 0.42)
            W = (0.022 * (1.0 - k_blade)) + (0.28 * w_shape + 0.002) * k_blade

        v_angle = math.radians(14.0) * k_blade
        top_groove = 0.005 * k_blade
        midrib_bump = 0.022 * (1.0 - k_blade) + (0.018 * math.exp(-2.2 * tb) + 0.004) * k_blade

        th_center = 0.016 * (1.0 - k_blade) + 0.006 * (1.0 - 0.5 * tb) * k_blade
        th_edge = 0.012 * (1.0 - k_blade) + 0.0015 * k_blade

        row_top = []
        row_bot = []

        for u in range(Nx + 1):
            s = -1.0 + 2.0 * (u / Nx)
            r_pos = s * W

            z_v = abs(s) * W * math.tan(v_angle)

            # Secondary vein undulation micro-geometry
            ripple = 0.0012 * k_blade * math.sin(16.0 * math.pi * t - 5.0 * abs(s)) * (1.0 - abs(s)) * (1.0 - tb)

            th = th_edge + (th_center - th_edge) * (1.0 - s * s)

            c_dep = top_groove * math.exp(- (s * 4.5) ** 2)
            m_bump = midrib_bump * math.exp(- (s * 3.8) ** 2)

            h_top = z_v - c_dep + ripple + 0.5 * th
            h_bot = z_v - m_bump - 0.5 * th

            pt_top = p_curr + r_pos * R + h_top * U
            pt_bot = p_curr + r_pos * R + h_bot * U

            row_top.append(bm.verts.new(pt_top))
            row_bot.append(bm.verts.new(pt_bot))

        v_top.append(row_top)
        v_bot.append(row_bot)

    # Build top and bottom quad surfaces
    for i in range(Ny - 1):
        for u in range(Nx):
            bm.faces.new((v_top[i][u], v_top[i+1][u], v_top[i+1][u+1], v_top[i][u+1]))
            bm.faces.new((v_bot[i][u], v_bot[i][u+1], v_bot[i+1][u+1], v_bot[i+1][u]))

    # Side border walls
    for i in range(Ny - 1):
        bm.faces.new((v_top[i][0], v_bot[i][0], v_bot[i+1][0], v_top[i+1][0]))
        bm.faces.new((v_top[i][Nx], v_top[i+1][Nx], v_bot[i+1][Nx], v_bot[i][Nx]))

    # End caps (petiole base and tip)
    for u in range(Nx):
        bm.faces.new((v_top[0][u], v_bot[0][u], v_bot[0][u+1], v_top[0][u+1]))
        bm.faces.new((v_top[Ny-1][u], v_top[Ny-1][u+1], v_bot[Ny-1][u+1], v_bot[Ny-1][u]))

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    # Apply smooth shading safely across Blender versions
    if hasattr(mesh, "shade_smooth"):
        mesh.shade_smooth()
    else:
        for poly in mesh.polygons:
            poly.use_smooth = True

    # Subdivision surface modifier for continuous smooth curves
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Set selection & active object
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    # Orient leaf object for three-quarter perspective display
    obj.rotation_euler = (math.radians(15), math.radians(-25), math.radians(30))

create_elongated_leaf()