import bpy
import bmesh
import math
from mathutils import Vector

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    bpy.context.scene.cursor.location = (0, 0, 0)

def get_frame(tangent, up_hint=Vector((0, 1, 0))):
    z_axis = tangent.normalized()
    if abs(z_axis.dot(up_hint)) > 0.9:
        up_hint = Vector((1, 0, 0))
    x_axis = up_hint.cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    return x_axis, y_axis, z_axis

def cubic_bezier(p0, p1, p2, p3, t):
    u = 1.0 - t
    return (u**3 * p0 + 
            3 * u**2 * t * p1 + 
            3 * u * t**2 * p2 + 
            t**3 * p3)

def cubic_bezier_tangent(p0, p1, p2, p3, t):
    u = 1.0 - t
    tangent = (3 * u**2 * (p1 - p0) + 
               6 * u * t * (p2 - p1) + 
               3 * t**2 * (p3 - p2))
    if tangent.length < 1e-6:
        return Vector((0, 0, 1))
    return tangent.normalized()

def create_revolved_shape(name, profile_points, num_segments=32, location=(0,0,0), rotation=(0,0,0)):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    rings = []
    
    for r, z in profile_points:
        ring = []
        if r <= 1e-5:
            v = bm.verts.new((0, 0, z))
            rings.append([v])
        else:
            for i in range(num_segments):
                a = 2.0 * math.pi * i / num_segments
                vx = r * math.cos(a)
                vy = r * math.sin(a)
                ring.append(bm.verts.new((vx, vy, z)))
            rings.append(ring)
            
    for j in range(len(rings) - 1):
        rA = rings[j]
        rB = rings[j+1]
        
        lenA = len(rA)
        lenB = len(rB)
        
        if lenA == 1 and lenB > 1:
            v_center = rA[0]
            for i in range(lenB):
                i_next = (i + 1) % lenB
                bm.faces.new([v_center, rB[i], rB[i_next]])
        elif lenA > 1 and lenB == 1:
            v_center = rB[0]
            for i in range(lenA):
                i_next = (i + 1) % lenA
                bm.faces.new([rA[i], rA[i_next], v_center])
        elif lenA > 1 and lenB > 1:
            for i in range(num_segments):
                i_next = (i + 1) % num_segments
                bm.faces.new([rA[i], rA[i_next], rB[i_next], rB[i]])
                
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = location
    obj.rotation_euler = rotation
    
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()
    
    return obj

