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

def set_safe_attr(obj, attr, value):
    if hasattr(obj, attr):
        try:
            setattr(obj, attr, value)
        except Exception:
            pass

def create_custom_ring(bm, center, scale_x, scale_z, tilt_angle=0.0, top_fatness=1.0, bottom_fatness=1.0, segments=14):
    ring = []
    cos_t = math.cos(tilt_angle)
    sin_t = math.sin(tilt_angle)
    
    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        
        rx = scale_x * cos_a
        if sin_a > 0:
            rz = scale_z * sin_a * top_fatness
        else:
            rz = scale_z * sin_a * bottom_fatness
            
        dy = -rz * sin_t
        dz = rz * cos_t
        dx = rx
        
        v = bm.verts.new((center.x + dx, center.y + dy, center.z + dz))
        ring.append(v)
    return ring

def connect_rings(bm, ring1, ring2):
    seg = len(ring1)
    for i in range(seg):
        i_next = (i + 1) % seg
        bm.faces.new((ring1[i], ring1[i_next], ring2[i_next], ring2[i]))

def add_uv_sphere(bm, center, radius, scale=(1.0, 1.0, 1.0), rot=None):
    res = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=12, radius=radius)
    verts = res['verts']
    for v in verts:
        v.co.x *= scale[0]
        v.co.y *= scale[1]
        v.co.z *= scale[2]
        if rot:
            v.co = rot @ v.co
        v.co += center
    return verts

def add_claw(bm, toe_center):
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.010, radius2=0.001, depth=0.040)
    verts = res['verts']
    rot = Euler((math.radians(75), 0, 0)).to_matrix()
    claw_offset = Vector((0.0, 0.024, -0.008))
    for v in verts:
        v.co = rot @ v.co
        progress = (v.co.y + 0.020) / 0.040
        v.co.z -= progress * progress * 0.015
        v.co += toe_center + claw_offset
    return verts

def add_feline_paw(bm, center):
    add_uv_sphere(bm, center, radius=0.075, scale=(1.1, 1.25, 0.65))
    toe_offsets = [
        Vector((-0.050, 0.055, -0.015)),
        Vector((-0.018, 0.075, -0.012)),
        Vector(( 0.018, 0.075, -0.012)),
        Vector(( 0.050, 0.055, -0.015)),
    ]
    for t_off in toe_offsets:
        toe_center = center + t_off
        add_uv_sphere(bm, toe_center, radius=0.035, scale=(0.95, 1.15, 0.65))
        add_claw(bm, toe_center)

def add_tiger_ear(bm, side_sign=1.0):
    base_center = Vector((0.18 * side_sign, 0.58, 0.78))
    ear_def = [
        (base_center, 0.09, 0.06, math.radians(-10)),
        (base_center + Vector((0.02 * side_sign, -0.01, 0.06)), 0.075, 0.05, math.radians(-5)),
        (base_center + Vector((0.04 * side_sign, -0.02, 0.12)), 0.055, 0.035, math.radians(5)),
        (base_center + Vector((0.05 * side_sign, -0.03, 0.17)), 0.035, 0.02, math.radians(15)),
        (base_center + Vector((0.06 * side_sign, -0.04, 0.21)), 0.015, 0.01, math.radians(25)),
    ]
    prev_r = None
    for c, rx, rz, tilt in ear_def:
        r = create_custom_ring(bm, c, rx, rz, tilt_angle=tilt, segments=12)
        if prev_r:
            connect_rings(bm, prev_r, r)
        else:
            bm.faces.new(r)
        prev_r = r
    if prev_r:
        bm.faces.new(reversed(prev_r))

def build_dense_leg(bm, joint_points, radii_list):
    # Interpolate additional cross-sections along the leg length to avoid smooth hairless gaps
    interpolated_centers = []
    interpolated_radii = []
    
    n_pts = len(joint_points)
    subdivs = 2
    for i in range(n_pts - 1):
        p0, p1 = joint_points[i], joint_points[i+1]
        r0, r1 = radii_list[i], radii_list[i+1]
        for s in range(subdivs):
            t = s / float(subdivs)
            p = p0.lerp(p1, t)
            r = r0 * (1.0 - t) + r1 * t
            interpolated_centers.append(p)
            interpolated_radii.append(r)
    interpolated_centers.append(joint_points[-1])
    interpolated_radii.append(radii_list[-1])

    prev_r = None
    for c, r in zip(interpolated_centers, interpolated_radii):
        ring = create_custom_ring(bm, c, r, r * 0.95, tilt_angle=0.0, segments=12)
        if prev_r:
            connect_rings(bm, prev_r, ring)
        else:
            bm.faces.new(ring)
        prev_r = ring
    if prev_r:
        bm.faces.new(reversed(prev_r))

