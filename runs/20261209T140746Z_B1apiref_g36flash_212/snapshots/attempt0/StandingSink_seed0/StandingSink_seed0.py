import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

# ---------------------------------------------------------
# 1. SCENE CLEANUP
# ---------------------------------------------------------
if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

bpy.context.scene.cursor.location = (0, 0, 0)

# ---------------------------------------------------------
# 2. HELPER FUNCTIONS FOR GEOMETRY
# ---------------------------------------------------------
def create_rounded_rect_ring(bm, z, width, depth, radius, y_offset=0.0, num_corner_verts=6):
    """Generates a loop of BMVerts defining a rounded rectangle at height z."""
    hw = max(0.001, width / 2.0 - radius)
    hd = max(0.001, depth / 2.0 - radius)
    
    corners = [
        ( hw,  hd + y_offset, 0.0),                  # Top-Right
        (-hw,  hd + y_offset, math.pi / 2.0),          # Top-Left
        (-hw, -hd + y_offset, math.pi),                # Bottom-Left
        ( hw, -hd + y_offset, 3.0 * math.pi / 2.0)     # Bottom-Right
    ]
    
    ring_verts = []
    for cx, cy, start_angle in corners:
        for i in range(num_corner_verts):
            angle = start_angle + (math.pi / 2.0) * (i / (num_corner_verts - 1))
            vx = cx + radius * math.cos(angle)
            vy = cy + radius * math.sin(angle)
            ring_verts.append(bm.verts.new(Vector((vx, vy, z))))
            
    return ring_verts

def bridge_rings(bm, rings_list):
    """Bridges adjacent vertex rings with quad faces."""
    for i in range(len(rings_list) - 1):
        r1 = rings_list[i]
        r2 = rings_list[i + 1]
        n = len(r1)
        for j in range(n):
            j_next = (j + 1) % n
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

# ---------------------------------------------------------
# 3. PEDESTAL & BASIN MODELING
# ---------------------------------------------------------
def build_pedestal_and_basin():
    bm = bmesh.new()

    # Outer profile sequence: (z, width_x, depth_y, corner_radius, y_offset)
    outer_specs = [
        # Base Plinth (Square with rounded corners & stepped molding)
        (0.000, 0.440, 0.440, 0.060, 0.00),
        (0.005, 0.440, 0.440, 0.060, 0.00),
        (0.025, 0.440, 0.440, 0.060, 0.00),
        (0.030, 0.430, 0.430, 0.058, 0.00),
        (0.035, 0.400, 0.400, 0.050, 0.00),
        (0.040, 0.400, 0.400, 0.050, 0.00),
        (0.060, 0.400, 0.400, 0.050, 0.00),
        (0.065, 0.390, 0.390, 0.048, 0.00),
        (0.075, 0.340, 0.340, 0.040, 0.00),
        (0.080, 0.340, 0.340, 0.040, 0.00),
        (0.095, 0.320, 0.320, 0.038, 0.00),
        
        # Central Tapered Pedestal Column
        (0.120, 0.240, 0.240, 0.032, 0.00),
        (0.250, 0.190, 0.190, 0.028, 0.00),
        (0.420, 0.170, 0.170, 0.025, 0.00),  # Narrowest waist
        (0.580, 0.210, 0.210, 0.028, 0.00),
        (0.670, 0.270, 0.250, 0.035, 0.00),
        
        # Column Capital / Under-basin Transition
        (0.710, 0.330, 0.300, 0.045, 0.00),
        (0.720, 0.340, 0.310, 0.048, 0.00),
        (0.725, 0.320, 0.290, 0.042, 0.00),
        (0.730, 0.320, 0.290, 0.042, 0.00),
        
        # Flared Square Basin Outer Shell
        (0.750, 0.380, 0.330, 0.050, 0.00),
        (0.790, 0.480, 0.400, 0.065, 0.00),
        (0.840, 0.600, 0.490, 0.075, 0.00),
        (0.875, 0.680, 0.540, 0.080, 0.00),  # Flared upper rim curve
        (0.880, 0.680, 0.540, 0.080, 0.00),  # Outer rim top sharp edge
    ]

    # Inner profile sequence (Rim shelf down into the inner bowl cavity)
    inner_specs = [
        # Flat Top Deck & Rim Lip
        (0.880, 0.600, 0.340, 0.055, -0.04),  # Flat deck inner edge (wide rear shelf)
        (0.875, 0.590, 0.330, 0.053, -0.04),  # Inner lip fillet
        
        # Smooth Recessed Bowl Cavity
        (0.850, 0.550, 0.300, 0.050, -0.04),
        (0.810, 0.470, 0.250, 0.045, -0.04),
        (0.770, 0.360, 0.200, 0.040, -0.04),
        (0.745, 0.240, 0.150, 0.035, -0.04),
        (0.735, 0.120, 0.100, 0.030, -0.04),  # Slope towards central drain
        (0.730, 0.070, 0.070, 0.035, -0.04),  # Drain hole rim
        (0.700, 0.070, 0.070, 0.035, -0.04),  # Drain opening pipe
    ]

    outer_rings = [create_rounded_rect_ring(bm, *spec) for spec in outer_specs]
    inner_rings = [create_rounded_rect_ring(bm, *spec) for spec in inner_specs]

    # Bridge outer rings
    bridge_rings(bm, outer_rings)
    
    # Bridge outer rim top edge to inner deck edge
    bridge_rings(bm, [outer_rings[-1], inner_rings[0]])
    
    # Bridge inner bowl rings down to drain hole
    bridge_rings(bm, inner_rings)

    # Cap bottom of the pedestal base with a face loop/fill
    bottom_verts = outer_rings[0]
    bmesh.ops.contextual_create(bm, geom=bottom_verts)

    # Clean up normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Pedestal_Sink_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Pedestal_Sink", mesh)
    bpy.context.collection.objects.link(obj)

    # Add Subdivision Surface Modifier for smooth ceramic finish
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    return obj

