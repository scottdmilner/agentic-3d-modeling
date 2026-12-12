import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

def add_subdivided_box(bm, center, size):
    hx, hy, hz = size.x * 0.5, size.y * 0.5, size.z * 0.5
    v0 = bm.verts.new((center.x - hx, center.y - hy, center.z - hz))
    v1 = bm.verts.new((center.x - hx, center.y - hy, center.z + hz))
    v2 = bm.verts.new((center.x - hx, center.y + hy, center.z - hz))
    v3 = bm.verts.new((center.x - hx, center.y + hy, center.z + hz))
    v4 = bm.verts.new((center.x + hx, center.y - hy, center.z - hz))
    v5 = bm.verts.new((center.x + hx, center.y - hy, center.z + hz))
    v6 = bm.verts.new((center.x + hx, center.y + hy, center.z - hz))
    v7 = bm.verts.new((center.x + hx, center.y + hy, center.z + hz))
    
    bm.faces.new((v0, v1, v3, v2))
    bm.faces.new((v4, v6, v7, v5))
    bm.faces.new((v0, v4, v5, v1))
    bm.faces.new((v2, v3, v7, v6))
    bm.faces.new((v0, v2, v6, v4))
    bm.faces.new((v1, v5, v7, v3))

def build_ring(bm, center, rx, rz, tilt=0.0, segments=14, scale_bottom=1.0, width_top=1.0):
    ring = []
    cos_t = math.cos(tilt)
    sin_t = math.sin(tilt)
    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        
        cur_rx = rx * (width_top if sin_a > 0 else 1.0)
        cur_rz = rz * (scale_bottom if sin_a < 0 else 1.0)
        
        dx = cos_a * cur_rx
        dz_raw = sin_a * cur_rz
        
        dy = -dz_raw * sin_t
        dz = dz_raw * cos_t
        
        v = bm.verts.new((center.x + dx, center.y + dy, center.z + dz))
        ring.append(v)
    return ring

def skin_rings(bm, rings, cap_start=True, cap_end=True):
    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i + 1]
        n = len(r1)
        for j in range(n):
            j_next = (j + 1) % n
            bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))
    if cap_start and len(rings) > 0:
        bm.faces.new(reversed(rings[0]))
    if cap_end and len(rings) > 0:
        bm.faces.new(rings[-1])

def add_claw(bm, start_pos, direction=Vector((0, 1, -0.4))):
    dir_norm = direction.normalized()
    p1 = start_pos
    p2 = start_pos + dir_norm * 0.025
    p3 = start_pos + dir_norm * 0.045 + Vector((0, 0, -0.015))
    
    r1 = [bm.verts.new(p1 + Vector((dx, 0, dz))) for dx, dz in [(-0.007, -0.007), (-0.007, 0.007), (0.007, 0.007), (0.007, -0.007)]]
    r2 = [bm.verts.new(p2 + Vector((dx, 0, dz))) for dx, dz in [(-0.004, -0.004), (-0.004, 0.004), (0.004, 0.004), (0.004, -0.004)]]
    r3 = [bm.verts.new(p3 + Vector((dx, 0, dz))) for dx, dz in [(-0.001, -0.001), (-0.001, 0.001), (0.001, 0.001), (0.001, -0.001)]]
    
    skin_rings(bm, [r1, r2, r3], cap_start=True, cap_end=True)

def add_ear(bm, side=1.0):
    # Enlarge, shape into forward-facing rounded tiger ears with inner concavity
    s = side
    r0 = [
        bm.verts.new((s * 0.08, 0.82, 0.70)),
        bm.verts.new((s * 0.18, 0.80, 0.69)),
        bm.verts.new((s * 0.17, 0.72, 0.68)),
        bm.verts.new((s * 0.07, 0.74, 0.69)),
    ]
    r1 = [
        bm.verts.new((s * 0.09, 0.81, 0.77)),
        bm.verts.new((s * 0.20, 0.79, 0.76)),
        bm.verts.new((s * 0.18, 0.70, 0.75)),
        bm.verts.new((s * 0.08, 0.72, 0.76)),
    ]
    r2 = [
        bm.verts.new((s * 0.10, 0.79, 0.84)),
        bm.verts.new((s * 0.18, 0.77, 0.83)),
        bm.verts.new((s * 0.16, 0.71, 0.82)),
        bm.verts.new((s * 0.09, 0.73, 0.83)),
    ]
    r3 = [
        bm.verts.new((s * 0.12, 0.77, 0.88)),
        bm.verts.new((s * 0.15, 0.76, 0.88)),
        bm.verts.new((s * 0.14, 0.73, 0.87)),
        bm.verts.new((s * 0.11, 0.74, 0.87)),
    ]
    skin_rings(bm, [r0, r1, r2, r3], cap_start=True, cap_end=True)
    
    # Recessed inner ear cavity for forward concavity depth
    add_subdivided_box(bm, Vector((s * 0.135, 0.76, 0.77)), Vector((0.06, 0.04, 0.10)))

