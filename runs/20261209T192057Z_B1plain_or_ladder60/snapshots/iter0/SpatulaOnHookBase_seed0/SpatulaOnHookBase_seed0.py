import bpy
import bmesh
import math
from mathutils import Vector, Euler, Matrix

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def set_active(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

def create_rack_backplate():
    # Outer frame panel
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    frame = bpy.context.active_object
    frame.name = "Rack_Frame"
    frame.scale = (0.52, 0.02, 0.16)
    bpy.ops.object.transform_apply(scale=True)
    
    mod_bev = frame.modifiers.new("Bevel", 'BEVEL')
    mod_bev.width = 0.004
    mod_bev.segments = 3

    # Inset Panel
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.004, 0))
    panel = bpy.context.active_object
    panel.name = "Rack_Panel"
    panel.scale = (0.48, 0.012, 0.12)
    bpy.ops.object.transform_apply(scale=True)
    
    mod_pbev = panel.modifiers.new("Bevel", 'BEVEL')
    mod_pbev.width = 0.002
    mod_pbev.segments = 2

    # Corner Screw details
    screw_objs = []
    for sx in [-0.22, 0.22]:
        for sz in [-0.04, 0.04]:
            bpy.ops.mesh.primitive_cylinder_add(
                radius=0.0045, depth=0.005, 
                location=(sx, -0.01, sz), 
                rotation=(math.radians(90), 0, 0)
            )
            screw = bpy.context.active_object
            screw.name = f"Screw_{sx}_{sz}"
            
            # Screw Slot Cutout
            bpy.ops.mesh.primitive_cube_add(
                size=1.0, 
                location=(sx, -0.012, sz), 
                rotation=(math.radians(90), 0, math.radians(45))
            )
            cutter = bpy.context.active_object
            cutter.scale = (0.001, 0.007, 0.003)
            bpy.ops.object.transform_apply(scale=True)
            
            set_active(screw)
            mod_b = screw.modifiers.new("SlotCut", 'BOOLEAN')
            mod_b.object = cutter
            mod_b.operation = 'DIFFERENCE'
            bpy.ops.object.modifier_apply(modifier=mod_b.name)
            bpy.data.objects.remove(cutter, do_unlink=True)
            screw_objs.append(screw)

    # Rail Bar
    rail_z = -0.035
    rail_y = -0.018
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.0035, depth=0.46, 
        location=(0, rail_y, rail_z), 
        rotation=(0, math.radians(90), 0)
    )
    rail = bpy.context.active_object
    rail.name = "Rack_Rail"

    # Rail Brackets
    brackets = []
    for bx in [-0.21, 0, 0.21]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx, rail_y + 0.004, rail_z))
        br = bpy.context.active_object
        br.name = f"Bracket_{bx}"
        br.scale = (0.01, 0.01, 0.014)
        bpy.ops.object.transform_apply(scale=True)
        
        mod_br = br.modifiers.new("Bevel", 'BEVEL')
        mod_br.width = 0.001
        mod_br.segments = 2
        brackets.append(br)

    return rail_y, rail_z

