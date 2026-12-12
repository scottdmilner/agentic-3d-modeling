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
    Parametrically generates a thick, fleshy, spoon-shaped succulent leaf.
    The leaf extends along the +Y axis with its top surface facing +Z.
    """
    bm = bmesh.new()

    ny = 18       # Segments along length
    n_ring = 16   # Radial segments around leaf cross-section

    verts_grid = []

    for i in range(ny):
        u = i / (ny - 1)  # 0.0 at base to 1.0 at tip
        y = u * 1.0       # Base length

        # Leaf profile curves:
        # Width swells in the upper-middle, tapering to a pointed tip
        width = math.sin(math.pi * (u ** 0.55)) * (1.0 - 0.18 * u) * 0.38
        
        # Thickness is heavy near base/middle for a plump fleshy leaf
        thick = (1.0 - 0.75 * (u ** 1.5)) * 0.24
        
        # Gentle upward curve towards the leaf tip
        z_offset = 0.10 * math.sin(u * math.pi * 0.85)

        ring_verts = []
        if i == ny - 1:
            # Pointed tip vertex (mucro)
            v = bm.verts.new((0.0, y, z_offset + 0.002))
            ring_verts.append(v)
        else:
            for j in range(n_ring):
                angle = 2.0 * math.pi * (j / n_ring)
                cos_a = math.cos(angle)
                sin_a = math.sin(angle)

                x = cos_a * width
                
                # Fleshy profile: slightly concave top surface, rounded keel bottom
                if sin_a > 0:
                    # Inner / upper surface
                    z_shape = sin_a * thick * 0.45 * (1.0 - 0.35 * (cos_a ** 2))
                else:
                    # Outer / bottom convex surface
                    z_shape = sin_a * thick * 0.85

                z = z_shape + z_offset
                v = bm.verts.new((x, y, z))
                ring_verts.append(v)
                
        verts_grid.append(ring_verts)

    # Construct side quads along length
    for i in range(ny - 2):
        r1 = verts_grid[i]
        r2 = verts_grid[i + 1]
        for j in range(n_ring):
            j_next = (j + 1) % n_ring
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

    # Connect tip vertex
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
    Creates a delicate central filament / stamen structure extending along +Z.
    """
    bm = bmesh.new()
    n_seg = 12
    n_ring = 8
    
    verts_grid = []
    for i in range(n_seg):
        u = i / (n_seg - 1)
        z = u * 0.12
        
        # Tapering stem with a small bulbous head near top
        if u < 0.85:
            r = 0.006 * (1.0 - 0.4 * u)
        else:
            r = 0.009 * math.sin((u - 0.85) / 0.15 * math.pi) + 0.002
            
        x_off = 0.008 * math.sin(u * math.pi * 1.2)
        y_off = 0.008 * (1.0 - math.cos(u * math.pi * 1.2))
        
        ring = []
        if i == n_seg - 1:
            v = bm.verts.new((x_off, y_off, z + 0.004))
            ring.append(v)
        else:
            for j in range(n_ring):
                a = 2.0 * math.pi * (j / n_ring)
                vx = x_off + r * math.cos(a)
                vy = y_off + r * math.sin(a)
                v = bm.verts.new((vx, vy, z))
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

    base_pink = (0.95, 0.75, 0.80, 1.0)
    
    if 'Base Color' in node_bsdf.inputs:
        node_bsdf.inputs['Base Color'].default_value = base_pink
    
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.28
        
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
# 3. Compact Rosette Assembly
# ------------------------------------------------------------------------------

def generate_succulent():
    leaf_mesh = build_leaf_mesh("BaseLeafMesh")
    filament_mesh = build_filament_mesh("BaseFilamentMesh")
    mat = create_succulent_material()

    collection = bpy.context.collection
    created_objects = []

    GOLDEN_ANGLE = 2.39996323  # ~137.5 degrees
    TOTAL_LEAVES = 88
    
    random.seed(101)

    for k in range(TOTAL_LEAVES):
        t = k / (TOTAL_LEAVES - 1)  # 0.0 (innermost bud) to 1.0 (outermost rim)
        
        phi = k * GOLDEN_ANGLE + random.uniform(-0.02, 0.02)
        
        # Radial distance from central axis
        r = 0.005 + 0.38 * (t ** 0.75)
        
        # Rosette bowl profile: center is low, base slopes slightly
        z = -0.08 * (t ** 1.3)
        
        # Tilt angle: inner leaves point almost upright (82 deg), outer leaves spread flat (6 deg)
        tilt_deg = 82.0 * ((1.0 - t) ** 0.85) + 6.0 + random.uniform(-1.0, 1.0)
        tilt_rad = math.radians(tilt_deg)

        # Scale parameters: tight small leaf buds in center, large fleshy leaves outside
        scale_x = 0.22 + 0.78 * (t ** 0.50)
        scale_y = 0.25 + 0.75 * (t ** 0.50)
        scale_z = 0.28 + 0.72 * (t ** 0.60)

        obj = bpy.data.objects.new(f"Leaf_{k:02d}", leaf_mesh)
        collection.objects.link(obj)
        
        pos_x = r * math.cos(phi)
        pos_y = r * math.sin(phi)
        obj.location = Vector((pos_x, pos_y, z))

        # Leaf extends in +Y direction; rotate so +Y points radially outward, then tilt upward around local X
        rot_z = Matrix.Rotation(phi - math.pi / 2.0, 4, 'Z')
        rot_x = Matrix.Rotation(tilt_rad, 4, 'X')
        rot_roll = Matrix.Rotation(random.uniform(-0.04, 0.04), 4, 'Y')
        
        obj.matrix_world = Matrix.Translation(obj.location) @ rot_z @ rot_x @ rot_roll
        obj.scale = Vector((scale_x, scale_y, scale_z))
        
        created_objects.append(obj)

    # --------------------------------------------------------------------------
    # Central Filaments (Small protruding tendrils at the exact core)
    # --------------------------------------------------------------------------
    NUM_FILAMENTS = 24
    for i in range(NUM_FILAMENTS):
        f_phi = random.uniform(0.0, 2.0 * math.pi)
        f_r = random.uniform(0.002, 0.022)
        f_z = random.uniform(0.005, 0.025)

        obj = bpy.data.objects.new(f"Filament_{i:02d}", filament_mesh)
        collection.objects.link(obj)

        pos_x = f_r * math.cos(f_phi)
        pos_y = f_r * math.sin(f_phi)
        obj.location = Vector((pos_x, pos_y, f_z))

        tilt_rad = math.radians(random.uniform(5.0, 25.0))
        rot_z = Matrix.Rotation(f_phi, 4, 'Z')
        rot_x = Matrix.Rotation(tilt_rad, 4, 'X')

        obj.matrix_world = Matrix.Translation(obj.location) @ rot_z @ rot_x
        f_scale = random.uniform(0.7, 1.1)
        obj.scale = Vector((f_scale, f_scale, f_scale * random.uniform(0.9, 1.3)))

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

    # Subdivision Surface modifier for smooth fleshy organic surfaces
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

    # Clean up base template meshes
    if leaf_mesh.users == 0:
        bpy.data.meshes.remove(leaf_mesh)
    if filament_mesh.users == 0:
        bpy.data.meshes.remove(filament_mesh)

    succulent_obj.location = (0, 0, 0)
    return succulent_obj

# Execute generator
generate_succulent()
