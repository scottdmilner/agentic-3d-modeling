import math
import random
import bmesh
import bpy
from mathutils import Quaternion, Vector

# Set random seed for reproducible procedural generation
random.seed(42)


def clear_scene():
    """Clear default scene objects and reset 3D cursor."""
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    bpy.context.scene.cursor.location = (0, 0, 0)


def generate_tentacle_path(start_pos, length=3.6, steps=65, seed=0):
    """Generate a flowing, tangled 3D curve path for a wispy tentacle."""
    rng = random.Random(seed)

    freq1 = rng.uniform(2.0, 4.0)
    freq2 = rng.uniform(5.0, 8.5)
    phase1 = rng.uniform(0, math.tau)
    phase2 = rng.uniform(0, math.tau)

    amp1 = rng.uniform(0.06, 0.14)
    amp2 = rng.uniform(0.02, 0.06)

    spiral_speed = rng.uniform(1.2, 2.6) * rng.choice([-1, 1])
    drift_x = rng.uniform(-0.12, 0.12)
    drift_y = rng.uniform(-0.12, 0.12)

    points = []
    x0, y0, z0 = start_pos

    for i in range(steps):
        t = i / (steps - 1)
        z = z0 - t * length

        sway_scale = math.pow(t, 1.25)
        ang = spiral_speed * t * math.pi + phase1

        dx = (
            amp1 * math.sin(freq1 * t * math.pi + phase1)
            + amp2 * math.cos(freq2 * t * math.pi + phase2)
            + sway_scale * 0.14 * math.cos(ang)
        )
        dy = (
            amp1 * math.cos(freq1 * t * math.pi + phase1)
            + amp2 * math.sin(freq2 * t * math.pi + phase2)
            + sway_scale * 0.14 * math.sin(ang)
        )

        p = Vector((x0 + dx + drift_x * t, y0 + dy + drift_y * t, z))
        points.append(p)

    return points


def build_tube_bmesh(bm, points, radius_start=0.007, radius_end=0.001, sides=6):
    """Construct a smooth tapering 3D tube along path points using Parallel Transport Frames."""
    n_pts = len(points)
    if n_pts < 2:
        return

    # Compute tangents along path
    tangents = []
    for i in range(n_pts):
        if i == 0:
            t = (points[1] - points[0]).normalized()
        elif i == n_pts - 1:
            t = (points[-1] - points[-2]).normalized()
        else:
            t = (points[i + 1] - points[i - 1]).normalized()
        tangents.append(t)

    # Parallel Transport Frames (Normal & Binormal)
    normals = []
    binormals = []

    t0 = tangents[0]
    v_ref = Vector((1, 0, 0)) if abs(t0.x) < 0.8 else Vector((0, 1, 0))
    n0 = (t0.cross(v_ref)).normalized()
    b0 = t0.cross(n0)

    normals.append(n0)
    binormals.append(b0)

    for i in range(n_pts - 1):
        t_curr = tangents[i]
        t_next = tangents[i + 1]

        v_rot = t_curr.cross(t_next)
        sin_a = v_rot.length
        cos_a = t_curr.dot(t_next)

        if sin_a > 1e-6:
            axis = v_rot.normalized()
            angle = math.atan2(sin_a, cos_a)
            q = Quaternion(axis, angle)
            n_next = q @ normals[-1]
        else:
            n_next = normals[-1]

        n_next = (n_next - t_next * t_next.dot(n_next)).normalized()
        b_next = t_next.cross(n_next)

        normals.append(n_next)
        binormals.append(b_next)

    # Create vertex rings
    rings = []
    for i in range(n_pts):
        t_factor = i / (n_pts - 1)
        r = radius_start * (1.0 - t_factor) + radius_end * t_factor

        center = points[i]
        N = normals[i]
        B = binormals[i]

        ring_verts = []
        for s in range(sides):
            angle = (s / sides) * math.tau
            offset = r * (math.cos(angle) * N + math.sin(angle) * B)
            v = bm.verts.new(center + offset)
            ring_verts.append(v)
        rings.append(ring_verts)

    # Connect rings into quad tube mesh
    for i in range(n_pts - 1):
        r1 = rings[i]
        r2 = rings[i + 1]
        for s in range(sides):
            s_next = (s + 1) % sides
            bm.faces.new((r1[s], r1[s_next], r2[s_next], r2[s]))

    # Cap bottom tip
    tip_vert = bm.verts.new(points[-1] + tangents[-1] * (radius_end * 0.5))
    last_ring = rings[-1]
    for s in range(sides):
        s_next = (s + 1) % sides
        bm.faces.new((last_ring[s], tip_vert, last_ring[s_next]))


