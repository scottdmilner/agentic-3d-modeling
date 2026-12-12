import math
import bmesh
import bpy
from mathutils import Matrix, Vector

# Clear existing scene
bpy.ops.wm.read_factory_settings(use_empty=True)


def make_rounded_rect_loop(
    bm, w, h, r, z, verts_per_corner=8, center=(0.0, 0.0)
):
    """Generates a closed, counter-clockwise loop of vertices for a rounded rectangle."""
    cx, cy = center
    dx = max(0.0001, w / 2.0 - r)
    dy = max(0.0001, h / 2.0 - r)

    corners = [
        (cx + dx, cy + dy, 0.0),
        (cx - dx, cy + dy, math.pi / 2.0),
        (cx - dx, cy - dy, math.pi),
        (cx + dx, cy - dy, 3.0 * math.pi / 2.0),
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
    """Generates a closed counter-clockwise circle loop of vertices."""
    cx, cy = center
    verts = []
    for i in range(count):
        angle = 2.0 * math.pi * i / count
        px = cx + radius * math.cos(angle)
        py = cy + radius * math.sin(angle)
        verts.append(bm.verts.new(Vector((px, py, z))))
    return verts


def bridge_loops(bm, loop1, loop2):
    """Bridges two vertex loops of equal length with quad faces."""
    n = len(loop1)
    faces = []
    for i in range(n):
        i_next = (i + 1) % n
        v1 = loop1[i]
        v2 = loop1[i_next]
        v3 = loop2[i_next]
        v4 = loop2[i]
        f = bm.faces.new([v1, v2, v3, v4])
        f.smooth = True
        faces.append(f)
    return faces


def apply_loop_crease(bm, loop_verts, crease_val):
    """Applies edge crease to the perimeter edges of a vertex loop."""
    if crease_val <= 0.0:
        return
    crease_layer = bm.edges.layers.crease.verify()
    n = len(loop_verts)
    for i in range(n):
        v1 = loop_verts[i]
        v2 = loop_verts[(i + 1) % n]
        edge = bm.edges.get((v1, v2)) or bm.edges.get((v2, v1))
        if edge:
            edge[crease_layer] = crease_val


def create_cylinder(
    bm,
    p1,
    p2,
    r1,
    r2=None,
    segments=24,
    cap_top=True,
    cap_bottom=True,
    crease=0.0,
):
    """Creates a cylinder/cone primitive in bmesh between two points."""
    if r2 is None:
        r2 = r1

    axis = p2 - p1
    length = axis.length
    if length < 1e-6:
        return []

    dir_z = axis.normalized()
    arbitrary = Vector((0, 0, 1)) if abs(dir_z.z) < 0.9 else Vector((1, 0, 0))
    dir_x = dir_z.cross(arbitrary).normalized()
    dir_y = dir_z.cross(dir_x).normalized()

    v_bottom = []
    v_top = []
    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        pos_b = p1 + (cos_a * dir_x + sin_a * dir_y) * r1
        pos_t = p2 + (cos_a * dir_x + sin_a * dir_y) * r2

        v_bottom.append(bm.verts.new(pos_b))
        v_top.append(bm.verts.new(pos_t))

    faces = []
    for i in range(segments):
        i_next = (i + 1) % segments
        f = bm.faces.new(
            [v_bottom[i], v_bottom[i_next], v_top[i_next], v_top[i]]
        )
        f.smooth = True
        faces.append(f)

    if cap_bottom:
        fb = bm.faces.new(reversed(v_bottom))
        fb.smooth = True
        faces.append(fb)
    if cap_top:
        ft = bm.faces.new(v_top)
        ft.smooth = True
        faces.append(ft)

    if crease > 0.0:
        apply_loop_crease(bm, v_bottom, crease)
        apply_loop_crease(bm, v_top, crease)

    return faces


def create_tube_from_path(bm, path_points, radius=0.011, segments=16):
    """Sweeps a circular tube along a smooth 3D path."""
    n_pts = len(path_points)
    if n_pts < 2:
        return

    tangents = []
    for i in range(n_pts):
        if i == 0:
            t = (path_points[1] - path_points[0]).normalized()
        elif i == n_pts - 1:
            t = (path_points[-1] - path_points[-2]).normalized()
        else:
            t = (path_points[i + 1] - path_points[i - 1]).normalized()
        tangents.append(t)

    t0 = tangents[0]
    arbitrary = Vector((0, 0, 1)) if abs(t0.z) < 0.9 else Vector((1, 0, 0))
    n0 = t0.cross(arbitrary).normalized()
    b0 = t0.cross(n0).normalized()

    normals = [n0]
    binormals = [b0]

    for i in range(1, n_pts):
        prev_n = normals[-1]
        t_curr = tangents[i]
        n_curr = prev_n - t_curr * (prev_n.dot(t_curr))
        if n_curr.length < 1e-5:
            n_curr = t_curr.cross(Vector((1, 0, 0))).normalized()
        else:
            n_curr = n_curr.normalized()
        b_curr = t_curr.cross(n_curr).normalized()

        normals.append(n_curr)
        binormals.append(b_curr)

    rings = []
    for i in range(n_pts):
        pt = path_points[i]
        n_vec = normals[i]
        b_vec = binormals[i]

        ring_verts = []
        for j in range(segments):
            angle = 2.0 * math.pi * j / segments
            v_pos = (
                pt
                + (math.cos(angle) * n_vec + math.sin(angle) * b_vec) * radius
            )
            bv = bm.verts.new(v_pos)
            ring_verts.append(bv)
        rings.append(ring_verts)

    for i in range(n_pts - 1):
        r1 = rings[i]
        r2 = rings[i + 1]
        for j in range(segments):
            j_next = (j + 1) % segments
            f = bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
            f.smooth = True


def sample_cubic_bezier(p0, p1, p2, p3, samples=20):
    """Evaluates points along a 3D cubic Bezier curve."""
    pts = []
    for i in range(samples + 1):
        t = i / float(samples)
        inv_t = 1.0 - t
        pt = (
            (inv_t**3) * p0
            + 3.0 * (inv_t**2) * t * p1
            + 3.0 * inv_t * (t**2) * p2
            + (t**3) * p3
        )
        pts.append(pt)
    return pts


# ==========================================
# 1. BUILD SINK BASIN BODY
# ==========================================
bm_sink = bmesh.new()

# Define profile loops for sink rim, deck, walls, bottom, and drain recess
loops_def = [
    # (type, w/radius, h, r_corner, z, center, crease)
    ('rect', 0.80, 0.52, 0.030, 0.000, (0.0, 0.00), 0.8),  # Outer lip bottom
    ('rect', 0.80, 0.52, 0.030, 0.015, (0.0, 0.00), 0.8),  # Outer lip top
    (
        'rect',
        0.78,
        0.50,
        0.025,
        0.015,
        (0.0, 0.00),
        0.5,
    ),  # Flat deck outer rim
    (
        'rect',
        0.68,
        0.34,
        0.040,
        0.015,
        (0.0, -0.05),
        0.5,
    ),  # Inner deck / basin top rim
    (
        'rect',
        0.68,
        0.34,
        0.040,
        0.000,
        (0.0, -0.05),
        0.2,
    ),  # Basin vertical entry drop
    (
        'rect',
        0.67,
        0.33,
        0.040,
        -0.100,
        (0.0, -0.05),
        0.0,
    ),  # Mid basin wall
    (
        'rect',
        0.65,
        0.31,
        0.040,
        -0.185,
        (0.0, -0.05),
        0.0,
    ),  # Lower wall corner fillet
    (
        'rect',
        0.62,
        0.28,
        0.030,
        -0.200,
        (0.0, -0.05),
        0.0,
    ),  # Basin floor outer edge
    ('circle', 0.075, 0.0, 0.0, -0.203, (0.0, -0.05), 0.1),  # Sloped floor
    ('circle', 0.054, 0.0, 0.0, -0.203, (0.0, -0.05), 0.7),  # Drain step outer
    ('circle', 0.054, 0.0, 0.0, -0.212, (0.0, -0.05), 0.7),  # Drain step drop
    ('circle', 0.045, 0.0, 0.0, -0.230, (0.0, -0.05), 0.8),  # Drain hole bottom
]

generated_loops = []
for ltype, p1, p2, p3, z, ctr, crease in loops_def:
    if ltype == 'rect':
        vloop = make_rounded_rect_loop(
            bm_sink, p1, p2, p3, z, verts_per_corner=8, center=ctr
        )
    else:
        vloop = make_circle_loop(bm_sink, p1, z, count=32, center=ctr)

    generated_loops.append((vloop, crease))
    apply_loop_crease(bm_sink, vloop, crease)

for i in range(len(generated_loops) - 1):
    bridge_loops(bm_sink, generated_loops[i][0], generated_loops[i + 1][0])

bmesh.ops.recalc_face_normals(bm_sink, faces=bm_sink.faces)

sink_mesh = bpy.data.meshes.new('Sink_Body_Mesh')
bm_sink.to_mesh(sink_mesh)
bm_sink.free()

sink_obj = bpy.data.objects.new('Sink_Body', sink_mesh)
bpy.context.collection.objects.link(sink_obj)

# Add Subdivision Surface Modifier for smooth metallic/ceramic basin curves
subd_mod = sink_obj.modifiers.new(name='Subdivision', type='SUBSURF')
subd_mod.levels = 2
subd_mod.render_levels = 2


# ==========================================
# 2. BUILD GOOSENECK FAUCET ASSEMBLY
# ==========================================
bm_faucet = bmesh.new()

faucet_center = Vector((0.0, 0.17, 0.015))

# Escutcheon / Base Flange
create_cylinder(
    bm_faucet,
    faucet_center,
    faucet_center + Vector((0, 0, 0.010)),
    0.032,
    0.027,
    segments=32,
    crease=0.6,
)
create_cylinder(
    bm_faucet,
    faucet_center + Vector((0, 0, 0.010)),
    faucet_center + Vector((0, 0, 0.014)),
    0.027,
    0.023,
    segments=32,
    crease=0.5,
)

# Main Vertical Column Body
create_cylinder(
    bm_faucet,
    faucet_center + Vector((0, 0, 0.014)),
    faucet_center + Vector((0, 0, 0.095)),
    0.022,
    0.018,
    segments=32,
    crease=0.2,
)

# Swivel Collar Joint Ring
create_cylinder(
    bm_faucet,
    faucet_center + Vector((0, 0, 0.088)),
    faucet_center + Vector((0, 0, 0.098)),
    0.0195,
    0.0195,
    segments=32,
    crease=0.7,
)

# Single Control Lever Base / Housing (Mounted on Right side)
valve_p1 = faucet_center + Vector((0.016, 0.0, 0.055))
valve_p2 = faucet_center + Vector((0.042, 0.0, 0.055))
create_cylinder(
    bm_faucet, valve_p1, valve_p2, 0.013, 0.012, segments=24, crease=0.6
)

# Hot/Cold Indicator Ring Detail on Valve Base
create_cylinder(
    bm_faucet,
    faucet_center + Vector((0.026, 0.0, 0.055)),
    faucet_center + Vector((0.028, 0.0, 0.055)),
    0.0135,
    0.0135,
    segments=24,
    crease=0.8,
)

# Handle Lever Stem & Rod
lever_start = valve_p2 + Vector((0.002, 0.0, 0.0))
lever_end = lever_start + Vector((0.022, -0.015, 0.085))
create_cylinder(
    bm_faucet,
    lever_start,
    lever_end,
    0.0055,
    0.0035,
    segments=16,
    crease=0.3,
)

# Lever Tip Cap
create_cylinder(
    bm_faucet,
    lever_end,
    lever_end + (lever_end - lever_start).normalized() * 0.006,
    0.0035,
    0.0005,
    segments=16,
    crease=0.5,
)

# Gooseneck Curve Path (Cubic Bezier segments forming the elegant spout arc)
p0 = faucet_center + Vector((0.0, 0.0, 0.095))
p1 = faucet_center + Vector((0.0, 0.0, 0.240))
p2 = faucet_center + Vector((0.0, -0.01, 0.355))
p3 = faucet_center + Vector((0.0, -0.06, 0.360))

q0 = p3
q1 = faucet_center + Vector((0.0, -0.11, 0.360))
q2 = faucet_center + Vector((0.0, -0.18, 0.290))
q3 = faucet_center + Vector((0.0, -0.19, 0.220))

path_seg1 = sample_cubic_bezier(p0, p1, p2, p3, samples=16)
path_seg2 = sample_cubic_bezier(q0, q1, q2, q3, samples=16)
full_gooseneck_path = path_seg1[:-1] + path_seg2

# Sweep Gooseneck Spout Tube
create_tube_from_path(
    bm_faucet, full_gooseneck_path, radius=0.011, segments=24
)

# Pull-Down Spray Head Nozzle at Spout Tip
spout_tip = q3
spray_head_end = spout_tip + Vector((0.0, 0.0, -0.052))

# Spray Head Collar
create_cylinder(
    bm_faucet,
    spout_tip,
    spout_tip + Vector((0, 0, -0.008)),
    0.0115,
    0.0135,
    segments=24,
    crease=0.6,
)
# Spray Head Main Body
create_cylinder(
    bm_faucet,
    spout_tip + Vector((0, 0, -0.008)),
    spray_head_end,
    0.0135,
    0.0155,
    segments=24,
    crease=0.2,
)
# Nozzle Face Inset Ring
create_cylinder(
    bm_faucet,
    spray_head_end,
    spray_head_end + Vector((0, 0, -0.003)),
    0.0155,
    0.013,
    segments=24,
    crease=0.8,
)

# Toggle Switch Button on Back of Spray Head
btn_center = spout_tip + Vector((0.0, 0.013, -0.026))
create_cylinder(
    bm_faucet,
    btn_center - Vector((0, 0.003, 0)),
    btn_center + Vector((0, 0.003, 0)),
    0.005,
    0.005,
    segments=12,
    crease=0.5,
)

bmesh.ops.recalc_face_normals(bm_faucet, faces=bm_faucet.faces)

faucet_mesh = bpy.data.meshes.new('Faucet_Mesh')
bm_faucet.to_mesh(faucet_mesh)
bm_faucet.free()

faucet_obj = bpy.data.objects.new('Faucet', faucet_mesh)
bpy.context.collection.objects.link(faucet_obj)


# ==========================================
# 3. BUILD SOAP DISPENSER (DECK ACCESSORY)
# ==========================================
bm_disp = bmesh.new()
disp_center = Vector((-0.18, 0.17, 0.015))

# Dispenser Flange
create_cylinder(
    bm_disp,
    disp_center,
    disp_center + Vector((0, 0, 0.008)),
    0.022,
    0.018,
    segments=24,
    crease=0.6,
)
# Dispenser Stem
create_cylinder(
    bm_disp,
    disp_center + Vector((0, 0, 0.008)),
    disp_center + Vector((0, 0, 0.055)),
    0.014,
    0.012,
    segments=24,
    crease=0.2,
)
# Dispenser Pump Top Button
create_cylinder(
    bm_disp,
    disp_center + Vector((0, 0, 0.055)),
    disp_center + Vector((0, 0, 0.070)),
    0.0145,
    0.0140,
    segments=24,
    crease=0.7,
)
# Dispenser Spout Nozzle
disp_spout_start = disp_center + Vector((0, 0, 0.062))
disp_spout_end = disp_spout_start + Vector((0.0, -0.065, -0.010))
create_cylinder(
    bm_disp,
    disp_spout_start,
    disp_spout_end,
    0.005,
    0.003,
    segments=16,
    crease=0.3,
)

bmesh.ops.recalc_face_normals(bm_disp, faces=bm_disp.faces)

disp_mesh = bpy.data.meshes.new('Dispenser_Mesh')
bm_disp.to_mesh(disp_mesh)
bm_disp.free()

disp_obj = bpy.data.objects.new('Soap_Dispenser', disp_mesh)
bpy.context.collection.objects.link(disp_obj)


# ==========================================
# 4. BUILD DRAIN STRAINER ASSEMBLY
# ==========================================
bm_drain = bmesh.new()
drain_center = Vector((0.0, -0.05, -0.203))

# Drain Metallic Rim Flange
create_cylinder(
    bm_drain,
    drain_center,
    drain_center + Vector((0, 0, -0.004)),
    0.054,
    0.045,
    segments=32,
    crease=0.8,
)
# Inner Basket Wall Drop
create_cylinder(
    bm_drain,
    drain_center + Vector((0, 0, -0.004)),
    drain_center + Vector((0, 0, -0.035)),
    0.042,
    0.040,
    segments=32,
    crease=0.3,
)
# Strainer Basket Bottom Plate
create_cylinder(
    bm_drain,
    drain_center + Vector((0, 0, -0.035)),
    drain_center + Vector((0, 0, -0.037)),
    0.040,
    0.001,
    segments=32,
    crease=0.5,
)

# Center Stopper Post / Pin
pin_bottom = drain_center + Vector((0, 0, -0.035))
pin_top = drain_center + Vector((0, 0, 0.025))
create_cylinder(
    bm_drain, pin_bottom, pin_top, 0.004, 0.004, segments=16, crease=0.3
)

# Pull Handle Knob Cap
create_cylinder(
    bm_drain,
    pin_top,
    pin_top + Vector((0, 0, 0.008)),
    0.012,
    0.010,
    segments=20,
    crease=0.7,
)

bmesh.ops.recalc_face_normals(bm_drain, faces=bm_drain.faces)

drain_mesh = bpy.data.meshes.new('Drain_Mesh')
bm_drain.to_mesh(drain_mesh)
bm_drain.free()

drain_obj = bpy.data.objects.new('Drain_Strainer', drain_mesh)
bpy.context.collection.objects.link(drain_obj)


# ==========================================
# 5. MERGE ALL PARTS INTO A SINGLE OBJECT
# ==========================================
all_objs = [sink_obj, faucet_obj, disp_obj, drain_obj]

for obj in all_objs:
    obj.select_set(True)

bpy.context.view_layer.objects.active = sink_obj
bpy.ops.object.join()

final_sink = bpy.context.active_object
final_sink.name = 'Kitchen_Sink_Basin'

# Apply Weighted Normal modifier for crisp metallic CAD shading
wn_mod = final_sink.modifiers.new(name='WeightedNormal', type='WEIGHTED_NORMAL')
wn_mod.keep_sharp = True


# ==========================================
# 6. CAMERA & LIGHTING SETUP
# ==========================================
# Render camera frame from a slightly elevated 3/4 perspective
cam_data = bpy.data.cameras.new('Camera')
cam_obj = bpy.data.objects.new('Camera', cam_data)
bpy.context.collection.objects.link(cam_obj)

cam_pos = Vector((0.95, -1.15, 0.85))
cam_target = Vector((0.0, -0.03, -0.05))
direction = cam_target - cam_pos
cam_obj.location = cam_pos
cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
cam_data.lens = 55

bpy.context.scene.camera = cam_obj

# Key Light
key_data = bpy.data.lights.new(name='KeyLight', type='AREA')
key_data.energy = 300
key_data.size = 1.2
key_obj = bpy.data.objects.new('KeyLight', key_data)
bpy.context.collection.objects.link(key_obj)
key_obj.location = Vector((1.2, -1.0, 1.5))
key_obj.rotation_euler = (
    Vector((0, 0, 0)) - key_obj.location
).to_track_quat('-Z', 'Y').to_euler()

# Fill Light
fill_data = bpy.data.lights.new(name='FillLight', type='AREA')
fill_data.energy = 120
fill_data.size = 1.5
fill_obj = bpy.data.objects.new('FillLight', fill_data)
bpy.context.collection.objects.link(fill_obj)
fill_obj.location = Vector((-1.2, -0.8, 1.0))
fill_obj.rotation_euler = (
    Vector((0, 0, 0)) - fill_obj.location
).to_track_quat('-Z', 'Y').to_euler()
