import math
import bmesh
import bpy
from mathutils import Matrix, Vector

# Clear default scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for block in bpy.data.meshes:
    bpy.data.meshes.remove(block)
for block in bpy.data.materials:
    bpy.data.materials.remove(block)
for block in bpy.data.cameras:
    bpy.data.cameras.remove(block)
for block in bpy.data.lights:
    bpy.data.lights.remove(block)

def build_fan_palm_leaf():
    # --- Parameters ---
    num_segments = 38
    fan_angle = math.radians(210)
    R_max = 1.15
    r_hastula = 0.045
    M_rings = 16
    M_fused = 6  # Rings 0..6 are webbed/fused; 7..15 split into individual segments

    bm = bmesh.new()

    # Dictionary to track created vertices: (seg_idx, ring_idx, rib_idx) -> BMVert
    # rib_idx: 0 = Left valley, 1 = Center peak, 2 = Right valley
    vert_map = {}
    half_fan = fan_angle / 2.0

    # ==========================================
    # 1. BLADE GEOMETRY (Palmate Accordion Fan)
    # ==========================================
    for i in range(num_segments):
        t_seg = i / (num_segments - 1) if num_segments > 1 else 0.5
        theta_center = -half_fan + t_seg * fan_angle
        d_theta = fan_angle / (2.0 * (num_segments - 1))

        theta_L_base = theta_center - d_theta
        theta_R_base = theta_center + d_theta

        # Natural fan contour: central segments longest, outer side segments slightly shorter
        shape_factor = 0.72 + 0.28 * math.cos(theta_center)
        R_i = R_max * shape_factor

        for m in range(M_rings):
            u = m / M_rings
            r = r_hastula + u * (R_i - r_hastula)

            # Finger separation logic for outer unfused portion
            if m <= M_fused:
                theta_L = theta_L_base
                theta_R = theta_R_base
            else:
                v = (m - M_fused) / (M_rings - M_fused)
                # Taper edges toward segment centerline to open slits between segments
                taper = v * 0.22
                theta_L = theta_L_base + taper * (theta_center - theta_L_base)
                theta_R = theta_R_base + taper * (theta_center - theta_R_base)

            # Organic Z-offsets: pleating, arching droop, and bowl-cupping
            pleat_amp = 0.048 * u * (0.8 + 0.4 * math.cos(theta_center))
            z_arch = -0.22 * (u ** 1.75) * (0.75 + 0.25 * math.cos(theta_center))
            z_cup = 0.035 * (math.sin(theta_center) ** 2) * u
            z_base = z_arch + z_cup

            # Left Vertex (Valley Trough)
            if (i, m, 0) not in vert_map:
                if i > 0 and m <= M_fused:
                    vert_map[(i, m, 0)] = vert_map[(i - 1, m, 2)]
                else:
                    x_L = r * math.sin(theta_L)
                    y_L = r * math.cos(theta_L)
                    z_L = z_base - pleat_amp
                    vert_map[(i, m, 0)] = bm.verts.new((x_L, y_L, z_L))

            # Center Vertex (Ridge Peak)
            if (i, m, 1) not in vert_map:
                x_C = r * math.sin(theta_center)
                y_C = r * math.cos(theta_center)
                z_C = z_base + pleat_amp
                vert_map[(i, m, 1)] = bm.verts.new((x_C, y_C, z_C))

            # Right Vertex (Valley Trough)
            if (i, m, 2) not in vert_map:
                x_R = r * math.sin(theta_R)
                y_R = r * math.cos(theta_R)
                z_R = z_base - pleat_amp
                vert_map[(i, m, 2)] = bm.verts.new((x_R, y_R, z_R))

        # Tip Vertex for segment i (converges each segment into a sharp point)
        u_tip = 1.0
        r_tip = R_i
        x_tip = r_tip * math.sin(theta_center)
        y_tip = r_tip * math.cos(theta_center)
        z_tip = -0.22 * (u_tip ** 1.75) * (0.75 + 0.25 * math.cos(theta_center)) + 0.035 * (math.sin(theta_center) ** 2) + 0.006
        vert_map[(i, M_rings, "tip")] = bm.verts.new((x_tip, y_tip, z_tip))

    # Construct blade faces
    for i in range(num_segments):
        for m in range(M_rings - 1):
            v_L0, v_C0, v_R0 = vert_map[(i, m, 0)], vert_map[(i, m, 1)], vert_map[(i, m, 2)]
            v_L1, v_C1, v_R1 = vert_map[(i, m + 1, 0)], vert_map[(i, m + 1, 1)], vert_map[(i, m + 1, 2)]

            try:
                bm.faces.new((v_L0, v_L1, v_C1, v_C0))
            except ValueError:
                pass

            try:
                bm.faces.new((v_C0, v_C1, v_R1, v_R0))
            except ValueError:
                pass

        # Tip triangles
        v_L_last = vert_map[(i, M_rings - 1, 0)]
        v_C_last = vert_map[(i, M_rings - 1, 1)]
        v_R_last = vert_map[(i, M_rings - 1, 2)]
        v_tip = vert_map[(i, M_rings, "tip")]

        try:
            bm.faces.new((v_L_last, v_tip, v_C_last))
        except ValueError:
            pass
        try:
            bm.faces.new((v_C_last, v_tip, v_R_last))
        except ValueError:
            pass

    # ==========================================
    # 2. PETIOLE GEOMETRY (Channeled Upright Stem)
    # ==========================================
    petiole_steps = 22
    petiole_length = 1.2
    p_rings = []

    for s in range(petiole_steps + 1):
        t = s / petiole_steps
        py = -petiole_length * (1.0 - t) - 0.015 * t
        pz = -0.38 * ((1.0 - t) ** 1.5) - 0.005 * t
        px = 0.0

        w = 0.026 * (1.0 - 0.42 * t)
        h = 0.018 * (1.0 - 0.35 * t)

        dt_y = petiole_length
        dt_z = 0.38 * 1.5 * ((1.0 - t) ** 0.5) if t < 1.0 else 0.0
        tangent = Vector((0.0, dt_y, dt_z)).normalized()
        normal = Vector((0.0, -tangent.z, tangent.y)).normalized()
        binormal = Vector((1.0, 0.0, 0.0))

        center_pos = Vector((px, py, pz))

        # Channeled cross-section profile
        profile = [
            (-w * 0.50, h * 0.35),
            (-w * 0.25, h * 0.05),
            (0.0, -h * 0.05),
            (w * 0.25, h * 0.05),
            (w * 0.50, h * 0.35),
            (w * 0.38, -h * 0.65),
            (0.0, -h * 0.85),
            (-w * 0.38, -h * 0.65),
        ]

        ring_verts = []
        for bx, bz in profile:
            pos = center_pos + binormal * bx + normal * bz
            ring_verts.append(bm.verts.new(pos))

        p_rings.append(ring_verts)

    for s in range(petiole_steps):
        r1 = p_rings[s]
        r2 = p_rings[s + 1]
        n_p = len(r1)
        for k in range(n_p):
            k_next = (k + 1) % n_p
            bm.faces.new((r1[k], r2[k], r2[k_next], r1[k_next]))

    # Bottom cap for stem base
    bm.faces.new(reversed(p_rings[0]))

    # ==========================================
    # 3. HASTULA (Raised Collar Crest at Junction)
    # ==========================================
    hastula_coords = [
        Vector((-0.032, -0.035, 0.005)),
        Vector((0.0, -0.042, 0.022)),
        Vector((0.032, -0.035, 0.005)),
        Vector((0.035, 0.025, -0.004)),
        Vector((0.0, 0.045, 0.012)),
        Vector((-0.035, 0.025, -0.004)),
    ]
    hv = [bm.verts.new(p) for p in hastula_coords]
    bm.faces.new((hv[0], hv[1], hv[4], hv[5]))
    bm.faces.new((hv[1], hv[2], hv[3], hv[4]))
    bm.faces.new((hv[0], hv[5], hv[3], hv[2]))

    # Set smooth shading on all faces
    for f in bm.faces:
        f.smooth = True

    # Finalize Mesh & Object
    mesh = bpy.data.meshes.new("FanPalmLeafMesh")
    bm.to_mesh(mesh)
    bm.free()

    leaf_obj = bpy.data.objects.new("FanPalmLeaf", mesh)
    bpy.context.collection.objects.link(leaf_obj)
    bpy.context.view_layer.objects.active = leaf_obj
    leaf_obj.select_set(True)

    # --- Add Modifiers for Smoothness and Thickness ---
    mod_solid = leaf_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.0022
    mod_solid.offset = 0.0

    mod_sub = leaf_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2

    return leaf_obj

# Execute object generation
leaf = build_fan_palm_leaf()

# Setup camera for a slightly elevated view
cam_data = bpy.data.cameras.new("ElevatedCamera")
cam_obj = bpy.data.objects.new("ElevatedCamera", cam_data)
bpy.context.collection.objects.link(cam_obj)
bpy.context.scene.camera = cam_obj

cam_obj.location = Vector((1.35, -1.75, 1.25))
target_point = Vector((0.0, 0.3, -0.1))
dir_vec = target_point - cam_obj.location
cam_obj.rotation_euler = dir_vec.to_track_quat('-Z', 'Y').to_euler()
