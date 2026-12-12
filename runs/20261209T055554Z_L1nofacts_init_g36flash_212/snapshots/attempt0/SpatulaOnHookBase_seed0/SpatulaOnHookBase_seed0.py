import bpy
import bmesh
import math
from mathutils import Vector, Euler, Matrix

# ---------------------------------------------------------
# 1. CLEAR EXISTING SCENE
# ---------------------------------------------------------
def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.curves:
        bpy.data.curves.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)

clear_scene()

# Helper: Apply modifiers safely
def apply_modifiers(obj):
    bpy.context.view_layer.objects.active = obj
    for mod in obj.modifiers:
        try:
            bpy.ops.object.modifier_apply(modifier=mod.name)
        except Exception:
            pass

# Helper: Set shade smooth
def set_smooth(obj):
    if obj.type == 'MESH':
        for p in obj.data.polygons:
            p.use_smooth = True

# ---------------------------------------------------------
# 2. RACK & BACKPLATE CONSTRUCTION
# ---------------------------------------------------------
def build_wall_rack():
    # Outer Frame
    bpy.ops.mesh.add_cube(size=1.0, location=(0, 0, 0))
    frame = bpy.context.active_object
    frame.name = "Rack_Frame"
    frame.scale = (0.58, 0.024, 0.16)
    bpy.ops.object.transform_apply(scale=True)
    
    # Frame bevel
    mod_bevel = frame.modifiers.new(name="Bevel", type='BEVEL')
    mod_bevel.width = 0.006
    mod_bevel.segments = 3
    apply_modifiers(frame)

    # Inner Panel (Recessed wood/metallic backboard)
    bpy.ops.mesh.add_cube(size=1.0, location=(0, -0.004, 0))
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
        bpy.ops.mesh.add_cylinder(radius=0.006, depth=0.006, location=pos)
        bolt = bpy.context.active_object
        bolt.name = f"Rack_Bolt_{i+1}"
        bolt.rotation_euler = (math.radians(90), 0, 0)
        set_smooth(bolt)

    # Lower Horizontal Hanging Bar
    bpy.ops.mesh.add_cylinder(radius=0.004, depth=0.50, location=(0, -0.02, -0.035))
    bar = bpy.context.active_object
    bar.name = "Rack_Bar"
    bar.rotation_euler = (0, math.radians(90), 0)
    set_smooth(bar)

    # Bar Brackets (Left, Middle, Right)
    for x in [-0.23, 0.0, 0.23]:
        bpy.ops.mesh.add_cube(size=1.0, location=(x, -0.014, -0.035))
        bracket = bpy.context.active_object
        bracket.name = "Bar_Bracket"
        bracket.scale = (0.012, 0.016, 0.022)
        bpy.ops.object.transform_apply(scale=True)

    set_smooth(frame)
    set_smooth(panel)