def create_hook(x, y, z):
    bm = bmesh.new()
    path_verts = []
    
    # Wrap loop around rail
    for i in range(12):
        angle = math.pi * 0.75 - (i / 11.0) * (math.pi * 1.25)
        r = 0.0048
        py = y - math.cos(angle) * r
        pz = z + math.sin(angle) * r
        path_verts.append(Vector((x, py, pz)))
        
    last_v = path_verts[-1]
    stem_len = 0.02
    path_verts.append(Vector((x, last_v.y, last_v.z - stem_len)))
    
    j_center = Vector((x, last_v.y + 0.009, last_v.z - stem_len))
    for i in range(1, 13):
        angle = math.pi + (i / 12.0) * (math.pi * 0.85)
        r = 0.009
        py = j_center.y + math.cos(angle) * r
        pz = j_center.z + math.sin(angle) * r
        path_verts.append(Vector((x, py, pz)))
        
    radius = 0.0025
    sides = 8
    
    prev_ring = []
    for idx, pt in enumerate(path_verts):
        if idx == 0:
            tangent = (path_verts[1] - pt).normalized()
        elif idx == len(path_verts) - 1:
            tangent = (pt - path_verts[-2]).normalized()
        else:
            tangent = (path_verts[idx+1] - path_verts[idx-1]).normalized()
            
        up = Vector((1, 0, 0))
        binormal = tangent.cross(up).normalized()
        normal = binormal.cross(tangent).normalized()
        
        ring_verts = []
        for s in range(sides):
            a = 2 * math.pi * s / sides
            offset = (normal * math.cos(a) + binormal * math.sin(a)) * radius
            v = bm.verts.new(pt + offset)
            ring_verts.append(v)
            
        if prev_ring:
            for s in range(sides):
                s_next = (s + 1) % sides
                bm.faces.new([prev_ring[s], ring_verts[s], ring_verts[s_next], prev_ring[s_next]])
        else:
            bm.faces.new(ring_verts[::-1])
            
        prev_ring = ring_verts
        
    mesh = bpy.data.meshes.new(f"Hook_Mesh_{x}")
    bm.to_mesh(mesh)
    bm.free()
    
    hook_obj = bpy.data.objects.new("Hook", mesh)
    bpy.context.collection.objects.link(hook_obj)
    
    # Sphere tip on hook
    tip_center = path_verts[-1]
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0035, location=tip_center)
    tip = bpy.context.active_object
    
    set_active(hook_obj)
    tip.select_set(True)
    bpy.ops.object.join()
    
    mod_sub = hook_obj.modifiers.new("Subsurf", 'SUBSURF')
    mod_sub.levels = 1
    
    hang_pos = Vector((x, j_center.y, j_center.z - 0.009 + radius))
    return hook_obj, hang_pos

def create_slotted_turner():
    bm = bmesh.new()
    r_outer = 0.012
    r_inner = 0.006
    thick = 0.004
    segments = 16
    
    top_outer_v, top_inner_v = [], []
    bot_outer_v, bot_inner_v = [], []
    
    for i in range(segments):
        ang = 2 * math.pi * i / segments
        cos_a, sin_a = math.cos(ang), math.sin(ang)
        cz = -0.015
        top_outer_v.append(bm.verts.new((cos_a * r_outer, sin_a * r_outer, cz + thick/2)))
        top_inner_v.append(bm.verts.new((cos_a * r_inner, sin_a * r_inner, cz + thick/2)))
        bot_outer_v.append(bm.verts.new((cos_a * r_outer, sin_a * r_outer, cz - thick/2)))
        bot_inner_v.append(bm.verts.new((cos_a * r_inner, sin_a * r_inner, cz - thick/2)))
        
    for i in range(segments):
        i_next = (i + 1) % segments
        bm.faces.new([top_outer_v[i], top_outer_v[i_next], top_inner_v[i_next], top_inner_v[i]])
        bm.faces.new([bot_outer_v[i], bot_inner_v[i], bot_inner_v[i_next], bot_outer_v[i_next]])
        bm.faces.new([top_inner_v[i], top_inner_v[i_next], bot_inner_v[i_next], bot_inner_v[i]])
        bm.faces.new([top_outer_v[i], bot_outer_v[i], bot_outer_v[i_next], top_outer_v[i_next]])
        
    mesh = bpy.data.meshes.new("Spatula1_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj_top = bpy.data.objects.new("Spatula_Slotted_Top", mesh)
    bpy.context.collection.objects.link(obj_top)
    
    # Stem
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, -0.11))
    stem = bpy.context.active_object
    stem.scale = (0.014, 0.005, 0.16)
    bpy.ops.object.transform_apply(scale=True)
    
    # Neck angled forward
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.01, -0.21))
    neck = bpy.context.active_object
    neck.scale = (0.02, 0.004, 0.06)
    neck.rotation_euler = (math.radians(15), 0, 0)
    bpy.ops.object.transform_apply(scale=True, rotation=True)

    # Blade plate
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.035, -0.28))
    blade = bpy.context.active_object
    blade.scale = (0.075, 0.003, 0.10)
    blade.rotation_euler = (math.radians(20), 0, 0)
    bpy.ops.object.transform_apply(scale=True, rotation=True)
    
    cutters = []
    for sx in [-0.022, -0.007, 0.007, 0.022]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, -0.035, -0.28))
        c = bpy.context.active_object
        c.scale = (0.005, 0.02, 0.065)
        c.rotation_euler = (math.radians(20), 0, 0)
        bpy.ops.object.transform_apply(scale=True, rotation=True)
        cutters.append(c)
        
    set_active(blade)
    for c in cutters:
        mod_b = blade.modifiers.new("SlotCut", 'BOOLEAN')
        mod_b.object = c
        mod_b.operation = 'DIFFERENCE'
        bpy.ops.object.modifier_apply(modifier=mod_b.name)
        bpy.data.objects.remove(c, do_unlink=True)
        
    set_active(obj_top)
    stem.select_set(True)
    neck.select_set(True)
    blade.select_set(True)
    bpy.ops.object.join()
    
    mod_bev = obj_top.modifiers.new("Bevel", 'BEVEL')
    mod_bev.width = 0.0008
    mod_bev.segments = 2
    
    obj_top.name = "Spatula_SlottedTurner"
    return obj_top, Vector((0, 0, -0.015))

