import bpy
import bmesh
import math

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)
    for mesh_data in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh_data, do_unlink=True)

def create_coral_material():
    mat = bpy.data.materials.new(name="LeatherCoral_Mat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new('ShaderNodeOutputMaterial')
    output.location = (600, 0)

    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.location = (300, 0)

    tex_coord = nodes.new('ShaderNodeTexCoord')
    tex_coord.location = (-800, 0)

    mapping = nodes.new('ShaderNodeMapping')
    mapping.location = (-600, 0)
    links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])

    # Noise for color variation (sandy brown + olive green)
    noise_col = nodes.new('ShaderNodeTexNoise')
    noise_col.location = (-400, 200)
    noise_col.inputs['Scale'].default_value = 4.5
    noise_col.inputs['Detail'].default_value = 8.0
    noise_col.inputs['Roughness'].default_value = 0.65
    links.new(mapping.outputs['Vector'], noise_col.inputs['Vector'])

    color_ramp = nodes.new('ShaderNodeValToRGB')
    color_ramp.location = (-150, 200)
    ramp = color_ramp.color_ramp
    ramp.elements[0].position = 0.2
    ramp.elements[0].color = (0.28, 0.35, 0.15, 1.0)  # Olive green
    ramp.elements[1].position = 0.8
    ramp.elements[1].color = (0.72, 0.54, 0.34, 1.0)  # Warm sandy brown

    e_mid = ramp.elements.new(0.5)
    e_mid.color = (0.52, 0.44, 0.22, 1.0)

    links.new(noise_col.outputs['Fac'], color_ramp.inputs['Fac'])
    links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])

    # Dense micro bump for granular polyps
    voronoi = nodes.new('ShaderNodeTexVoronoi')
    voronoi.location = (-400, -100)
    voronoi.inputs['Scale'].default_value = 160.0
    links.new(mapping.outputs['Vector'], voronoi.inputs['Vector'])

    noise_bump = nodes.new('ShaderNodeTexNoise')
    noise_bump.location = (-400, -300)
    noise_bump.inputs['Scale'].default_value = 80.0
    noise_bump.inputs['Detail'].default_value = 6.0
    links.new(mapping.outputs['Vector'], noise_bump.inputs['Vector'])

    mix_bump = nodes.new('ShaderNodeMix')
    mix_bump.data_type = 'FLOAT'
    mix_bump.location = (-200, -200)
    mix_bump.inputs[0].default_value = 0.5
    links.new(voronoi.outputs['Distance'], mix_bump.inputs[2])
    links.new(noise_bump.outputs['Fac'], mix_bump.inputs[3])

    bump = nodes.new('ShaderNodeBump')
    bump.location = (50, -200)
    bump.inputs['Strength'].default_value = 0.85
    bump.inputs['Distance'].default_value = 0.035
    links.new(mix_bump.outputs[0], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    # Matte surface roughness & subsurface scattering for fleshy look
    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.92
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.35
    elif 'Subsurface' in bsdf.inputs:
        bsdf.inputs['Subsurface'].default_value = 0.35

    if 'Subsurface Radius' in bsdf.inputs:
        bsdf.inputs['Subsurface Radius'].default_value = (0.6, 0.4, 0.2)

    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat

def generate_coral():
    clear_scene()

    bm = bmesh.new()
    rings = 48
    sectors = 96
    grid = []

    for r_i in range(rings + 1):
        u = r_i / rings
        ring_verts = []
        for s_i in range(sectors):
            angle = (s_i / sectors) * 2.0 * math.pi

            # Broad irregular undulating lobes radiating outwards
            lobe_radius = (0.22 * math.sin(5 * angle) +
                           0.12 * math.cos(3 * angle + 0.8) +
                           0.07 * math.sin(8 * angle - 0.4))

            r_max = 2.4 * (1.0 + lobe_radius)
            r = u * r_max

            x = r * math.cos(angle)
            y = r * math.sin(angle)

            # Smooth rounded central spire (fleshy bell curve)
            spire_height = 0.95 * math.exp(-((r / 0.45)**2.0))

            # Fleshy folded lobe elevation
            lobe_z = 0.22 * (u**1.4) * (math.sin(5 * angle + 0.3) + 0.5 * math.cos(10 * angle))

            # Cushion base top profile
            base_z = 0.35 * (1.0 - 0.55 * (u**1.8))

            # Micro-textured geometric granular polyp bumps across upper surface
            if u > 0.06:
                p1 = math.sin(x * 45.0 + y * 15.0) * math.cos(y * 45.0 - x * 15.0)
                p2 = math.sin(x * 90.0) * math.sin(y * 90.0)
                polyps = 0.02 * (p1 + 0.5 * p2) * (u**0.5)
            else:
                polyps = 0.0

            z = base_z + spire_height + lobe_z + polyps

            v = bm.verts.new((x, y, z))
            ring_verts.append(v)
        grid.append(ring_verts)

    # Top cushion faces
    for r_i in range(rings):
        for s_i in range(sectors):
            s_next = (s_i + 1) % sectors
            v1 = grid[r_i][s_i]
            v2 = grid[r_i][s_next]
            v3 = grid[r_i + 1][s_next]
            v4 = grid[r_i + 1][s_i]
            bm.faces.new((v1, v2, v3, v4))

    # Thick underside and central base stalk
    bottom_rings = 20
    prev_ring = grid[-1]

    for b_i in range(1, bottom_rings + 1):
        frac = b_i / bottom_rings
        curr_ring = []

        scale = 1.0 - 0.75 * (frac**0.6)

        for s_i in range(sectors):
            top_v = grid[-1][s_i]
            x = top_v.co.x * scale
            y = top_v.co.y * scale

            rim_drop = 0.32 * math.sin(frac * math.pi * 0.8)
            z = top_v.co.z * (1.0 - frac) - rim_drop
            if b_i == bottom_rings:
                z = 0.0

            v = bm.verts.new((x, y, z))
            curr_ring.append(v)

        for s_i in range(sectors):
            s_next = (s_i + 1) % sectors
            v1 = prev_ring[s_i]
            v2 = prev_ring[s_next]
            v3 = curr_ring[s_next]
            v4 = curr_ring[s_i]
            bm.faces.new((v1, v2, v3, v4))

        prev_ring = curr_ring

    # Close base stalk cap
    base_center = bm.verts.new((0.0, 0.0, 0.0))
    for s_i in range(sectors):
        s_next = (s_i + 1) % sectors
        bm.faces.new((base_center, prev_ring[s_next], prev_ring[s_i]))

    mesh = bpy.data.meshes.new("LeatherCoralMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("LeatherCoral", mesh)
    bpy.context.collection.objects.link(obj)

    # Smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision modifier
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Material
    mat = create_coral_material()
    obj.data.materials.append(mat)

def main():
    generate_coral()

if __name__ == "__main__":
    main()