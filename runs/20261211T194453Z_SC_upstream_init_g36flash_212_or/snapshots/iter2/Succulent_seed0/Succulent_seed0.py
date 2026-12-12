import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear existing objects in scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# ------------------------------------------------------------------------------
# 1. Geometry Builders
# ------------------------------------------------------------------------------

def create_thick_succulent_leaf(name="SucculentLeafMesh"):
    """
    Creates a thick, fleshy spatulate succulent leaf with a keeled bottom,
    concave top surface, and a small mucro tip.
    Extends along +Y, base at origin, tip around Y=0.75.
    """
    bm = bmesh.new()

    ny = 14
    n_ring = 10
    verts_grid = []

    for i in range(ny):
        u = i / (ny - 1)  # 0 to 1
        y = u * 0.75

        # Profile width & thickness (thick, plump succulent shape)
        width = math.sin(math.pi * (u ** 0.5)) * (1.0 - 0.2 * u) * 0.26
        thick = (1.0 - 0.6 * (u ** 1.8)) * 0.16 + 0.02
        
        # Upward bowl curvature along length
        z_curve = 0.08 * (u ** 1.6)

        ring = []
        if i == ny - 1:
            # Pointed mucro tip
            v = bm.verts.new((0.0, y + 0.02, z_curve + 0.01))
            ring.append(v)
        else:
            for j in range(n_ring):
                ang = 2.0 * math.pi * (j / n_ring)
                cos_a = math.cos(ang)
                sin_a = math.sin(ang)

                x = cos_a * width
                # Fleshy profile: flatter/slightly hollow top, thick rounded keel underneath
                if sin_a > 0:
                    z = sin_a * thick * 0.4 * (1.0 - 0.3 * (cos_a ** 2))
                else:
                    z = sin_a * thick * 0.95

                z += z_curve
                v = bm.verts.new((x, y, z))
                ring.append(v)
        verts_grid.append(ring)

    # Quads along body
    for i in range(ny - 2):
        r1 = verts_grid[i]
        r2 = verts_grid[i + 1]
        for j in range(n_ring):
            jn = (j + 1) % n_ring
            bm.faces.new([r1[j], r1[jn], r2[jn], r2[j]])

    # Triangles to tip
    r_last = verts_grid[ny - 2]
    v_tip = verts_grid[ny - 1][0]
    for j in range(n_ring):
        jn = (j + 1) % n_ring
        bm.faces.new([r_last[j], r_last[jn], v_tip])

    # Base cap
    bm.faces.new(reversed(verts_grid[0]))

    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def create_center_filament(name="FilamentMesh"):
    """
    Creates a central filament/stamen-like organ with a thin stem and a small bulb tip.
    """
    bm = bmesh.new()
    n_seg = 6
    n_ring = 6
    verts_grid = []

    for i in range(n_seg):
        u = i / (n_seg - 1)
        z = u * 0.12
        # Stem is thin, tip enlarges into a delicate bulb
        r = 0.005 * (1.0 - 0.4 * u) if u < 0.75 else 0.012 * math.sin((u - 0.75) / 0.25 * math.pi)

        ring = []
        for j in range(n_ring):
            a = 2.0 * math.pi * (j / n_ring)
            x = r * math.cos(a) + 0.004 * math.sin(u * math.pi * 1.5)
            y = r * math.sin(a)
            ring.append(bm.verts.new((x, y, z)))
        verts_grid.append(ring)

    for i in range(n_seg - 1):
        r1 = verts_grid[i]
        r2 = verts_grid[i + 1]
        for j in range(n_ring):
            jn = (j + 1) % n_ring
            bm.faces.new([r1[j], r1[jn], r2[jn], r2[j]])

    bm.faces.new(reversed(verts_grid[0]))
    bm.faces.new(verts_grid[-1])

    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh

# ------------------------------------------------------------------------------
# 2. Material Creation (Soft Pale Pink with subtle surface detail)
# ------------------------------------------------------------------------------

