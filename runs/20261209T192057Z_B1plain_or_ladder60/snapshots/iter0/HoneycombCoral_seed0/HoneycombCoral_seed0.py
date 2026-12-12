import bpy
import bmesh
import mathutils
import math
import random

def create_honeycomb_coral():
    # Clear existing scene
    bpy.ops.wm.read_factory_settings(use_empty=True)

    # Create mesh and object
    mesh = bpy.data.meshes.new("HoneycombCoralMesh")
    obj = bpy.data.objects.new("HoneycombCoral", mesh)

    # Link to scene collection
    scene = bpy.context.scene
    scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    bm = bmesh.new()

    # Create base icosphere for dome shape
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.5)

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Deform icosphere into an organic dome shape with a flattened base
    random.seed(42)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z

        # Proportions: wider dome shape
        x *= 1.35
        y *= 1.25
        z *= 0.85

        # Organic macro-distortion (asymmetrical growth pattern)
        r = math.sqrt(x*x + y*y)
        angle = math.atan2(y, x)
        noise1 = 0.07 * math.sin(3 * angle) * math.cos(2 * z)
        noise2 = 0.04 * math.cos(5 * angle + r)
        
        x += x * (noise1 + noise2)
        y += y * (noise1 + noise2)
        z += 0.05 * math.sin(3 * r)

        # Flatten bottom base
        if z < -0.2:
            z = -0.2 + (z + 0.2) * 0.08
        elif z < 0.1:
            z *= 0.5

        v.co = mathutils.Vector((x, y, z))

    # Shift Z so lowest point sits on Z = 0
    min_z = min(v.co.z for v in bm.verts)
    for v in bm.verts:
        v.co.z -= min_z
        if v.co.z < 0.04:
            v.co.z = 0.0

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Bevel vertices to transform vertex junctions into polygonal/hexagonal cells
    bm.verts.ensure_lookup_table()
    bmesh.ops.bevel(
        bm,
        geom=list(bm.verts),
        offset=0.12,
        affect='VERTICES'
    )

    # Select faces on the upper dome (excluding flat bottom base)
    bm.faces.ensure_lookup_table()
    top_faces = [f for f in bm.faces if f.calc_center_median().z > 0.08 and f.normal.z > -0.2]

    # Step 1: Inset individual faces to form cell outer rims/walls
    res1 = bmesh.ops.inset_individual(
        bm,
        faces=top_faces,
        thickness=0.025,
        depth=0.0,
        use_even_offset=True
    )

    # Step 2: Push cell centers inward to create deep pitted cavities
    pit_faces = [f for f in res1['faces'] if f.is_valid and f.calc_center_median().z > 0.06]
    res2 = bmesh.ops.inset_individual(
        bm,
        faces=pit_faces,
        thickness=0.02,
        depth=-0.075,
        use_even_offset=True
    )

    # Step 3: Raise small central polyp cluster/bump inside each pitted cell
    floor_faces = [f for f in res2['faces'] if f.is_valid and f.calc_center_median().z > 0.03]
    res3 = bmesh.ops.inset_individual(
        bm,
        faces=floor_faces,
        thickness=0.035,
        depth=0.03,
        use_even_offset=True
    )

    # Add fine micro-jitter to vertices for a rough, porous sponge surface texture
    bm.verts.ensure_lookup_table()
    for v in bm.verts:
        if v.co.z > 0.05:
            jitter = random.uniform(-0.007, 0.007)
            v.co += v.normal * jitter

    # Push bmesh to mesh
    bm.to_mesh(mesh)
    bm.free()

    # Enable smooth shading for all polygons
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Add Subdivision Surface Modifier for smooth organic cell walls
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

create_honeycomb_coral()