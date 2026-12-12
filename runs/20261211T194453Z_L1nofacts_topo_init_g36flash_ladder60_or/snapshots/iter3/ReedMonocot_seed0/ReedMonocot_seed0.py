import bpy
import bmesh
import math
from mathutils import Vector, Matrix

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
        bsdf.inputs['Roughness'].default_value = 0.35
        
    return mat

def get_stem_center(z, total_height):
    """Calculate gentle organic natural curvature along stem height."""
    t = z / total_height
    dx = 0.040 * math.sin(t * math.pi * 1.4)
    dy = 0.025 * (math.cos(t * math.pi * 1.1) - 1.0)
    return Vector((dx, dy, z))

def cap_12_ring(bm, ring_verts, reverse=False):
    """Cap a 12-vertex circle loop with 5 quad faces (100% quad topology)."""
    v = list(ring_verts)
    if reverse:
        v = list(reversed(v))
    
    bm.faces.new((v[1], v[2], v[3], v[4]))
    bm.faces.new((v[0], v[1], v[4], v[5]))
    bm.faces.new((v[11], v[0], v[5], v[6]))
    bm.faces.new((v[10], v[11], v[6], v[7]))
    bm.faces.new((v[9], v[10], v[7], v[8]))

def generate_reed_stem():
    """Generates a detailed 3D reed stem mesh with pairs of leaves and pure quad topology."""
    clear_scene()

    # Stem dimensions
    total_height = 2.2
    base_radius = 0.010
    top_radius = 0.002
    stem_steps = 80
    stem_sides = 12

    # Relative heights of leaf nodes along the stem
    node_fractions = [0.15, 0.28, 0.42, 0.56, 0.70, 0.83]

    bm = bmesh.new()
    mat = create_muted_green_material()

    # -------------------------------------------------------------
    # 1. BUILD CENTRAL STALK WITH NODES AND QUAD CAPS
    # -------------------------------------------------------------
    ring_verts_prev = []
    first_ring = []

    for i in range(stem_steps + 1):
        t = i / stem_steps
        z = t * total_height
        center = get_stem_center(z, total_height)
        
        # Smooth taper from base to tip
        r = base_radius * (1.0 - t) + top_radius * t

        # Swelling at nodes
        node_factor = 0.0
        for nf in node_fractions:
            dist_to_node = abs(t - nf)
            if dist_to_node < 0.02:
                node_factor = max(node_factor, math.cos((dist_to_node / 0.02) * (math.pi / 2)) ** 2)

        r += base_radius * 0.30 * node_factor

        # Tangent vector for orthogonal ring orientation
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

        if i == 0:
            first_ring = ring_verts_curr

        if ring_verts_prev:
            for s in range(stem_sides):
                next_s = (s + 1) % stem_sides
                v1 = ring_verts_prev[s]
                v2 = ring_verts_prev[next_s]
                v3 = ring_verts_curr[next_s]
                v4 = ring_verts_curr[s]
                bm.faces.new((v1, v2, v3, v4))

        ring_verts_prev = ring_verts_curr

    # Quad caps for bottom and top of stem
    cap_12_ring(bm, first_ring, reverse=True)
    cap_12_ring(bm, ring_verts_prev, reverse=False)

    # -------------------------------------------------------------
    # 2. BUILD PAIRS OF LEAVES AT REGULAR INTERVALS
    # -------------------------------------------------------------
    leaf_len_base = 0.58

    for idx, nf in enumerate(node_fractions):
        z_attach = nf * total_height
        center = get_stem_center(z_attach, total_height)
        
        c_next = get_stem_center(min(1.0, nf + 0.02) * total_height, total_height)
        c_prev = get_stem_center(max(0.0, nf - 0.02) * total_height, total_height)
        stem_dir = (c_next - c_prev).normalized()

        # Alternate leaf pair orientation around Z axis
        base_angle = idx * math.radians(110.0) + math.radians(20.0)
        leaf_len = leaf_len_base * (1.0 - 0.40 * nf)
        r_stem = (base_radius * (1.0 - nf) + top_radius * nf) * 1.05

        for side in range(2):
            leaf_angle = base_angle + side * math.pi + (0.08 * (side - 0.5))
            
            raw_out = Vector((math.cos(leaf_angle), math.sin(leaf_angle), 0.0))
            out_dir = (raw_out - stem_dir * raw_out.dot(stem_dir)).normalized()
            side_dir = stem_dir.cross(out_dir).normalized()

            # --- Leaf Sheath Wrapping Stem ---
            sheath_rows = 5
            sheath_len = 0.045 * (1.0 - 0.3 * nf)
            wrap_angle_half = math.radians(95.0)

            sheath_grid = []
            for s_row in range(sheath_rows):
                su = s_row / sheath_rows
                z_off = -sheath_len * (1.0 - su)
                p_sheath_center = center + stem_dir * z_off
                r_curr = r_stem * (1.10 - 0.06 * su)
                
                row_verts = []
                for col in range(5):
                    angle_off = -wrap_angle_half + (col / 4.0) * (2.0 * wrap_angle_half)
                    r_dir = (out_dir * math.cos(angle_off) + side_dir * math.sin(angle_off)).normalized()
                    v_pos = p_sheath_center + r_dir * r_curr
                    v = bm.verts.new(v_pos)
                    row_verts.append(v)
                sheath_grid.append(row_verts)

            for s_row in range(sheath_rows - 1):
                r0 = sheath_grid[s_row]
                r1 = sheath_grid[s_row + 1]
                for col in range(4):
                    bm.faces.new((r0[col], r0[col+1], r1[col+1], r1[col]))

            # --- Leaf Blade Extension ---
            n_segments = 24
            ds = leaf_len / n_segments
            width_max = 0.016 * (1.0 - 0.35 * nf)

            leaf_grid = [sheath_grid[-1]]
            pos = center + out_dir * (r_stem * 0.95)

            for row in range(1, n_segments + 1):
                u = row / n_segments

                # Angle starts pointing upward near sheath, then arches gracefully outward and down
                arch_angle = math.radians(12.0 + 115.0 * (u ** 1.30))
                tangent = (stem_dir * math.cos(arch_angle) + out_dir * math.sin(arch_angle)).normalized()
                leaf_normal = side_dir.cross(tangent).normalized()

                pos = pos + tangent * ds

                # Width profile: narrow base, expands, tapers to narrow pointed quad tip
                if u < 0.20:
                    w = width_max * (0.50 + 0.50 * (u / 0.20))
                else:
                    w = width_max * ((1.0 - u) / 0.80) ** 0.85
                w = max(w, 0.0008)

                crease = 0.20 * w
                offsets_x = [-0.5, -0.25, 0.0, 0.25, 0.5]

                row_verts = []
                for ox in offsets_x:
                    c_factor = 1.0 - 2.0 * abs(ox)
                    c_offset = leaf_normal * (c_factor * crease)
                    v_pos = pos + side_dir * (ox * w) - c_offset
                    v = bm.verts.new(v_pos)
                    row_verts.append(v)

                leaf_grid.append(row_verts)

            # Build Quad Faces for Leaf Blade
            for row in range(n_segments):
                r0 = leaf_grid[row]
                r1 = leaf_grid[row + 1]
                for col in range(4):
                    bm.faces.new((r0[col], r0[col+1], r1[col+1], r1[col]))

    # Finalize Mesh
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

    # Polish Modifiers
    solidify = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solidify.thickness = 0.0005
    solidify.use_even_offset = True

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    obj.location = (0, 0, 0)
    return obj

if __name__ == "__main__":
    generate_reed_stem()