def build_oral_arms_bmesh(
    bm, num_arms=4, arm_length=2.6, steps=75, width_cols=9
):
    """Construct thicker ribbon-like spiraling oral arms with ruffled frills."""
    for k in range(num_arms):
        base_angle = (k / num_arms) * math.tau

        arm_verts = []
        for i in range(steps):
            t = i / (steps - 1)
            z = 0.25 - t * arm_length

            # Spiraling core path
            spiral_rad = 0.22 * math.pow(1.0 - t, 0.45) * (
                1.0 + 0.12 * math.sin(3.5 * t * math.pi)
            )
            spiral_ang = base_angle + 3.0 * t * math.pi

            cx = spiral_rad * math.cos(spiral_ang)
            cy = spiral_rad * math.sin(spiral_ang)

            # Ribbon width tapering down
            w_factor = math.sin(t * math.pi * 0.88)
            width = 0.30 * (1.0 - 0.65 * t) + 0.10 * w_factor

            # Orientation vectors
            tangent = Vector((
                -spiral_rad * math.sin(spiral_ang) * 3.0,
                spiral_rad * math.cos(spiral_ang) * 3.0,
                -arm_length,
            )).normalized()

            normal = Vector(
                (math.cos(spiral_ang), math.sin(spiral_ang), 0)
            ).normalized()
            binormal = tangent.cross(normal).normalized()

            row = []
            for j in range(width_cols):
                u = (j / (width_cols - 1)) * 2.0 - 1.0  # -1 to 1 across width

                # Ruffled frill displacement
                frill_freq1 = 15.0
                frill_freq2 = 30.0
                ruffle = (
                    0.065 * math.sin(frill_freq1 * t * math.pi + 4.5 * u + k)
                    + 0.028 * math.sin(frill_freq2 * t * math.pi + 9.0 * u)
                ) * (1.0 - 0.15 * u * u)

                pos = (
                    Vector((cx, cy, z))
                    + (u * width * 0.5) * normal
                    + ruffle * binormal
                )

                if abs(u) > 0.65:
                    pos += binormal * (0.025 * math.sin(32.0 * t + 8.0 * u))

                v = bm.verts.new(pos)
                row.append(v)
            arm_verts.append(row)

        # Connect grid into ribbon surface
        for i in range(steps - 1):
            for j in range(width_cols - 1):
                v1 = arm_verts[i][j]
                v2 = arm_verts[i][j + 1]
                v3 = arm_verts[i + 1][j + 1]
                v4 = arm_verts[i + 1][j]
                bm.faces.new((v1, v2, v3, v4))


def build_bell_bmesh(bm, R=1.15, H=0.92, n_rings=22, n_sectors=64, num_lobes=8):
    """Construct translucent, softly lobed medusa bell dome with subtle faceted accents."""
    # Outer dome shell
    grid_out = []
    for i in range(n_rings + 1):
        v_fac = i / n_rings  # 0 at top apex, 1 at lower rim
        phi = math.pow(v_fac, 0.85) * (math.pi * 0.52)

        r_base = R * math.sin(phi)
        z_base = H * math.cos(phi)

        row = []
        for j in range(n_sectors):
            theta = (j / n_sectors) * math.tau

            # Soft scalloped lobes around the rim margin
            lobe = math.cos(num_lobes * theta) * 0.07 * math.pow(v_fac, 1.8)
            sub_lobe = (
                math.cos(num_lobes * 2 * theta) * 0.02 * math.pow(v_fac, 2.4)
            )

            # Subtle faceted geometry on the surface
            facet_angle = math.floor(theta * 16 / math.tau) * (math.tau / 16)
            facet_offset = 0.013 * math.cos(facet_angle * 4 + phi * 3) * v_fac

            r = r_base * (1.0 + lobe + sub_lobe) + facet_offset
            z = z_base + facet_offset * 0.4

            x = r * math.cos(theta)
            y = r * math.sin(theta)

            v = bm.verts.new((x, y, z))
            row.append(v)
        grid_out.append(row)

    # Outer shell quads
    for i in range(n_rings):
        for j in range(n_sectors):
            j_next = (j + 1) % n_sectors
            v1 = grid_out[i][j]
            v2 = grid_out[i][j_next]
            v3 = grid_out[i + 1][j_next]
            v4 = grid_out[i + 1][j]
            bm.faces.new((v1, v2, v3, v4))

    # Inner mantle cavity (thick bell mantle)
    grid_in = []
    for i in range(1, n_rings + 1):
        v_fac = i / n_rings
        phi = math.pow(v_fac, 0.85) * (math.pi * 0.52)

        thickness = 0.075 * (1.0 - 0.45 * v_fac)
        r_base = max(0.01, (R - thickness) * math.sin(phi))
        z_base = H * math.cos(phi) - thickness

        row = []
        for j in range(n_sectors):
            theta = (j / n_sectors) * math.tau
            lobe = math.cos(num_lobes * theta) * 0.06 * math.pow(v_fac, 1.8)

            r = r_base * (1.0 + lobe)
            z = z_base

            x = r * math.cos(theta)
            y = r * math.sin(theta)

            v = bm.verts.new((x, y, z))
            row.append(v)
        grid_in.append(row)

    # Inner shell quads (reversed winding for interior facing normals)
    for i in range(len(grid_in) - 1):
        for j in range(n_sectors):
            j_next = (j + 1) % n_sectors
            v1 = grid_in[i][j]
            v2 = grid_in[i][j_next]
            v3 = grid_in[i + 1][j_next]
            v4 = grid_in[i + 1][j]
            bm.faces.new((v4, v3, v2, v1))

    # Connect outer and inner rim edges
    for j in range(n_sectors):
        j_next = (j + 1) % n_sectors
        vo1 = grid_out[-1][j]
        vo2 = grid_out[-1][j_next]
        vi1 = grid_in[-1][j]
        vi2 = grid_in[-1][j_next]
        bm.faces.new((vo1, vo2, vi2, vi1))

    # Inner apex cap
    v_top_inner = bm.verts.new((0, 0, H - 0.08))
    for j in range(n_sectors):
        j_next = (j + 1) % n_sectors
        vi1 = grid_in[0][j]
        vi2 = grid_in[0][j_next]
        bm.faces.new((v_top_inner, vi2, vi1))

    # Sensory notches / Rhopalia details on rim
    for k in range(num_lobes):
        theta_notch = ((k + 0.5) / num_lobes) * math.tau
        r_notch = R * 0.94
        z_notch = 0.02
        notch_pos = Vector((
            r_notch * math.cos(theta_notch),
            r_notch * math.sin(theta_notch),
            z_notch,
        ))
        b_vert = bm.verts.new(notch_pos + Vector((0, 0, -0.04)))


