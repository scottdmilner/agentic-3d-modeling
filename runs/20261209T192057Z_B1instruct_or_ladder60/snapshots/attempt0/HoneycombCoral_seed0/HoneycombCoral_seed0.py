import bpy
import bmesh
import mathutils
import math

def create_honeycomb_coral():
    # 1. Clear existing scene objects
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    # 2. Build Base Triangular Sphere Mesh
    bm_orig = bmesh.new()
    bmesh.ops.create_icosphere(bm_orig, subdivisions=3, radius=1.2)
    
    # Deform sphere into an organic dome shape
    for v in bm_orig.verts:
        p = v.co.copy()
        # Flatten Z slightly and scale X/Y for a natural, slightly irregular dome
        p.x *= 1.15
        p.y *= 1.05
        p.z *= 0.72
        
        # Add organic low-frequency noise displacement
        noise_vec = mathutils.noise.noise_vector(p * 1.1)
        p += noise_vec * 0.12
        v.co = p

    bm_orig.verts.ensure_lookup_table()
    bm_orig.faces.ensure_lookup_table()

    # 3. Construct Dual Mesh (Hexagonal Honeycomb Structure)
    bm_dual = bmesh.new()
    face_centroids = {f: f.calc_center_median() for f in bm_orig.faces}
    dual_verts = {f: bm_dual.verts.new(center) for f, center in face_centroids.items()}
    bm_dual.verts.ensure_lookup_table()

    for v in bm_orig.verts:
        faces = list(v.link_faces)
        if len(faces) < 3:
            continue
        
        # Order surrounding faces cyclically around vertex
        ordered_faces = [faces[0]]
        curr_f = faces[0]
        
        while len(ordered_faces) < len(faces):
            v_edges = [e for e in curr_f.edges if v in e.verts]
            next_f = None
            for e in v_edges:
                for f in e.link_faces:
                    if f in faces and f not in ordered_faces:
                        next_f = f
                        break
                if next_f:
                    break
            if next_f:
                ordered_faces.append(next_f)
                curr_f = next_f
            else:
                break

        if len(ordered_faces) >= 3:
            d_verts = [dual_verts[f] for f in ordered_faces if f in dual_verts]
            if len(d_verts) >= 3:
                try:
                    bm_dual.faces.new(d_verts)
                except ValueError:
                    pass

    bm_orig.free()

    bm_dual.verts.ensure_lookup_table()
    bm_dual.faces.ensure_lookup_table()
    
    # Ensure consistent outward normals
    bmesh.ops.reorient_face_normals(bm_dual, faces=bm_dual.faces)
    for f in bm_dual.faces:
        if f.normal.dot(f.calc_center_median()) < 0:
            f.normal_flip()

    # 4. Flatten Bottom Base
    z_cut = -0.22
    bmesh.ops.bisect_plane(
        bm_dual,
        geom=bm_dual.verts[:] + bm_dual.edges[:] + bm_dual.faces[:],
        plane_co=(0, 0, z_cut),
        plane_no=(0, 0, -1),
        clear_outer=True
    )

    # Fill bottom boundary hole
    boundary_edges = [e for e in bm_dual.edges if e.is_boundary]
    if boundary_edges:
        bmesh.ops.holes_fill(bm_dual, edges=boundary_edges)

    bm_dual.verts.ensure_lookup_table()
    bm_dual.faces.ensure_lookup_table()

    # 5. Detail Pitted Honeycomb Cells & Polyp Centers
    cell_faces = [
        f for f in bm_dual.faces 
        if f.calc_center_median().z > z_cut + 0.05 and f.normal.z > -0.25 and len(f.verts) >= 4
    ]

    for f in cell_faces:
        if not f.is_valid:
            continue
            
        # Outer cell wall inset
        res1 = bmesh.ops.inset_individual(bm_dual, faces=[f], thickness=0.022, use_even_offset=True)
        if not res1['faces']:
            continue
        pit_face = res1['faces'][0]
        
        # Extrude cell floor inward
        norm = pit_face.normal.copy().normalized()
        for v in pit_face.verts:
            v.co -= norm * 0.065
            
        # Inset for central polyp cluster
        res2 = bmesh.ops.inset_individual(bm_dual, faces=[pit_face], thickness=0.015, use_even_offset=True)
        if not res2['faces']:
            continue
        polyp_face = res2['faces'][0]
        
        # Pull central polyp bump upward
        for v in polyp_face.verts:
            v.co += norm * 0.025
            
        # Inner polyp center pit
        res3 = bmesh.ops.inset_individual(bm_dual, faces=[polyp_face], thickness=0.006, use_even_offset=True)
        if res3['faces']:
            mouth_face = res3['faces'][0]
            for v in mouth_face.verts:
                v.co -= norm * 0.010

    # Align lowest vertex to ground level (Z = 0)
    bm_dual.verts.ensure_lookup_table()
    min_z = min(v.co.z for v in bm_dual.verts)
    for v in bm_dual.verts:
        v.co.z -= min_z

    bmesh.ops.reorient_face_normals(bm_dual, faces=bm_dual.faces)

    # 6. Create Mesh & Object
    mesh = bpy.data.meshes.new("HoneycombCoralMesh")
    bm_dual.to_mesh(mesh)
    bm_dual.free()

    coral_obj = bpy.data.objects.new("HoneycombCoral", mesh)
    bpy.context.collection.objects.link(coral_obj)
    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)

    # Set Smooth Shading
    bpy.ops.object.shade_smooth()

    # 7. Add Modifiers for Organic Curves & Weathered Roughness
    # Subdivision Surface
    subsurf = coral_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Displace for sponge-like microscopic porosity
    disp = coral_obj.modifiers.new(name="PorousTexture", type='DISPLACE')
    tex = bpy.data.textures.new(name="CoralDisplaceTex", type='CLOUDS')
    tex.noise_scale = 0.06
    tex.noise_depth = 3
    disp.texture = tex
    disp.strength = 0.012
    disp.mid_level = 0.5

    # 8. Create & Assign Material (Warm Sandy Beige with Muted Greenish Deep Pits)
    mat = bpy.data.materials.new(name="HoneycombCoralMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out_node = nodes.new('ShaderNodeOutputMaterial')
    out_node.location = (800, 0)

    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.location = (500, 0)
    bsdf.inputs['Roughness'].default_value = 0.92  # Dry stony/coral finish

    # Ambient Occlusion node detects cell depth/pits
    ao = nodes.new('ShaderNodeAmbientOcclusion')
    ao.location = (-400, 150)
    ao.inputs['Distance'].default_value = 0.12
    ao.inputs['Samples'].default_value = 16

    # Color Ramp mapping deep pits to muted green and outer walls to sandy beige
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.location = (-100, 150)
    
    # Deep pits: muted greenish/olive tint
    ramp.color_ramp.elements[0].position = 0.20
    ramp.color_ramp.elements[0].color = (0.26, 0.32, 0.21, 1.0)
    
    # Mid depth: weathered sandy olive
    elem_mid = ramp.color_ramp.elements.new(0.50)
    elem_mid.color = (0.64, 0.58, 0.45, 1.0)
    
    # Cell rims/ridges: warm sandy beige
    ramp.color_ramp.elements[1].position = 0.82
    ramp.color_ramp.elements[1].color = (0.86, 0.77, 0.63, 1.0)

    # Microscopic surface bump for weathered organic feel
    noise_bump = nodes.new('ShaderNodeTexNoise')
    noise_bump.location = (-400, -200)
    noise_bump.inputs['Scale'].default_value = 50.0
    noise_bump.inputs['Detail'].default_value = 6.0
    noise_bump.inputs['Roughness'].default_value = 0.75

    bump = nodes.new('ShaderNodeBump')
    bump.location = (100, -200)
    bump.inputs['Strength'].default_value = 0.15
    bump.inputs['Distance'].default_value = 0.012

    # Link shader node setup
    links.new(ao.outputs['AO'], ramp.inputs[0])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    links.new(noise_bump.outputs['Factor'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    links.new(bsdf.outputs['BSDF'], out_node.inputs['Surface'])

    coral_obj.data.materials.append(mat)

create_honeycomb_coral()