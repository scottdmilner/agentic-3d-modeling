import bpy
import bmesh
import mathutils
import math

def create_honeycomb_coral():
    # 1. Clear existing scene objects
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    bm = bmesh.new()

    # 2. Create Base Quad Grid
    segments = 20
    bmesh.ops.create_grid(bm, x_segments=segments, y_segments=segments, size=2.0)

    # 3. Map Flat Quad Grid into an Organic Dome Form
    for v in bm.verts:
        x, y = v.co.x, v.co.y
        # Square to disk mapping for uniform vertex distribution
        u = x * math.sqrt(max(0.0, 1.0 - (y * y) / 2.0))
        v_y = y * math.sqrt(max(0.0, 1.0 - (x * x) / 2.0))
        r2 = min(1.0, u * u + v_y * v_y)
        z = math.sqrt(max(0.0, 1.0 - r2))

        # Scale to organic dome proportions
        vx = u * 1.5 * 1.25
        vy = v_y * 1.5 * 1.10
        vz = z * 1.5 * 0.70

        # Organic low-frequency noise displacement for dome asymmetry
        if z > 0.02:
            p = mathutils.Vector((vx, vy, vz))
            n_val = mathutils.noise.noise(p * 1.2)
            dir_v = p.normalized()
            disp = dir_v * (n_val * 0.16 * z)
            vx += disp.x
            vy += disp.y
            vz += disp.z

        v.co = mathutils.Vector((vx, vy, max(0.0, vz)))

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # 4. Extrude Outer Boundary Downward and Build Flat Quad Base Cap
    boundary_edges = [e for e in bm.edges if e.is_boundary]
    res1 = bmesh.ops.extrude_edge_ring(bm, edges=boundary_edges)
    new_verts1 = [v for v in res1['geom'] if isinstance(v, bmesh.types.BMVert)]
    for v in new_verts1:
        v.co.z = -0.05

    # Concentric quad rings sealing bottom base cleanly
    for factor in [0.75, 0.45, 0.15]:
        b_edges = [e for e in bm.edges if e.is_boundary]
        if not b_edges:
            break
        res_in = bmesh.ops.extrude_edge_ring(bm, edges=b_edges)
        v_in = [v for v in res_in['geom'] if isinstance(v, bmesh.types.BMVert)]
        for v in v_in:
            v.co.x *= factor
            v.co.y *= factor
            v.co.z = -0.05

    b_edges = [e for e in bm.edges if e.is_boundary]
    if b_edges:
        bmesh.ops.holes_fill(bm, edges=b_edges)

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    # 5. Detail Pitted Honeycomb Cells & Small Polyp Clusters
    top_faces = [
        f for f in bm.faces
        if f.calc_center_median().z > 0.05 and f.normal.z > -0.1
    ]

    for f in top_faces:
        if not f.is_valid:
            continue

        area = f.calc_area()
        scale = math.sqrt(area)

        # Step A: Outer cell rim wall inset
        res1 = bmesh.ops.inset_individual(bm, faces=[f], thickness=scale * 0.16, use_even_offset=True)
        if not res1['faces']:
            continue
        pit_face = res1['faces'][0]

        # Extrude pit floor inward
        norm = pit_face.normal.copy().normalized()
        depth = scale * 0.36
        for v in pit_face.verts:
            v.co -= norm * depth

        # Step B: Central polyp bump inset
        res2 = bmesh.ops.inset_individual(bm, faces=[pit_face], thickness=scale * 0.22, use_even_offset=True)
        if not res2['faces']:
            continue
        polyp_face = res2['faces'][0]

        # Pull polyp center bump upward
        bump_h = scale * 0.24
        for v in polyp_face.verts:
            v.co += norm * bump_h

        # Step C: Inner polyp mouth pit inset
        res3 = bmesh.ops.inset_individual(bm, faces=[polyp_face], thickness=scale * 0.20, use_even_offset=True)
        if not res3['faces']:
            continue
        mouth_face = res3['faces'][0]

        # Push polyp mouth inward
        mouth_d = scale * 0.14
        for v in mouth_face.verts:
            v.co -= norm * mouth_d

        # Micro-texture jitter for natural organic polyp cluster detail
        for v in mouth_face.verts:
            nz = mathutils.noise.noise(v.co * 10.0) * scale * 0.08
            v.co += norm * nz

    # 6. Align Flattened Base to Ground Level (Z = 0)
    bm.verts.ensure_lookup_table()
    min_z = min(v.co.z for v in bm.verts)
    for v in bm.verts:
        v.co.z -= min_z

    bm.normal_update()

    # 7. Convert to Mesh Object
    mesh = bpy.data.meshes.new("HoneycombCoralMesh")
    bm.to_mesh(mesh)
    bm.free()

    coral_obj = bpy.data.objects.new("HoneycombCoral", mesh)
    bpy.context.collection.objects.link(coral_obj)
    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)

    # 8. Set Smooth Shading and Add Subdivision Surface Modifier
    bpy.ops.object.shade_smooth()

    subsurf = coral_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

create_honeycomb_coral()