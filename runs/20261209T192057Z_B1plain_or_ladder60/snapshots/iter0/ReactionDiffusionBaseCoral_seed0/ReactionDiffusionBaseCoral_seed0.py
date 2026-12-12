import math
import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_noise_vector(co, scale=1.0):
    p = co * scale
    try:
        from mathutils import noise

        nx = noise.noise(p)
        ny = noise.noise(p + Vector((12.3, 45.6, 78.9)))
        nz = noise.noise(p + Vector((98.7, 65.4, 32.1)))
        return Vector((nx, ny, nz))
    except Exception:
        nx = math.sin(p.x * 2.1 + p.y * 1.7) * math.cos(p.z * 1.3)
        ny = math.sin(p.y * 2.3 + p.z * 1.9) * math.cos(p.x * 1.1)
        nz = math.sin(p.z * 2.5 + p.x * 1.5) * math.cos(p.y * 1.4)
        return Vector((nx, ny, nz))


def create_dual_mesh(radius=1.4, subdivisions=3):
    bm_ico = bmesh.new()
    bmesh.ops.create_icosphere(bm_ico, subdivisions=subdivisions, radius=radius)
    bm_ico.verts.ensure_lookup_table()
    bm_ico.faces.ensure_lookup_table()
    bm_ico.normal_update()

    bm_dual = bmesh.new()
    face_to_dual_vert = {}
    for f in bm_ico.faces:
        v_d = bm_dual.verts.new(f.calc_center_median())
        face_to_dual_vert[f] = v_d

    bm_dual.verts.ensure_lookup_table()

    for v in bm_ico.verts:
        linked_faces = list(v.link_faces)
        if len(linked_faces) < 3:
            continue

        norm = v.normal.normalized()
        ref_vec = linked_faces[0].calc_center_median() - v.co
        tangent = ref_vec - norm * ref_vec.dot(norm)
        if tangent.length < 1e-5:
            tangent = Vector((1.0, 0.0, 0.0)).cross(norm)
            if tangent.length < 1e-5:
                tangent = Vector((0.0, 1.0, 0.0)).cross(norm)
        tangent.normalize()
        bitangent = norm.cross(tangent).normalized()

        def get_angle(f):
            d = (f.calc_center_median() - v.co).normalized()
            return math.atan2(d.dot(bitangent), d.dot(tangent))

        linked_faces.sort(key=get_angle)
        d_verts = [face_to_dual_vert[f] for f in linked_faces]

        try:
            bm_dual.faces.new(d_verts)
        except ValueError:
            pass

    bm_ico.free()
    bm_dual.verts.ensure_lookup_table()
    bm_dual.faces.ensure_lookup_table()
    bm_dual.normal_update()

    return bm_dual


def generate_coral_dome():
    clear_scene()

    # 1. Base Dual Mesh (Voronoi corallite grid)
    bm = create_dual_mesh(radius=1.4, subdivisions=3)

    # 2. Sculpt overall dome shape & organic deformation
    for v in bm.verts:
        p = v.co.copy()
        z_norm = p.z / 1.4

        if z_norm < -0.2:
            t = (z_norm - (-0.2)) / (-1.0 - (-0.2))
            t = max(0.0, min(1.0, t))
            p.x *= 1.0 - 0.45 * t
            p.y *= 1.0 - 0.45 * t
            p.z = -0.28 + (1.0 - t) * 0.08
        else:
            p.z = p.z * 0.65 + 0.25
            p.x *= 1.2
            p.y *= 1.2

        # Multi-frequency organic noise
        n1 = get_noise_vector(p, scale=1.2) * 0.14
        n2 = get_noise_vector(p, scale=3.2) * 0.035
        p += n1 + n2
        v.co = p

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    # Elevate outer boundary vertices to form prominent interconnecting ridges
    for v in bm.verts:
        if v.co.z > -0.1:
            v.co += v.normal * 0.028

    # 3. Cellular Pitting Operations (Corallite structures)
    # Primary cell inset: outer ridge walls + sunken pit depth
    dome_faces_1 = [f for f in bm.faces if len(f.verts) >= 5]
    bmesh.ops.inset_individual(
        bm, faces=dome_faces_1, thickness=0.022, depth=-0.045
    )

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    # Secondary inner inset: deep concave cell floor
    dome_faces_2 = [f for f in bm.faces if len(f.verts) >= 5]
    bmesh.ops.inset_individual(
        bm, faces=dome_faces_2, thickness=0.015, depth=-0.025
    )

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    # Poke inner cell floors to form raised central columella (knob inside each pit)
    dome_faces_3 = [f for f in bm.faces if len(f.verts) >= 5]
    poke_res = bmesh.ops.poke(bm, faces=dome_faces_3)

    poked_verts = poke_res.get("verts", [])
    for v in poked_verts:
        v.co += v.normal * 0.03

    # Material index assignment (dome white skeleton vs base dark cavity)
    for f in bm.faces:
        if f.calc_center_median().z < -0.05:
            f.material_index = 1
        else:
            f.material_index = 0

    # 4. Create Object & Finalize Mesh
    mesh = bpy.data.meshes.new("CoralDomeMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("CoralDome", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    for p in mesh.polygons:
        p.use_smooth = True

    # Center bottom precisely at Z = 0
    min_z = min((v.co.z for v in mesh.vertices), default=0.0)
    for v in mesh.vertices:
        v.co.z -= min_z

    # 5. Materials Setup
    mat_coral = bpy.data.materials.new(name="CoralSkeleton")
    mat_coral.use_nodes = True
    nodes_c = mat_coral.node_tree.nodes
    bsdf_c = nodes_c.get("Principled BSDF")
    if bsdf_c:
        bsdf_c.inputs["Base Color"].default_value = (0.93, 0.91, 0.86, 1.0)
        bsdf_c.inputs["Roughness"].default_value = 0.55
        if "Subsurface Weight" in bsdf_c.inputs:
            bsdf_c.inputs["Subsurface Weight"].default_value = 0.25
        elif "Subsurface" in bsdf_c.inputs:
            bsdf_c.inputs["Subsurface"].default_value = 0.25

    mat_base = bpy.data.materials.new(name="CoralBaseShadow")
    mat_base.use_nodes = True
    nodes_b = mat_base.node_tree.nodes
    bsdf_b = nodes_b.get("Principled BSDF")
    if bsdf_b:
        bsdf_b.inputs["Base Color"].default_value = (0.02, 0.02, 0.025, 1.0)
        bsdf_b.inputs["Roughness"].default_value = 0.95

    obj.data.materials.append(mat_coral)
    obj.data.materials.append(mat_base)

    # 6. Modifiers
    subsurf = obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 2

    tex = bpy.data.textures.new(name="CoralMicroNoise", type="VORONOI")
    tex.noise_scale = 0.04

    disp = obj.modifiers.new(name="MicroDisplace", type="DISPLACE")
    disp.texture = tex
    disp.strength = 0.008
    disp.mid_level = 0.5


generate_coral_dome()
