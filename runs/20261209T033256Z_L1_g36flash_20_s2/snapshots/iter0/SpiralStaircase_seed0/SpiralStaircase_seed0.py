import bpy
import bmesh
import math

# Clear default scene objects and leftover mesh/curve data
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for collection in (bpy.data.meshes, bpy.data.curves, bpy.data.materials):
    for item in list(collection):
        collection.remove(item)

# Parameters for the spiral staircase
num_steps = 30
step_angle_deg = 15.0
step_angle = math.radians(step_angle_deg)
step_height = 0.18
r_pole = 0.14
r_outer = 1.35
r_handrail = 1.25
tread_thick = 0.045
handrail_h = 0.95
rail_pipe_r = 0.035
total_height = num_steps * step_height

bm = bmesh.new()

def add_lathe_to_bm(bm, profile, segments=32, center=(0.0, 0.0, 0.0)):
    """Creates a revolved mesh from a 2D profile list of (r, z) points."""
    rings = []
    cx, cy, cz = center
    
    for r, z in profile:
        real_z = z + cz
        if abs(r) < 1e-6:
            v = bm.verts.new((cx, cy, real_z))
            rings.append([v])
        else:
            ring = []
            for k in range(segments):
                ang = (2.0 * math.pi * k) / segments
                x = cx + r * math.cos(ang)
                y = cy + r * math.sin(ang)
                ring.append(bm.verts.new((x, y, real_z)))
            rings.append(ring)
            
    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        
        if len(r1) == 1 and len(r2) == 1:
            continue
        elif len(r1) == 1:
            v_center = r1[0]
            for k in range(len(r2)):
                kn = (k + 1) % len(r2)
                bm.faces.new((v_center, r2[kn], r2[k]))
        elif len(r2) == 1:
            v_center = r2[0]
            for k in range(len(r1)):
                kn = (k + 1) % len(r1)
                bm.faces.new((v_center, r1[k], r1[kn]))
        else:
            for k in range(segments):
                kn = (k + 1) % segments
                bm.faces.new((r1[k], r1[kn], r2[kn], r2[k]))

def add_wedge_tread_to_bm(bm, r_in, r_out, a_start, a_end, z_top, thick, sleeve_h, r_pole):
    """Adds a single triangular wedge step with sleeve collar and support bracket."""
    r_steps = 4
    a_steps = 6
    
    top_verts = []
    bot_verts = []
    
    for i in range(r_steps + 1):
        r = r_in + (r_out - r_in) * (i / r_steps)
        t_row = []
        b_row = []
        for j in range(a_steps + 1):
            ang = a_start + (a_end - a_start) * (j / a_steps)
            x = r * math.cos(ang)
            y = r * math.sin(ang)
            t_row.append(bm.verts.new((x, y, z_top)))
            b_row.append(bm.verts.new((x, y, z_top - thick)))
        top_verts.append(t_row)
        bot_verts.append(b_row)
        
    # Top faces (upward)
    for i in range(r_steps):
        for j in range(a_steps):
            v0, v1 = top_verts[i][j], top_verts[i+1][j]
            v2, v3 = top_verts[i+1][j+1], top_verts[i][j+1]
            bm.faces.new((v0, v1, v2, v3))
            
    # Bottom faces (downward)
    for i in range(r_steps):
        for j in range(a_steps):
            v0, v1 = bot_verts[i][j], bot_verts[i+1][j]
            v2, v3 = bot_verts[i+1][j+1], bot_verts[i][j+1]
            bm.faces.new((v0, v3, v2, v1))
            
    # Side faces
    for i in range(r_steps):
        bm.faces.new((top_verts[i][0], bot_verts[i][0], bot_verts[i+1][0], top_verts[i+1][0]))
        bm.faces.new((top_verts[i][a_steps], top_verts[i+1][a_steps], bot_verts[i+1][a_steps], bot_verts[i][a_steps]))
        
    for j in range(a_steps):
        bm.faces.new((top_verts[r_steps][j], bot_verts[r_steps][j], bot_verts[r_steps][j+1], top_verts[r_steps][j+1]))

    # Sleeve around pole
    sleeve_profile = [
        (r_in, z_top - thick),
        (r_in, z_top - sleeve_h),
        (r_pole + 0.005, z_top - sleeve_h),
        (r_pole + 0.005, z_top)
    ]
    add_lathe_to_bm(bm, sleeve_profile, segments=16, center=(0, 0, 0))

    # Under-tread gusset bracket
    mid_ang = (a_start + a_end) * 0.5
    cos_m, sin_m = math.cos(mid_ang), math.sin(mid_ang)
    perp_x, perp_y = -sin_m * 0.012, cos_m * 0.012
    
    r_brk = r_in + (r_out - r_in) * 0.6
    z_brk_bot = z_top - sleeve_h + 0.015
    
    p1 = (r_in * cos_m + perp_x, r_in * sin_m + perp_y, z_top - thick)
    p2 = (r_in * cos_m - perp_x, r_in * sin_m - perp_y, z_top - thick)
    p3 = (r_brk * cos_m + perp_x, r_brk * sin_m + perp_y, z_top - thick)
    p4 = (r_brk * cos_m - perp_x, r_brk * sin_m - perp_y, z_top - thick)
    p5 = (r_in * cos_m + perp_x, r_in * sin_m + perp_y, z_brk_bot)
    p6 = (r_in * cos_m - perp_x, r_in * sin_m - perp_y, z_brk_bot)
    
    v1, v2, v3, v4, v5, v6 = [bm.verts.new(p) for p in (p1, p2, p3, p4, p5, p6)]
    bm.faces.new((v1, v3, v4, v2))
    bm.faces.new((v1, v2, v6, v5))
    bm.faces.new((v3, v1, v5))
    bm.faces.new((v2, v4, v6))
    bm.faces.new((v5, v6, v4, v3))

