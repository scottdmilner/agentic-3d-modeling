import math
import bmesh
import bpy
from mathutils import Noise, Vector


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def create_coral_structure():
    clear_scene()

    # -------------------------------------------------------------
    # 1. Base Icosphere Construction
    # -------------------------------------------------------------
    radius = 1.3
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=radius)

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Deform icosphere into an organic dome shape
    for v in bm.verts:
        p = v.co.copy()
        r = math.sqrt(p.x**2 + p.y**2)

        # Profile curve for top dome and flattened base
        z_norm = p.z / radius
        if z_norm < -0.2:
            p.z = -0.25 - (z_norm + 0.2) * 0.15
        else:
            p.z = p.z * 0.72 + 0.15

        # Organic noise distortion
        n_vec = Noise.noise_vector(p * 1.5) * 0.12
        p += n_vec
        v.co = p

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    # -------------------------------------------------------------
    # 2. Build Dual Mesh (Voronoi cellular pattern over the dome)
    # -------------------------------------------------------------
    face_centers = {f: f.calc_center_median() for f in bm.faces}

    bm_dual = bmesh.new()
    f_to_dual_v = {}

    # Filter out deep base faces
    valid_faces = [f for f in bm.faces if face_centers[f].z > -0.3]

    for f in valid_faces:
        v_d = bm_dual.verts.new(face_centers[f])
        f_to_dual_v[f] = v_d

    bm_dual.verts.ensure_lookup_table()

    def get_ordered_faces(v):
        linked = [f for f in v.link_faces if f in f_to_dual_v]
        if len(linked) < 3:
            return []
        norm = v.normal.normalized()
        ref_vec = (face_centers[linked[0]] - v.co).normalized()
        tangent = ref_vec.cross(norm).normalized()
        if tangent.length < 1e-4:
            tangent = Vector((1, 0, 0)).cross(norm).normalized()
        bitangent = norm.cross(tangent).normalized()

        def angle_key(f):
            d = (face_centers[f] - v.co).normalized()
            return math.atan2(d.dot(bitangent), d.dot(tangent))

        linked.sort(key=angle_key)
        return linked

    created_faces = []
    for v in bm.verts:
        if v.co.z < -0.28:
            continue
        ord_faces = get_ordered_faces(v)
        if len(ord_faces) >= 3:
            d_verts = [f_to_dual_v[f] for f in ord_faces]
            try:
                df = bm_dual.faces.new(d_verts)
                created_faces.append(df)
            except ValueError:
                pass

    bm.free()  # free temporary icosphere

    bm_dual.verts.ensure_lookup_table()
    bm_dual.faces.ensure_lookup_table()
    bm_dual.normal_update()

    # Track ridge vertices vs cell pit faces
    ridge_verts = set(bm_dual.verts)

    # -------------------------------------------------------------
    # 3. Create Cellular Corallite Pits & Raised Ridges
    # -------------------------------------------------------------
    pits_lvl1 = []
    for f in created_faces:
        center = f.calc_center_median()
        n_val = Noise.noise(center * 3.5)
        thickness = 0.011 + 0.007 * (n_val + 1.0) * 0.5

        res = bmesh.ops.inset_individual(
            bm_dual, faces=[f], thickness=thickness, depth=0.0
        )
        new_f = res.get("faces", [])
        pits_lvl1.extend(new_f)

    bm_dual.verts.ensure_lookup_table()

    # Push network of ridges outward along surface normals
    for v in ridge_verts:
        v.co += v.normal * 0.016

    # Level 2 Inset: Deep steep pit plunge
    pits_lvl2 = []
    for f in pits_lvl1:
        center = f.calc_center_median()
        depth_val = -0.035 - 0.015 * abs(Noise.noise(center * 4.5))
        res = bmesh.ops.inset_individual(
            bm_dual, faces=[f], thickness=0.008, depth=depth_val
        )
        pits_lvl2.extend(res.get("faces", []))

    # Level 3 Inset: Deep cell center bowl
    pits_lvl3 = []
    for f in pits_lvl2:
        res = bmesh.ops.inset_individual(
            bm_dual, faces=[f], thickness=0.006, depth=-0.02
        )
        pits_lvl3.extend(res.get("faces", []))

    # Level 4 Inset: Central columella (raised star knob inside each corallite cup)
    for f in pits_lvl3:
        bmesh.ops.inset_individual(
            bm_dual, faces=[f], thickness=0.005, depth=0.008
        )

    # -------------------------------------------------------------
    # 4. Undercut Base Cavity for Deep Shadowing
    # -------------------------------------------------------------
    bm_dual.edges.ensure_lookup_table()
    boundary_edges = [e for e in bm_dual.edges if e.is_boundary]

    base_faces = []
    if boundary_edges:
        res_ext1 = bmesh.ops.extrude_edge_only(bm_dual, edges=boundary_edges)
        geom1 = res_ext1.get("geom", [])
        ext_verts1 = [g for g in geom1 if isinstance(g, bmesh.types.BMVert)]
        ext_faces1 = [g for g in geom1 if isinstance(g, bmesh.types.BMFace)]
        base_faces.extend(ext_faces1)

        for v in ext_verts1:
            v.co.z -= 0.08
            v.co.x *= 0.94
            v.co.y *= 0.94

        bm_dual.edges.ensure_lookup_table()
        boundary_edges_2 = [
            e
            for e in bm_dual.edges
            if e.is_boundary and all(v in ext_verts1 for v in e.verts)
        ]

        if boundary_edges_2:
            res_ext2 = bmesh.ops.extrude_edge_only(
                bm_dual, edges=boundary_edges_2
            )
            geom2 = res_ext2.get("geom", [])
            ext_verts2 = [
                g for g in geom2 if isinstance(g, bmesh.types.BMVert)
            ]
            ext_faces2 = [
                g for g in geom2 if isinstance(g, bmesh.types.BMFace)
            ]
            base_faces.extend(ext_faces2)

            for v in ext_verts2:
                v.co.z += 0.06  # Recess cavity inwards/upwards
                v.co.x *= 0.5
                v.co.y *= 0.5

            boundary_edges_3 = [
                e
                for e in bm_dual.edges
                if e.is_boundary and all(v in ext_verts2 for v in e.verts)
            ]
            if boundary_edges_3:
                res_cap = bmesh.ops.contextual_create(
                    bm_dual, geom=boundary_edges_3
                )
                cap_faces = [
                    g
                    for g in res_cap.get("faces", [])
                    if isinstance(g, bmesh.types.BMFace)
                ]
                base_faces.extend(cap_faces)

    # Material assignment indices (0 = White skeleton, 1 = Dark undercut cavity)
    for f in bm_dual.faces:
        if f in base_faces:
            f.material_index = 1
        else:
            f.material_index = 0

    # -------------------------------------------------------------
    # 5. Object Creation & Alignment
    # -------------------------------------------------------------
    mesh = bpy.data.meshes.new("CoralDomeMesh")
    bm_dual.to_mesh(mesh)
    bm_dual.free()

    obj = bpy.data.objects.new("CoralDome", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Set smooth shading
    for p in mesh.polygons:
        p.use_smooth = True

    # Shift mesh so the lowest point sits exactly at Z = 0
    min_z = min((v.co.z for v in mesh.vertices), default=0)
    for v in mesh.vertices:
        v.co.z -= min_z

    # -------------------------------------------------------------
    # 6. Materials (White Coral Skeleton + Dark Cavity)
    # -------------------------------------------------------------
    mat_coral = bpy.data.materials.new(name="CoralSkeleton")
    mat_coral.use_nodes = True
    nodes = mat_coral.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.96, 0.95, 0.93, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.75
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.15
        elif "Subsurface" in bsdf.inputs:
            bsdf.inputs["Subsurface"].default_value = 0.15

    mat_base = bpy.data.materials.new(name="CoralBaseDark")
    mat_base.use_nodes = True
    nodes_b = mat_base.node_tree.nodes
    bsdf_b = nodes_b.get("Principled BSDF")
    if bsdf_b:
        bsdf_b.inputs["Base Color"].default_value = (0.04, 0.04, 0.04, 1.0)
        bsdf_b.inputs["Roughness"].default_value = 0.95

    obj.data.materials.append(mat_coral)
    obj.data.materials.append(mat_base)

    # -------------------------------------------------------------
    # 7. Modifiers (Subdivision Surface + Micro-displacement)
    # -------------------------------------------------------------
    subsurf = obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    tex = bpy.data.textures.new(name="CoralMicroNoise", type="VORONOI")
    tex.noise_scale = 0.08
    tex.intensity = 0.5

    disp = obj.modifiers.new(name="MicroDisplace", type="DISPLACE")
    disp.texture = tex
    disp.strength = 0.012
    disp.mid_level = 0.5


create_coral_structure()