# ---------------------------------------------------------
# 4. CHROME GOOSENECK FAUCET
# ---------------------------------------------------------
def build_gooseneck_faucet():
    bm = bmesh.new()
    
    # 1. Base Escutcheon (flared mounting ring)
    esc_spec = [(0.880, 0.032), (0.885, 0.032), (0.895, 0.026), (0.905, 0.020), (0.910, 0.016)]
    esc_rings = []
    for z, r in esc_spec:
        v_ring = []
        for i in range(16):
            ang = 2.0 * math.pi * i / 16
            vx = r * math.cos(ang)
            vy = r * math.sin(ang) + 0.160
            v_ring.append(bm.verts.new(Vector((vx, vy, z))))
        esc_rings.append(v_ring)
    bridge_rings(bm, esc_rings)

    # 2. Gooseneck Spout Tube via Parallel Transport Frame
    # Path definition from base deck to spout aerator tip
    p0 = Vector((0.0, 0.160, 0.910))
    p1 = Vector((0.0, 0.160, 1.160))
    p2 = Vector((0.0, 0.010, 1.150))
    p3 = Vector((0.0, -0.040, 1.020))

    num_pts = 28
    path_pts = []
    for i in range(num_pts):
        u = i / (num_pts - 1)
        # Cubic Bezier curve calculation
        pos = (1-u)**3 * p0 + 3*(1-u)**2*u * p1 + 3*(1-u)*u**2 * p2 + u**3 * p3
        path_pts.append(pos)

    tube_radius = 0.012
    segments = 16
    tube_rings = []

    # Calculate tangents
    tangents = []
    for i in range(num_pts):
        if i == 0:
            t = (path_pts[1] - path_pts[0]).normalized()
        elif i == num_pts - 1:
            t = (path_pts[-1] - path_pts[-2]).normalized()
        else:
            t = (path_pts[i+1] - path_pts[i-1]).normalized()
        tangents.append(t)

    # Frame initialization
    t0 = tangents[0]
    ref = Vector((1, 0, 0)) if abs(t0.x) < 0.9 else Vector((0, 1, 0))
    n0 = t0.cross(ref).normalized()
    b0 = t0.cross(n0).normalized()

    normals = [n0]
    binormals = [b0]

    for i in range(1, num_pts):
        prev_n = normals[-1]
        t = tangents[i]
        n = (prev_n - t * prev_n.dot(t)).normalized()
        b = t.cross(n).normalized()
        normals.append(n)
        binormals.append(b)

    for i in range(num_pts):
        p = path_pts[i]
        n = normals[i]
        b = binormals[i]
        ring = []
        for s in range(segments):
            ang = 2.0 * math.pi * s / segments
            vpos = p + (n * math.cos(ang) + b * math.sin(ang)) * tube_radius
            ring.append(bm.verts.new(vpos))
        tube_rings.append(ring)

    bridge_rings(bm, tube_rings)

    # 3. Aerator Cap at Spout Tip
    end_p = path_pts[-1]
    end_n = normals[-1]
    end_b = binormals[-1]
    end_t = tangents[-1]

    aerator_rings = []
    for z_off, r in [(0.0, 0.014), (0.015, 0.014), (0.018, 0.012)]:
        ring = []
        center = end_p + end_t * z_off
        for s in range(segments):
            ang = 2.0 * math.pi * s / segments
            vpos = center + (end_n * math.cos(ang) + end_b * math.sin(ang)) * r
            ring.append(bm.verts.new(vpos))
        aerator_rings.append(ring)

    bridge_rings(bm, aerator_rings)
    bmesh.ops.contextual_create(bm, geom=aerator_rings[0])  # Cap nozzle bottom

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Faucet_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Chrome_Gooseneck_Faucet", mesh)
    bpy.context.collection.objects.link(obj)

    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1

    return obj

