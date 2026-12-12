import bpy
import bmesh
import math

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_materials():
    # 1. Outer Hammered Ceramic Material (Procedural Voronoi Bump)
    mat_outer = bpy.data.materials.new(name="Outer_Hammered_Ceramic")
    mat_outer.use_nodes = True
    nodes_o = mat_outer.node_tree.nodes
    links_o = mat_outer.node_tree.links
    nodes_o.clear()

    output_o = nodes_o.new('ShaderNodeOutputMaterial')
    bsdf_o = nodes_o.new('ShaderNodeBsdfPrincipled')
    bsdf_o.inputs['Base Color'].default_value = (0.94, 0.94, 0.95, 1.0)
    bsdf_o.inputs['Roughness'].default_value = 0.25

    tex_coord = nodes_o.new('ShaderNodeTexCoord')
    voronoi = nodes_o.new('ShaderNodeTexVoronoi')
    voronoi.feature = 'F1'
    voronoi.inputs['Scale'].default_value = 45.0

    bump = nodes_o.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.40
    bump.inputs['Distance'].default_value = 0.01

    links_o.new(tex_coord.outputs['Object'], voronoi.inputs['Vector'])
    links_o.new(voronoi.outputs['Distance'], bump.inputs['Height'])
    links_o.new(bump.outputs['Normal'], bsdf_o.inputs['Normal'])
    links_o.new(bsdf_o.outputs['BSDF'], output_o.inputs['Surface'])

    # 2. Inner Glossy Ceramic Material
    mat_inner = bpy.data.materials.new(name="Inner_Glossy_Ceramic")
    mat_inner.use_nodes = True
    nodes_i = mat_inner.node_tree.nodes
    bsdf_i = nodes_i.get("Principled BSDF")
    if bsdf_i:
        bsdf_i.inputs['Base Color'].default_value = (0.96, 0.96, 0.97, 1.0)
        bsdf_i.inputs['Roughness'].default_value = 0.04

    # 3. Polished Chrome Material
    mat_chrome = bpy.data.materials.new(name="Chrome_Metal")
    mat_chrome.use_nodes = True
    nodes_c = mat_chrome.node_tree.nodes
    bsdf_c = nodes_c.get("Principled BSDF")
    if bsdf_c:
        bsdf_c.inputs['Base Color'].default_value = (0.90, 0.90, 0.92, 1.0)
        bsdf_c.inputs['Metallic'].default_value = 1.0
        bsdf_c.inputs['Roughness'].default_value = 0.05

    return mat_outer, mat_inner, mat_chrome

