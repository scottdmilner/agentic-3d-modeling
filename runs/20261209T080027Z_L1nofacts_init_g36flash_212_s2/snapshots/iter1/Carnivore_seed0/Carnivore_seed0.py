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
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.009, radius2=0.001, depth=0.038)
    verts = res['verts']
    rot = Euler((math.radians(75), 0, 0)).to_matrix()
    claw_offset = Vector((0.0, 0.024, -0.008))
    for v in verts:
        v.co = rot @ v.co
        progress = (v.co.y + 0.019) / 0.038
        v.co.z -= progress * progress * 0.014
        v.co += toe_center + claw_offset
    return verts

def add_feline_paw(bm, center):
    # Main paw pad / cushion
    add_uv_sphere(bm, center, radius=0.07, scale=(1.15, 1.35, 0.65))
    
    # 4 distinct rounded toe bumps with claws
    toe_offsets = [
        Vector((-0.048, 0.055, -0.015)),
        Vector((-0.018, 0.075, -0.012)),
        Vector(( 0.018, 0.075, -0.012)),
        Vector(( 0.048, 0.055, -0.015)),
    ]
    for t_off in toe_offsets:
        toe_center = center + t_off
        add_uv_sphere(bm, toe_center, radius=0.032, scale=(0.95, 1.15, 0.65))
        add_claw(bm, toe_center)

def add_tiger_ear(bm, side_sign=1.0):
    base_pos = Vector((0.14 * side_sign, 0.70, 0.75))
    ear_rings_def = [
        (base_pos, 0.065, 0.045, math.radians(-10)),
        (base_pos + Vector((0.03 * side_sign, -0.02, 0.07)), 0.055, 0.038, math.radians(-5)),
        (base_pos + Vector((0.05 * side_sign, -0.03, 0.13)), 0.032, 0.022, math.radians(10)),
        (base_pos + Vector((0.06 * side_sign, -0.04, 0.16)), 0.012, 0.008, math.radians(20)),
    ]
    prev_r = None
    for c, rx, rz, tilt in ear_rings_def:
        r = create_custom_ring(bm, c, rx, rz, tilt_angle=tilt, segments=10)
        if prev_r:
            connect_rings(bm, prev_r, r)
        prev_r = r
    if prev_r:
        bm.faces.new(reversed(prev_r))

def build_leg(bm, joint_centers, radii):
    prev_r = None
    for i, (center, rx, rz) in enumerate(zip(joint_centers, radii[::2], radii[1::2])):
        r = create_custom_ring(bm, center, rx, rz, tilt_angle=0.0, segments=12)
        if prev_r:
            connect_rings(bm, prev_r, r)
        else:
            bm.faces.new(r)
        prev_r = r
    if prev_r:
        bm.faces.new(reversed(prev_r))