def get_baluster_profile(h):
    """Returns turned spindle profile for balusters."""
    r_b = 0.020
    r_t = 0.010
    r_m = 0.024
    return [
        (0.0, 0.0),
        (r_b, 0.0),
        (r_b, 0.05),
        (r_t, 0.09),
        (r_m, 0.15),
        (r_m, 0.20),
        (r_t, 0.27),
        (r_m, 0.44),
        (r_m * 1.15, 0.50),
        (r_m, 0.56),
        (r_t, 0.67),
        (r_m, 0.74),
        (r_t, 0.80),
        (r_b, 0.85),
        (r_b, h),
        (0.0, h)
    ]

def get_post_profile(total_h):
    """Returns central column lathe profile."""
    r = r_pole
    p = [
        (0.0, -0.25),
        (0.26, -0.25),
        (0.26, -0.20),
        (0.20, -0.15),
        (0.22, -0.10),
        (0.17, -0.04),
        (r, 0.0),
        (r, total_h)
    ]
    z = total_h
    p.extend([
        (r + 0.03, z + 0.04),
        (r + 0.01, z + 0.08),
        (r + 0.05, z + 0.15),
        (r + 0.06, z + 0.23),
        (r + 0.03, z + 0.33),
        (0.09, z + 0.43),
        (0.0, z + 0.49)
    ])
    return p

def add_helical_handrail_to_bm(bm, r_helix, z_start, step_h, step_a, num_steps, r_rail=0.035, pipe_segs=12, helix_subdivs=4):
    """Sweeps a smooth circular pipe along a mathematical 3D helix."""
    total_subdivs = num_steps * helix_subdivs
    t_min = -0.5 * step_a
    t_max = (num_steps + 0.5) * step_a
    n_points = total_subdivs + 5
    
    p = step_h / step_a
    denom = math.sqrt(r_helix * r_helix + p * p)
    
    rings = []
    
    for i in range(n_points):
        t = t_min + (t_max - t_min) * (i / (n_points - 1))
        x_c = r_helix * math.cos(t)
        y_c = r_helix * math.sin(t)
        z_c = (t / step_a) * step_h + z_start
        
        # Local Frenet/Parallel frame
        nx, ny, nz = -math.cos(t), -math.sin(t), 0.0
        bx = (p * math.sin(t)) / denom
        by = (-p * math.cos(t)) / denom
        bz = r_helix / denom
        
        ring = []
        for j in range(pipe_segs):
            phi = (2.0 * math.pi * j) / pipe_segs
            cos_p, sin_p = math.cos(phi), math.sin(phi)
            
            vx = x_c + r_rail * (cos_p * nx + sin_p * bx)
            vy = y_c + r_rail * (cos_p * ny + sin_p * by)
            vz = z_c + r_rail * (cos_p * nz + sin_p * bz)
            
            ring.append(bm.verts.new((vx, vy, vz)))
        rings.append(ring)
        
    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for j in range(pipe_segs):
            jn = (j + 1) % pipe_segs
            bm.faces.new((r1[j], r1[jn], r2[jn], r2[j]))
            
    # Caps
    v_bot_center = bm.verts.new((
        r_helix * math.cos(t_min),
        r_helix * math.sin(t_min),
        (t_min / step_a) * step_h + z_start
    ))
    for j in range(pipe_segs):
        jn = (j + 1) % pipe_segs
        bm.faces.new((v_bot_center, rings[0][jn], rings[0][j]))
        
    t_last = t_max
    v_top_center = bm.verts.new((
        r_helix * math.cos(t_last),
        r_helix * math.sin(t_last),
        (t_last / step_a) * step_h + z_start
    ))
    for j in range(pipe_segs):
        jn = (j + 1) % pipe_segs
        bm.faces.new((v_top_center, rings[-1][j], rings[-1][jn]))

