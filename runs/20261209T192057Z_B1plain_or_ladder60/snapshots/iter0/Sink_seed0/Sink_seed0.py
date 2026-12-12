import math
import bmesh
import bpy
from mathutils import Vector


# Clear existing scene completely
bpy.ops.wm.read_factory_settings(use_empty=True)


def make_rounded_rect_loop(
    bm, w, h, r, z, verts_per_corner=8, center=(0.0, 0.0)
):
    """Generates a closed counter-clockwise loop of vertices for a rounded rectangle."""
    cx, cy = center
    dx = max(0.0001, w / 2.0 - r)
    dy = max(0.0001, h / 2.0 - r)

    corners = [
        (cx + dx, cy + dy, 0.0),  # Top-Right
        (cx - dx, cy + dy, math.pi / 2.0),  # Top-Left
        (cx - dx, cy - dy, math.pi),  # Bottom-Left
        (cx + dx, cy - dy, 3.0 * math.pi / 2.0),  # Bottom-Right
    ]

    verts = []
    for x0, y0, start_angle in corners:
        for i in range(verts_per_corner):
            angle = start_angle + (math.pi / 2.0) * (i / verts_per_corner)
            px = x0 + r * math.cos(angle)
            py = y0 + r * math.sin(angle)
            verts.append(bm.verts.new(Vector((px, py, z))))

    return verts


def make_circle_loop(bm, radius, z, count=32, center=(0.0, 0.0)):
    """Generates a closed counter-clockwise circular vertex loop."""
    cx, cy = center
    verts = []
    for i in range(count):
        angle = 2.0 * math.pi * i / count
        px = cx + radius * math.cos(angle)
        py = cy + radius * math.sin(angle)
        verts.append(bm.verts.new(Vector((px, py, z))))
    return verts


def bridge_loops(bm, loop1, loop2):
    """Bridges two vertex loops of equal length with smooth quad faces."""
    n = len(loop1)
    faces = []
    for i in range(n):
        i_next = (i + 1) % n
        f = bm.faces.new([loop1[i], loop1[i_next], loop2[i_next], loop2[i]])
        f.smooth = True
        faces.append(f)
    return faces


def create_cylinder(
    bm, p1, p2, r1, r2=None, segments=24, cap_bottom=True, cap_top=True
):
    """Creates a cylinder/cone primitive between two 3D points in bmesh."""
    if r2 is None:
        r2 = r1

    axis = p2 - p1
    length = axis.length
    if length < 1e-6:
        return

    z_dir = axis.normalized()
    arbitrary = Vector((0, 0, 1)) if abs(z_dir.z) < 0.9 else Vector((1, 0, 0))
    x_dir = z_dir.cross(arbitrary).normalized()
    y_dir = z_dir.cross(x_dir).normalized()

    v_bottom = []
    v_top = []
    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        pos_b = p1 + (cos_a * x_dir + sin_a * y_dir) * r1
        pos_t = p2 + (cos_a * x_dir + sin_a * y_dir) * r2

        v_bottom.append(bm.verts.new(pos_b))
        v_top.append(bm.verts.new(pos_t))

    for i in range(segments):
        i_next = (i + 1) % segments
        f = bm.faces.new(
            [v_bottom[i], v_bottom[i_next], v_top[i_next], v_top[i]]
        )
        f.smooth = True

    if cap_bottom:
        fb = bm.faces.new(reversed(v_bottom))
        fb.smooth = True
    if cap_top:
        ft = bm.faces.new(v_top)
        ft.smooth = True


def sample_bezier(p0, p1, p2, p3, steps=24):
    """Samples points along a cubic Bezier curve in 3D space."""
    pts = []
    for i in range(steps + 1):
        t = i / float(steps)
        inv = 1.0 - t
        pt = (
            (inv**3) * p0
            + 3.0 * (inv**2) * t * p1
            + 3.0 * inv * (t**2) * p2
            + (t**3) * p3
        )
        pts.append(pt)
    return pts