def create_sink_block():
    mesh = bpy.data.meshes.new("SinkBlock")
    obj = bpy.data.objects.new("SinkBlock", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    N = 32
    
    def get_rr_verts(w, d, r, cx, cy, z):
        hw = w / 2.0 - r
        hd = d / 2.0 - r
        corners = [(hw, hd), (-hw, hd), (-hw, -hd), (hw, -hd)]
        angles = [0.0, math.pi/2.0, math.pi, 3*math.pi/2.0]
        verts = []
        n_corner = N // 4
        for (corn_x, corn_y), sa in zip(corners, angles):
            for i in range(n_corner):
                a = sa + (math.pi / 2.0) * (i / max(1, n_corner - 1))
                vx = cx + corn_x + r * math.cos(a)
                vy = cy + corn_y + r * math.sin(a)
                verts.append(Vector((vx, vy, z)))
        return verts

    def get_circle_verts(r, cx, cy, z):
        verts = []
        for i in range(N):
            a = 2.0 * math.pi * i / N
            vx = cx + r * math.cos(a)
            vy = cy + r * math.sin(a)
            verts.append(Vector((vx, vy, z)))
        return verts

    r1 = get_rr_verts(0.60, 0.50, 0.025, 0.0, 0.0, 0.0)
    r2 = get_rr_verts(0.60, 0.50, 0.025, 0.0, 0.0, -0.15)
    r3 = get_rr_verts(0.46, 0.35, 0.045, 0.0, -0.025, 0.0)
    r4 = get_rr_verts(0.44, 0.33, 0.055, 0.0, -0.025, -0.04)
    r5 = get_rr_verts(0.40, 0.29, 0.070, 0.0, -0.025, -0.08)
    r6 = get_rr_verts(0.32, 0.21, 0.080, 0.0, -0.025, -0.11)
    r7 = get_circle_verts(0.028, 0.0, -0.025, -0.115)
    r8 = get_circle_verts(0.025, 0.0, -0.025, -0.15)

    def add_ring(coords):
        return [bm.verts.new(co) for co in coords]

    bm_r1 = add_ring(r1)
    bm_r2 = add_ring(r2)
    bm_r3 = add_ring(r3)
    bm_r4 = add_ring(r4)
    bm_r5 = add_ring(r5)
    bm_r6 = add_ring(r6)
    bm_r7 = add_ring(r7)
    bm_r8 = add_ring(r8)

    def bridge_rings(ringA, ringB, reverse=False):
        num = len(ringA)
        for i in range(num):
            i_next = (i + 1) % num
            if not reverse:
                bm.faces.new([ringA[i], ringA[i_next], ringB[i_next], ringB[i]])
            else:
                bm.faces.new([ringA[i], ringB[i], ringB[i_next], ringA[i_next]])

    bridge_rings(bm_r1, bm_r2, reverse=True)
    bridge_rings(bm_r2, bm_r8, reverse=False)
    bridge_rings(bm_r1, bm_r3, reverse=False)
    bridge_rings(bm_r3, bm_r4, reverse=True)
    bridge_rings(bm_r4, bm_r5, reverse=True)
    bridge_rings(bm_r5, bm_r6, reverse=True)
    bridge_rings(bm_r6, bm_r7, reverse=True)
    bridge_rings(bm_r7, bm_r8, reverse=True)

    bm.to_mesh(mesh)
    bm.free()

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()

    bev = obj.modifiers.new("Bevel", 'BEVEL')
    bev.width = 0.003
    bev.segments = 3
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(30)

    return obj

def create_faucet_base(location):
    profile = [
        (0.028, -0.001),
        (0.027, 0.0),
        (0.026, 0.004),
        (0.024, 0.008),
        (0.020, 0.012),
        (0.016, 0.022),
        (0.015, 0.035)
    ]
    return create_revolved_shape("FaucetBase", profile, num_segments=24, location=location)

def create_gooseneck_spout():
    mesh = bpy.data.meshes.new("GooseneckSpout")
    obj = bpy.data.objects.new("GooseneckSpout", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    seg1_p0 = Vector((-0.16, 0.15, 0.035))
    seg1_p1 = Vector((-0.16, 0.15, 0.22))
    seg1_p2 = Vector((-0.17, 0.12, 0.28))
    seg1_p3 = Vector((-0.13, 0.06, 0.27))
    
    seg2_p0 = seg1_p3
    seg2_p1 = Vector((-0.09, 0.00, 0.26))
    seg2_p2 = Vector((-0.06, -0.025, 0.19))
    seg2_p3 = Vector((-0.06, -0.025, 0.13))
    
    slices = []
    num_eval = 20
    num_sides = 20
    
    for i in range(num_eval):
        t = i / (num_eval - 1)
        pos = cubic_bezier(seg1_p0, seg1_p1, seg1_p2, seg1_p3, t)
        tangent = cubic_bezier_tangent(seg1_p0, seg1_p1, seg1_p2, seg1_p3, t)
        radius = 0.014 - 0.002 * (t * 0.5)
        slices.append((pos, tangent, radius))
        
    for i in range(1, num_eval):
        t = i / (num_eval - 1)
        pos = cubic_bezier(seg2_p0, seg2_p1, seg2_p2, seg2_p3, t)
        tangent = cubic_bezier_tangent(seg2_p0, seg2_p1, seg2_p2, seg2_p3, t)
        radius = 0.013 - 0.003 * (t * 0.5 + 0.5)
        slices.append((pos, tangent, radius))
        
    rings = []
    for pos, tangent, radius in slices:
        x_ax, y_ax, _ = get_frame(tangent)
        ring = []
        for i in range(num_sides):
            a = 2.0 * math.pi * i / num_sides
            v_co = pos + radius * (math.cos(a) * x_ax + math.sin(a) * y_ax)
            ring.append(bm.verts.new(v_co))
        rings.append(ring)
        
    for j in range(len(rings) - 1):
        rA = rings[j]
        rB = rings[j+1]
        for i in range(num_sides):
            i_next = (i + 1) % num_sides
            bm.faces.new([rA[i], rA[i_next], rB[i_next], rB[i]])
            
    bm.to_mesh(mesh)
    bm.free()
    
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()
    
    return obj

def create_faucet_handle(stem_pos):
    mesh = bpy.data.meshes.new("FaucetHandle")
    obj = bpy.data.objects.new("FaucetHandle", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    num_sides = 16
    
    axis = Vector((0.8, -0.4, 0.15)).normalized()
    perp1, perp2, _ = get_frame(axis)
    
    l_housing = 0.022
    r_housing = 0.009
    
    ring1 = [bm.verts.new(stem_pos + r_housing * (math.cos(a)*perp1 + math.sin(a)*perp2)) 
             for a in [2*math.pi*i/num_sides for i in range(num_sides)]]
    ring2 = [bm.verts.new(stem_pos + axis * l_housing + r_housing * (math.cos(a)*perp1 + math.sin(a)*perp2)) 
             for a in [2*math.pi*i/num_sides for i in range(num_sides)]]
    
    for i in range(num_sides):
        i_next = (i + 1) % num_sides
        bm.faces.new([ring1[i], ring1[i_next], ring2[i_next], ring2[i]])
        
    bm.faces.new(ring1)
    
    hub_center = stem_pos + axis * l_housing
    r_hub = 0.011
    ring3 = [bm.verts.new(hub_center + axis * 0.006 + r_hub * (math.cos(a)*perp1 + math.sin(a)*perp2)) 
             for a in [2*math.pi*i/num_sides for i in range(num_sides)]]
    for i in range(num_sides):
        i_next = (i + 1) % num_sides
        bm.faces.new([ring2[i], ring2[i_next], ring3[i_next], ring3[i]])
    bm.faces.new(ring3)
    
    lever_dir = Vector((0.3, -0.4, 0.86)).normalized()
    lever_p1, lever_p2, _ = get_frame(lever_dir)
    lever_start = hub_center + axis * 0.004
    lever_len = 0.085
    
    r_start = 0.0045
    r_end = 0.0030
    
    ring_l1 = [bm.verts.new(lever_start + r_start * (math.cos(a)*lever_p1 + math.sin(a)*lever_p2)) 
               for a in [2*math.pi*i/num_sides for i in range(num_sides)]]
    ring_l2 = [bm.verts.new(lever_start + lever_dir * lever_len + r_end * (math.cos(a)*lever_p1 + math.sin(a)*lever_p2)) 
               for a in [2*math.pi*i/num_sides for i in range(num_sides)]]
    
    for i in range(num_sides):
        i_next = (i + 1) % num_sides
        bm.faces.new([ring_l1[i], ring_l1[i_next], ring_l2[i_next], ring_l2[i]])
        
    tip_center = lever_start + lever_dir * (lever_len + 0.003)
    v_tip = bm.verts.new(tip_center)
    for i in range(num_sides):
        i_next = (i + 1) % num_sides
        bm.faces.new([ring_l2[i], ring_l2[i_next], v_tip])
        
    bm.to_mesh(mesh)
    bm.free()
    
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()
    
    return obj

def create_aerator(location, rotation):
    profile = [
        (0.009, 0.0),
        (0.0115, 0.002),
        (0.0115, 0.014),
        (0.010, 0.016)
    ]
    return create_revolved_shape("AeratorTip", profile, num_segments=20, location=location, rotation=rotation)

def create_drain(location):
    flange_prof = [
        (0.034, 0.001),
        (0.034, -0.002),
        (0.028, -0.006),
        (0.025, -0.020)
    ]
    flange = create_revolved_shape("DrainFlange", flange_prof, num_segments=32, location=location)
    
    stopper_prof = [
        (0.000, 0.007),
        (0.016, 0.0065),
        (0.021, 0.005),
        (0.020, 0.002),
        (0.008, 0.001),
        (0.000, 0.001)
    ]
    stopper = create_revolved_shape("DrainStopper", stopper_prof, num_segments=32, location=location)
    
    return flange, stopper

def join_objects(obj_list, new_name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obj_list:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obj_list[0]
    bpy.ops.object.join()
    obj_list[0].name = new_name
    return obj_list[0]

def main():
    clear_scene()
    
    sink = create_sink_block()
    
    faucet_loc = Vector((-0.16, 0.15, 0.0))
    f_base = create_faucet_base(faucet_loc)
    f_spout = create_gooseneck_spout()
    f_handle = create_faucet_handle(faucet_loc + Vector((0, 0, 0.075)))
    
    aerator_loc = Vector((-0.06, -0.025, 0.13))
    aerator_rot = (0, math.radians(10), 0)
    f_aerator = create_aerator(aerator_loc, aerator_rot)
    
    faucet = join_objects([f_base, f_spout, f_handle, f_aerator], "Chrome_Gooseneck_Faucet")
    
    drain_loc = Vector((0.0, -0.025, -0.115))
    d_flange, d_stopper = create_drain(drain_loc)
    drain = join_objects([d_flange, d_stopper], "Drain_Assembly")

if __name__ == "__main__":
    main()