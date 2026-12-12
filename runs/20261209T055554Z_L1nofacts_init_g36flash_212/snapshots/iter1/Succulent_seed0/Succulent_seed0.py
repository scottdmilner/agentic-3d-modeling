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
# 1. Base Mesh Builders
# ------------------------------------------------------------------------------

def build_leaf_mesh(name="SucculentLeafMesh"):
    """
    Parametrically generates a single fleshy, spoon-shaped succulent leaf.
    The leaf extends along the +Y axis with its top surface facing +Z.
    """
    bm = bmesh.new()

    ny = 18       # Segments along length
    n_ring = 14   # Radial segments around leaf cross-section

    verts_grid = []

    for i in range(ny):
        u = i / (ny - 1)  # 0.0 at base to 1.0 at tip
        y = u * 0.85      # Leaf length

        # Leaf profile curves
        # Width: starts narrow at base, swells in upper-middle, tapers to point
        width = math.sin(math.pi * (u ** 0.6)) * (1.0 - 0.2 * u) * 0.38
        
        # Thickness: thick near base/middle, tapering near tip
        thick = (1.0 - 0.8 * (u ** 1.5)) * 0.18
        
        # Longitudinal bending/curvature (gentle recurve)
        z_offset = 0.08 * math.sin(u * math.pi * 0.9) - 0.03 * (u ** 2)

        ring_verts = []
        if i == ny - 1:
            # Single sharp tip (mucro) vertex
            v = bm.verts.new((0.0, y, z_offset + 0.004))
            ring_verts.append(v)
        else:
            for j in range(n_ring):
                angle = 2.0 * math.pi * (j / n_ring)
                cos_a = math.cos(angle)
                sin_a = math.sin(angle)

                x = cos_a * width
                
                # Fleshy cross section shape: slightly concave top, rounded keel bottom
                if sin_a > 0:
                    z_shape = sin_a * thick * 0.45 * (1.0 - 0.25 * (cos_a ** 2))
                else:
                    z_shape = sin_a * thick * 0.9

                z = z_shape + z_offset
                v = bm.verts.new((x, y, z))
                ring_verts.append(v)
                
        verts_grid.append(ring_verts)

    # Construct faces along the length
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
    Creates a small central filament / inner tendril structure.
    Extends along local +Z axis so it stands upright in the rosette core.
    """
    bm = bmesh.new()
    n_seg = 14
    n_ring = 8
    
    verts_grid = []
    for i in range(n_seg):
        u = i / (n_seg - 1)
        z = u * 0.18  # Filament height
        
        # Radius along length: thin stem with tiny bulbous tip near top
        if u < 0.85:
            r = 0.005 * (1.0 - 0.3 * u)
        elif u < 0.95:
            # Subtle bulb swell
            r_t = (u - 0.85) / 0.1
            r = 0.0035 + 0.004 * math.sin(r_t * math.pi)
        else:
            r = 0.001
            
        # Subtle organic curve along X/Y
        x_off = 0.015 * (u ** 1.5)
        y_off = 0.005 * math.sin(u * math.pi)
        
        ring = []
        if i == n_seg - 1:
            # Tip vertex
            v = bm.verts.new((x_off, y_off, z + 0.005))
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
# 2. Rosette Assembly & Procedural Arrangement
# ------------------------------------------------------------------------------

def generate_succulent():
    leaf_mesh = build_leaf_mesh("BaseLeafMesh")
    filament_mesh = build_filament_mesh("BaseFilamentMesh")

    collection = bpy.context.collection
    created_objects = []

    # Golden ratio angle in radians (~137.5 degrees)
    GOLDEN_ANGLE = 2.39996323
    
    TOTAL_LEAVES = 75
    random.seed(42)  # Deterministic variation

    for k in range(TOTAL_LEAVES):
        t = k / (TOTAL_LEAVES - 1)  # 0.0 (innermost) to 1.0 (outermost)
        
        # Spiral angle with slight random jitter
        phi = k * GOLDEN_ANGLE + random.uniform(-0.02, 0.02)
        
        # Radial displacement from rosette center
        r = 0.015 + 0.58 * (t ** 0.65)
        
        # Height: innermost leaves are slightly higher, outer leaves drop down
        z = 0.06 - 0.16 * (t ** 1.25)
        
        # Pitch angle (elevation above horizontal plane XY):
        # Innermost leaves stand almost upright (~78 degrees above horizontal)
        # Outermost leaves open wide and spread slightly downwards (~ -6 degrees)
        pitch_deg = 78.0 - 84.0 * (t ** 0.65) + random.uniform(-1.5, 1.5)
        pitch_rad = math.radians(pitch_deg)

        # Scale progression:
        # Inner leaves are small tight buds, middle are large and full, outer stay broad
        scale_base = 0.25 + 0.75 * math.sin(math.pi * (t ** 0.5) * 0.75)
        scale_x = scale_base * (1.0 + 0.1 * t)
        scale_y = scale_base * (1.0 + 0.15 * t)
        scale_z = scale_base * (1.0 - 0.1 * t)

        # Create leaf object
        obj = bpy.data.objects.new(f"Leaf_{k:03d}", leaf_mesh)
        collection.objects.link(obj)
        
        # Base location
        pos_x = r * math.cos(phi)
        pos_y = r * math.sin(phi)
        obj.location = Vector((pos_x, pos_y, z))

        # Leaf geometry extends along +Y in local space.
        # 1. Rotate around Z by (phi - pi/2) so +Y points radially outward at angle phi.
        # 2. Rotate around X by pitch_rad so +Y tilts upward above XY plane by pitch_rad.
        rot_z = Matrix.Rotation(phi - math.pi / 2.0, 4, 'Z')
        rot_x = Matrix.Rotation(pitch_rad, 4, 'X')
        rot_twist = Matrix.Rotation(random.uniform(-0.04, 0.04), 4, 'Y')
        
        obj.matrix_world = Matrix.Translation(obj.location) @ rot_z @ rot_x @ rot_twist
        obj.scale = Vector((scale_x, scale_y, scale_z))
        
        created_objects.append(obj)

    # --------------------------------------------------------------------------
    # Central Filaments (Small protruding tendrils at the rosette core)
    # --------------------------------------------------------------------------
    NUM_FILAMENTS = 28
    for i in range(NUM_FILAMENTS):
        f_t = i / (NUM_FILAMENTS - 1)
        f_phi = i * GOLDEN_ANGLE * 1.3 + random.uniform(-0.1, 0.1)
        f_r = 0.003 + 0.028 * (f_t ** 0.7)
        f_z = 0.05 + 0.025 * (1.0 - 0.5 * f_t)

        # Outward tilt from vertical +Z axis (5 to 22 degrees)
        f_tilt = math.radians(5.0 + 20.0 * f_t + random.uniform(-2.0, 2.0))

        obj = bpy.data.objects.new(f"Filament_{i:02d}", filament_mesh)
        collection.objects.link(obj)

        pos_x = f_r * math.cos(f_phi)
        pos_y = f_r * math.sin(f_phi)
        obj.location = Vector((pos_x, pos_y, f_z))

        # Filament geometry extends along local +Z.
        # Rotate Z to face outward direction, then tilt around X away from vertical.
        rot_z = Matrix.Rotation(f_phi, 4, 'Z')
        rot_tilt = Matrix.Rotation(f_tilt, 4, 'X')

        obj.matrix_world = Matrix.Translation(obj.location) @ rot_z @ rot_tilt
        f_scale = 0.7 + 0.4 * random.uniform(0.8, 1.2)
        obj.scale = Vector((f_scale, f_scale, f_scale * 1.1))

        created_objects.append(obj)

    # --------------------------------------------------------------------------
    # Join into Single Object and Apply Smooth Subdivision
    # --------------------------------------------------------------------------
    bpy.ops.object.select_all(action='DESELECT')
    for o in created_objects:
        o.select_set(True)

    bpy.context.view_layer.objects.active = created_objects[0]
    bpy.ops.object.join()

    succulent_obj = bpy.context.view_layer.objects.active
    succulent_obj.name = "Succulent_Plant"

    # Add Subdivision Surface modifier for ultra-smooth fleshy leaves
    subsurf = succulent_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Set shade smooth
    for poly in succulent_obj.data.polygons:
        poly.use_smooth = True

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
