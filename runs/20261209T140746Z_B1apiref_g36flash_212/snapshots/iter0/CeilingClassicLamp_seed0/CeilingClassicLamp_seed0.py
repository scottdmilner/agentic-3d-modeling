import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def reset_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for block in list(bpy.data.meshes):
        bpy.data.meshes.remove(block)
    for block in list(bpy.data.materials):
        bpy.data.materials.remove(block)
    bpy.context.scene.cursor.location = (0, 0, 0)

def set_smooth(obj):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()
    obj.select_set(False)

def create_lathe(name, profile, segments=48):
    """
    Creates a revolve/lathe mesh object from a 2D profile list of (r, z) tuples.
    Handles central poles (r = 0) correctly without duplicate vertex faces.
    """
    verts = []
    faces = []
    ring_indices = []
    
    for r, z in profile:
        if abs(r) < 1e-6:
            v_idx = len(verts)
            verts.append((0.0, 0.0, z))
            ring_indices.append([v_idx])
        else:
            ring = []
            for j in range(segments):
                angle = j / segments * 2.0 * math.pi
                v_idx = len(verts)
                verts.append((r * math.cos(angle), r * math.sin(angle), z))
                ring.append(v_idx)
            ring_indices.append(ring)
            
    for i in range(len(profile) - 1):
        r1 = ring_indices[i]
        r2 = ring_indices[i + 1]
        
        if len(r1) == 1 and len(r2) == 1:
            continue
        elif len(r1) == 1:
            v0 = r1[0]
            for j in range(segments):
                j_next = (j + 1) % segments
                faces.append([v0, r2[j_next], r2[j]])
        elif len(r2) == 1:
            v0 = r2[0]
            for j in range(segments):
                j_next = (j + 1) % segments
                faces.append([r1[j], r1[j_next], v0])
        else:
            for j in range(segments):
                j_next = (j + 1) % segments
                faces.append([r1[j], r1[j_next], r2[j_next], r2[j]])
                
    mesh = bpy.data.meshes.new(name + "_Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    set_smooth(obj)
    return obj

def create_fabric_shade():
    """
    Creates an elegant draped fabric shade with scalloped edges and vertical folds.
    """
    verts = []
    faces = []
    
    U = 60
    V = 144
    N_scallops = 12
    
    top_r = 0.24
    bot_r = 0.65
    height = 0.52
    
    for i in range(U + 1):
        u = i / U
        
        r_base = top_r + (bot_r - top_r) * (u ** 0.85) + 0.025 * math.sin(u * math.pi)
        fold_amp = 0.042 * (u ** 0.65)
        micro_amp = 0.005 * (u ** 0.8)
        
        for j in range(V):
            theta = (j / V) * 2.0 * math.pi
            
            wave = math.cos(N_scallops * theta)
            micro_wave = math.cos(N_scallops * 3 * theta)
            
            r = r_base + fold_amp * wave + micro_amp * micro_wave
            
            z_dip = 0.045 * (1.0 - wave) * (u ** 3.5)
            z = -height * u - z_dip
            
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
    
    mod_sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.0035
    mod_sol.offset = 0.0
    
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2
    
    set_smooth(obj)
    return obj

def create_shade_piping_trim():
    """
    Creates decorative trim / piping along the bottom scalloped edge.
    """
    V = 144
    N_scallops = 12
    top_r = 0.24
    bot_r = 0.65
    height = 0.52
    pipe_r = 0.0045
    pipe_sides = 8
    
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
        
    all_verts = []
    all_faces = []
    
    for j in range(V):
        curr_p = path_points[j]
        next_p = path_points[(j + 1) % V]
        prev_p = path_points[(j - 1) % V]
        
        tangent = (next_p - prev_p).normalized()
        normal = Vector((curr_p.x, curr_p.y, 0)).normalized()
        binormal = tangent.cross(normal).normalized()
        normal = binormal.cross(tangent).normalized()
        
        for s in range(pipe_sides):
            angle = (s / pipe_sides) * 2.0 * math.pi
            offset = (normal * math.cos(angle) + binormal * math.sin(angle)) * pipe_r
            pt = curr_p + offset
            all_verts.append((pt.x, pt.y, pt.z))
            
    for j in range(V):
        next_j = (j + 1) % V
        for s in range(pipe_sides):
            next_s = (s + 1) % pipe_sides
            v1 = j * pipe_sides + s
            v2 = j * pipe_sides + next_s
            v3 = next_j * pipe_sides + next_s
            v4 = next_j * pipe_sides + s
            all_faces.append([v1, v2, v3, v4])
            
    mesh = bpy.data.meshes.new("BottomPipingMesh")
    mesh.from_pydata(all_verts, [], all_faces)
    mesh.update()
    
    obj = bpy.data.objects.new("Shade_Bottom_Piping", mesh)
    bpy.context.collection.objects.link(obj)
    set_smooth(obj)
    return obj

def add_tube_between(bm, p1, p2, radius, segments=8):
    vec = p2 - p1
    length = vec.length
    if length < 1e-6:
        return
    mid = (p1 + p2) * 0.5
    rot = vec.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    mat = Matrix.Translation(mid) @ rot
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=length,
        matrix=mat
    )

