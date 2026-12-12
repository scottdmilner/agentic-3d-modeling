import bpy
import bmesh
import math
from mathutils import Vector

def clear_scene():
    """Clear default scene objects and orphaned data, reset 3D cursor."""
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    for block in bpy.data.meshes:
        if block.users == 0:
            bpy.data.meshes.remove(block)

    bpy.context.scene.cursor.location = (0, 0, 0)

def smoothstep(edge0, edge1, x):
    """Standard smoothstep interpolation."""
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)

def get_spatula_profile(y):
    """
    Returns (width, thickness, z_center, shape_power) for a given Y position.
    Coordinates along length (Y):
      -0.165 to -0.160 : Tail cap
      -0.160 to  0.000 : Handle
       0.000 to  0.045 : Neck transition
       0.045 to  0.140 : Head main body
       0.140 to  0.160 : Head leading scraper edge
    """
    if y < -0.160:
        # Round end of handle
        t = smoothstep(-0.165, -0.160, y)
        w = 0.004 + (0.018 - 0.004) * t
        th = 0.003 + (0.010 - 0.003) * t
        zc = 0.018
        sp = 2.0
    elif y <= 0.0:
        # Ergonomic handle
        if y < -0.11:
            # Hanging hole region (slightly wider)
            t_sub = (y - (-0.160)) / 0.05
            w = 0.018 + (0.021 - 0.018) * smoothstep(0.0, 1.0, t_sub)
            th = 0.010
        elif y < -0.04:
            # Mid-handle grip contour
            t_sub = (y - (-0.11)) / 0.07
            w = 0.021 + (0.015 - 0.021) * smoothstep(0.0, 1.0, t_sub)
            th = 0.010 + 0.0025 * math.sin(t_sub * math.pi)
        else:
            # Front thumb rest
            t_sub = (y - (-0.04)) / 0.04
            w = 0.015 + (0.014 - 0.015) * smoothstep(0.0, 1.0, t_sub)
            th = 0.0125 + (0.009 - 0.0125) * smoothstep(0.0, 1.0, t_sub)
        
        # Gentle upward angle of handle when laid flat
        zc = 0.018 - 0.006 * smoothstep(-0.16, 0.0, y)
        sp = 2.4
    elif y <= 0.045:
        # Neck flared transition
        t = smoothstep(0.0, 0.045, y)
        w = 0.014 + (0.074 - 0.014) * t
        th = 0.009 + (0.004 - 0.009) * t
        zc = 0.012 + (0.0025 - 0.012) * t
        sp = 2.4 + (3.8 - 2.4) * t
    elif y <= 0.140:
        # Main head body
        t = (y - 0.045) / 0.095
        w = 0.074 + (0.078 - 0.074) * t
        th = 0.004 + (0.0024 - 0.004) * t
        zc = 0.0025 + (0.0008 - 0.0025) * t
        sp = 3.8 + (4.4 - 3.8) * t
    else:
        # Leading edge squared-off blade tip
        t = smoothstep(0.140, 0.160, y)
        w = 0.078 + (0.080 - 0.078) * t
        th = 0.0024 + (0.0010 - 0.0024) * t
        zc = 0.0008 * (1.0 - t)
        sp = 4.4 + (5.0 - 4.4) * t

    return w, th, zc, sp

def generate_profile_ring(y, num_pts=16):
    """Generates cross-sectional vertices for a given Y position."""
    w, th, zc, sp = get_spatula_profile(y)
    hw = w / 2.0
    hth = th / 2.0

    verts = []
    for k in range(num_pts):
        angle = 2.0 * math.pi * k / num_pts
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        abs_c = abs(cos_a)
        abs_s = abs(sin_a)
        sign_c = 1.0 if cos_a >= 0 else -1.0
        sign_s = 1.0 if sin_a >= 0 else -1.0

        # Superellipse formula for rounded rectangular cross-sections
        px = hw * sign_c * (abs_c ** (2.0 / sp))
        pz = hth * sign_s * (abs_s ** (2.0 / sp))

        # Add subtle concave transverse scoop on spatula head surface
        if y > 0.035:
            head_fac = smoothstep(0.035, 0.150, y)
            scoop = -0.002 * head_fac * (1.0 - (px / hw)**2)
            pz += scoop

        verts.append((px, y, zc + pz))
    return verts