def create_silicone_spatula():
    bm = bmesh.new()
    segments = 16
    layers = 20
    length = 0.18
    
    rings = []
    for i in range(layers + 1):
        t = i / layers
        z = -t * length
        if t < 0.1:
            r = 0.008 * math.sin((t / 0.1) * (math.pi / 2))
        elif t < 0.3:
            r = 0.008 - 0.002 * math.sin(((t - 0.1) / 0.2) * math.pi)
        elif t < 0.8:
            r = 0.007 + 0.0025 * math.sin(((t - 0.3) / 0.5) * math.pi)
        else:
            r = 0.0085 - 0.002 * ((t - 0.8) / 0.2)
            
        ring = []
        for s in range(segments):
            ang = 2 * math.pi * s / segments
            x = math.cos(ang) * r
            y = math.sin(ang) * r
            v = bm.verts.new((x, y, z))
            ring.append(v)
        rings.append(ring)
            
        if i > 0:
            prev_ring = rings[i-1]
            curr_ring = rings[i]
            for s in range(segments):
                s_next = (s + 1) % segments
                bm.faces.new([prev_ring[s], prev_ring[s_next], curr_ring[s_next], curr_ring[s]])
                
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    
    mesh = bpy.data.meshes.new("Spatula2_Handle_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    handle = bpy.data.objects.new("Spatula_Silicone_Handle", mesh)
    bpy.context.collection.objects.link(handle)
    
    # Drill hanging hole
    bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=0.03, location=(0, 0, -0.018), rotation=(math.radians(90), 0, 0))
    hole_cutter = bpy.context.active_object
    
    set_active(handle)
    mod_b = handle.modifiers.new("HoleCut", 'BOOLEAN')
    mod_b.object = hole_cutter
    mod_b.operation = 'DIFFERENCE'
    bpy.ops.object.modifier_apply(modifier=mod_b.name)
    bpy.data.objects.remove(hole_cutter, do_unlink=True)
    
    # Metal Collar
    bpy.ops.mesh.primitive_cylinder_add(radius=0.0075, depth=0.02, location=(0, 0, -0.185))
    collar = bpy.context.active_object
    collar.name = "Spatula_Collar"
    
    # Silicone Blade Head
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.005, 0, -0.24))
    blade = bpy.context.active_object
    blade.scale = (0.055, 0.008, 0.09)
    bpy.ops.object.transform_apply(scale=True)
    
    mod_bev = blade.modifiers.new("Bevel", 'BEVEL')
    mod_bev.width = 0.003
    mod_bev.segments = 3
    
    set_active(handle)
    collar.select_set(True)
    blade.select_set(True)
    bpy.ops.object.join()
    
    handle.name = "Spatula_SiliconeScraper"
    return handle, Vector((0, 0, -0.018))