# ---------------------------------------------------------
# 3. CURVED HOOK GENERATOR
# ---------------------------------------------------------
def create_hook(name, x_pos, y_pos, z_pos):
    # Hook Base Mount attached to bar/panel
    bpy.ops.mesh.add_cylinder(radius=0.007, depth=0.01, location=(x_pos, y_pos + 0.002, z_pos))
    h_base = bpy.context.active_object
    h_base.name = f"{name}_Base"
    h_base.rotation_euler = (math.radians(90), 0, 0)
    set_smooth(h_base)

    # Curve J-Hook Body
    curve_data = bpy.data.curves.new(name=f"{name}_Curve", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = 0.0038
    curve_data.bevel_resolution = 6
    
    spline = curve_data.splines.new('BEZIER')
    spline.bezier_points.add(3)
    pts = spline.bezier_points
    
    # Curved path from wall down and up into J hook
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

    # Hook End Cap (Ball)
    bpy.ops.mesh.add_uv_sphere(radius=0.0055, location=(x_pos, y_pos - 0.016, z_pos - 0.032))
    cap = bpy.context.active_object
    cap.name = f"{name}_Cap"
    set_smooth(cap)
    
    # Return hook tip location for hanging items
    return Vector((x_pos, y_pos - 0.032, z_pos - 0.045))


# ---------------------------------------------------------
# 4. SPATULA MODEL 1: STAINLESS STEEL SLOTTED TURNER
# ---------------------------------------------------------
def create_slotted_turner(hang_pos):
    # Main parent collection group / origin at hanging hole
    origin = hang_pos
    
    # Handle
    bpy.ops.mesh.add_cube(size=1.0, location=(0, 0, -0.07))
    handle = bpy.context.active_object
    handle.name = "Turner_Handle"
    handle.scale = (0.022, 0.01, 0.14)
    bpy.ops.object.transform_apply(scale=True)
    
    # Add hole to top of handle via boolean cylinder
    bpy.ops.mesh.add_cylinder(radius=0.006, depth=0.03, location=(0, 0, -0.012))
    hole_cutter = bpy.context.active_object
    hole_cutter.rotation_euler = (math.radians(90), 0, 0)
    
    mod_bool = handle.modifiers.new(name="Hole", type='BOOLEAN')
    mod_bool.object = hole_cutter
    mod_bool.operation = 'DIFFERENCE'
    apply_modifiers(handle)
    bpy.data.objects.remove(hole_cutter)
    
    # Handle ergonomic bevel
    mod_bev = handle.modifiers.new(name="Bevel", type='BEVEL')
    mod_bev.width = 0.003
    mod_bev.segments = 3
    apply_modifiers(handle)

    # Shaft / Stem (Dual round steel rods)
    for x_off in [-0.006, 0.006]:
        bpy.ops.mesh.add_cylinder(radius=0.0025, depth=0.12, location=(x_off, 0, -0.19))
        stem = bpy.context.active_object
        stem.name = "Turner_Stem"
        set_smooth(stem)

    # Turner Blade
    bm = bmesh.new()
    # Create tapered curved blade geometry
    w_top, w_bot = 0.035, 0.042
    l_blade = 0.11
    
    # Grid of vertices for subtle blade curvature
    v1 = bm.verts.new((-w_top, -0.001, -0.24))
    v2 = bm.verts.new((w_top, -0.001, -0.24))
    v3 = bm.verts.new((w_bot, -0.006, -0.24 - l_blade))
    v4 = bm.verts.new((-w_bot, -0.006, -0.24 - l_blade))
    bm.faces.new((v1, v2, v3, v4))
    
    mesh = bpy.data.meshes.new("Turner_Blade_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    blade = bpy.data.objects.new("Turner_Blade", mesh)
    bpy.context.collection.objects.link(blade)
    
    # Solidify blade
    mod_sol = blade.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.002
    apply_modifiers(blade)
    
    # Cut 3 Slots in Blade
    for slot_x in [-0.016, 0.0, 0.016]:
        bpy.ops.mesh.add_cube(size=1.0, location=(slot_x, -0.003, -0.29))
        slot = bpy.context.active_object
        slot.scale = (0.005, 0.02, 0.06)
        bpy.ops.object.transform_apply(scale=True)
        
        mod_b = blade.modifiers.new(name="Slot", type='BOOLEAN')
        mod_b.object = slot
        mod_b.operation = 'DIFFERENCE'
        apply_modifiers(blade)
        bpy.data.objects.remove(slot)

    # Join spatula parts
    parts = [handle, blade]
    for p in parts:
        set_smooth(p)
        p.location += origin
        p.rotation_euler = (math.radians(7), math.radians(-3), 0) # Hang angle


# ---------------------------------------------------------
# 5. SPATULA MODEL 2: SILICONE SCRAPER / JAR SPATULA
# ---------------------------------------------------------
def create_silicone_spatula(hang_pos):
    origin = hang_pos
    
    # Cylindrical Tapered Handle
    bpy.ops.mesh.add_cylinder(radius1=0.007, radius2=0.009, depth=0.18, location=(0, 0, -0.09))
    handle = bpy.context.active_object
    handle.name = "Silicone_Handle"
    
    # Hanging Eyelet Loop at Top
    bpy.ops.mesh.add_torus(major_radius=0.009, minor_radius=0.003, location=(0, 0, -0.005))
    eyelet = bpy.context.active_object
    eyelet.rotation_euler = (math.radians(90), 0, 0)
    
    # Silicone Head (Contoured asymmetric scraper)
    bm = bmesh.new()
    
    # Build head shape using bmesh
    h_top = -0.17
    h_bot = -0.29
    
    # Create profile vertices
    v0 = bm.verts.new((0.008, 0, h_top))
    v1 = bm.verts.new((-0.008, 0, h_top))
    v2 = bm.verts.new((-0.015, 0.002, h_top - 0.04))
    v3 = bm.verts.new((-0.022, 0.003, h_bot + 0.02))
    v4 = bm.verts.new((-0.015, 0.001, h_bot))
    v5 = bm.verts.new((0.022, -0.001, h_bot))
    v6 = bm.verts.new((0.024, -0.002, h_top - 0.05))
    
    bm.faces.new([v0, v1, v2, v3, v4, v5, v6])
    
    mesh = bpy.data.meshes.new("Silicone_Head_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    head = bpy.data.objects.new("Silicone_Head", mesh)
    bpy.context.collection.objects.link(head)
    
    # Give silicone head soft rounded thickness
    mod_sol = head.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.008
    mod_sol.offset = 0
    apply_modifiers(head)
    
    mod_sub = head.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    apply_modifiers(head)
    
    # Assembly position & realistic resting pose
    for part in [handle, eyelet, head]:
        set_smooth(part)
        part.location += origin
        part.rotation_euler = (math.radians(5), math.radians(2), math.radians(-4))


# ---------------------------------------------------------
# 6. SPATULA MODEL 3: CARVED WOODEN SPATULA WITH STRAP
# ---------------------------------------------------------
def create_wooden_spatula(hang_pos):
    origin = hang_pos
    
    # Main Wooden Body (Single carved piece)
    bm = bmesh.new()
    
    # Vertices along the spatula height
    sections = [
        # (z, width, thickness)
        (-0.02, 0.012, 0.012),
        (-0.06, 0.011, 0.011),
        (-0.12, 0.013, 0.010),
        (-0.18, 0.022, 0.007),
        (-0.25, 0.032, 0.005),
        (-0.30, 0.034, 0.004),
    ]
    
    prev_ring = None
    for z, w, t in sections:
        # 4 vertices per cross-section rectangle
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
            bm.faces.new([v4, v3, v2, v1]) # Cap top
        prev_ring = ring
        
    bm.faces.new(prev_ring) # Cap bottom
    
    mesh = bpy.data.meshes.new("Wood_Spatula_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    wood_obj = bpy.data.objects.new("Wooden_Spatula", mesh)
    bpy.context.collection.objects.link(wood_obj)
    
    # Smooth & bevel carved wood edges
    mod_sub = wood_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    apply_modifiers(wood_obj)
    
    # Drill hole near handle top
    bpy.ops.mesh.add_cylinder(radius=0.0045, depth=0.04, location=(0, 0, -0.035))
    h_drill = bpy.context.active_object
    h_drill.rotation_euler = (math.radians(90), 0, 0)
    
    mod_b = wood_obj.modifiers.new(name="Hole", type='BOOLEAN')
    mod_b.object = h_drill
    mod_b.operation = 'DIFFERENCE'
    apply_modifiers(wood_obj)
    bpy.data.objects.remove(h_drill)

    # Leather Hanging Loop/Strap through hole over hook
    bpy.ops.mesh.add_torus(major_radius=0.012, minor_radius=0.002, location=(0, 0, -0.02))
    strap = bpy.context.active_object
    strap.name = "Leather_Strap"
    strap.scale = (0.5, 1.2, 1.8)
    bpy.ops.object.transform_apply(scale=True)
    
    for part in [wood_obj, strap]:
        set_smooth(part)
        part.location += origin
        part.rotation_euler = (math.radians(6), math.radians(-1), math.radians(2))


# ---------------------------------------------------------
# 7. SPATULA MODEL 4: FISH TURNER (WIDE ANGLED SLOTTED)
# ---------------------------------------------------------
def create_fish_turner(hang_pos):
    origin = hang_pos
    
    # Central Metal Tang & Angled Blade Sheet
    bm = bmesh.new()
    
    # Handle Tang
    v1 = bm.verts.new((-0.008, 0, 0.0))
    v2 = bm.verts.new((0.008, 0, 0.0))
    v3 = bm.verts.new((0.008, 0, -0.14))
    v4 = bm.verts.new((-0.008, 0, -0.14))
    bm.faces.new([v1, v2, v3, v4])
    
    # Wide Offset Fish Blade
    # Angled bottom edge characteristic of fish turners
    v5 = bm.verts.new((-0.038, -0.008, -0.16))
    v6 = bm.verts.new((0.038, -0.008, -0.18))
    v7 = bm.verts.new((0.045, -0.014, -0.28))
    v8 = bm.verts.new((-0.032, -0.014, -0.26))
    bm.faces.new([v5, v6, v7, v8])
    
    # Neck transition face connecting tang to blade
    bm.faces.new([v4, v3, v6, v5])
    
    mesh = bpy.data.meshes.new("Fish_Turner_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    turner_body = bpy.data.objects.new("Fish_Turner_Body", mesh)
    bpy.context.collection.objects.link(turner_body)
    
    mod_sol = turner_body.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.002
    apply_modifiers(turner_body)

    # 4 Diagonal Slots on Blade
    for i, x_pos in enumerate([-0.018, -0.006, 0.006, 0.018]):
        bpy.ops.mesh.add_cube(size=1.0, location=(x_pos, -0.01, -0.225))
        slot = bpy.context.active_object
        slot.scale = (0.004, 0.02, 0.065)
        slot.rotation_euler = (0, math.radians(-8), 0)
        bpy.ops.object.transform_apply(scale=True, rotation=True)
        
        mod_b = turner_body.modifiers.new(name=f"Slot_{i}", type='BOOLEAN')
        mod_b.object = slot
        mod_b.operation = 'DIFFERENCE'
        apply_modifiers(turner_body)
        bpy.data.objects.remove(slot)

    # Wooden Grip Scales (Front & Back of Tang)
    for y_side in [-0.004, 0.004]:
        bpy.ops.mesh.add_cube(size=1.0, location=(0, y_side, -0.07))
        scale_obj = bpy.context.active_object
        scale_obj.name = "Handle_Grip"
        scale_obj.scale = (0.011, 0.004, 0.065)
        bpy.ops.object.transform_apply(scale=True)
        
        mod_bev = scale_obj.modifiers.new(name="Bevel", type='BEVEL')
        mod_bev.width = 0.0025
        mod_bev.segments = 3
        apply_modifiers(scale_obj)
        set_smooth(scale_obj)
        scale_obj.location += origin
        scale_obj.rotation_euler = (math.radians(8), math.radians(2), math.radians(-2))

    # Rivets on handle
    for z_r in [-0.04, -0.07, -0.10]:
        bpy.ops.mesh.add_cylinder(radius=0.002, depth=0.012, location=(0, 0, z_r))
        rivet = bpy.context.active_object
        rivet.name = "Rivet"
        rivet.rotation_euler = (math.radians(90), 0, 0)
        set_smooth(rivet)
        rivet.location += origin
        rivet.rotation_euler = (math.radians(8), math.radians(2), math.radians(-2))

    # Hanging Hole at top of Tang
    bpy.ops.mesh.add_cylinder(radius=0.005, depth=0.02, location=(0, 0, -0.015))
    cutter = bpy.context.active_object
    cutter.rotation_euler = (math.radians(90), 0, 0)
    
    mod_b = turner_body.modifiers.new(name="Hole", type='BOOLEAN')
    mod_b.object = cutter
    mod_b.operation = 'DIFFERENCE'
    apply_modifiers(turner_body)
    bpy.data.objects.remove(cutter)

    set_smooth(turner_body)
    turner_body.location += origin
    turner_body.rotation_euler = (math.radians(8), math.radians(2), math.radians(-2))


# ---------------------------------------------------------
# 8. BUILD SCENE & LAYOUT
# ---------------------------------------------------------
def generate_spatula_rack_scene():
    # Build Backplate Rack
    build_wall_rack()
    
    # Hook Locations (X positions along rack bar)
    hook_x_coords = [-0.18, -0.06, 0.06, 0.18]
    hang_points = []
    
    for i, x in enumerate(hook_x_coords):
        h_pt = create_hook(f"Hook_{i+1}", x, y_pos=-0.02, z_pos=-0.035)
        hang_points.append(h_pt)
        
    # Hang Spatulas on corresponding hooks
    create_slotted_turner(hang_points[0])
    create_silicone_spatula(hang_points[1])
    create_wooden_spatula(hang_points[2])
    create_fish_turner(hang_points[3])

generate_spatula_rack_scene()

# ---------------------------------------------------------
# 9. CAMERA SETUP (Three-Quarter Perspective Render View)
# ---------------------------------------------------------
def setup_three_quarter_camera():
    cam_data = bpy.data.cameras.new("3Q_Camera")
    cam_data.lens = 50 # 50mm focal length for natural perspective
    
    cam_obj = bpy.data.objects.new("3Q_Camera", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj
    
    # Position camera for optimal 3/4 angle showing rack front & hung utensils depth
    cam_obj.location = Vector((0.52, -0.72, 0.12))
    
    # Point camera towards center of spatula arrangement
    target = Vector((0.0, -0.02, -0.15))
    direction = target - cam_obj.location
    rot_quat = direction.to_track_quat('-Z', 'Y')
    cam_obj.rotation_euler = rot_quat.to_euler()

setup_three_quarter_camera()
