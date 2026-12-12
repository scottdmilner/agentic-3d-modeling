import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

# Set random seed for consistent procedural generation
random.seed(42)

def clear_scene():
    """Remove default scene objects."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

def setup_materials():
    """Create natural muted green and brown materials for the fern."""
    materials = {}

    def make_mat(name, color, roughness, spec=0.2):
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nodes = mat.node_tree.nodes
        bsdf = nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = color
            bsdf.inputs["Roughness"].default_value = roughness
            if "Specular IOR Level" in bsdf.inputs:
                bsdf.inputs["Specular IOR Level"].default_value = spec
            elif "Specular" in bsdf.inputs:
                bsdf.inputs["Specular"].default_value = spec
            if "Subsurface Weight" in bsdf.inputs:
                bsdf.inputs["Subsurface Weight"].default_value = 0.15
                if "Subsurface Color" in bsdf.inputs:
                    bsdf.inputs["Subsurface Color"].default_value = color
        return mat

    # Natural muted green palette
    materials['dark_green']  = make_mat("Fern_DarkGreen",  (0.04, 0.13, 0.03, 1.0), 0.45)
    materials['mid_green']   = make_mat("Fern_MidGreen",   (0.07, 0.24, 0.05, 1.0), 0.38)
    materials['light_green'] = make_mat("Fern_LightGreen", (0.14, 0.38, 0.08, 1.0), 0.32)
    materials['brown_stem']  = make_mat("Fern_BrownBase",  (0.11, 0.07, 0.03, 1.0), 0.85)

    return materials

def add_frond_to_bmesh(
    bm,
    origin=Vector((0, 0, 0)),
    rotation_euler=Euler((0, 0, 0)),
    frond_length=0.9,
    arch_height=0.35,
    droop=0.35,
    max_pinna_len=0.18,
    num_pinnae=26,
    stipe_ratio=0.16,
    curve_twist=0.08,
    mat_index=0
):
    """Generates a complete single frond with curved rachis and subdivided pinnae/pinnules."""
    rot_m = rotation_euler.to_matrix().to_4x4()
    trans_m = Matrix.Translation(origin)
    transform = trans_m @ rot_m

    # 1. Sample backbone path curve
    num_samples = 40
    path_points = []
    
    for k in range(num_samples + 1):
        t = k / num_samples
        y = t * frond_length
        z = math.sin(t * math.pi * 0.65) * (frond_length * arch_height) - (t**2.2) * (frond_length * droop)
        x = math.sin(t * math.pi) * curve_twist * frond_length
        path_points.append(transform @ Vector((x, y, z)))

    # Compute coordinate frames (tangent, normal, binormal) along the rachis
    path_frames = []
    for k in range(num_samples + 1):
        if k < num_samples:
            tangent = (path_points[k+1] - path_points[k]).normalized()
        else:
            tangent = (path_points[k] - path_points[k-1]).normalized()

        up_ref = transform.to_3x3() @ Vector((0, 0, 1))
        if abs(tangent.dot(up_ref)) > 0.95:
            up_ref = transform.to_3x3() @ Vector((0, 1, 0))

        binormal = tangent.cross(up_ref).normalized()
        normal = binormal.cross(tangent).normalized()
        path_frames.append((path_points[k], tangent, normal, binormal))

    def get_frame(t):
        idx_f = t * num_samples
        idx = max(0, min(num_samples - 1, int(idx_f)))
        frac = idx_f - idx
        
        p0, t0, n0, b0 = path_frames[idx]
        p1, t1, n1, b1 = path_frames[idx+1]

        pos = p0.lerp(p1, frac)
        tang = t0.lerp(t1, frac).normalized()
        norm = n0.lerp(n1, frac).normalized()
        binorm = b0.lerp(b1, frac).normalized()
        return pos, tang, norm, binorm

    # 2. Build Rachis (Stem cylinder)
    stem_segments = 30
    stem_sides = 5
    stem_base_r = 0.009 * frond_length
    
    stem_rings = []
    for k in range(stem_segments + 1):
        t = k / stem_segments
        pos, tang, norm, binorm = get_frame(t)
        radius = max(0.0008, stem_base_r * (1.0 - 0.92 * t))

        ring_verts = []
        for s in range(stem_sides):
            angle = (2 * math.pi * s) / stem_sides
            offset = (binorm * math.cos(angle) + norm * math.sin(angle)) * radius
            v = bm.verts.new(pos + offset)
            ring_verts.append(v)
        stem_rings.append(ring_verts)

    for k in range(stem_segments):
        r1 = stem_rings[k]
        r2 = stem_rings[k+1]
        t = k / stem_segments
        m_idx = 3 if t < stipe_ratio else mat_index
        for s in range(stem_sides):
            sn = (s + 1) % stem_sides
            f = bm.faces.new([r1[s], r1[sn], r2[sn], r2[s]])
            f.material_index = m_idx
            f.smooth = True

    # 3. Build Pinnae & Pinnules along Rachis
    for i in range(num_pinnae):
        t_norm = i / max(1, num_pinnae - 1)
        t = stipe_ratio + (0.97 - stipe_ratio) * t_norm
        pos, tang, norm, binorm = get_frame(t)

        # Profile envelope for pinna length tapering along frond
        env = math.sin(math.pi * (t_norm ** 0.62))
        p_len = max_pinna_len * env
        if p_len < 0.008:
            continue

        for side in [-1, 1]:
            t_curr = max(stipe_ratio, min(0.97, t + side * 0.003))
            p_pos, p_tang, p_norm, p_binorm = get_frame(t_curr)

            fwd_a = math.radians(52 + random.uniform(-4, 4))
            up_a = math.radians(14 * side)

            pinna_dir = (p_binorm * side * math.sin(fwd_a) + p_tang * math.cos(fwd_a)).normalized()
            pinna_up = (p_norm * math.cos(up_a) + p_binorm * side * math.sin(up_a)).normalized()
            pinna_side = pinna_dir.cross(pinna_up).normalized()

            num_pinnules = max(3, int(12 * env))

            for j in range(num_pinnules):
                pu_t = (j + 0.5) / num_pinnules
                dist = pu_t * p_len
                
                p_droop = (pu_t ** 2) * 0.012 * p_len
                pinnule_center = p_pos + pinna_dir * dist - pinna_up * p_droop

                pinnule_len = (0.024 * frond_length) * (1.0 - 0.65 * pu_t) * math.sin(math.pi * (pu_t ** 0.5))
                if pinnule_len < 0.003:
                    continue

                for p_side in [-1, 1]:
                    pn_dir = (pinna_side * p_side * 0.82 + pinna_dir * 0.57).normalized()
                    pn_norm = pinna_up

                    v0 = pinnule_center
                    v1 = pinnule_center + (pn_dir * 0.5 - pinna_dir * 0.2) * pinnule_len + pn_norm * (pinnule_len * 0.08)
                    v2 = pinnule_center + pn_dir * pinnule_len
                    v3 = pinnule_center + (pn_dir * 0.6 + pinna_dir * 0.3) * pinnule_len + pn_norm * (pinnule_len * 0.08)

                    verts = [bm.verts.new(v0), bm.verts.new(v1), bm.verts.new(v2), bm.verts.new(v3)]
                    try:
                        f = bm.faces.new(verts)
                        f.material_index = mat_index
                        f.smooth = True
                    except ValueError:
                        pass

def add_base_crown(bm, mat_index=3):
    """Generates the central fibrous root crown base and cut stipe stumps."""
    mound_segments = 16
    mound_rings = 8
    radius = 0.09
    height = 0.07

    rings = []
    for r in range(mound_rings + 1):
        v_factor = r / mound_rings
        phi = v_factor * (math.pi / 2)
        z = height * (1.0 - math.sin(phi))
        cur_r = radius * math.cos(phi)

        ring = []
        for s in range(mound_segments):
            theta = 2 * math.pi * s / mound_segments
            noise = 1.0 + 0.08 * math.sin(5 * theta) * math.cos(3 * phi)
            x = math.cos(theta) * cur_r * noise
            y = math.sin(theta) * cur_r * noise
            v = bm.verts.new(Vector((x, y, z)))
            ring.append(v)
        rings.append(ring)

    for r in range(mound_rings):
        r1 = rings[r]
        r2 = rings[r+1]
        for s in range(mound_segments):
            sn = (s + 1) % mound_segments
            f = bm.faces.new([r1[s], r1[sn], r2[sn], r2[s]])
            f.material_index = mat_index
            f.smooth = True

    # Pruned old stipe bases radiating around crown
    num_stumps = 14
    for i in range(num_stumps):
        ang = (2 * math.pi * i / num_stumps) + random.uniform(-0.2, 0.2)
        dist = random.uniform(0.03, 0.07)
        pos = Vector((math.cos(ang) * dist, math.sin(ang) * dist, 0.03))
        
        stump_len = random.uniform(0.04, 0.08)
        stump_dir = Vector((math.cos(ang) * 0.4, math.sin(ang) * 0.4, 0.9)).normalized()
        
        s_sides = 5
        s_rad = random.uniform(0.006, 0.01)
        r_bottom, r_top = [], []
        
        up_v = stump_dir
        bin_v = up_v.cross(Vector((0, 1, 0))).normalized()
        if bin_v.length < 0.1:
            bin_v = up_v.cross(Vector((1, 0, 0))).normalized()
        norm_v = bin_v.cross(up_v).normalized()

        for s in range(s_sides):
            a = 2 * math.pi * s / s_sides
            off = (bin_v * math.cos(a) + norm_v * math.sin(a)) * s_rad
            r_bottom.append(bm.verts.new(pos + off))
            r_top.append(bm.verts.new(pos + stump_dir * stump_len + off * 0.7))

        for s in range(s_sides):
            sn = (s + 1) % s_sides
            f = bm.faces.new([r_bottom[s], r_bottom[sn], r_top[sn], r_top[s]])
            f.material_index = mat_index
            f.smooth = True

def add_fiddlehead(bm, origin=Vector((0, 0, 0)), rot_z=0.0, height=0.22, mat_green=2, mat_brown=3):
    """Generates an emerging coiled fiddlehead (crozier) in the center."""
    rot_m = Matrix.Rotation(rot_z, 4, 'Z')
    
    pts = []
    radii = []
    
    # Rising stem
    n_stem = 15
    for i in range(n_stem):
        t = i / n_stem
        z = height * 0.55 * t
        x = 0.015 * (t ** 1.5)
        pts.append(Vector((x, 0, z)))
        radii.append(0.007 * (1.0 - 0.25 * t))
        
    # Coiled top spiral
    n_coil = 28
    coil_center = Vector((0.015, 0, height * 0.55 + 0.035))
    max_theta = 2.3 * 2 * math.pi
    
    for i in range(n_coil):
        t = (i + 1) / n_coil
        theta = t * max_theta
        r_spiral = 0.035 * (1.0 - 0.68 * t)
        
        x = math.sin(theta) * r_spiral
        z = -math.cos(theta) * r_spiral
        
        pts.append(coil_center + Vector((x, 0, z)))
        radii.append(0.0055 * (1.0 - 0.7 * t))

    sides = 6
    rings = []
    for idx, p in enumerate(pts):
        world_p = origin + rot_m @ p
        
        if idx < len(pts) - 1:
            tang = (pts[idx+1] - p).normalized()
        else:
            tang = (p - pts[idx-1]).normalized()

        tang_w = (rot_m @ tang).normalized()
        up_ref = Vector((0, 0, 1))
        if abs(tang_w.z) > 0.9:
            up_ref = Vector((0, 1, 0))
            
        bin_w = tang_w.cross(up_ref).normalized()
        norm_w = bin_w.cross(tang_w).normalized()
        
        rad = radii[idx]
        ring = []
        for s in range(sides):
            a = 2 * math.pi * s / sides
            off = (bin_w * math.cos(a) + norm_w * math.sin(a)) * rad
            ring.append(bm.verts.new(world_p + off))
        rings.append(ring)

    for k in range(len(rings) - 1):
        r1 = rings[k]
        r2 = rings[k+1]
        m_idx = mat_brown if k < 10 else mat_green
        for s in range(sides):
            sn = (s + 1) % sides
            f = bm.faces.new([r1[s], r1[sn], r2[sn], r2[s]])
            f.material_index = m_idx
            f.smooth = True

def build_fern_plant():
    """Main assembly for constructing the fern plant model."""
    clear_scene()
    materials = setup_materials()

    bm = bmesh.new()

    # 1. Root Crown Base
    add_base_crown(bm, mat_index=3)

    # 2. Outer Ring of Fronds (Dark green, large arching, mature growth)
    num_outer = 8
    for i in range(num_outer):
        yaw = (i / num_outer) * 2 * math.pi + random.uniform(-0.15, 0.15)
        pitch = math.radians(random.uniform(15, 25))
        roll = random.uniform(-0.1, 0.1)
        rot = Euler((pitch, roll, yaw), 'XYZ')
        
        stem_off = Vector((math.cos(yaw) * 0.035, math.sin(yaw) * 0.035, 0.03))
        
        add_frond_to_bmesh(
            bm,
            origin=stem_off,
            rotation_euler=rot,
            frond_length=random.uniform(0.95, 1.15),
            arch_height=random.uniform(0.35, 0.45),
            droop=random.uniform(0.40, 0.52),
            max_pinna_len=random.uniform(0.18, 0.22),
            num_pinnae=random.randint(28, 34),
            stipe_ratio=0.15,
            curve_twist=random.uniform(-0.06, 0.06),
            mat_index=0
        )

    # 3. Middle Ring of Fronds (Mid green, prime growth)
    num_mid = 9
    for i in range(num_mid):
        yaw = ((i + 0.5) / num_mid) * 2 * math.pi + random.uniform(-0.15, 0.15)
        pitch = math.radians(random.uniform(32, 45))
        roll = random.uniform(-0.1, 0.1)
        rot = Euler((pitch, roll, yaw), 'XYZ')
        
        stem_off = Vector((math.cos(yaw) * 0.025, math.sin(yaw) * 0.025, 0.04))
        
        add_frond_to_bmesh(
            bm,
            origin=stem_off,
            rotation_euler=rot,
            frond_length=random.uniform(0.75, 0.92),
            arch_height=random.uniform(0.38, 0.48),
            droop=random.uniform(0.28, 0.38),
            max_pinna_len=random.uniform(0.15, 0.19),
            num_pinnae=random.randint(24, 30),
            stipe_ratio=0.17,
            curve_twist=random.uniform(-0.05, 0.05),
            mat_index=1
        )

    # 4. Inner Ring of Fronds (Light green, upright & young)
    num_inner = 7
    for i in range(num_inner):
        yaw = (i / num_inner) * 2 * math.pi + random.uniform(-0.2, 0.2)
        pitch = math.radians(random.uniform(55, 70))
        roll = random.uniform(-0.08, 0.08)
        rot = Euler((pitch, roll, yaw), 'XYZ')
        
        stem_off = Vector((math.cos(yaw) * 0.015, math.sin(yaw) * 0.015, 0.05))
        
        add_frond_to_bmesh(
            bm,
            origin=stem_off,
            rotation_euler=rot,
            frond_length=random.uniform(0.50, 0.68),
            arch_height=random.uniform(0.40, 0.50),
            droop=random.uniform(0.15, 0.25),
            max_pinna_len=random.uniform(0.11, 0.15),
            num_pinnae=random.randint(20, 25),
            stipe_ratio=0.20,
            curve_twist=random.uniform(-0.04, 0.04),
            mat_index=2
        )

    # 5. Center Fiddleheads
    num_fiddle = 4
    for i in range(num_fiddle):
        yaw = (i / num_fiddle) * 2 * math.pi + random.uniform(-0.3, 0.3)
        off_r = random.uniform(0.005, 0.015)
        f_pos = Vector((math.cos(yaw) * off_r, math.sin(yaw) * off_r, 0.05))
        add_fiddlehead(
            bm,
            origin=f_pos,
            rot_z=yaw,
            height=random.uniform(0.18, 0.26),
            mat_green=2,
            mat_brown=3
        )

    # Recalculate face normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Finalize Mesh and Object
    mesh = bpy.data.meshes.new("Fern_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Fern_Plant", mesh)
    bpy.context.collection.objects.link(obj)

    # Slot materials
    obj.data.materials.append(materials['dark_green'])  # Slot 0
    obj.data.materials.append(materials['mid_green'])   # Slot 1
    obj.data.materials.append(materials['light_green']) # Slot 2
    obj.data.materials.append(materials['brown_stem'])  # Slot 3

    # Activate object
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    return obj

build_fern_plant()
