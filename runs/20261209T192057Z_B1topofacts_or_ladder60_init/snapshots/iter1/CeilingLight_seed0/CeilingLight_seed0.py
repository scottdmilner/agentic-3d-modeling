import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Quaternion

# Clear default scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for collection in [bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.images]:
    for item in list(collection):
        collection.remove(item)

def create_quad_disc(bm, radius, z_coord, grid_res=16, normal_up=True, matrix=None):
    """
    Creates a flat circular quad disc at height z_coord with given radius using an
    N x N quad grid mapped to a circle. Zero triangles, zero n-gons, no poles.
    Returns list of perimeter vertices.
    """
    N = grid_res
    grid_verts = {}
    
    for i in range(N + 1):
        for j in range(N + 1):
            u = -1.0 + 2.0 * i / N
            v = -1.0 + 2.0 * j / N
            
            # Map square [-1, 1]^2 to circular disk of radius
            x = u * math.sqrt(1.0 - 0.5 * v * v) * radius
            y = v * math.sqrt(1.0 - 0.5 * u * u) * radius
            grid_verts[(i, j)] = (x, y, z_coord)

    # Normalize boundary keys onto exact circle to ensure perfect radial symmetry
    boundary_keys = []
    for i in range(N): boundary_keys.append((i, 0))
    for j in range(N): boundary_keys.append((N, j))
    for i in range(N, 0, -1): boundary_keys.append((i, N))
    for j in range(N, 0, -1): boundary_keys.append((0, j))

    for key in boundary_keys:
        x, y, z = grid_verts[key]
        length = math.hypot(x, y)
        if length > 1e-6:
            grid_verts[key] = ((x / length) * radius, (y / length) * radius, z)

    # Instantiate vertices in BMesh
    bm_verts = {}
    for key, co in grid_verts.items():
        pt = Vector(co)
        if matrix:
            pt = matrix @ pt
        bm_verts[key] = bm.verts.new(pt)

    # Create quad faces
    for i in range(N):
        for j in range(N):
            v0 = bm_verts[(i, j)]
            v1 = bm_verts[(i + 1, j)]
            v2 = bm_verts[(i + 1, j + 1)]
            v3 = bm_verts[(i, j + 1)]
            if normal_up:
                bm.faces.new((v0, v1, v2, v3))
            else:
                bm.faces.new((v3, v2, v1, v0))

    return [bm_verts[key] for key in boundary_keys]

def create_quad_lathe_body(bm, profile_pts, r_cap, grid_res=16):
    """
    Constructs a solid body of revolution with top and bottom quad grid caps at r_cap.
    Extrudes concentric edge loops along profile_pts, yielding 100% clean quad topology.
    """
    N = grid_res
    z_top = profile_pts[0][1]
    z_bottom = profile_pts[-1][1]
    
    # Create top quad cap
    top_boundary = create_quad_disc(bm, r_cap, z_top, grid_res=N, normal_up=True)
    boundary_angles = [math.atan2(v.co.y, v.co.x) for v in top_boundary]
    
    current_ring = top_boundary
    
    # Extrude quad rings along intermediate profile points
    num_pts = len(profile_pts)
    for p_idx in range(1, num_pts - 1):
        r_curr, z_curr = profile_pts[p_idx]
        
        new_ring = []
        for ang in boundary_angles:
            x = r_curr * math.cos(ang)
            y = r_curr * math.sin(ang)
            new_ring.append(bm.verts.new((x, y, z_curr)))
            
        num_v = len(current_ring)
        for k in range(num_v):
            v_c0 = current_ring[k]
            v_c1 = current_ring[(k + 1) % num_v]
            v_n0 = new_ring[k]
            v_n1 = new_ring[(k + 1) % num_v]
            bm.faces.new((v_c0, v_c1, v_n1, v_n0))
            
        current_ring = new_ring
        
    # Create bottom quad cap & join
    bottom_boundary = create_quad_disc(bm, r_cap, z_bottom, grid_res=N, normal_up=False)
    num_v = len(current_ring)
    for k in range(num_v):
        v_c0 = current_ring[k]
        v_c1 = current_ring[(k + 1) % num_v]
        v_b0 = bottom_boundary[k]
        v_b1 = bottom_boundary[(k + 1) % num_v]
        bm.faces.new((v_c0, v_c1, v_b1, v_b0))

def spin_annular_profile(bm, profile_pts, steps=64):
    """
    Spins a closed 2D profile loop (r > 0) around Z axis to form hollow ring.
    Produces 100% quads.
    """
    verts = [bm.verts.new((r, 0.0, z)) for r, z in profile_pts]
    num_v = len(verts)
    edges = [bm.edges.new((verts[i], verts[(i + 1) % num_v])) for i in range(num_v)]
    
    bmesh.ops.spin(
        bm,
        geom=edges,
        angle=math.tau,
        steps=steps,
        axis=(0.0, 0.0, 1.0),
        cent=(0.0, 0.0, 0.0)
    )

