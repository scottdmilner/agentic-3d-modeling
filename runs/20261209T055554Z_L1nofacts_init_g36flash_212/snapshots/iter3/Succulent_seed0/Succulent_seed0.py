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
# 1. Parametric Mesh Builders for Leaf Variations & Filaments
# ------------------------------------------------------------------------------

def build_leaf_mesh(name, spoon_depth=0.5, keel_depth=1.0, tip_recurve=0.04, width_mult=1.0, thick_mult=1.0):
    """
    Generates a fleshy succulent leaf with custom curvature, cupping, and keel profiles.
    Extends along local +Y axis, top surface +Z.
    """
    bm = bmesh.new()

    ny = 18       # Longitudinal segments
    n_ring = 14   # Cross-section segments

    verts_grid = []

    for i in range(ny):
        u = i / (ny - 1)  # 0.0 (base) to 1.0 (tip)
        y = u * 0.85      # Length

        # Width profile: narrow base, swells, tapers to mucro tip
        width = math.sin(math.pi * (u ** 0.55)) * (1.0 - 0.22 * u) * 0.38 * width_mult
        
        # Thickness profile
        thick = (1.0 - 0.78 * (u ** 1.4)) * 0.18 * thick_mult
        
        # Longitudinal bending / S-recurve
        z_offset = (0.09 * math.sin(u * math.pi * 0.85) - tip_recurve * (u ** 2.2))

        ring_verts = []
        if i == ny - 1:
            # Pointed mucro tip vertex
            v = bm.verts.new((0.0, y, z_offset + 0.005))
            ring_verts.append(v)
        else:
            for j in range(n_ring):
                angle = 2.0 * math.pi * (j / n_ring)
                cos_a = math.cos(angle)
                sin_a = math.sin(angle)

                x = cos_a * width
                
                # Fleshy cupped top, keeled bottom
                if sin_a > 0:
                    z_shape = sin_a * thick * spoon_depth * (1.0 - 0.35 * (cos_a ** 2))
                else:
                    z_shape = sin_a * thick * (1.0 + keel_depth * (1.0 - abs(cos_a)))

                z = z_shape + z_offset
                v = bm.verts.new((x, y, z))
                ring_verts.append(v)
                
        verts_grid.append(ring_verts)

    # Face construction
    for i in range(ny - 2):
        r1 = verts_grid[i]
        r2 = verts_grid[i + 1]
        for j in range(n_ring):
            jn = (j + 1) % n_ring
            bm.faces.new([r1[j], r1[jn], r2[jn], r2[j]])

    # Tip faces
    r_last = verts_grid[ny - 2]
    v_tip = verts_grid[ny - 1][0]
    for j in range(n_ring):
        jn = (j + 1) % n_ring
        bm.faces.new([r_last[j], r_last[jn], v_tip])

    # Cap base
    r_base = verts_grid[0]
    bm.faces.new(reversed(r_base))

    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def build_filament_mesh(name="FilamentMesh", length=0.22, head_size=0.009):
    """
    Creates a thin central filament (tendril / stamen structure) with a slender stalk 
    and a prominent bulbous teardrop tip at the top.
    Extends along local +Z axis.
    """
    bm = bmesh.new()
    n_seg = 18
    n_ring = 8
    
    verts_grid = []
    for i in range(n_seg):
        u = i / (n_seg - 1)
        z = u * length
        
        # Radius along height: very slender stalk swelling into teardrop head near top
        if u < 0.78:
            r = 0.0045 * (1.0 - 0.25 * u)
        elif u < 0.94:
            # Bulbous head swell
            t_head = (u - 0.78) / 0.16
            r = 0.0035 + head_size * math.sin(t_head * math.pi)
        else:
            # Tapered tip of bulb
            t_tip = (u - 0.94) / 0.06
            r = head_size * math.cos(t_tip * math.pi * 0.5) * 0.5 + 0.001
            
        # Subtle organic S-bend along stalk
        x_off = 0.012 * math.sin(u * math.pi * 1.2)
        y_off = 0.008 * (u ** 1.8)
        
        ring = []
        if i == n_seg - 1:
            # Top tip vertex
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
# 2. Rosette Assembly & Procedural Arrangement
# ------------------------------------------------------------------------------