def create_swept_tube(
    bm, path_points, radius=0.011, segments=16, cap_ends=True
):
    """Sweeps a tube with circular cross-section along a path of 3D points."""
    n = len(path_points)
    if n < 2:
        return

    tangents = []
    for i in range(n):
        if i == 0:
            t = (path_points[1] - path_points[0]).normalized()
        elif i == n - 1:
            t = (path_points[-1] - path_points[-2]).normalized()
        else:
            t = (path_points[i + 1] - path_points[i - 1]).normalized()
        tangents.append(t)

    t0 = tangents[0]
    arb = Vector((0, 0, 1)) if abs(t0.z) < 0.9 else Vector((1, 0, 0))
    n0 = t0.cross(arb).normalized()
    b0 = t0.cross(n0).normalized()

    normals = [n0]
    binormals = [b0]

    for i in range(1, n):
        prev_n = normals[-1]
        t_curr = tangents[i]
        n_curr = prev_n - t_curr * prev_n.dot(t_curr)
        if n_curr.length < 1e-5:
            n_curr = t_curr.cross(Vector((1, 0, 0))).normalized()
        else:
            n_curr = n_curr.normalized()
        b_curr = t_curr.cross(n_curr).normalized()

        normals.append(n_curr)
        binormals.append(b_curr)

    rings = []
    for i in range(n):
        pt = path_points[i]
        n_vec = normals[i]
        b_vec = binormals[i]
        ring = []
        for j in range(segments):
            angle = 2.0 * math.pi * j / segments
            v_pos = (
                pt
                + (math.cos(angle) * n_vec + math.sin(angle) * b_vec) * radius
            )
            ring.append(bm.verts.new(v_pos))
        rings.append(ring)

    for i in range(n - 1):
        r1 = rings[i]
        r2 = rings[i + 1]
        for j in range(segments):
            j_next = (j + 1) % segments
            f = bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
            f.smooth = True

    if cap_ends:
        fb = bm.faces.new(reversed(rings[0]))
        fb.smooth = True
        ft = bm.faces.new(rings[-1])
        ft.smooth = True


# ==========================================
# 1. SINK BASIN GEOMETRY
# ==========================================
bm_sink = bmesh.new()

# Define multi-profile loops to form rim, deck, walls, floor, and drain basin
loops_def = [
    # type, width/radius, height, corner_radius, z, center
    ('rect', 0.800, 0.520, 0.030, -0.020, (0.0, 0.00)),  # Rim bottom edge
    ('rect', 0.800, 0.520, 0.030, -0.018, (0.0, 0.00)),  # Rim bottom bevel
    ('rect', 0.800, 0.520, 0.030, 0.012, (0.0, 0.00)),  # Outer rim upper side
    ('rect', 0.796, 0.516, 0.028, 0.015, (0.0, 0.00)),  # Top rim outer corner
    ('rect', 0.780, 0.496, 0.025, 0.015, (0.0, 0.00)),  # Flat deck top
    (
        'rect',
        0.684,
        0.384,
        0.038,
        0.015,
        (0.0, -0.04),
    ),  # Flat deck inner corner
    ('rect', 0.680, 0.380, 0.036, 0.012, (0.0, -0.04)),  # Basin entry upper lip
    ('rect', 0.660, 0.360, 0.035, -0.010, (0.0, -0.04)),  # Basin upper wall
    ('rect', 0.650, 0.350, 0.035, -0.100, (0.0, -0.04)),  # Basin mid wall
    ('rect', 0.630, 0.330, 0.035, -0.170, (0.0, -0.04)),  # Basin lower wall
    (
        'rect',
        0.590,
        0.290,
        0.025,
        -0.190,
        (0.0, -0.04),
    ),  # Lower fillet transition
    ('rect', 0.540, 0.240, 0.018, -0.200, (0.0, -0.04)),  # Basin floor outer rim
    ('circle', 0.065, 0.000, 0.000, -0.203, (0.0, -0.04)),  # Sloped drain recess
    ('circle', 0.055, 0.000, 0.000, -0.204, (0.0, -0.04)),  # Drain step outer
    ('circle', 0.055, 0.000, 0.000, -0.208, (0.0, -0.04)),  # Drain step wall
    ('circle', 0.045, 0.000, 0.000, -0.220, (0.0, -0.04)),  # Drain hole wall
    ('circle', 0.045, 0.000, 0.000, -0.225, (0.0, -0.04)),  # Drain bottom edge
]