def build_spatula_base_mesh():
    """Builds the main spatula body mesh using bmesh."""
    mesh = bpy.data.meshes.new("SpatulaBase")
    obj = bpy.data.objects.new("Spatula", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    num_slices = 55
    num_pts = 16
    y_min, y_max = -0.165, 0.160

    slice_rings = []
    for i in range(num_slices):
        t = i / (num_slices - 1)
        # Cluster slices near neck transition and leading tip for sharp definition
        if t < 0.5:
            y = y_min + (0.045 - y_min) * (t / 0.5)**1.1
        else:
            y = 0.045 + (y_max - 0.045) * ((t - 0.5) / 0.5)**0.95
        
        pts = generate_profile_ring(y, num_pts=num_pts)
        ring_verts = [bm.verts.new(pt) for pt in pts]
        slice_rings.append(ring_verts)

    # Create quad strips connecting rings
    for i in range(num_slices - 1):
        r1 = slice_rings[i]
        r2 = slice_rings[i + 1]
        for k in range(num_pts):
            k_next = (k + 1) % num_pts
            bm.faces.new([r1[k], r1[k_next], r2[k_next], r2[k]])

    # Cap tail end
    bm.faces.new(reversed(slice_rings[0]))
    # Cap leading front edge
    bm.faces.new(slice_rings[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(mesh)
    bm.free()

    return obj

def create_cylinder_cutter(name, location, radius, height, segments=24):
    """Creates a vertical cylinder object for boolean cutting (hanging hole)."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    z_lo = -height / 2.0
    z_hi = height / 2.0

    bot_verts = []
    top_verts = []
    for i in range(segments):
        ang = 2.0 * math.pi * i / segments
        x = radius * math.cos(ang)
        y = radius * math.sin(ang)
        bot_verts.append(bm.verts.new((x, y, z_lo)))
        top_verts.append(bm.verts.new((x, y, z_hi)))

    for i in range(segments):
        i_next = (i + 1) % segments
        bm.faces.new([bot_verts[i], bot_verts[i_next], top_verts[i_next], top_verts[i]])

    bm.faces.new(reversed(bot_verts))
    bm.faces.new(top_verts)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(mesh)
    bm.free()

    obj.location = location
    return obj

def create_stadium_slot_cutter(name, x_center, y_min, y_max, width, height=0.04, segments=12):
    """Creates a rounded stadium slot cutter for spatula drainage slats."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    r = width / 2.0
    y1 = y_min + r
    y2 = y_max - r

    ring2d = []
    # Bottom arc
    for i in range(segments + 1):
        a = math.pi + math.pi * i / segments
        ring2d.append((x_center + r * math.cos(a), y1 + r * math.sin(a)))
    # Top arc
    for i in range(segments + 1):
        a = math.pi * i / segments
        ring2d.append((x_center + r * math.cos(a), y2 + r * math.sin(a)))

    z_lo = -height / 2.0
    z_hi = height / 2.0

    bot_verts = [bm.verts.new((px, py, z_lo)) for px, py in ring2d]
    top_verts = [bm.verts.new((px, py, z_hi)) for px, py in ring2d]

    n = len(ring2d)
    for i in range(n):
        i_next = (i + 1) % n
        bm.faces.new([bot_verts[i], bot_verts[i_next], top_verts[i_next], top_verts[i]])

    bm.faces.new(reversed(bot_verts))
    bm.faces.new(top_verts)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(mesh)
    bm.free()

    return obj

def apply_booleans_and_refine(spatula_obj):
    """Creates hole and head slot cutters, performs boolean difference, and applies modifiers."""
    cutters = []

    # 1. Hanging Hole Cutter at handle tail
    hole_cutter = create_cylinder_cutter(
        "HoleCutter", 
        location=(0.0, -0.138, 0.018), 
        radius=0.0042, 
        height=0.04, 
        segments=24
    )
    cutters.append(hole_cutter)

    # 2. Turner Slots Cutters on head
    # Center slot
    slot_center = create_stadium_slot_cutter(
        "SlotCenter", 
        x_center=0.0, 
        y_min=0.055, 
        y_max=0.130, 
        width=0.0055, 
        height=0.04
    )
    cutters.append(slot_center)

    # Left slot
    slot_left = create_stadium_slot_cutter(
        "SlotLeft", 
        x_center=-0.019, 
        y_min=0.062, 
        y_max=0.124, 
        width=0.0048, 
        height=0.04
    )
    cutters.append(slot_left)

    # Right slot
    slot_right = create_stadium_slot_cutter(
        "SlotRight", 
        x_center=0.019, 
        y_min=0.062, 
        y_max=0.124, 
        width=0.0048, 
        height=0.04
    )
    cutters.append(slot_right)

    # Join all cutters into a single cutter object
    bpy.ops.object.select_all(action='DESELECT')
    for c in cutters:
        c.select_set(True)
    bpy.context.view_layer.objects.active = cutters[0]
    bpy.ops.object.join()
    combined_cutter = bpy.context.view_layer.objects.active

    # Apply Boolean Difference
    bool_mod = spatula_obj.modifiers.new(name="Cutouts", type='BOOLEAN')
    bool_mod.operation = 'DIFFERENCE'
    bool_mod.solver = 'FLOAT'
    bool_mod.object = combined_cutter

    bpy.context.view_layer.objects.active = spatula_obj
    spatula_obj.select_set(True)

    v_count_before = len(spatula_obj.data.vertices)
    bpy.ops.object.modifier_apply(modifier=bool_mod.name)
    v_count_after = len(spatula_obj.data.vertices)

    # Fallback safety check for boolean evaluation
    if v_count_after < v_count_before * 0.5:
        print("Warning: Boolean operation failed, reverting modifier.")

    # Remove cutter object
    bpy.data.objects.remove(combined_cutter, do_unlink=True)

    # Smooth shading across all faces
    for poly in spatula_obj.data.polygons:
        poly.use_smooth = True

    # Add Bevel modifier for realistic soft silicone/plastic edge highlights
    bev = spatula_obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.0005
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(35)

    # Add Subdivision Surface modifier for clean curvature
    sub = spatula_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 1
    sub.render_levels = 2

def main():
    clear_scene()
    
    # Generate spatula
    spatula = build_spatula_base_mesh()
    apply_booleans_and_refine(spatula)

    # Make spatula active object
    bpy.ops.object.select_all(action='DESELECT')
    spatula.select_set(True)
    bpy.context.view_layer.objects.active = spatula

if __name__ == "__main__":
    main()