def build_tiger():
    clear_scene()
    bm = bmesh.new()

    # 1. Main Spine Loft (Nose, Muzzle, Brow, Skull, Withers, Chest, Waist, Hips, Rump, Tail)
    spine_rings_def = [
        # Nose tip
        (Vector((0.0, 1.30, 0.60)), 0.05, 0.04, 0.10, 1.0, 1.0),
        # Front Muzzle
        (Vector((0.0, 1.22, 0.61)), 0.10, 0.08, 0.05, 1.1, 0.9),
        # Whisker Pads / Muzzle Base
        (Vector((0.0, 1.08, 0.63)), 0.14, 0.11, 0.00, 1.2, 0.9),
        # Snout Bridge
        (Vector((0.0, 0.96, 0.66)), 0.16, 0.13, -0.05, 1.1, 1.0),
        # Broad Cheekbones (Zygomatic Arch) & Eyes
        (Vector((0.0, 0.84, 0.69)), 0.20, 0.15, -0.10, 1.0, 1.1),
        # Skull / Cranium
        (Vector((0.0, 0.72, 0.72)), 0.18, 0.16, -0.15, 1.1, 1.0),
        # Back Head / Upper Neck
        (Vector((0.0, 0.58, 0.68)), 0.16, 0.16, -0.10, 1.1, 1.1),
        # Muscular Neck
        (Vector((0.0, 0.42, 0.64)), 0.19, 0.21, 0.00, 1.2, 1.1),
        # Withers Hump / Broad Shoulders
        (Vector((0.0, 0.22, 0.67)), 0.24, 0.26, 0.05, 1.3, 1.0),
        # Deep Ribcage & Chest
        (Vector((0.0, -0.05, 0.61)), 0.25, 0.27, 0.10, 1.0, 1.2),
        # Mid Body
        (Vector((0.0, -0.30, 0.57)), 0.22, 0.24, 0.10, 1.0, 1.1),
        # Tuck-up Waist / Flank
        (Vector((0.0, -0.52, 0.57)), 0.19, 0.21, 0.00, 1.0, 0.9),
        # Muscular Pelvis / Hips
        (Vector((0.0, -0.72, 0.58)), 0.22, 0.22, -0.10, 1.2, 1.0),
        # Rump / Croup
        (Vector((0.0, -0.90, 0.54)), 0.15, 0.16, -0.20, 1.1, 1.0),
        # Tail Base
        (Vector((0.0, -1.04, 0.46)), 0.07, 0.07, -0.30, 1.0, 1.0),
        # Tail Mid-1
        (Vector((0.0, -1.22, 0.32)), 0.055, 0.055, -0.20, 1.0, 1.0),
        # Tail Mid-2
        (Vector((0.0, -1.40, 0.22)), 0.045, 0.045, 0.10, 1.0, 1.0),
        # Tail Curve Up
        (Vector((0.0, -1.56, 0.24)), 0.038, 0.038, 0.40, 1.0, 1.0),
        # Tail Tip
        (Vector((0.0, -1.68, 0.34)), 0.025, 0.025, 0.70, 1.0, 1.0),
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
    chin_ring1 = create_custom_ring(bm, Vector((0.0, 1.12, 0.54)), 0.09, 0.06, segments=10)
    chin_ring2 = create_custom_ring(bm, Vector((0.0, 0.94, 0.56)), 0.12, 0.08, segments=10)
    connect_rings(bm, chin_ring1, chin_ring2)
    bm.faces.new(chin_ring1)
    bm.faces.new(reversed(chin_ring2))

    # 3. Feline Ears (Left & Right)
    add_tiger_ear(bm, side_sign=1.0)
    add_tiger_ear(bm, side_sign=-1.0)

    # 4. Facial Features: Eyes & Leather Nose Pad
    for side in [1.0, -1.0]:
        add_uv_sphere(bm, Vector((0.11 * side, 0.92, 0.68)), radius=0.032)
        # Brow Ridge
        add_uv_sphere(bm, Vector((0.10 * side, 0.95, 0.71)), radius=0.028, scale=(1.2, 1.0, 0.5))

    # Leather Nose Pad at snout tip
    add_uv_sphere(bm, Vector((0.0, 1.30, 0.61)), radius=0.035, scale=(1.3, 0.7, 0.8))

    # 5. Articulated Legs & Paws
    leg_definitions = [
        # Front Left Leg (Shoulder -> Elbow -> Forearm -> Wrist -> Paw)
        ([Vector((0.23, 0.32, 0.60)), Vector((0.25, 0.30, 0.48)), Vector((0.26, 0.18, 0.35)), Vector((0.24, 0.25, 0.22)), Vector((0.23, 0.30, 0.10))],
         [0.13, 0.14, 0.11, 0.11, 0.085, 0.085, 0.07, 0.07, 0.065, 0.065],
         Vector((0.23, 0.32, 0.04))),

        # Front Right Leg
        ([Vector((-0.23, 0.32, 0.60)), Vector((-0.25, 0.30, 0.48)), Vector((-0.26, 0.18, 0.35)), Vector((-0.24, 0.25, 0.22)), Vector((-0.23, 0.30, 0.10))],
         [0.13, 0.14, 0.11, 0.11, 0.085, 0.085, 0.07, 0.07, 0.065, 0.065],
         Vector((-0.23, 0.32, 0.04))),

        # Rear Left Leg (Hip -> Thigh -> Knee -> Hock -> Rear Pastern -> Paw)
        ([Vector((0.21, -0.68, 0.58)), Vector((0.24, -0.62, 0.48)), Vector((0.27, -0.42, 0.36)), Vector((0.23, -0.66, 0.20)), Vector((0.22, -0.60, 0.10))],
         [0.14, 0.15, 0.13, 0.13, 0.105, 0.105, 0.08, 0.08, 0.065, 0.065],
         Vector((0.22, -0.58, 0.04))),

        # Rear Right Leg
        ([Vector((-0.21, -0.68, 0.58)), Vector((-0.24, -0.62, 0.48)), Vector((-0.27, -0.42, 0.36)), Vector((-0.23, -0.66, 0.20)), Vector((-0.22, -0.60, 0.10))],
         [0.14, 0.15, 0.13, 0.13, 0.105, 0.105, 0.08, 0.08, 0.065, 0.065],
         Vector((-0.22, -0.58, 0.04))),
    ]

    for joints, radii, paw_pos in leg_definitions:
        build_leg(bm, joints, radii)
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

    # Subdivision Surface Modifier for organic muscle flow
    subsurf = tiger_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Particle Hair Fur System
    fur_mod = tiger_obj.modifiers.new(name="TigerFur", type='PARTICLE_SYSTEM')
    if tiger_obj.particle_systems:
        psys = tiger_obj.particle_systems[-1]
        pset = psys.settings
        set_safe_attr(pset, 'type', 'HAIR')
        set_safe_attr(pset, 'count', 8000)
        set_safe_attr(pset, 'hair_step', 5)
        set_safe_attr(pset, 'hair_length', 0.04)
        set_safe_attr(pset, 'child_type', 'INTERPOLATED')
        set_safe_attr(pset, 'rendered_child_count', 10)
        set_safe_attr(pset, 'display_child_count', 5)
        set_safe_attr(pset, 'child_nbr', 5)
        set_safe_attr(pset, 'clump_factor', 0.2)
        set_safe_attr(pset, 'clump_shape', 0.5)
        set_safe_attr(pset, 'rough_uniform', 0.015)
        set_safe_attr(pset, 'rough_endpoint', 0.02)
        set_safe_attr(pset, 'rough_random', 0.01)

if __name__ == "__main__":
    build_tiger()