# ---------------------------------------------------------
# 5. HOT & COLD DUAL HANDLES
# ---------------------------------------------------------
def build_cross_handle(x_pos, y_pos, z_deck, label="H"):
    bm = bmesh.new()

    # 1. Base Trim / Escutcheon
    esc_spec = [(0.000, 0.028), (0.005, 0.028), (0.018, 0.020), (0.025, 0.014), (0.035, 0.011)]
    esc_rings = []
    for z_off, r in esc_spec:
        ring = []
        for i in range(16):
            ang = 2.0 * math.pi * i / 16
            vx = x_pos + r * math.cos(ang)
            vy = y_pos + r * math.sin(ang)
            ring.append(bm.verts.new(Vector((vx, vy, z_deck + z_off))))
        esc_rings.append(ring)
    bridge_rings(bm, esc_rings)

    # 2. Central Hub
    hub_z = z_deck + 0.035
    hub_h = 0.020
    hub_r = 0.013
    
    hub_rings = []
    for z_off in [0.0, 0.005, 0.015, hub_h]:
        ring = []
        for i in range(16):
            ang = 2.0 * math.pi * i / 16
            vx = x_pos + hub_r * math.cos(ang)
            vy = y_pos + hub_r * math.sin(ang)
            ring.append(bm.verts.new(Vector((vx, vy, hub_z + z_off))))
        hub_rings.append(ring)
    bridge_rings(bm, hub_rings)

    # 3. 4 Cross Prongs
    prong_z = hub_z + hub_h / 2.0
    for angle_deg in [0, 90, 180, 270]:
        rad = math.radians(angle_deg)
        dir_vec = Vector((math.cos(rad), math.sin(rad), 0.0))
        perp_vec = Vector((-math.sin(rad), math.cos(rad), 0.0))
        
        p_base = Vector((x_pos, y_pos, prong_z)) + dir_vec * hub_r
        p_tip = Vector((x_pos, y_pos, prong_z)) + dir_vec * 0.042
        
        # Tapered cylinder prong
        prong_rings = []
        for step_t, r_curr in [(0.0, 0.008), (0.7, 0.006), (1.0, 0.009)]:  # Bulbous tip
            pos_c = p_base.lerp(p_tip, step_t)
            ring = []
            for s in range(12):
                a = 2.0 * math.pi * s / 12
                v_off = perp_vec * (r_curr * math.cos(a)) + Vector((0, 0, r_curr * math.sin(a)))
                ring.append(bm.verts.new(pos_c + v_off))
            prong_rings.append(ring)
        bridge_rings(bm, prong_rings)
        bmesh.ops.contextual_create(bm, geom=prong_rings[-1])  # Cap prong tip

    # 4. Top Porcelain Indicator Button / Cap
    cap_z = hub_z + hub_h
    cap_rings = []
    for z_off, r in [(0.000, 0.013), (0.003, 0.014), (0.007, 0.012), (0.009, 0.006), (0.010, 0.0001)]:
        ring = []
        for i in range(12):
            ang = 2.0 * math.pi * i / 12
            vx = x_pos + max(0.0001, r) * math.cos(ang)
            vy = y_pos + max(0.0001, r) * math.sin(ang)
            ring.append(bm.verts.new(Vector((vx, vy, cap_z + z_off))))
        cap_rings.append(ring)
    bridge_rings(bm, cap_rings)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(f"Handle_{label}_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(f"Faucet_Handle_{label}", mesh)
    bpy.context.collection.objects.link(obj)

    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1

    return obj

# ---------------------------------------------------------
# 6. DRAIN & STOPPER ASSEMBLY
# ---------------------------------------------------------
def build_drain_assembly():
    bm = bmesh.new()
    
    # Outer chrome drain flange
    x_c, y_c, z_c = 0.0, -0.040, 0.730
    
    flange_specs = [
        (0.008, 0.034),
        (0.006, 0.034),
        (0.004, 0.026),
        (0.000, 0.024),
    ]
    
    f_rings = []
    for z_off, r in flange_specs:
        ring = []
        for i in range(20):
            ang = 2.0 * math.pi * i / 20
            vx = x_c + r * math.cos(ang)
            vy = y_c + r * math.sin(ang)
            ring.append(bm.verts.new(Vector((vx, vy, z_c + z_off))))
        f_rings.append(ring)
    bridge_rings(bm, f_rings)
    
    # Pop-up stopper disc
    stop_specs = [
        (0.007, 0.022),
        (0.010, 0.022),
        (0.012, 0.018),
        (0.013, 0.0001),  # Center top point
    ]
    
    s_rings = []
    for z_off, r in stop_specs:
        ring = []
        for i in range(20):
            ang = 2.0 * math.pi * i / 20
            vx = x_c + max(0.0001, r) * math.cos(ang)
            vy = y_c + max(0.0001, r) * math.sin(ang)
            ring.append(bm.verts.new(Vector((vx, vy, z_c + z_off))))
        s_rings.append(ring)
    bridge_rings(bm, s_rings)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Drain_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Drain_Assembly", mesh)
    bpy.context.collection.objects.link(obj)
    
    return obj

# ---------------------------------------------------------
# 7. GENERATE ALL PARTS & APPLY SHADING
# ---------------------------------------------------------
sink_obj = build_pedestal_and_basin()
faucet_obj = build_gooseneck_faucet()
handle_h = build_cross_handle(x_pos=-0.160, y_pos=0.160, z_deck=0.880, label="Hot")
handle_c = build_cross_handle(x_pos=0.160, y_pos=0.160, z_deck=0.880, label="Cold")
drain_obj = build_drain_assembly()

# Set smooth shading for all created objects
all_parts = [sink_obj, faucet_obj, handle_h, handle_c, drain_obj]

for obj in all_parts:
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()

# Parent all hardware accessories to the main Pedestal Sink object for a clean hierarchy
for child_obj in [faucet_obj, handle_h, handle_c, drain_obj]:
    child_obj.parent = sink_obj

# Deselect all and leave main sink active
bpy.ops.object.select_all(action='DESELECT')
sink_obj.select_set(True)
bpy.context.view_layer.objects.active = sink_obj
