import bpy
import bmesh
import math
from mathutils import Vector

def create_fan_palm_leaf():
    # 1. Clear default scene & reset cursor
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if bpy.context.scene:
        bpy.context.scene.cursor.location = (0, 0, 0)

    # 2. Leaf Blade Parameters
    num_segments = 30                 # Number of radiating palmate segments
    angle_total = math.radians(215)    # Total angular fan spread (~215 degrees)
    r_in = 0.07                        # Inner hub radius (near hastula)
    r_fuse = 0.42                      # Radius up to which segments are fused
    r_max_center = 1.15                # Max radius for central segments
    r_max_side = 0.72                  # Max radius for outer edge segments
    num_radial = 22                    # Subdivisions along radius

    bm = bmesh.new()

    angle_step = angle_total / num_segments
    half_angle = angle_total / 2.0

    # Grid of BMVerts: shape (num_segments, num_radial + 1, 3 -> [Left, Center, Right])
    vert_grid = []

    for k in range(num_segments):
        seg_verts = []
        theta_center = -half_angle + (k + 0.5) * angle_step
        
        # Arch outline: central segments are longest, sides curve shorter
        norm_k = (k / (num_segments - 1)) * 2.0 - 1.0  # -1.0 to 1.0
        r_outer = r_max_center - (r_max_center - r_max_side) * (norm_k ** 2)
        
        for j in range(num_radial + 1):
            t_rad = j / num_radial
            r = r_in + (r_outer - r_in) * t_rad
            
            # Pleat height (V-shape amplitude) grows along radius then narrows near tip
            pleat_h = 0.045 * (r / r_max_center) * math.sin(t_rad * math.pi * 0.92)
            if t_rad < 0.08:
                pleat_h *= (t_rad / 0.08)
                
            # Leaf blade overall arching curvature (domed dish shape)
            z_arch = -0.24 * (r / r_max_center) ** 1.7 - 0.07 * (norm_k ** 2) * (r / r_max_center)
            
            # Outer segment droop
            if t_rad > 0.55:
                z_arch -= 0.16 * ((t_rad - 0.55) / 0.45) ** 2.0

            # Cleft separation calculation for r > r_fuse
            if r <= r_fuse:
                w_factor = 1.0
            else:
                t_sep = (r - r_fuse) / (r_outer - r_fuse)
                if t_sep < 0.82:
                    w_factor = 1.0 - 0.38 * (t_sep / 0.82)
                else:
                    # Narrowing taper to segment tip
                    t_tip = (t_sep - 0.82) / 0.18
                    w_factor = (1.0 - 0.38) * (1.0 - 0.88 * t_tip)
            
            curr_half_step = (angle_step * 0.5) * w_factor
            theta_L = theta_center - curr_half_step
            theta_C = theta_center
            theta_R = theta_center + curr_half_step

            # Radial coordinate generator with subtle organic flex
            def get_pos(theta, rad, z_off):
                x = rad * math.sin(theta)
                y = rad * math.cos(theta)
                flex = 0.006 * math.sin(rad * 14.0 + norm_k * 4.0)
                z = z_arch + z_off + flex
                return Vector((x, y, z))

            pos_L = get_pos(theta_L, r, pleat_h)
            pos_C = get_pos(theta_C, r, -pleat_h)  # Valley at segment center
            pos_R = get_pos(theta_R, r, pleat_h)

            vL = bm.verts.new(pos_L)
            vC = bm.verts.new(pos_C)
            vR = bm.verts.new(pos_R)

            seg_verts.append([vL, vC, vR])
            
        vert_grid.append(seg_verts)

    # Weld vertices between adjacent segments where r <= r_fuse
    for k in range(num_segments - 1):
        norm_k1 = ((k + 1) / (num_segments - 1)) * 2.0 - 1.0
        r_outer_k1 = r_max_center - (r_max_center - r_max_side) * (norm_k1 ** 2)
        
        for j in range(num_radial + 1):
            t_rad = j / num_radial
            r_val = r_in + (r_outer_k1 - r_in) * t_rad
            
            if r_val <= r_fuse:
                v_shared = vert_grid[k][j][2]  # Right fold of segment k
                v_old = vert_grid[k+1][j][0]   # Left fold of segment k+1
                if v_old in bm.verts:
                    vert_grid[k+1][j][0] = v_shared
                    bm.verts.remove(v_old)

    # Build leaf blade faces
    for k in range(num_segments):
        for j in range(num_radial):
            vL0, vC0, vR0 = vert_grid[k][j]
            vL1, vC1, vR1 = vert_grid[k][j+1]

            # Left fold to Center valley quad
            if len({vL0, vC0, vC1, vL1}) == 4:
                bm.faces.new((vL0, vC0, vC1, vL1))

            # Center valley to Right fold quad
            if len({vC0, vR0, vR1, vC1}) == 4:
                bm.faces.new((vC0, vR0, vR1, vC1))

    # 3. Construct Petiole (Stem)
    num_pet_steps = 28
    petiole_points = []
    for i in range(num_pet_steps + 1):
        t = i / num_pet_steps
        py = -1.25 * (1.0 - t) + 0.02 * t
        pz = -0.52 * ((1.0 - t) ** 1.55) + 0.0 * t
        px = 0.0
        petiole_points.append(Vector((px, py, pz)))

    petiole_rings = []
    num_cross = 12
    for i, pt in enumerate(petiole_points):
        t = i / num_pet_steps
        # Tapering dimensions from base to leaf attachment
        rx = 0.034 * (1.0 - 0.38 * t)
        rz = 0.024 * (1.0 - 0.38 * t)
        
        tangent = (petiole_points[min(i+1, num_pet_steps)] - petiole_points[max(i-1, 0)]).normalized()
        up = Vector((0, 0, 1))
        right = tangent.cross(up).normalized()
        norm_up = right.cross(tangent).normalized()

        ring_verts = []
        for c in range(num_cross):
            a = (c / num_cross) * 2.0 * math.pi
            cos_a = math.cos(a)
            sin_a = math.sin(a)
            
            # Subtle concave upper channel along petiole
            local_rz = rz
            if sin_a > 0:
                local_rz *= (1.0 - 0.28 * (cos_a ** 2))
                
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
            
    # Cap petiole base
    bm.faces.new(list(reversed(petiole_rings[0])))

    # 4. Hastula (Triangular junction boss at leaf blade insertion)
    hastula_pts = [
        Vector((0.0, 0.085, 0.014)),       # Top apex pointing into leaf
        Vector((-0.038, 0.012, 0.009)),    # Left wing
        Vector((0.0, -0.022, 0.005)),      # Base center
        Vector((0.038, 0.012, 0.009)),     # Right wing
        Vector((0.0, 0.032, 0.024)),       # Central raised crest
    ]
    h_v = [bm.verts.new(p) for p in hastula_pts]
    bm.faces.new((h_v[0], h_v[1], h_v[4]))
    bm.faces.new((h_v[1], h_v[2], h_v[4]))
    bm.faces.new((h_v[2], h_v[3], h_v[4]))
    bm.faces.new((h_v[3], h_v[0], h_v[4]))

    # Set smooth shading on bmesh faces
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    for f in bm.faces:
        f.smooth = True

    # Convert BMesh to Mesh Data
    mesh_data = bpy.data.meshes.new("FanPalmLeafMesh")
    bm.to_mesh(mesh_data)
    bm.free()

    # Create Object
    obj = bpy.data.objects.new("FanPalmLeaf", mesh_data)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # 5. Modifiers
    # Solidify modifier for leaf blade surface thickness
    mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.0032
    mod_solid.offset = 0.0
    mod_solid.nonmanifold_thickness_mode = 'CONSTRAIN'

    # Subdivision Surface modifier for smooth pleats and organic curves
    mod_subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_subsurf.levels = 1
    mod_subsurf.render_levels = 2

    # Smooth shading operator call compatible with Blender 5.0
    bpy.ops.object.shade_smooth()

    # 6. Orientation for elevated perspective view
    obj.location = (0, 0, 0)
    obj.rotation_euler = (math.radians(28), math.radians(0), math.radians(-12))

    return obj

create_fan_palm_leaf()