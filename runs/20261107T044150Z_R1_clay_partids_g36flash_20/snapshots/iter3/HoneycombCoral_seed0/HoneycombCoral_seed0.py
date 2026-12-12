import bpy
import bmesh
import math
import random
import mathutils
from mathutils import Vector

random.seed(42)

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

def get_node_socket(node, is_output, possible_names):
    sockets = node.outputs if is_output else node.inputs
    for name in possible_names:
        if name in sockets:
            return sockets[name]
    return sockets[0]

def create_coral_material():
    mat = bpy.data.materials.new(name="HoneycombCoralMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new(type='ShaderNodeOutputMaterial')
    principled = nodes.new(type='ShaderNodeBsdfPrincipled')
    links.new(get_node_socket(principled, True, ['BSDF']), get_node_socket(output, False, ['Surface']))

    # Ambient Occlusion node for darkening deep corallite pits
    ao_node = nodes.new(type='ShaderNodeAmbientOcclusion')
    if 'Distance' in ao_node.inputs:
        ao_node.inputs['Distance'].default_value = 0.3

    # Noise node for organic weathered mottling
    noise_node = nodes.new(type='ShaderNodeTexNoise')
    if 'Scale' in noise_node.inputs:
        noise_node.inputs['Scale'].default_value = 8.0
    if 'Detail' in noise_node.inputs:
        noise_node.inputs['Detail'].default_value = 4.0
    if 'Roughness' in noise_node.inputs:
        noise_node.inputs['Roughness'].default_value = 0.6

    math_mult = nodes.new(type='ShaderNodeMath')
    math_mult.operation = 'MULTIPLY'
    links.new(get_node_socket(noise_node, True, ['Factor', 'Fac']), math_mult.inputs[0])
    math_mult.inputs[1].default_value = 0.25

    math_add = nodes.new(type='ShaderNodeMath')
    math_add.operation = 'ADD'
    links.new(get_node_socket(ao_node, True, ['AO', 'Color']), math_add.inputs[0])
    links.new(math_mult.outputs['Value'], math_add.inputs[1])

    # Color Ramp for warm sandy beige with muted greenish pits
    ramp = nodes.new(type='ShaderNodeValToRGB')
    ramp.color_ramp.interpolation = 'LINEAR'
    
    # Deep pits: Muted greenish olive tint
    ramp.color_ramp.elements[0].position = 0.12
    ramp.color_ramp.elements[0].color = (0.20, 0.28, 0.20, 1.0)
    
    # Pit slopes: Weathered mossy tan
    e1 = ramp.color_ramp.elements.new(0.38)
    e1.color = (0.48, 0.44, 0.33, 1.0)
    
    # Cell walls: Warm sandy beige
    e2 = ramp.color_ramp.elements.new(0.68)
    e2.color = (0.82, 0.73, 0.56, 1.0)
    
    # Wall peaks: Light warm sand highlight
    ramp.color_ramp.elements[-1].position = 0.92
    ramp.color_ramp.elements[-1].color = (0.92, 0.84, 0.70, 1.0)

    links.new(math_add.outputs['Value'], get_node_socket(ramp, False, ['Factor', 'Fac']))
    links.new(get_node_socket(ramp, True, ['Color']), get_node_socket(principled, False, ['Base Color', 'Color']))

    # Rough organic surface
    if 'Roughness' in principled.inputs:
        principled.inputs['Roughness'].default_value = 0.85

    # Fine bump map for porous micro-texture
    bump = nodes.new(type='ShaderNodeBump')
    if 'Strength' in bump.inputs:
        bump.inputs['Strength'].default_value = 0.18
    if 'Distance' in bump.inputs:
        bump.inputs['Distance'].default_value = 0.02

    micro_noise = nodes.new(type='ShaderNodeTexNoise')
    if 'Scale' in micro_noise.inputs:
        micro_noise.inputs['Scale'].default_value = 45.0
    if 'Detail' in micro_noise.inputs:
        micro_noise.inputs['Detail'].default_value = 5.0

    links.new(get_node_socket(micro_noise, True, ['Factor', 'Fac']), get_node_socket(bump, False, ['Height']))
    links.new(get_node_socket(bump, True, ['Normal']), get_node_socket(principled, False, ['Normal']))

    return mat

def get_ordered_faces_around_vert(v):
    l_faces = list(v.link_faces)
    if len(l_faces) < 3:
        return []
    
    edge_faces = {}
    for e in v.link_edges:
        edge_faces[e] = [f for f in e.link_faces if f in l_faces]
    
    start_face = l_faces[0]
    ordered = [start_face]
    visited = {start_face}
    
    curr_face = start_face
    for _ in range(len(l_faces) - 1):
        next_found = False
        for e in curr_face.edges:
            if v in e.verts:
                for f in edge_faces.get(e, []):
                    if f not in visited:
                        visited.add(f)
                        ordered.append(f)
                        curr_face = f
                        next_found = True
                        break
            if next_found:
                break
        if not next_found:
            break
            
    if len(ordered) >= 3:
        return ordered
    return []

def create_honeycomb_coral():
    clear_scene()

    # Step 1: Base Icosphere Dome
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.8)
    
    bm.verts.ensure_lookup_table()
    for v in bm.verts:
        # Flatten Z slightly to form dome
        v.co.z *= 0.65
        v.co.z += 0.4
        
        # Organic deformation
        disp = mathutils.noise.noise(v.co * 1.4) * 0.20
        v.co += v.co.normalized() * disp

    # Remove lower verts to flatten bottom base
    verts_to_remove = [v for v in bm.verts if v.co.z < 0.08]
    bmesh.ops.delete(bm, geom=verts_to_remove, context='VERTS')
    
    bm.faces.ensure_lookup_table()
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    
    # Triangulate for consistent dual generation
    tris = [f for f in bm.faces if len(f.verts) != 3]
    if tris:
        bmesh.ops.triangulate(bm, faces=tris)
        
    # Step 2: Convert Triangular Base to Dual Mesh (Irregular Honeycomb Cells)
    bm_dual = bmesh.new()
    face_centers = {f: f.calc_center_median() for f in bm.faces}
    vert_map = {f: bm_dual.verts.new(face_centers[f]) for f in bm.faces}
    
    for v in bm.verts:
        if v.is_boundary:
            continue
        ordered_faces = get_ordered_faces_around_vert(v)
        if len(ordered_faces) < 3:
            continue
            
        dual_verts = [vert_map[f] for f in ordered_faces]
        
        clean_verts = []
        for dv in dual_verts:
            if not clean_verts or dv != clean_verts[-1]:
                clean_verts.append(dv)
        if len(clean_verts) >= 3 and clean_verts[0] == clean_verts[-1]:
            clean_verts.pop()
            
        if len(clean_verts) >= 3:
            try:
                bm_dual.faces.new(clean_verts)
            except ValueError:
                pass

    bm.free()
    
    bm_dual.faces.ensure_lookup_table()
    bm_dual.verts.ensure_lookup_table()
    bm_dual.edges.ensure_lookup_table()
    
    # Step 3: Model Corallite Cell Pits
    cell_faces = list(bm_dual.faces)
    
    res_inset1 = bmesh.ops.inset_individual(
        bm_dual, 
        faces=cell_faces, 
        thickness=0.038, 
        depth=0, 
        use_even_offset=True
    )
    
    inner_pit_faces = res_inset1.get('faces', [])
    if not inner_pit_faces:
        inner_pit_faces = [f for f in bm_dual.faces if f not in cell_faces]
        
    # Extrude pit centers inward
    res_ext1 = bmesh.ops.extrude_face_region(bm_dual, geom=inner_pit_faces)
    extruded_faces = [elem for elem in res_ext1['geom'] if isinstance(elem, bmesh.types.BMFace)]
    
    for f in extruded_faces:
        f.normal_update()
        bmesh.ops.translate(bm_dual, vec=-f.normal * 0.065, verts=f.verts)
        center = f.calc_center_median()
        for v in f.verts:
            v.co = center + (v.co - center) * 0.65

    # Step 4: Central Bumpy Polyp Clusters inside Pits
    bm_dual.faces.ensure_lookup_table()
    if extruded_faces:
        res_inset2 = bmesh.ops.inset_individual(
            bm_dual, 
            faces=extruded_faces, 
            thickness=0.02, 
            depth=0
        )
        polyp_faces = res_inset2.get('faces', [])
        
        if polyp_faces:
            res_ext2 = bmesh.ops.extrude_face_region(bm_dual, geom=polyp_faces)
            polyp_tops = [elem for elem in res_ext2['geom'] if isinstance(elem, bmesh.types.BMFace)]
            for f in polyp_tops:
                f.normal_update()
                bmesh.ops.translate(bm_dual, vec=f.normal * 0.035, verts=f.verts)
                jitter = Vector((random.uniform(-0.004, 0.004) for _ in range(3)))
                bmesh.ops.translate(bm_dual, vec=jitter, verts=f.verts)
                center = f.calc_center_median()
                for v in f.verts:
                    v.co = center + (v.co - center) * 0.55

    # Step 5: Sponge-like Micro Surface Distortion
    bm_dual.verts.ensure_lookup_table()
    for v in bm_dual.verts:
        n1 = mathutils.noise.noise(v.co * 6.0) * 0.016
        n2 = mathutils.noise.noise(v.co * 18.0) * 0.006
        v.co += v.normal * (n1 + n2)

    # Step 6: Flatten Rim & Cap Bottom Base
    boundary_edges = [e for e in bm_dual.edges if e.is_boundary]
    if boundary_edges:
        res_b = bmesh.ops.extrude_edge_only(bm_dual, edges=boundary_edges)
        b_verts = [elem for elem in res_b['geom'] if isinstance(elem, bmesh.types.BMVert)]
        for v in b_verts:
            v.co.z = 0.0
            
        center_vert = bm_dual.verts.new(Vector((0.0, 0.0, 0.0)))
        new_boundary_edges = [e for e in bm_dual.edges if e.is_boundary]
        for e in new_boundary_edges:
            try:
                bm_dual.faces.new([e.verts[0], e.verts[1], center_vert])
            except ValueError:
                pass

    # Ensure correct face orientations
    bmesh.ops.reorient_faces(bm_dual, faces=bm_dual.faces)

    # Step 7: Create Final Mesh Object & Apply Modifiers
    mesh_data = bpy.data.meshes.new("HoneycombCoralMesh")
    bm_dual.to_mesh(mesh_data)
    bm_dual.free()
    
    coral_obj = bpy.data.objects.new("HoneycombCoral", mesh_data)
    bpy.context.scene.collection.objects.link(coral_obj)
    
    # Smooth shading
    mesh_data.shade_smooth()
    
    # Subdivision surface for organic rounded corallite walls
    subd_mod = coral_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subd_mod.levels = 2
    subd_mod.render_levels = 2
    
    # Assign procedural coral material
    mat = create_coral_material()
    coral_obj.data.materials.append(mat)
    
    return coral_obj

create_honeycomb_coral()