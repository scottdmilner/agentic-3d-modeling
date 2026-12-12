import bpy
import bmesh
import math
from mathutils import Vector

def clear_scene():
    """Clear default objects from the scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_muted_green_material():
    """Create a muted green material suitable for aquatic reed grass."""
    mat = bpy.data.materials.new(name="MutedGreenReed")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    
    bsdf = None
    for node in nodes:
        if node.type == 'BSDF_PRINCIPLED':
            bsdf = node
            break
            
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.20, 0.32, 0.14, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.40
        
    return mat

def get_stem_center(z, total_height):
    """Calculate gentle organic natural curvature along the stem height."""
    t = z / total_height
    dx = 0.040 * math.sin(t * math.pi * 1.4)
    dy = 0.025 * (math.cos(t * math.pi * 1.1) - 1.0)
    return Vector((dx, dy, z))

def get_leaf_width(u, max_w):
    """Calculate leaf width along its normalized length u (0 to 1). Smoothly goes to 0 at tip."""
    if u >= 1.0:
        return 0.0
    if u < 0.12:
        t = u / 0.12
        return max_w * (1.15 * (1.0 - t) + 1.0 * t)
    else:
        t = (u - 0.12) / 0.88
        return max_w * max(0.0, (1.0 - t) ** 0.85)

def generate_reed_stem():
    """Generates a detailed, continuous single-piece 3D reed stem mesh with leaf pairs."""
    clear_scene()

    total_height = 2.4       # Stem height in meters
    base_radius = 0.010      # Stem radius at base (1.0 cm radius, 2 cm diameter)
    stem_steps = 120         # Vertical resolution of stem
    stem_sides = 14          # Radial resolution of stem
    
    # Node positions along stem height (fraction of total height)
    node_fractions = [0.10, 0.23, 0.37, 0.52, 0.67, 0.82]

    bm = bmesh.new()
    mat = create_muted_green_material()

    # -------------------------------------------------------------
    # 1. BUILD CENTRAL STALK WITH ORGANIC NODES
    # -------------------------------------------------------------
    ring_verts_prev = []

    for i in range(stem_steps + 1):
        t = i / stem_steps
        z = t * total_height
        center = get_stem_center(z, total_height)
        
        # Smooth stem base to top taper
        r = base_radius * (1.0 - 0.80 * t)

        # Localized swelling at nodes
        node_factor = 0.0
        for nf in node_fractions:
            dist_to_node = abs(t - nf)
            if dist_to_node < 0.02:
                node_factor = max(node_factor, math.cos((dist_to_node / 0.02) * (math.pi / 2)) ** 2)

        r += base_radius * 0.40 * node_factor

        # Tangent vector along stem
        if i < stem_steps:
            next_center = get_stem_center((i + 1) / stem_steps * total_height, total_height)
            tangent = (next_center - center).normalized()
        else:
            prev_center = get_stem_center((i - 1) / stem_steps * total_height, total_height)
            tangent = (center - prev_center).normalized()

        rot_q = Vector((0, 0, 1)).rotation_difference(tangent)

        ring_verts_curr = []
        for s in range(stem_sides):
            angle = (s / stem_sides) * 2.0 * math.pi
            local_pos = Vector((r * math.cos(angle), r * math.sin(angle), 0.0))
            world_pos = center + (rot_q @ local_pos)
            v = bm.verts.new(world_pos)
            ring_verts_curr.append(v)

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
    # 2. BUILD PAIRS OF CONTINUOUS FLUID LEAVES AT REGULAR INTERVALS
    # -------------------------------------------------------------
    leaf_length_base = 0.60
    
    for idx, nf in enumerate(node_fractions):
        z_attach = nf * total_height
        center = get_stem_center(z_attach, total_height)
        r_stem = base_radius * (1.0 - 0.80 * nf) * 1.35
        
        c_next = get_stem_center(min(1.0, nf + 0.02) * total_height, total_height)
        c_prev = get_stem_center(max(0.0, nf - 0.02) * total_height, total_height)
        stem_dir = (c_next - c_prev).normalized()

        base_angle = (idx * 65.0 + 20.0) * (math.pi / 180.0)
        leaf_len = leaf_length_base * (1.0 - 0.40 * nf)
        width_max = 0.024 * (1.0 - 0.35 * nf)
        n_segments = 24

        # Create pair of opposite leaves at each node
        for side_idx in range(2):
            leaf_angle = base_angle + side_idx * math.pi + (0.08 * (side_idx - 0.5))
            
            out_dir = Vector((math.cos(leaf_angle), math.sin(leaf_angle), 0.0))
            out_dir = (out_dir - stem_dir * out_dir.dot(stem_dir)).normalized()
            side_dir = stem_dir.cross(out_dir).normalized()

            step_len = leaf_len / n_segments
            p_curr = center + out_dir * (r_stem * 0.85)

            grid_rows = []

            # Generate cross-sections from base all the way to tip (row 0 to n_segments)
            for row in range(n_segments + 1):
                u = row / n_segments

                # Arc trajectory outward and drooping downward near tip
                pitch = math.radians(10.0) + math.radians(105.0) * (u ** 1.35)
                tangent = (stem_dir * math.cos(pitch) + out_dir * math.sin(pitch)).normalized()
                norm = side_dir.cross(tangent).normalized()

                w = get_leaf_width(u, width_max)

                # Fade crease to flat surface near tip to prevent topological pinching
                crease_f = (1.0 - (u - 0.7) / 0.3) if u > 0.7 else 1.0
                crease_depth = 0.18 * w * max(0.0, crease_f)

                # Clasping base sheath wrapping smoothly around central stem
                if u < 0.12:
                    wrap_f = (0.12 - u) / 0.12
                    wrap_angle_half = math.radians(70.0) * wrap_f
                    
                    a_left = leaf_angle - wrap_angle_half
                    p_left_wrap = center + Vector((math.cos(a_left), math.sin(a_left), 0.0)) * (r_stem * 1.05) + stem_dir * (row * step_len * 0.4)
                    
                    a_right = leaf_angle + wrap_angle_half
                    p_right_wrap = center + Vector((math.cos(a_right), math.sin(a_right), 0.0)) * (r_stem * 1.05) + stem_dir * (row * step_len * 0.4)
                    
                    p_left_std = p_curr - side_dir * (w * 0.5)
                    p_right_std = p_curr + side_dir * (w * 0.5)
                    
                    p_left = p_left_wrap * wrap_f + p_left_std * (1.0 - wrap_f)
                    p_right = p_right_wrap * wrap_f + p_right_std * (1.0 - wrap_f)
                    p_mid = p_curr - norm * crease_depth
                else:
                    p_left = p_curr - side_dir * (w * 0.5)
                    p_right = p_curr + side_dir * (w * 0.5)
                    p_mid = p_curr - norm * crease_depth

                v_left = bm.verts.new(p_left)
                v_mid = bm.verts.new(p_mid)
                v_right = bm.verts.new(p_right)

                grid_rows.append((v_left, v_mid, v_right))

                p_curr += tangent * step_len

            # Build quad mesh faces cleanly across all leaf segments
            for row in range(n_segments):
                r0 = grid_rows[row]
                r1 = grid_rows[row + 1]
                bm.faces.new((r0[0], r0[1], r1[1], r1[0]))
                bm.faces.new((r0[1], r0[2], r1[2], r1[1]))

    # Merge tip vertices seamlessly to guarantee contiguous zero-fragment leaf tips
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("ReedStemMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("ReedStem", mesh)
    scene = bpy.context.scene
    scene.collection.objects.link(obj)

    obj.data.materials.append(mat)

    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subsurf first smooths the surface smoothly without artifacts
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Physical thickness applied uniformly across smooth leaf geometry
    solidify = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solidify.thickness = 0.0008
    solidify.use_even_offset = True

    obj.location = (0, 0, 0)
    return obj

if __name__ == "__main__":
    generate_reed_stem()
