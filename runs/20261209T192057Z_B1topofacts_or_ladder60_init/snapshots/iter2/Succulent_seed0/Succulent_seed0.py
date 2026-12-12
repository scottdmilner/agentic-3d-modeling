import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

# Clear existing objects in scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# ------------------------------------------------------------------------------
# 1. Base Mesh Builders (Pure Quad Topology Box-Grid Structures)
# ------------------------------------------------------------------------------

def build_leaf_mesh(name="SucculentLeafMesh"):
    """
    Parametrically generates a single fleshy succulent leaf using pure quad topology.
    Built from a 3D box grid (nx x ny x 1) so every face is a quad, with zero triangles
    or n-gons, and maximum vertex valence of 4.
    """
    bm = bmesh.new()

    nx = 6   # Grid segments across width
    ny = 14  # Grid segments along length
    V = {}

    for i in range(nx + 1):
        for j in range(ny + 1):
            for k in range(2):
                u = j / ny                       # 0.0 at base to 1.0 at tip
                v = -1.0 + 2.0 * (i / nx)        # -1.0 to 1.0 across width

                # Leaf profile curves
                # Width: starts narrow at base, swells in upper-middle, tapers to point
                width = math.sin(math.pi * (u ** 0.65)) * (1.0 - 0.22 * u) * 0.42 + 0.012
                
                # Thickness: thick near base/middle, tapering near tip
                thick = (1.0 - 0.82 * (u ** 1.6)) * 0.20 + 0.008
                
                # Longitudinal bending/curvature
                z_offset = 0.14 * math.sin(u * math.pi * 0.85) - 0.04 * (u ** 2)

                x = v * width
                
                if k == 1:
                    # Top surface profile: smooth flat-to-concave crown
                    z_shape = thick * 0.45 * (1.0 - 0.25 * (v ** 2))
                else:
                    # Bottom surface profile: convex keel
                    z_shape = -thick * (0.75 - 0.25 * (v ** 2))

                z = z_offset + z_shape
                y = u * 1.0

                V[(i, j, k)] = bm.verts.new((x, y, z))

    # Top surface quads (k=1)
    for i in range(nx):
        for j in range(ny):
            bm.faces.new([V[(i, j, 1)], V[(i + 1, j, 1)], V[(i + 1, j + 1, 1)], V[(i, j + 1, 1)]])

    # Bottom surface quads (k=0)
    for i in range(nx):
        for j in range(ny):
            bm.faces.new([V[(i, j, 0)], V[(i, j + 1, 0)], V[(i + 1, j + 1, 0)], V[(i + 1, j, 0)]])

    # Left side quads (i=0)
    for j in range(ny):
        bm.faces.new([V[(0, j, 0)], V[(0, j, 1)], V[(0, j + 1, 1)], V[(0, j + 1, 0)]])

    # Right side quads (i=nx)
    for j in range(ny):
        bm.faces.new([V[(nx, j, 0)], V[(nx, j + 1, 0)], V[(nx, j + 1, 1)], V[(nx, j, 1)]])

    # Base cap quads (j=0)
    for i in range(nx):
        bm.faces.new([V[(i, 0, 0)], V[(i + 1, 0, 0)], V[(i + 1, 0, 1)], V[(i, 0, 1)]])

    # Tip cap quads (j=ny)
    for i in range(nx):
        bm.faces.new([V[(i, ny, 0)], V[(i, ny, 1)], V[(i + 1, ny, 1)], V[(i + 1, ny, 0)]])

    bm.normal_update()
    
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def build_filament_mesh(name="FilamentMesh"):
    """
    Creates a small central filament using pure quad box topology.
    """
    bm = bmesh.new()

    nx = 4
    ny = 10
    V = {}

    for i in range(nx + 1):
        for j in range(ny + 1):
            for k in range(2):
                u = j / ny
                v = -1.0 + 2.0 * (i / nx)

                r = 0.012 * (1.0 - 0.75 * u) + 0.002
                x_off = 0.02 * (u ** 1.8)
                z_off = 0.01 * math.sin(u * math.pi)

                x = x_off + v * r
                if k == 1:
                    z = z_off + r * (1.0 - 0.4 * (v ** 2))
                else:
                    z = z_off - r * (1.0 - 0.4 * (v ** 2))

                y = u * 0.22

                V[(i, j, k)] = bm.verts.new((x, y, z))

    # Top surface quads
    for i in range(nx):
        for j in range(ny):
            bm.faces.new([V[(i, j, 1)], V[(i + 1, j, 1)], V[(i + 1, j + 1, 1)], V[(i, j + 1, 1)]])

    # Bottom surface quads
    for i in range(nx):
        for j in range(ny):
            bm.faces.new([V[(i, j, 0)], V[(i, j + 1, 0)], V[(i + 1, j + 1, 0)], V[(i + 1, j, 0)]])

    # Left side quads
    for j in range(ny):
        bm.faces.new([V[(0, j, 0)], V[(0, j, 1)], V[(0, j + 1, 1)], V[(0, j + 1, 0)]])

    # Right side quads
    for j in range(ny):
        bm.faces.new([V[(nx, j, 0)], V[(nx, j + 1, 0)], V[(nx, j + 1, 1)], V[(nx, j, 1)]])

    # Base cap quads
    for i in range(nx):
        bm.faces.new([V[(i, 0, 0)], V[(i + 1, 0, 0)], V[(i + 1, 0, 1)], V[(i, 0, 1)]])

    # Tip cap quads
    for i in range(nx):
        bm.faces.new([V[(i, ny, 0)], V[(i, ny, 1)], V[(i + 1, ny, 1)], V[(i + 1, ny, 0)]])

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

    # Clear default nodes
    nodes.clear()

    # Output node
    node_output = nodes.new(type='ShaderNodeOutputMaterial')
    node_output.location = (400, 0)

    # Principled BSDF
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (0, 0)

    # Color settings - Soft pale pink
    base_pink = (0.96, 0.76, 0.80, 1.0)
    
    # Set properties safely for Blender 4.x / 5.0 API
    if 'Base Color' in node_bsdf.inputs:
        node_bsdf.inputs['Base Color'].default_value = base_pink
    
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.32
        
    if 'Specular IOR Level' in node_bsdf.inputs:
        node_bsdf.inputs['Specular IOR Level'].default_value = 0.5
    elif 'Specular' in node_bsdf.inputs:
        node_bsdf.inputs['Specular'].default_value = 0.5

    # Subsurface scattering for fleshy appearance
    if 'Subsurface Weight' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface Weight'].default_value = 0.35
    elif 'Subsurface' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface'].default_value = 0.35
        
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
    
    TOTAL_LEAVES = 64
    
    random.seed(42)  # Deterministic variation

    for k in range(TOTAL_LEAVES):
        t = k / (TOTAL_LEAVES - 1)  # 0.0 (innermost) to 1.0 (outermost)
        
        # Spiral angle with slight random jitter
        phi = k * GOLDEN_ANGLE + random.uniform(-0.03, 0.03)
        
        # Radial displacement from rosette center
        r = 0.02 + 0.65 * (t ** 0.62)
        
        # Vertical placement (outer leaves sit slightly lower)
        z = -0.16 * (t ** 1.35) + 0.04
        
        # Tilt angle: inner leaves point upward (~14 deg), outer leaves spread flat/downward (~83 deg)
        tilt_deg = 14.0 + 69.0 * (t ** 0.68) + random.uniform(-1.5, 1.5)
        tilt_rad = math.radians(tilt_deg)

        # Scale progression: inner are small, middle/outer are full size
        scale_val = 0.22 + 0.78 * math.sin(math.pi * t * 0.72) ** 0.85
        scale_x = scale_val * (1.0 + 0.15 * t)
        scale_y = scale_val * (1.0 + 0.05 * t)
        scale_z = scale_val * (1.0 - 0.12 * t)

        # Create leaf object
        obj = bpy.data.objects.new(f"Leaf_{k:02d}", leaf_mesh)
        collection.objects.link(obj)
        
        # Position base
        pos_x = r * math.cos(phi)
        pos_y = r * math.sin(phi)
        obj.location = Vector((pos_x, pos_y, z))

        # Rotation setup:
        # Align leaf vector pointing outwards along phi direction
        rot_z = Matrix.Rotation(phi - math.pi / 2.0, 4, 'Z')
        rot_x = Matrix.Rotation(tilt_rad, 4, 'X')
        rot_twist = Matrix.Rotation(random.uniform(-0.05, 0.05), 4, 'Y')
        
        obj.matrix_world = Matrix.Translation(obj.location) @ rot_z @ rot_x @ rot_twist
        obj.scale = Vector((scale_x, scale_y, scale_z))
        
        created_objects.append(obj)

    # --------------------------------------------------------------------------
    # Central Filaments (Small protruding tendrils at the core)
    # --------------------------------------------------------------------------
    NUM_FILAMENTS = 18
    for i in range(NUM_FILAMENTS):
        f_t = i / NUM_FILAMENTS
        f_phi = i * GOLDEN_ANGLE * 1.5 + random.uniform(-0.1, 0.1)
        f_r = 0.005 + 0.025 * f_t
        f_z = 0.04 + 0.02 * (1.0 - f_t)

        f_tilt = math.radians(6.0 + 22.0 * f_t + random.uniform(-3.0, 3.0))

        obj = bpy.data.objects.new(f"Filament_{i:02d}", filament_mesh)
        collection.objects.link(obj)

        pos_x = f_r * math.cos(f_phi)
        pos_y = f_r * math.sin(f_phi)
        obj.location = Vector((pos_x, pos_y, f_z))

        rot_z = Matrix.Rotation(f_phi - math.pi / 2.0, 4, 'Z')
        rot_x = Matrix.Rotation(f_tilt, 4, 'X')

        obj.matrix_world = Matrix.Translation(obj.location) @ rot_z @ rot_x
        f_scale = 0.6 + 0.4 * (1.0 - f_t)
        obj.scale = Vector((f_scale, f_scale * 1.2, f_scale))

        created_objects.append(obj)

    # --------------------------------------------------------------------------
    # Join into Single Object and Apply Smooth Modifier
    # --------------------------------------------------------------------------
    bpy.ops.object.select_all(action='DESELECT')
    for o in created_objects:
        o.select_set(True)

    bpy.context.view_layer.objects.active = created_objects[0]
    bpy.ops.object.join()

    succulent_obj = bpy.context.view_layer.objects.active
    succulent_obj.name = "Succulent_Plant"

    # Add Subdivision Surface modifier for ultra-smooth fleshy organic leaves
    subsurf = succulent_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Set shade smooth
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

    # Center origin
    succulent_obj.location = (0, 0, 0)
    
    return succulent_obj

# Execute generator
generate_succulent()
