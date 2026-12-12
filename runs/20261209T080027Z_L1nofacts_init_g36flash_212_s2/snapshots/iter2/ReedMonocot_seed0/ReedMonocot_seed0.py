import bpy
import bmesh
import math
from mathutils import Vector

def clear_scene():
    """Clear all objects from the default scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_muted_green_material():
    """Create a muted green material for aquatic reed grass."""
    mat = bpy.data.materials.new(name="MutedGreenReed")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.location = (0, 0)
    
    # Muted organic green color
    bsdf.inputs['Base Color'].default_value = (0.20, 0.33, 0.14, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.38
    
    output = nodes.new(type='ShaderNodeOutputMaterial')
    output.location = (300, 0)
    
    mat.node_tree.links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat

def get_stem_center(t, total_height):
    """Calculate organic sway curve along stem height."""
    z = t * total_height
    # Subtle natural S-curve sway
    dx = 0.040 * math.sin(t * math.pi * 1.2)
    dy = 0.025 * (math.cos(t * math.pi * 1.4) - 1.0)
    return Vector((dx, dy, z))

def get_stem_frame(t, total_height):
    """Calculate local tangent, normal, and side vectors along stem curve."""
    eps = 0.001
    t0 = max(0.0, t - eps)
    t1 = min(1.0, t + eps)
    p0 = get_stem_center(t0, total_height)
    p1 = get_stem_center(t1, total_height)
    tangent = (p1 - p0).normalized()
    
    up = Vector((0, 0, 1))
    if abs(tangent.dot(up)) > 0.95:
        up = Vector((1, 0, 0))
    side = tangent.cross(up).normalized()
    normal = side.cross(tangent).normalized()
    
    return tangent, normal, side

def generate_reed_stem():
    clear_scene()

    total_height = 2.2      # Stem height in meters
    base_radius = 0.0085    # Radius at base (~8.5 mm)
    top_radius = 0.0012     # Radius at apex (~1.2 mm)
    stem_steps = 90         # Longitudinal resolution
    stem_sides = 12         # Radial resolution
    
    # Node locations (normalized fractions along stem height)
    node_fractions = [0.10, 0.22, 0.36, 0.50, 0.64, 0.78, 0.90]

    bm = bmesh.new()
    mat = create_muted_green_material()

    # -------------------------------------------------------------
    # 1. BUILD MAIN TAPERED STALK WITH NODES
    # -------------------------------------------------------------
    ring_verts_prev = []

    for i in range(stem_steps + 1):
        t = i / stem_steps
        center = get_stem_center(t, total_height)
        tangent, normal, side = get_stem_frame(t, total_height)

        # Radius tapering with node swelling bumps
        r = base_radius * (1.0 - t) + top_radius * t
        
        node_bump = 0.0
        for nf in node_fractions:
            dist = abs(t - nf)
            if dist < 0.018:
                node_bump = max(node_bump, math.cos((dist / 0.018) * (math.pi / 2)) ** 2)
        r += base_radius * 0.28 * node_bump

        if i == stem_steps:
            # Stem tip cap vertex
            tip_v = bm.verts.new(center + tangent * 0.01)
            for s in range(stem_sides):
                next_s = (s + 1) % stem_sides
                bm.faces.new((ring_verts_prev[s], ring_verts_prev[next_s], tip_v))
        else:
            ring_verts_curr = []
            for s in range(stem_sides):
                angle = (s / stem_sides) * 2.0 * math.pi
                local_offset = side * (r * math.cos(angle)) + normal * (r * math.sin(angle))
                v = bm.verts.new(center + local_offset)
                ring_verts_curr.append(v)

            if ring_verts_prev:
                for s in range(stem_sides):
                    next_s = (s + 1) % stem_sides
                    bm.faces.new((
                        ring_verts_prev[s],
                        ring_verts_prev[next_s],
                        ring_verts_curr[next_s],
                        ring_verts_curr[s]
                    ))

            ring_verts_prev = ring_verts_curr

    # Cap bottom of stem
    bot_center = get_stem_center(0.0, total_height)
    bot_v = bm.verts.new(bot_center)

    # -------------------------------------------------------------
    # 2. BUILD LEAF BLADES AT STEM NODES
    # -------------------------------------------------------------
    num_leaf_pts = 22
    cross_factors = [-0.5, -0.25, 0.0, 0.25, 0.5]
    fold_depths = [0.0, 0.35, 0.70, 0.35, 0.0]  # Gentle V-shaped leaf fold

    for idx, nf in enumerate(node_fractions[:-1]):  # Leaves at all nodes except extreme apex
        center = get_stem_center(nf, total_height)
        stem_tangent, stem_normal, stem_side = get_stem_frame(nf, total_height)

        # Rotate pair angle per node level for realistic phyllotaxis
        base_angle = idx * math.radians(65.0) + math.radians(12.0)
        
        leaf_length = 0.65 * (1.0 - 0.45 * nf)  # Lower leaves are longer
        max_width = 0.032 * (1.0 - 0.35 * nf)   # Leaf blade maximum width
        r_node = base_radius * (1.0 - nf) + top_radius * nf

        # Build pair of opposite leaves at each node
        for side_idx in range(2):
            leaf_angle = base_angle + side_idx * math.pi + (0.05 * (side_idx - 0.5))
            
            # Horizontal radial vector away from stem
            rad_dir = Vector((math.cos(leaf_angle), math.sin(leaf_angle), 0.0)).normalized()
            
            leaf_start = center + rad_dir * r_node
            step_dist = leaf_length / (num_leaf_pts - 1)

            leaf_grid = []
            p_curr = Vector(leaf_start)

            # Generate leaf trajectory and cross-sections
            for s in range(num_leaf_pts):
                u = s / (num_leaf_pts - 1)

                # Arch curve: leaves shoot upward/outward first, then curve gracefully downward
                arch_angle = math.radians(20.0 + 95.0 * (u ** 1.2))
                tang_leaf = (stem_tangent * math.cos(arch_angle) + rad_dir * math.sin(arch_angle)).normalized()
                
                side_leaf = stem_tangent.cross(rad_dir).normalized()
                norm_leaf = side_leaf.cross(tang_leaf).normalized()

                if s > 0:
                    p_curr = p_curr + tang_leaf * step_dist

                # Taper profile: narrow base, wide middle, pointed tip
                if u < 0.12:
                    w = max_width * (0.35 + 0.65 * (u / 0.12))
                else:
                    w = max_width * ((1.0 - u) / 0.88) ** 0.85
                w = max(w, 0.0003)

                if s == num_leaf_pts - 1:
                    # Pointed tip vertex
                    tip_vert = bm.verts.new(p_curr)
                    leaf_grid.append([tip_vert])
                else:
                    row_verts = []
                    for vf, fd in zip(cross_factors, fold_depths):
                        pt = p_curr + side_leaf * (vf * w) - norm_leaf * (fd * w * 0.14)
                        row_verts.append(bm.verts.new(pt))
                    leaf_grid.append(row_verts)

            # Build quads and tip triangles for the leaf blade
            for s in range(num_leaf_pts - 1):
                r_curr = leaf_grid[s]
                r_next = leaf_grid[s + 1]

                if s == num_leaf_pts - 2:
                    # Connect last cross-section row to tip vertex
                    v_tip = r_next[0]
                    for j in range(4):
                        bm.faces.new((r_curr[j], r_curr[j + 1], v_tip))
                else:
                    for j in range(4):
                        bm.faces.new((r_curr[j], r_curr[j + 1], r_next[j + 1], r_next[j]))

            # -------------------------------------------------------------
            # 3. LEAF SHEATH WRAPPING AROUND STEM NODE
            # -------------------------------------------------------------
            sheath_h = 0.038 * (1.0 - 0.3 * nf)
            sheath_r = r_node * 1.12
            sheath_rings = 4
            sheath_segments = 7
            
            sheath_verts_prev = []
            for sh_i in range(sheath_rings + 1):
                su = sh_i / sheath_rings
                sh_pos = center + stem_tangent * (su * sheath_h - 0.012)
                
                ang_start = leaf_angle - math.radians(100)
                ang_end = leaf_angle + math.radians(100)
                
                sh_verts_curr = []
                for seg_i in range(sheath_segments):
                    st = seg_i / (sheath_segments - 1)
                    ang = ang_start + st * (ang_end - ang_start)
                    offset = Vector((math.cos(ang), math.sin(ang), 0.0)) * sheath_r
                    v = bm.verts.new(sh_pos + offset)
                    sh_verts_curr.append(v)
                    
                if sheath_verts_prev:
                    for seg_i in range(sheath_segments - 1):
                        bm.faces.new((
                            sheath_verts_prev[seg_i],
                            sheath_verts_prev[seg_i + 1],
                            sh_verts_curr[seg_i + 1],
                            sh_verts_curr[seg_i]
                        ))
                sheath_verts_prev = sh_verts_curr

    # Finalize BMesh and transfer to standard Object
    bm.normal_update()
    
    mesh = bpy.data.meshes.new("ReedStemMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("ReedStem", mesh)
    scene = bpy.context.scene
    scene.collection.objects.link(obj)

    # Assign material
    obj.data.materials.append(mat)

    # Enable smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Modifiers:
    # 1. Solidify to give thin physical leaf volume
    solidify = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solidify.thickness = 0.0005
    solidify.use_even_offset = True

    # 2. Subdivision surface for smooth organic leaf curvature
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    obj.location = (0, 0, 0)
    return obj

if __name__ == "__main__":
    generate_reed_stem()