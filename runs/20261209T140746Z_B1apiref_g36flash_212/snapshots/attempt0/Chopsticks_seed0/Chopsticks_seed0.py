import math
import bmesh
import bpy
import mathutils


def superellipse_coords(theta, p):
    """Calculates (x, y) coordinates for a superellipse at angle theta with power p."""
    c = math.cos(theta)
    s = math.sin(theta)

    abs_c = abs(c)
    abs_s = abs(s)

    exp = 2.0 / p

    rc = (abs_c**exp) if abs_c > 1e-7 else 0.0
    rs = (abs_s**exp) if abs_s > 1e-7 else 0.0

    if c < 0:
        rc = -rc
    if s < 0:
        rs = -rs

    return rc, rs


def get_chopstick_profile(x_local, L=0.24, R_tip=0.00125, R_top=0.0036):
    """Returns (radius, squareness_p, indent) at a given local X position along chopstick."""
    # Normalize X to [0, 1] along main body
    t = (x_local + L / 2.0) / L

    if t < 0.0:
        # Tip hemispherical cap region
        t_cap = max(0.0, 1.0 + (x_local + L / 2.0) / 0.0015)
        R = R_tip * math.sqrt(t_cap)
        return R, 2.0, 0.0

    t = min(1.0, max(0.0, t))

    # Nonlinear radius taper for elegant proportion
    R = R_tip + (R_top - R_tip) * (t**0.88)

    # Squareness factor p: 2.0 (round tip) -> 7.0 (squared-off top)
    if t < 0.35:
        p = 2.0
    elif t < 0.85:
        factor = (t - 0.35) / 0.50
        factor = factor * factor * (3.0 - 2.0 * factor)  # smoothstep
        p = 2.0 + 5.0 * factor
    else:
        p = 7.0

    # Fine grip grooves near the tip end
    groove_indent = 0.0
    tip_grooves = [-0.098, -0.090, -0.082, -0.074]
    for g_pos in tip_grooves:
        dist = abs(x_local - g_pos)
        if dist < 0.0006:
            groove_indent = 0.00012 * (1.0 - (dist / 0.0006) ** 2)

    # Decorative accent band near handle top
    dist_band = abs(x_local - 0.075)
    if dist_band < 0.0012:
        groove_indent = max(
            groove_indent, 0.00018 * (1.0 - (dist_band / 0.0012) ** 2)
        )

    R = max(0.0002, R - groove_indent)
    return R, p, groove_indent


def generate_single_chopstick_bmesh(L=0.24, N=32):
    """Generates a detailed bmesh of one chopstick centered along X axis."""
    bm = bmesh.new()

    half_L = L / 2.0

    # X sampling stations
    x_coords = []

    # Tip cap
    for i in range(5):
        x_coords.append(-half_L - 0.0015 + i * (0.0015 / 4.0))

    # Main body
    num_main = 120
    for i in range(num_main + 1):
        x = -half_L + (i / num_main) * L
        x_coords.append(x)

    # Dense sampling around grooves for crisp detail
    grooves = [-0.098, -0.090, -0.082, -0.074, 0.075]
    for g in grooves:
        for k in range(-4, 5):
            x_coords.append(g + k * 0.00025)

    # Sort & remove near-duplicates
    x_coords = sorted(list(set([round(x, 6) for x in x_coords])))

    # Construct vertex rings along length
    rings = []
    for x in x_coords:
        R, p, _ = get_chopstick_profile(x, L=L)
        ring_verts = []

        for i in range(N):
            theta = 2.0 * math.pi * i / N
            rc, rs = superellipse_coords(theta, p)

            y = R * rc
            z = R * rs

            v = bm.verts.new((x, y, z))
            ring_verts.append(v)

        rings.append(ring_verts)

    # Connect adjacent rings with quad faces
    for r in range(len(rings) - 1):
        r1 = rings[r]
        r2 = rings[r + 1]
        for i in range(N):
            i_next = (i + 1) % N
            bm.faces.new((r1[i], r1[i_next], r2[i_next], r2[i]))

    # Close tip end face
    bm.faces.new(reversed(rings[0]))

    # Construct squared-off top cap with a soft chamfer finish
    top_ring = rings[-1]
    R_top, p_top, _ = get_chopstick_profile(half_L, L=L)

    # Chamfer step 1
    top_x1 = half_L + 0.0010
    ring_top1 = []
    for i in range(N):
        theta = 2.0 * math.pi * i / N
        rc, rs = superellipse_coords(theta, p_top)
        v = bm.verts.new((top_x1, R_top * 0.94 * rc, R_top * 0.94 * rs))
        ring_top1.append(v)

    for i in range(N):
        i_next = (i + 1) % N
        bm.faces.new((top_ring[i], top_ring[i_next], ring_top1[i_next], ring_top1[i]))

    # Chamfer step 2 (flat end inset)
    top_x2 = half_L + 0.0018
    ring_top2 = []
    for i in range(N):
        theta = 2.0 * math.pi * i / N
        rc, rs = superellipse_coords(theta, p_top)
        v = bm.verts.new((top_x2, R_top * 0.82 * rc, R_top * 0.82 * rs))
        ring_top2.append(v)

    for i in range(N):
        i_next = (i + 1) % N
        bm.faces.new((ring_top1[i], ring_top1[i_next], ring_top2[i_next], ring_top2[i]))

    # Final top face cap
    bm.faces.new(ring_top2)

    # Normals recalculation
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    return bm


