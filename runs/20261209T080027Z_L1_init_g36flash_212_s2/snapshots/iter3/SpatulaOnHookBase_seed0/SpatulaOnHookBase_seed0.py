import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

# ---------------------------------------------------------
# CLEAR EXISTING SCENE
# ---------------------------------------------------------
def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for block in list(bpy.data.meshes):
        bpy.data.meshes.remove(block)
    for block in list(bpy.data.curves):
        bpy.data.curves.remove(block)
    for block in list(bpy.data.materials):
        bpy.data.materials.remove(block)

clear_scene()

# Helper: Smooth shading
def set_smooth(obj):
    if obj and obj.type == 'MESH':
        for p in obj.data.polygons:
            p.use_smooth = True

# Helper: Apply modifiers safely
def apply_modifiers(obj):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    for mod in list(obj.modifiers):
        try:
            bpy.ops.object.modifier_apply(modifier=mod.name)
        except Exception:
            pass

# ---------------------------------------------------------
# RACK & BACKPLATE CONSTRUCTION
# ---------------------------------------------------------
def build_wall_rack():
    # Outer Frame
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    frame = bpy.context.active_object
    frame.name = "Rack_Frame"
    frame.scale = (0.58, 0.024, 0.16)
    bpy.ops.object.transform_apply(scale=True)
    
    mod_bevel = frame.modifiers.new(name="Bevel", type='BEVEL')
    mod_bevel.width = 0.005
    mod_bevel.segments = 3
    apply_modifiers(frame)

    # Inner Panel (Recessed backboard)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.004, 0))
    panel = bpy.context.active_object
    panel.name = "Rack_Panel"
    panel.scale = (0.54, 0.016, 0.12)
    bpy.ops.object.transform_apply(scale=True)
    
    mod_pbevel = panel.modifiers.new(name="Bevel", type='BEVEL')
    mod_pbevel.width = 0.002
    mod_pbevel.segments = 2
    apply_modifiers(panel)

    # Decorative Mounting Bolts (4 Corners)
    bolt_positions = [
        (-0.25, -0.013, 0.045),
        (0.25, -0.013, 0.045),
        (-0.25, -0.013, -0.045),
        (0.25, -0.013, -0.045)
    ]
    for i, pos in enumerate(bolt_positions):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.006, depth=0.006, location=pos)
        bolt = bpy.context.active_object
        bolt.name = f"Rack_Bolt_{i+1}"
        bolt.rotation_euler = (math.radians(90), 0, 0)
        set_smooth(bolt)

    # Lower Horizontal Hanging Bar
    bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=0.50, location=(0, -0.02, -0.035))
    bar = bpy.context.active_object
    bar.name = "Rack_Bar"
    bar.rotation_euler = (0, math.radians(90), 0)
    set_smooth(bar)

    # Bar Brackets (Left, Middle, Right)
    for x in [-0.23, 0.0, 0.23]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x, -0.014, -0.035))
        bracket = bpy.context.active_object
        bracket.name = "Bar_Bracket"
        bracket.scale = (0.012, 0.016, 0.022)
        bpy.ops.object.transform_apply(scale=True)
        set_smooth(bracket)

    set_smooth(frame)
    set_smooth(panel)

