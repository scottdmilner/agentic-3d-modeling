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

def add_ear(bm, side):
    x = 0.15 * side
    r0 = [
        bm.verts.new((x - 0.04*side, 0.88, 0.71)),
        bm.verts.new((x + 0.05*side, 0.86, 0.70)),
        bm.verts.new((x + 0.04*side, 0.93, 0.70)),
        bm.verts.new((x - 0.04*side, 0.92, 0.71)),
    ]
    r1 = [
        bm.verts.new((x - 0.045*side, 0.87, 0.78)),
        bm.verts.new((x + 0.055*side, 0.85, 0.77)),
        bm.verts.new((x + 0.035*side, 0.91, 0.77)),
        bm.verts.new((x - 0.035*side, 0.90, 0.78)),
    ]
    r2 = [
        bm.verts.new((x + 0.01*side, 0.86, 0.84)),
        bm.verts.new((x + 0.02*side, 0.86, 0.84)),
        bm.verts.new((x + 0.02*side, 0.88, 0.83)),
        bm.verts.new((x + 0.01*side, 0.88, 0.83)),
    ]
    skin_rings(bm, [r0, r1, r2], cap_start=True, cap_end=True)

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

    # 1. Main Torso, Short Broad Head & Tail Spine Structure
    spine_rings_def = [
        # Broad, blunt tiger muzzle tip (shortened longitudinal projection)
        (Vector((0.0, 1.10, 0.58)), 0.11, 0.10, 0.05),
        # Muzzle bridge & jaw base
        (Vector((0.0, 1.02, 0.61)), 0.15, 0.13, 0.00),
        # Broad feline cheeks and head center
        (Vector((0.0, 0.92, 0.65)), 0.23, 0.18, -0.10),
        # Back of head / cranium
        (Vector((0.0, 0.82, 0.67)), 0.22, 0.18, -0.15),
        # Powerful, muscular neck
        (Vector((0.0, 0.70, 0.65)), 0.19, 0.17, -0.20),
        (Vector((0.0, 0.58, 0.62)), 0.18, 0.17, -0.10),
        (Vector((0.0, 0.44, 0.62)), 0.21, 0.21, 0.00),
        (Vector((0.0, 0.30, 0.65)), 0.25, 0.25, 0.05),
        (Vector((0.0, 0.05, 0.60)), 0.26, 0.26, 0.10),
        (Vector((0.0, -0.22, 0.57)), 0.22, 0.23, 0.10),
        (Vector((0.0, -0.45, 0.57)), 0.20, 0.21, 0.00),
        (Vector((0.0, -0.68, 0.58)), 0.23, 0.22, -0.10),
        (Vector((0.0, -0.85, 0.53)), 0.12, 0.12, -0.20),
        (Vector((0.0, -1.05, 0.40)), 0.06, 0.06, -0.35),
        (Vector((0.0, -1.25, 0.26)), 0.045, 0.045, -0.15),
        (Vector((0.0, -1.45, 0.24)), 0.035, 0.035, 0.25),
        (Vector((0.0, -1.60, 0.35)), 0.025, 0.025, 0.60),
    ]

    all_spine_rings = []
    for center, rx, rz, tilt in spine_rings_def:
        ring = build_ring(bm, center, rx, rz, tilt, segments=14)
        all_spine_rings.append(ring)

    skin_rings(bm, all_spine_rings, cap_start=True, cap_end=True)

    # 2. Facial Features & Broad Feline Head Sculpting
    # Muzzle / whisker pads (wide and rounded)
    add_subdivided_box(bm, Vector((0.08, 1.04, 0.56)), Vector((0.08, 0.10, 0.08)))
    add_subdivided_box(bm, Vector((-0.08, 1.04, 0.56)), Vector((0.08, 0.10, 0.08)))
    # Lower jaw mass
    add_subdivided_box(bm, Vector((0.0, 1.01, 0.51)), Vector((0.14, 0.12, 0.07)))
    # Nose pad tip
    add_subdivided_box(bm, Vector((0.0, 1.105, 0.585)), Vector((0.06, 0.04, 0.04)))

    # Forehead / brow ridge
    add_subdivided_box(bm, Vector((0.0, 0.94, 0.68)), Vector((0.16, 0.12, 0.06)))

    # Broad side cheek muscle / ruff masses
    add_subdivided_box(bm, Vector((0.17, 0.90, 0.60)), Vector((0.08, 0.12, 0.10)))
    add_subdivided_box(bm, Vector((-0.17, 0.90, 0.60)), Vector((0.08, 0.12, 0.10)))

    add_ear(bm, side=1.0)
    add_ear(bm, side=-1.0)

    # 3. Shoulder & Hip Anatomical Muscle Transitions
    # Shoulder blade masses (connect upper front legs to chest smoothly)
    add_subdivided_box(bm, Vector((0.17, 0.35, 0.57)), Vector((0.10, 0.20, 0.16)))
    add_subdivided_box(bm, Vector((-0.17, 0.35, 0.57)), Vector((0.10, 0.20, 0.16)))

    # Haunch / flank muscle masses (connect upper rear legs to torso smoothly)
    add_subdivided_box(bm, Vector((0.16, -0.58, 0.56)), Vector((0.11, 0.22, 0.16)))
    add_subdivided_box(bm, Vector((-0.16, -0.58, 0.56)), Vector((0.11, 0.22, 0.16)))

    # 4. Muscular Quadruped Legs (Smoothed gradients & joints)
    front_leg_left = [
        (Vector((0.18, 0.36, 0.58)), 0.12, 0.13),
        (Vector((0.22, 0.37, 0.47)), 0.10, 0.11),
        (Vector((0.22, 0.30, 0.35)), 0.08, 0.085),
        (Vector((0.22, 0.34, 0.23)), 0.075, 0.08),
        (Vector((0.22, 0.39, 0.12)), 0.065, 0.065),
        (Vector((0.22, 0.42, 0.06)), 0.06, 0.06),
        (Vector((0.22, 0.45, 0.02)), 0.075, 0.075),
    ]

    front_leg_right = [
        (Vector((-0.18, 0.36, 0.58)), 0.12, 0.13),
        (Vector((-0.22, 0.37, 0.47)), 0.10, 0.11),
        (Vector((-0.22, 0.30, 0.35)), 0.08, 0.085),
        (Vector((-0.22, 0.34, 0.23)), 0.075, 0.08),
        (Vector((-0.22, 0.39, 0.12)), 0.065, 0.065),
        (Vector((-0.22, 0.42, 0.06)), 0.06, 0.06),
        (Vector((-0.22, 0.45, 0.02)), 0.075, 0.075),
    ]

    rear_leg_left = [
        (Vector((0.17, -0.60, 0.56)), 0.13, 0.14),
        (Vector((0.22, -0.52, 0.46)), 0.11, 0.12),
        (Vector((0.23, -0.38, 0.35)), 0.09, 0.09),
        (Vector((0.22, -0.48, 0.25)), 0.075, 0.08),
        (Vector((0.21, -0.57, 0.17)), 0.065, 0.065),
        (Vector((0.21, -0.50, 0.07)), 0.06, 0.06),
        (Vector((0.21, -0.45, 0.02)), 0.075, 0.075),
    ]

    rear_leg_right = [
        (Vector((-0.17, -0.60, 0.56)), 0.13, 0.14),
        (Vector((-0.22, -0.52, 0.46)), 0.11, 0.12),
        (Vector((-0.23, -0.38, 0.35)), 0.09, 0.09),
        (Vector((-0.22, -0.48, 0.25)), 0.075, 0.08),
        (Vector((-0.21, -0.57, 0.17)), 0.065, 0.065),
        (Vector((-0.21, -0.50, 0.07)), 0.06, 0.06),
        (Vector((-0.21, -0.45, 0.02)), 0.075, 0.075),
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
