import bpy
import bmesh
import math

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

def get_profile_params(t):
    """
    Returns (base_radius, flute_amplitude, scallop_amplitude) for height fraction t in [0, 1].
    """
    if t < 0.06:
        # Scalloped flared foot
        u = t / 0.06
        r = 0.45 - 0.09 * u
        f_amp = 0.0
        s_amp = 0.04 * ((1.0 - u) ** 1.5)
    elif t < 0.12:
        # Base waist (where ornamental ring rests)
        u = (t - 0.06) / 0.06
        r = 0.36 - 0.03 * math.sin(u * math.pi)
        f_amp = 0.0
        s_amp = 0.0
    elif t < 0.80:
        # Wide bulbous body narrowing to neck
        u = (t - 0.12) / 0.68
        r = 0.33 + 0.44 * math.sin(u * math.pi * 0.88)
        # Flutes peak in the main swell of the body
        f_amp = 0.055 * math.sin(u * math.pi)
        s_amp = 0.0
    else:
        # Gently flared top rim
        u = (t - 0.80) / 0.20
        r = 0.29 + 0.19 * (u ** 1.6)
        f_amp = 0.0
        s_amp = 0.0
    return r, f_amp, s_amp

def build_vase_body():
    NZ = 140
    N_THETA = 120
    NUM_FLUTES = 20
    HEIGHT = 2.6

    mesh = bpy.data.meshes.new("VaseMesh")
    obj = bpy.data.objects.new("Vase", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    grid_verts = []

    for i in range(NZ + 1):
        t = i / NZ
        z = t * HEIGHT
        r_prof, f_amp, s_amp = get_profile_params(t)

        row = []
        for j in range(N_THETA):
            theta = 2.0 * math.pi * j / N_THETA
            
            # Flute waveform: smooth concave grooves & crisp convex ribs
            wave = math.sin(NUM_FLUTES * theta)
            flute_disp = math.copysign(abs(wave) ** 0.65, wave)
            
            # Scalloped base rim profile modulation
            scallop_disp = math.cos(NUM_FLUTES * theta)

            r = r_prof * (1.0 + f_amp * flute_disp) + s_amp * scallop_disp

            x = r * math.cos(theta)
            y = r * math.sin(theta)
            row.append(bm.verts.new((x, y, z)))
        grid_verts.append(row)

    # Build side quads
    for i in range(NZ):
        for j in range(N_THETA):
            v1 = grid_verts[i][j]
            v2 = grid_verts[i][(j + 1) % N_THETA]
            v3 = grid_verts[i + 1][(j + 1) % N_THETA]
            v4 = grid_verts[i + 1][j]
            bm.faces.new((v1, v2, v3, v4))

    # Bottom disc cap
    bottom_center = bm.verts.new((0, 0, 0))
    for j in range(N_THETA):
        v1 = grid_verts[0][j]
        v2 = grid_verts[0][(j + 1) % N_THETA]
        bm.faces.new((bottom_center, v2, v1))

    bm.to_mesh(mesh)
    bm.free()
    return obj

def build_ornamental_ring():
    """
    Creates a rough ornamental beaded ring around the base waist.
    """
    NZ_RING = 16
    N_THETA = 120
    NUM_BEADS = 40
    R_MAJOR = 0.34
    R_MINOR = 0.022
    Z_CENTER = 0.30

    mesh = bpy.data.meshes.new("RingMesh")
    obj = bpy.data.objects.new("OrnamentalRing", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    ring_verts = []

    for j in range(N_THETA):
        theta = 2.0 * math.pi * j / N_THETA
        # Rough ornamental displacement
        bead_disp = 0.006 * math.sin(NUM_BEADS * theta) + 0.003 * math.cos(NUM_BEADS * 2 * theta)
        
        row = []
        for i in range(NZ_RING):
            phi = 2.0 * math.pi * i / NZ_RING
            
            r = R_MAJOR + (R_MINOR + bead_disp) * math.cos(phi)
            z = Z_CENTER + (R_MINOR + bead_disp) * math.sin(phi)
            
            # Subtle surface texture noise
            roughness = 0.0015 * math.sin(j * 17.0 + i * 9.0)
            r += roughness
            
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            row.append(bm.verts.new((x, y, z)))
        ring_verts.append(row)

    for j in range(N_THETA):
        for i in range(NZ_RING):
            v1 = ring_verts[j][i]
            v2 = ring_verts[(j + 1) % N_THETA][i]
            v3 = ring_verts[(j + 1) % N_THETA][(i + 1) % NZ_RING]
            v4 = ring_verts[j][(i + 1) % NZ_RING]
            bm.faces.new((v1, v2, v3, v4))

    bm.to_mesh(mesh)
    bm.free()
    return obj

def create_glass_material():
    mat = bpy.data.materials.new(name="SemiTransparentGlass")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()

    output = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    
    # Elegant seafoam tinted glass
    bsdf.inputs['Base Color'].default_value = (0.85, 0.94, 0.91, 1.0)
    
    # Handle API difference across Blender versions for Transmission
    if 'Transmission Weight' in bsdf.inputs:
        bsdf.inputs['Transmission Weight'].default_value = 0.88
    elif 'Transmission' in bsdf.inputs:
        bsdf.inputs['Transmission'].default_value = 0.88

    bsdf.inputs['Roughness'].default_value = 0.08
    bsdf.inputs['IOR'].default_value = 1.48

    mat.node_tree.links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat

def create_ring_material():
    mat = bpy.data.materials.new(name="OrnamentalRingMat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()

    output = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    
    # Warm frosted champagne / bronze tone for ornamental accent
    bsdf.inputs['Base Color'].default_value = (0.75, 0.65, 0.52, 1.0)
    if 'Transmission Weight' in bsdf.inputs:
        bsdf.inputs['Transmission Weight'].default_value = 0.35
    elif 'Transmission' in bsdf.inputs:
        bsdf.inputs['Transmission'].default_value = 0.35
        
    bsdf.inputs['Roughness'].default_value = 0.30
    bsdf.inputs['Metallic'].default_value = 0.20

    mat.node_tree.links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat

def main():
    clear_scene()

    vase = build_vase_body()
    ring = build_ornamental_ring()

    # Assign materials before joining
    glass_mat = create_glass_material()
    ring_mat = create_ring_material()
    
    vase.data.materials.append(glass_mat)
    ring.data.materials.append(ring_mat)

    # Join ornamental ring into vase object
    bpy.ops.object.select_all(action='DESELECT')
    vase.select_set(True)
    ring.select_set(True)
    bpy.context.view_layer.objects.active = vase
    bpy.ops.object.join()

    # Smooth shading
    for poly in vase.data.polygons:
        poly.use_smooth = True

    # Modifiers for glass thickness & surface curvature
    solidify = vase.modifiers.new(name="Solidify", type='SOLIDIFY')
    solidify.thickness = 0.022
    solidify.offset = -1.0
    solidify.use_rim = True

    subsurf = vase.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

main()