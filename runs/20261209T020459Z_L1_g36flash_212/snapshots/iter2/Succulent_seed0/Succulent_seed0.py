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
    Parametrically generates a single fleshy, spoon-shaped succulent leaf.
    The leaf extends along the +Y axis with its top surface facing +Z.
    """
    bm = bmesh.new()

    ny = 16       # Segments along length
    n_ring = 14   # Radial segments around leaf cross-section

    verts_grid = []

    for i in range(ny):
        u = i / (ny - 1)  # 0.0 at base to 1.0 at tip
        y = u * 1.0       # Base length

        # Leaf profile curves
        # Width: narrow base, swells in middle-upper region, tapers to mucro tip
        width = math.sin(math.pi * (u ** 0.65)) * (1.0 - 0.20 * u) * 0.40
        
        # Thickness: thick fleshy middle, tapering gently to edges and tip
        thick = (1.0 - 0.75 * (u ** 1.5)) * 0.16
        
        # Longitudinal bending / recurve
        z_offset = 0.06 * (u ** 1.8)

        ring_verts = []
        if i == ny - 1:
            # Single sharp mucro tip vertex
            v = bm.verts.new((0.0, y, z_offset + 0.002))
            ring_verts.append(v)
        else:
            for j in range(n_ring):
                angle = 2.0 * math.pi * (j / n_ring)
                cos_a = math.cos(angle)
                sin_a = math.sin(angle)

                x = cos_a * width
                
                # Fleshy cross section shape: smooth flattened top surface, rounded keel bottom
                if sin_a > 0:
                    z_shape = sin_a * thick * 0.45 * (1.0 - 0.25 * (cos_a ** 2))
                else:
                    z_shape = sin_a * thick * 0.85

                z = z_shape + z_offset
                v = bm.verts.new((x, y, z))
                ring_verts.append(v)
                
        verts_grid.append(ring_verts)

    # Construct faces along length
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

    # Cap base opening
    r_base = verts_grid[0]
    bm.faces.new(reversed(r_base))

    bm.normal_update()
    
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def build_filament_mesh(name="FilamentMesh"):
    """
    Creates a small central filament / stamen-like tendril structure with a bulbous tip.
    """
    bm = bmesh.new()
    n_seg = 12
    n_ring = 8
    
    verts_grid = []
    for i in range(n_seg):
        u = i / (n_seg - 1)
        y = u * 0.14  # Length of filament
        
        # Profile: slender stalk with bulbous anther/tip head
        if u < 0.75:
            r = 0.004 * (1.0 - 0.3 * u)
        else:
            v_u = (u - 0.75) / 0.25
            r = 0.003 + 0.009 * math.sin(v_u * math.pi)

        z_off = 0.008 * (u ** 1.5)
        
        ring = []
        if i == n_seg - 1:
            v = bm.verts.new((0.0, y, z_off + 0.002))
            ring.append(v)
        else:
            for j in range(n_ring):
                a = 2.0 * math.pi * (j / n_ring)
                vx = r * math.cos(a)
                vz = z_off + r * math.sin(a)
                v = bm.verts.new((vx, y, vz))
                ring.append(v)
        verts_grid.append(ring)
        
    for i in range(n_seg - 2):
        r1 = verts_grid[i]
        r2 = verts_grid[i + 1]
        for j in range(n_ring):
            jn = (j + 1) % n_ring
            bm.faces.new([r1[j], r1[jn], r2[jn], r2[j]])
            
    r_last = verts_grid[n_seg - 2]
    v_tip = verts_grid[n_seg - 1][0]
    for j in range(n_ring):
        jn = (j + 1) % n_ring
        bm.faces.new([r_last[j], r_last[jn], v_tip])
        
    bm.faces.new(reversed(verts_grid[0]))
    bm.normal_update()
    
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh

# ------------------------------------------------------------------------------
# 2. Material Creation (Soft Pale Pink with Subsurface look)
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

    # Soft pale pink color
    base_pink = (0.95, 0.76, 0.81, 1.0)
    
    if 'Base Color' in node_bsdf.inputs:
        node_bsdf.inputs['Base Color'].default_value = base_pink
    
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.35
        
    if 'Specular IOR Level' in node_bsdf.inputs:
        node_bsdf.inputs['Specular IOR Level'].default_value = 0.5
    elif 'Specular' in node_bsdf.inputs:
        node_bsdf.inputs['Specular'].default_value = 0.5

    if 'Subsurface Weight' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface Weight'].default_value = 0.4
    elif 'Subsurface' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface'].default_value = 0.4
        
    if 'Subsurface Radius' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface Radius'].default_value = (1.0, 0.5, 0.5)

    links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])
    return mat

# ------------------------------------------------------------------------------
# 3. Rosette Assembly & Procedural Arrangement
# ------------------------------------------------------------------------------

def generate_succulent():
    leaf_mesh = build_leaf_mesh("BaseLeafMesh")
    filament_mesh = build_filament_mesh("BaseFilamentMesh")
    mat = create_succulent_material()

    collection = bpy.context.collection
    created_objects = []

    # Golden ratio angle in radians
    GOLDEN_ANGLE = 2.39996323  # ~137.50776 degrees
    
    TOTAL_LEAVES = 52
    random.seed(101)

    for k in range(TOTAL_LEAVES):
        t = k / (TOTAL_LEAVES - 1)  # 0.0 (innermost) to 1.0 (outermost)
        
        # Spiral angle with slight natural variation
        phi = k * GOLDEN_ANGLE + random.uniform(-0.02, 0.02)
        
        # Radial displacement: opens outward flatly
        r = 0.035 + 0.58 * (t ** 0.72)
        
        # Vertical height profile (compact flat rosette base)
        z = -0.10 * (t ** 1.2)
        
        # Tilt angle: inner leaves stand upright (~68 deg) to form cup core,
        # outer leaves flare outward flatly (~10 deg)
        tilt_deg = 68.0 - 58.0 * (t ** 0.65) + random.uniform(-1.5, 1.5)
        tilt_rad = math.radians(tilt_deg)

        # Scale progression: smooth growth from small center leaves to full outer leaves
        scale_val = 0.28 + 0.72 * (t ** 0.55)
        scale_x = scale_val * 0.90
        scale_y = scale_val * 1.00
        scale_z = scale_val * 0.70

        # Create leaf object
        obj = bpy.data.objects.new(f"Leaf_{k:02d}", leaf_mesh)
        collection.objects.link(obj)
        
        # Position base
        pos_x = r * math.cos(phi)
        pos_y = r * math.sin(phi)
        obj.location = Vector((pos_x, pos_y, z))

        # Rotation setup:
        # Orient leaf extending outwards radially along phi direction, pitched up by tilt_rad
        rot_z = Matrix.Rotation(phi - math.pi / 2.0, 4, 'Z')
        rot_x = Matrix.Rotation(tilt_rad, 4, 'X')
        rot_twist = Matrix.Rotation(random.uniform(-0.03, 0.03), 4, 'Y')
        
        obj.matrix_world = Matrix.Translation(obj.location) @ rot_z @ rot_x @ rot_twist
        obj.scale = Vector((scale_x, scale_y, scale_z))
        
        created_objects.append(obj)

    # --------------------------------------------------------------------------
    # Central Filaments (Protruding tendrils at the rosette center)
    # --------------------------------------------------------------------------
    NUM_FILAMENTS = 24
    for i in range(NUM_FILAMENTS):
        f_t = i / (NUM_FILAMENTS - 1)
        f_phi = i * GOLDEN_ANGLE + random.uniform(-0.05, 0.05)
        f_r = 0.004 + 0.030 * math.sqrt(f_t)
        f_z = 0.02 + 0.03 * (1.0 - f_t)

        # Standing nearly upright at the center core
        f_tilt = math.radians(75.0 + 12.0 * f_t + random.uniform(-2.0, 2.0))

        obj = bpy.data.objects.new(f"Filament_{i:02d}", filament_mesh)
        collection.objects.link(obj)

        pos_x = f_r * math.cos(f_phi)
        pos_y = f_r * math.sin(f_phi)
        obj.location = Vector((pos_x, pos_y, f_z))

        rot_z = Matrix.Rotation(f_phi - math.pi / 2.0, 4, 'Z')
        rot_x = Matrix.Rotation(f_tilt, 4, 'X')
        rot_twist = Matrix.Rotation(random.uniform(-0.1, 0.1), 4, 'Y')

        obj.matrix_world = Matrix.Translation(obj.location) @ rot_z @ rot_x @ rot_twist
        f_scale = 0.85 + 0.35 * random.uniform(0.8, 1.2)
        obj.scale = Vector((f_scale, f_scale, f_scale))

        created_objects.append(obj)

    # --------------------------------------------------------------------------
    # Join into Single Object and Apply Modifiers
    # --------------------------------------------------------------------------
    bpy.ops.object.select_all(action='DESELECT')
    for o in created_objects:
        o.select_set(True)

    bpy.context.view_layer.objects.active = created_objects[0]
    bpy.ops.object.join()

    succulent_obj = bpy.context.view_layer.objects.active
    succulent_obj.name = "Succulent_Plant"

    # Subdivision Surface modifier for fleshy organic smoothness
    subsurf = succulent_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Smooth shading
    for poly in succulent_obj.data.polygons:
        poly.use_smooth = True

    # Assign material
    if succulent_obj.data.materials:
        succulent_obj.data.materials[0] = mat
    else:
        succulent_obj.data.materials.append(mat)

    # Clean up base template meshes reference count if unlinked
    if leaf_mesh.users == 0:
        bpy.data.meshes.remove(leaf_mesh)
    if filament_mesh.users == 0:
        bpy.data.meshes.remove(filament_mesh)

    # Place object at origin
    succulent_obj.location = (0, 0, 0)
    
    return succulent_obj

# Execute generator
generate_succulent()