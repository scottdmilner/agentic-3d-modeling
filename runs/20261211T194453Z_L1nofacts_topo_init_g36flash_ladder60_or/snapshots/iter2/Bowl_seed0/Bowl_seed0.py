import bpy
import bmesh
import math

# Clear existing scene objects
bpy.ops.wm.read_factory_settings(use_empty=True)

def build_deep_serving_bowl():
    """
    Constructs a deep serving bowl with a curved exterior profile
    and clean 100% quad topology (no central triangle fan poles).
    """
    N_side = 12  # Grid size for cap: 12x12 quads -> boundary loop has 48 vertices
    N_theta = 4 * N_side
    
    bm = bmesh.new()
    
    # -------------------------------------------------------------------------
    # 1. Interior Quad Disk Cap (Center Floor at z = 0.25, radius = 0.60)
    # -------------------------------------------------------------------------
    R_int_cap = 0.60
    Z_int_cap = 0.25
    
    int_grid = []
    for i in range(N_side + 1):
        row = []
        u = (2.0 * i / N_side) - 1.0
        for j in range(N_side + 1):
            v = (2.0 * j / N_side) - 1.0
            # Square-to-disk projection mapping
            x = R_int_cap * u * math.sqrt(max(0.0, 1.0 - (v * v) / 2.0))
            y = R_int_cap * v * math.sqrt(max(0.0, 1.0 - (u * u) / 2.0))
            row.append(bm.verts.new((x, y, Z_int_cap)))
        int_grid.append(row)
        
    for i in range(N_side):
        for j in range(N_side):
            bm.faces.new((
                int_grid[i][j],
                int_grid[i+1][j],
                int_grid[i+1][j+1],
                int_grid[i][j+1]
            ))
            
    # Collect interior cap boundary vertices in counter-clockwise order
    int_b_verts = []
    for i in range(N_side):
        int_b_verts.append(int_grid[i][0])
    for j in range(N_side):
        int_b_verts.append(int_grid[N_side][j])
    for i in range(N_side, 0, -1):
        int_b_verts.append(int_grid[i][N_side])
    for j in range(N_side, 0, -1):
        int_b_verts.append(int_grid[0][j])
        
    # Get precise polar angles for each boundary vertex to ensure seamless lathing
    angles = [math.atan2(v.co.y, v.co.x) for v in int_b_verts]
    
    # -------------------------------------------------------------------------
    # 2. Bowl Cross-Section Profile (radius r, height z)
    # -------------------------------------------------------------------------
    profile = []
    
    # Segment A: Inner floor transition (0.60, 0.25) -> (1.00, 0.32)
    n_steps = 6
    for k in range(1, n_steps + 1):
        t = k / n_steps
        r = 0.60 + (1.00 - 0.60) * t
        z = 0.25 + (0.32 - 0.25) * (t ** 1.5)
        profile.append((r, z))
        
    # Segment B: Inner curved wall sweeping up to inner rim (1.00, 0.32) -> (2.12, 1.90)
    n_steps = 20
    for k in range(1, n_steps + 1):
        t = k / n_steps
        alpha = 0.08 + t * (math.pi / 2.0 - 0.12)
        r = 1.00 + (2.12 - 1.00) * math.sin(alpha)
        z = 0.32 + (1.90 - 0.32) * (1.0 - math.cos(alpha))
        profile.append((r, z))
        
    # Segment C: Wide rounded rim transition (curving over the lip)
    n_steps = 10
    rim_cx, rim_cz = 2.12, 1.84
    rim_rx, rim_rz = 0.12, 0.12
    for k in range(1, n_steps + 1):
        t = k / n_steps
        ang = (math.pi / 2.0) - t * (3.0 * math.pi / 4.0)
        r = rim_cx + rim_rx * math.cos(ang)
        z = rim_cz + rim_rz * math.sin(ang)
        profile.append((r, z))
        
    # Segment D: Exterior smooth curved wall (rim -> foot top)
    # Curved outwards in a smooth trigonometric arc to form a deep rounded bowl body
    n_steps = 24
    r_rim_ext = profile[-1][0]
    z_rim_ext = profile[-1][1]
    r_foot_top = 0.88
    z_foot_top = 0.08
    for k in range(1, n_steps + 1):
        t = k / n_steps
        phi = t * (math.pi / 2.0)
        r = r_foot_top + (r_rim_ext - r_foot_top) * math.cos(phi)
        z = z_foot_top + (z_rim_ext - z_foot_top) * (1.0 - math.sin(phi))
        profile.append((r, z))
        
    # Segment E: Flat base and foot ring geometry
    profile.append((0.86, 0.00))  # Foot outer corner drop
    profile.append((0.76, 0.00))  # Flat foot base ring contact surface
    profile.append((0.72, 0.04))  # Recessed inner foot step
    profile.append((0.50, 0.06))  # Recessed bottom floor edge
    
    # -------------------------------------------------------------------------
    # 3. Generate Profile Rings and Connect Quad Surfaces
    # -------------------------------------------------------------------------
    all_rings = [int_b_verts]  # First ring is interior cap boundary
    for r, z in profile:
        ring = []
        for ang in angles:
            x = r * math.cos(ang)
            y = r * math.sin(ang)
            ring.append(bm.verts.new((x, y, z)))
        all_rings.append(ring)
        
    # Connect adjacent rings with quad faces
    for k in range(len(all_rings) - 1):
        r1 = all_rings[k]
        r2 = all_rings[k+1]
        for i in range(N_theta):
            i_next = (i + 1) % N_theta
            bm.faces.new((r1[i], r1[i_next], r2[i_next], r2[i]))
            
    # -------------------------------------------------------------------------
    # 4. Exterior Quad Disk Cap (Recessed Center Base at z = 0.06, radius = 0.50)
    # -------------------------------------------------------------------------
    R_ext_cap = 0.50
    Z_ext_cap = 0.06
    last_ring = all_rings[-1]
    
    ext_grid = []
    for i in range(N_side + 1):
        row = []
        u = (2.0 * i / N_side) - 1.0
        for j in range(N_side + 1):
            v = (2.0 * j / N_side) - 1.0
            x = R_ext_cap * u * math.sqrt(max(0.0, 1.0 - (v * v) / 2.0))
            y = R_ext_cap * v * math.sqrt(max(0.0, 1.0 - (u * u) / 2.0))
            
            # Boundary vertices are directly mapped from last_ring for seamless connection
            if i in (0, N_side) or j in (0, N_side):
                row.append(None)
            else:
                row.append(bm.verts.new((x, y, Z_ext_cap)))
        ext_grid.append(row)
        
    # Map last_ring vertices into ext_grid boundary
    idx = 0
    for i in range(N_side):
        ext_grid[i][0] = last_ring[idx]; idx += 1
    for j in range(N_side):
        ext_grid[N_side][j] = last_ring[idx]; idx += 1
    for i in range(N_side, 0, -1):
        ext_grid[i][N_side] = last_ring[idx]; idx += 1
    for j in range(N_side, 0, -1):
        ext_grid[0][j] = last_ring[idx]; idx += 1
        
    # Create quad faces for exterior cap
    for i in range(N_side):
        for j in range(N_side):
            bm.faces.new((
                ext_grid[i][j],
                ext_grid[i][j+1],
                ext_grid[i+1][j+1],
                ext_grid[i+1][j]
            ))
            
    # Ensure all face normals face consistently outward
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    # Transfer BMesh to Mesh Object
    mesh = bpy.data.meshes.new("DeepServingBowlMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    bowl_obj = bpy.data.objects.new("DeepServingBowl", mesh)
    bpy.context.scene.collection.objects.link(bowl_obj)
    
    # Enable smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    # Add Subdivision Surface modifier for high quality finish
    subsurf = bowl_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.render_levels = 2
    subsurf.levels = 2
    
    return bowl_obj

bowl = build_deep_serving_bowl()