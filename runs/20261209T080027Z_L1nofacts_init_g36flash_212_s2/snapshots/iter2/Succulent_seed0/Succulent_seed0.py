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
    The leaf base sits at origin (0,0,0) and extends along +Y with top facing +Z.
    """
    bm = bmesh.new()

    ny = 16       # Length segments
    n_ring = 14   # Cross-section radial segments

    verts_grid = []

    for i in range(ny):
        u = i / (ny - 1)  # 0.0 (base) to 1.0 (tip)
        y = u * 1.0

        # Parametric width: narrow base, swells smoothly, tapers to mucro tip
        width = math.sin(math.pi * (u ** 0.65)) * (1.0 - 0.2 * u) * 0.38
        
        # Parametric thickness: thickest near middle, tapering towards tip
        thick = (1.0 - 0.8 * (u ** 1.5)) * 0.18
        
        # Gentle longitudinal recurve arch
        z_offset = 0.08 * math.sin(u * math.pi * 0.85) - 0.03 * (u ** 2)

        ring_verts = []
        if i == ny - 1:
            # Single sharp tip vertex (mucro)
            v = bm.verts.new((0.0, y, z_offset + 0.003))
            ring_verts.append(v)
        else:
            for j in range(n_ring):
                angle = 2.0 * math.pi * (j / n_ring)
                cos_a = math.cos(angle)
                sin_a = math.sin(angle)

                x = cos_a * width
                
                # Succulent cross section: slightly concave top face, deep rounded keel bottom
                if sin_a > 0:
                    z_shape = sin_a * thick * 0.45 * (1.0 - 0.25 * (cos_a ** 2))
                else:
                    z_shape = sin_a * thick * 0.95

                z = z_shape + z_offset
                v = bm.verts.new((x, y, z))
                ring_verts.append(v)
                
        verts_grid.append(ring_verts)

    # Face construction along length
    for i in range(ny - 2):
        r1 = verts_grid[i]
        r2 = verts_grid[i + 1]
        for j in range(n_ring):
            j_next = (j + 1) % n_ring
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

    # Tip quad-to-point fan
    r_last = verts_grid[ny - 2]
    v_tip = verts_grid[ny - 1][0]
    for j in range(n_ring):
        j_next = (j + 1) % n_ring
        bm.faces.new([r_last[j], r_last[j_next], v_tip])

    # Base cap
    r_base = verts_grid[0]
    bm.faces.new(reversed(r_base))

    bm.normal_update()
    
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def build_filament_mesh(name="FilamentMesh"):
    """
    Creates a delicate central filament/tendril with a rounded head.
    Extends along +Y from base (0,0,0).
    """
    bm = bmesh.new()
    n_seg = 12
    n_ring = 8
    
    verts_grid = []
    for i in range(n_seg):
        u = i / (n_seg - 1)
        y = u * 0.12  # Filament length
        
        # Stem tapering into a small rounded anther head at the tip
        if u < 0.75:
            r = 0.0055 * (1.0 - 0.25 * (u / 0.75))
        else:
            v_head = (u - 0.75) / 0.25
            r = 0.004 + 0.0055 * math.sin(math.pi * v_head)
            
        x_off = 0.012 * (u ** 1.5)
        z_off = 0.004 * (u ** 2)
        
        ring = []
        if i == n_seg - 1:
            v = bm.verts.new((x_off, y, z_off + 0.002))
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
# 2. Rosette Assembly & Procedural Arrangement
# ------------------------------------------------------------------------------

def generate_succulent():
    leaf_mesh = build_leaf_mesh("BaseLeafMesh")
    filament_mesh = build_filament_mesh("BaseFilamentMesh")

    collection = bpy.context.collection
    created_objects = []

    # Golden ratio angle (~137.5 degrees)
    GOLDEN_ANGLE = 2.39996323
    
    TOTAL_LEAVES = 62
    random.seed(42)

    # Generate leaf rosette
    for k in range(TOTAL_LEAVES):
        t = k / (TOTAL_LEAVES - 1)  # 0.0 (innermost core) to 1.0 (outermost rim)
        
        phi = k * GOLDEN_ANGLE + random.uniform(-0.02, 0.02)
        
        # Spreading radial distance
        r = 0.015 + 0.58 * (t ** 0.65)
        
        # Subtle vertical positioning: keeps rosette low, compact, and saucer-like
        z = 0.015 - 0.07 * (t ** 1.2)
        
        # Pitch angle relative to ground:
        # Inner leaves stand nearly vertical (70 deg), outer leaves open out horizontally (12 deg)
        pitch_deg = 70.0 - 58.0 * (t ** 0.72) + random.uniform(-1.5, 1.5)
        
        # Scale progression: inner leaves tiny, middle/outer full sized
        scale_val = 0.18 + 0.82 * (math.sin(math.pi * t * 0.72) ** 0.8)
        scale_x = scale_val * (1.0 + 0.1 * t)
        scale_y = scale_val * (1.0 + 0.02 * t)
        scale_z = scale_val * (1.0 - 0.1 * t)

        obj = bpy.data.objects.new(f"Leaf_{k:02d}", leaf_mesh)
        collection.objects.link(obj)
        
        pos_x = r * math.cos(phi)
        pos_y = r * math.sin(phi)
        obj.location = Vector((pos_x, pos_y, z))

        # Leaf rotation: orient outward radially, pitch up/flat according to layer depth
        rot_z = Matrix.Rotation(phi - math.pi / 2.0, 4, 'Z')
        rot_x = Matrix.Rotation(math.radians(-pitch_deg), 4, 'X')
        rot_twist = Matrix.Rotation(random.uniform(-0.03, 0.03), 4, 'Y')
        
        obj.matrix_world = Matrix.Translation(obj.location) @ rot_z @ rot_x @ rot_twist
        obj.scale = Vector((scale_x, scale_y, scale_z))
        
        created_objects.append(obj)

    # --------------------------------------------------------------------------
    # Central Filaments (Protruding tendrils at the rosette center)
    # --------------------------------------------------------------------------
    NUM_FILAMENTS = 22
    for i in range(NUM_FILAMENTS):
        f_t = i / (NUM_FILAMENTS - 1)
        f_phi = i * GOLDEN_ANGLE * 1.3 + random.uniform(-0.08, 0.08)
        f_r = 0.003 + 0.028 * f_t
        
        # Elevated slightly so they protrude cleanly above the central core
        f_z = 0.025 + 0.025 * (1.0 - f_t)
        f_pitch = 76.0 + random.uniform(-6.0, 6.0)

        obj = bpy.data.objects.new(f"Filament_{i:02d}", filament_mesh)
        collection.objects.link(obj)

        pos_x = f_r * math.cos(f_phi)
        pos_y = f_r * math.sin(f_phi)
        obj.location = Vector((pos_x, pos_y, f_z))

        rot_z = Matrix.Rotation(f_phi - math.pi / 2.0, 4, 'Z')
        rot_x = Matrix.Rotation(math.radians(-f_pitch), 4, 'X')

        obj.matrix_world = Matrix.Translation(obj.location) @ rot_z @ rot_x
        f_scale = 0.7 + 0.5 * (1.0 - f_t)
        obj.scale = Vector((f_scale, f_scale * 1.25, f_scale))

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

    # Subdivision Surface modifier for smooth fleshy surfaces
    subsurf = succulent_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Shade smooth
    for poly in succulent_obj.data.polygons:
        poly.use_smooth = True

    # Clean up base template meshes reference count if unlinked
    if leaf_mesh.users == 0:
        bpy.data.meshes.remove(leaf_mesh)
    if filament_mesh.users == 0:
        bpy.data.meshes.remove(filament_mesh)

    succulent_obj.location = (0, 0, 0)
    return succulent_obj

# Execute generator
generate_succulent()