def create_top_wire_frame():
    """
    Creates the visible thin wire spider frame at the top opening of the shade.
    """
    bm = bmesh.new()
    
    outer_r = 0.238
    inner_r = 0.038
    wire_r = 0.0025
    z_pos = 0.002
    
    segments = 48
    spokes_count = 6
    
    for i in range(segments):
        a1 = (i / segments) * 2.0 * math.pi
        a2 = ((i + 1) / segments) * 2.0 * math.pi
        p1 = Vector((outer_r * math.cos(a1), outer_r * math.sin(a1), z_pos))
        p2 = Vector((outer_r * math.cos(a2), outer_r * math.sin(a2), z_pos))
        add_tube_between(bm, p1, p2, wire_r, segments=8)

    for i in range(24):
        a1 = (i / 24) * 2.0 * math.pi
        a2 = ((i + 1) / 24) * 2.0 * math.pi
        p1 = Vector((inner_r * math.cos(a1), inner_r * math.sin(a1), z_pos))
        p2 = Vector((inner_r * math.cos(a2), inner_r * math.sin(a2), z_pos))
        add_tube_between(bm, p1, p2, wire_r * 1.2, segments=8)

    for i in range(spokes_count):
        angle = (i / spokes_count) * 2.0 * math.pi
        p1 = Vector((inner_r * math.cos(angle), inner_r * math.sin(angle), z_pos - 0.015))
        p2 = Vector((outer_r * math.cos(angle), outer_r * math.sin(angle), z_pos))
        
        add_tube_between(bm, p1, p2, wire_r, segments=8)
        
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
    
    create_fabric_shade()
    create_shade_piping_trim()
    create_top_wire_frame()
    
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
        (0.000, 0.720),
    ]
    create_lathe("Ceiling_Canopy", canopy_profile)
    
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
    create_lathe("Shade_Top_Finial", finial_profile)
    
    socket_profile = [
        (0.032, -0.015),
        (0.026, -0.025),
        (0.026, -0.110),
        (0.030, -0.115),
        (0.030, -0.130),
        (0.022, -0.145),
        (0.000, -0.145),
    ]
    create_lathe("Light_Socket", socket_profile)
    
    bulb_profile = [
        (0.018, -0.145),
        (0.022, -0.160),
        (0.045, -0.200),
        (0.048, -0.235),
        (0.032, -0.265),
        (0.000, -0.275),
    ]
    create_lathe("Light_Bulb", bulb_profile)
    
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
    
    loop_profile = [
        (0.010, 0.720),
        (0.018, 0.715),
        (0.018, 0.700),
        (0.010, 0.695),
    ]
    create_lathe("Canopy_Loop_Ring", loop_profile)
    
    bpy.ops.object.select_all(action='DESELECT')

build_pendant_fixture()
