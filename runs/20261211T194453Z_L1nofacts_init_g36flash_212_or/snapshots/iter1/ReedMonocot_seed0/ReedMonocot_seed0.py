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
    dx = 0.035 * math.sin(t * math.pi * 1.5)
    dy = 0.020 * math.cos(t * math.pi * 1.2) - 0.020
    return Vector((dx, dy, z))

def generate_reed_stem():
    """Generates a detailed 3D reed stem mesh with realistic ribbon leaf blades."""
    clear_scene()

    # Parameters
    total_height = 2.3      # Height in meters
    base_radius = 0.011     # Stem radius at base (1.1 cm)
    top_radius = 0.0022    # Stem radius at tip
    stem_steps = 100        # Vertical resolution of stem
    stem_sides = 12         # Radial resolution of stem
    
    # Node fractions along stem height
    node_fractions = [0.10, 0.22, 0.35, 0.48, 0.62, 0.75, 0.88]

    # Initialize BMesh
    bm = bmesh.new()

    # Create Material
    mat = create_muted_green_material()

    # -------------------------------------------------------------
    # 1. BUILD CENTRAL STALK WITH SWOLLEN NODES
    # -------------------------------------------------------------
    ring_verts_prev = []

    for i in range(stem_steps + 1):
        t = i / stem_steps
        z = t * total_height
        center = get_stem_center(z, total_height)
        
        # Stem base to top taper
        r = base_radius * (1.0 - 0.80 * t)

        # Localized swelling at nodes
        node_factor = 0.0
        for nf in node_fractions:
            dist_to_node = abs(t - nf)
            if dist_to_node < 0.022:
                node_factor = max(node_factor, math.cos((dist_to_node / 0.022) * (math.pi / 2)) ** 2)

        r += base_radius * 0.35 * node_factor

        # Tangent vector along stem for perpendicular ring placement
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
                bm.faces.new((ring_verts_prev[s], ring_verts_prev[next_s], ring_verts_curr[next_s], ring_verts_curr[s]))

        ring_verts_prev = ring_verts_curr

    # Cap top ring of stem
    bm.faces.new(reversed(ring_verts_prev))

    # -------------------------------------------------------------
    # 2. BUILD PAIRS OF FLAT RIBBON LEAF BLADES
    # -------------------------------------------------------------
    leaf_length_base = 0.62  # Base leaf length (meters)
    
    for idx, nf in enumerate(node_fractions):
        z_attach = nf * total_height
        pos_node = get_stem_center(z_attach, total_height)
        
        c_next = get_stem_center(min(1.0, nf + 0.02) * total_height, total_height)
        c_prev = get_stem_center(max(0.0, nf - 0.02) * total_height, total_height)
        stem_dir = (c_next - c_prev).normalized()

        r_stem_at_node = (base_radius * (1.0 - 0.80 * nf)) * 1.2

        # Rotate leaf pair orientation across node levels for natural growth pattern
        base_angle = (idx * 68.0 + 20.0) * (math.pi / 180.0)

        leaf_len = leaf_length_base * (1.0 - 0.42 * nf)
        
        # Create opposite leaf pair (2 leaves per node)
        for side in range(2):
            leaf_angle = base_angle + side * math.pi + (0.08 * (side - 0.5))
            
            # Radial direction perpendicular to stem
            out_dir = Vector((math.cos(leaf_angle), math.sin(leaf_angle), 0.0))
            out_dir = (out_dir - stem_dir * out_dir.dot(stem_dir)).normalized()
            side_dir = stem_dir.cross(out_dir).normalized()

            n_segments = 24
            n_cross = 5  # 5 vertices across blade width for flat ribbon geometry
            ds = leaf_len / n_segments
            
            # Maximum blade ribbon width (3.6 cm tapering down near top of stalk)
            w_max = 0.036 * (1.0 - 0.35 * nf)

            # ---------------------------------------------------------
            # Path integration: Leaf grows UPWARD hugging stem before arching out
            # ---------------------------------------------------------
            path_positions = []
            path_tangents = []

            # Attachment origin on stem surface
            start_pos = pos_node + out_dir * (r_stem_at_node * 0.95)

            for step in range(n_segments + 1):
                u = step / n_segments
                
                # Theta starts at 0 (straight UP along stem), then gradually arches outward and droops
                theta = math.radians(118.0) * (u ** 1.35)
                
                tangent = (stem_dir * math.cos(theta) + out_dir * math.sin(theta)).normalized()
                
                if step == 0:
                    pos = start_pos.copy()
                else:
                    pos = path_positions[-1] + tangent * ds
                    
                path_positions.append(pos)
                path_tangents.append(tangent)

            # ---------------------------------------------------------
            # Generate leaf mesh grid
            # ---------------------------------------------------------
            leaf_grid = []

            for step in range(n_segments + 1):
                u = step / n_segments
                pos_center = path_positions[step]
                tangent_leaf = path_tangents[step]
                normal_leaf = side_dir.cross(tangent_leaf).normalized()

                # Width profile: narrow base, wide ribbon blade, sharp tip
                if u < 0.15:
                    w = r_stem_at_node * 2.1 * (1.0 - u / 0.15) + (w_max * 0.7) * (u / 0.15)
                elif u < 0.35:
                    t_w = (u - 0.15) / 0.20
                    w = w_max * (0.7 + 0.3 * math.sin(t_w * math.pi * 0.5))
                else:
                    t_w = (u - 0.35) / 0.65
                    w = w_max * ((1.0 - t_w) ** 0.85)
                    w = max(w, 0.001)

                row_verts = []
                k_vals = [-1.0, -0.5, 0.0, 0.5, 1.0]

                # Stem sheath wrap reference for leaf base attachment
                sheath_center = get_stem_center(z_attach + u * leaf_len * 0.18, total_height)

                for col_idx, k in enumerate(k_vals):
                    # Flat ribbon offset across blade width with shallow midrib crease
                    offset_side = side_dir * (k * w * 0.5)
                    crease_depth = -0.12 * w * (1.0 - k * k)  # Shallow concave V-crease
                    p_blade = pos_center + offset_side + normal_leaf * crease_depth

                    # For initial base portion (u < 0.18), wrap sheath around the stem
                    if u < 0.18:
                        wrap_angle = leaf_angle + math.radians(105.0) * k
                        p_sheath = sheath_center + Vector((math.cos(wrap_angle), math.sin(wrap_angle), 0.0)) * (r_stem_at_node * 1.1)
                        p_sheath += stem_dir * (u * leaf_len * 0.8)

                        # Smooth transition from stem sheath to outward flat ribbon blade
                        blend = u / 0.18
                        blend = blend * blend * (3.0 - 2.0 * blend)
                        p_final = p_sheath * (1.0 - blend) + p_blade * blend
                    else:
                        p_final = p_blade

                    v = bm.verts.new(p_final)
                    row_verts.append(v)

                leaf_grid.append(row_verts)

            # Connect leaf grid with quad faces
            for row in range(n_segments):
                r0 = leaf_grid[row]
                r1 = leaf_grid[row + 1]
                for col in range(n_cross - 1):
                    bm.faces.new((r0[col], r0[col + 1], r1[col + 1], r1[col]))

    # Finalize BMesh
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

    # Modifiers
    solidify = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solidify.thickness = 0.0008
    solidify.use_even_offset = True

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    obj.location = (0, 0, 0)
    return obj

if __name__ == "__main__":
    generate_reed_stem()
