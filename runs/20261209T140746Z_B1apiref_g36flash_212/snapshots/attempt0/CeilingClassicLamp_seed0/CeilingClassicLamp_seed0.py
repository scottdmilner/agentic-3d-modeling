import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def reset_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)
    bpy.context.scene.cursor.location = (0, 0, 0)

def set_smooth(obj):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()
    obj.select_set(False)

def create_lathe_object(name, profile, segments=48):
    """
    Creates a revolve/lathe mesh object from a 2D profile list of (r, z) tuples.
    """
    bm = bmesh.new()
    prev_ring = None
    
    for r, z in profile:
        ring = []
        if abs(r) < 1e-5:
            v = bm.verts.new((0, 0, z))
            if prev_ring:
                for j in range(segments):
                    next_j = (j + 1) % segments
                    if prev_ring[j] != v and prev_ring[next_j] != v:
                        bm.faces.new((prev_ring[j], prev_ring[next_j], v))
            prev_ring = [v] * segments
        else:
            for j in range(segments):
                angle = j / segments * 2.0 * math.pi
                v = bm.verts.new((r * math.cos(angle), r * math.sin(angle), z))
                ring.append(v)
            if prev_ring and prev_ring[0] != ring[0]:
                for j in range(segments):
                    next_j = (j + 1) % segments
                    bm.faces.new((prev_ring[j], prev_ring[next_j], ring[next_j], ring[j]))
            prev_ring = ring

    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    set_smooth(obj)
    return obj

