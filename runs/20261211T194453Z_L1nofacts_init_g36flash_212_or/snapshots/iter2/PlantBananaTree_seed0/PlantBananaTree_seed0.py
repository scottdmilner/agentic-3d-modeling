import bpy
import math
from mathutils import Vector

# Clear existing objects in the scene
if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

def get_spine(s):
    """Evaluates position and orthonormal coordinate frame along a continuous Bezier spine.
    
    s = 0.0 is the stem base at ground level (z=0).
    s = 0.28 is the smooth transition into the leaf blade midrib.
    s = 1.0 is the leaf blade tip.
    """
    P0 = Vector((0.0, 0.0, 0.0))
    P1 = Vector((0.0, 0.04, 0.45))
    P2 = Vector((0.0, 0.50, 0.90))
    P3 = Vector((0.0, 1.60, 0.40))

    inv = 1.0 - s
    pos = (inv**3) * P0 + 3 * (inv**2) * s * P1 + 3 * inv * (s**2) * P2 + (s**3) * P3
    deriv = 3 * (inv**2) * (P1 - P0) + 6 * inv * s * (P2 - P1) + 3 * (s**2) * (P3 - P2)

    tangent = deriv.normalized()
    right = Vector((1.0, 0.0, 0.0))
    up = Vector((0.0, -tangent.z, tangent.y)).normalized()

    return pos, tangent, right, up