def build_tiger():
    clear_scene()
    bm = bmesh.new()

    # 1. Main Body & Tail Spine Loft
    spine_rings_def = [
        # Broad Nose tip / Snout front
        (Vector((0.0, 1.15, 0.60)), 0.11, 0.09, 0.05, 1.1, 1.0),
        # Front Muzzle Box
        (Vector((0.0, 1.05, 0.62)), 0.15, 0.11, 0.00, 1.2, 0.9),
        # Whisker Pads / Muzzle Base
        (Vector((0.0, 0.94, 0.64)), 0.19, 0.14, 0.00, 1.3, 0.95),
        # Snout Bridge & Brow transition
        (Vector((0.0, 0.82, 0.68)), 0.22, 0.17, -0.05, 1.2, 1.0),
        # Zygomatic Arches / Cheekbones & Orbit region
        (Vector((0.0, 0.70, 0.72)), 0.26, 0.20, -0.10, 1.15, 1.1),
        # Round Cranium / Skull
        (Vector((0.0, 0.56, 0.74)), 0.25, 0.21, -0.12, 1.15, 1.0),
        # Heavy Muscular Nape / Upper Neck
        (Vector((0.0, 0.44, 0.68)), 0.23, 0.23, -0.05, 1.2, 1.1),
        # Neck Base
        (Vector((0.0, 0.32, 0.65)), 0.25, 0.26, 0.00, 1.25, 1.1),
        # Withers Hump & Heavy Shoulders
        (Vector((0.0, 0.15, 0.67)), 0.29, 0.30, 0.05, 1.3, 1.05),
        # Deep Ribcage & Chest
        (Vector((0.0, -0.10, 0.61)), 0.29, 0.31, 0.10, 1.1, 1.2),
        # Mid Body Torso
        (Vector((0.0, -0.32, 0.57)), 0.26, 0.28, 0.08, 1.05, 1.1),
        # Flank & Tuck-up
        (Vector((0.0, -0.52, 0.57)), 0.23, 0.24, 0.00, 1.0, 0.95),
        # Muscular Pelvis / Broad Hips
        (Vector((0.0, -0.72, 0.58)), 0.26, 0.26, -0.10, 1.2, 1.0),
        # Croup / Muscular Rump
        (Vector((0.0, -0.90, 0.55)), 0.20, 0.20, -0.20, 1.1, 1.0),
        
        # Extended Long Feline Tail (S-curve)
        (Vector((0.0, -1.05, 0.48)), 0.085, 0.085, -0.30, 1.0, 1.0),
        (Vector((0.0, -1.22, 0.38)), 0.075, 0.075, -0.25, 1.0, 1.0),
        (Vector((0.0, -1.42, 0.28)), 0.065, 0.065, -0.15, 1.0, 1.0),
        (Vector((0.0, -1.64, 0.20)), 0.055, 0.055, 0.00, 1.0, 1.0),
        (Vector((0.0, -1.86, 0.18)), 0.050, 0.050, 0.20, 1.0, 1.0),
        (Vector((0.0, -2.06, 0.22)), 0.045, 0.045, 0.40, 1.0, 1.0),
        (Vector((0.0, -2.22, 0.32)), 0.040, 0.040, 0.65, 1.0, 1.0),
        (Vector((0.0, -2.32, 0.44)), 0.032, 0.032, 0.85, 1.0, 1.0),
    ]

    segments_count = 14
    prev_ring = None
    all_body_rings = []

    for center, rx, rz, tilt, top_f, bot_f in spine_rings_def:
        ring = create_custom_ring(bm, center, rx, rz, tilt_angle=tilt, top_fatness=top_f, bottom_fatness=bot_f, segments=segments_count)
        all_body_rings.append(ring)
        if prev_ring:
            connect_rings(bm, prev_ring, ring)
        prev_ring = ring

    bm.faces.new(all_body_rings[0])
    bm.faces.new(reversed(all_body_rings[-1]))

    # 2. Lower Jaw / Chin Definition
    chin_ring1 = create_custom_ring(bm, Vector((0.0, 1.04, 0.52)), 0.11, 0.06, segments=10)
    chin_ring2 = create_custom_ring(bm, Vector((0.0, 0.84, 0.54)), 0.16, 0.09, segments=10)
    connect_rings(bm, chin_ring1, chin_ring2)
    bm.faces.new(chin_ring1)
    bm.faces.new(reversed(chin_ring2))

    # 3. Feline Ears (Left & Right)
    add_tiger_ear(bm, side_sign=1.0)
    add_tiger_ear(bm, side_sign=-1.0)

    # 4. Facial Features: Eye Bulges, Brow Ridges & Leather Nose Pad
    for side in [1.0, -1.0]:
        # Eye sphere protruding on cranial surface
        add_uv_sphere(bm, Vector((0.15 * side, 0.84, 0.72)), radius=0.042)
        # Brow Ridge arc framing eye socket
        add_uv_sphere(bm, Vector((0.15 * side, 0.85, 0.75)), radius=0.045, scale=(1.2, 0.8, 0.6))
        # Cheek pad / Whisker bulge
        add_uv_sphere(bm, Vector((0.16 * side, 0.96, 0.61)), radius=0.055, scale=(1.1, 1.2, 0.7))

    # Dark Leather Nose Pad at muzzle tip
    add_uv_sphere(bm, Vector((0.0, 1.16, 0.64)), radius=0.045, scale=(1.3, 0.7, 0.7))

    # 5. Continuous Muscular Quadruped Legs & Paws
    # Extended joint paths with dense intermediate rings to prevent hair gaps
    front_leg_left_pts = [
        Vector((0.24, 0.30, 0.62)),
        Vector((0.27, 0.28, 0.52)),
        Vector((0.28, 0.23, 0.42)),
        Vector((0.27, 0.20, 0.34)),
        Vector((0.26, 0.21, 0.26)),
        Vector((0.25, 0.23, 0.18)),
        Vector((0.24, 0.25, 0.12)),
        Vector((0.24, 0.27, 0.06)),
    ]
    front_leg_radii = [0.17, 0.155, 0.14, 0.12, 0.105, 0.095, 0.085, 0.08]

    front_leg_right_pts = [Vector((-p.x, p.y, p.z)) for p in front_leg_left_pts]

    rear_leg_left_pts = [
        Vector((0.24, -0.66, 0.58)),
        Vector((0.27, -0.58, 0.48)),
        Vector((0.29, -0.42, 0.38)),
        Vector((0.27, -0.48, 0.28)),
        Vector((0.25, -0.58, 0.18)),
        Vector((0.24, -0.56, 0.12)),
        Vector((0.23, -0.54, 0.06)),
    ]
    rear_leg_radii = [0.20, 0.18, 0.15, 0.125, 0.105, 0.09, 0.08]

    rear_leg_right_pts = [Vector((-p.x, p.y, p.z)) for p in rear_leg_left_pts]

    legs_config = [
        (front_leg_left_pts, front_leg_radii, Vector((0.24, 0.28, 0.04))),
        (front_leg_right_pts, front_leg_radii, Vector((-0.24, 0.28, 0.04))),
        (rear_leg_left_pts, rear_leg_radii, Vector((0.23, -0.53, 0.04))),
        (rear_leg_right_pts, rear_leg_radii, Vector((-0.23, -0.53, 0.04))),
    ]

    for pts, radii, paw_pos in legs_config:
        build_dense_leg(bm, pts, radii)
        add_feline_paw(bm, paw_pos)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Convert BMesh to Mesh Object
    mesh = bpy.data.meshes.new("TigerMesh")
    bm.to_mesh(mesh)
    bm.free()

    tiger_obj = bpy.data.objects.new("Tiger", mesh)
    bpy.context.collection.objects.link(tiger_obj)
    bpy.context.view_layer.objects.active = tiger_obj
    tiger_obj.select_set(True)

    # Smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision Surface Modifier for smooth organic muscle flow
    subsurf = tiger_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Continuous Particle Hair Fur System covering entire mesh including full leg lengths
    fur_mod = tiger_obj.modifiers.new(name="TigerFur", type='PARTICLE_SYSTEM')
    if tiger_obj.particle_systems:
        psys = tiger_obj.particle_systems[-1]
        pset = psys.settings
        set_safe_attr(pset, 'type', 'HAIR')
        set_safe_attr(pset, 'count', 16000)
        set_safe_attr(pset, 'hair_step', 5)
        set_safe_attr(pset, 'hair_length', 0.038)
        set_safe_attr(pset, 'use_even_distribution', True)
        set_safe_attr(pset, 'child_type', 'INTERPOLATED')
        set_safe_attr(pset, 'rendered_child_count', 15)
        set_safe_attr(pset, 'display_child_count', 5)
        set_safe_attr(pset, 'child_nbr', 5)
        set_safe_attr(pset, 'clump_factor', 0.15)
        set_safe_attr(pset, 'clump_shape', 0.4)
        set_safe_attr(pset, 'rough_uniform', 0.012)
        set_safe_attr(pset, 'rough_endpoint', 0.018)
        set_safe_attr(pset, 'rough_random', 0.008)

if __name__ == "__main__":
    build_tiger()