def build_leg(bm, joint_data):
    rings = []
    seg_count = 12
    for center, rx, ry in joint_data:
        ring = []
        for i in range(seg_count):
            angle = 2.0 * math.pi * i / seg_count
            dx = math.cos(angle) * rx
            dy = math.sin(angle) * ry
            v = bm.verts.new((center.x + dx, center.y + dy, center.z))
            ring.append(v)
        rings.append(ring)
    skin_rings(bm, rings, cap_start=True, cap_end=False)
    return joint_data[-1][0]

def build_paw_and_claws(bm, paw_pos, is_front=True):
    add_subdivided_box(bm, paw_pos + Vector((0, 0.01, 0.01)), Vector((0.15, 0.13, 0.05)))
    
    toe_offsets = [
        Vector((-0.052, 0.055, -0.005)),
        Vector((-0.018, 0.075, -0.005)),
        Vector((0.018, 0.075, -0.005)),
        Vector((0.052, 0.055, -0.005)),
    ]
    
    for offset in toe_offsets:
        toe_center = paw_pos + offset
        add_subdivided_box(bm, toe_center, Vector((0.045, 0.055, 0.04)))
        claw_start = toe_center + Vector((0, 0.025, 0.0))
        add_claw(bm, claw_start, Vector((0, 1.0, -0.4)))