def create_fish_turner():
    bm = bmesh.new()
    segments = 16
    r_loop = 0.010
    wire_r = 0.002
    
    vert_grid = []
    for i in range(segments):
        ang = 2 * math.pi * i / segments
        row = []
        for s in range(6):
            sang = 2 * math.pi * s / 6
            nx = math.cos(ang) * (r_loop + math.cos(sang) * wire_r)
            nz = -0.012 + math.sin(ang) * (r_loop + math.cos(sang) * wire_r)
            ny = math.sin(sang) * wire_r
            v = bm.verts.new((nx, ny, nz))
            row.append(v)
        vert_grid.append(row)
            
    for i in range(segments):
        i_next = (i + 1) % segments
        for s in range(6):
            s_next = (s + 1) % 6
            v1 = vert_grid[i][s]
            v2 = vert_grid[i][s_next]
            v3 = vert_grid[i_next][s_next]
            v4 = vert_grid[i_next][s]
            bm.faces.new([v1, v4, v3, v2])
            
    mesh = bpy.data.meshes.new("Spatula3_Top_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    top_loop = bpy.data.objects.new("Spatula_Fish_Top", mesh)
    bpy.context.collection.objects.link(top_loop)
    
    # Handle shank
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, -0.10))
    shank = bpy.context.active_object
    shank.scale = (0.012, 0.004, 0.15)
    bpy.ops.object.transform_apply(scale=True)
    
    # Wood scale grip
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, -0.09))
    scale_front = bpy.context.active_object
    scale_front.scale = (0.015, 0.005, 0.11)
    bpy.ops.object.transform_apply(scale=True)
    
    mod_bev = scale_front.modifiers.new("Bevel", 'BEVEL')
    mod_bev.width = 0.002
    mod_bev.segments = 2
    
    # Rivets
    rivets = []
    for rz in [-0.05, -0.09, -0.13]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.002, depth=0.012, location=(0, 0, rz), rotation=(math.radians(90), 0, 0))
        riv = bpy.context.active_object
        rivets.append(riv)

    # Offset Neck
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.02, -0.21))
    neck = bpy.context.active_object
    neck.scale = (0.018, 0.0025, 0.07)
    neck.rotation_euler = (math.radians(25), 0, math.radians(-5))
    bpy.ops.object.transform_apply(scale=True, rotation=True)
    
    # Angled Blade
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.005, -0.05, -0.28))
    blade = bpy.context.active_object
    blade.scale = (0.065, 0.002, 0.12)
    blade.rotation_euler = (math.radians(30), 0, math.radians(-12))
    bpy.ops.object.transform_apply(scale=True, rotation=True)
    
    # Slots
    cutters = []
    for i in range(5):
        cx = -0.02 + i * 0.011
        cz = -0.25 - i * 0.008
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, -0.05, cz))
        c = bpy.context.active_object
        c.scale = (0.004, 0.02, 0.08)
        c.rotation_euler = (math.radians(30), 0, math.radians(-12))
        bpy.ops.object.transform_apply(scale=True, rotation=True)
        cutters.append(c)
        
    set_active(blade)
    for c in cutters:
        mod_b = blade.modifiers.new("Cut", 'BOOLEAN')
        mod_b.object = c
        mod_b.operation = 'DIFFERENCE'
        bpy.ops.object.modifier_apply(modifier=mod_b.name)
        bpy.data.objects.remove(c, do_unlink=True)
        
    set_active(top_loop)
    shank.select_set(True)
    scale_front.select_set(True)
    for riv in rivets:
        riv.select_set(True)
    neck.select_set(True)
    blade.select_set(True)
    
    bpy.ops.object.join()
    top_loop.name = "Spatula_FishTurner"
    return top_loop, Vector((0, 0, -0.012))

