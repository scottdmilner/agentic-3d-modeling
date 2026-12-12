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
# 1. Base Mesh Builders
# ------------------------------------------------------------------------------

def build_leaf_mesh(name="SucculentLeafMesh"):
    """
    Parametrically generates a single fleshy, spatulate succulent leaf.
    Leaf extends along +Y, top surface faces +Z.
    """
    bm = bmesh.new()

    ny = 16       # Segments along length
    n_ring = 12   # Radial segments around leaf cross-section

    verts_grid = []

    for i in range(ny):
        u = i / (ny - 1)  # 0.0 at base to 1.0 at tip
        y = u * 0.8       # Base length

        # Leaf profile curves: narrow at base, swells in upper half, sharp tip
        width = math.sin(math.pi * (u ** 0.6)) * (1.0 - 0.15 * u) * 0.38
        thick = (1.0 - 0.75 * (u ** 1.5)) * 0.18
        
        # Slight upward recurve at tip
        z_offset = 0.08 * math.sin(u * math.pi * 0.8)

        ring_verts = []
        if i == ny - 1:
            # Tip point (mucro)
            v = bm.verts.new((0.0, y, z_offset + 0.005))
            ring_verts.append(v)
        else:
            for j in range(n_ring):
                angle = 2.0 * math.pi * (j / n_ring)
                cos_a = math.cos(angle)
                sin_a = math.sin(angle)

                x = cos_a * width
                
                # Fleshy cross section: slightly concave top, rounded keel underneath
                if sin_a > 0:
                    z_shape = sin_a * thick * 0.45 * (1.0 - 0.25 * (cos_a ** 2))
                else:
                    z_shape = sin_a * thick * 0.85

                z = z_shape + z_offset
                v = bm.verts.new((x, y, z))
                ring_verts.append(v)
                
        verts_grid.append(ring_verts)

    # Faces along length
    for i in range(ny - 2):
        r1 = verts_grid[i]
        r2 = verts_grid[i + 1]
        for j in range(n_ring):
            j_next = (j + 1) % n_ring
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

    # Connect last ring to tip vertex
    r_last = verts_grid[ny - 2]
    v_tip = verts_grid[ny - 1][0]
    for j in range(n_ring):
        j_next = (j + 1) % n_ring
        bm.faces.new([r_last[j], r_last[j_next], v_tip])

    # Cap base
    r_base = verts_grid[0]
    bm.faces.new(reversed(r_base))

    bm.normal_update()
    
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def build_filament_mesh(name="FilamentMesh"):
    """
    Creates a central filament / inner tendril structure.
    """
    bm = bmesh.new()
    n_seg = 8
    n_ring = 6
    
    verts_grid = []
    for i in range(n_seg):
        u = i / (n_seg - 1)
        z = u * 0.15
        r = 0.006 * (1.0 - 0.5 * u) if i < n_seg - 1 else 0.009  # Bulbous tip
        
        ring = []
        for j in range(n_ring):
            a = 2.0 * math.pi * (j / n_ring)
            vx = r * math.cos(a) + 0.008 * math.sin(u * math.pi * 1.2)
            vy = r * math.sin(a)
            v = bm.verts.new((vx, vy, z))
            ring.append(v)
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
# 2. Material Creation (Soft Pale Pink)
# ------------------------------------------------------------------------------

def create_succulent_material():
    mat = bpy.data.materials.new(name="SoftPalePinkSucculent")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_output = nodes.new(type='ShaderNodeOutputMaterial')
    node_output.location = (400, 0)

    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (0, 0)

    # Soft pale pink base color
    base_pink = (0.95, 0.74, 0.79, 1.0)
    
    if 'Base Color' in node_bsdf.inputs:
        node_bsdf.inputs['Base Color'].default_value = base_pink
    
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.35
        
    if 'Specular IOR Level' in node_bsdf.inputs:
        node_bsdf.inputs['Specular IOR Level'].default_value = 0.5
    elif 'Specular' in node_bsdf.inputs:
        node_bsdf.inputs['Specular'].default_value = 0.5

    # Subsurface scattering
    if 'Subsurface Weight' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface Weight'].default_value = 0.3
    elif 'Subsurface' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface'].default_value = 0.3

    links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])
    return mat

# ------------------------------------------------------------------------------
# 3. Rosette Assembly
# ------------------------------------------------------------------------------

