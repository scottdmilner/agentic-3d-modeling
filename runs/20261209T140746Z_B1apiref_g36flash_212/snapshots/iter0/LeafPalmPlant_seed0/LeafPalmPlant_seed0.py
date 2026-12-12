import bpy
import bmesh
import math
from mathutils import Vector

def create_fan_palm_leaf():
    # 1. Clear scene & reset cursor
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if bpy.context.scene:
        bpy.context.scene.cursor.location = (0, 0, 0)

    bm = bmesh.new()

    # 2. Leaf Blade Parameters
    num_segments = 32                  # Number of radiating palmate segments
    angle_total = math.radians(220)     # Total angular fan spread (~220 degrees)
    angle_step = angle_total / num_segments
    half_angle = angle_total / 2.0

    r_in = 0.06                         # Inner hub radius near hastula
    r_fuse = 0.45                       # Radius up to which segments are fused
    r_max_center = 1.20                 # Max radius for central segments
    r_max_side = 0.70                   # Max radius for outer edge segments
    num_radial = 20                     # Subdivisions along radius

    for k in range(num_segments):
        norm_k = (k / (num_segments - 1)) * 2.0 - 1.0  # -1.0 to 1.0
        r_outer = r_max_center - (r_max_center - r_max_side) * (norm_k ** 2)
        theta_center = -half_angle + (k + 0.5) * angle_step

        seg_rows = []

        for j in range(num_radial):
            t_rad = j / num_radial
            r = r_in + (r_outer - r_in) * t_rad

            # Pleat height (V-shape amplitude)
            pleat_h = 0.04 * (r / r_max_center) * math.sin(t_rad * math.pi * 0.95)
            if t_rad < 0.1:
                pleat_h *= (t_rad / 0.1)

            # Overall leaf arching / dish curvature
            z_arch = -0.22 * ((r / r_max_center) ** 1.7) - 0.08 * (norm_k ** 2) * (r / r_max_center)
            if t_rad > 0.55:
                z_arch -= 0.14 * (((t_rad - 0.55) / 0.45) ** 2)

            # Cleft separation calculation for r > r_fuse
            if r <= r_fuse:
                w_factor = 1.0
            else:
                t_sep = (r - r_fuse) / (r_outer - r_fuse)
                w_factor = 1.0 - 0.35 * min(1.0, t_sep / 0.85)

            curr_half_step = (angle_step * 0.5) * w_factor
            theta_L = theta_center - curr_half_step
            theta_C = theta_center
            theta_R = theta_center + curr_half_step

            flex = 0.005 * math.sin(r * 12.0 + norm_k * 3.0)

            def make_pos(th, rad, z_pleat):
                x = rad * math.sin(th)
                y = rad * math.cos(th)
                z = z_arch + z_pleat + flex
                return Vector((x, y, z))

            vL = bm.verts.new(make_pos(theta_L, r, pleat_h))
            vC = bm.verts.new(make_pos(theta_C, r, -pleat_h))
            vR = bm.verts.new(make_pos(theta_R, r, pleat_h))

            seg_rows.append((vL, vC, vR))

        # Sharp leaf segment tip vertex
        z_tip = -0.22 - 0.08 * (norm_k ** 2) - 0.14
        flex_tip = 0.005 * math.sin(r_outer * 12.0 + norm_k * 3.0)
        x_tip = r_outer * math.sin(theta_center)
        y_tip = r_outer * math.cos(theta_center)
        vTip = bm.verts.new(Vector((x_tip, y_tip, z_tip + flex_tip)))

        # Build quad faces along segment body
        for j in range(num_radial - 1):
            vL0, vC0, vR0 = seg_rows[j]
            vL1, vC1, vR1 = seg_rows[j+1]

            bm.faces.new((vL0, vC0, vC1, vL1))
            bm.faces.new((vC0, vR0, vR1, vC1))

        # Tip triangle faces tapering to point
        vL_last, vC_last, vR_last = seg_rows[-1]
        bm.faces.new((vL_last, vC_last, vTip))
        bm.faces.new((vC_last, vR_last, vTip))

    # Weld adjacent segment boundaries in fused base area (r <= r_fuse)
    bm.verts.ensure_lookup_table()
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.008)

    # 3. Petiole (Stem) Construction
    num_pet_steps = 30
    petiole_points = []
    for i in range(num_pet_steps + 1):
        t = i / num_pet_steps
        py = -1.30 * (1.0 - t) + 0.02 * t
        pz = -0.55 * ((1.0 - t) ** 1.6)
        px = 0.0
        petiole_points.append(Vector((px, py, pz)))

    petiole_rings = []
    num_cross = 12
    for i, pt in enumerate(petiole_points):
        t = i / num_pet_steps
        rx = 0.032 * (1.0 - 0.35 * t)
        rz = 0.022 * (1.0 - 0.35 * t)

        tangent = (petiole_points[min(i+1, num_pet_steps)] - petiole_points[max(i-1, 0)]).normalized()
        up = Vector((0, 0, 1))
        right = tangent.cross(up).normalized()
        norm_up = right.cross(tangent).normalized()

        ring_verts = []
        for c in range(num_cross):
            a = (c / num_cross) * 2.0 * math.pi
            cos_a = math.cos(a)
            sin_a = math.sin(a)

            # Channel / groove on upper side of petiole
            local_rz = rz
            if sin_a > 0:
                local_rz *= (1.0 - 0.25 * (cos_a ** 2))

            offset = right * (cos_a * rx) + norm_up * (sin_a * local_rz)
            v = bm.verts.new(pt + offset)
            ring_verts.append(v)
        petiole_rings.append(ring_verts)

    # Petiole quad faces
    for i in range(num_pet_steps):
        r0 = petiole_rings[i]
        r1 = petiole_rings[i+1]
        for c in range(num_cross):
            c_next = (c + 1) % num_cross
            bm.faces.new((r0[c], r0[c_next], r1[c_next], r1[c]))

    # Cap base of petiole
    bm.faces.new(list(reversed(petiole_rings[0])))

    # 4. Hastula (Triangular insertion node at stem-blade junction)
    hastula_pts = [
        Vector((0.0, 0.09, 0.015)),      # Top apex into blade
        Vector((-0.04, 0.015, 0.01)),    # Left wing
        Vector((0.0, -0.025, 0.005)),    # Base center
        Vector((0.04, 0.015, 0.01)),     # Right wing
        Vector((0.0, 0.035, 0.026)),     # Central crest
    ]
    h_v = [bm.verts.new(p) for p in hastula_pts]
    bm.faces.new((h_v[0], h_v[1], h_v[4]))
    bm.faces.new((h_v[1], h_v[2], h_v[4]))
    bm.faces.new((h_v[2], h_v[3], h_v[4]))
    bm.faces.new((h_v[3], h_v[0], h_v[4]))

    # Smooth shading
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    for f in bm.faces:
        f.smooth = True

    # 5. Convert to Mesh Object
    mesh_data = bpy.data.meshes.new("FanPalmLeafMesh")
    bm.to_mesh(mesh_data)
    bm.free()

    obj = bpy.data.objects.new("FanPalmLeaf", mesh_data)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # 6. Modifiers
    mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.003
    mod_solid.offset = 0.0
    mod_solid.use_even_offset = True

    mod_subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_subsurf.levels = 1
    mod_subsurf.render_levels = 2

    bpy.ops.object.shade_smooth()

    # 7. Angle leaf for elevated perspective view
    obj.location = (0, 0, 0)
    obj.rotation_euler = (math.radians(25), math.radians(0), math.radians(-15))

    return obj

create_fan_palm_leaf()