# ---------------------------------------------------------
# CURVED HOOK GENERATOR
# ---------------------------------------------------------
def create_hook(name, x_pos, y_pos, z_pos):
    # Hook Base Mount
    bpy.ops.mesh.primitive_cylinder_add(radius=0.006, depth=0.01, location=(x_pos, y_pos + 0.002, z_pos))
    h_base = bpy.context.active_object
    h_base.name = f"{name}_Base"
    h_base.rotation_euler = (math.radians(90), 0, 0)
    set_smooth(h_base)

    # Curve J-Hook Body
    curve_data = bpy.data.curves.new(name=f"{name}_Curve", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = 0.0035
    curve_data.bevel_resolution = 6
    
    spline = curve_data.splines.new('BEZIER')
    spline.bezier_points.add(3)
    pts = spline.bezier_points
    
    pts[0].co = Vector((x_pos, y_pos - 0.002, z_pos))
    pts[0].handle_left = Vector((x_pos, y_pos + 0.008, z_pos))
    pts[0].handle_right = Vector((x_pos, y_pos - 0.015, z_pos - 0.005))
    
    pts[1].co = Vector((x_pos, y_pos - 0.026, z_pos - 0.020))
    pts[1].handle_left = Vector((x_pos, y_pos - 0.020, z_pos - 0.008))
    pts[1].handle_right = Vector((x_pos, y_pos - 0.034, z_pos - 0.032))
    
    pts[2].co = Vector((x_pos, y_pos - 0.035, z_pos - 0.048))
    pts[2].handle_left = Vector((x_pos, y_pos - 0.035, z_pos - 0.042))
    pts[2].handle_right = Vector((x_pos, y_pos - 0.022, z_pos - 0.052))
    
    pts[3].co = Vector((x_pos, y_pos - 0.016, z_pos - 0.032))
    pts[3].handle_left = Vector((x_pos, y_pos - 0.020, z_pos - 0.044))
    pts[3].handle_right = Vector((x_pos, y_pos - 0.012, z_pos - 0.022))

    hook_obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(hook_obj)
    
    # Convert curve hook to mesh
    bpy.context.view_layer.objects.active = hook_obj
    hook_obj.select_set(True)
    bpy.ops.object.convert(target='MESH')
    set_smooth(hook_obj)

    # Hook End Cap (Ball)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.005, location=(x_pos, y_pos - 0.016, z_pos - 0.032))
    cap = bpy.context.active_object
    cap.name = f"{name}_Cap"
    set_smooth(cap)
    
    return Vector((x_pos, y_pos - 0.032, z_pos - 0.045))

# ---------------------------------------------------------
# SPATULA 1: STAINLESS STEEL SLOTTED TURNER
# ---------------------------------------------------------
def create_slotted_turner(hang_pos):
    # Handle with hole
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, -0.07))
    handle = bpy.context.active_object
    handle.name = "Turner_Handle"
    handle.scale = (0.02, 0.008, 0.14)
    bpy.ops.object.transform_apply(scale=True)
    
    bpy.ops.mesh.primitive_cylinder_add(radius=0.005, depth=0.02, location=(0, 0, -0.012))
    hole_cutter = bpy.context.active_object
    hole_cutter.rotation_euler = (math.radians(90), 0, 0)
    
    mod_bool = handle.modifiers.new(name="Hole", type='BOOLEAN')
    mod_bool.object = hole_cutter
    mod_bool.operation = 'DIFFERENCE'
    apply_modifiers(handle)
    bpy.data.objects.remove(hole_cutter)
    
    mod_bev = handle.modifiers.new(name="Bevel", type='BEVEL')
    mod_bev.width = 0.002
    mod_bev.segments = 2
    apply_modifiers(handle)

    # Stem / Neck rods
    stems = []
    for x_off in [-0.005, 0.005]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.002, depth=0.10, location=(x_off, 0, -0.17))
        stem = bpy.context.active_object
        stem.name = "Turner_Stem"
        set_smooth(stem)
        stems.append(stem)

    # Turner Blade
    bm = bmesh.new()
    w_top, w_bot = 0.032, 0.040
    v1 = bm.verts.new((-w_top, 0.0, -0.22))
    v2 = bm.verts.new((w_top, 0.0, -0.22))
    v3 = bm.verts.new((w_bot, -0.005, -0.33))
    v4 = bm.verts.new((-w_bot, -0.005, -0.33))
    bm.faces.new((v1, v2, v3, v4))
    
    mesh = bpy.data.meshes.new("Turner_Blade_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    blade = bpy.data.objects.new("Turner_Blade", mesh)
    bpy.context.collection.objects.link(blade)
    
    mod_sol = blade.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.002
    apply_modifiers(blade)
    
    # 3 Slots in Blade
    for slot_x in [-0.015, 0.0, 0.015]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(slot_x, -0.003, -0.275))
        slot = bpy.context.active_object
        slot.scale = (0.004, 0.02, 0.055)
        bpy.ops.object.transform_apply(scale=True)
        
        mod_b = blade.modifiers.new(name="Slot", type='BOOLEAN')
        mod_b.object = slot
        mod_b.operation = 'DIFFERENCE'
        apply_modifiers(blade)
        bpy.data.objects.remove(slot)

    parts = [handle, blade] + stems
    rot = Euler((math.radians(7), math.radians(-3), 0)).to_matrix().to_4x4()
    
    for p in parts:
        set_smooth(p)
        p.matrix_world = Matrix.Translation(hang_pos) @ rot @ p.matrix_world

