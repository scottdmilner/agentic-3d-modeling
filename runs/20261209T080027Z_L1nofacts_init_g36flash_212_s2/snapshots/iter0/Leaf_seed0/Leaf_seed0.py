import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear existing scene objects
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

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
        # t ranges from 0.0 (base of petiole) to 1.0 (pointed tip)
        y = t * L
        # Natural longitudinal arch: rises gently then dips downward toward tip
        z = 0.45 * math.sin(math.pi * (t ** 0.75)) - 0.35 * (t ** 1.35)
        # Subtle lateral S-curve for organic 3D posture
        x = 0.16 * math.sin(math.pi * t) + 0.05 * math.sin(2.0 * math.pi * t)
        return Vector((x, y, z))

    rings = []

    for i in range(Ny):
        t = i / (Ny - 1)

        # Coordinate frame along the spine curve (Frenet-like frame)
        dt = 0.001
        p_curr = get_spine_point(t)
        p_next = get_spine_point(min(1.0, t + dt))
        p_prev = get_spine_point(max(0.0, t - dt))

        T = (p_next - p_prev).normalized()  # Tangent vector

        ref_up = Vector((0.0, 0.0, 1.0))
        if abs(T.z) > 0.95:
            ref_up = Vector((1.0, 0.0, 0.0))

        R = T.cross(ref_up).normalized()    # Local Right vector
        U = R.cross(T).normalized()         # Local Up vector

        # Subtle natural axial twist along the length
        twist_angle = math.radians(16.0) * math.sin(math.pi * t) * (t ** 0.5)
        rot_twist = Matrix.Rotation(twist_angle, 3, T)
        R = rot_twist @ R
        U = rot_twist @ U

        # Blend factor between petiole (stem) and leaf blade
        k_blade = max(0.0, min(1.0, (t - 0.07) / 0.06))

        # Width profile: narrow petiole transitioning into elongated blade tapering to point
        if t < 0.07:
            W = 0.024 * (1.0 - (t / 0.07) * 0.15)
            tb = 0.0
        else:
            tb = (t - 0.07) / 0.93
            # Slender blade width tapering gracefully to zero at the tip
            w_shape = math.sin(math.pi * (tb ** 0.55)) * ((1.0 - tb) ** 0.45)
            W = 0.022 * (1.0 - k_blade) + (0.33 * w_shape + 0.006) * k_blade

        # Cross-sectional parameters
        v_angle = math.radians(15.0) * k_blade       # Transverse V-shape fold
        top_crease = 0.006 * k_blade                 # Central midrib groove on top
        thickness = 0.02 * (1.0 - k_blade) + (0.006 * (1.0 - 0.55 * t)) * k_blade
        midrib_prominence = 0.024 * (1.0 - k_blade) + (0.020 * math.exp(-2.5 * tb)) * k_blade + 0.003

        # Tip convergence handling
        if i == Ny - 1:
            v_tip = bm.verts.new(p_curr)
            rings.append([v_tip])
            continue

        ring_verts = []
        for j in range(Nphi):
            phi = (j / Nphi) * 2.0 * math.pi
            s = math.cos(phi)  # Ranges from -1 (left edge) to +1 (right edge)

            r_pos = s * W

            # V-fold cross section elevation
            z_v = abs(s) * W * math.tan(v_angle)

            # Subtle secondary vein undulating micro-geometry
            vein_ripple = 0.0018 * k_blade * math.sin(16.0 * math.pi * t - 5.5 * abs(s)) * (1.0 - abs(s)) * (1.0 - tb)

            sin_phi = math.sin(phi)

            if sin_phi >= 0:
                # Top surface profile with central midrib crease
                c_dep = - top_crease * math.exp(- (s * 5.0) ** 2)
                h_off = z_v + c_dep + vein_ripple + sin_phi * (0.5 * thickness)
            else:
                # Underside profile with prominent raised central midrib stem
                m_bump = midrib_prominence * math.exp(- (s * 4.2) ** 2)
                h_off = z_v - abs(sin_phi) * (0.5 * thickness + m_bump)

            # Transform 2D profile position to 3D world space
            pt = p_curr + r_pos * R + h_off * U
            v = bm.verts.new(pt)
            ring_verts.append(v)

        rings.append(ring_verts)

    # Build quad faces along longitudinal rings
    for i in range(Ny - 2):
        r1 = rings[i]
        r2 = rings[i + 1]
        for j in range(Nphi):
            j_next = (j + 1) % Nphi
            v1 = r1[j]
            v2 = r1[j_next]
            v3 = r2[j_next]
            v4 = r2[j]
            bm.faces.new((v1, v2, v3, v4))

    # Connect penultimate ring to the sharp tip vertex
    r_penultimate = rings[Ny - 2]
    v_tip = rings[Ny - 1][0]
    for j in range(Nphi):
        j_next = (j + 1) % Nphi
        v1 = r_penultimate[j]
        v2 = r_penultimate[j_next]
        bm.faces.new((v1, v2, v_tip))

    # Cap petiole base ring
    r_base = rings[0]
    bm.faces.new(reversed(r_base))

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    # Apply smooth shading across all polygons
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision surface modifier for smooth organic curvature
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Set object origin near petiole base and orient for dynamic 3/4 perspective presentation
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    
    obj.rotation_euler = (math.radians(20), math.radians(-30), math.radians(35))

create_elongated_leaf()