def create_fabric_shade():
    """
    Creates an elegant draped fabric shade with scalloped edges and deep vertical folds.
    """
    verts = []
    faces = []
    
    U = 60  # Vertical rings
    V = 144 # Radial resolution (divisible by 12 scallops)
    N_scallops = 12
    
    top_r = 0.24
    bot_r = 0.65
    height = 0.52
    
    for i in range(U + 1):
        u = i / U  # 0.0 at top, 1.0 at bottom
        
        # Flared profile curve
        r_base = top_r + (bot_r - top_r) * (u ** 0.85) + 0.025 * math.sin(u * math.pi)
        
        # Deepening fold amplitude towards bottom
        fold_amp = 0.042 * (u ** 0.65)
        
        # Secondary soft micro-pleat effect
        micro_amp = 0.005 * (u ** 0.8)
        
        for j in range(V):
            theta = (j / V) * 2.0 * math.pi
            
            wave = math.cos(N_scallops * theta)
            micro_wave = math.cos(N_scallops * 3 * theta)
            
            r = r_base + fold_amp * wave + micro_amp * micro_wave
            
            # Scalloped bottom edge drooping profile
            z_dip = 0.045 * (1.0 - wave) * (u ** 3.5)
            z = -height * u - z_dip
            
            # Gentle top lip flare
            if u < 0.08:
                lip = 0.006 * math.sin((1.0 - u / 0.08) * math.pi * 0.5)
                r += lip
                z += lip * 0.5
            
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            verts.append((x, y, z))
            
    for i in range(U):
        for j in range(V):
            next_j = (j + 1) % V
            v1 = i * V + j
            v2 = i * V + next_j
            v3 = (i + 1) * V + next_j
            v4 = (i + 1) * V + j
            faces.append([v1, v2, v3, v4])
            
    mesh = bpy.data.meshes.new("FabricShadeMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    
    obj = bpy.data.objects.new("Pendant_Fabric_Shade", mesh)
    bpy.context.collection.objects.link(obj)
    
    # Solidify to give thin fabric depth
    mod_sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.0035
    mod_sol.offset = 0.0
    
    # Subdivision surface for smooth curves and folds
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2
    
    set_smooth(obj)
    return obj

def create_shade_piping_trim():
    """
    Creates decorative trim / piping along the bottom scalloped edge.
    """
    verts = []
    faces = []
    
    V = 144
    N_scallops = 12
    top_r = 0.24
    bot_r = 0.65
    height = 0.52
    pipe_r = 0.004
    pipe_sides = 8
    
    # Generate path along bottom edge
    path_points = []
    u = 1.0
    r_base = top_r + (bot_r - top_r) * (u ** 0.85) + 0.025 * math.sin(u * math.pi)
    fold_amp = 0.042 * (u ** 0.65)
    micro_amp = 0.005 * (u ** 0.8)
    
    for j in range(V):
        theta = (j / V) * 2.0 * math.pi
        wave = math.cos(N_scallops * theta)
        micro_wave = math.cos(N_scallops * 3 * theta)
        r = r_base + fold_amp * wave + micro_amp * micro_wave
        z_dip = 0.045 * (1.0 - wave)
        z = -height - z_dip
        path_points.append(Vector((r * math.cos(theta), r * math.sin(theta), z)))
        
    bm = bmesh.new()
    
    # Sweep circle along path
    for j in range(V):
        curr_p = path_points[j]
        next_p = path_points[(j + 1) % V]
        prev_p = path_points[(j - 1) % V]
        
        tangent = (next_p - prev_p).normalized()
        normal = Vector((curr_p.x, curr_p.y, 0)).normalized()
        binormal = tangent.cross(normal).normalized()
        normal = binormal.cross(tangent).normalized()
        
        ring_verts = []
        for s in range(pipe_sides):
            angle = (s / pipe_sides) * 2.0 * math.pi
            offset = (normal * math.cos(angle) + binormal * math.sin(angle)) * pipe_r
            v = bm.verts.new(curr_p + offset)
            ring_verts.append(v)
        verts.append(ring_verts)
        
    for j in range(V):
        next_j = (j + 1) % V
        for s in range(pipe_sides):
            next_s = (s + 1) % pipe_sides
            bm.faces.new((verts[j][s], verts[j][next_s], verts[next_j][next_s], verts[next_j][s]))
            
    mesh = bpy.data.meshes.new("BottomPipingMesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    
    obj = bpy.data.objects.new("Shade_Bottom_Piping", mesh)
    bpy.context.collection.objects.link(obj)
    set_smooth(obj)
    return obj

def create_top_wire_frame():
    """
    Creates the visible thin wire spider frame at the top opening of the shade.
    """
    bm = bmesh.new()
    
    # Outer top ring
    outer_r = 0.238
    inner_r = 0.038
    wire_r = 0.0025
    z_pos = 0.002
    
    segments = 48
    spokes_count = 6
    
    # Outer Ring
    for i in range(segments):
        a1 = (i / segments) * 2.0 * math.pi
        a2 = ((i + 1) / segments) * 2.0 * math.pi
        
        p1 = Vector((outer_r * math.cos(a1), outer_r * math.sin(a1), z_pos))
        p2 = Vector((outer_r * math.cos(a2), outer_r * math.sin(a2), z_pos))
        
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=8,
            radius1=wire_r,
            radius2=wire_r,
            depth=(p2 - p1).length,
            matrix=Matrix.Translation((p1 + p2) * 0.5) @ (p2 - p1).to_track_quat('Z', 'Y').to_matrix().to_4x4()
        )

    # Inner Hub Ring
    for i in range(24):
        a1 = (i / 24) * 2.0 * math.pi
        a2 = ((i + 1) / 24) * 2.0 * math.pi
        
        p1 = Vector((inner_r * math.cos(a1), inner_r * math.sin(a1), z_pos))
        p2 = Vector((inner_r * math.cos(a2), inner_r * math.sin(a2), z_pos))
        
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=8,
            radius1=wire_r * 1.2,
            radius2=wire_r * 1.2,
            depth=(p2 - p1).length,
            matrix=Matrix.Translation((p1 + p2) * 0.5) @ (p2 - p1).to_track_quat('Z', 'Y').to_matrix().to_4x4()
        )

    # Radial Spokes
    for i in range(spokes_count):
        angle = (i / spokes_count) * 2.0 * math.pi
        p1 = Vector((inner_r * math.cos(angle), inner_r * math.sin(angle), z_pos))
        p2 = Vector((outer_r * math.cos(angle), outer_r * math.sin(angle), z_pos))
        
        # Slight downward pitch towards center for realistic spider construction
        p1.z -= 0.015
        
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=8,
            radius1=wire_r,
            radius2=wire_r,
            depth=(p2 - p1).length,
            matrix=Matrix.Translation((p1 + p2) * 0.5) @ (p2 - p1).to_track_quat('Z', 'Y').to_matrix().to_4x4()
        )
        
        # Small solder loops/caps at connection points
        bmesh.ops.create_uvsphere(
            bm,
            u_segments=8,
            v_segments=8,
            radius=wire_r * 1.8,
            matrix=Matrix.Translation(p2)
        )

    mesh = bpy.data.meshes.new("TopWireFrameMesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    
    obj = bpy.data.objects.new("Pendant_Top_Wire_Frame", mesh)
    bpy.context.collection.objects.link(obj)
    set_smooth(obj)
    return obj

def build_pendant_fixture():
    reset_scene()
    
    # 1. Main Fabric Shade
    shade = create_fabric_shade()
    
    # 2. Fabric Bottom Piping Trim
    piping = create_shade_piping_trim()
    
    # 3. Visible Spider Wire Frame at top rim
    wire_frame = create_top_wire_frame()
    
    # 4. Turned Metal Hardware (Dark Metal Finial, Socket & Ceiling Canopy)
    
    # Ceiling Canopy Profile (at top of rod)
    canopy_profile = [
        (0.000, 0.850),
        (0.090, 0.850),
        (0.088, 0.835),
        (0.075, 0.815),
        (0.045, 0.775),
        (0.024, 0.755),
        (0.020, 0.740),
        (0.025, 0.730),
        (0.014, 0.720),
    ]
    canopy = create_lathe_object("Ceiling_Canopy", canopy_profile)
    
    # Top Decorative Finial & Collar (Above Shade)
    finial_profile = [
        (0.012, 0.180),
        (0.016, 0.160),
        (0.028, 0.140),
        (0.038, 0.115),
        (0.032, 0.095),
        (0.020, 0.075),
        (0.035, 0.050),
        (0.048, 0.025),
        (0.042, 0.000),
        (0.032, -0.015),
    ]
    finial = create_lathe_object("Shade_Top_Finial", finial_profile)
    
    # Interior Socket & Lamp Base (Inside Shade)
    socket_profile = [
        (0.032, -0.015),
        (0.026, -0.025),
        (0.026, -0.110),
        (0.030, -0.115),
        (0.030, -0.130),
        (0.022, -0.145),
        (0.000, -0.145),
    ]
    socket_obj = create_lathe_object("Light_Socket", socket_profile)
    
    # Light Bulb Profile (Hanging inside shade)
    bulb_profile = [
        (0.018, -0.145),
        (0.022, -0.160),
        (0.045, -0.200),
        (0.048, -0.235),
        (0.032, -0.265),
        (0.000, -0.275),
    ]
    bulb = create_lathe_object("Light_Bulb", bulb_profile)
    
    # Vertical Suspension Rod
    bm_rod = bmesh.new()
    bmesh.ops.create_cone(
        bm_rod,
        cap_ends=True,
        cap_tris=False,
        segments=24,
        radius1=0.009,
        radius2=0.009,
        depth=0.550,
        matrix=Matrix.Translation((0, 0, 0.450))
    )
    mesh_rod = bpy.data.meshes.new("SuspensionRodMesh")
    bm_rod.to_mesh(mesh_rod)
    bm_rod.free()
    mesh_rod.update()
    rod = bpy.data.objects.new("Pendant_Suspension_Rod", mesh_rod)
    bpy.context.collection.objects.link(rod)
    set_smooth(rod)
    
    # Decorative Cable Rings / Loop Details at canopy top
    loop_profile = [
        (0.010, 0.720),
        (0.018, 0.715),
        (0.018, 0.700),
        (0.010, 0.695),
    ]
    canopy_loop = create_lathe_object("Canopy_Loop_Ring", loop_profile)
    
    # Deselect all and focus scene
    bpy.ops.object.select_all(action='DESELECT')

build_pendant_fixture()
