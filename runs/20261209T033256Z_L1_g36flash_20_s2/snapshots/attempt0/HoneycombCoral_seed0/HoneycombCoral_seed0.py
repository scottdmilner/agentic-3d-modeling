import math
import random
import bpy
import bmesh
import mathutils
import numpy as np
from scipy.spatial import ConvexHull

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_honeycomb_coral():
    # Set seed for reproducible organic generation
    np.random.seed(42)
    random.seed(42)

    # ---------------------------------------------------------
    # 1. Generate Dome Seed Points (Jittered Fibonacci Hemisphere)
    # ---------------------------------------------------------
    num_seeds = 280
    # phi maps from top of dome down to ~82 degrees
    phi = np.arccos(1.0 - 0.83 * np.linspace(0, 1, num_seeds))
    golden_ratio = (1.0 + 5.0**0.5) / 2.0
    theta = 2.0 * np.pi * golden_ratio * np.arange(num_seeds)

    # Apply organic jitter
    phi += np.random.uniform(-0.025, 0.025, num_seeds)
    theta += np.random.uniform(-0.04, 0.04, num_seeds)
    phi = np.clip(phi, 0.03, 1.43)

    # Scale to coral dome proportions
    R_xy = 1.75
    R_z = 1.15

    x = R_xy * np.sin(phi) * np.cos(theta)
    y = R_xy * np.sin(phi) * np.sin(theta)
    z = R_z * np.cos(phi)

    seed_pts = np.column_stack([x, y, z])

    # Add lower closure points to form a solid 3D Convex Hull
    bottom_pts = []
    num_bottom = 28
    for i in range(num_bottom):
        ang = 2.0 * np.pi * i / num_bottom
        bottom_pts.append([2.1 * np.cos(ang), 2.1 * np.sin(ang), -0.5])
    bottom_pts.append([0.0, 0.0, -0.8])

    all_pts = np.vstack([seed_pts, bottom_pts])
    hull = ConvexHull(all_pts)

    # Map vertices to simplices (triangles)
    vert_to_simplices = [[] for _ in range(len(all_pts))]
    for simplex_idx, simplex in enumerate(hull.simplices):
        for v in simplex:
            vert_to_simplices[v].append(simplex_idx)

    # Calculate dual vertices (face centroids)
    dual_verts = []
    for simplex in hull.simplices:
        pts_f = all_pts[simplex]
        centroid = np.mean(pts_f, axis=0)
        dual_verts.append(centroid)
    dual_verts = np.array(dual_verts)

    # ---------------------------------------------------------
    # 2. Build Honeycomb Polyhedral Dual BMesh
    # ---------------------------------------------------------
    bm = bmesh.new()
    bm_verts_dict = {}

    for i in range(num_seeds):
        simplices = vert_to_simplices[i]
        if len(simplices) < 3:
            continue

        seed_pos = seed_pts[i]
        seed_norm = seed_pos / np.linalg.norm(seed_pos)

        # Coordinate frame on local tangent plane
        up = np.array([0.0, 0.0, 1.0])
        if abs(np.dot(seed_norm, up)) > 0.85:
            up = np.array([1.0, 0.0, 0.0])
        u_axis = np.cross(up, seed_norm)
        u_axis /= np.linalg.norm(u_axis)
        v_axis = np.cross(seed_norm, u_axis)

        # Radial angle sorting around seed vector
        ordered_simplices = []
        for s_idx in simplices:
            dv = dual_verts[s_idx] - seed_pos
            u_val = np.dot(dv, u_axis)
            v_val = np.dot(dv, v_axis)
            angle = math.atan2(v_val, u_val)
            ordered_simplices.append((angle, s_idx))

        ordered_simplices.sort(key=lambda item: item[0])
        face_dual_indices = [s_idx for angle, s_idx in ordered_simplices]

        # Retrieve or create BMesh vertices
        bm_face_verts = []
        for d_idx in face_dual_indices:
            if d_idx not in bm_verts_dict:
                pos = dual_verts[d_idx]
                v_z = max(pos[2], 0.04)
                bm_v = bm.verts.new(mathutils.Vector((pos[0], pos[1], v_z)))
                bm_verts_dict[d_idx] = bm_v
            else:
                bm_v = bm_verts_dict[d_idx]
            bm_face_verts.append(bm_v)

        # Clean consecutive duplicates
        clean_verts = []
        for v in bm_face_verts:
            if not clean_verts or v != clean_verts[-1]:
                clean_verts.append(v)
        if len(clean_verts) >= 3 and clean_verts[0] == clean_verts[-1]:
            clean_verts.pop()

        if len(clean_verts) >= 3:
            try:
                bm.faces.new(clean_verts)
            except ValueError:
                pass

    bm.faces.ensure_lookup_table()
    bm.verts.ensure_lookup_table()

    # ---------------------------------------------------------
    # 3. Model Corallite Pits, Wall Ridges & Polyp Centers
    # ---------------------------------------------------------
    initial_faces = list(bm.faces)

    for face in initial_faces:
        normal = face.normal.copy()
        if normal.length < 1e-4:
            continue
        normal.normalize()

        # Step A: Inset for top wall ridge
        try:
            res = bmesh.ops.inset_individual(bm, faces=[face], thickness=0.045, use_even_offset=True)
            inner_faces = res['faces']
        except Exception:
            continue

        if not inner_faces:
            continue
        inner_face = inner_faces[0]

        # Elevate wall ridge vertices
        for v in face.verts:
            if v not in inner_face.verts:
                v.co += normal * 0.02

        # Step B: Extrude inner face down into pit (calyx)
        depth_vector = -normal * 0.14
        bmesh.ops.translate(bm, vec=depth_vector, verts=inner_face.verts)

        # Step C: Inset floor for polyp base
        try:
            res2 = bmesh.ops.inset_individual(bm, faces=[inner_face], thickness=0.035, use_even_offset=True)
            floor_faces = res2['faces']
        except Exception:
            continue

        if floor_faces:
            floor_face = floor_faces[0]
            # Extrude central polyp columella bump
            try:
                res3 = bmesh.ops.extrude_discrete_faces(bm, faces=[floor_face])
                columella_face = res3['faces'][0]
                bmesh.ops.translate(bm, vec=normal * 0.04, verts=columella_face.verts)
                bmesh.ops.scale(bm, vec=(0.55, 0.55, 0.55), verts=columella_face.verts)
            except Exception:
                pass

    bm.faces.ensure_lookup_table()
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()

    # ---------------------------------------------------------
    # 4. Form Flattened Base Rim & Bottom Sealing
    # ---------------------------------------------------------
    boundary_edges = [e for e in bm.edges if e.is_boundary]
    if boundary_edges:
        try:
            res_ext = bmesh.ops.extrude_edge_loop(bm, edges=boundary_edges)
            new_verts = [v for v in res_ext['geometry'] if isinstance(v, bmesh.types.BMVert)]
            for v in new_verts:
                v.co.z = 0.0

            # Extrude inward slightly to form a solid base rim
            new_edges = [e for e in res_ext['geometry'] if isinstance(e, bmesh.types.BMEdge)]
            bmesh.ops.edgeloop_fill(bm, edges=new_edges)
        except Exception:
            pass

    # ---------------------------------------------------------
    # 5. Apply Multi-Scale Organic Noise & Porous Texture
    # ---------------------------------------------------------
    for v in bm.verts:
        if v.co.z > 0.02:
            p = v.co * 3.2
            # Medium organic warping
            nx = mathutils.noise.noise(p)
            ny = mathutils.noise.noise(p + mathutils.Vector((12.5, 4.3, 8.1)))
            nz = mathutils.noise.noise(p + mathutils.Vector((5.1, 19.2, 3.4)))

            # High-frequency sponge texture
            p_micro = v.co * 16.0
            n_micro = mathutils.noise.noise(p_micro) * 0.009

            disp = mathutils.Vector((nx, ny, nz)) * 0.022 + v.normal * n_micro
            v.co += disp
        else:
            v.co.z = 0.0 # Keep base perfectly flattened

    # Reorient face normals
    bmesh.ops.reorient_face_normals(bm, faces=bm.faces)

    # Create Object
    mesh_data = bpy.data.meshes.new("HoneycombCoralMesh")
    bm.to_mesh(mesh_data)
    bm.free()

    coral_obj = bpy.data.objects.new("HoneycombCoral", mesh_data)
    bpy.context.collection.objects.link(coral_obj)
    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)

    # ---------------------------------------------------------
    # 6. Apply Subdivision Surface Modifier & Smooth Shading
    # ---------------------------------------------------------
    subsurf = coral_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Smooth shading
    for poly in mesh_data.polygons:
        poly.use_smooth = True

    # ---------------------------------------------------------
    # 7. Create Weathered Organic Shader Material
    # ---------------------------------------------------------
    mat = bpy.data.materials.new(name="HoneycombCoralMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    # Output Node
    node_output = nodes.new(type='ShaderNodeOutputMaterial')
    node_output.location = (700, 0)

    # Principled BSDF Node
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (350, 0)
    node_bsdf.inputs['Roughness'].default_value = 0.88

    if 'Subsurface Weight' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface Weight'].default_value = 0.05
    elif 'Subsurface' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface'].default_value = 0.05

    # Ambient Occlusion (Detects deep pitted cells vs outer ridges)
    node_ao = nodes.new(type='ShaderNodeAmbientOcclusion')
    node_ao.location = (-750, 180)
    node_ao.inputs['Distance'].default_value = 0.22

    # Noise Texture for organic color mottling
    node_noise_col = nodes.new(type='ShaderNodeTexNoise')
    node_noise_col.location = (-750, -120)
    node_noise_col.inputs['Scale'].default_value = 14.0
    node_noise_col.inputs['Detail'].default_value = 6.0
    node_noise_col.inputs['Roughness'].default_value = 0.65

    # ColorRamp (Maps depth to greenish pits and warm beige ridges)
    node_ramp = nodes.new(type='ShaderNodeValToRGB')
    node_ramp.location = (-320, 120)
    elements = node_ramp.color_ramp.elements

    # Pos 0.0 (Deepest Pits): Muted greenish tint
    elements[0].position = 0.20
    elements[0].color = (0.24, 0.32, 0.21, 1.0)

    # Pos 0.45 (Pit transition): Weathered mossy tan
    elem_mid = node_ramp.color_ramp.elements.new(0.48)
    elem_mid.color = (0.58, 0.53, 0.42, 1.0)

    # Pos 0.80 (Ridges): Warm sandy beige
    elements[1].position = 0.82
    elements[1].color = (0.86, 0.77, 0.64, 1.0)

    # Pos 0.96 (Exposed Ridge Top): Pale sandy ivory
    elem_hi = node_ramp.color_ramp.elements.new(0.96)
    elem_hi.color = (0.92, 0.86, 0.76, 1.0)

    links.new(node_ao.outputs['AO'], node_ramp.inputs['Fac'])
    links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])

    # Micro bump texture for sponge / porous surface roughness
    node_noise_bump = nodes.new(type='ShaderNodeTexNoise')
    node_noise_bump.location = (-600, -320)
    node_noise_bump.inputs['Scale'].default_value = 40.0
    node_noise_bump.inputs['Detail'].default_value = 8.0

    node_bump = nodes.new(type='ShaderNodeBump')
    node_bump.location = (-220, -320)
    node_bump.inputs['Strength'].default_value = 0.16
    node_bump.inputs['Distance'].default_value = 0.018

    links.new(node_noise_bump.outputs['Fac'], node_bump.inputs['Height'])
    links.new(node_bump.outputs['Normal'], node_bsdf.inputs['Normal'])
    links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])

    # Assign Material to Coral
    coral_obj.data.materials.append(mat)

    return coral_obj

# Execute Script
clear_scene()
coral = create_honeycomb_coral()