def generate_succulent():
    # Generate 3 distinct leaf mesh variations to remove petal uniformity
    leaf_inner = build_leaf_mesh("Leaf_Inner", spoon_depth=0.8, keel_depth=1.2, tip_recurve=-0.03, width_mult=0.75, thick_mult=1.25)
    leaf_middle = build_leaf_mesh("Leaf_Middle", spoon_depth=0.5, keel_depth=0.8, tip_recurve=0.04, width_mult=1.0, thick_mult=1.0)
    leaf_outer = build_leaf_mesh("Leaf_Outer", spoon_depth=0.3, keel_depth=0.5, tip_recurve=0.08, width_mult=1.15, thick_mult=0.85)

    # Generate 2 filament mesh variations for central core
    filament_tall = build_filament_mesh("Filament_Tall", length=0.24, head_size=0.010)
    filament_short = build_filament_mesh("Filament_Short", length=0.17, head_size=0.008)

    collection = bpy.context.collection
    created_objects = []

    GOLDEN_ANGLE = 2.39996323  # ~137.5 degrees in radians
    TOTAL_LEAVES = 82
    random.seed(101)  # Fixed seed for consistent organic distribution

    # --------------------------------------------------------------------------
    # Central Protruding Filaments (Core tendril cluster)
    # Filaments stand tall at the center, elevated above the innermost petals
    # --------------------------------------------------------------------------
    NUM_FILAMENTS = 36
    for i in range(NUM_FILAMENTS):
        f_t = i / (NUM_FILAMENTS - 1)
        f_phi = i * GOLDEN_ANGLE * 1.35 + random.uniform(-0.15, 0.15)
        
        # Dense center spiral
        f_r = 0.002 + 0.032 * (f_t ** 0.75)
        # Position filaments high enough in Z so they protrude clearly out of central rosette
        f_z = 0.11 + 0.03 * (1.0 - f_t) + random.uniform(-0.005, 0.005)

        # Outward tilt from vertical (5 to 28 degrees)
        f_tilt = math.radians(4.0 + 24.0 * (f_t ** 0.8) + random.uniform(-3.0, 3.0))

        f_mesh = filament_tall if i % 2 == 0 else filament_short
        obj = bpy.data.objects.new(f"Filament_{i:02d}", f_mesh)
        collection.objects.link(obj)

        pos_x = f_r * math.cos(f_phi)
        pos_y = f_r * math.sin(f_phi)
        obj.location = Vector((pos_x, pos_y, f_z))

        rot_z = Matrix.Rotation(f_phi, 4, 'Z')
        rot_tilt = Matrix.Rotation(f_tilt, 4, 'X')
        rot_twist = Matrix.Rotation(random.uniform(-0.3, 0.3), 4, 'Z')

        obj.matrix_world = Matrix.Translation(obj.location) @ rot_z @ rot_tilt @ rot_twist
        
        f_scale = 0.85 + 0.35 * random.uniform(0.8, 1.2)
        obj.scale = Vector((f_scale, f_scale, f_scale * random.uniform(0.9, 1.15)))

        created_objects.append(obj)

    # --------------------------------------------------------------------------
    # Leaf Rosette Layers (Inner, Middle, Outer)
    # --------------------------------------------------------------------------
    for k in range(TOTAL_LEAVES):
        t = k / (TOTAL_LEAVES - 1)  # 0.0 (innermost) to 1.0 (outermost)
        
        phi = k * GOLDEN_ANGLE + random.uniform(-0.03, 0.03)
        r = 0.022 + 0.56 * (t ** 0.68)
        
        # Base height progression
        z = 0.08 - 0.18 * (t ** 1.3)
        
        # Pitch angle (inner petals stand tightly upright ~72 deg, outer spread down to -10 deg)
        pitch_deg = 72.0 - 82.0 * (t ** 0.65) + random.uniform(-2.5, 2.5)
        pitch_rad = math.radians(pitch_deg)

        # Select leaf variation mesh based on layer depth
        if t < 0.2:
            mesh_choice = leaf_inner
        elif t < 0.65:
            mesh_choice = leaf_middle
        else:
            mesh_choice = leaf_outer

        # Scale & shape variations per leaf to add natural asymmetry
        scale_base = 0.22 + 0.78 * math.sin(math.pi * (t ** 0.52) * 0.75)
        
        # Random individual petal thickness and width variations
        var_x = 1.0 + random.uniform(-0.08, 0.08)  # width jitter
        var_y = 1.0 + random.uniform(-0.06, 0.06)  # length jitter
        var_z = 1.0 + random.uniform(-0.10, 0.10)  # thickness jitter

        scale_x = scale_base * (1.0 + 0.08 * t) * var_x
        scale_y = scale_base * (1.0 + 0.14 * t) * var_y
        scale_z = scale_base * (1.0 - 0.12 * t) * var_z

        obj = bpy.data.objects.new(f"Leaf_{k:03d}", mesh_choice)
        collection.objects.link(obj)
        
        pos_x = r * math.cos(phi)
        pos_y = r * math.sin(phi)
        obj.location = Vector((pos_x, pos_y, z))

        # Transformations: align outward radially, tilt up/down, add slight roll twist & side bend
        rot_z = Matrix.Rotation(phi - math.pi / 2.0, 4, 'Z')
        rot_x = Matrix.Rotation(pitch_rad, 4, 'X')
        rot_twist = Matrix.Rotation(random.uniform(-0.06, 0.06), 4, 'Y')
        rot_bend = Matrix.Rotation(random.uniform(-0.04, 0.04), 4, 'Z')
        
        obj.matrix_world = Matrix.Translation(obj.location) @ rot_z @ rot_x @ rot_twist @ rot_bend
        obj.scale = Vector((scale_x, scale_y, scale_z))
        
        created_objects.append(obj)

    # --------------------------------------------------------------------------
    # Join into Single Object & Apply Smooth Subdivision
    # --------------------------------------------------------------------------
    bpy.ops.object.select_all(action='DESELECT')
    for o in created_objects:
        o.select_set(True)

    bpy.context.view_layer.objects.active = created_objects[0]
    bpy.ops.object.join()

    succulent_obj = bpy.context.view_layer.objects.active
    succulent_obj.name = "Succulent_Plant"

    # Subdivision Surface modifier for smooth fleshy petals & organic filaments
    subsurf = succulent_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Smooth shading
    for poly in succulent_obj.data.polygons:
        poly.use_smooth = True

    # Center origin to ground geometry nicely
    succulent_obj.location = (0, 0, 0)
    
    return succulent_obj

# Execute generator
generate_succulent()
