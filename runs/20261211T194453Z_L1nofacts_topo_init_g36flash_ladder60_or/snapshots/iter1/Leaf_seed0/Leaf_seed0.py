import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear existing scene objects
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

def fill_ring_with_quad_grid(bm, ring_verts, flip_normals=False):
    """
    Caps a 24-vertex boundary ring with a 2x10 grid of pure quad faces.
    Eliminates triangle fans, n-gons, and high-valence poles.
    """
    G = [[None for _ in range(11)] for _ in range(3)]

    # Map the 24 perimeter ring vertices to the boundary of the 3x11 grid array
    G[1][10] = ring_verts[0]
    for k in range(11):
        G[0][10 - k] = ring_verts[1 + k]
    G[1][0] = ring_verts[12]
    for k in range(11):
        G[2][k] = ring_verts[13 + k]

    # Create interior grid vertices by interpolating across the cap profile
    for y in range(1, 10):
        p_top = G[0][y].co
        p_bot = G[2][y].co
        p_mid = 0.5 * (p_top + p_bot)
        G[1][y] = bm.verts.new(p_mid)

    # Construct all interior quad faces
    for x in range(2):
        for y in range(10):
            v_tl = G[x][y]
            v_tr = G[x][y + 1]
            v_br = G[x + 1][y + 1]
            v_bl = G[x + 1][y]

            if flip_normals:
                bm.faces.new((v_tl, v_bl, v_br, v_tr))
            else:
                bm.faces.new((v_tl, v_tr, v_br, v_bl))

def create_elongated_leaf():
    mesh = bpy.data.meshes.new("ElongatedLeafMesh")
    obj = bpy.data.objects.new("ElongatedLeaf", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    Ny = 90      # Longitudinal resolution along the leaf length
    Nphi = 24    # Cross-sectional perimeter resolution

    L = 4.5      # Total length of the leaf assembly (petiole + blade)

    # Central spine curve function defining 3D curvature
    def get_spine_point(t):
        y = t * L
        z = 0.45 * math.sin(math.pi * (t ** 0.75)) - 0.35 * (t ** 1.35)
        x = 0.16 * math.sin(math.pi * t) + 0.05 * math.sin(2.0 * math.pi * t)
        return Vector((x, y, z))

    rings = []

    for i in range(Ny):
        t = i / (Ny - 1)

        dt = 0.001
        p_curr = get_spine_point(t)
        p_next = get_spine_point(min(1.0, t + dt))
        p_prev = get_spine_point(max(0.0, t - dt))

        T = (p_next - p_prev).normalized()

        ref_up = Vector((0.0, 0.0, 1.0))
        if abs(T.z) > 0.95:
            ref_up = Vector((1.0, 0.0, 0.0))

        R = T.cross(ref_up).normalized()
        U = R.cross(T).normalized()

        twist_angle = math.radians(16.0) * math.sin(math.pi * t) * (t ** 0.5)
        rot_twist = Matrix.Rotation(twist_angle, 3, T)
        R = rot_twist @ R
        U = rot_twist @ U

        k_blade = max(0.0, min(1.0, (t - 0.07) / 0.06))

        if t < 0.07:
            W = 0.024 * (1.0 - (t / 0.07) * 0.15)
            tb = 0.0
        else:
            tb = (t - 0.07) / 0.93
            w_shape = math.sin(math.pi * (tb ** 0.55)) * ((1.0 - tb) ** 0.45)
            W = 0.022 * (1.0 - k_blade) + (0.33 * w_shape + 0.002) * k_blade

        v_angle = math.radians(15.0) * k_blade
        top_crease = 0.006 * k_blade
        thickness = 0.02 * (1.0 - k_blade) + (0.005 * (1.0 - 0.55 * t)) * k_blade
        midrib_prominence = 0.024 * (1.0 - k_blade) + (0.020 * math.exp(-2.5 * tb)) * k_blade + 0.003

        ring_verts = []
        for j in range(Nphi):
            phi = (j / Nphi) * 2.0 * math.pi
            s = math.cos(phi)

            r_pos = s * W
            z_v = abs(s) * W * math.tan(v_angle)
            vein_ripple = 0.0018 * k_blade * math.sin(16.0 * math.pi * t - 5.5 * abs(s)) * (1.0 - abs(s)) * (1.0 - tb)

            sin_phi = math.sin(phi)

            if sin_phi >= 0:
                c_dep = - top_crease * math.exp(- (s * 5.0) ** 2)
                h_off = z_v + c_dep + vein_ripple + sin_phi * (0.5 * thickness)
            else:
                m_bump = midrib_prominence * math.exp(- (s * 4.2) ** 2)
                h_off = z_v - abs(sin_phi) * (0.5 * thickness + m_bump)

            pt = p_curr + r_pos * R + h_off * U
            v = bm.verts.new(pt)
            ring_verts.append(v)

        rings.append(ring_verts)

    # Connect longitudinal rings with continuous quad loops
    for i in range(Ny - 1):
        r1 = rings[i]
        r2 = rings[i + 1]
        for j in range(Nphi):
            j_next = (j + 1) % Nphi
            v1 = r1[j]
            v2 = r1[j_next]
            v3 = r2[j_next]
            v4 = r2[j]
            bm.faces.new((v1, v4, v3, v2))

    # Cap petiole base and leaf tip using pure quad grid topology
    fill_ring_with_quad_grid(bm, rings[0], flip_normals=True)
    fill_ring_with_quad_grid(bm, rings[Ny - 1], flip_normals=False)

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    obj.rotation_euler = (math.radians(20), math.radians(-30), math.radians(35))

create_elongated_leaf()