import math
import bpy
import bmesh
from mathutils import Vector

# Clear existing objects in default scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

def organic_noise(x, y, z):
    n1 = math.sin(x * 3.7 + y * 2.1) * math.cos(z * 3.1 + x * 1.7)
    n2 = math.sin(y * 7.3 - z * 4.9) * math.cos(x * 6.3 + y * 2.9)
    return n1 * 0.65 + n2 * 0.35

def get_spine_offset(z):
    # Spine curves outward at the tilted base and straightens upward
    t = max(0.0, min(1.0, (1.7 - z) / 1.7))
    dx = 0.38 * (t ** 1.8)
    dy = -0.22 * (t ** 1.8)
    return Vector((dx, dy, 0.0))

def create_materials():
    # Cap Material: Broad tan cap
    mat_cap = bpy.data.materials.new(name="CapMaterial")
    mat_cap.use_nodes = True
    bsdf_cap = mat_cap.node_tree.nodes.get("Principled BSDF")
    if bsdf_cap:
        bsdf_cap.inputs["Base Color"].default_value = (0.46, 0.29, 0.16, 1.0)
        bsdf_cap.inputs["Roughness"].default_value = 0.60

    # Stem Material: Rough pale bumpy surface
    mat_stem = bpy.data.materials.new(name="StemMaterial")
    mat_stem.use_nodes = True
    bsdf_stem = mat_stem.node_tree.nodes.get("Principled BSDF")
    if bsdf_stem:
        bsdf_stem.inputs["Base Color"].default_value = (0.88, 0.84, 0.75, 1.0)
        bsdf_stem.inputs["Roughness"].default_value = 0.78

    # Gill Material: Warm underside blades
    mat_gills = bpy.data.materials.new(name="GillMaterial")
    mat_gills.use_nodes = True
    bsdf_gills = mat_gills.node_tree.nodes.get("Principled BSDF")
    if bsdf_gills:
        bsdf_gills.inputs["Base Color"].default_value = (0.55, 0.40, 0.30, 1.0)
        bsdf_gills.inputs["Roughness"].default_value = 0.70

    return mat_cap, mat_stem, mat_gills