def create_wok_spatula():
    # Tubular Handle
    bpy.ops.mesh.primitive_cylinder_add(radius=0.007, depth=0.18, location=(0, 0, -0.09))
    handle = bpy.context.active_object
    handle.name = "Spatula_WokHandle"
    
    # Cap with hole
    bpy.ops.mesh.primitive_cylinder_add(radius=0.008, depth=0.025, location=(0, 0, -0.01))
    top_cap = bpy.context.active_object
    
    bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=0.03, location=(0, 0, -0.01), rotation=(math.radians(90), 0, 0))
    cutter = bpy.context.active_object
    
    set_active(top_cap)
    mod_b = top_cap.modifiers.new("Hole", 'BOOLEAN')
    mod_b.object = cutter
    mod_b.operation = 'DIFFERENCE'
    bpy.ops.object.modifier_apply(modifier=mod_b.name)
    bpy.data.objects.remove(cutter, do_unlink=True)
    
    # Curved Solid Shovel Blade
    bm = bmesh.new()
    grid_x, grid_z = 10, 12
    w, h = 0.075, 0.095
    
    verts_grid = []
    for j in range(grid_z + 1):
        tz = j / grid_z
        row = []
        for i in range(grid_x + 1):
            tx = (i / grid_x) - 0.5
            x = tx * w
            z = -0.19 - tz * h
            dish = -0.015 * (1.0 - (2 * tx)**2) * math.sin(tz * math.pi)
            y = dish - 0.01 * tz
            v = bm.verts.new((x, y, z))
            row.append(v)
        verts_grid.append(row)
        
    for j in range(grid_z):
        for i in range(grid_x):
            v1 = verts_grid[j][i]
            v2 = verts_grid[j][i+1]
            v3 = verts_grid[j+1][i+1]
            v4 = verts_grid[j+1][i]
            bm.faces.new([v1, v2, v3, v4])
            
    mesh = bpy.data.meshes.new("WokBlade_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    blade = bpy.data.objects.new("Wok_Blade", mesh)
    bpy.context.collection.objects.link(blade)
    
    set_active(blade)
    mod_sol = blade.modifiers.new("Solidify", 'SOLIDIFY')
    mod_sol.thickness = 0.0025
    mod_sol.offset = 0
    bpy.ops.object.modifier_apply(modifier=mod_sol.name)
    
    mod_sub = blade.modifiers.new("Subsurf", 'SUBSURF')
    mod_sub.levels = 1
    
    # Neck
    bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=0.04, location=(0, -0.005, -0.18), rotation=(math.radians(15), 0, 0))
    neck = bpy.context.active_object
    
    set_active(handle)
    top_cap.select_set(True)
    blade.select_set(True)
    neck.select_set(True)
    bpy.ops.object.join()
    
    handle.name = "Spatula_WokTurner"
    return handle, Vector((0, 0, -0.010))

def build_scene():
    clear_scene()
    
    # 1. Rack frame and mounting rail
    rail_y, rail_z = create_rack_backplate()
    
    # 2. Hooks along rail
    hook_positions_x = [-0.15, -0.05, 0.05, 0.15]
    hang_points = []
    
    for hx in hook_positions_x:
        hook_obj, hang_pos = create_hook(hx, rail_y, rail_z)
        hang_points.append(hang_pos)
        
    # 3. Spatulas suspended from hooks
    spatula_constructors = [
        (create_slotted_turner, math.radians(4.0), math.radians(-1.5), math.radians(3.0)),
        (create_silicone_spatula, math.radians(2.0), math.radians(2.0), math.radians(-2.0)),
        (create_fish_turner, math.radians(5.0), math.radians(-1.0), math.radians(1.5)),
        (create_wok_spatula, math.radians(3.0), math.radians(1.5), math.radians(-4.0))
    ]
    
    for i, (fn, pitch, roll, yaw) in enumerate(spatula_constructors):
        spatula_obj, hole_offset = fn()
        hang_pt = hang_points[i]
        
        # Position so hanging hole aligns with hook resting point
        target_pos = hang_pt - hole_offset
        spatula_obj.location = target_pos
        
        # Set pivot/rotation point at top hole
        spatula_obj.rotation_euler = Euler((pitch, roll, yaw), 'XYZ')

    # Apply Smooth Shading across all geometry
    for o in bpy.context.collection.objects:
        if o.type == 'MESH':
            set_active(o)
            bpy.ops.object.shade_smooth()

    # Group into main assembly parent at origin
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0, 0, 0))
    root = bpy.context.active_object
    root.name = "Wall_Mounted_Spatula_Rack"

    for o in list(bpy.context.collection.objects):
        if o != root and o.parent is None:
            o.parent = root

build_scene()