def create_quad_cylinder(bm, radius, depth, grid_res=4, matrix=None):
    """
    Creates a cylinder capped with quad grid discs at top and bottom.
    """
    z_top = depth / 2.0
    z_bot = -depth / 2.0
    
    top_b = create_quad_disc(bm, radius, z_top, grid_res=grid_res, normal_up=True, matrix=matrix)
    bot_b = create_quad_disc(bm, radius, z_bot, grid_res=grid_res, normal_up=False, matrix=matrix)
    
    num_v = len(top_b)
    for k in range(num_v):
        v_t0 = top_b[k]
        v_t1 = top_b[(k + 1) % num_v]
        v_b0 = bot_b[k]
        v_b1 = bot_b[(k + 1) % num_v]
        bm.faces.new((v_t0, v_t1, v_b1, v_b0))

def create_flush_mount_light():
    mesh = bpy.data.meshes.new("FlushMountCeilingLightMesh")
    obj = bpy.data.objects.new("FlushMountCeilingLight", mesh)
    
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    bm = bmesh.new()

    # 1. Main Outer Metallic Bezel Ring (Annular Ring, 100% Quads)
    bezel_profile = [
        (0.165, 0.028),
        (0.185, 0.028),
        (0.185, 0.022),
        (0.205, 0.022),
        (0.215, 0.022),
        (0.220, 0.017),
        (0.220, 0.006),
        (0.2175, 0.005),
        (0.2175, 0.003),
        (0.220, 0.002),
        (0.220, -0.008),
        (0.215, -0.014),
        (0.202, -0.014),
        (0.202, -0.006),
        (0.200, -0.006),
        (0.200, 0.016),
        (0.165, 0.016),
    ]
    spin_annular_profile(bm, bezel_profile, steps=64)

    # 2. Smooth White Diffuser Surface (Frosted Lens Disc with Quad Cap Topology)
    diffuser_profile = [
        (0.03, 0.0040),
        (0.080, 0.0040),
        (0.150, 0.0040),
        (0.203, 0.0040),
        (0.203, -0.0100),
        (0.201, -0.0135),
        (0.195, -0.0130),
        (0.170, -0.0120),
        (0.122, -0.0105),
        (0.120, -0.0118),
        (0.118, -0.0105),
        (0.060, -0.0095),
        (0.03, -0.0090),
    ]
    create_quad_lathe_body(bm, diffuser_profile, r_cap=0.03, grid_res=16)

    # 3. Upper Housing / Ceiling Mounting Plate (Quad Cap Lathe)
    housing_profile = [
        (0.03, 0.040),
        (0.158, 0.040),
        (0.165, 0.037),
        (0.165, 0.028),
        (0.150, 0.028),
        (0.03, 0.028),
    ]
    create_quad_lathe_body(bm, housing_profile, r_cap=0.03, grid_res=16)

    # 4. Central Low-Profile Metallic Accent Cap (Quad Cap Lathe)
    cap_profile = [
        (0.008, -0.0090),
        (0.020, -0.0090),
        (0.020, -0.0105),
        (0.018, -0.0115),
        (0.008, -0.0115),
    ]
    create_quad_lathe_body(bm, cap_profile, r_cap=0.008, grid_res=16)

    # 5. Fasteners & Screw Details around Perimeter Rim (Quad Cylinders)
    for i in range(4):
        pos_angle = i * (math.pi / 2) + (math.pi / 4)
        x = 0.220 * math.cos(pos_angle)
        y = 0.220 * math.sin(pos_angle)
        z = 0.008
        
        rot = Quaternion((0, 0, 1), pos_angle) * Quaternion((0, 1, 0), math.pi / 2)
        trans = Vector((x, y, z))
        mat = Matrix.Translation(trans) @ rot.to_matrix().to_4x4()
        
        create_quad_cylinder(bm, radius=0.0035, depth=0.003, grid_res=4, matrix=mat)

    # 6. Mounting Keyhole Details on Top Ceiling Plate (Quad Cylinders)
    for i in range(4):
        pos_angle = i * (math.pi / 2)
        x = 0.11 * math.cos(pos_angle)
        y = 0.11 * math.sin(pos_angle)
        z = 0.0402
        
        rot = Quaternion((0, 0, 1), pos_angle)
        mat = Matrix.Translation(Vector((x, y, z))) @ rot.to_matrix().to_4x4()
        
        create_quad_cylinder(bm, radius=0.007, depth=0.0008, grid_res=4, matrix=mat)

    # 7. Perimeter Heat Sink / Ventilation Slot Cutouts (6-Quad Cubes)
    num_vents = 24
    vent_r = 0.1655
    vent_z = 0.033
    for i in range(num_vents):
        angle = i * (math.tau / num_vents)
        rot = Quaternion((0, 0, 1), angle)
        trans = Vector((vent_r * math.cos(angle), vent_r * math.sin(angle), vent_z))
        mat_trans = Matrix.Translation(trans) @ rot.to_matrix().to_4x4()
        mat_scale = Matrix.Diagonal((0.003, 0.0015, 0.005, 1.0))
        
        bmesh.ops.create_cube(
            bm,
            size=1.0,
            matrix=mat_trans @ mat_scale
        )

    # Weld coincident seam vertices from annular spin operations
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)

    # Finalize BMesh geometry and normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    # Apply smooth shading to polygons
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))

    return obj

light_fixture = create_flush_mount_light()
