import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Quaternion

def clear_scene():
    """Clear default objects from the scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_muted_green_material():
    """Create a muted green material suitable for aquatic reed grass."""
    mat = bpy.data.materials.new(name="MutedGreenReed")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    
    # Find Principled BSDF node
    bsdf = None
    for node in nodes:
        if node.type == 'BSDF_PRINCIPLED':
            bsdf = node
            break
            
    if bsdf:
        # Muted green color with slight yellow-brown organic undertone
        bsdf.inputs['Base Color'].default_value = (0.22, 0.33, 0.15, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.38
        
    return mat

def get_stem_center(z, total_height):
    """Calculate gentle organic natural curvature along the stem height."""
    t = z / total_height
    # Subtle S-curve sway
    dx = 0.035 * math.sin(t * math.pi * 1.5)
    dy = 0.020 * math.cos(t * math.pi * 1.2) - 0.020
    return Vector((dx, dy, z))

def generate_reed_stem():
    """Generates a detailed 3D reed stem mesh with pairs of leaves."""
    clear_scene()

    # Parameters
    total_height = 2.2      # Height in meters
    base_radius = 0.012     # Stem radius at base (1.2 cm)
    top_radius = 0.0025    # Stem radius at tip
    stem_steps = 100        # Vertical resolution of stem
    stem_sides = 12         # Radial resolution of stem
    
    # Leaf distribution nodes along height (fraction of total height)
    node_fractions = [0.12, 0.25, 0.38, 0.52, 0.66, 0.79, 0.90]

    # Initialize BMesh
    bm = bmesh.new()

    # Create Material
    mat = create_muted_green_material()

    # -------------------------------------------------------------
    # 1. BUILD CENTRAL STALK WITH NODES
    # -------------------------------------------------------------
    ring_verts_prev = []

    for i in range(stem_steps + 1):
        t = i / stem_steps
        z = t * total_height
        center = get_stem_center(z, total_height)
        
        # Stem base to top taper
        r = base_radius * (1.0 - 0.78 * t)

        # Check for node swell
        node_factor = 0.0
        for nf in node_fractions:
            dist_to_node = abs(t - nf)
            if dist_to_node < 0.025:
                # Localized swelling at node
                node_factor = max(node_factor, math.cos((dist_to_node / 0.025) * (math.pi / 2)) ** 2)

        r += base_radius * 0.35 * node_factor

        # Tangent vector along stem for orthogonal ring placement
        if i < stem_steps:
            next_center = get_stem_center((i + 1) / stem_steps * total_height, total_height)
            tangent = (next_center - center).normalized()
        else:
            prev_center = get_stem_center((i - 1) / stem_steps * total_height, total_height)
            tangent = (center - prev_center).normalized()

        # Orientation matrix for circle perpendicular to tangent
        rot_q = Vector((0, 0, 1)).rotation_difference(tangent)

        ring_verts_curr = []
        for s in range(stem_sides):
            angle = (s / stem_sides) * 2.0 * math.pi
            local_pos = Vector((r * math.cos(angle), r * math.sin(angle), 0.0))
            world_pos = center + (rot_q @ local_pos)
            v = bm.verts.new(world_pos)
            ring_verts_curr.append(v)

        # Connect with faces
        if ring_verts_prev:
            for s in range(stem_sides):
                next_s = (s + 1) % stem_sides
                v1 = ring_verts_prev[s]
                v2 = ring_verts_prev[next_s]
                v3 = ring_verts_curr[next_s]
                v4 = ring_verts_curr[s]
                bm.faces.new((v1, v2, v3, v4))

        ring_verts_prev = ring_verts_curr

    # Cap top of stem
    bm.faces.new(reversed(ring_verts_prev))

    # -------------------------------------------------------------
    # 2. BUILD PAIRS OF LEAVES AT REGULAR INTERVALS
    # -------------------------------------------------------------
    leaf_length_base = 0.55  # Length of lower leaves
    
    for idx, nf in enumerate(node_fractions):
        z_attach = nf * total_height
        center = get_stem_center(z_attach, total_height)
        
        # Calculate local orientation at node
        c_next = get_stem_center(min(1.0, nf + 0.02) * total_height, total_height)
        c_prev = get_stem_center(max(0.0, nf - 0.02) * total_height, total_height)
        stem_dir = (c_next - c_prev).normalized()

        # Alternate leaf pair orientation around Z axis for natural growth pattern
        base_angle = (idx * 75.0 + 15.0) * (math.pi / 180.0)

        # Leaves taper in length towards top of stem
        leaf_len = leaf_length_base * (1.0 - 0.45 * nf)
        
        # Create a pair of leaves (2 opposite leaves at 180 deg offset)
        for side in range(2):
            leaf_angle = base_angle + side * math.pi + (0.1 * (side - 0.5)) # Slight asymmetry
            
            # Radial direction vector out from stem
            out_dir = Vector((math.cos(leaf_angle), math.sin(leaf_angle), 0.0))
            # Align out_dir perpendicular to stem_dir
            out_dir = (out_dir - stem_dir * out_dir.dot(stem_dir)).normalized()
            side_dir = stem_dir.cross(out_dir).normalized()

            # Leaf geometry grid parameters
            n_segments = 18
            width_max = 0.018 * (1.0 - 0.4 * nf) # Leaf width

            # Generate grid of vertices for a single leaf
            leaf_grid = [] # Matrix of BMVerts [row_along_length][col_across_width]

            for row in range(n_segments + 1):
                u = row / n_segments  # Parametric distance along leaf length (0 to 1)

                # Leaf arching curve (starts pointing upward, arches outward & droops at tip)
                arch_angle = math.radians(12.0) + math.radians(95.0) * (u ** 1.35)
                
                # Curve position along leaf stem
                # Integration of tangent vectors along the arch
                dist = u * leaf_len
                # Calculate current position offset
                offset_out = dist * math.sin(arch_angle)
                offset_up = dist * math.cos(arch_angle)
                
                # Add slight leaf droop acceleration near tip
                if u > 0.6:
                    droop_factor = ((u - 0.6) / 0.4) ** 2
                    offset_up -= 0.08 * leaf_len * droop_factor

                p_center = center + out_dir * offset_out + stem_dir * offset_up

                # Width profile: narrow base, widens, tapers to point tip
                if u < 0.15:
                    w = width_max * (0.35 + 0.65 * (u / 0.15))
                else:
                    w = width_max * ((1.0 - u) / 0.85) ** 0.85
                
                # Leaf cross-section V-shape crease (aquatic grass anatomical detail)
                crease_depth = 0.25 * w

                # Tangent along leaf curve for local frame
                tangent_leaf = (out_dir * math.sin(arch_angle) + stem_dir * math.cos(arch_angle)).normalized()
                normal_leaf = side_dir.cross(tangent_leaf).normalized()

                # Generate 3 vertices across width (Left, Center-lowered, Right)
                row_verts = []
                
                # Left edge
                p_left = p_center - side_dir * (w * 0.5)
                v_left = bm.verts.new(p_left)
                
                # Center midrib (slight crease depth)
                p_mid = p_center - normal_leaf * crease_depth
                v_mid = bm.verts.new(p_mid)
                
                # Right edge
                p_right = p_center + side_dir * (w * 0.5)
                v_right = bm.verts.new(p_right)

                row_verts = [v_left, v_mid, v_right]
                leaf_grid.append(row_verts)

            # Connect leaf grid with quad faces
            for row in range(n_segments):
                r0 = leaf_grid[row]
                r1 = leaf_grid[row + 1]

                # If near tip (last segment), collapse to tip vertex for sharp point
                if row == n_segments - 1:
                    # Face connecting to tip point
                    bm.faces.new((r0[0], r0[1], r1[1]))
                    bm.faces.new((r0[1], r0[2], r1[1]))
                else:
                    bm.faces.new((r0[0], r0[1], r1[1], r1[0]))
                    bm.faces.new((r0[1], r0[2], r1[2], r1[1]))

            # Leaf sheath wrapping base around the stem ring
            sheath_height = 0.04
            sheath_r = base_radius * (1.0 - 0.75 * nf) * 1.15
            sheath_steps = 6
            sheath_ring_prev = []
            
            for s_step in range(sheath_steps + 1):
                su = s_step / sheath_steps
                sz = center + stem_dir * (su * sheath_height - 0.01)
                
                # Wrap 240 degrees around stem
                wrap_angle_start = leaf_angle - math.radians(120)
                wrap_angle_end = leaf_angle + math.radians(120)
                
                s_verts = []
                n_wrap = 5
                for w_i in range(n_wrap):
                    w_t = w_i / (n_wrap - 1)
                    curr_a = wrap_angle_start + w_t * (wrap_angle_end - wrap_angle_start)
                    spos = sz + Vector((math.cos(curr_a), math.sin(curr_a), 0.0)) * sheath_r
                    s_verts.append(bm.verts.new(spos))
                    
                if sheath_ring_prev:
                    for w_i in range(n_wrap - 1):
                        bm.faces.new((sheath_ring_prev[w_i], sheath_ring_prev[w_i+1], s_verts[w_i+1], s_verts[w_i]))
                sheath_ring_prev = s_verts

    # Finalize BMesh geometry
    bm.normal_update()
    
    # Create Object and Mesh
    mesh = bpy.data.meshes.new("ReedStemMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("ReedStem", mesh)
    scene = bpy.context.scene
    scene.collection.objects.link(obj)

    # Assign Material
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)

    # Shade Smooth
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Add Modifiers for Organic Polish
    # 1. Solidify to give thin structural leaf thickness
    solidify = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solidify.thickness = 0.0006
    solidify.use_even_offset = True

    # 2. Subdivision surface for graceful curvature
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Set origin to bottom of stem
    obj.location = (0, 0, 0)
    
    return obj

# Execute stem generation
if __name__ == "__main__":
    generate_reed_stem()
