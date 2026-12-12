import bpy
import bmesh
import math
from mathutils import Vector

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)

def create_leather_coral_material():
    mat = bpy.data.materials.new(name="LeatherCoral_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new(type='ShaderNodeOutputMaterial')
    output.location = (400, 0)

    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.location = (100, 0)

    tex_coord = nodes.new(type='ShaderNodeTexCoord')
    tex_coord.location = (-800, 0)

    mapping = nodes.new(type='ShaderNodeMapping')
    mapping.location = (-600, 0)
    mapping.inputs['Scale'].default_value = (1.5, 1.5, 1.5)
    links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])

    # Organic color noise (warm sandy brown + olive green tones)
    noise_col = nodes.new(type='ShaderNodeTexNoise')
    noise_col.location = (-400, 150)
    noise_col.inputs['Scale'].default_value = 3.8
    noise_col.inputs['Detail'].default_value = 8.0
    noise_col.inputs['Roughness'].default_value = 0.65
    links.new(mapping.outputs['Vector'], noise_col.inputs['Vector'])

    color_ramp = nodes.new(type='ShaderNodeValToRGB')
    color_ramp.location = (-150, 150)
    ramp = color_ramp.color_ramp
    
    # Color palette
    ramp.elements[0].position = 0.10
    ramp.elements[0].color = (0.18, 0.22, 0.08, 1.0)  # Dark olive green

    ramp.elements[1].position = 0.90
    ramp.elements[1].color = (0.72, 0.56, 0.35, 1.0)  # Warm sandy brown

    e_mid1 = ramp.elements.new(0.38)
    e_mid1.color = (0.35, 0.38, 0.15, 1.0)            # Olive green

    e_mid2 = ramp.elements.new(0.65)
    e_mid2.color = (0.55, 0.45, 0.25, 1.0)            # Sandy tan

    links.new(noise_col.outputs['Fac'], color_ramp.inputs['Fac'])

    # Micro bump for fine granular surface texture
    noise_bump = nodes.new(type='ShaderNodeTexNoise')
    noise_bump.location = (-400, -150)
    noise_bump.inputs['Scale'].default_value = 65.0
    noise_bump.inputs['Detail'].default_value = 10.0
    noise_bump.inputs['Roughness'].default_value = 0.85
    links.new(mapping.outputs['Vector'], noise_bump.inputs['Vector'])

    bump = nodes.new(type='ShaderNodeBump')
    bump.location = (-150, -150)
    bump.inputs['Strength'].default_value = 0.45
    bump.inputs['Distance'].default_value = 0.012
    links.new(noise_bump.outputs['Fac'], bump.inputs['Height'])

    # Connections to Principled BSDF
    links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.88  # Matte, extremely rough surface

    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.25
    elif 'Subsurface' in bsdf.inputs:
        bsdf.inputs['Subsurface'].default_value = 0.25

    if 'Subsurface Radius' in bsdf.inputs:
        bsdf.inputs['Subsurface Radius'].default_value = (0.5, 0.4, 0.2)

    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat

