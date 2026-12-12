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
    Nv = 110  # Profile resolution along cross-section
    Nu = 120  # Angular resolution

    R_cap = 2.3
    R_stalk = 0.55

    verts = []
    faces = []

    # Bottom center pole (v = 0)
    verts.append((0.0, 0.0, 0.0))

    for i in range(1, Nv):
        v = i / Nv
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
                # Bottom flat cap of stalk base
                t = v / 0.12
                r = t * R_stalk
                z = 0.0

            elif v <= 0.38:
                # Upright stalk side wall
                t = (v - 0.12) / 0.26
                r = R_stalk * (1.0 + 0.12 * math.sin(math.pi * t))
                z = t * 0.38

            elif v <= 0.65:
                # Underside flaring skirt extending out to outer rim
                t = (v - 0.38) / 0.27
                r_target = R_cap * lobe
                r = R_stalk * 1.12 + (r_target - R_stalk * 1.12) * (t ** 1.3)
                z = 0.38 + 0.15 * t + 0.08 * math.sin(5.0 * theta) * (t ** 2)

            elif v <= 0.74:
                # Fleshy lobed outer rim / margin
                t = (v - 0.65) / 0.09
                r_target = R_cap * lobe
                r = r_target * (1.0 - 0.04 * math.sin(math.pi * t))
                z_rim = 0.53 + 0.18 * math.sin(5.0 * theta + 0.5) + 0.08 * math.cos(8.0 * theta)
                z = 0.53 + (z_rim - 0.53) * math.sin(math.pi * t)

            elif v <= 0.92:
                # Upper broad cap surface heading inward toward central spire
                t = (v - 0.74) / 0.18  # 0 at rim, 1 at spire base
                r_max = R_cap * lobe
                r = r_max * ((1.0 - t) ** 0.88)

                z_rim = 0.53 + 0.18 * math.sin(5.0 * theta + 0.5) + 0.08 * math.cos(8.0 * theta)
                z_spire_base = 0.78 + 0.05 * math.sin(5.0 * theta)
                z_base = z_rim * (1.0 - t) + z_spire_base * t

                # Radiating fleshy folds and surface undulation
                z_folds = 0.14 * (1.0 - t) * math.sin(5.0 * theta + 0.6 * math.sin(3.0 * theta)) * math.cos(1.5 * math.pi * t)
                
                # Fine granular micro-polyps bump modeling on upper surface
                x_tmp = r * math.cos(theta)
                y_tmp = r * math.sin(theta)
                b1 = math.sin(36.0 * x_tmp) * math.cos(36.0 * y_tmp)
                b2 = math.sin(72.0 * x_tmp + 20.0 * y_tmp) * math.cos(20.0 * x_tmp - 72.0 * y_tmp)
                b3 = math.sin(120.0 * x_tmp) * math.sin(120.0 * y_tmp)
                z_polyps = 0.024 * ((1.0 - t) ** 0.3) * (b1 + 0.5 * b2 + 0.35 * b3)

                z = z_base + z_folds + z_polyps
                r += 0.008 * b2

            else:
                # Single upright spire rising from center
                t = (v - 0.92) / 0.08  # 0 at spire base, 1 at spire tip
                r_spire_base = 0.26 * (1.0 + 0.12 * math.sin(7.0 * theta))
                r = r_spire_base * ((1.0 - t) ** 0.72)
                
                z_base = 0.78 + 0.05 * math.sin(5.0 * theta)
                z = z_base + t * 0.95 + 0.04 * math.sin(6.0 * theta) * (1.0 - t)

                # Spire micro texture
                z += 0.014 * (1.0 - t) * math.sin(40.0 * z) * math.cos(40.0 * theta)

            x = r * math.cos(theta)
            y = r * math.sin(theta)
            verts.append((x, y, z))

    # Top center pole (v = 1) - spire tip
    top_z = 0.78 + 0.95
    verts.append((0.0, 0.0, top_z))

    # --- Face Topology Construction ---
    # Bottom cap triangles
    for j in range(Nu):
        j_next = (j + 1) % Nu
        faces.append((0, 1 + j_next, 1 + j))

    # Intermediate quad rings
    for i in range(1, Nv - 1):
        ring_curr = 1 + (i - 1) * Nu
        ring_next = 1 + i * Nu
        for j in range(Nu):
            j_next = (j + 1) % Nu
            v0 = ring_curr + j
            v1 = ring_curr + j_next
            v2 = ring_next + j_next
            v3 = ring_next + j
            faces.append((v0, v1, v2, v3))

    # Top spire tip triangles
    top_idx = len(verts) - 1
    ring_last = 1 + (Nv - 2) * Nu
    for j in range(Nu):
        j_next = (j + 1) % Nu
        v0 = ring_last + j
        v1 = ring_last + j_next
        faces.append((v0, v1, top_idx))

    # Build Blender Mesh Object
    mesh = bpy.data.meshes.new("LeatherCoralMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    obj = bpy.data.objects.new("LeatherCoral", mesh)
    bpy.context.collection.objects.link(obj)

    # Enable Smooth Shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Ensure outward consistent normals
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    # Apply Subdivision Surface Modifier for smooth organic tissue feel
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