def generate_mushroom():
    mat_cap, mat_stem, mat_gills = create_materials()

    mesh = bpy.data.meshes.new("MushroomMesh")
    obj = bpy.data.objects.new("Mushroom", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Continuous profile specs: (radius, height, is_cap_material)
    profile_data = [
        # Stem base to top
        (0.35, 0.00, False),
        (0.30, 0.08, False),
        (0.25, 0.20, False),
        (0.22, 0.40, False),
        (0.20, 0.65, False),
        (0.18, 0.95, False),
        (0.19, 1.25, False),
        (0.21, 1.50, False),
        (0.26, 1.65, False),
        # Flaring underside of cap
        (0.38, 1.73, True),
        (0.60, 1.77, True),
        (0.85, 1.76, True),
        (1.10, 1.70, True),
        (1.30, 1.60, True),
        # Cap outer rim lip
        (1.42, 1.50, True),
        (1.45, 1.53, True),
        (1.40, 1.62, True),
        # Cap upper dome surface
        (1.25, 1.74, True),
        (1.05, 1.85, True),
        (0.80, 1.96, True),
        (0.55, 2.05, True),
        (0.30, 2.12, True),
        (0.12, 2.17, True),
    ]

    N_CIRC = 36
    rings_verts = []
    rings_is_cap = []

    # 1. Build main mushroom body rings
    for r_base, z_base, is_cap in profile_data:
        ring_v = []
        for j in range(N_CIRC):
            angle = (j / N_CIRC) * 2.0 * math.pi
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            if is_cap:
                # Organic asymmetric rim and cap surface pertubations
                r_pert = r_base * (1.0 + 0.04 * math.sin(angle * 3.0) + 0.025 * math.cos(angle * 5.0))
                z_pert = z_base + 0.025 * organic_noise(r_pert * cos_a * 2.0, r_pert * sin_a * 2.0, z_base * 2.0)
                if z_base > 2.0:
                    # Central umbo dome bump
                    z_pert += 0.035 * math.exp(-((r_base / 0.25)**2))
                pos = Vector((r_pert * cos_a, r_pert * sin_a, z_pert)) + get_spine_offset(z_base)
            else:
                # Rough bumpy stem surface
                r_bump = 0.02 * organic_noise(cos_a * 4.0, sin_a * 4.0, z_base * 5.0)
                r_fibers = 0.008 * math.sin(angle * 7.0 + z_base * 12.0)
                r_tot = max(0.05, r_base + r_bump + r_fibers)
                pos = Vector((r_tot * cos_a, r_tot * sin_a, z_base)) + get_spine_offset(z_base)

            v = bm.verts.new(pos)
            ring_v.append(v)

        rings_verts.append(ring_v)
        rings_is_cap.append(is_cap)

    # Top apex vertex
    apex_pos = Vector((0.0, 0.0, 2.20)) + get_spine_offset(2.20)
    apex_v = bm.verts.new(apex_pos)

    # Fill base cap
    f_base = bm.faces.new(reversed(rings_verts[0]))
    f_base.material_index = 1

    # Connect ring quad strips
    for i in range(len(rings_verts) - 1):
        r1 = rings_verts[i]
        r2 = rings_verts[i + 1]
        mat_i = 0 if (rings_is_cap[i] and rings_is_cap[i + 1]) else 1
        for j in range(N_CIRC):
            j_next = (j + 1) % N_CIRC
            f = bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))
            f.material_index = mat_i

    # Connect top apex fan
    r_last = rings_verts[-1]
    for j in range(N_CIRC):
        j_next = (j + 1) % N_CIRC
        f = bm.faces.new((apex_v, r_last[j], r_last[j_next]))
        f.material_index = 0

    # 2. Add pleated annulus skirt on stem
    N_SKIRT_RINGS = 4
    skirt_rings = []
    for k in range(N_SKIRT_RINGS):
        fk = k / (N_SKIRT_RINGS - 1)
        r_k = 0.20 + fk * 0.24
        z_k = 1.35 - fk * 0.16
        s_verts = []
        for j in range(N_CIRC):
            angle = (j / N_CIRC) * 2.0 * math.pi
            pleat = 0.014 * math.sin(angle * 14.0) * fk
            pos = Vector(((r_k + pleat) * math.cos(angle), (r_k + pleat) * math.sin(angle), z_k)) + get_spine_offset(z_k)
            v = bm.verts.new(pos)
            s_verts.append(v)
        skirt_rings.append(s_verts)

    for k in range(N_SKIRT_RINGS - 1):
        r1 = skirt_rings[k]
        r2 = skirt_rings[k + 1]
        for j in range(N_CIRC):
            j_next = (j + 1) % N_CIRC
            f = bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))
            f.material_index = 1

    # 3. Add 3D radial gills under the cap
    N_GILLS = 48
    N_GILL_SEGS = 6
    for g in range(N_GILLS):
        angle = (g / N_GILLS) * 2.0 * math.pi
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        dir_w = Vector((-sin_a, cos_a, 0.0))
        is_short = (g % 2 == 1)
        r_start = 0.42 if is_short else 0.25
        r_end = 1.30
        hw = 0.004
        max_h = 0.09 if is_short else 0.15

        top_l, top_r, bot_l, bot_r = [], [], [], []
        for k in range(N_GILL_SEGS + 1):
            fk = k / N_GILL_SEGS
            rk = r_start + fk * (r_end - r_start)
            z_top = 1.66 + 0.11 * (1.0 - ((rk - 0.25) / 1.1)**2)
            hk = max_h * (0.2 + 0.8 * math.sin(fk * math.pi))
            z_bot = z_top - hk

            spine_shift = get_spine_offset(z_top)
            pt_top = Vector((rk * cos_a, rk * sin_a, z_top)) + spine_shift
            pt_bot = Vector((rk * cos_a, rk * sin_a, z_bot)) + spine_shift

            top_l.append(bm.verts.new(pt_top + dir_w * hw))
            top_r.append(bm.verts.new(pt_top - dir_w * hw))
            bot_l.append(bm.verts.new(pt_bot + dir_w * hw))
            bot_r.append(bm.verts.new(pt_bot - dir_w * hw))

        for k in range(N_GILL_SEGS):
            fl = bm.faces.new((top_l[k], top_l[k + 1], bot_l[k + 1], bot_l[k]))
            fl.material_index = 2
            fr = bm.faces.new((top_r[k + 1], top_r[k], bot_r[k], bot_r[k + 1]))
            fr.material_index = 2
            fb = bm.faces.new((bot_l[k], bot_l[k + 1], bot_r[k + 1], bot_r[k]))
            fb.material_index = 2

        fi = bm.faces.new((top_l[0], top_r[0], bot_r[0], bot_l[0]))
        fi.material_index = 2
        fo = bm.faces.new((top_r[-1], top_l[-1], bot_l[-1], bot_r[-1]))
        fo.material_index = 2

    # Finalize BMesh geometry
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    # Enable smooth shading for all faces
    mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))

    # Assign materials
    obj.data.materials.append(mat_cap)
    obj.data.materials.append(mat_stem)
    obj.data.materials.append(mat_gills)

    # Add Subdivision Surface modifier for smooth presentation
    submod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    submod.levels = 1
    submod.render_levels = 2

generate_mushroom()
