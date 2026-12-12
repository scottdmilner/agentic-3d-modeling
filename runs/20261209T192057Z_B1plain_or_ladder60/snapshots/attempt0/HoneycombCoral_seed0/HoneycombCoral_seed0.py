import bpy
import bmesh
import mathutils
import math
import random

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def build_honeycomb_coral():
    # 1. Clear existing objects
    clear_scene()

    # Create mesh and object
    mesh = bpy.data.meshes.new("HoneycombCoralMesh")
    obj = bpy.data.objects.new("HoneycombCoral", mesh)
    
    # Link object to scene collection
    scene = bpy.context.scene
    scene.collection.objects.link(obj)
    
    # Set active object
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # 2. Build Base Geometry using BMesh
    bm = bmesh.new()
    
    # Create an Icosphere as the initial volume (subdivision level 3 for good density)
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.6)
    
    # Random seed for repeatable organic variation
    rng = random.Random(42)

    # Transform sphere into a substantial dome shape with a flattened base
    bm.verts.ensure_lookup_table()
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        
        # Scale to form a wide dome (flattened Z, expanded XY)
        x *= 1.35
        y *= 1.25
        z *= 0.80

        # Add organic low-frequency distortion
        angle = math.atan2(y, x)
        dist = math.sqrt(x*x + y*y)
        r_offset = 0.07 * math.sin(3 * angle) * math.cos(2.5 * z) + 0.04 * math.cos(5 * angle)
        x += x * r_offset
        y += y * r_offset
        z += 0.06 * math.sin(4 * dist)

        # Flatten bottom base (Z < -0.2 squished flat, Z < 0 compressed)
        if z < -0.1:
            z = -0.1 + (z + 0.1) * 0.08
        elif z < 0.2:
            z *= 0.6

        # Flare base rim slightly outward for stable anchored appearance
        if z < 0.3:
            flare = 1.0 + (0.3 - z) * 0.35
            x *= flare
            y *= flare

        v.co = mathutils.Vector((x, y, z))

    # Normalize base position so lowest point sits on Z = 0
    min_z = min(v.co.z for v in bm.verts)
    for v in bm.verts:
        v.co.z -= min_z
        # Extra flattening at the very bottom boundary verts
        if v.co.z < 0.04:
            v.co.z = 0.0

    # Recalculate normals after deformation
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # 3. Create Cellular Honeycomb / Pitted Structure (Favites Coral Style)
    # Bevel vertices to convert 3-sided faces into 5-gons, 6-gons, and small triangles
    bm.verts.ensure_lookup_table()
    bmesh.ops.bevel(bm, geom=list(bm.verts), offset=0.11, affect='VERTS')

    # Step A: Inset individual faces to form raised outer walls/rims
    bm.faces.ensure_lookup_table()
    res1 = bmesh.ops.inset_individual(
        bm, 
        faces=list(bm.faces), 
        thickness=0.018, 
        depth=0.0, 
        use_even_offset=True
    )

    # Step B: Inset interior faces deeper to form deep pitted cell cavities
    pit_faces = [f for f in res1['faces'] if f.is_valid]
    res2 = bmesh.ops.inset_individual(
        bm, 
        faces=pit_faces, 
        thickness=0.022, 
        depth=-0.075, 
        use_even_offset=True
    )

    # Step C: Inset cell bottoms and extrude upwards to form central bumpy polyp clusters
    floor_faces = [f for f in res2['faces'] if f.is_valid]
    res3 = bmesh.ops.inset_individual(
        bm, 
        faces=floor_faces, 
        thickness=0.038, 
        depth=0.028, 
        use_even_offset=True
    )

    # Push final mesh back to object
    bm.to_mesh(mesh)
    bm.free()

    # 4. Smooth Shading & Subdivision Surface
    for poly in mesh.polygons:
        poly.use_smooth = True

    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # 5. Create Procedural Material (Warm Sandy Beige with Muted Greenish Pits)
    mat = bpy.data.materials.new(name="HoneycombCoralMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    # Output node
    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_out.location = (800, 0)

    # Principled BSDF
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.location = (500, 0)
    bsdf.inputs['Roughness'].default_value = 0.92

    # Ambient Occlusion node for sensing cell depth & cavities
    ao_node = nodes.new(type='ShaderNodeAmbientOcclusion')
    ao_node.location = (-600, 200)
    ao_node.inputs['Distance'].default_value = 0.35
    ao_node.inputs['Samples'].default_value = 16

    # Noise texture for macro weathered color variation
    noise_macro = nodes.new(type='ShaderNodeTexNoise')
    noise_macro.location = (-600, -100)
    noise_macro.inputs['Scale'].default_value = 6.0
    noise_macro.inputs['Detail'].default_value = 4.0
    noise_macro.inputs['Roughness'].default_value = 0.65

    # Color Ramp for Cavity Green tint to Sandy Beige transition
    color_ramp = nodes.new(type='ShaderNodeValToRGB')
    color_ramp.location = (-150, 100)
    
    # Color Ramp Stops:
    # 0.0 - Deep cavity muted greenish tint (mossy/algae tone in deep pits)
    color_ramp.color_ramp.elements[0].position = 0.18
    color_ramp.color_ramp.elements[0].color = (0.18, 0.24, 0.16, 1.0) # Muted dark greenish

    # 0.5 - Midtone weathered greenish beige
    color_ramp.color_ramp.elements.new(0.48)
    color_ramp.color_ramp.elements[1].color = (0.55, 0.51, 0.40, 1.0) # Weathered greenish-beige

    # 1.0 - Elevated ridges warm sandy beige
    color_ramp.color_ramp.elements[2].position = 0.78
    color_ramp.color_ramp.elements[2].color = (0.84, 0.74, 0.59, 1.0) # Warm sandy beige

    # Noise texture for fine micro-porous sponge bump
    noise_bump = nodes.new(type='ShaderNodeTexNoise')
    noise_bump.location = (-400, -400)
    noise_bump.inputs['Scale'].default_value = 55.0
    noise_bump.inputs['Detail'].default_value = 8.0
    noise_bump.inputs['Roughness'].default_value = 0.85

    bump_node = nodes.new(type='ShaderNodeBump')
    bump_node.location = (200, -200)
    bump_node.inputs['Strength'].default_value = 0.30
    bump_node.inputs['Distance'].default_value = 0.02

    # Connect Material Nodes
    links.new(ao_node.outputs[0], color_ramp.inputs['Fac'])
    links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])
    links.new(noise_bump.outputs['Factor'], bump_node.inputs['Height'])
    links.new(bump_node.outputs['Normal'], bsdf.inputs['Normal'])
    links.new(bsdf.outputs['BSDF'], node_out.inputs['Surface'])

    # Assign material to object
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)

build_honeycomb_coral()
