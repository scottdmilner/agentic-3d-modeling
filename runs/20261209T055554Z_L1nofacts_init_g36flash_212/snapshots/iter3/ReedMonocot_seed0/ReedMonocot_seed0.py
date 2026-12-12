import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Quaternion

def clear_scene():
    """Clear default objects from the scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)

def get_stem_center(t, total_height):
    """Calculate gentle organic natural curvature along the stem height (t in [0, 1])."""
    z = t * total_height
    # Gentle natural S-curve sway
    dx = 0.035 * math.sin(t * math.pi * 1.4)
    dy = 0.020 * (1.0 - math.cos(t * math.pi * 1.1))
    return Vector((dx, dy, z))

def generate_reed_stem():
    clear_scene()

    # Parametric dimensions
    total_height = 2.2      # Height in meters
    base_radius = 0.010     # Stem radius at base (1.0 cm)
    top_radius = 0.002      # Stem radius at tip
    stem_steps = 120        # Vertical resolution of stem
    stem_sides = 16         # Radial resolution of stem
    
    # Locations of nodes along stem height (fraction of total height)
    node_fractions = [0.12, 0.25, 0.38, 0.52, 0.66, 0.80]

    bm = bmesh.new()

    # -------------------------------------------------------------
    # 1. BUILD CENTRAL STALK WITH PROMINENT NODES
    # -------------------------------------------------------------
    ring_verts_prev = []

    for i in range(stem_steps + 1):
        t = i / stem_steps
        center = get_stem_center(t, total_height)
        
        # Linear taper from base to top
        r = base_radius * (1.0 - 0.78 * t) + top_radius * 0.78 * t

        # Node swelling calculation (culm nodes)
        node_factor = 0.0
        for nf in node_fractions:
            dist = abs(t - nf)
            if dist < 0.016:
                # Ring swelling profile at node
                node_factor = max(node_factor, math.cos((dist / 0.016) * (math.pi / 2)) ** 2)

        r += base_radius * 0.40 * node_factor

        # Tangent vector along stem for ring orientation
        if i < stem_steps:
            next_c = get_stem_center((i + 1) / stem_steps, total_height)
            tangent = (next_c - center).normalized()
        else:
            prev_c = get_stem_center((i - 1) / stem_steps, total_height)
            tangent = (center - prev_c).normalized()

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
    if ring_verts_prev:
        bm.faces.new(reversed(ring_verts_prev))

    # -------------------------------------------------------------
    # 2. BUILD PAIRS OF NARROW POINTED LEAVES WITH SHEATHS
    # -------------------------------------------------------------
    for idx, nf in enumerate(node_fractions):
        z_attach = nf * total_height
        center = get_stem_center(nf, total_height)
        
        # Local stem frame orientation
        c_next = get_stem_center(min(1.0, nf + 0.01), total_height)
        c_prev = get_stem_center(max(0.0, nf - 0.01), total_height)
        stem_dir = (c_next - c_prev).normalized()

        # Alternate leaf pair orientations around stalk for natural growth pattern
        base_angle = idx * math.radians(68.0) + math.radians(15.0)

        # Leaf lengths decrease towards top
        leaf_len = 0.55 * (1.0 - 0.42 * nf)
        leaf_width_max = 0.018 * (1.0 - 0.35 * nf)
        
        # Pair of opposite leaves at each node (180 deg offset)
        for side in range(2):
            leaf_angle = base_angle + side * math.pi + (0.12 * (side - 0.5))
            
            # Radial direction vector outward from stem
            raw_out = Vector((math.cos(leaf_angle), math.sin(leaf_angle), 0.0))
            out_dir = (raw_out - stem_dir * raw_out.dot(stem_dir)).normalized()
            side_dir = stem_dir.cross(out_dir).normalized()

            # Radius of stem at this node
            r_node = (base_radius * (1.0 - 0.78 * nf) + top_radius * 0.78 * nf) * 1.35

            # Leaf parameters
            n_sheath = 5
            n_blade = 20
            n_total = n_sheath + n_blade
            n_width = 4  # 5 verts across width for flat blade shape with midrib crease

            sheath_len = 0.035

            leaf_grid = [] # Matrix of verts [row][col]

            # Path calculation for leaf spine
            spine_pts = []
            spine_normals = []
            spine_sides = []

            # Generate spine points along sheath and blade
            curr_p = center + out_dir * r_node - stem_dir * 0.008

            for step in range(n_total + 1):
                if step <= n_sheath:
                    # Sheath section: hugs stem moving vertically upward
                    u_sheath = step / n_sheath
                    p = center + out_dir * r_node + stem_dir * (u_sheath * sheath_len - 0.008)
                    n_vec = out_dir.copy()
                    s_vec = side_dir.copy()
                else:
                    # Blade section: branches out, angling UP and OUT (never down)
                    u_blade = (step - n_sheath) / n_blade
                    
                    # Angle from stem: starts steep upward, curves gracefully outward to ~52 deg
                    theta = math.radians(16.0) + math.radians(36.0) * (u_blade ** 0.85)
                    
                    # Direction of growth
                    growth_dir = (stem_dir * math.cos(theta) + out_dir * math.sin(theta)).normalized()
                    n_vec = side_dir.cross(growth_dir).normalized()
                    s_vec = side_dir.copy()

                    ds = (leaf_len - sheath_len) / n_blade
                    if step == n_sheath + 1:
                        curr_p = spine_pts[-1] + growth_dir * ds
                    else:
                        curr_p = curr_p + growth_dir * ds
                    p = curr_p.copy()

                spine_pts.append(p)
                spine_normals.append(n_vec)
                spine_sides.append(s_vec)

            # Construct width vertices along the spine
            for step in range(n_total + 1):
                p_mid = spine_pts[step]
                n_vec = spine_normals[step]
                s_vec = spine_sides[step]

                row_verts = []

                if step <= n_sheath:
                    # Sheath cross section: wraps around stem circumference
                    u_s = step / n_sheath
                    wrap_angle = math.radians(160.0 - 40.0 * u_s) # opens slightly at top of sheath
                    r_curr = r_node * (1.0 + 0.08 * u_s)
                    
                    for w_i in range(n_width + 1):
                        w_t = (w_i / n_width) - 0.5 # -0.5 to 0.5
                        phi = w_t * wrap_angle
                        
                        # Rotate radial direction vector around stem direction
                        rot_m = Matrix.Rotation(phi, 3, stem_dir)
                        dir_wrap = rot_m @ out_dir
                        
                        v_pos = center + stem_dir * (u_s * sheath_len - 0.008) + dir_wrap * r_curr
                        row_verts.append(bm.verts.new(v_pos))
                else:
                    # Blade cross section: flat ribbon tapering to point tip, with slight midrib V-crease
                    u_b = (step - n_sheath) / n_blade
                    
                    # Width tapering: starts at sheath width, widens slightly, tapers sharply to tip point
                    if u_b < 0.12:
                        w = leaf_width_max * (0.75 + 0.25 * (u_b / 0.12))
                    else:
                        w = leaf_width_max * (1.0 - (u_b - 0.12) / 0.88) ** 0.95

                    w = max(w, 0.0003) # Sharp point near tip

                    # Shallow V-keel crease
                    keel_depth = 0.15 * w

                    for w_i in range(n_width + 1):
                        w_t = (w_i / n_width) - 0.5 # -0.5 to 0.5
                        
                        # Offset across width
                        p_side = s_vec * (w_t * w)
                        
                        # V-shape crease along center midrib
                        keel_factor = 1.0 - 2.0 * abs(w_t)
                        p_keel = -n_vec * (keel_depth * keel_factor)

                        v_pos = p_mid + p_side + p_keel
                        row_verts.append(bm.verts.new(v_pos))

                leaf_grid.append(row_verts)

            # Build quad faces for sheath and leaf blade grid
            for step in range(n_total):
                r0 = leaf_grid[step]
                r1 = leaf_grid[step + 1]

                for w_i in range(n_width):
                    v1 = r0[w_i]
                    v2 = r0[w_i + 1]
                    v3 = r1[w_i + 1]
                    v4 = r1[w_i]
                    bm.faces.new((v1, v2, v3, v4))

    # Finalize BMesh
    bm.normal_update()

    mesh = bpy.data.meshes.new("ReedStemMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("ReedStem", mesh)
    scene = bpy.context.scene
    scene.collection.objects.link(obj)

    # Shade Smooth
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Modifiers:
    # 1. Solidify to give thin structural ribbon leaf thickness
    solidify = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solidify.thickness = 0.0004
    solidify.use_even_offset = True

    # 2. Subdivision surface for smooth natural leaf curves
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Set origin to bottom of stem
    obj.location = (0, 0, 0)
    
    return obj

if __name__ == "__main__":
    generate_reed_stem()
