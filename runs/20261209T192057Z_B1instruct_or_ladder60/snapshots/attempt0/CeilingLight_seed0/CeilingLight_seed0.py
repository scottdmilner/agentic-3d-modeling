import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear existing scene objects
bpy.ops.wm.read_factory_settings(use_empty=True)

def build_flush_mount_light():
    # Number of radial steps for smooth circular geometry
    num_segments = 64
    
    # Parametric profile of the ceiling light cross-section (radius, z_height)
    # Designed from top ceiling-mount interface to bottom diffuser center
    profile = [
        (0.018, 0.042),   # Central wiring pass-through top
        (0.085, 0.042),   # Mounting plate upper surface
        (0.085, 0.036),   # Mounting plate step-down
        (0.180, 0.036),   # Main back housing plate
        (0.185, 0.040),   # Spacer/ventilation ridge
        (0.230, 0.040),   # Outer back plate extension
        (0.232, 0.044),   # Ceiling seal gasket channel
        (0.248, 0.044),   # Top outer rim edge (flush to ceiling)
        (0.250, 0.041),   # Upper outer chamfer
        (0.250, 0.012),   # Vertical outer housing wall (thin profile)
        (0.246, 0.003),   # Bottom outer rounded bevel
        (0.232, 0.003),   # Underneath metallic trim face
        (0.228, 0.007),   # Recessed shadow gap
        (0.225, 0.005),   # Inner accent bezel step
        (0.222, 0.002),   # Inner metallic lip
        (0.220, 0.005),   # Diffuser seating channel
        (0.218, 0.003),   # Diffuser lens outer rim
        (0.160, 0.001),   # Diffuser gentle outer curve
        (0.090, -0.002),  # Diffuser smooth convex body
        (0.018, -0.003),  # Diffuser center bottom
    ]

    bm = bmesh.new()

    # Generate 3D vertex grid by revolving profile around Z-axis
    grid = []
    for r, z in profile:
        ring = []
        for i in range(num_segments):
            angle = (2 * math.pi * i) / num_segments
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        grid.append(ring)

    bm.verts.ensure_lookup_table()

    # Connect concentric profile rings with quad faces
    for r_idx in range(len(profile) - 1):
        ring1 = grid[r_idx]
        ring2 = grid[r_idx + 1]
        for s_idx in range(num_segments):
            s_next = (s_idx + 1) % num_segments
            v1 = ring1[s_idx]
            v2 = ring2[s_idx]
            v3 = ring2[s_next]
            v4 = ring1[s_next]
            bm.faces.new((v1, v2, v3, v4))

    # Close top hole and bottom center hole with clean quad grid fills
    top_edges = [bm.edges.get((grid[0][i], grid[0][(i + 1) % num_segments])) for i in range(num_segments)]
    bot_edges = [bm.edges.get((grid[-1][i], grid[-1][(i + 1) % num_segments])) for i in range(num_segments)]

    top_edges = [e for e in top_edges if e is not None]
    bot_edges = [e for e in bot_edges if e is not None]

    if top_edges:
        bmesh.ops.grid_fill(bm, edges=top_edges)
    if bot_edges:
        bmesh.ops.grid_fill(bm, edges=bot_edges)

    bmesh.ops.normal_update(bm)

    mesh = bpy.data.meshes.new("LightFixture_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    main_obj = bpy.data.objects.new("FlushMountLight", mesh)
    bpy.context.collection.objects.link(main_obj)
    return main_obj

def add_mounting_hardware():
    # Creates crossbar ceiling mounting bracket and screw details on top
    bm = bmesh.new()
    
    # 1. Main crossbar plate
    length, width, thickness = 0.22, 0.036, 0.004
    z_pos = 0.044 + thickness / 2.0
    
    res_x, res_y = 12, 4
    x_vals = [-length/2.0 + (length * i / res_x) for i in range(res_x + 1)]
    y_vals = [-width/2.0 + (width * j / res_y) for j in range(res_y + 1)]
    
    v_bot = {}
    v_top = {}
    for i, x in enumerate(x_vals):
        for j, y in enumerate(y_vals):
            v_bot[(i, j)] = bm.verts.new((x, y, z_pos - thickness/2.0))
            v_top[(i, j)] = bm.verts.new((x, y, z_pos + thickness/2.0))
            
    bm.verts.ensure_lookup_table()
    
    # Construct quads for crossbar body
    for i in range(res_x):
        for j in range(res_y):
            bm.faces.new((v_bot[(i, j)], v_bot[(i+1, j)], v_bot[(i+1, j+1)], v_bot[(i, j+1)]))
            bm.faces.new((v_top[(i, j)], v_top[(i, j+1)], v_top[(i+1, j+1)], v_top[(i+1, j)]))
            
    for i in range(res_x):
        bm.faces.new((v_bot[(i, 0)], v_top[(i, 0)], v_top[(i+1, 0)], v_bot[(i+1, 0)]))
        bm.faces.new((v_bot[(i, res_y)], v_bot[(i+1, res_y)], v_top[(i+1, res_y)], v_top[(i, res_y)]))
        
    for j in range(res_y):
        bm.faces.new((v_bot[(0, j)], v_bot[(0, j+1)], v_top[(0, j+1)], v_top[(0, j)]))
        bm.faces.new((v_bot[(res_x, j)], v_top[(res_x, j)], v_top[(res_x, j+1)], v_bot[(res_x, j+1)]))

    # 2. Central wire conduit collar
    collar_segments = 16
    collar_r = 0.018
    collar_h = 0.010
    collar_z_start = z_pos + thickness / 2.0
    
    collar_grid = []
    for h_step in [0, collar_h]:
        ring = []
        for s in range(collar_segments):
            ang = 2 * math.pi * s / collar_segments
            vx = collar_r * math.cos(ang)
            vy = collar_r * math.sin(ang)
            vz = collar_z_start + h_step
            ring.append(bm.verts.new((vx, vy, vz)))
        collar_grid.append(ring)
        
    for s in range(collar_segments):
        s_next = (s + 1) % collar_segments
        bm.faces.new((collar_grid[0][s], collar_grid[1][s], collar_grid[1][s_next], collar_grid[0][s_next]))

    # 3. Mounting studs on crossbar
    for x_sign in [-1, 1]:
        screw_x = x_sign * 0.085
        screw_r = 0.0035
        screw_h = 0.012
        screw_grid = []
        for h_step in [0, screw_h]:
            ring = []
            for s in range(12):
                ang = 2 * math.pi * s / 12
                vx = screw_x + screw_r * math.cos(ang)
                vy = screw_r * math.sin(ang)
                vz = collar_z_start + h_step
                ring.append(bm.verts.new((vx, vy, vz)))
            screw_grid.append(ring)
            
        for s in range(12):
            s_next = (s + 1) % 12
            bm.faces.new((screw_grid[0][s], screw_grid[1][s], screw_grid[1][s_next], screw_grid[0][s_next]))
        
        cap_edges = [bm.edges.get((screw_grid[1][s], screw_grid[1][(s + 1) % 12])) for s in range(12)]
        cap_edges = [e for e in cap_edges if e is not None]
        if cap_edges:
            bmesh.ops.grid_fill(bm, edges=cap_edges)

    bmesh.ops.normal_update(bm)
    
    mesh = bpy.data.meshes.new("MountingBracket_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    bracket_obj = bpy.data.objects.new("MountingBracket", mesh)
    bpy.context.collection.objects.link(bracket_obj)
    return bracket_obj

def add_rim_fasteners(parent_obj):
    # Adds subtle housing set-screws around the upper rim profile
    bm = bmesh.new()
    num_screws = 3
    for i in range(num_screws):
        angle = (2 * math.pi * i) / num_screws + (math.pi / 6)
        r = 0.2505
        z = 0.025
        cx = r * math.cos(angle)
        cy = r * math.sin(angle)
        
        # Small cylindrical screw cap poking out radially
        s_segments = 8
        s_r = 0.0025
        s_len = 0.003
        
        normal = Vector((math.cos(angle), math.sin(angle), 0))
        tangent = Vector((-math.sin(angle), math.cos(angle), 0))
        up = Vector((0, 0, 1))
        
        center_base = Vector((cx, cy, z))
        center_tip = center_base + normal * s_len
        
        ring_base = []
        ring_tip = []
        for s in range(s_segments):
            a = 2 * math.pi * s / s_segments
            offset = tangent * (s_r * math.cos(a)) + up * (s_r * math.sin(a))
            ring_base.append(bm.verts.new(center_base + offset))
            ring_tip.append(bm.verts.new(center_tip + offset))
            
        for s in range(s_segments):
            s_next = (s + 1) % s_segments
            bm.faces.new((ring_base[s], ring_tip[s], ring_tip[s_next], ring_base[s_next]))
            
        tip_edges = [bm.edges.get((ring_tip[s], ring_tip[(s + 1) % s_segments])) for s in range(s_segments)]
        tip_edges = [e for e in tip_edges if e is not None]
        if tip_edges:
            bmesh.ops.grid_fill(bm, edges=tip_edges)

    bmesh.ops.normal_update(bm)
    
    mesh = bpy.data.meshes.new("Fasteners_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    fastener_obj = bpy.data.objects.new("Fasteners", mesh)
    bpy.context.collection.objects.link(fastener_obj)
    return fastener_obj

def main():
    light_obj = build_flush_mount_light()
    bracket_obj = add_mounting_hardware()
    fastener_obj = add_rim_fasteners(light_obj)
    
    # Combine components into a single coherent flush-mount light object
    bpy.ops.object.select_all(action='DESELECT')
    light_obj.select_set(True)
    bracket_obj.select_set(True)
    fastener_obj.select_set(True)
    bpy.context.view_layer.objects.active = light_obj
    bpy.ops.object.join()
    
    # Apply smooth shading across all quad faces
    for poly in light_obj.data.polygons:
        poly.use_smooth = True

    light_obj.location = (0, 0, 0)

main()
