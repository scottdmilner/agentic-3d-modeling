import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear existing objects in the scene
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.cursor.location = (0, 0, 0)

# Create materials
mat_shell = bpy.data.materials.new(name="LobsterShell")
nodes_shell = mat_shell.node_tree.nodes
bsdf_shell = nodes_shell.get("Principled BSDF")
if bsdf_shell:
    bsdf_shell.inputs['Base Color'].default_value = (0.85, 0.22, 0.08, 1.0)
    bsdf_shell.inputs['Roughness'].default_value = 0.28
    if 'Specular IOR Level' in bsdf_shell.inputs:
        bsdf_shell.inputs['Specular IOR Level'].default_value = 0.6
    elif 'Specular' in bsdf_shell.inputs:
        bsdf_shell.inputs['Specular'].default_value = 0.6

mat_eye = bpy.data.materials.new(name="LobsterEye")
nodes_eye = mat_eye.node_tree.nodes
bsdf_eye = nodes_eye.get("Principled BSDF")
if bsdf_eye:
    bsdf_eye.inputs['Base Color'].default_value = (0.02, 0.02, 0.03, 1.0)
    bsdf_eye.inputs['Roughness'].default_value = 0.1

def interpolate_vectors(pts, num_samples=30):
    """Catmull-Rom spline interpolation for smooth curves."""
    if len(pts) < 3:
        return pts
    dense_path = []
    n = len(pts)
    for i in range(num_samples):
        t = i / (num_samples - 1)
        val = t * (n - 1)
        idx = int(val)
        frac = val - idx
        if idx >= n - 1:
            dense_path.append(pts[-1].copy())
            continue
        p0 = pts[max(0, idx - 1)]
        p1 = pts[idx]
        p2 = pts[min(n - 1, idx + 1)]
        p3 = pts[min(n - 1, idx + 2)]
        f = frac
        f2 = f * f
        f3 = f2 * f
        pt = 0.5 * (
            (2.0 * p1) +
            (-p0 + p2) * f +
            (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * f2 +
            (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * f3
        )
        dense_path.append(pt)
    return dense_path

def build_tube(bm, path, radii, segments=12, cap_ends=True, mat_idx=0):
    if len(path) < 2:
        return []
    rings = []
    for i, p in enumerate(path):
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        if i == 0:
            tangent = (path[1] - path[0]).normalized()
        elif i == len(path) - 1:
            tangent = (path[-1] - path[-2]).normalized()
        else:
            tangent = (path[i+1] - path[i-1]).normalized()
        
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.9:
            up = Vector((1, 0, 0))
        right = tangent.cross(up).normalized()
        up_vec = right.cross(tangent).normalized()
        
        ring_verts = []
        for s in range(segments):
            angle = 2.0 * math.pi * s / segments
            offset = right * (math.cos(angle) * r) + up_vec * (math.sin(angle) * r)
            v = bm.verts.new(p + offset)
            ring_verts.append(v)
        rings.append(ring_verts)
    
    created_faces = []
    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for s in range(segments):
            sn = (s + 1) % segments
            v1, v2 = r1[s], r1[sn]
            v3, v4 = r2[sn], r2[s]
            f = bm.faces.new((v1, v2, v3, v4))
            f.material_index = mat_idx
            created_faces.append(f)
            
    if cap_ends:
        f_start = bm.faces.new(list(reversed(rings[0])))
        f_start.material_index = mat_idx
        f_end = bm.faces.new(rings[-1])
        f_end.material_index = mat_idx
        created_faces.extend([f_start, f_end])
        
    return rings

def create_smooth_tube(bm, control_pts, radius_start, radius_end, samples=30, segments=12, cap_ends=True, mat_idx=0):
    path = interpolate_vectors(control_pts, num_samples=samples)
    radii = [radius_start + (radius_end - radius_start) * (i / (samples - 1)) for i in range(samples)]
    return build_tube(bm, path, radii, segments=segments, cap_ends=cap_ends, mat_idx=mat_idx)

# Main BMesh construction
bm = bmesh.new()

# 1. CEPHALOTHORAX (Carapace)
carapace_profiles = [
    (0.85, 0.32, 0.32, 0.15),
    (0.75, 0.55, 0.48, 0.20),
    (0.60, 0.75, 0.62, 0.25),
    (0.40, 0.92, 0.74, 0.28),
    (0.15, 0.98, 0.82, 0.28),
    (-0.10, 0.94, 0.78, 0.26),
    (-0.30, 0.85, 0.70, 0.22),
]
segments_radial = 24
carapace_rings = []
for y, w, h, zc in carapace_profiles:
    ring = []
    for s in range(segments_radial):
        angle = 2.0 * math.pi * s / segments_radial
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        x = (w / 2.0) * sin_a
        z = zc + (h / 2.0) * cos_a
        if cos_a > 0:
            z -= 0.03 * (cos_a ** 2)
        else:
            z += 0.05 * (cos_a ** 2)
        v = bm.verts.new(Vector((x, y, z)))
        ring.append(v)
    carapace_rings.append(ring)

for r in range(len(carapace_rings) - 1):
    r1 = carapace_rings[r]
    r2 = carapace_rings[r + 1]
    for s in range(segments_radial):
        sn = (s + 1) % segments_radial
        f = bm.faces.new((r1[s], r1[sn], r2[sn], r2[s]))
        f.material_index = 0

f_cfront = bm.faces.new(list(reversed(carapace_rings[0])))
f_cfront.material_index = 0
f_crear = bm.faces.new(carapace_rings[-1])
f_crear.material_index = 0

# 2. ABDOMEN SEGMENTS (Tergites 1-6)
for seg_idx in range(6):
    t = seg_idx / 5.0
    y_center = -0.32 - seg_idx * 0.27
    y_length = 0.31
    w_scale = 0.92 - t * 0.35
    h_scale = 0.74 - t * 0.32
    z_center = 0.23 - t * 0.12
    
    num_seg_rings = 5
    seg_radial = 20
    seg_rings = []
    for i in range(num_seg_rings):
        frac = i / (num_seg_rings - 1)
        y = y_center + (0.5 - frac) * y_length
        bulge = math.sin(frac * math.pi) * 0.03
        ring = []
        for s in range(seg_radial):
            angle = 2.0 * math.pi * s / seg_radial
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            x = (w_scale / 2.0) * sin_a
            z = z_center + (h_scale / 2.0) * cos_a + bulge
            if cos_a < -0.2:
                pleura_drop = (abs(sin_a) ** 1.5) * 0.18 * (1.0 - abs(frac - 0.5))
                z -= pleura_drop
            v = bm.verts.new(Vector((x, y, z)))
            ring.append(v)
        seg_rings.append(ring)
        
    for r in range(num_seg_rings - 1):
        r1 = seg_rings[r]
        r2 = seg_rings[r + 1]
        for s in range(seg_radial):
            sn = (s + 1) % seg_radial
            f = bm.faces.new((r1[s], r1[sn], r2[sn], r2[s]))
            f.material_index = 0

# 3. TAIL FAN (Telson and Uropods)
# Telson
y_start, y_end = -1.92, -2.58
rows, cols = 8, 8
telson_verts = []
for r in range(rows):
    frac_y = r / (rows - 1)
    y = y_start + frac_y * (y_end - y_start)
    w = 0.38 * math.sin(frac_y * math.pi * 0.85 + 0.2)
    row_verts = []
    for c in range(cols):
        frac_x = (c / (cols - 1)) * 2.0 - 1.0
        x = frac_x * (w / 2.0)
        z = 0.08 - 0.05 * frac_y + (1.0 - frac_x**2) * 0.02
        v = bm.verts.new(Vector((x, y, z)))
        row_verts.append(v)
    telson_verts.append(row_verts)

for r in range(rows - 1):
    for c in range(cols - 1):
        f = bm.faces.new((telson_verts[r][c], telson_verts[r][c+1], telson_verts[r+1][c+1], telson_verts[r+1][c]))
        f.material_index = 0

# Uropods
for side in [-1, 1]:
    for angle_deg, length, width_factor in [(34, 0.62, 0.24), (18, 0.58, 0.22)]:
        dir_y = -math.cos(math.radians(angle_deg))
        dir_x = side * math.sin(math.radians(angle_deg))
        perp_x, perp_y = -dir_y, dir_x
        
        blade_verts = []
        u_rows, u_cols = 7, 6
        for r in range(u_rows):
            frac_r = r / (u_rows - 1)
            dist = frac_r * length
            center_x = side * 0.12 + dir_x * dist
            center_y = -1.92 + dir_y * dist
            w = width_factor * math.sin(frac_r * math.pi * 0.85 + 0.2)
            
            row_v = []
            for c in range(u_cols):
                frac_c = (c / (u_cols - 1)) * 2.0 - 1.0
                px = center_x + perp_x * frac_c * (w / 2.0)
                py = center_y + perp_y * frac_c * (w / 2.0)
                pz = 0.07 - frac_r * 0.04 + (1.0 - frac_c**2) * 0.015
                v = bm.verts.new(Vector((px, py, pz)))
                row_v.append(v)
            blade_verts.append(row_v)
            
        for r in range(u_rows - 1):
            for c in range(u_cols - 1):
                f = bm.faces.new((blade_verts[r][c], blade_verts[r][c+1], blade_verts[r+1][c+1], blade_verts[r+1][c]))
                f.material_index = 0

# 4. WALKING LEGS (5 pairs, pointed tips, no claws)
leg_configs = [
    (0.55, 0.95, 25, 0.45),
    (0.35, 1.05, 10, 0.55),
    (0.12, 1.05, -5, 0.55),
    (-0.08, 0.98, -20, 0.50),
    (-0.25, 0.90, -35, 0.45),
]
for y_att, scale, fwd_angle, out_spread in leg_configs:
    rad_fwd = math.radians(fwd_angle)
    dir_fwd = math.sin(rad_fwd)
    for side in [-1, 1]:
        p0 = Vector((side * 0.28, y_att, 0.0))
        p1 = Vector((side * (0.28 + out_spread * 0.5), y_att + dir_fwd * 0.25 * scale, 0.12 * scale))
        p2 = Vector((side * (0.28 + out_spread * 0.85), y_att + dir_fwd * 0.45 * scale, -0.10 * scale))
        p3 = Vector((side * (0.28 + out_spread * 0.95), y_att + dir_fwd * 0.50 * scale, -0.45 * scale))
        p4 = Vector((side * (0.28 + out_spread * 0.82), y_att + dir_fwd * 0.52 * scale, -0.62 * scale))
        create_smooth_tube(bm, [p0, p1, p2, p3, p4], 0.045 * scale, 0.008 * scale, samples=20, segments=10)

# 5. ANTENNAE & HORNS
for side in [-1, 1]:
    # Supraorbital Horns
    p0 = Vector((side * 0.18, 0.70, 0.35))
    p1 = Vector((side * 0.22, 0.88, 0.52))
    p2 = Vector((side * 0.26, 1.08, 0.68))
    create_smooth_tube(bm, [p0, p1, p2], 0.06, 0.008, samples=15, segments=10)

    # Carapace spines
    for spine_y, spine_z in [(0.60, 0.42), (0.42, 0.45), (0.22, 0.45)]:
        sp0 = Vector((side * 0.24, spine_y, spine_z))
        sp1 = Vector((side * 0.28, spine_y + 0.12, spine_z + 0.08))
        create_smooth_tube(bm, [sp0, sp1], 0.03, 0.005, samples=8, segments=8)
        
    # Antennal Peduncles
    ped0 = Vector((side * 0.20, 0.82, 0.20))
    ped1 = Vector((side * 0.24, 0.98, 0.25))
    ped2 = Vector((side * 0.28, 1.15, 0.35))
    create_smooth_tube(bm, [ped0, ped1, ped2], 0.08, 0.07, samples=12, segments=12)

    # Main Long Upward-Curving Antennae
    ant_pts = [
        Vector((side * 0.28, 1.15, 0.35)),
        Vector((side * 0.34, 1.35, 0.55)),
        Vector((side * 0.42, 1.45, 0.95)),
        Vector((side * 0.50, 1.30, 1.45)),
        Vector((side * 0.58, 0.90, 1.95)),
        Vector((side * 0.65, 0.30, 2.35)),
        Vector((side * 0.70, -0.50, 2.50)),
        Vector((side * 0.74, -1.40, 2.40)),
        Vector((side * 0.78, -2.30, 2.10)),
        Vector((side * 0.80, -3.10, 1.65)),
    ]
    create_smooth_tube(bm, ant_pts, 0.075, 0.008, samples=50, segments=14)

    # Antennules
    antennule_1 = [Vector((side * 0.08, 0.85, 0.18)), Vector((side * 0.12, 1.15, 0.20)), Vector((side * 0.16, 1.45, 0.18))]
    create_smooth_tube(bm, antennule_1, 0.022, 0.005, samples=16, segments=8)
    antennule_2 = [Vector((side * 0.08, 0.85, 0.18)), Vector((side * 0.05, 1.18, 0.32)), Vector((side * 0.03, 1.48, 0.42))]
    create_smooth_tube(bm, antennule_2, 0.020, 0.004, samples=16, segments=8)

# 6. EYES & EYESTALKS
for side in [-1, 1]:
    stalk_pts = [Vector((side * 0.12, 0.78, 0.22)), Vector((side * 0.22, 0.92, 0.26))]
    create_smooth_tube(bm, stalk_pts, 0.045, 0.04, samples=8, segments=10)
    
    eye_center = Vector((side * 0.24, 0.96, 0.27))
    bm_eye_sph = bmesh.new()
    bmesh.ops.create_uvsphere(bm_eye_sph, u_segments=16, v_segments=12, radius=0.065, matrix=Matrix.Translation(eye_center))
    for f in bm_eye_sph.faces:
        f.material_index = 1
    bm_eye_sph.to_mesh(bpy.data.meshes.new("tmp"))
    bm.from_mesh(bpy.data.meshes["tmp"])
    bpy.data.meshes.remove(bpy.data.meshes["tmp"])
    bm_eye_sph.free()

# Finalize mesh geometry
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
for f in bm.faces:
    f.smooth = True

# Align geometry to origin (center XY, base sitting at Z=0)
bbox_min = Vector((min(v.co.x for v in bm.verts), min(v.co.y for v in bm.verts), min(v.co.z for v in bm.verts)))
bbox_max = Vector((max(v.co.x for v in bm.verts), max(v.co.y for v in bm.verts), max(v.co.z for v in bm.verts)))
center_xy = (bbox_min + bbox_max) / 2.0
bmesh.ops.translate(bm, vec=Vector((-center_xy.x, -center_xy.y, -bbox_min.z)), verts=bm.verts)

# Load into Object
mesh = bpy.data.meshes.new("SpinyLobsterMesh")
bm.to_mesh(mesh)
bm.free()

lobster_obj = bpy.data.objects.new("Spiny_Lobster", mesh)
bpy.context.collection.objects.link(lobster_obj)

lobster_obj.data.materials.append(mat_shell)
lobster_obj.data.materials.append(mat_eye)

bpy.context.view_layer.objects.active = lobster_obj
lobster_obj.select_set(True)