generated_loops = []
for ltype, p1, p2, p3, z, ctr in loops_def:
    if ltype == 'rect':
        vloop = make_rounded_rect_loop(
            bm_sink, p1, p2, p3, z, verts_per_corner=8, center=ctr
        )
    else:
        vloop = make_circle_loop(bm_sink, p1, z, count=32, center=ctr)
    generated_loops.append(vloop)

for i in range(len(generated_loops) - 1):
    bridge_loops(bm_sink, generated_loops[i], generated_loops[i + 1])

# Cap bottom drain opening with a center fan vertex
drain_center_v = bm_sink.verts.new(Vector((0.0, -0.04, -0.225)))
last_loop = generated_loops[-1]
for i in range(len(last_loop)):
    i_next = (i + 1) % len(last_loop)
    f = bm_sink.faces.new([drain_center_v, last_loop[i_next], last_loop[i]])
    f.smooth = True


# ==========================================
# 2. GOOSENECK FAUCET & HANDLE
# ==========================================
bm_faucet = bmesh.new()
faucet_base = Vector((0.0, 0.16, 0.015))

# Escutcheon Base Flange
create_cylinder(
    bm_faucet,
    faucet_base,
    faucet_base + Vector((0, 0, 0.010)),
    0.032,
    0.028,
    segments=24,
)
create_cylinder(
    bm_faucet,
    faucet_base + Vector((0, 0, 0.010)),
    faucet_base + Vector((0, 0, 0.015)),
    0.028,
    0.022,
    segments=24,
)

# Vertical Column Body
create_cylinder(
    bm_faucet,
    faucet_base + Vector((0, 0, 0.015)),
    faucet_base + Vector((0, 0, 0.095)),
    0.020,
    0.017,
    segments=24,
)

# Swivel Collar Accent Ring
create_cylinder(
    bm_faucet,
    faucet_base + Vector((0, 0, 0.082)),
    faucet_base + Vector((0, 0, 0.092)),
    0.0185,
    0.0185,
    segments=24,
)

# Control Handle Hub (Mounted on right side)
hub_p1 = faucet_base + Vector((0.014, 0.0, 0.055))
hub_p2 = faucet_base + Vector((0.040, 0.0, 0.055))
create_cylinder(bm_faucet, hub_p1, hub_p2, 0.012, 0.010, segments=20)

# Lever Rod attached to hub
lever_start = hub_p2
lever_end = lever_start + Vector((0.018, -0.012, 0.080))
create_cylinder(
    bm_faucet, lever_start, lever_end, 0.005, 0.003, segments=16
)

# Lever Top Accent Cap
create_cylinder(
    bm_faucet,
    lever_end,
    lever_end + Vector((0.002, -0.001, 0.008)),
    0.0035,
    0.001,
    segments=12,
)

# Curved Gooseneck Spout (Bezier Sweep)
spout_p0 = faucet_base + Vector((0.0, 0.0, 0.095))
spout_p1 = faucet_base + Vector((0.0, 0.0, 0.340))
spout_p2 = faucet_base + Vector((0.0, -0.14, 0.355))
spout_p3 = faucet_base + Vector((0.0, -0.20, 0.210))

spout_path = sample_bezier(spout_p0, spout_p1, spout_p2, spout_p3, steps=28)
create_swept_tube(
    bm_faucet, spout_path, radius=0.011, segments=20, cap_ends=False
)

