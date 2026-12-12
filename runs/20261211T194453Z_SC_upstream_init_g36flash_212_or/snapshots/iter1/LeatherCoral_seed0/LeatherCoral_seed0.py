import bpy
import math
import bmesh

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)
    for mesh_data in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh_data, do_unlink=True)

def create_coral_material():
    mat = bpy.data.materials.new(name="LeatherCoral_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output_node = nodes.new(type='ShaderNodeOutputMaterial')
    output_node.location = (500, 0)

    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.location = (200, 0)

    tex_coord = nodes.new(type='ShaderNodeTexCoord')
    tex_coord.location = (-800, 0)

    mapping = nodes.new(type='ShaderNodeMapping')
    mapping.location = (-600, 0)
    links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])

    # Warm sandy brown and olive-green soft coral color variation
    noise_col = nodes.new(type='ShaderNodeTexNoise')
    noise_col.location = (-380, 120)
    noise_col.inputs['Scale'].default_value = 3.2
    noise_col.inputs['Detail'].default_value = 6.0
    noise_col.inputs['Roughness'].default_value = 0.6
    links.new(mapping.outputs['Vector'], noise_col.inputs['Vector'])

    color_ramp = nodes.new(type='ShaderNodeValToRGB')
    color_ramp.location = (-120, 120)
    ramp = color_ramp.color_ramp

    ramp.elements[0].position = 0.18
    ramp.elements[0].color = (0.26, 0.33, 0.12, 1.0)  # Olive green

    ramp.elements[1].position = 0.82
    ramp.elements[1].color = (0.72, 0.52, 0.31, 1.0)  # Sandy warm brown

    e_mid = ramp.elements.new(0.48)
    e_mid.color = (0.48, 0.42, 0.20, 1.0)  # Olive-sandy blend

    links.new(noise_col.outputs['Fac'], color_ramp.inputs['Fac'])
    links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])

    # Dense granular polyp micro-texture using Voronoi + Noise bump
    voronoi_polyps = nodes.new(type='ShaderNodeTexVoronoi')
    voronoi_polyps.location = (-380, -200)
    voronoi_polyps.inputs['Scale'].default_value = 140.0
    links.new(mapping.outputs['Vector'], voronoi_polyps.inputs['Vector'])

    bump = nodes.new(type='ShaderNodeBump')
    bump.location = (-120, -200)
    bump.inputs['Strength'].default_value = 0.65
    bump.inputs['Distance'].default_value = 0.02
    links.new(voronoi_polyps.outputs['Distance'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.85
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.28
    elif 'Subsurface' in bsdf.inputs:
        bsdf.inputs['Subsurface'].default_value = 0.28

    if 'Subsurface Radius' in bsdf.inputs:
        bsdf.inputs['Subsurface Radius'].default_value = (0.5, 0.4, 0.2)

    links.new(bsdf.outputs['BSDF'], output_node.inputs['Surface'])
    return mat

def generate_coral():
    clear_scene()

    bm = bmesh.new()
    rings = 28
    sectors = 64
    grid = []

    # 1. Top capitulum (fleshy lobed cushion surface)
    for r_i in range(rings + 1):
        u = r_i / rings  # 0 to 1 radial fraction
        ring_verts = []
        for s_i in range(sectors):
            angle = (s_i / sectors) * 2.0 * math.pi
            
            # Radiating lobed footprint modulation
            lobes = (0.24 * math.sin(5 * angle) +
                     0.12 * math.cos(3 * angle + 0.8) +
                     0.06 * math.sin(9 * angle - 0.5))
            r_max = 2.4 * (1.0 + lobes)
            r = u * r_max

            x = r * math.cos(angle)
            y = r * math.sin(angle)

            # Central dish depression + undulating fleshy lobes at margin
            z_dish = 0.28 * (1.0 - (u**1.6))
            z_lobes = 0.18 * (u**1.4) * math.sin(5 * angle + 0.5)
            z_margin = 0.08 * (u**2.5) * math.cos(10 * angle)

            # Upright organic fleshy central spire
            z_spire = 1.35 * math.exp(-((u / 0.22)**2.2)) * (1.0 + 0.08 * math.sin(4 * angle))

            z = z_dish + z_lobes + z_margin + z_spire

            v = bm.verts.new((x, y, z))
            ring_verts.append(v)
        grid.append(ring_verts)

    # Capitulum top faces
    for r_i in range(rings):
        for s_i in range(sectors):
            s_next = (s_i + 1) % sectors
            v1 = grid[r_i][s_i]
            v2 = grid[r_i][s_next]
            v3 = grid[r_i + 1][s_next]
            v4 = grid[r_i + 1][s_i]
            bm.faces.new((v1, v2, v3, v4))

    # 2. Thick fleshy underside & central base stalk
    stalk_rings = 12
    prev_ring = grid[-1]

    for st in range(1, stalk_rings + 1):
        v_frac = st / stalk_rings
        curr_ring = []

        # Taper radial size down to central base stem
        r_scale = 1.0 - (0.68 * (v_frac**0.7))

        for s_i in range(sectors):
            orig_v = grid[-1][s_i]
            angle = (s_i / sectors) * 2.0 * math.pi

            x = orig_v.co.x * r_scale
            y = orig_v.co.y * r_scale
            
            # Thick rim curve dropping into central stalk resting at z=0
            z_edge = orig_v.co.z
            z = z_edge * (1.0 - v_frac) - 0.25 * math.sin(v_frac * math.pi)

            if st == stalk_rings:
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

    # Bottom stalk base cap
    bottom_center = bm.verts.new((0.0, 0.0, 0.0))
    for s_i in range(sectors):
        s_next = (s_i + 1) % sectors
        bm.faces.new((bottom_center, prev_ring[s_next], prev_ring[s_i]))

    mesh = bpy.data.meshes.new("LeatherCoralMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("LeatherCoral", mesh)
    bpy.context.collection.objects.link(obj)

    # Subdivision modifier for smooth fleshy organic contouring
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Material assignment
    mat = create_coral_material()
    obj.data.materials.append(mat)

def main():
    generate_coral()

if __name__ == "__main__":
    main()