def create_pale_pink_material():
    mat = bpy.data.materials.new(name="PalePinkSucculentMat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new('ShaderNodeOutputMaterial')
    node_out.location = (600, 0)

    node_bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    node_bsdf.location = (200, 0)

    # Subsurface & base colors
    base_color = (0.94, 0.78, 0.82, 1.0)       # Pale soft pink
    subsurface_color = (0.95, 0.55, 0.65, 1.0) # Warm rosy pink subsurface

    # Subtle noise texture for natural surface variation
    node_tex_coord = nodes.new('ShaderNodeTexCoord')
    node_tex_coord.location = (-600, 0)

    node_noise = nodes.new('ShaderNodeTexNoise')
    node_noise.location = (-400, 0)
    node_noise.inputs['Scale'].default_value = 25.0
    node_noise.inputs['Detail'].default_value = 3.0

    node_mix_color = nodes.new('ShaderNodeMix')
    node_mix_color.data_type = 'RGBA'
    node_mix_color.blend_type = 'MIX'
    node_mix_color.location = (-150, 0)
    node_mix_color.inputs['Factor'].default_value = 0.12
    node_mix_color.inputs[6].default_value = base_color  # A
    node_mix_color.inputs[7].default_value = (0.98, 0.85, 0.88, 1.0)  # B (slightly lighter highlight)

    links.new(node_tex_coord.outputs['Object'], node_noise.inputs['Vector'])
    links.new(node_noise.outputs['Fac'], node_mix_color.inputs['Factor'])
    links.new(node_mix_color.outputs[2], node_bsdf.inputs['Base Color'])

    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.28
    if 'Subsurface Weight' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface Weight'].default_value = 0.35
        if 'Subsurface Color' in node_bsdf.inputs:
            node_bsdf.inputs['Subsurface Color'].default_value = subsurface_color
    elif 'Subsurface' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface'].default_value = 0.35
        if 'Subsurface Color' in node_bsdf.inputs:
            node_bsdf.inputs['Subsurface Color'].default_value = subsurface_color

    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    return mat

# ------------------------------------------------------------------------------
# 3. Rosette Assembly
# ------------------------------------------------------------------------------

def build_succulent_rosette():
    leaf_mesh = create_thick_succulent_leaf("BaseLeafMesh")
    filament_mesh = create_center_filament("BaseFilamentMesh")
    mat = create_pale_pink_material()

    collection = bpy.context.collection
    created_objs = []

    GOLDEN_ANGLE = 2.39996323  # ~137.5 degrees
    TOTAL_LEAVES = 52
    random.seed(42)

    # Build leaves in compact rosette layers
    for k in range(TOTAL_LEAVES):
        t = k / (TOTAL_LEAVES - 1)  # 0 at innermost to 1 at outer rim
        
        phi = k * GOLDEN_ANGLE + random.uniform(-0.015, 0.015)
        
        # Radial distance from center (bowl shape base)
        r = 0.015 + 0.38 * (t ** 0.8)
        
        # Height curve: compact cup shape, center is recessed, middle layers slightly raised
        z = -0.10 * (t ** 1.3) + 0.04 * math.sin(t * math.pi)

        # Tilt angle: inner leaves stand upright (~82 degrees), outer flare out (~35 degrees)
        tilt_deg = 84.0 - 50.0 * (t ** 0.7) + random.uniform(-1.0, 1.0)
        tilt_rad = math.radians(tilt_deg)

        # Scale progression
        s_val = 0.28 + 0.72 * (t ** 0.55)
        scale_x = s_val * (1.0 + random.uniform(-0.03, 0.03))
        scale_y = s_val * 1.05
        scale_z = s_val * (1.0 - 0.2 * t)

        obj = bpy.data.objects.new(f"Leaf_{k:02d}", leaf_mesh)
        collection.objects.link(obj)

        pos_x = r * math.cos(phi)
        pos_y = r * math.sin(phi)
        
        rot_z = Matrix.Rotation(phi - math.pi / 2.0, 4, 'Z')
        rot_x = Matrix.Rotation(tilt_rad, 4, 'X')
        rot_y = Matrix.Rotation(random.uniform(-0.03, 0.03), 4, 'Y')
        
        obj.matrix_world = Matrix.Translation((pos_x, pos_y, z)) @ rot_z @ rot_x @ rot_y
        obj.scale = Vector((scale_x, scale_y, scale_z))
        
        created_objs.append(obj)

    # Protruding central filaments
    NUM_FILAMENTS = 18
    for i in range(NUM_FILAMENTS):
        ft = i / NUM_FILAMENTS
        f_phi = i * GOLDEN_ANGLE * 1.4 + random.uniform(-0.08, 0.08)
        f_r = 0.004 + 0.02 * ft
        f_z = 0.01 + 0.01 * (1.0 - ft)

        f_tilt = math.radians(random.uniform(4.0, 16.0))

        obj = bpy.data.objects.new(f"Filament_{i:02d}", filament_mesh)
        collection.objects.link(obj)

        pos_x = f_r * math.cos(f_phi)
        pos_y = f_r * math.sin(f_phi)

        rot_z = Matrix.Rotation(f_phi, 4, 'Z')
        rot_x = Matrix.Rotation(f_tilt, 4, 'X')

        obj.matrix_world = Matrix.Translation((pos_x, pos_y, f_z)) @ rot_z @ rot_x
        f_s = 0.8 + 0.3 * random.random()
        obj.scale = Vector((f_s, f_s, f_s * 1.3))

        created_objs.append(obj)

    # Join into one single object
    bpy.ops.object.select_all(action='DESELECT')
    for o in created_objs:
        o.select_set(True)

    bpy.context.view_layer.objects.active = created_objs[0]
    bpy.ops.object.join()

    succulent = bpy.context.view_layer.objects.active
    succulent.name = "Succulent_Plant"

    # Add Subdivision Surface for soft organic finish
    subsurf = succulent.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    for poly in succulent.data.polygons:
        poly.use_smooth = True

    # Assign material
    if succulent.data.materials:
        succulent.data.materials[0] = mat
    else:
        succulent.data.materials.append(mat)

    # Cleanup unused base meshes
    if leaf_mesh.users == 0:
        bpy.data.meshes.remove(leaf_mesh)
    if filament_mesh.users == 0:
        bpy.data.meshes.remove(filament_mesh)

    succulent.location = (0, 0, 0)
    return succulent

build_succulent_rosette()