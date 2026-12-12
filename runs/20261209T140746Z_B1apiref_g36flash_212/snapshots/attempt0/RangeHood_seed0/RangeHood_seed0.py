import bpy
import bmesh
import math
from mathutils import Vector, Euler

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(do_unlink=True)
    bpy.context.scene.cursor.location = (0, 0, 0)

def build_range_hood():
    clear_scene()
    
    # Create main mesh and object
    mesh = bpy.data.meshes.new("RangeHood_Mesh")
    obj = bpy.data.objects.new("Kitchen_Range_Hood", mesh)
    bpy.context.collection.objects.link(obj)
    
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    bm = bmesh.new()
    
    # --- HELPER PROCEDURES ---
    def add_box(bm, center, size, rot=(0,0,0)):
        cx, cy, cz = center
        sx, sy, sz = size[0]/2.0, size[1]/2.0, size[2]/2.0
        
        local_verts = [
            Vector((-sx, -sy, -sz)),
            Vector(( sx, -sy, -sz)),
            Vector(( sx,  sy, -sz)),
            Vector((-sx,  sy, -sz)),
            Vector((-sx, -sy,  sz)),
            Vector(( sx, -sy,  sz)),
            Vector(( sx,  sy,  sz)),
            Vector((-sx,  sy,  sz))
        ]
        
        rot_mat = Euler(rot, 'XYZ').to_matrix()
        world_verts = []
        for v in local_verts:
            world_pos = rot_mat @ v + Vector(center)
            world_verts.append(bm.verts.new(world_pos))
            
        faces = [
            bm.faces.new((world_verts[0], world_verts[3], world_verts[2], world_verts[1])), # Bottom (-Z)
            bm.faces.new((world_verts[4], world_verts[5], world_verts[6], world_verts[7])), # Top (+Z)
            bm.faces.new((world_verts[0], world_verts[1], world_verts[5], world_verts[4])), # Front (-Y)
            bm.faces.new((world_verts[1], world_verts[2], world_verts[6], world_verts[5])), # Right (+X)
            bm.faces.new((world_verts[2], world_verts[3], world_verts[7], world_verts[6])), # Back (+Y)
            bm.faces.new((world_verts[3], world_verts[0], world_verts[4], world_verts[7]))  # Left (-X)
        ]
        return world_verts, faces

    def add_cylinder(bm, center, radius, height, segments=24, rot=(0,0,0)):
        rot_mat = Euler(rot, 'XYZ').to_matrix()
        r_center = Vector(center)
        
        verts_bot = []
        verts_top = []
        for i in range(segments):
            angle = 2 * math.pi * i / segments
            x = radius * math.cos(angle)
            y = radius * math.sin(angle)
            
            p_bot = rot_mat @ Vector((x, y, 0)) + r_center
            p_top = rot_mat @ Vector((x, y, height)) + r_center
            
            verts_bot.append(bm.verts.new(p_bot))
            verts_top.append(bm.verts.new(p_top))
            
        f_bot = bm.faces.new(reversed(verts_bot))
        f_top = bm.faces.new(verts_top)
        
        side_faces = []
        for i in range(segments):
            i_next = (i + 1) % segments
            f = bm.faces.new((verts_bot[i], verts_bot[i_next], verts_top[i_next], verts_top[i]))
            side_faces.append(f)
            
        return verts_bot + verts_top, [f_bot, f_top] + side_faces

    # --- 1. MAIN CANOPY SHELL (Trapezoidal Base Hood) ---
    # Outer Canopy Vertices
    v_ob0 = bm.verts.new((-0.45, -0.23, 0.0))   # Front Left Bottom
    v_ob1 = bm.verts.new(( 0.45, -0.23, 0.0))   # Front Right Bottom
    v_ob2 = bm.verts.new(( 0.45,  0.25, 0.0))   # Back Right Bottom
    v_ob3 = bm.verts.new((-0.45,  0.25, 0.0))   # Back Left Bottom

    v_om0 = bm.verts.new((-0.45, -0.25, 0.06))  # Front Left Lip Top (angled interface)
    v_om1 = bm.verts.new(( 0.45, -0.25, 0.06))  # Front Right Lip Top
    v_om2 = bm.verts.new(( 0.45,  0.25, 0.06))  # Back Right Lip Top
    v_om3 = bm.verts.new((-0.45,  0.25, 0.06))  # Back Left Lip Top

    v_ot0 = bm.verts.new((-0.15, -0.13, 0.32))  # Front Left Taper Top
    v_ot1 = bm.verts.new(( 0.15, -0.13, 0.32))  # Front Right Taper Top
    v_ot2 = bm.verts.new(( 0.15,  0.13, 0.32))  # Back Right Taper Top
    v_ot3 = bm.verts.new((-0.15,  0.13, 0.32))  # Back Left Taper Top

    # Outer Canopy Faces
    bm.faces.new((v_ob0, v_ob1, v_om1, v_om0))  # Front Slanted Control Lip
    bm.faces.new((v_ob1, v_ob2, v_om2, v_om1))  # Right Lip
    bm.faces.new((v_ob2, v_ob3, v_om3, v_om2))  # Back Lip
    bm.faces.new((v_ob3, v_ob0, v_om0, v_om3))  # Left Lip

    bm.faces.new((v_om0, v_om1, v_ot1, v_ot0))  # Front Taper Face
    bm.faces.new((v_om1, v_om2, v_ot2, v_ot1))  # Right Taper Face
    bm.faces.new((v_om2, v_om3, v_ot3, v_ot2))  # Back Taper Face
    bm.faces.new((v_om3, v_om0, v_ot0, v_ot3))  # Left Taper Face

    bm.faces.new((v_ot0, v_ot1, v_ot2, v_ot3))  # Top Transition Surface (under chimney)

    # Underside Cavity (Hollow Internal Base Rim & Ceiling)
    v_ib0 = bm.verts.new((-0.41, -0.19, 0.0))   # Inner Front Left Bottom
    v_ib1 = bm.verts.new(( 0.41, -0.19, 0.0))   # Inner Front Right Bottom
    v_ib2 = bm.verts.new(( 0.41,  0.21, 0.0))   # Inner Back Right Bottom
    v_ib3 = bm.verts.new((-0.41,  0.21, 0.0))   # Inner Back Left Bottom

    v_ic0 = bm.verts.new((-0.41, -0.19, 0.045)) # Inner Ceiling Front Left
    v_ic1 = bm.verts.new(( 0.41, -0.19, 0.045)) # Inner Ceiling Front Right
    v_ic2 = bm.verts.new(( 0.41,  0.21, 0.045)) # Inner Ceiling Back Right
    v_ic3 = bm.verts.new((-0.41,  0.21, 0.045)) # Inner Ceiling Back Left

    # Bottom Outer Rim Border Faces
    bm.faces.new((v_ob0, v_ob1, v_ib1, v_ib0))  # Front Bottom Rim
    bm.faces.new((v_ob1, v_ob2, v_ib2, v_ib1))  # Right Bottom Rim
    bm.faces.new((v_ob2, v_ob3, v_ib3, v_ib2))  # Back Bottom Rim
    bm.faces.new((v_ob3, v_ob0, v_ib0, v_ib3))  # Left Bottom Rim

    # Inner Recessed Walls
    bm.faces.new((v_ib0, v_ib1, v_ic1, v_ic0))  # Front Inner Wall
    bm.faces.new((v_ib1, v_ib2, v_ic2, v_ic1))  # Right Inner Wall
    bm.faces.new((v_ib2, v_ib3, v_ic3, v_ic2))  # Back Inner Wall
    bm.faces.new((v_ib3, v_ib0, v_ic0, v_ic3))  # Left Inner Wall

    # Recessed Ceiling
    bm.faces.new((v_ic0, v_ic1, v_ic2, v_ic3))

    # --- 2. FRONT CONTROL PANEL & TACTILE BUTTONS ---
    tilt_angle = math.atan2(0.02, 0.06)  # Matches front lip slope
    
    # Recessed Bezel Plate
    panel_center = (0.0, -0.241, 0.03)
    add_box(bm, panel_center, (0.44, 0.006, 0.042), rot=(tilt_angle, 0, 0))

    # Central Digital Display Glass
    display_center = (0.0, -0.244, 0.03)
    add_box(bm, display_center, (0.09, 0.008, 0.026), rot=(tilt_angle, 0, 0))
    add_box(bm, (0.0, -0.246, 0.03), (0.08, 0.006, 0.02), rot=(tilt_angle, 0, 0))

    # 6 Push Buttons (Power, Speeds 1-3, Light, Timer)
    button_xs = [-0.18, -0.13, -0.08, 0.08, 0.13, 0.18]
    for bx in button_xs:
        b_pos = (bx, -0.244, 0.03)
        add_cylinder(bm, b_pos, radius=0.009, height=0.008, segments=16, rot=(tilt_angle + math.pi/2, 0, 0))
        add_cylinder(bm, b_pos, radius=0.011, height=0.002, segments=16, rot=(tilt_angle + math.pi/2, 0, 0))

    # --- 3. RECTANGULAR CHIMNEY COLUMN ASSEMBLY ---
    # Lower Chimney Column (0.32 to 0.65m)
    add_box(bm, (0.0, 0.0, 0.485), (0.30, 0.26, 0.33))
    
    # Telescoping Seam/Trim Joint Ring
    add_box(bm, (0.0, 0.0, 0.65), (0.308, 0.268, 0.015))

    # Upper Chimney Sleeve (0.655 to 0.96m)
    add_box(bm, (0.0, 0.0, 0.8075), (0.304, 0.264, 0.305))

    # Side Ventilation Slots / Louvers (Upper Chimney)
    vent_z_positions = [0.83, 0.85, 0.87, 0.89, 0.91]
    for vz in vent_z_positions:
        # Left side slots
        add_box(bm, (-0.153, 0.0, vz), (0.008, 0.16, 0.008), rot=(0, 0.25, 0))
        # Right side slots
        add_box(bm, (0.153, 0.0, vz), (0.008, 0.16, 0.008), rot=(0, -0.25, 0))

    # Chimney Cap Crown Molding & Blue-Tinted Top Surface
    # Molded Base Flange
    add_box(bm, (0.0, 0.0, 0.9675), (0.32, 0.28, 0.015))
    # Outer Beveled Crown Trim Ring
    add_box(bm, (0.0, 0.0, 0.978), (0.33, 0.29, 0.006))
    # Blue-tinted Top Cap Surface Plate (Top cap surface)
    add_box(bm, (0.0, 0.0, 0.985), (0.324, 0.284, 0.008))

    # --- 4. UNDERSIDE BAFFLE FILTERS & LED LIGHT FIXTURES ---
    # 3 Slotted Stainless Steel Baffle Filter Panels inside Cavity Ceiling
    filter_centers_x = [-0.26, 0.0, 0.26]
    for fx in filter_centers_x:
        # Filter Frame Base
        add_box(bm, (fx, 0.01, 0.048), (0.24, 0.36, 0.012))
        add_box(bm, (fx, 0.01, 0.052), (0.22, 0.34, 0.006))
        
        # Slanted V-shaped Baffle Louver Slats
        for i in range(6):
            sy = -0.13 + i * 0.052
            add_box(bm, (fx, sy + 0.01, 0.046), (0.218, 0.024, 0.003), rot=(-0.35, 0, 0))

        # Filter Quick-Release D-Loop Pull Handle
        add_box(bm, (fx, 0.01, 0.038), (0.04, 0.012, 0.006))
        add_box(bm, (fx - 0.02, 0.01, 0.041), (0.006, 0.012, 0.008))
        add_box(bm, (fx + 0.02, 0.01, 0.041), (0.006, 0.012, 0.008))

    # Recessed Circular Spotlight Fixtures (Front Corners of Underside Rim)
    light_positions = [(-0.32, -0.14), (0.32, -0.14)]
    for lx, ly in light_positions:
        # Bezel Ring
        add_cylinder(bm, (lx, ly, 0.040), radius=0.032, height=0.006, segments=24)
        # Reflector Cone
        add_cylinder(bm, (lx, ly, 0.043), radius=0.026, height=0.004, segments=24)
        # Central Bulb Lens
        add_cylinder(bm, (lx, ly, 0.045), radius=0.014, height=0.003, segments=16)

    # --- 5. WALL MOUNTING FLANGE & GREASE COLLECTOR ---
    # Rear Mounting Plate Flange (Back against wall)
    add_box(bm, (0.0, 0.252, 0.16), (0.90, 0.004, 0.32))
    add_box(bm, (0.0, 0.132, 0.64), (0.30, 0.004, 0.64))
    
    # Grease Collector Tray Channel
    add_box(bm, (0.0, 0.195, 0.042), (0.78, 0.025, 0.01))

    # --- FINAL GEOMETRY UPDATE & FINISHING ---
    bm.to_mesh(mesh)
    bm.free()

    # Apply Smooth Shading with Auto-Smooth angle
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.shade_smooth(use_auto_smooth=True, auto_smooth_angle=math.radians(35))
    
    # Add Bevel Modifier for hard-surface edge highlights
    bevel_mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.0025
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(40)

build_range_hood()