def create_jellyfish_material():
    """Create a semi-transparent pale pink-lavender ethereal material."""
    mat = bpy.data.materials.new(name="Jellyfish_Translucent_Pink")
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")

    if bsdf:
        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = (0.92, 0.74, 0.88, 1.0)
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = 0.16
        if "IOR" in bsdf.inputs:
            bsdf.inputs["IOR"].default_value = 1.333
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = 0.75
        elif "Transmission" in bsdf.inputs:
            bsdf.inputs["Transmission"].default_value = 0.75
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.42
        if "Subsurface Color" in bsdf.inputs:
            bsdf.inputs["Subsurface Color"].default_value = (0.98, 0.58, 0.80, 1.0)

    return mat


def build_jellyfish():
    """Build the complete 3D jellyfish assembly."""
    clear_scene()

    bm = bmesh.new()

    # 1. Build medusa dome bell
    build_bell_bmesh(bm, R=1.15, H=0.92, n_rings=22, n_sectors=64, num_lobes=8)

    # 2. Build spiraling ribbon oral arms
    build_oral_arms_bmesh(
        bm, num_arms=4, arm_length=2.6, steps=75, width_cols=9
    )

    # 3. Generate wispy tentacles in inner & outer ring cascades
    num_outer_tentacles = 38
    num_inner_tentacles = 22

    # Outer ring tentacles
    for t_idx in range(num_outer_tentacles):
        angle = (t_idx / num_outer_tentacles) * math.tau + random.uniform(
            -0.03, 0.03
        )
        r = 1.05 + random.uniform(-0.03, 0.03)
        z_start = 0.06 + random.uniform(-0.02, 0.02)
        start_pos = (r * math.cos(angle), r * math.sin(angle), z_start)

        t_len = random.uniform(3.2, 4.2)
        path = generate_tentacle_path(
            start_pos, length=t_len, steps=65, seed=t_idx * 7 + 1
        )
        build_tube_bmesh(
            bm,
            path,
            radius_start=0.007,
            radius_end=0.001,
            sides=6,
        )

    # Inner ring tentacles
    for t_idx in range(num_inner_tentacles):
        angle = (t_idx / num_inner_tentacles) * math.tau + random.uniform(
            -0.05, 0.05
        )
        r = 0.76 + random.uniform(-0.04, 0.04)
        z_start = 0.16 + random.uniform(-0.02, 0.02)
        start_pos = (r * math.cos(angle), r * math.sin(angle), z_start)

        t_len = random.uniform(2.8, 3.7)
        path = generate_tentacle_path(
            start_pos, length=t_len, steps=60, seed=t_idx * 13 + 500
        )
        build_tube_bmesh(
            bm,
            path,
            radius_start=0.006,
            radius_end=0.001,
            sides=6,
        )

    # Recalculate face normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    # Convert BMesh to Mesh Object
    mesh_data = bpy.data.meshes.new("Jellyfish_Mesh")
    bm.to_mesh(mesh_data)
    bm.free()

    jellyfish_obj = bpy.data.objects.new("Jellyfish", mesh_data)
    bpy.context.collection.objects.link(jellyfish_obj)

    # Set active object
    bpy.context.view_layer.objects.active = jellyfish_obj
    jellyfish_obj.select_set(True)

    # Assign translucent pink material
    mat = create_jellyfish_material()
    jellyfish_obj.data.materials.append(mat)

    # Apply smooth shading across faces
    bpy.ops.object.shade_smooth()


# Run the procedural jellyfish generator
build_jellyfish()