def create_leather_coral_mesh():
    # Clean Quad Topology: Grid-filled closed cylinder manifold
    Nu = 48  # Angular resolution (even number divisible by 4 for perfect grid fill)
    Nv = 96  # Height profile resolution

    R_cap = 2.3
    R_stalk = 0.55

    bm = bmesh.new()

    grid_verts = []
    for i in range(Nv + 1):
        v = i / Nv
        row = []
        for j in range(Nu):
            u = j / Nu
            theta = 2.0 * math.pi * u

            # Lobing factor for broad, irregular radiating fleshy sections
            lobe = (1.0 
                    + 0.24 * math.sin(5.0 * theta) 
                    + 0.14 * math.cos(3.0 * theta + 1.1) 
                    + 0.07 * math.sin(9.0 * theta - 0.5) 
                    + 0.04 * math.cos(14.0 * theta))

            if v <= 0.12:
                # Bottom stalk base rim
                t = v / 0.12
                r = R_stalk * (1.0 + 0.05 * math.sin(math.pi * t))
                z = 0.01 * (1.0 - t)

            elif v <= 0.32:
                # Upright stalk side wall
                t = (v - 0.12) / 0.20
                r = R_stalk * (1.0 + 0.12 * math.sin(math.pi * t))
                z = t * 0.38

            elif v <= 0.58:
                # Underside flaring skirt extending out to outer rim
                t = (v - 0.32) / 0.26
                r_target = R_cap * lobe
                r = R_stalk * 1.12 + (r_target - R_stalk * 1.12) * (t ** 1.3)
                z = 0.38 + 0.15 * t + 0.08 * math.sin(5.0 * theta) * (t ** 2)

            elif v <= 0.68:
                # Fleshy lobed outer rim / margin
                t = (v - 0.58) / 0.10
                r_target = R_cap * lobe
                r = r_target * (1.0 - 0.03 * math.sin(math.pi * t))
                z_rim = 0.53 + 0.18 * math.sin(5.0 * theta + 0.5) + 0.08 * math.cos(8.0 * theta)
                z = z_rim + 0.06 * math.sin(math.pi * t)

            elif v <= 0.88:
                # Upper broad cap surface heading inward toward central spire
                t = (v - 0.68) / 0.20  # 0 at rim, 1 at spire base
                r_max = R_cap * lobe
                r = r_max * ((1.0 - t) ** 0.88)

                z_rim = 0.53 + 0.18 * math.sin(5.0 * theta + 0.5) + 0.08 * math.cos(8.0 * theta)
                z_spire_base = 0.78 + 0.05 * math.sin(5.0 * theta)
                z_base = z_rim * (1.0 - t) + z_spire_base * t

                # Radiating fleshy folds
                z_folds = 0.14 * (1.0 - t) * math.sin(5.0 * theta + 0.6 * math.sin(3.0 * theta)) * math.cos(1.5 * math.pi * t)
                
                # Granular micro-polyps bump modeling on upper surface
                x_tmp = r * math.cos(theta)
                y_tmp = r * math.sin(theta)
                b1 = math.sin(36.0 * x_tmp) * math.cos(36.0 * y_tmp)
                b2 = math.sin(72.0 * x_tmp + 20.0 * y_tmp) * math.cos(20.0 * x_tmp - 72.0 * y_tmp)
                b3 = math.sin(120.0 * x_tmp) * math.sin(120.0 * y_tmp)
                z_polyps = 0.024 * ((1.0 - t) ** 0.3) * (b1 + 0.5 * b2 + 0.35 * b3)

                z = z_base + z_folds + z_polyps
                r += 0.008 * b2

            else:
                # Single upright spire rising from center to tip
                t = (v - 0.88) / 0.12  # 0 at spire base, 1 at spire tip boundary
                r_spire_base = 0.26 * (1.0 + 0.12 * math.sin(7.0 * theta))
                r = r_spire_base * ((1.0 - 0.88 * t) ** 0.75) + 0.035
                
                z_base = 0.78 + 0.05 * math.sin(5.0 * theta)
                z = z_base + t * 0.95 + 0.04 * math.sin(6.0 * theta) * (1.0 - t)

                # Spire micro texture
                z += 0.014 * (1.0 - t) * math.sin(40.0 * z) * math.cos(40.0 * theta)

            x = r * math.cos(theta)
            y = r * math.sin(theta)
            bv = bm.verts.new((x, y, z))
            row.append(bv)
        grid_verts.append(row)

    # Construct quad face rings
    for i in range(Nv):
        row_curr = grid_verts[i]
        row_next = grid_verts[i + 1]
        for j in range(Nu):
            j_next = (j + 1) % Nu
            v0 = row_curr[j]
            v1 = row_curr[j_next]
            v2 = row_next[j_next]
            v3 = row_next[j]
            bm.faces.new((v0, v1, v2, v3))

    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()

    # Collect bottom boundary edges
    bottom_edges = []
    row_bottom = grid_verts[0]
    for j in range(Nu):
        j_next = (j + 1) % Nu
        v0 = row_bottom[j]
        v1 = row_bottom[j_next]
        edge = bm.edges.get((v0, v1))
        if edge:
            bottom_edges.append(edge)

    # Collect top boundary edges
    top_edges = []
    row_top = grid_verts[-1]
    for j in range(Nu):
        j_next = (j + 1) % Nu
        v0 = row_top[j]
        v1 = row_top[j_next]
        edge = bm.edges.get((v0, v1))
        if edge:
            top_edges.append(edge)

    # Cap both openings with pure quad grids (no triangle fans, no high-valence poles)
    if bottom_edges:
        bmesh.ops.grid_fill(bm, edges=bottom_edges)
    if top_edges:
        bmesh.ops.grid_fill(bm, edges=top_edges)

    # Recalculate face normals for consistent orientation
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Output to Blender Mesh Object
    mesh = bpy.data.meshes.new("LeatherCoralMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("LeatherCoral", mesh)
    bpy.context.collection.objects.link(obj)

    # Enable Smooth Shading across all faces
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision Surface Modifier for organic, smooth tissue appearance
    subd = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subd.levels = 1
    subd.render_levels = 2

    return obj

def main():
    clear_scene()

    coral_obj = create_leather_coral_mesh()
    material = create_leather_coral_material()
    coral_obj.data.materials.append(material)

    coral_obj.location = (0.0, 0.0, 0.0)

if __name__ == "__main__":
    main()
