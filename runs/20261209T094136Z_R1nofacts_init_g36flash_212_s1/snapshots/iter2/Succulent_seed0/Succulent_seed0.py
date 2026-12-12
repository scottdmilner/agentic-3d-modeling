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
    Parametrically generates a single thick, fleshy, paddle-shaped succulent leaf.
    The leaf extends along the +Y axis with its top surface facing +Z.
    """
    bm = bmesh.new()

    ny = 18       # Segments along length
    n_ring = 14   # Radial segments around leaf cross-section

    verts_grid = []

    for i in range(ny):
        u = i / (ny - 1)  # 0.0 at base to 1.0 at tip
        y = u * 1.0       # Base length

        # Leaf profile curves
        # Width: plump paddle shape, widening in mid-body and tapering to tip
        width = math.sin(math.pi * (u ** 0.55)) * (1.0 - 0.25 * u) * 0.46
        
        # Thickness: thick fleshy base and center, tapering gently toward tip
        thick = 0.25 * (1.0 - 0.72 * (u ** 1.4))
        
        # Slight upward spoon curve along length
        z_offset = 0.07 * (u ** 1.8)

        ring_verts = []
        if i == ny - 1:
            # Sharp tip vertex (mucro point)
            v = bm.verts.new((0.0, y, z_offset + 0.005))
            ring_verts.append(v)
        else:
            for j in range(n_ring):
                angle = 2.0 * math.pi * (j / n_ring)
                cos_a = math.cos(angle)
                sin_a = math.sin(angle)

                x = cos_a * width
                
                # Fleshy cross section shape: gently flattened/concave upper surface, convex keel bottom
                if sin_a > 0:
                    z_shape = sin_a * thick * 0.45 * (1.0 - 0.2 * (cos_a ** 2))
                else:
                    z_shape = sin_a * thick * 0.88

                z = z_shape + z_offset
                v = bm.verts.new((x, y, z))
                ring_verts.append(v)
                
        verts_grid.append(ring_verts)

    # Construct faces along the length
    for i in range(ny - 2):
        r1 = verts_grid[i]
        r2 = verts_grid[i + 1]
        for j in range(n_ring):
            jn = (j + 1) % n_ring
            bm.faces.new([r1[j], r1[jn], r2[jn], r2[j]])

    # Connect last ring to tip vertex
    r_last = verts_grid[ny - 2]
    v_tip = verts_grid[ny - 1][0]
    for j in range(n_ring):
        jn = (j + 1) % n_ring
        bm.faces.new([r_last[j], r_last[jn], v_tip])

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
    Creates small central filaments / inner tendril structures.
    """
    bm = bmesh.new()
    n_seg = 10
    n_ring = 8
    
    verts_grid = []
    for i in range(n_seg):
        u = i / (n_seg - 1)
        y = u * 0.15
        
        r = (0.01 * (1.0 - 0.6 * u)) if i < n_seg - 1 else 0.0
        x_off = 0.012 * (u ** 1.5)
        z_off = 0.008 * math.sin(u * math.pi)
        
        ring = []
        if i == n_seg - 1:
            v = bm.verts.new((x_off, y, z_off + 0.005))
            ring.append(v)
        else:
            for j in range(n_ring):
                a = 2.0 * math.pi * (j / n_ring)
                vx = x_off + r * math.cos(a)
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
# 2. Material Creation (Soft Pale Pink with Subsurface Scattering)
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

    base_pink = (0.96, 0.78, 0.82, 1.0)
    
    if 'Base Color' in node_bsdf.inputs:
        node_bsdf.inputs['Base Color'].default_value = base_pink
    
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.35
        
    if 'Specular IOR Level' in node_bsdf.inputs:
        node_bsdf.inputs['Specular IOR Level'].default_value = 0.5
    elif 'Specular' in node_bsdf.inputs:
        node_bsdf.inputs['Specular'].default_value = 0.5

    if 'Subsurface Weight' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface Weight'].default_value = 0.40
    elif 'Subsurface' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface'].default_value = 0.40
        
    if 'Subsurface Radius' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface Radius'].default_value = (1.0, 0.6, 0.6)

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

    GOLDEN_ANGLE = 2.39996323  # ~137.50776 degrees
    TOTAL_LEAVES = 76
    
    random.seed(42)

    for k in range(TOTAL_LEAVES):
        t = k / (TOTAL_LEAVES - 1)  # 0.0 (innermost core) to 1.0 (outermost base layer)
        
        phi = k * GOLDEN_ANGLE + random.uniform(-0.02, 0.02)
        
        # Distance from rosette center (tight center stepping out to full spread)
        r = 0.008 + 0.52 * (t ** 0.72)
        
        # Compact vertical layout (innermost leaves slightly elevated, outer leaves lower)
        z = 0.03 * (1.0 - t ** 1.3) - 0.04 * (t ** 1.5)
        
        # Tilt angle: inner leaves stand nearly vertical (~78 deg) to close the central gap,
        # middle leaves spread outward (~40 deg), outer leaves lie flat/horizontal (~10 deg)
        tilt_deg = 78.0 - 68.0 * (t ** 0.75) + random.uniform(-1.5, 1.5)
        tilt_rad = math.radians(tilt_deg)

        # Scale progression: smaller leaves filling inner core, expanding to full size mid/outer
        scale_val = 0.25 + 0.75 * math.sin(math.pi * t * 0.65 + 0.15)
        scale_val = min(scale_val, 1.0)

        scale_x = scale_val * (1.0 + 0.1 * t)
        scale_y = scale_val * (1.0 + 0.2 * t)
        scale_z = scale_val * (0.85 + 0.15 * (1.0 - t))

        obj = bpy.data.objects.new(f"Leaf_{k:02d}", leaf_mesh)
        collection.objects.link(obj)
        
        pos_x = r * math.cos(phi)
        pos_y = r * math.sin(phi)
        obj.location = Vector((pos_x, pos_y, z))

        rot_z = Matrix.Rotation(phi - math.pi / 2.0, 4, 'Z')
        rot_x = Matrix.Rotation(tilt_rad, 4, 'X')
        rot_twist = Matrix.Rotation(random.uniform(-0.04, 0.04), 4, 'Y')
        
        obj.matrix_world = Matrix.Translation(obj.location) @ rot_z @ rot_x @ rot_twist
        obj.scale = Vector((scale_x, scale_y, scale_z))
        
        created_objects.append(obj)

    # --------------------------------------------------------------------------
    # Central Filaments (Protruding at innermost core)
    # --------------------------------------------------------------------------
    NUM_FILAMENTS = 16
    for i in range(NUM_FILAMENTS):
        f_t = i / NUM_FILAMENTS
        f_phi = i * GOLDEN_ANGLE * 1.5 + random.uniform(-0.1, 0.1)
        f_r = 0.002 + 0.015 * f_t
        f_z = 0.035 + 0.015 * (1.0 - f_t)

        f_tilt = math.radians(10.0 + 20.0 * f_t + random.uniform(-3.0, 3.0))

        obj = bpy.data.objects.new(f"Filament_{i:02d}", filament_mesh)
        collection.objects.link(obj)

        pos_x = f_r * math.cos(f_phi)
        pos_y = f_r * math.sin(f_phi)
        obj.location = Vector((pos_x, pos_y, f_z))

        rot_z = Matrix.Rotation(f_phi - math.pi / 2.0, 4, 'Z')
        rot_x = Matrix.Rotation(f_tilt, 4, 'X')

        obj.matrix_world = Matrix.Translation(obj.location) @ rot_z @ rot_x
        f_scale = 0.5 + 0.3 * (1.0 - f_t)
        obj.scale = Vector((f_scale, f_scale * 1.2, f_scale))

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

    subsurf = succulent_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    for poly in succulent_obj.data.polygons:
        poly.use_smooth = True

    if succulent_obj.data.materials:
        succulent_obj.data.materials[0] = mat
    else:
        succulent_obj.data.materials.append(mat)

    if leaf_mesh.users == 0:
        bpy.data.meshes.remove(leaf_mesh)
    if filament_mesh.users == 0:
        bpy.data.meshes.remove(filament_mesh)

    succulent_obj.location = (0, 0, 0)
    
    return succulent_obj

# Execute generator
generate_succulent()