# ---------------------------------------------------------
# SPATULA 2: SILICONE SCRAPER SPATULA
# ---------------------------------------------------------
def create_silicone_spatula(hang_pos):
    # Handle
    bpy.ops.mesh.primitive_cylinder_add(radius1=0.006, radius2=0.008, depth=0.18, location=(0, 0, -0.09))
    handle = bpy.context.active_object
    handle.name = "Silicone_Handle"
    
    # Eyelet Top
    bpy.ops.mesh.primitive_torus_add(major_radius=0.008, minor_radius=0.003, location=(0, 0, -0.005))
    eyelet = bpy.context.active_object
    eyelet.rotation_euler = (math.radians(90), 0, 0)
    
    # Head
    bm = bmesh.new()
    h_top = -0.17
    h_bot = -0.29
    
    v0 = bm.verts.new((0.008, 0, h_top))
    v1 = bm.verts.new((-0.008, 0, h_top))
    v2 = bm.verts.new((-0.016, 0.001, h_top - 0.04))
    v3 = bm.verts.new((-0.022, 0.002, h_bot + 0.02))
    v4 = bm.verts.new((-0.015, 0.001, h_bot))
    v5 = bm.verts.new((0.022, -0.001, h_bot))
    v6 = bm.verts.new((0.024, -0.002, h_top - 0.05))
    
    bm.faces.new([v0, v1, v2, v3, v4, v5, v6])
    mesh = bpy.data.meshes.new("Silicone_Head_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    head = bpy.data.objects.new("Silicone_Head", mesh)
    bpy.context.collection.objects.link(head)
    
    mod_sol = head.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.007
    apply_modifiers(head)
    
    mod_sub = head.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    apply_modifiers(head)

    parts = [handle, eyelet, head]
    rot = Euler((math.radians(5), math.radians(2), math.radians(-4))).to_matrix().to_4x4()
    
    for p in parts:
        set_smooth(p)
        p.matrix_world = Matrix.Translation(hang_pos) @ rot @ p.matrix_world

# ---------------------------------------------------------
# SPATULA 3: CARVED WOODEN SPATULA
# ---------------------------------------------------------
def create_wooden_spatula(hang_pos):
    bm = bmesh.new()
    sections = [
        (-0.02, 0.011, 0.011),
        (-0.06, 0.010, 0.010),
        (-0.12, 0.012, 0.009),
        (-0.18, 0.020, 0.007),
        (-0.25, 0.030, 0.005),
        (-0.30, 0.032, 0.004),
    ]
    
    prev_ring = None
    for z, w, t in sections:
        v1 = bm.verts.new((-w, -t, z))
        v2 = bm.verts.new((w, -t, z))
        v3 = bm.verts.new((w, t, z))
        v4 = bm.verts.new((-w, t, z))
        ring = [v1, v2, v3, v4]
        
        if prev_ring:
            bm.faces.new([prev_ring[0], prev_ring[1], ring[1], ring[0]])
            bm.faces.new([prev_ring[1], prev_ring[2], ring[2], ring[1]])
            bm.faces.new([prev_ring[2], prev_ring[3], ring[3], ring[2]])
            bm.faces.new([prev_ring[3], prev_ring[0], ring[0], ring[3]])
        else:
            bm.faces.new([v4, v3, v2, v1])
        prev_ring = ring
        
    bm.faces.new(prev_ring)
    
    mesh = bpy.data.meshes.new("Wood_Spatula_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    wood_obj = bpy.data.objects.new("Wooden_Spatula", mesh)
    bpy.context.collection.objects.link(wood_obj)
    
    mod_sub = wood_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    apply_modifiers(wood_obj)
    
    # Drill Hole
    bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=0.03, location=(0, 0, -0.035))
    h_drill = bpy.context.active_object
    h_drill.rotation_euler = (math.radians(90), 0, 0)
    
    mod_b = wood_obj.modifiers.new(name="Hole", type='BOOLEAN')
    mod_b.object = h_drill
    mod_b.operation = 'DIFFERENCE'
    apply_modifiers(wood_obj)
    bpy.data.objects.remove(h_drill)

    # Leather Strap
    bpy.ops.mesh.primitive_torus_add(major_radius=0.011, minor_radius=0.002, location=(0, 0, -0.02))
    strap = bpy.context.active_object
    strap.name = "Leather_Strap"
    strap.scale = (0.5, 1.2, 1.7)
    bpy.ops.object.transform_apply(scale=True)
    
    parts = [wood_obj, strap]
    rot = Euler((math.radians(6), math.radians(-1), math.radians(2))).to_matrix().to_4x4()
    
    for p in parts:
        set_smooth(p)
        p.matrix_world = Matrix.Translation(hang_pos) @ rot @ p.matrix_world

# ---------------------------------------------------------
# SPATULA 4: FISH TURNER (OFFSET SLOTTED)
# ---------------------------------------------------------
def create_fish_turner(hang_pos):
    # Metal Body
    bm = bmesh.new()
    v1 = bm.verts.new((-0.008, 0, 0.0))
    v2 = bm.verts.new((0.008, 0, 0.0))
    v3 = bm.verts.new((0.008, 0, -0.14))
    v4 = bm.verts.new((-0.008, 0, -0.14))
    bm.faces.new([v1, v2, v3, v4])
    
    v5 = bm.verts.new((-0.036, -0.008, -0.16))
    v6 = bm.verts.new((0.036, -0.008, -0.18))
    v7 = bm.verts.new((0.042, -0.014, -0.28))
    v8 = bm.verts.new((-0.030, -0.014, -0.26))
    bm.faces.new([v5, v6, v7, v8])
    bm.faces.new([v4, v3, v6, v5])
    
    mesh = bpy.data.meshes.new("Fish_Turner_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    turner_body = bpy.data.objects.new("Fish_Turner_Body", mesh)
    bpy.context.collection.objects.link(turner_body)
    
    mod_sol = turner_body.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.002
    apply_modifiers(turner_body)

    # Diagonal Slots
    for i, x_pos in enumerate([-0.016, -0.005, 0.006, 0.017]):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x_pos, -0.01, -0.22))
        slot = bpy.context.active_object
        slot.scale = (0.004, 0.02, 0.06)
        slot.rotation_euler = (0, math.radians(-7), 0)
        bpy.ops.object.transform_apply(scale=True, rotation=True)
        
        mod_b = turner_body.modifiers.new(name=f"Slot_{i}", type='BOOLEAN')
        mod_b.object = slot
        mod_b.operation = 'DIFFERENCE'
        apply_modifiers(turner_body)
        bpy.data.objects.remove(slot)

    # Wooden Grip Scales
    grips = []
    for y_side in [-0.003, 0.003]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, y_side, -0.07))
        scale_obj = bpy.context.active_object
        scale_obj.name = "Handle_Grip"
        scale_obj.scale = (0.011, 0.003, 0.06)
        bpy.ops.object.transform_apply(scale=True)
        
        mod_bev = scale_obj.modifiers.new(name="Bevel", type='BEVEL')
        mod_bev.width = 0.002
        mod_bev.segments = 2
        apply_modifiers(scale_obj)
        grips.append(scale_obj)

    # Rivets
    rivets = []
    for z_r in [-0.04, -0.07, -0.09]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.002, depth=0.01, location=(0, 0, z_r))
        rivet = bpy.context.active_object
        rivet.name = "Rivet"
        rivet.rotation_euler = (math.radians(90), 0, 0)
        rivets.append(rivet)

    # Hole
    bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=0.02, location=(0, 0, -0.015))
    cutter = bpy.context.active_object
    cutter.rotation_euler = (math.radians(90), 0, 0)
    
    mod_b = turner_body.modifiers.new(name="Hole", type='BOOLEAN')
    mod_b.object = cutter
    mod_b.operation = 'DIFFERENCE'
    apply_modifiers(turner_body)
    bpy.data.objects.remove(cutter)

    parts = [turner_body] + grips + rivets
    rot = Euler((math.radians(8), math.radians(2), math.radians(-2))).to_matrix().to_4x4()
    
    for p in parts:
        set_smooth(p)
        p.matrix_world = Matrix.Translation(hang_pos) @ rot @ p.matrix_world

# ---------------------------------------------------------
# GENERATE ALL GEOMETRY
# ---------------------------------------------------------
def generate_scene():
    build_wall_rack()
    
    hook_x_coords = [-0.18, -0.06, 0.06, 0.18]
    hang_points = []
    
    for i, x in enumerate(hook_x_coords):
        h_pt = create_hook(f"Hook_{i+1}", x, y_pos=-0.02, z_pos=-0.035)
        hang_points.append(h_pt)
        
    create_slotted_turner(hang_points[0])
    create_silicone_spatula(hang_points[1])
    create_wooden_spatula(hang_points[2])
    create_fish_turner(hang_points[3])

generate_scene()