def create_crossed_chopsticks():
    # 1. Clean existing scene objects and data
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

    bpy.context.scene.cursor.location = (0, 0, 0)

    # 2. Combined BMesh to hold both chopsticks
    final_bm = bmesh.new()

    # Define transforms for the pair of crossed chopsticks
    # Chopstick 1: Bottom rod
    # Chopstick 2: Top rod crossed over Chopstick 1
    transforms = [
        # Bottom chopstick
        {
            "loc": mathutils.Vector((0.0, -0.012, 0.0028)),
            "rot": mathutils.Euler(
                (math.radians(1.8), math.radians(-1.2), math.radians(-14.5)),
                "XYZ",
            ),
        },
        # Top chopstick (resting crossed over)
        {
            "loc": mathutils.Vector((0.004, 0.010, 0.0084)),
            "rot": mathutils.Euler(
                (math.radians(-3.2), math.radians(3.8), math.radians(15.5)),
                "XYZ",
            ),
        },
    ]

    for tf in transforms:
        bm_single = generate_single_chopstick_bmesh(L=0.24, N=32)

        # Apply transformation matrix
        mat_rot = tf["rot"].to_matrix().to_4x4()
        mat_trans = mathutils.Matrix.Translation(tf["loc"])
        mat_world = mat_trans @ mat_rot
        bm_single.transform(mat_world)

        # Merge into combined mesh data
        temp_mesh = bpy.data.meshes.new("temp")
        bm_single.to_mesh(temp_mesh)
        bm_single.free()

        final_bm.from_mesh(temp_mesh)
        bpy.data.meshes.remove(temp_mesh)

    # 3. Create final Mesh Object
    final_mesh = bpy.data.meshes.new("ChopsticksMesh")
    final_bm.to_mesh(final_mesh)
    final_bm.free()

    # Enable smooth shading on all polygons
    for poly in final_mesh.polygons:
        poly.use_smooth = True

    final_mesh.update()

    chopsticks_obj = bpy.data.objects.new("Chopsticks", final_mesh)
    bpy.context.collection.objects.link(chopsticks_obj)

    # 4. Create Uniform Dark Blue-Black Lacquer Material
    mat = bpy.data.materials.new(name="DarkBlueBlackLacquer")
    if mat.node_tree:
        principled = mat.node_tree.nodes.get("Principled BSDF")
        if principled:
            # Rich dark blue-black color
            principled.inputs["Base Color"].default_value = (
                0.010,
                0.015,
                0.032,
                1.0,
            )
            principled.inputs["Roughness"].default_value = 0.22
            principled.inputs["Metallic"].default_value = 0.0

    chopsticks_obj.data.materials.append(mat)

    # Make active object
    bpy.context.view_layer.objects.active = chopsticks_obj
    chopsticks_obj.select_set(True)


if __name__ == "__main__":
    create_crossed_chopsticks()