def build_tiger():
    clear_scene()
    bm = bmesh.new()

    # 1. Main Torso, Muscular Neck, Head Contour & Tail
    spine_rings_def = [
        # Blunt tiger nose tip
        (Vector((0.0, 1.10, 0.58)), 0.10, 0.09, 0.00),
        # Snout bridge & upper jaw
        (Vector((0.0, 1.00, 0.61)), 0.14, 0.11, -0.05),
        # Orbital brow & forehead region
        (Vector((0.0, 0.88, 0.66)), 0.20, 0.16, -0.10),
        # Broad feline cranium
        (Vector((0.0, 0.78, 0.68)), 0.22, 0.18, -0.15),
        # Powerful, muscular neck
        (Vector((0.0, 0.68, 0.66)), 0.22, 0.20, -0.20),
        (Vector((0.0, 0.54, 0.63)), 0.23, 0.22, -0.10),
        (Vector((0.0, 0.40, 0.63)), 0.26, 0.25, 0.00),
        (Vector((0.0, 0.25, 0.66)), 0.28, 0.27, 0.05),
        (Vector((0.0, 0.00, 0.61)), 0.27, 0.27, 0.10),
        (Vector((0.0, -0.25, 0.58)), 0.24, 0.24, 0.10),
        (Vector((0.0, -0.50, 0.58)), 0.23, 0.23, 0.00),
        (Vector((0.0, -0.70, 0.59)), 0.25, 0.24, -0.10),
        (Vector((0.0, -0.87, 0.53)), 0.13, 0.13, -0.20),
        (Vector((0.0, -1.07, 0.40)), 0.06, 0.06, -0.35),
        (Vector((0.0, -1.27, 0.26)), 0.045, 0.045, -0.15),
        (Vector((0.0, -1.47, 0.24)), 0.035, 0.035, 0.25),
        (Vector((0.0, -1.62, 0.35)), 0.025, 0.025, 0.60),
    ]

    all_spine_rings = []
    for center, rx, rz, tilt in spine_rings_def:
        ring = build_ring(bm, center, rx, rz, tilt, segments=14)
        all_spine_rings.append(ring)

    skin_rings(bm, all_spine_rings, cap_start=True, cap_end=True)

    # 2. Detailed Feline Head & Facial Geometry
    # Distinct upper snout / muzzle block
    add_subdivided_box(bm, Vector((0.0, 1.05, 0.58)), Vector((0.18, 0.15, 0.11)))
    # Nose pad tip
    add_subdivided_box(bm, Vector((0.0, 1.12, 0.61)), Vector((0.08, 0.05, 0.04)))
    # Left & right rounded whisker pads (muzzle flares)
    add_subdivided_box(bm, Vector((0.07, 1.06, 0.56)), Vector((0.08, 0.10, 0.08)))
    add_subdivided_box(bm, Vector((-0.07, 1.06, 0.56)), Vector((0.08, 0.10, 0.08)))
    # Defined lower jaw & chin
    add_subdivided_box(bm, Vector((0.0, 1.01, 0.50)), Vector((0.14, 0.14, 0.07)))

    # Orbital brow ridges (eye sockets)
    add_subdivided_box(bm, Vector((0.09, 0.93, 0.67)), Vector((0.08, 0.10, 0.05)))
    add_subdivided_box(bm, Vector((-0.09, 0.93, 0.67)), Vector((0.08, 0.10, 0.05)))
    # Eye bulges in sockets
    add_subdivided_box(bm, Vector((0.105, 0.94, 0.625)), Vector((0.05, 0.05, 0.05)))
    add_subdivided_box(bm, Vector((-0.105, 0.94, 0.625)), Vector((0.05, 0.05, 0.05)))

    # Zygomatic arches & cheek masses / jawline muscle
    add_subdivided_box(bm, Vector((0.17, 0.91, 0.61)), Vector((0.08, 0.12, 0.09)))
    add_subdivided_box(bm, Vector((-0.17, 0.91, 0.61)), Vector((0.08, 0.12, 0.09)))
    add_subdivided_box(bm, Vector((0.19, 0.82, 0.58)), Vector((0.09, 0.14, 0.12)))
    add_subdivided_box(bm, Vector((-0.19, 0.82, 0.58)), Vector((0.09, 0.14, 0.12)))

    # Rounded forward-facing tiger ears
    add_ear(bm, side=1.0)
    add_ear(bm, side=-1.0)

    # 3. Broadened Shoulder & Hip Muscular Attachments
    # Powerful scapula / shoulder blade masses
    add_subdivided_box(bm, Vector((0.20, 0.35, 0.58)), Vector((0.15, 0.28, 0.22)))
    add_subdivided_box(bm, Vector((-0.20, 0.35, 0.58)), Vector((0.15, 0.28, 0.22)))
    # Broad chest / pectoral mass between shoulders
    add_subdivided_box(bm, Vector((0.0, 0.36, 0.46)), Vector((0.26, 0.22, 0.16)))

    # Broadened hip and thigh muscle masses
    add_subdivided_box(bm, Vector((0.19, -0.58, 0.56)), Vector((0.15, 0.30, 0.22)))
    add_subdivided_box(bm, Vector((-0.19, -0.58, 0.56)), Vector((0.15, 0.30, 0.22)))
    add_subdivided_box(bm, Vector((0.0, -0.62, 0.52)), Vector((0.24, 0.20, 0.16)))

    # 4. Muscular Quadruped Legs (Thickened upper joints & seamless transitions)
    front_leg_left = [
        (Vector((0.20, 0.36, 0.58)), 0.15, 0.16),
        (Vector((0.23, 0.37, 0.47)), 0.12, 0.13),
        (Vector((0.23, 0.30, 0.35)), 0.095, 0.10),
        (Vector((0.23, 0.34, 0.23)), 0.085, 0.09),
        (Vector((0.23, 0.39, 0.12)), 0.07, 0.07),
        (Vector((0.23, 0.42, 0.06)), 0.065, 0.065),
        (Vector((0.23, 0.45, 0.02)), 0.08, 0.08),
    ]

    front_leg_right = [
        (Vector((-0.20, 0.36, 0.58)), 0.15, 0.16),
        (Vector((-0.23, 0.37, 0.47)), 0.12, 0.13),
        (Vector((-0.23, 0.30, 0.35)), 0.095, 0.10),
        (Vector((-0.23, 0.34, 0.23)), 0.085, 0.09),
        (Vector((-0.23, 0.39, 0.12)), 0.07, 0.07),
        (Vector((-0.23, 0.42, 0.06)), 0.065, 0.065),
        (Vector((-0.23, 0.45, 0.02)), 0.08, 0.08),
    ]

    rear_leg_left = [
        (Vector((0.19, -0.60, 0.56)), 0.16, 0.17),
        (Vector((0.23, -0.52, 0.46)), 0.13, 0.14),
        (Vector((0.24, -0.38, 0.35)), 0.105, 0.11),
        (Vector((0.23, -0.48, 0.25)), 0.085, 0.09),
        (Vector((0.22, -0.57, 0.17)), 0.07, 0.07),
        (Vector((0.22, -0.50, 0.07)), 0.065, 0.065),
        (Vector((0.22, -0.45, 0.02)), 0.08, 0.08),
    ]

    rear_leg_right = [
        (Vector((-0.19, -0.60, 0.56)), 0.16, 0.17),
        (Vector((-0.23, -0.52, 0.46)), 0.13, 0.14),
        (Vector((-0.24, -0.38, 0.35)), 0.105, 0.11),
        (Vector((-0.23, -0.48, 0.25)), 0.085, 0.09),
        (Vector((-0.22, -0.57, 0.17)), 0.07, 0.07),
        (Vector((-0.22, -0.50, 0.07)), 0.065, 0.065),
        (Vector((-0.22, -0.45, 0.02)), 0.08, 0.08),
    ]

    for leg_def, is_front in [(front_leg_left, True), (front_leg_right, True), (rear_leg_left, False), (rear_leg_right, False)]:
        paw_center = build_leg(bm, leg_def)
        build_paw_and_claws(bm, paw_center, is_front=is_front)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("TigerMesh")
    bm.to_mesh(mesh)
    bm.free()

    tiger_obj = bpy.data.objects.new("Tiger", mesh)
    bpy.context.collection.objects.link(tiger_obj)
    bpy.context.view_layer.objects.active = tiger_obj
    tiger_obj.select_set(True)

    for poly in mesh.polygons:
        poly.use_smooth = True

    subsurf = tiger_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

if __name__ == "__main__":
    build_tiger()