def create_petiole_stem(s_start=0.0, s_end=0.28):
    """Generates the single unified stem shaft rising cleanly from ground z=0 into the leaf base."""
    N_steps = 36
    N_cross = 18

    verts = []
    faces = []

    for i in range(N_steps):
        t = i / (N_steps - 1)
        s = s_start + t * (s_end - s_start)

        pos, tangent, right, up = get_spine(s)

        # Smooth taper from slightly wider base at ground to the leaf junction
        w = 0.040 * (1.0 - 0.30 * t)
        depth = 0.028 * (1.0 - 0.30 * t)

        for j in range(N_cross):
            theta = -math.pi * 0.68 + (math.pi * 1.36) * (j / (N_cross - 1))

            x_off = w * math.sin(theta)
            up_off = -depth * math.cos(theta)

            v_pos = pos + right * x_off + up * up_off
            verts.append((v_pos.x, v_pos.y, v_pos.z))

    for i in range(N_steps - 1):
        for j in range(N_cross - 1):
            v0 = i * N_cross + j
            v1 = v0 + 1
            v2 = (i + 1) * N_cross + j + 1
            v3 = (i + 1) * N_cross + j
            faces.append((v0, v1, v2, v3))

    mesh = bpy.data.meshes.new("PetioleMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    obj = bpy.data.objects.new("BananaPetiole", mesh)
    return obj

def create_banana_blade(s_start=0.28, s_end=1.0):
    """Generates the main banana leaf blade with an upward V-shape trough and subtle arching down to the tip."""
    Nu = 130  # Longitudinal resolution
    Nv = 44   # Cross-section resolution

    max_half_width = 0.26

    verts = []
    faces = []

    for i in range(Nu):
        u = i / (Nu - 1)
        s = s_start + u * (s_end - s_start)

        pos, tangent, right, up = get_spine(s)

        # Leaf width profile matching petiole base and tapering smoothly to tip
        w_scale = math.sin(math.pi * (u ** 0.65)) * (1.0 - 0.25 * u)
        half_w = 0.020 + max_half_width * w_scale

        for j in range(Nv):
            v = -1.0 + 2.0 * j / (Nv - 1)
            abs_v = abs(v)

            x_off = v * half_w

            # 1. Upward V-shape channel across the cross-section
            z_vshape = 0.13 * abs_v * (1.0 - 0.35 * u) * half_w

            # 2. Gentle downward swoop/droop at outer edges
            z_droop = -0.05 * (abs_v ** 2.4) * half_w

            # 3. Fine angled parallel venation (~75 degrees from midrib)
            u_vein = u - 0.11 * abs_v
            vein_freq = 90.0
            vein_disp = 0.0025 * math.cos(u_vein * math.pi * vein_freq) * (1.0 - 0.6 * abs_v) * half_w

            # 4. Central midrib groove
            if abs_v < 0.12:
                t_g = abs_v / 0.12
                z_groove = -0.010 * (1.0 - t_g * t_g) * (1.0 - 0.5 * u)
            else:
                z_groove = 0.0

            # 5. Subtle margin waviness
            z_wave = 0.004 * math.sin(u * math.pi * 15.0) * (abs_v ** 2)

            up_off = z_vshape + z_droop + vein_disp + z_groove + z_wave

            v_pos = pos + right * x_off + up * up_off
            verts.append((v_pos.x, v_pos.y, v_pos.z))

    for i in range(Nu - 1):
        for j in range(Nv - 1):
            v0 = i * Nv + j
            v1 = v0 + 1
            v2 = (i + 1) * Nv + j + 1
            v3 = (i + 1) * Nv + j
            faces.append((v0, v1, v2, v3))

    mesh = bpy.data.meshes.new("BananaBladeMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    obj = bpy.data.objects.new("BananaBlade", mesh)
    return obj

def create_underside_midrib(s_start=0.28, s_end=1.0):
    """Generates the prominent cylindrical midrib along the underside of the leaf."""
    N_steps = 100
    N_sides = 12

    verts = []
    faces = []

    for i in range(N_steps):
        u = i / (N_steps - 1)
        s = s_start + u * (s_end - s_start)

        pos, tangent, right, up = get_spine(s)

        # Midrib radius tapering from leaf base to tip
        radius = 0.014 * (1.0 - 0.85 * u)

        # Shift center slightly underneath the blade surface
        center = pos - up * (radius * 0.5)

        for j in range(N_sides):
            angle = 2.0 * math.pi * j / N_sides
            dx = radius * math.sin(angle)
            dup = -radius * math.cos(angle)

            v_pos = center + right * dx + up * dup
            verts.append((v_pos.x, v_pos.y, v_pos.z))

    for i in range(N_steps - 1):
        for j in range(N_sides):
            j_next = (j + 1) % N_sides
            v0 = i * N_sides + j
            v1 = i * N_sides + j_next
            v2 = (i + 1) * N_sides + j_next
            v3 = (i + 1) * N_sides + j
            faces.append((v0, v1, v2, v3))

    mesh = bpy.data.meshes.new("MidribMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    obj = bpy.data.objects.new("BananaMidrib", mesh)
    return obj

def main():
    collection = bpy.context.collection

    # Build plant components
    blade_obj = create_banana_blade()
    midrib_obj = create_underside_midrib()
    petiole_obj = create_petiole_stem()

    all_objs = [blade_obj, midrib_obj, petiole_obj]

    for obj in all_objs:
        collection.objects.link(obj)

    # Apply modifiers to blade for depth and smoothness
    solid_mod = blade_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid_mod.thickness = 0.0016

    subsurf_blade = blade_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_blade.levels = 1
    subsurf_blade.render_levels = 2

    subsurf_petiole = petiole_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_petiole.levels = 1
    subsurf_petiole.render_levels = 2

    subsurf_midrib = midrib_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_midrib.levels = 1
    subsurf_midrib.render_levels = 2

    # Enable smooth shading for all components
    for obj in all_objs:
        mesh = obj.data
        for poly in mesh.polygons:
            poly.use_smooth = True

    # Join components into a single cohesive young banana plant object
    bpy.ops.object.select_all(action='DESELECT')
    for obj in all_objs:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = blade_obj
    bpy.ops.object.join()

    final_obj = bpy.context.active_object
    final_obj.name = "Young_Banana_Plant"

    # Slight rotation to optimize side perspective framing
    final_obj.rotation_euler = (math.radians(3), math.radians(0), math.radians(-20))

if __name__ == "__main__":
    main()