def build_bathtub():
    clear_scene()
    mat_outer, mat_inner, mat_chrome = create_materials()

    mesh = bpy.data.meshes.new("FreestandingBathtubMesh")
    obj = bpy.data.objects.new("FreestandingBathtub", mesh)
    bpy.context.scene.collection.objects.link(obj)

    obj.data.materials.append(mat_outer) # Mat Index 0: Outer Hammered
    obj.data.materials.append(mat_inner) # Mat Index 1: Inner Glossy

    bm = bmesh.new()
    N_THETA = 64
    rings_data = []

    # 1. Base Plinth (Outer)
    rings_data.append((0.000, 0.620, 0.310, 0.00, 0)) # bottom edge
    rings_data.append((0.035, 0.630, 0.315, 0.00, 0)) # top plinth edge
    rings_data.append((0.042, 0.585, 0.2925, 0.00, 0)) # recessed step

    # 2. Outer Flaring Body (Outer Hammered)
    N_OUTER = 16
    for i in range(1, N_OUTER + 1):
        t = i / float(N_OUTER)
        z = 0.042 + t * (0.600 - 0.042)
        flare = math.sin(t * math.pi / 2.0)**0.85
        rx = 0.585 + (0.835 - 0.585) * flare
        ry = 0.2925 + (0.4175 - 0.2925) * flare
        sweep = t * t
        rings_data.append((z, rx, ry, sweep, 0))

    # 3. Flat Rim (Glossy Inner Material)
    rings_data.append((0.600, 0.835, 0.4175, 1.00, 1))
    rings_data.append((0.600, 0.770, 0.3525, 1.00, 1))

    # 4. Inner Bowl Flaring Down (Glossy Inner Material)
    N_INNER = 16
    for i in range(1, N_INNER + 1):
        t = 1.0 - (i / float(N_INNER))
        z = 0.075 + t * (0.600 - 0.075)
        curve = t**0.70
        rx = 0.440 + (0.770 - 0.440) * curve
        ry = 0.190 + (0.3525 - 0.190) * curve
        sweep = t * t
        rings_data.append((z, rx, ry, sweep, 1))

    # 5. Inner Floor & Drain Ring
    rings_data.append((0.070, 0.350, 0.150, 0.00, 1))
    rings_data.append((0.062, 0.220, 0.100, 0.00, 1))
    rings_data.append((0.055, 0.110, 0.065, 0.00, 1))
    rings_data.append((0.048, 0.045, 0.045, 0.00, 1))

    # Construct Vertices
    ring_verts = []
    for z_base, rx, ry, sweep, mat_idx in rings_data:
        current_ring = []
        for j in range(N_THETA):
            theta = j * (2.0 * math.pi / N_THETA)
            x = rx * math.cos(theta)
            y = ry * math.sin(theta)
            z = z_base + sweep * 0.032 * math.cos(2.0 * theta)
            v = bm.verts.new((x, y, z))
            current_ring.append(v)
        ring_verts.append(current_ring)

    # Build Quad Faces with appropriate Material Assignment
    for r in range(len(ring_verts) - 1):
        ring1 = ring_verts[r]
        ring2 = ring_verts[r + 1]
        mat_idx = rings_data[r + 1][4]
        for j in range(N_THETA):
            j_next = (j + 1) % N_THETA
            v1, v2 = ring1[j], ring1[j_next]
            v3, v4 = ring2[j_next], ring2[j]
            f = bm.faces.new((v1, v2, v3, v4))
            f.material_index = mat_idx

    # Close Bottom Base Cap
    base_center_v = bm.verts.new((0.0, 0.0, 0.000))
    base_ring = ring_verts[0]
    for j in range(N_THETA):
        j_next = (j + 1) % N_THETA
        f = bm.faces.new((base_ring[j_next], base_ring[j], base_center_v))
        f.material_index = 0

    # Drain Recess Well
    drain_ring = ring_verts[-1]
    drain_recess_verts = []
    for j in range(N_THETA):
        theta = j * (2.0 * math.pi / N_THETA)
        x = 0.045 * math.cos(theta)
        y = 0.045 * math.sin(theta)
        v = bm.verts.new((x, y, 0.038))
        drain_recess_verts.append(v)

    for j in range(N_THETA):
        j_next = (j + 1) % N_THETA
        f = bm.faces.new((drain_ring[j], drain_ring[j_next], drain_recess_verts[j_next], drain_recess_verts[j]))
        f.material_index = 1

    drain_center_v = bm.verts.new((0.0, 0.0, 0.038))
    for j in range(N_THETA):
        j_next = (j + 1) % N_THETA
        f = bm.faces.new((drain_recess_verts[j], drain_recess_verts[j_next], drain_center_v))
        f.material_index = 1

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    # Smooth Shading
    for p in mesh.polygons:
        p.use_smooth = True

    # Subdivision Surface
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.render_levels = 2
    subsurf.levels = 2

    # Drain Stopper Detail
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.036,
        depth=0.008,
        location=(0.0, 0.0, 0.048)
    )
    stopper = bpy.context.active_object
    stopper.name = "DrainStopper"
    stopper.data.materials.append(mat_chrome)
    for p in stopper.data.polygons:
        p.use_smooth = True

    # Overflow Plate Detail
    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(0.0, 0.315, 0.505)
    )
    overflow = bpy.context.active_object
    overflow.name = "OverflowDrain"
    overflow.scale = (0.08, 0.006, 0.022)
    overflow.data.materials.append(mat_chrome)
    for p in overflow.data.polygons:
        p.use_smooth = True

    bev_of = overflow.modifiers.new(name="Bevel", type='BEVEL')
    bev_of.width = 0.002
    bev_of.segments = 2

    stopper.parent = obj
    overflow.parent = obj

    # Camera framing setup
    cam_data = bpy.data.cameras.new("Camera")
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj
    cam_obj.location = (1.9, -2.1, 1.6)

    track = cam_obj.constraints.new(type='TRACK_TO')
    track.target = obj
    track.track_axis = 'TRACK_NEGATIVE_Z'
    track.up_axis = 'UP_Y'

build_bathtub()