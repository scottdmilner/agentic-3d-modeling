import bpy
import bmesh
import math
import numpy as np

# -----------------------------------------------------------------------------
# 1. Clear Scene and Initialization
# -----------------------------------------------------------------------------

# Clear existing objects
if bpy.context.object:
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# Reset 3D cursor
bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)


# -----------------------------------------------------------------------------
# 2. Interpolation and Math Helpers
# -----------------------------------------------------------------------------

def catmull_rom_2d(p0, p1, p2, p3, t):
    """Calculates 2D Catmull-Rom spline point."""
    p0 = np.array(p0, dtype=float)
    p1 = np.array(p1, dtype=float)
    p2 = np.array(p2, dtype=float)
    p3 = np.array(p3, dtype=float)
    pt = 0.5 * ((2.0 * p1) +
                (-p0 + p2) * t +
                (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * (t**2) +
                (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * (t**3))
    return float(pt[0]), float(pt[1])

def interpolate_profile(key_points, samples_per_segment=6):
    """Interpolates a list of (r, z) keypoints into a smooth dense profile."""
    pts = list(key_points)
    pts = [pts[0]] + pts + [pts[-1]]
    
    dense_profile = []
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i-1], pts[i], pts[i+1], pts[i+2]
        for j in range(samples_per_segment):
            t = j / float(samples_per_segment)
            r, z = catmull_rom_2d(p0, p1, p2, p3, t)
            dense_profile.append((max(0.0, r), z))
            
    r_end, z_end = pts[-2]
    dense_profile.append((max(0.0, float(r_end)), float(z_end)))
    return dense_profile

def get_bottle_radius(z, outer_keys):
    """Linearly interpolates outer bottle radius at a given height Z."""
    sorted_keys = sorted(outer_keys, key=lambda k: k[1])
    if z <= sorted_keys[0][1]:
        return sorted_keys[0][0]
    if z >= sorted_keys[-1][1]:
        return sorted_keys[-1][0]
    for i in range(len(sorted_keys) - 1):
        z0, r0 = sorted_keys[i][1], sorted_keys[i][0]
        z1, r1 = sorted_keys[i+1][1], sorted_keys[i+1][0]
        if z0 <= z <= z1:
            t = (z - z0) / (z1 - z0)
            return r0 + t * (r1 - r0)
    return sorted_keys[0][0]


# -----------------------------------------------------------------------------
# 3. Bottle Body Mesh Generator
# -----------------------------------------------------------------------------

# Define keypoints for bottle glass profile (r, z)
OUTER_KEYPOINTS = [
    (0.0000, 0.0120),   # Punt center bottom (indented inside)
    (0.0090, 0.0100),   # Punt inner dome
    (0.0220, 0.0040),   # Punt wall
    (0.0330, 0.0000),   # Bottom contact ring point
    (0.0365, 0.0025),   # Heel radius
    (0.0380, 0.0090),   # Lower wall base
    (0.0375, 0.0400),   # Lower body
    (0.0360, 0.0750),   # Mid body (label bottom)
    (0.0325, 0.1450),   # Mid body (label top)
    (0.0295, 0.1750),   # Upper tapered body
    (0.0265, 0.1920),   # Shoulder start
    (0.0195, 0.2080),   # Shoulder middle curve
    (0.0140, 0.2180),   # Neck transition fillet
    (0.0125, 0.2250),   # Neck base
    (0.0122, 0.2580),   # Neck upper shaft
    (0.0142, 0.2620),   # Collar ring bottom
    (0.0142, 0.2650),   # Collar ring top
    (0.0125, 0.2670),   # Neck finish area
    (0.0130, 0.2760),   # Top lip outer chamfer
    (0.0112, 0.2760),   # Top lip inner edge
]

INNER_KEYPOINTS = [
    (0.0108, 0.2740),   # Inner neck top
    (0.0105, 0.2250),   # Inner neck base
    (0.0170, 0.2050),   # Inner shoulder
    (0.0260, 0.1700),   # Inner upper body
    (0.0290, 0.1300),   # Inner mid body
    (0.0320, 0.0750),   # Inner lower mid
    (0.0340, 0.0400),   # Inner lower body
    (0.0330, 0.0100),   # Inner heel corner
    (0.0200, 0.0060),   # Inner punt wall
    (0.0080, 0.0120),   # Inner punt dome
    (0.0000, 0.0140),   # Inner punt center
]

def build_bottle_body():
    dense_outer = interpolate_profile(OUTER_KEYPOINTS, samples_per_segment=6)
    dense_inner = interpolate_profile(INNER_KEYPOINTS, samples_per_segment=6)
    full_profile = dense_outer + dense_inner

    bm = bmesh.new()
    N_RAD = 64
    profile_ring_data = []

    for idx, (r, z) in enumerate(full_profile):
        if r < 1e-4:
            v = bm.verts.new((0.0, 0.0, z))
            profile_ring_data.append(('center', v))
        else:
            ring = []
            for i in range(N_RAD):
                angle = 2.0 * math.pi * i / N_RAD
                x = r * math.cos(angle)
                y = r * math.sin(angle)
                ring.append(bm.verts.new((x, y, z)))
            profile_ring_data.append(('ring', ring))

    for idx in range(len(profile_ring_data) - 1):
        type1, data1 = profile_ring_data[idx]
        type2, data2 = profile_ring_data[idx + 1]

        if type1 == 'center' and type2 == 'ring':
            for i in range(N_RAD):
                ni = (i + 1) % N_RAD
                bm.faces.new((data1, data2[i], data2[ni]))
        elif type1 == 'ring' and type2 == 'center':
            for i in range(N_RAD):
                ni = (i + 1) % N_RAD
                bm.faces.new((data1[i], data1[ni], data2))
        elif type1 == 'ring' and type2 == 'ring':
            for i in range(N_RAD):
                ni = (i + 1) % N_RAD
                bm.faces.new((data1[i], data1[ni], data2[ni], data2[i]))

    for f in bm.faces:
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Bottle_Body_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Bottle_Body", mesh)
    return obj


# -----------------------------------------------------------------------------
# 4. Decorative Label Band Mesh Generator (with physical 3D embossed pattern)
# -----------------------------------------------------------------------------

def label_pattern(theta, z, z_min, z_max):
    """Calculates height displacement for 3D printed/embossed label pattern."""
    z_norm = (z - z_min) / (z_max - z_min)
    disp = 0.00075  # Base offset thickness above bottle

    # Raised border rims (top and bottom)
    if z_norm < 0.04 or z_norm > 0.96:
        disp += 0.00060
    elif (0.07 < z_norm < 0.09) or (0.91 < z_norm < 0.93):
        disp += 0.00035

    # Front Emblem / Decorative Badge (centered around theta = 0)
    th = (theta + math.pi) % (2.0 * math.pi) - math.pi
    u = th / (math.pi * 0.38)
    v = (z_norm - 0.50) / 0.32
    dist_badge = math.sqrt(u*u + v*v)

    if dist_badge < 1.15:
        # Ornate badge frame & emblem
        if 0.95 <= dist_badge <= 1.15:
            disp += 0.00085 * math.sin(math.pi * (dist_badge - 0.95) / 0.20)
        elif 0.80 <= dist_badge < 0.95:
            disp += 0.00030
        elif dist_badge < 0.80:
            disp += 0.00055
            # Center star insignia
            angle_b = math.atan2(v, u)
            star_r = 0.38 + 0.12 * math.cos(5.0 * angle_b)
            if dist_badge < star_r:
                disp += 0.00075 * (1.0 - dist_badge / star_r)
    else:
        # Side and Back Diamond Lattice Pattern
        lat1 = math.sin(16.0 * theta + 24.0 * math.pi * z_norm)
        lat2 = math.sin(16.0 * theta - 24.0 * math.pi * z_norm)
        lattice = lat1 * lat2
        if lattice > 0.25:
            disp += 0.00045 * ((lattice - 0.25) / 0.75)

    return disp

def build_label_band():
    bm = bmesh.new()
    Z_MIN, Z_MAX = 0.075, 0.145
    NZ = 44
    NR = 80

    outer_grid = []
    inner_grid = []

    for iz in range(NZ + 1):
        z = Z_MIN + (Z_MAX - Z_MIN) * (iz / float(NZ))
        r_bottle = get_bottle_radius(z, OUTER_KEYPOINTS)
        
        outer_ring = []
        inner_ring = []
        for ir in range(NR):
            theta = 2.0 * math.pi * ir / float(NR)
            disp = label_pattern(theta, z, Z_MIN, Z_MAX)
            
            # Outer surface vertex
            r_out = r_bottle + disp
            xo = r_out * math.cos(theta)
            yo = r_out * math.sin(theta)
            outer_ring.append(bm.verts.new((xo, yo, z)))
            
            # Inner surface vertex (flush against bottle)
            r_in = r_bottle + 0.00015
            xi = r_in * math.cos(theta)
            yi = r_in * math.sin(theta)
            inner_ring.append(bm.verts.new((xi, yi, z)))
            
        outer_grid.append(outer_ring)
        inner_grid.append(inner_ring)

    # Quads for outer surface
    for iz in range(NZ):
        for ir in range(NR):
            nir = (ir + 1) % NR
            v1 = outer_grid[iz][ir]
            v2 = outer_grid[iz][nir]
            v3 = outer_grid[iz + 1][nir]
            v4 = outer_grid[iz + 1][ir]
            bm.faces.new((v1, v2, v3, v4))

    # Quads for inner surface (reversed winding)
    for iz in range(NZ):
        for ir in range(NR):
            nir = (ir + 1) % NR
            v1 = inner_grid[iz][ir]
            v2 = inner_grid[iz + 1][ir]
            v3 = inner_grid[iz + 1][nir]
            v4 = inner_grid[iz][nir]
            bm.faces.new((v1, v2, v3, v4))

    # Bottom edge rim faces
    for ir in range(NR):
        nir = (ir + 1) % NR
        vo1, vo2 = outer_grid[0][ir], outer_grid[0][nir]
        vi1, vi2 = inner_grid[0][ir], inner_grid[0][nir]
        bm.faces.new((vo1, vi1, vi2, vo2))

    # Top edge rim faces
    for ir in range(NR):
        nir = (ir + 1) % NR
        vo1, vo2 = outer_grid[NZ][ir], outer_grid[NZ][nir]
        vi1, vi2 = inner_grid[NZ][ir], inner_grid[NZ][nir]
        bm.faces.new((vo1, vo2, vi2, vi1))

    for f in bm.faces:
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Label_Band_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Bottle_Label", mesh)
    return obj


# -----------------------------------------------------------------------------
# 5. Screw Cap Mesh Generator (with ribbed gripping ridges)
# -----------------------------------------------------------------------------

def build_bottle_cap():
    bm = bmesh.new()
    NR = 72

    # Defined height profile layers for the cap (Z, base_r, knurl_factor, type)
    cap_layers = [
        (0.2755, 0.0137, 0.0, 'tamper_base'),
        (0.2795, 0.0137, 0.0, 'tamper_top'),
        (0.2800, 0.0128, 0.0, 'break_gap_start'),
        (0.2818, 0.0128, 0.0, 'break_gap_end'),
        (0.2825, 0.0141, 1.0, 'knurl_start'),
        (0.2950, 0.0141, 1.0, 'knurl_end'),
        (0.2972, 0.0128, 0.3, 'bevel_top'),
    ]

    outer_rings = []

    for Z, base_r, knurl_fac, layer_type in cap_layers:
        ring = []
        for ir in range(NR):
            theta = 2.0 * math.pi * ir / float(NR)
            r = base_r
            
            # Tamper ring vertical slit perforations
            if 'tamper' in layer_type:
                slot = (32.0 * theta / (2.0 * math.pi)) % 1.0
                if slot < 0.12:
                    r -= 0.0008
                    
            # Main side knurling ridges
            if knurl_fac > 0.0:
                ridge = max(0.0, math.cos(36.0 * theta))
                r += knurl_fac * 0.00065 * ridge
                
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            ring.append(bm.verts.new((x, y, Z)))
        outer_rings.append(ring)

    # Dome top roof apex
    v_dome_center = bm.verts.new((0.0, 0.0, 0.2990))

    # Connect outer cap wall layers
    for il in range(len(outer_rings) - 1):
        r1 = outer_rings[il]
        r2 = outer_rings[il + 1]
        for ir in range(NR):
            nir = (ir + 1) % NR
            bm.faces.new((r1[ir], r1[nir], r2[nir], r2[ir]))

    # Connect top bevel layer to dome center
    top_ring = outer_rings[-1]
    for ir in range(NR):
        nir = (ir + 1) % NR
        bm.faces.new((top_ring[ir], top_ring[nir], v_dome_center))

    # Inner cap cavity (gives thickness to cap base)
    inner_base_ring = []
    inner_top_ring = []
    Z_in_base = 0.2755
    Z_in_top = 0.2945
    r_in = 0.0126

    for ir in range(NR):
        theta = 2.0 * math.pi * ir / float(NR)
        xi = r_in * math.cos(theta)
        yi = r_in * math.sin(theta)
        inner_base_ring.append(bm.verts.new((xi, yi, Z_in_base)))
        inner_top_ring.append(bm.verts.new((xi, yi, Z_in_top)))

    v_inner_ceiling = bm.verts.new((0.0, 0.0, Z_in_top))

    # Connect inner cavity wall & ceiling
    for ir in range(NR):
        nir = (ir + 1) % NR
        bm.faces.new((inner_base_ring[ir], inner_top_ring[ir], inner_top_ring[nir], inner_base_ring[nir]))
        bm.faces.new((inner_top_ring[ir], v_inner_ceiling, inner_top_ring[nir]))

    # Bottom rim cap connecting outer wall base to inner wall base
    bot_outer_ring = outer_rings[0]
    for ir in range(NR):
        nir = (ir + 1) % NR
        bm.faces.new((bot_outer_ring[ir], bot_outer_ring[nir], inner_base_ring[nir], inner_base_ring[ir]))

    for f in bm.faces:
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Bottle_Cap_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Bottle_Cap", mesh)
    return obj


# -----------------------------------------------------------------------------
# 6. Liquid Core Mesh Generator
# -----------------------------------------------------------------------------

def build_liquid_core():
    # Revolve liquid profile up to neck fill line (Z = 0.235)
    liquid_profile = [
        (0.0000, 0.0145),  # Inner punt top
        (0.0080, 0.0125),
        (0.0200, 0.0065),
        (0.0328, 0.0105),
        (0.0338, 0.0400),
        (0.0318, 0.0750),
        (0.0288, 0.1300),
        (0.0258, 0.1700),
        (0.0168, 0.2050),
        (0.0104, 0.2250),
        (0.0104, 0.2350),  # Liquid surface level
    ]

    dense_liquid = interpolate_profile(liquid_profile, samples_per_segment=5)
    bm = bmesh.new()
    N_RAD = 48
    liquid_ring_data = []

    for idx, (r, z) in enumerate(dense_liquid):
        if r < 1e-4:
            v = bm.verts.new((0.0, 0.0, z))
            liquid_ring_data.append(('center', v))
        else:
            ring = []
            for i in range(N_RAD):
                angle = 2.0 * math.pi * i / N_RAD
                ring.append(bm.verts.new((r * math.cos(angle), r * math.sin(angle), z)))
            liquid_ring_data.append(('ring', ring))

    # Flat top surface meniscus disk
    v_top_meniscus = bm.verts.new((0.0, 0.0, 0.2352))

    for idx in range(len(liquid_ring_data) - 1):
        type1, data1 = liquid_ring_data[idx]
        type2, data2 = liquid_ring_data[idx + 1]

        if type1 == 'center' and type2 == 'ring':
            for i in range(N_RAD):
                ni = (i + 1) % N_RAD
                bm.faces.new((data1, data2[i], data2[ni]))
        elif type1 == 'ring' and type2 == 'ring':
            for i in range(N_RAD):
                ni = (i + 1) % N_RAD
                bm.faces.new((data1[i], data1[ni], data2[ni], data2[i]))

    # Top surface fan
    top_ring = liquid_ring_data[-1][1]
    for i in range(N_RAD):
        ni = (i + 1) % N_RAD
        bm.faces.new((top_ring[i], v_top_meniscus, top_ring[ni]))

    for f in bm.faces:
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Liquid_Core_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Bottle_Liquid", mesh)
    return obj


# -----------------------------------------------------------------------------
# 7. Main Execution & Scene Assembly
# -----------------------------------------------------------------------------

# Generate individual bottle components
body_obj = build_bottle_body()
label_obj = build_label_band()
cap_obj = build_bottle_cap()
liquid_obj = build_liquid_core()

# Link all generated objects to current collection
collection = bpy.context.collection
for obj in [body_obj, label_obj, cap_obj, liquid_obj]:
    collection.objects.link(obj)

# Select all components and join into a single final model object
bpy.ops.object.select_all(action='DESELECT')
for obj in [body_obj, label_obj, cap_obj, liquid_obj]:
    obj.select_set(True)

bpy.context.view_layer.objects.active = body_obj
bpy.ops.object.join()

final_bottle = body_obj
final_bottle.name = "Beverage_Bottle"

# Orient bottle slightly (-35 deg around Z) to showcase the front emblem at 3/4 perspective
final_bottle.rotation_euler = (0.0, 0.0, math.radians(-35.0))
bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)

# Ensure final shade smooth and active selection
bpy.ops.object.shade_smooth()
final_bottle.select_set(True)
bpy.context.view_layer.objects.active = final_bottle
