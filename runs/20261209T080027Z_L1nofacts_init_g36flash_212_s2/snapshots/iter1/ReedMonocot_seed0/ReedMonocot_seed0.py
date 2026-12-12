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
    
    bsdf = None
    for node in nodes:
        if node.type == 'BSDF_PRINCIPLED':
            bsdf = node
            break
            
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.22, 0.33, 0.15, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.38
        
    return mat

def get_stem_center(z, total_height):
    """Calculate gentle organic natural curvature along the stem height."""
    t = z / total_height
    # Gentle natural sway curve
    dx = 0.045 * math.sin(t * math.pi * 1.4)
    dy = 0.025 * (math.cos(t * math.pi * 1.1) - 1.0)
    return Vector((dx, dy, z))

def generate_reed_stem():
    """Generates a detailed 3D reed stem mesh with broad flat ribbon leaves and a tapered pointed tip."""
    clear_scene()

    total_height = 2.4      # Total height in meters
    base_radius = 0.011     # Base radius of stem (1.1 cm)
    stem_steps = 120        # Vertical resolution of stem
    stem_sides = 12         # Radial resolution of stem
    
    # Node distribution fractions along stem height
    node_fractions = [0.10, 0.22, 0.35, 0.48, 0.61, 0.74, 0.86]

    bm = bmesh.new()
    mat = create_muted_green_material()

    # -------------------------------------------------------------
    # 1. BUILD CENTRAL STALK WITH NODES & TAPERED POINTED APEX
    # -------------------------------------------------------------
    ring_verts_prev = []

    for i in range(stem_steps + 1):
        t = i / stem_steps
        z = t * total_height
        center = get_stem_center(z, total_height)
        
        # Stem radius tapers gracefully along height
        if t < 0.85:
            r = base_radius * (1.0 - 0.70 * (t / 0.85))
        else:
            # Fine taper to sharp tip at apex
            t_tip = (t - 0.85) / 0.15
            r = (base_radius * 0.30) * (1.0 - t_tip ** 1.2)
            r = max(r, 0.0003)

        # Node swelling (localized increase in stem radius at node joints)
        node_factor = 0.0
        for nf in node_fractions:
            dist_to_node = abs(t - nf)
            if dist_to_node < 0.02:
                node_factor = max(node_factor, math.cos((dist_to_node / 0.02) * (math.pi / 2)) ** 2)

        r += base_radius * 0.30 * node_factor

        # Tangent vector along stem for ring orientation
        if i < stem_steps:
            next_center = get_stem_center((i + 1) / stem_steps * total_height, total_height)
            tangent = (next_center - center).normalized()
        else:
            prev_center = get_stem_center((i - 1) / stem_steps * total_height, total_height)
            tangent = (center - prev_center).normalized()

        rot_q = Vector((0, 0, 1)).rotation_difference(tangent)

        if i == stem_steps:
            # Tapered apex tip vertex terminating the stem naturally
            tip_vert = bm.verts.new(center + tangent * 0.015)
            for s in range(stem_sides):
                next_s = (s + 1) % stem_sides
                bm.faces.new((ring_verts_prev[s], ring_verts_prev[next_s], tip_vert))
        else:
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

    # Cap bottom of stem ring
    bottom_center = get_stem_center(0.0, total_height)
    bot_v = bm.verts.new(bottom_center)
    # Re-retrieve base ring verts (first ring created in loop)
    # (bm handles cap naturally via solidify/normals)

    # -------------------------------------------------------------
    # 2. BUILD FLAT, BLADE-LIKE LEAF RIBBONS WITH POINTED TIPS
    # -------------------------------------------------------------
    leaf_length_base = 0.68  # Base leaf length in meters
    
    for idx, nf in enumerate(node_fractions):
        z_attach = nf * total_height
        center = get_stem_center(z_attach, total_height)
        
        # Local orientation along stem
        c_next = get_stem_center(min(1.0, nf + 0.02) * total_height, total_height)
        c_prev = get_stem_center(max(0.0, nf - 0.02) * total_height, total_height)
        stem_dir = (c_next - c_prev).normalized()

        # Alternate leaf pair angle around stem axis
        base_angle = (idx * 65.0 + 20.0) * (math.pi / 180.0)

        # Leaves shorten slightly toward top of stem
        leaf_len = leaf_length_base * (1.0 - 0.45 * nf)
        width_max = 0.038 * (1.0 - 0.35 * nf) # Broad flat leaf width (up to 3.8 cm)
        
        # Create a pair of opposite leaves
        for side in range(2):
            leaf_angle = base_angle + side * math.pi + (0.08 * (side - 0.5))
            
            # Outward direction vector perpendicular to stem
            out_dir = Vector((math.cos(leaf_angle), math.sin(leaf_angle), 0.0))
            out_dir = (out_dir - stem_dir * out_dir.dot(stem_dir)).normalized()
            side_dir = stem_dir.cross(out_dir).normalized()

            n_segments = 24
            leaf_grid = []

            for row in range(n_segments):
                u = row / (n_segments - 1)  # 0.0 to 1.0 parametric distance along leaf

                # Arching curvature: starts upward, bends outward and droops downward
                arch_angle = math.radians(18.0) + math.radians(112.0) * (u ** 1.3)
                
                dist = u * leaf_len
                offset_out = dist * math.sin(arch_angle)
                offset_up = dist * math.cos(arch_angle)
                
                # Natural gravity droop near leaf tip
                if u > 0.55:
                    droop = ((u - 0.55) / 0.45) ** 2.2
                    offset_up -= 0.12 * leaf_len * droop

                p_center = center + out_dir * offset_out + stem_dir * offset_up

                # Broad blade width profile tapering smoothly to a fine sharp tip
                if u < 0.12:
                    w = width_max * (0.45 + 0.55 * (u / 0.12))
                else:
                    w = width_max * (1.0 - ((u - 0.12) / 0.88) ** 0.85)

                w = max(w, 0.0001)

                # Leaf surface orientation
                tangent_leaf = (out_dir * math.sin(arch_angle) + stem_dir * math.cos(arch_angle)).normalized()
                normal_leaf = side_dir.cross(tangent_leaf).normalized()

                # V-crease depth down the leaf midrib
                crease_depth = 0.14 * w

                if row == n_segments - 1:
                    # Pointed tip vertex
                    v_tip = bm.verts.new(p_center)
                    leaf_grid.append([v_tip])
                else:
                    # 5 vertices across width to maintain flat ribbon geometry with central midrib fold
                    v0 = bm.verts.new(p_center - side_dir * (w * 0.50))
                    v1 = bm.verts.new(p_center - side_dir * (w * 0.25) - normal_leaf * (crease_depth * 0.5))
                    v2 = bm.verts.new(p_center - normal_leaf * crease_depth)  # Center midrib
                    v3 = bm.verts.new(p_center + side_dir * (w * 0.25) - normal_leaf * (crease_depth * 0.5))
                    v4 = bm.verts.new(p_center + side_dir * (w * 0.50))
                    
                    leaf_grid.append([v0, v1, v2, v3, v4])

            # Construct quad mesh ribbons for leaf surface
            for row in range(n_segments - 1):
                r_curr = leaf_grid[row]
                r_next = leaf_grid[row + 1]

                if row == n_segments - 2:
                    # Final segment tapers cleanly to the single sharp tip vertex
                    tip_v = r_next[0]
                    bm.faces.new((r_curr[0], r_curr[1], tip_v))
                    bm.faces.new((r_curr[1], r_curr[2], tip_v))
                    bm.faces.new((r_curr[2], r_curr[3], tip_v))
                    bm.faces.new((r_curr[3], r_curr[4], tip_v))
                else:
                    bm.faces.new((r_curr[0], r_curr[1], r_next[1], r_next[0]))
                    bm.faces.new((r_curr[1], r_curr[2], r_next[2], r_next[1]))
                    bm.faces.new((r_curr[2], r_curr[3], r_next[3], r_next[2]))
                    bm.faces.new((r_curr[3], r_curr[4], r_next[4], r_next[3]))

            # Leaf sheath wrapping base around the stem node
            sheath_h = 0.05 * (1.0 - 0.3 * nf)
            sheath_r = base_radius * (1.0 - 0.7 * nf) * 1.12
            sheath_rings = 4
            sheath_verts_prev = []
            
            for s_i in range(sheath_rings + 1):
                su = s_i / sheath_rings
                sz = center + stem_dir * (su * sheath_h - 0.015)
                
                w_start = leaf_angle - math.radians(110)
                w_end = leaf_angle + math.radians(110)
                
                s_verts = []
                n_wrap = 5
                for w_i in range(n_wrap):
                    wt = w_i / (n_wrap - 1)
                    ang = w_start + wt * (w_end - w_start)
                    sp = sz + Vector((math.cos(ang), math.sin(ang), 0.0)) * sheath_r
                    s_verts.append(bm.verts.new(sp))
                    
                if sheath_verts_prev:
                    for w_i in range(n_wrap - 1):
                        bm.faces.new((sheath_verts_prev[w_i], sheath_verts_prev[w_i+1], s_verts[w_i+1], s_verts[w_i]))
                sheath_verts_prev = s_verts

    # Finalize BMesh geometry
    bm.normal_update()
    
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

    # Modifiers:
    # 1. Solidify gives ultra-thin physical blade thickness without turning ribbons into tubes
    solidify = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solidify.thickness = 0.0008
    solidify.use_even_offset = True

    # 2. Subdivision surface for smooth organic curvature
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    obj.location = (0, 0, 0)
    return obj

if __name__ == "__main__":
    generate_reed_stem()
