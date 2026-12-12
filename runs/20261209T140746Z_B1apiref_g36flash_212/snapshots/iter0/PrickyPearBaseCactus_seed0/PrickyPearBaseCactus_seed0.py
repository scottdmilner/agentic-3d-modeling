import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

def clear_scene():
    """Clear existing objects and reset scene environment."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_pad_bmesh(height, width, thickness, bend, segments=24, rings=24):
    """
    Generates a single prickly pear pad (cladode) as a bmesh.
    The pad is modeled as a flattened, elliptical paddle with pinched edges
    and a narrowed base.
    """
    bm = bmesh.new()
    grid = []
    
    # Base and top pole vertices
    v_bottom = bm.verts.new((0, 0, 0))
    v_top = bm.verts.new((0, 0, height + bend))
    
    # Create intermediate horizontal ring vertices
    for r in range(1, rings):
        phi = math.pi * r / rings
        z_norm = 0.5 * (1.0 - math.cos(phi))  # 0.0 at base to 1.0 at top
        
        # Envelope profiles for width (X) and thickness (Y)
        w_env = math.sin(math.pi * (z_norm ** 0.65)) * (1.0 - 0.12 * z_norm)
        t_env = math.sin(math.pi * (z_norm ** 0.55)) * (1.0 - 0.15 * z_norm)
        
        # Pinch base connection region
        if z_norm < 0.12:
            base_taper = (z_norm / 0.12) * 0.6 + 0.4
            w_env *= base_taper
            t_env *= base_taper
            
        ring_verts = []
        for s in range(segments):
            theta = 2.0 * math.pi * s / segments
            cx = math.sin(phi) * math.cos(theta)
            cy = math.sin(phi) * math.sin(theta)
            
            # Taper edge thickness along lateral extremes
            edge_factor = math.sqrt(max(0.01, 1.0 - 0.5 * cx * cx))
            
            nx = cx * (width * 0.5) * w_env
            ny = cy * (thickness * 0.5) * t_env * edge_factor
            nz = z_norm * height + bend * (z_norm ** 2)
            
            v = bm.verts.new((nx, ny, nz))
            ring_verts.append(v)
        grid.append(ring_verts)
        
    bm.verts.ensure_lookup_table()
    
    # Bottom cap faces
    first_ring = grid[0]
    for s in range(segments):
        s_next = (s + 1) % segments
        bm.faces.new((v_bottom, first_ring[s_next], first_ring[s]))
        
    # Quad grid faces
    for r in range(len(grid) - 1):
        r1 = grid[r]
        r2 = grid[r + 1]
        for s in range(segments):
            s_next = (s + 1) % segments
            bm.faces.new((r1[s], r1[s_next], r2[s_next], r2[s]))
            
    # Top cap faces
    last_ring = grid[-1]
    for s in range(segments):
        s_next = (s + 1) % segments
        bm.faces.new((v_top, last_ring[s], last_ring[s_next]))
        
    for f in bm.faces:
        f.smooth = True
        
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

def build_prickly_pear():
    clear_scene()

    # Hierarchy definition for stacked pad arrangement:
    # (id, parent_id, attach_ux, attach_uz, height, width, thickness, rot_deg, bend)
    pads_data = [
        # Base trunk pad
        (0,  None,  0.00, 0.00, 1.30, 0.75, 0.18, (0, 0, 0),        0.04),
        
        # Tier 1 - Main primary branches
        (1,  0,    -0.50, 0.85, 1.10, 0.65, 0.15, (10, -12, 30),   0.03),
        (2,  0,     0.48, 0.88, 1.15, 0.68, 0.15, (-8, 14, -28),  -0.03),
        (3,  0,     0.00, 0.96, 1.05, 0.60, 0.14, (-15, 5, 2),      0.02),
        
        # Tier 2 - Secondary branches (Left cluster)
        (4,  1,    -0.45, 0.84, 0.90, 0.55, 0.13, (14, -10, 35),   0.02),
        (5,  1,     0.38, 0.88, 0.85, 0.50, 0.12, (-8, 12, -18),  -0.02),
        
        # Tier 2 - Secondary branches (Right cluster)
        (6,  2,     0.46, 0.85, 0.95, 0.56, 0.13, (12, 16, -35),  -0.03),
        (7,  2,    -0.35, 0.90, 0.88, 0.52, 0.12, (-12, -6, 15),   0.02),
        
        # Tier 2 - Secondary branch (Center cluster)
        (8,  3,     0.12, 0.88, 0.82, 0.48, 0.12, (-16, -8, -8),   0.02),
        
        # Tier 3 - Terminal pads (Left outer & inner)
        (9,   4,   -0.35, 0.82, 0.72, 0.42, 0.10, (8, -16, 25),    0.02),
        (10,  4,    0.32, 0.85, 0.58, 0.35, 0.09, (-6, 10, -10),  -0.01),
        
        # Tier 3 - Terminal pads (Right outer & inner)
        (11,  6,    0.38, 0.82, 0.75, 0.44, 0.10, (12, 20, -28),  -0.02),
        (12,  6,   -0.28, 0.86, 0.55, 0.34, 0.08, (-8, -8, 14),    0.01),
        
        # Tier 3 - Top inner pads
        (13,  7,    0.18, 0.84, 0.68, 0.40, 0.09, (6, 10, -12),   -0.02),
        (14,  8,   -0.22, 0.85, 0.62, 0.38, 0.09, (10, -12, 16),   0.01),
        (15,  5,    0.22, 0.80, 0.50, 0.32, 0.08, (12, -6, 12),    0.01),

        # Young top growth pads / buds
        (16,  9,    0.00, 0.92, 0.38, 0.24, 0.07, (5, -5, 10),     0.00),
        (17, 11,    0.00, 0.92, 0.40, 0.25, 0.07, (-5, 5, -10),   0.00),
    ]

    world_transforms = {}
    pad_dims = {}
    pad_bends = {}

    final_bm = bmesh.new()

    for pad_id, parent_id, u_x, u_z, h, w, t, rot_deg, bend in pads_data:
        pad_dims[pad_id] = (h, w, t)
        pad_bends[pad_id] = bend
        
        bm_pad = create_pad_bmesh(h, w, t, bend)

        if parent_id is None:
            M_world = Matrix.Identity(4)
        else:
            M_parent = world_transforms[parent_id]
            h_p, w_p, t_p = pad_dims[parent_id]
            bend_p = pad_bends[parent_id]

            # Attachment coordinate on parent surface
            z_att = u_z * h_p
            w_env = math.sin(math.pi * (u_z ** 0.65)) * (1.0 - 0.12 * u_z)
            x_att = u_x * (w_p * 0.5) * w_env
            y_att = bend_p * (u_z ** 2)

            P_local = Vector((x_att, y_att, z_att))

            rot_rad = [math.radians(a) for a in rot_deg]
            R_child = Euler(rot_rad, 'XYZ').to_matrix().to_4x4()
            T_child = Matrix.Translation(P_local)

            # Embed base slightly into parent geometry for clean connections
            z_embed = Matrix.Translation(Vector((0, 0, -0.05 * h)))

            M_world = M_parent @ T_child @ R_child @ z_embed

        world_transforms[pad_id] = M_world
        bm_pad.transform(M_world)
        
        # Merge pad bmesh into final_bm via a temporary Mesh data block
        temp_mesh = bpy.data.meshes.new(f"temp_pad_{pad_id}")
        bm_pad.to_mesh(temp_mesh)
        bm_pad.free()
        
        final_bm.from_mesh(temp_mesh)
        bpy.data.meshes.remove(temp_mesh)

    bmesh.ops.recalc_face_normals(final_bm, faces=final_bm.faces)

    # Build final mesh object
    mesh_data = bpy.data.meshes.new("PricklyPearMesh")
    final_bm.to_mesh(mesh_data)
    final_bm.free()

    cactus_obj = bpy.data.objects.new("PricklyPearCactus", mesh_data)
    bpy.context.collection.objects.link(cactus_obj)
    
    bpy.context.view_layer.objects.active = cactus_obj
    cactus_obj.select_set(True)

    # Apply Subdivision Surface modifier for smooth geometry
    subsurf = cactus_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2
    bpy.ops.object.modifier_apply(modifier="Subsurf")

    # Set smooth shading
    bpy.ops.object.shade_smooth()

    # Plain white diffuse material
    mat = bpy.data.materials.new(name="PlainWhiteMaterial")
    if mat.node_tree:
        nodes = mat.node_tree.nodes
        bsdf = nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (0.95, 0.95, 0.95, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.35
    
    cactus_obj.data.materials.append(mat)

if __name__ == "__main__":
    build_prickly_pear()
