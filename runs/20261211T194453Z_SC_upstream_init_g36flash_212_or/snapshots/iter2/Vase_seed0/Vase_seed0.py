import bpy
import bmesh
import math

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

def get_profile(t):
    """
    Returns (radius, flute_amplitude, scallop_amplitude) smoothly across height t in [0, 1].
    """
    if t < 0.08:
        # Scalloped base foot narrowing to waist
        u = t / 0.08
        r = 0.42 - 0.12 * math.sin(u * math.pi * 0.5)
        f_amp = 0.0
        s_amp = 0.032 * ((1.0 - u) ** 1.2)
    elif t < 0.72:
        # Main bulbous body
        u = (t - 0.08) / 0.64
        r = 0.30 + 0.36 * math.sin(u * math.pi)
        f_amp = 0.052 * math.sin(u * math.pi)
        s_amp = 0.0
    else:
        # Smoothly continuous neck and flared rim
        u = (t - 0.72) / 0.28
        r = 0.30 - 0.02 * math.sin(u * math.pi) + 0.21 * (u ** 1.6)
        f_amp = 0.0
        s_amp = 0.0
    return r, f_amp, s_amp

def build_vase_body():
    NZ = 160
    N_THETA = 120
    NUM_FLUTES = 18
    NUM_SCALLOPS = 16
    HEIGHT = 2.5

    mesh = bpy.data.meshes.new("VaseMesh")
    obj = bpy.data.objects.new("Vase", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    grid_verts = []

    for i in range(NZ + 1):
        t = i / NZ
        z = t * HEIGHT
        r_prof, f_amp, s_amp = get_profile(t)

        row = []
        for j in range(N_THETA):
            theta = 2.0 * math.pi * j / N_THETA
            
            # Smooth fluting grooves & ribs
            wave = math.sin(NUM_FLUTES * theta)
            flute_disp = math.copysign(abs(wave) ** 0.7, wave)
            
            # Scalloped edge modulation
            scallop_disp = math.cos(NUM_SCALLOPS * theta)

            r = r_prof * (1.0 + f_amp * flute_disp) + s_amp * scallop_disp

            x = r * math.cos(theta)
            y = r * math.sin(theta)
            row.append(bm.verts.new((x, y, z)))
        grid_verts.append(row)

    for i in range(NZ):
        for j in range(N_THETA):
            v1 = grid_verts[i][j]
            v2 = grid_verts[i][(j + 1) % N_THETA]
            v3 = grid_verts[i + 1][(j + 1) % N_THETA]
            v4 = grid_verts[i + 1][j]
            bm.faces.new((v1, v2, v3, v4))

    # Bottom cap
    bottom_center = bm.verts.new((0, 0, 0))
    for j in range(N_THETA):
        v1 = grid_verts[0][j]
        v2 = grid_verts[0][(j + 1) % N_THETA]
        bm.faces.new((bottom_center, v2, v1))

    bm.to_mesh(mesh)
    bm.free()
    return obj

def build_ornamental_ring():
    NZ_RING = 16
    N_THETA = 120
    NUM_BEADS = 32
    R_MAJOR = 0.302
    R_MINOR = 0.018
    Z_CENTER = 0.20

    mesh = bpy.data.meshes.new("RingMesh")
    obj = bpy.data.objects.new("OrnamentalRing", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    ring_verts = []

    for j in range(N_THETA):
        theta = 2.0 * math.pi * j / N_THETA
        bead_disp = 0.004 * math.sin(NUM_BEADS * theta)
        
        row = []
        for i in range(NZ_RING):
            phi = 2.0 * math.pi * i / NZ_RING
            
            r = R_MAJOR + (R_MINOR + bead_disp) * math.cos(phi)
            z = Z_CENTER + (R_MINOR + bead_disp) * math.sin(phi)
            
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
    
    bsdf.inputs['Base Color'].default_value = (0.86, 0.94, 0.92, 1.0)
    
    if 'Transmission Weight' in bsdf.inputs:
        bsdf.inputs['Transmission Weight'].default_value = 0.85
    elif 'Transmission' in bsdf.inputs:
        bsdf.inputs['Transmission'].default_value = 0.85

    bsdf.inputs['Roughness'].default_value = 0.06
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
    
    bsdf.inputs['Base Color'].default_value = (0.78, 0.68, 0.52, 1.0)
    if 'Transmission Weight' in bsdf.inputs:
        bsdf.inputs['Transmission Weight'].default_value = 0.25
    elif 'Transmission' in bsdf.inputs:
        bsdf.inputs['Transmission'].default_value = 0.25
        
    bsdf.inputs['Roughness'].default_value = 0.25
    bsdf.inputs['Metallic'].default_value = 0.30

    mat.node_tree.links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat

def main():
    clear_scene()

    vase = build_vase_body()
    ring = build_ornamental_ring()

    glass_mat = create_glass_material()
    ring_mat = create_ring_material()
    
    vase.data.materials.append(glass_mat)
    ring.data.materials.append(ring_mat)

    bpy.ops.object.select_all(action='DESELECT')
    vase.select_set(True)
    ring.select_set(True)
    bpy.context.view_layer.objects.active = vase
    bpy.ops.object.join()

    for poly in vase.data.polygons:
        poly.use_smooth = True

    solidify = vase.modifiers.new(name="Solidify", type='SOLIDIFY')
    solidify.thickness = 0.022
    solidify.offset = -1.0
    solidify.use_rim = True

    subsurf = vase.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

main()