def generate_succulent():
    leaf_mesh = build_leaf_mesh("BaseLeafMesh")
    filament_mesh = build_filament_mesh("BaseFilamentMesh")
    mat = create_succulent_material()

    collection = bpy.context.collection
    created_objects = []

    GOLDEN_ANGLE = 2.39996323  # ~137.5 degrees
    TOTAL_LEAVES = 54
    random.seed(101)

    for k in range(TOTAL_LEAVES):
        t = k / (TOTAL_LEAVES - 1)  # 0.0 (innermost core) to 1.0 (outermost rim)
        
        phi = k * GOLDEN_ANGLE + random.uniform(-0.02, 0.02)
        
        # Radial distance from rosette axis
        r = 0.02 + 0.52 * (t ** 0.75)
        
        # Height: innermost leaves set slightly higher, outer set lower
        z = 0.06 * (1.0 - t ** 1.1) - 0.02
        
        # TILT CORRECTION:
        # Inner leaves (t ~ 0) stand almost vertical (~75 deg)
        # Outer leaves (t ~ 1) flare out horizontally (~12 deg)
        tilt_deg = 76.0 - 64.0 * (t ** 0.75) + random.uniform(-1.5, 1.5)
        tilt_rad = math.radians(tilt_deg)

        # Scale progression: tiny at center, full size at outer layers
        scale_val = 0.22 + 0.78 * (t ** 0.5)
        scale_x = scale_val * (1.0 + 0.1 * random.uniform(-1, 1))
        scale_y = scale_val
        scale_z = scale_val * (1.0 - 0.15 * t)

        obj = bpy.data.objects.new(f"Leaf_{k:02d}", leaf_mesh)
        collection.objects.link(obj)

        pos_x = r * math.cos(phi)
        pos_y = r * math.sin(phi)
        
        rot_z = Matrix.Rotation(phi - math.pi / 2.0, 4, 'Z')
        rot_x = Matrix.Rotation(tilt_rad, 4, 'X')
        rot_twist = Matrix.Rotation(random.uniform(-0.04, 0.04), 4, 'Y')
        
        obj.matrix_world = Matrix.Translation((pos_x, pos_y, z)) @ rot_z @ rot_x @ rot_twist
        obj.scale = Vector((scale_x, scale_y, scale_z))
        
        created_objects.append(obj)

    # Central Filaments
    NUM_FILAMENTS = 16
    for i in range(NUM_FILAMENTS):
        f_t = i / NUM_FILAMENTS
        f_phi = i * GOLDEN_ANGLE * 1.3 + random.uniform(-0.1, 0.1)
        f_r = 0.005 + 0.018 * f_t
        f_z = 0.05 + 0.02 * (1.0 - f_t)

        f_tilt = math.radians(random.uniform(5.0, 18.0))

        obj = bpy.data.objects.new(f"Filament_{i:02d}", filament_mesh)
        collection.objects.link(obj)

        pos_x = f_r * math.cos(f_phi)
        pos_y = f_r * math.sin(f_phi)

        rot_z = Matrix.Rotation(f_phi, 4, 'Z')
        rot_x = Matrix.Rotation(f_tilt, 4, 'X')

        obj.matrix_world = Matrix.Translation((pos_x, pos_y, f_z)) @ rot_z @ rot_x
        f_scale = 0.7 + 0.3 * random.uniform(0.8, 1.2)
        obj.scale = Vector((f_scale, f_scale, f_scale * 1.2))

        created_objects.append(obj)

    # Join into single object
    bpy.ops.object.select_all(action='DESELECT')
    for o in created_objects:
        o.select_set(True)

    bpy.context.view_layer.objects.active = created_objects[0]
    bpy.ops.object.join()

    succulent_obj = bpy.context.view_layer.objects.active
    succulent_obj.name = "Succulent_Plant"

    # Subdivision surface for organic smoothness
    subsurf = succulent_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    for poly in succulent_obj.data.polygons:
        poly.use_smooth = True

    if succulent_obj.data.materials:
        succulent_obj.data.materials[0] = mat
    else:
        succulent_obj.data.materials.append(mat)

    # Cleanup temporary mesh references
    if leaf_mesh.users == 0:
        bpy.data.meshes.remove(leaf_mesh)
    if filament_mesh.users == 0:
        bpy.data.meshes.remove(filament_mesh)

    succulent_obj.location = (0, 0, 0)
    return succulent_obj

generate_succulent()