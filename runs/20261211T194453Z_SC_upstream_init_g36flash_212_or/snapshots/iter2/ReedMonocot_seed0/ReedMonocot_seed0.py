import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    """Clear all mesh objects and materials from the scene."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

def create_muted_green_material():
    """Create a rich muted organic green material."""
    mat = bpy.data.materials.new(name="MutedGreenReed")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    
    bsdf = None
    for node in nodes:
        if node.type == 'BSDF_PRINCIPLED':
            bsdf = node
            break
            
    if bsdf:
        # Muted reed green (richer tone for clear visibility)
        bsdf.inputs['Base Color'].default_value = (0.16, 0.28, 0.11, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.35
        
    return mat

def get_stem_center(z, total_height):
    """Slight sway for organic natural look."""
    t = z / total_height
    dx = 0.025 * math.sin(t * math.pi * 1.2)
    dy = 0.015 * math.cos(t * math.pi * 0.9) - 0.015
    return Vector((dx, dy, z))

def build_reed_model():
    clear_scene()
    
    # Core dimensions
    total_height = 2.0
    base_radius = 0.011
    top_radius = 0.003
    stem_steps = 80
    stem_sides = 12
    
    # Heights of leaf nodes along stem (fractions 0..1)
    node_fractions = [0.15, 0.30, 0.45, 0.60, 0.73, 0.85]
    
    bm = bmesh.new()
    mat = create_muted_green_material()
    
    # -------------------------------------------------------------------------
    # 1. STEM GEOMETRY
    # -------------------------------------------------------------------------
    ring_verts_prev = []
    
    for i in range(stem_steps + 1):
        t = i / stem_steps
        z = t * total_height
        center = get_stem_center(z, total_height)
        
        # Radius taper + node swelling
        r = base_radius * (1.0 - 0.72 * t)
        for nf in node_fractions:
            dist = abs(t - nf)
            if dist < 0.02:
                swell = (math.cos(dist / 0.02 * math.pi * 0.5)) ** 2
                r += base_radius * 0.3 * swell
                
        # Tangent frame
        if i < stem_steps:
            c_next = get_stem_center((i + 1) / stem_steps * total_height, total_height)
            tangent = (c_next - center).normalized()
        else:
            c_prev = get_stem_center((i - 1) / stem_steps * total_height, total_height)
            tangent = (center - c_prev).normalized()
            
        rot_q = Vector((0, 0, 1)).rotation_difference(tangent)
        
        ring_verts_curr = []
        for s in range(stem_sides):
            angle = (s / stem_sides) * 2.0 * math.pi
            local_p = Vector((r * math.cos(angle), r * math.sin(angle), 0.0))
            world_p = center + (rot_q @ local_p)
            v = bm.verts.new(world_p)
            ring_verts_curr.append(v)
            
        if ring_verts_prev:
            for s in range(stem_sides):
                next_s = (s + 1) % stem_sides
                bm.faces.new((ring_verts_prev[s], ring_verts_prev[next_s], ring_verts_curr[next_s], ring_verts_curr[s]))
                
        ring_verts_prev = ring_verts_curr
        
    # Cap top stem tip
    bm.faces.new(reversed(ring_verts_prev))
    
    # -------------------------------------------------------------------------
    # 2. LEAVES (Pairs of wide, graceful aquatic grass blades)
    # -------------------------------------------------------------------------
    for node_idx, nf in enumerate(node_fractions):
        z_attach = nf * total_height
        node_center = get_stem_center(z_attach, total_height)
        
        # Alternating orientation per node tier
        base_angle = node_idx * math.radians(65.0) + math.radians(15.0)
        
        # Leaf dimensions vary from bottom to top
        leaf_length = 0.48 * (1.0 - 0.35 * nf)
        max_width = 0.032 * (1.0 - 0.3 * nf)
        
        for side in range(2):
            leaf_angle = base_angle + side * math.pi + (0.08 if side == 1 else 0.0)
            
            # Horizontal radial direction
            rad_dir = Vector((math.cos(leaf_angle), math.sin(leaf_angle), 0.0)).normalized()
            side_dir = Vector((-math.sin(leaf_angle), math.cos(leaf_angle), 0.0)).normalized()
            
            # Parametric path construction along leaf curve
            n_seg = 16
            leaf_rows = []
            
            curr_pos = node_center + rad_dir * (base_radius * 0.8)
            
            # Angle sequence: starts pointing UP (~25 deg from vertical), arches outwards, then drops near tip
            angle_start = math.radians(25.0) # pointing mostly upward at base
            angle_end = math.radians(105.0)  # arching slightly below horizontal at tip
            
            for seg in range(n_seg + 1):
                u = seg / n_seg
                
                # Interpolate inclination angle along blade
                inclination = angle_start + (angle_end - angle_start) * (u ** 1.2)
                
                # Tangent direction along leaf spine
                spine_dir = (Vector((0, 0, 1)) * math.cos(inclination) + rad_dir * math.sin(inclination)).normalized()
                
                if seg > 0:
                    step_len = leaf_length / n_seg
                    curr_pos = curr_pos + spine_dir * step_len
                    
                # Width profile: narrow base sheath -> expands to max_width -> tapers to pointed tip
                if u < 0.15:
                    w = max_width * (0.4 + 0.6 * (u / 0.15))
                else:
                    w = max_width * ((1.0 - u) / 0.85) ** 0.85
                    
                # Normal vector to leaf face (perpendicular to spine and side)
                face_norm = side_dir.cross(spine_dir).normalized()
                
                # V-shape keel/crease depth
                crease = 0.20 * w
                
                if seg == n_seg:
                    # Sharp tip vertex
                    v_tip = bm.verts.new(curr_pos)
                    leaf_rows.append([v_tip])
                else:
                    v_left = bm.verts.new(curr_pos - side_dir * (w * 0.5))
                    v_mid  = bm.verts.new(curr_pos - face_norm * crease)
                    v_right = bm.verts.new(curr_pos + side_dir * (w * 0.5))
                    leaf_rows.append([v_left, v_mid, v_right])
                    
            # Build leaf blade quad mesh faces
            for seg in range(n_seg):
                r0 = leaf_rows[seg]
                r1 = leaf_rows[seg + 1]
                
                if seg == n_seg - 1:
                    # Tip segment joins to single tip vertex r1[0]
                    bm.faces.new((r0[0], r0[1], r1[0]))
                    bm.faces.new((r0[1], r0[2], r1[0]))
                else:
                    bm.faces.new((r0[0], r0[1], r1[1], r1[0]))
                    bm.faces.new((r0[1], r0[2], r1[2], r1[1]))

    # Finalize BMesh
    bm.normal_update()
    
    mesh = bpy.data.meshes.new("ReedStemMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("ReedStem", mesh)
    bpy.context.scene.collection.objects.link(obj)
    
    # Assign Material
    obj.data.materials.append(mat)
    
    # Smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    # Solidify modifier for clean structural thickness
    solidify = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solidify.thickness = 0.0008
    solidify.use_even_offset = True

    # Subdivision modifier for organic smoothness
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2
    
    obj.location = (0, 0, 0)
    return obj

if __name__ == "__main__":
    build_reed_model()