def add_helical_stringer_to_bm(bm, r_out, step_h, step_a, num_steps, width=0.03, height=0.14):
    """Creates a continuous outer helical rim/stringer ribbon."""
    helix_subdivs = 4
    n_points = num_steps * helix_subdivs + 1
    r_in = r_out - width
    
    rings = []
    
    for i in range(n_points):
        t = (i / helix_subdivs) * step_a
        z_base = (i / helix_subdivs) * step_h
        cos_t, sin_t = math.cos(t), math.sin(t)
        
        z_top = z_base + 0.02
        z_bot = z_base - height + 0.02
        
        v_ti = bm.verts.new((r_in * cos_t, r_in * sin_t, z_top))
        v_to = bm.verts.new((r_out * cos_t, r_out * sin_t, z_top))
        v_bo = bm.verts.new((r_out * cos_t, r_out * sin_t, z_bot))
        v_bi = bm.verts.new((r_in * cos_t, r_in * sin_t, z_bot))
        
        rings.append((v_ti, v_to, v_bo, v_bi))
        
    for i in range(len(rings) - 1):
        ti1, to1, bo1, bi1 = rings[i]
        ti2, to2, bo2, bi2 = rings[i+1]
        
        bm.faces.new((ti1, ti2, to2, to1))
        bm.faces.new((to1, to2, bo2, bo1))
        bm.faces.new((bo1, bo2, bi2, bi1))
        bm.faces.new((bi1, bi2, ti2, ti1))
        
    ti0, to0, bo0, bi0 = rings[0]
    bm.faces.new((ti0, to0, bo0, bi0))
    tiN, toN, boN, biN = rings[-1]
    bm.faces.new((tiN, biN, boN, toN))

# 1. Central Post
post_prof = get_post_profile(total_height)
add_lathe_to_bm(bm, post_prof, segments=32)

# 2. Treads and Balusters
bal_prof = get_baluster_profile(handrail_h - 0.04)
overlap = 0.04

for i in range(num_steps):
    z_pos = i * step_height
    ang_start = i * step_angle - overlap * 0.5
    ang_end = (i + 1) * step_angle + overlap * 0.5
    
    # Wedge Step
    add_wedge_tread_to_bm(
        bm,
        r_in=r_pole + 0.008,
        r_out=r_outer,
        a_start=ang_start,
        a_end=ang_end,
        z_top=z_pos,
        thick=tread_thick,
        sleeve_h=step_height,
        r_pole=r_pole
    )
    
    # Two turned balusters per step
    for b_frac in (0.30, 0.72):
        b_ang = i * step_angle + step_angle * b_frac
        bx = r_handrail * math.cos(b_ang)
        by = r_handrail * math.sin(b_ang)
        add_lathe_to_bm(bm, bal_prof, segments=12, center=(bx, by, z_pos))

# 3. Outer Helical Stringer
add_helical_stringer_to_bm(bm, r_outer + 0.01, step_height, step_angle, num_steps)

# 4. Continuous Helical Handrail
add_helical_handrail_to_bm(
    bm,
    r_helix=r_handrail,
    z_start=handrail_h,
    step_h=step_height,
    step_a=step_angle,
    num_steps=num_steps,
    r_rail=rail_pipe_r,
    pipe_segs=14
)

# Clean up duplicate vertices & enable smooth shading across all faces
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
for f in bm.faces:
    f.smooth = True

# Convert bmesh to final Blender object
mesh = bpy.data.meshes.new("SpiralStaircaseMesh")
bm.to_mesh(mesh)
bm.free()

staircase_obj = bpy.data.objects.new("Spiral_Staircase", mesh)
bpy.context.collection.objects.link(staircase_obj)
bpy.context.view_layer.objects.active = staircase_obj
staircase_obj.select_set(True)