# Aerator / Spray Head Tip at Spout End
aerator_start = spout_p3
aerator_end = aerator_start + Vector((0.0, 0.0, -0.032))
create_cylinder(
    bm_faucet,
    aerator_start,
    aerator_start + Vector((0.0, 0.0, -0.005)),
    0.0115,
    0.0135,
    segments=20,
)
create_cylinder(
    bm_faucet,
    aerator_start + Vector((0.0, 0.0, -0.005)),
    aerator_end,
    0.0135,
    0.015,
    segments=20,
)
create_cylinder(
    bm_faucet,
    aerator_end,
    aerator_end + Vector((0.0, 0.0, -0.003)),
    0.015,
    0.012,
    segments=20,
)


# ==========================================
# 3. SOAP DISPENSER ACCESSORY
# ==========================================
bm_disp = bmesh.new()
disp_base = Vector((-0.22, 0.16, 0.015))

# Flange & Column
create_cylinder(
    bm_disp,
    disp_base,
    disp_base + Vector((0, 0, 0.008)),
    0.020,
    0.016,
    segments=20,
)
create_cylinder(
    bm_disp,
    disp_base + Vector((0, 0, 0.008)),
    disp_base + Vector((0, 0, 0.052)),
    0.013,
    0.011,
    segments=20,
)
create_cylinder(
    bm_disp,
    disp_base + Vector((0, 0, 0.052)),
    disp_base + Vector((0, 0, 0.066)),
    0.014,
    0.013,
    segments=20,
)

# Spout Nozzle
disp_spout_p1 = disp_base + Vector((0.0, 0.0, 0.060))
disp_spout_p2 = disp_spout_p1 + Vector((0.0, -0.055, -0.008))
create_cylinder(
    bm_disp, disp_spout_p1, disp_spout_p2, 0.0045, 0.0028, segments=12
)


# ==========================================
# 4. DRAIN STRAINER ASSEMBLY
# ==========================================
bm_drain = bmesh.new()
drain_pos = Vector((0.0, -0.04, -0.204))

# Metallic Strainer Rim & Cup
create_cylinder(
    bm_drain,
    drain_pos,
    drain_pos + Vector((0, 0, -0.004)),
    0.054,
    0.045,
    segments=24,
)
create_cylinder(
    bm_drain,
    drain_pos + Vector((0, 0, -0.004)),
    drain_pos + Vector((0, 0, -0.025)),
    0.043,
    0.041,
    segments=24,
)
create_cylinder(
    bm_drain,
    drain_pos + Vector((0, 0, -0.025)),
    drain_pos + Vector((0, 0, -0.027)),
    0.041,
    0.001,
    segments=24,
)

# Stopper Pin & Knob
pin_b = drain_pos + Vector((0, 0, -0.025))
pin_t = drain_pos + Vector((0, 0, 0.020))
create_cylinder(bm_drain, pin_b, pin_t, 0.004, 0.004, segments=12)
create_cylinder(
    bm_drain,
    pin_t,
    pin_t + Vector((0, 0, 0.008)),
    0.011,
    0.009,
    segments=16,
)


# ==========================================
# 5. CONVERT BMESHES TO BLENDER OBJECTS
# ==========================================
mesh_objects = []

for bm_data, name in [
    (bm_sink, 'Sink_Body'),
    (bm_faucet, 'Faucet'),
    (bm_disp, 'Dispenser'),
    (bm_drain, 'Drain'),
]:
    bmesh.ops.recalc_face_normals(bm_data, faces=bm_data.faces)
    mesh = bpy.data.meshes.new(name + '_Mesh')
    bm_data.to_mesh(mesh)
    bm_data.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mesh_objects.append(obj)

# Join all parts into a single coherent mesh object
for obj in mesh_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = mesh_objects[0]
bpy.ops.object.join()

sink_object = bpy.context.active_object
sink_object.name = 'Kitchen_Sink_Basin'

# Add Subdivision Surface Modifier for smooth metallic curve rendering
subd_mod = sink_object.modifiers.new(name='Subdivision', type='SUBSURF')
subd_mod.levels = 2
subd_mod.render_levels = 2